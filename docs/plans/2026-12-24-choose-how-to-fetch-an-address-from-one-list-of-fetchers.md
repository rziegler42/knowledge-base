# Choose how to fetch an address from one list of fetchers

Status: Completed
Created: 2026-12-24
Candidate: library-growth#fetcher-registry
Specs: fetchers.md, population.md

## Goal

The engine already takes three kinds of source: an arXiv paper, a GitHub repository, and a web page, PDF or text. After this plan,
those three routes are fetchers in one ordered list in the engine (`docs/specs/fetchers.md`, "What a fetcher is" and "Choosing a
fetcher").

- The crawl's fetch step asks the list which fetcher takes an address.
- Each fetcher, not the crawl, says how the crawl's limits apply to it, what it looks up before a request and which fixed reasons it
  gives. A later fetcher is then one module and one line in the list.
- The owner's `capture-url` and `capture-arxiv`, and the crawl, refuse a host that another fetcher holds exclusively.

No fetcher holds a host yet, so nothing the owner or a project sees changes. The next candidates add a command, requests by address and
the first site fetcher on top of the list.

## Scope

- The fetcher contract and the registry, in a new package `engine/kb/fetchers/`.
- The first three fetchers, `arxiv`, `github-repo` and `web`. Each wraps the capture module it names and does not change what that
  module does.
- The exclusive-host check, on the address and on every redirect hop, for the crawl and for the owner's two commands.
- The crawl's fetch step choosing through the registry, in place of the if-chain in `crawlfetch._Run.one`.
- The lines of `fetchers.md` that say what is built.

## Non-goals

- A new fetcher, a new command, or requests by address (the candidates `capture-by-address`, `requests-by-address` and
  `site-fetcher-liquipedia`).
- Any change to what the three capture modules fetch, store or record, or to the crawl's limits, counters, reasons or breaker. This
  includes the spec's "name stored in the source record" (see Deferred work).
- A crawl plan key for turning fetchers on. The three fetchers follow the plan's existing PDF, text and repository limits, as today.

## Assumptions and constraints

- **Today's route, read at commit `4543f1e` on 2026-12-24.** `crawlfetch._Run.one` works in this order:
  1. It computes `pdf_only` from the raw address. A row is PDF-only when it serves a request or is a copy, and the address is neither a
     PubMed Central article nor an arXiv paper.
  2. With no PDF limit, it rejects with `PDF_REASON` a row whose source is `arxiv`, that is PDF-only, or whose path ends `.pdf`.
  3. It puts the address in canonical form, else rejects it as "the address is not usable".
  4. It rejects as already held a `url` identity held by a book that `owners` finds.
  5. It takes a repository root (`capture_repo.root`), only with a repository limit and not for a PDF-only row. The `adoptable` check is
     made on the repository's key before any request. A duplicate there made no request, so the breaker is not told of it.
  6. Otherwise it rejects as "the address is not usable" a row whose source is `arxiv` and whose address names no paper.
  7. It takes an arXiv paper (`_arxiv_id`). With no PDF limit the row is rejected with `PDF_REASON`, and the `adoptable` check is made on
     the arXiv key before any request.
  8. Otherwise it uses the page capture, with the plan's PDF, page and text limits and the row's title. The policy's types are narrowed
     to PDF for a PDF-only row. The page route has no `adoptable` check: an address held by a failed or stopped crawl book reaches
     `capture_url.capture`, which resumes it.
- The routes do not overlap: an arXiv address is never a GitHub root. Putting `arxiv` before `github-repo` in the list therefore
  changes no choice, as long as step 6 stays where it is.
- **Tests that patch the captures.** `make_step` takes injected `capture`, `capture_paper` and `capture_repository` callables. Existing
  tests also patch the module attribute `capture_url.capture` during a step (`test_crawlfetch`) and assert the keyword arguments it
  gets. The fetchers must reach the injected callable when one is given, and must otherwise look the module attribute up at call time.
- **Other readers of what changes.**
  - `crawlrefetch` calls `crawlfetch._arxiv_id`, `owners` and `adoptable`.
  - `agenttopics` shows only the reasons in `crawlfetch.REASONS`.
  - `crawlworks._FETCH_REASONS` turns a crawl reason into the text an agent's request news shows.
  - `agentworks` names `crawlfetch.MAX_ARXIV_ID` in a comment.
- **How a refusal reaches the crawl.** A refusal by a policy check reaches `classify` as `webclient.Refused("refused: <why>")`. `_blocked`
  then matches it by substrings (`owner`, `list:`, `unusable`), so a new reason must be tested before `_blocked` is asked.
- **Host forms differ between the two paths.** The crawl puts every hop in canonical form (`webaddr.canon_address`, whose `canon_host`
  strips a trailing dot and turns a non-ASCII name into its ASCII form). The owner's path reads the raw host of a redirect
  (`capture_url.make_redirect_handler`) and an address in `identity.normalize_address` form, which does neither.
- The owner's `capture-url` and `capture-arxiv` fetch without a `webclient.Policy`, through `capture_url`'s own opener. A refused redirect
  there is recorded as a failed book, and a refused address records nothing. `capture-arxiv` takes the owner's `--api-base` and
  `--pdf-base`.
- **Engine edits void the crawl approval.** Its fingerprint covers every file under `engine/kb/`. The work is built in a worktree and
  copied to main in one sitting while no crawl run is in progress. The owner runs `crawl-approve` once after the last increment.
- Tests run with `KB_CONFIG_DIR` set to an empty config folder and never read the owner's config.

## Completion criteria

1. The registry lists `arxiv`, `github-repo` and `web` in that order. A test holds the order, what each fetcher claims and what each
   declares.
2. The crawl's fetch step chooses through the registry. Per fetcher, it reads from the fetcher, by its declarations and with no branch on
   its name:
   - how the crawl's limits and the row apply: the keyword arguments, a rejection, or passing the address on;
   - what it looks up before a request;
   - whether a duplicate made a request;
   - its fixed reasons.
3. The existing tests of `test_crawlfetch`, `test_crawlworks`, `test_crawlrefetch`, `test_capture_url`, `test_capture_arxiv`,
   `test_capture_repo` and `test_capture_policy` pass with no change to what they assert.
4. With a test fetcher that holds a host exclusively, these are refused with a fixed reason, and no request is made to that host:
   - an address on that host given to another fetcher;
   - a redirect hop to that host, in the crawl's page and repository routes and in the owner's `capture-url` and `capture-arxiv`;
   - the same host written with a trailing dot, in another case or in a non-ASCII spelling.
5. An off fetcher, such as `github-repo` with no repository limit, passes the address on to the next fetcher, as the crawl does today,
   unless it holds the host exclusively.

## Increments

### Increment A — The fetcher contract, the registry and the first three fetchers

**Outcome:** `kb.fetchers` defines a fetcher and an ordered registry. `arxiv`, `github-repo` and `web` are registered and wrap the
existing captures. No caller uses them yet, except that `crawlfetch._arxiv_id` and `MAX_ARXIV_ID` now come from `fetchers.arxiv`.
**Dependencies:** none.
**Affected areas:**
- new `engine/kb/fetchers/__init__.py`, `engine/kb/fetchers/arxiv.py`, `engine/kb/fetchers/github_repo.py` and
  `engine/kb/fetchers/web.py`;
- `engine/kb/crawlfetch.py` (the two names imported from `fetchers.arxiv`);
- new `engine/tests/test_fetchers.py`.

**Steps:**
1. Write `test_fetchers` first, covering:
   - **The registry:** its order, and what each fetcher declares.
   - **Claims:**
     - what each fetcher claims, for an arXiv abstract, PDF and legacy-id address, a GitHub root, a GitHub address that is not a root
       (which goes to `web`), a reserved GitHub path, and any other http or https address;
     - a claim is pure: with the network patched away, it makes no request.
   - **Held hosts:**
     - `holder(host)` puts the host in canonical form with `webaddr.canon_host`, so a trailing dot, case and a non-ASCII spelling
       match. It counts the hosts below a held host, and fails closed on a host that cannot be put in canonical form;
     - the hop check refuses a host that another fetcher holds and passes one the asking fetcher holds;
     - `choose` checks held hosts before claims, so a fetcher earlier in the list that claims an address on a held host does not take
       it.
   - **Contacts and limits:**
     - with a test fetcher that declares `contacts`, a hop to a host outside them is refused, and hosts inside them pass;
     - `apply_limits` takes the smaller size and times and the larger gap, for a fetcher's limit both tighter and looser than the
       caller's, and changes nothing for a limit of `None`;
     - `apply_limits` drops a caller's type that the fetcher does not declare, and the declared types of `arxiv` and `github-repo`
       equal the types their capture modules set.
   - **Fetchers that are off or override:**
     - an off fetcher passes the address on unless it holds the host;
     - an override capture given by the caller is the one called;
     - with none given, the module attribute is looked up at call time.
2. Define the contract in `fetchers/__init__.py`. A fetcher is a frozen object that declares:
   - `name`;
   - `claim(address)`, which returns the canonical claim or `None`;
   - `exclusive_hosts`;
   - `contacts`, the hosts it may reach, or `None` for any. The hop check enforces it: a hop to a host outside a fetcher's `contacts` is
     refused with a fixed reason. The three fetchers here declare `None`, so nothing they reach changes;
   - `limits`, its own `max_bytes`, `timeout`, `total_timeout` and least `gap` in seconds, each `None` for no limit of its own.
     `apply_limits(fetcher, policy, kwargs)` takes the tighter of the caller's and the fetcher's for each: the smaller size and times,
     and the larger gap, set on the fetcher's sites through the policy's `site_gaps`. `arxiv` declares `capture_arxiv.PDF_MAX_BYTES`,
     which the crawl applies by hand today; the others declare `None`;
   - `types`, every content type it may accept. `apply_limits` keeps only the caller's types that are in it, so a fetcher never takes a
     type it did not declare. `web` declares the page, text and PDF types, and the crawl's plan still narrows them as today. `arxiv`
     declares `capture_arxiv.METADATA_TYPES` and `application/pdf`. `github-repo` declares `webclient.ARCHIVE_TYPES`. A test holds
     that each declaration equals the types its capture module sets for itself;
   - `kinds`, the kinds of book it files;
   - `needs`, what it needs from the owner (`None` for all three);
   - `held_key(claim)`: the identity kind and value checked with `adoptable` before a request, or `None`. `web` gives `None`, so the
     page route keeps no such check, as today;
   - `duplicate_requested`: whether a duplicate made a request (`False` for `github-repo`);
   - `prepare(limits, row, pdf_only)`: the keyword arguments of the capture, a rejection with a crawl reason, or a pass to the next
     fetcher. `limits` holds the plan's limits that `crawlfetch.build` reads today, and the page size limit. `arxiv` rejects with
     `PDF_REASON` when there is no PDF limit; `github-repo` passes with no repository limit or for a PDF-only row; `web` gives today's
     keyword arguments, the title and the PDF-only types included;
   - `reasons`: the fixed refusal texts it raises, each with its crawl outcome and the text that an agent's request news shows. The
     repository's `NOT_PINNED` and `NOT_ARCHIVE` move here from `classify`;
   - `capture(store, ident, claim, *, policy, auto_filed, override=None, **kwargs)`, which returns the dict the capture modules return
     today. It calls `override` when it is given, and otherwise looks up its module's capture at call time.

   The registry is a tuple in code. The package imports nothing from `crawlfetch`. Its functions:
   - `choose(address, prepared)`;
   - `holder(host)`;
   - `hop_check(fetcher, base)`, which wraps a policy check to refuse a hop to a host another fetcher holds before `base` runs;
   - `reasons()`, the union of the fetchers' reasons.
3. Write the three fetchers as thin wrappers:
   - `arxiv` claims what `_arxiv_id` reads. Move `_arxiv_id` and `MAX_ARXIV_ID` into `fetchers/arxiv.py`, import both back into
     `crawlfetch` under their old names, and correct the comment in `agentworks`;
   - `github-repo` claims what `capture_repo.root` gives;
   - `web` claims any address that `webaddr.canon_address` accepts.

   None holds a host exclusively.
4. Run the verification.

**Verification:** `test_fetchers`, `test_crawlfetch`, `test_crawlrefetch` (for the move of `_arxiv_id`), `test_capture_repo`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers#A`.

### Increment B — The crawl's fetch step chooses through the registry

**Outcome:** `crawlfetch._Run.one` asks the registry for the fetcher and calls it, with no branch on a fetcher's name. The crawl's checks
around the choice stay as they are, and so do its reasons, counts and breaker. A hop to a host another fetcher holds is refused by the
policy of the candidate.
**Dependencies:** A.
**Affected areas:**
- `engine/kb/crawlfetch.py`;
- `engine/kb/crawlworks.py` (the agent texts of the fetchers' reasons);
- `engine/kb/fetchers/*.py`;
- `engine/tests/test_crawlfetch.py` (new tests only).

**Steps:**
1. Write the new tests first, with a test registry that adds a fetcher holding a made-up host exclusively:
   - a queued address on that host is rejected with a fixed reason and makes no request;
   - a redirect to that host is refused with the same reason, both from a `web` capture and from a `github-repo` capture, before a unit
     of that site is charged;
   - the reason is not given to the breaker or charged to a site;
   - the reason is in `REASONS`, and request news shows its agent text.
2. Keep steps 1 to 4 of today's route in `crawlfetch` as they are, and step 6 after the choice. Only when the choice falls to the
   general fetcher (a declared `general` flag, true for `web` alone) is a row whose source is `arxiv` rejected as "the address is not
   usable". A repository root keeps its precedence over that check, as today. A regression test holds that a row whose source is `arxiv`
   and whose address is a GitHub root, with the repository and PDF limits on, is still captured as a repository.
3. Replace steps 5, 7 and 8 with a loop over the registry:
   - ask each fetcher's `prepare` in order, and take the first that claims the address and does not pass;
   - check `held_key` with `adoptable` when it is not `None`;
   - apply the fetcher's limits with `apply_limits`, in place of the hand-written `min` for arXiv;
   - call `capture` with the override that `make_step` was given for that fetcher;
   - hand the result to `_filed`, with `requested` from `duplicate_requested`.

   `_policy()` wraps its check with `hop_check` for the chosen fetcher.
4. In `classify`, test the registry's reasons before `_blocked`, both the bare text and the `refused: ` form. Add them to `REASONS`, and
   their agent texts to the map that `crawlworks` reads.
5. Run the verification. The existing tests pass with no change to what they assert.

**Verification:** `test_crawlfetch`, `test_crawlworks`, `test_crawlrefetch`, `test_fetchers`, `test_capture_url`, `test_capture_arxiv`,
`test_capture_repo`, `test_capture_policy`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers#B`.

### Increment C — The owner's commands keep a held host to its own fetcher, and the spec says what is built

**Outcome:** `capture-url` and `capture-arxiv` refuse a host that a fetcher other than theirs holds exclusively, in two ways:
- **an address, or the `--api-base` or `--pdf-base` of `capture-arxiv`, on such a host** is refused with a `KbError` before any request,
  and nothing is recorded, as for any refused address today;
- **a redirect hop to such a host** is refused, and the book is recorded `failed`, as a refused redirect is recorded today.

`fetchers.md` marks what is built.
**Dependencies:** A.
**Affected areas:**
- `engine/kb/capture_url.py` (an optional hop check in the redirect handler and before the lookup);
- `engine/kb/capture_arxiv.py` (the check passed on to its fetches, and asked about its two bases first);
- `engine/kb/__main__.py` (the two commands pass the registry's check);
- `engine/tests/test_capture_url.py` and `engine/tests/test_capture_arxiv.py` (new tests only);
- `docs/specs/fetchers.md`.

**Steps:**
1. Write the tests first, with a test registry as in B:
   - an address on the held host is refused before any request and leaves no book, including written with a trailing dot or a
     non-ASCII spelling;
   - a base of `capture-arxiv` on the held host is refused the same way;
   - a redirect to the held host is refused, and the book is recorded `failed`;
   - with no check given, the captures behave exactly as today.
2. Add an optional `hop_check` argument to `capture_url.capture` and `fetch`. It is passed to `make_redirect_handler` and asked about
   the address first. Add it to `capture_arxiv.capture` and `_get`, which ask it about the two bases before any request, next to
   `require_allowed`.
3. Have `__main__` run the two commands through the registry, as pinned names of one fetcher each (`fetchers.md`, "The callers"):
   - `capture-url` takes the `web` fetcher from the registry by name, and `capture-arxiv` takes the `arxiv` fetcher;
   - each calls that fetcher's `capture` with the registry's hop check for it.

   They do not dispatch by claim, so they keep today's route. A test holds that `capture-url` of a GitHub repository root still takes
   the page, and of an arXiv abstract address still takes the abstract page. Choosing the fetcher by claim is the owner's new command
   (`capture-by-address`).
4. Add `[builder]` lines to `fetchers.md` for the registry, the three fetchers and the check, with the files that build them.
5. Run the verification.

**Verification:** `test_capture_url`, `test_capture_arxiv`, `test_capture_policy`, `test_fetchers`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers#C`.

## Verification for the plan as a whole

After the copy to main, run once the union of the increments' tests: `test_fetchers`, `test_crawlfetch`, `test_crawlworks`,
`test_crawlrefetch`, `test_capture_url`, `test_capture_arxiv`, `test_capture_repo` and `test_capture_policy`. The copy is the input that
changed. Each increment's own run stands for its worktree commit.

No wider run is named:
- `crawlrefetch`, `crawlworks` and `agenttopics` are the other readers of what changes. The first two have their tests in the union.
- `agenttopics` reads `REASONS`, which gains a reason only when a fetcher holds a host, and none does in this plan.

## Risks and sensitive actions

- **The crawl approval is voided** by the engine change. The owner runs `crawl-approve` in a terminal after the copy to main, once for
  the whole plan. Until then the crawl does not run.
- **A changed choice of route in the crawl** would fetch an address another way than today, for example a repository as a page. The
  existing crawl tests and the claim tests of A guard it. The order is chosen so that no address changes route.
- **The hop check touches a network boundary.** It runs before the policy's own check in every crawl fetch.
  - A fault that refuses every hop shows at once as rejections.
  - An exception in it is a refusal in both paths: the client treats an exception in a check as a refusal, and the owner's opener
    turns one into a failed fetch.
  - **It works on host names only.** A redirect to the held site's IP address, or to another name for the same server, is not caught.
    The site fetcher's plan has to deal with that before it relies on a held host. A security review is the owner's call there, when a
    host is first held.
- No request leaves the machine in the tests, and no commit is pushed.

## Review record

- **Reviewer agent, round 1 of 3 (2026-12-24): 2 blocking and 11 non-blocking findings. All 13 were applied.**
  - **Applied, blocking:**
    - the contract now declares what the spec names, and defers storing the name in the source record;
    - the injected captures reach the fetchers through an override, and otherwise the module attribute is looked up at call time.
  - **Applied, non-blocking:**
    - per-fetcher preparation, the held key and the duplicate rule, so the crawl has no branch on a fetcher's name;
    - today's route described in full, step 6 included;
    - the page route keeps no `adoptable` check;
    - the new reason is tested before `_blocked`, and is in `REASONS` and request news;
    - held hosts are compared in canonical form and fail closed, and the limit of names only is stated;
    - `choose` checks held hosts first;
    - `capture_arxiv` and its two bases are covered;
    - C's outcome is split between a refused address and a refused hop;
    - the other readers are named, and `test_crawlrefetch` is added;
    - `MAX_ARXIV_ID` moves with `_arxiv_id`, and the package imports nothing from `crawlfetch`;
    - the repository route has a hop test.
- **Codex (`ask-codex`, profile standard, model gpt-5.6-terra), round 1 of 3 (2026-12-24): 2 major findings.**
  - **R1-F1, applied:** each fetcher declares its own limits, which the caller tightens to with `apply_limits`. `contacts` is enforced by
    the hop check, with tests. Only `needs` stays deferred, since no fetcher has one.
  - **R1-F2, applied:** the two owner commands now run through the registry, as pinned names of the `web` and `arxiv` fetchers, as
    `fetchers.md` says. A test holds that they keep today's route. Dispatch by claim stays with `capture-by-address`.
- **Codex, round 2 of 3 (2026-12-24): 2 major findings.**
  - **R2-F1, rejected:** storing the fetcher's name in every source record. A plan may build part of a spec, and this one names the
    later plan that builds it. Adding a key to the source record changes what every book records, and the card's source keys read it.
    That is outside a plan whose goal is that nothing visible changes.
  - **R2-F2, applied:** each fetcher declares its content types, and the caller's types are cut to them. A test holds the declarations
    against the capture modules.
- **Codex, round 3 of 3 (2026-12-24, model gpt-6.1-sol): 1 major finding.**
  - **R3-F1, applied:** the rejection of a row whose source is `arxiv` now runs only when the choice falls to the general fetcher. A
    repository root keeps its precedence, with a regression test. This fix had no review round of its own.
- **The owner extended the review by one round** (bound 4 of a ceiling of 5).
- **Codex, round 4 of 4 (2026-12-24, model gpt-6.1-sol): no findings.** The review converged: the latest revision deals with the open
  routing finding and stays aligned with the candidate and the specs.
- **Outcome:** converged. Across the reviewer agent and Codex, 17 findings were raised: 16 applied and 1 rejected (R2-F1, with its reason
  above).

## Deferred work

- A crawl plan key per fetcher, so that the owner's approval turns a new fetcher on. It comes with the first site fetcher.
- **Storing the fetcher's name in the source record of a book**, as `fetchers.md` says. It changes what a book records, so it comes with
  the owner's capture command (`capture-by-address`).
- **Enforcing `needs`**, the reading of an owner's key or contact file. It is declared here and is `None` for all three fetchers, so no
  code would use it yet. The site fetcher enforces it first, and its plan also deals with held hosts reached by IP address.

## Result

Completed on 2026-12-24. The work was built in a worktree, reviewed there increment by increment, and copied to main after a crawl run
had ended and before another began. It is three local commits: A `138c8e8`, B `fc86476`, and C, which also holds this Result.

**Verification as run.** Each run was from the repository root, with `KB_CONFIG_DIR` set to an empty folder, using
`python -B -W error::ResourceWarning -m unittest`.
- **A**, in main: `test_fetchers`, `test_crawlfetch`, `test_crawlrefetch` and `test_capture_repo` passed, 267 tests.
- **B**, in main: `test_crawlfetch`, `test_crawlworks`, `test_crawlrefetch`, `test_fetchers`, `test_capture_url`, `test_capture_arxiv`,
  `test_capture_repo` and `test_capture_policy` passed, 582 tests.
- **C and the plan as a whole**, in main: the union of the increments' tests passed, 590 tests.
- In the worktree, the same set with `test_package` added also passed, 899 tests with 182 skipped. The helper's checks need a workbench
  checkout and were skipped. A direct comparison showed that the helper's copy of the fetch reasons equals `crawlfetch.REASONS`.
- Two lines of noise in the output appear the same on the unchanged main checkout: a `ResourceWarning` about a temporary folder, and a
  `TypeError` in the fake server of `test_webclient`.
- **Test first.** The new tests of B and C were run before the code and failed for the expected reasons. The tests of A were written with
  the code.

**Review.** The reviewer agent reviewed each increment once, with none at its cap.
- **A: no blocking findings.** Applied:
  - a fetcher's own limit now applies when the caller gives none;
  - the content types are cut with no policy too;
  - `contacts` are exact hosts;
  - a declared host with no canonical form fails closed;
  - a test holds that names are unique and that held hosts do not overlap;
  - tests of each fetcher's claim alone were added.

  Not applied: a fetcher's gap raises the policy's default and every site gap, which is tighter than the plan's "on the fetcher's sites".
  No fetcher has a gap yet, so this is left to the site fetcher.
- **B: one blocking finding, applied.** Listing the registry's reasons in `crawlfetch.REASONS` would have put that list out of step with
  its copy in the agents' helper (`package/kb/helper/kb`), which the plan does not change. The registry's reasons are now listed only once
  a fetcher holds a host or limits its contacts (`fetchers.listed_reasons`), which none does. `classify` and request news know them
  either way. This follows the plan's own statement that `REASONS` gains a reason only when a host is held, rather than step 4's
  "add them". Also applied: a test of the bare form of a reason, and the docstring of `make_step`.
- **C: no blocking findings.** Applied:
  - the check reads no host while nothing is guarded, so `capture-url` still takes the host forms that the canonical form refuses, such
    as a label with an underscore. The plan's Goal says nothing visible changes;
  - a non-ASCII test of the owner's path;
  - the docstrings and the spec lines.

**Differences from the plan's text.**
- The capture's signature is `capture(store, ident, address, claim, *, override=None, **kwargs)`: the web and repository captures need the
  address.
- `choose` takes a `prepare` callback.
- `general`, `refusal`, `by_name`, `listed_reasons` and the registry's own reasons are additions.
- In the repository route a hop off GitHub's two shapes is refused by the repository's own check first, as `NO_COMMIT`. The `HELD` test
  of that route therefore holds `codeload.github.com`.

**Not done.** See Deferred work. The owner runs `crawl-approve` in a terminal, because these commits change the engine and the crawl does
not run until then.
