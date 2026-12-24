# One owner command captures any address through the fetchers

Status: Completed
Created: 2026-12-24
Candidate: library-growth#capture-by-address
Specs: fetchers.md, book.md

## Goal

The owner runs `kb capture <address>`, and the fetcher that claims the address takes the source. That can be a web page, a PDF, plain text
or Markdown, an arXiv paper, or a GitHub repository. The result names the fetcher (`docs/specs/fetchers.md`, "The callers"). Like every
fetcher's fetch (`fetchers.md`, "What a fetcher is"), it is refused on a private network, and on any host that the owner's blacklist or the
stored public lists block.

Every version a fetcher files from now on records the fetcher's name in its source (`fetchers.md`, "What a fetcher is"). This was
deferred to this candidate by the plan `2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers`. It changes what a
version records, not what a fetcher fetches.

`capture-url` and `capture-arxiv` stay as they are, so nothing another project runs breaks.

## Scope

- The command `kb capture <address>`, with:
  - its choice through the registry;
  - its limits and its one policy;
  - its check of the owner's blacklist and the stored public lists;
  - its output and exit codes;
  - its section in `engine/README.md`.
- The fetcher's name in the source of each version a fetcher files, through the crawl and through every owner command.
- The lines of `fetchers.md` and `book.md` that say what is built.

## Non-goals

- Requests by address from agents (the candidate `requests-by-address`) and a site fetcher (`site-fetcher-liquipedia`).
- **Refreshing the public lists.** `kb capture` reads the copies the crawl's lists step stored and makes no request for a list. With no
  stored copy, only the owner's blacklist applies, and the output says so.
- Any change to `capture-url` or `capture-arxiv` other than the source field. They keep applying neither list.
- Converting what is captured. `kb process` stays a separate step, as after `capture-url`.
- Keeping an arXiv version named in an address. The arXiv fetcher's claim drops the version, so `kb capture` of `…/abs/<id>v1` takes the
  latest version. `capture-arxiv <id>v1` still takes v1.

## Assumptions and constraints

- Read at commit `ae2d328` on 2026-12-24.

**The registry**
- `fetchers.choose(address, prepare, registry)` gives the first fetcher that claims an address. A held host goes to its holder alone.
- `Fetcher.prepare` takes the caller's limits as an object with the fields `max_bytes`, `timeout`, `total_timeout`, `pdf_bytes`,
  `text_bytes`, `repo_bytes` and `page_bytes`, which `crawlfetch.CrawlLimits` defines.
- A limit that is `None` turns its kind off:
  - the repository fetcher answers `PASS`, so the address goes on to the next fetcher;
  - the arXiv fetcher answers `Rejected("pdf not safe to convert")`, so the address is refused and does not go on.
- `fetchers.apply_limits` and `fetchers.hop_check` apply a fetcher's own limits, contacts and held hosts.

**The captures and the policy**
- `capture_repo.capture` requires `policy`: it fetches only through the shared client (`webclient`). `capture_url.capture` and
  `capture_arxiv.capture` work with one or without. So `kb capture` uses one shared-client policy for every fetcher.
- What that policy does:
  - **Address forms.** It puts addresses in `webaddr.canon_address` form, which refuses some forms that `capture-url` takes: a host
    label with an underscore, and any port other than the scheme's default, such as `:8080`.
  - **Content types.** A response of a type the policy does not take is a refusal and nothing is recorded (`capture_url.py`, the policy
    path). With no policy, `capture-url` records a failed book instead.
- **PDFs and texts.** Without `pdf_max_bytes` or `text_max_bytes`, `capture_url.capture` refuses a PDF or a text, so `capture-url` takes
  HTML pages only.
- **Where the crawl's limits come from.** The crawl's `crawlfetch.build` maps them:
  - a text limit of 0 to `None`;
  - the cap of a request to the larger of the page cap and the PDF cap;
  - a text limit to at most the page cap;
  - each type into the policy only when its kind is on.

  The crawl turns PDFs and repositories off when the memory of a tool cannot be read (`crawlfetch.pdf_limit`). `kb capture` does not, and
  the conversion stage keeps its own limits of memory.
- **What `capture-url` passes.** Its command passes the module's own capture to `Fetcher.capture` with no override.
- **The crawl passes an override even when none was given.** `make_step` passes `capture or capture_url.capture` to `_Run`, and
  `_Run.overrides["web"]` is that value. So the crawl's web captures go through the override path even in production, and arXiv and
  repositories do not.

**The lists**
- The crawl's lists step builds `weblists.Matcher(blacklist, allow, lists_folder, pinned_hosts)` from the crawl plan's keys
  (`crawllists._run`), and its policy's check is `crawllists.address_hook`.
- The matcher reads the owner's blacklist, the allow file and the stored copies of the public lists at once, and makes no request.
- The plan file is `crawl-plan.txt` in the config folder (`__main__.py`, `crawl-approve`). `crawlplan.read_plan` reads it, with the
  spec's default for each key it leaves out.

**The source record**
- A card keeps only the source keys it lists (`card.SOURCE_KEYS`).
- The store checks only that a source is a mapping (`store.add_version`, `store.set_version_source`).
- The other readers of a source ignore a key they do not know: `read._citation`, `catalog.citation_of`, `card-show --agent` and
  `placereview`.
- So a new key `fetcher` changes no card and no check.
- A version that is resumed keeps the source its first try wrote, so a version begun before Increment A and finished after it has no
  `fetcher`.

**Tests**
- The crawl's tests pass their own captures, and every such fake takes `**kwargs`. No test asserts a whole source.
- A test's local server listens on a random port, which the canonical form refuses. So the tests of `kb capture` use the fake network of
  `test_webclient` (`Net`), as `test_capture_policy` does.
- Tests run with `KB_CONFIG_DIR` set to an empty config folder and never read the owner's config. No test makes a request off the
  machine.

**Engine edits**
- Engine edits void the crawl approval: its fingerprint covers every file under `engine/kb/`.
- The work is built in a worktree and copied to main in one sitting while no crawl run is in progress. The owner runs `crawl-approve`
  once after the last increment.

## Completion criteria

1. `kb capture` takes each of these through the fetcher that claims it, on the fake network of the tests:
   - a web page, a PDF and a Markdown file;
   - a GitHub repository root;
   - an arXiv address, with its capture replaced.

   It prints one JSON line with `fetcher` and the capture's own fields. The exit codes:
   - 0 on `filed`, `held` or `duplicate`;
   - 1 on `failed`, a fetch that ended with a reason recorded in the book;
   - 2 on a refusal, before or during the fetch, with nothing recorded.
2. These are refused with exit 2 and no request:
   - an address on a host that a test registry's fetcher holds and does not take. The same registry also refuses a redirect to that
     host;
   - a host on the owner's blacklist, or on a stored public list;
   - a private address without `--allow-private`;
   - an address with no canonical form.
3. A version filed by a fetcher records `fetcher` in its source: through the crawl's real captures, `kb capture`, `capture-url` and
   `capture-arxiv`. A version filed through a capture that a test passes in does not, and the existing tests pass with no change to what
   they assert.
4. `engine/README.md`, `fetchers.md` and `book.md` say what is built.

## Increments

### Increment A — The fetcher's name in the source of what it files

**Outcome:** each version a fetcher files has `"fetcher": "<name>"` in its source, through the crawl and the owner commands. Nothing else
in a book changes.
**Dependencies:** none.
**Affected areas:**
- `engine/kb/capture_url.py`, `engine/kb/capture_arxiv.py` and `engine/kb/capture_repo.py`: an optional `fetcher` argument, written into
  the source when it is given;
- `engine/kb/fetchers/__init__.py`: `Fetcher.capture` passes `fetcher=self.name` when no override is given;
- `engine/kb/crawlfetch.py`: `_Run.overrides` holds the captures a caller passed in, and `None` for one not given; and `_Run.say`
  writes the chosen fetcher's name on the `fetch` line of a candidate once a fetcher is chosen;
- `engine/kb/crawllog.py` and `engine/kb/crawlstatus.py`: an eleventh log field, `fetcher`, after `seconds`. It is `null` where no
  fetcher applies, and it is a name from the registry, never a server's text. The status reader accepts it as a short text and
  passes it on. `engine/tests/test_crawllog.py` and `engine/tests/test_crawlstatus.py`: new tests, and the existing checks of the
  log's form expect the eleventh field (the list of the spec's fields, and the whole of a written line). Any other existing check of
  the fields of a whole log line, such as the contract test of `engine/tests/test_crawlrun.py`, also expects it. No other existing
  assertion changes;
- `docs/specs/population.md`: the field in the list of the log's fields;
- `engine/tests/test_fetchers.py`, `engine/tests/test_capture_url.py`, `engine/tests/test_capture_arxiv.py`,
  `engine/tests/test_capture_repo.py` and `engine/tests/test_crawlfetch.py`: new tests only;
- `docs/specs/book.md`: one line in "Versions".

**Steps:**
1. Write the tests first.
   - **Named:**
     - a page, a PDF, a text, an arXiv paper and a repository filed through their fetcher record its name in the version's source;
     - a crawl step made with no capture passed (`make_step()`, with the network faked under it) files a page whose source has
       `"fetcher": "web"`;
     - the crawl log's `fetch` line of a candidate that a fetcher took, filed or failed, carries its name, and a line written before a
       fetcher is chosen carries `null`;
     - the log writes the field in its place after `seconds`, and `crawl-status` reads a line with it and an older line without it.
   - **Not named:**
     - the same captures called directly, with no name, write the source exactly as before;
     - a capture that a caller passes in is not given the name;
     - a failed capture's source does not carry it.
2. Add `fetcher=None` to the three captures. When it is given, the key is written in the source of a version that is filed, on the first
   try. A resumed version keeps the source it has.
3. Have `Fetcher.capture` pass `fetcher=self.name` to its module's capture, and not to an override.
4. In `crawlfetch.make_step` and `_Run`, keep the module's own capture for `self.capture`, as today, and put in `overrides` only what the
   caller passed. The web fetcher then calls its own capture, with the name, when none was passed.
5. Add `fetcher` to the log's fields in `crawllog` and `crawlstatus`, and have `_Run.say` pass the chosen fetcher's name.
6. Add the line to `book.md` and the field to the log's list in `population.md`.
7. Run the verification.

**Verification:** `test_fetchers`, `test_capture_url`, `test_capture_arxiv`, `test_capture_repo`, `test_capture_policy`,
`test_crawlfetch`, `test_crawlworks`, `test_crawllog`, `test_crawlstatus`, `test_card`. The crawl's tests pass through both the captures passed in and the real ones. The card's
tests show that the new key changes no card. Once, because the new field is on every log line and any test that checks a whole line
could see it: the crawl test modules that read the log, `test_crawlbooks`, `test_crawlcards`, `test_crawlchain`, `test_crawldays`,
`test_crawlguard`, `test_crawlidle`, `test_crawlrun`, `test_crawlmove`, `test_crawljudge`, `test_crawlrefill`, `test_crawlsoak`,
`test_crawlreport`, `test_crawlshelves` and `test_crawlsteps`.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-24-one-owner-command-captures-any-address-through-the-fetchers#A`.

### Increment B — `kb capture <address>`

**Outcome:** the owner's command chooses the fetcher by its claim and captures through it under one shared-client policy, which checks
the owner's blacklist and the stored public lists on every hop. Its output and exit codes are as stated in completion criterion 1, and
the README documents it.
**Dependencies:** A, for the name in the source.
**Affected areas:**
- `engine/kb/fetchers/__init__.py`: the limits type `CallerLimits`, moved from `crawlfetch.CrawlLimits`, which stays as its name there;
- `engine/kb/crawlfetch.py`: the alias only;
- `engine/kb/weblists.py`: the read-only method `Matcher.stored_lists()`, and `engine/tests/test_weblists.py`: its test;
- new `engine/kb/capture_any.py`: the command's work;
- `engine/kb/__main__.py`: the subcommand;
- new `engine/tests/test_capture_any.py`;
- `engine/README.md`;
- `docs/specs/fetchers.md`.

**Steps:**
1. Write `test_capture_any` first, on the fake network of `test_webclient` (`Net`) and a temporary library.
   - The arXiv capture is replaced by a recording one, since arXiv is off the machine.
   - The command is called in process (`kb.__main__.main`). A test that needs a test registry or lists calls `capture_any.capture`.
   - **Each kind is taken by its fetcher.**
     - A page, a PDF and a Markdown file are taken by `web`.
     - A repository root is taken by `github-repo`.
     - An arXiv address is taken by `arxiv`.
   - **The output and exit codes.**
     - Each run prints `fetcher`.
     - The exit codes are as in completion criterion 1. A second run of the same address is `held`.
     - A response of a type that is turned off (a PDF with `--pdf-max-mb 0`) is refused with exit 2, and no book is made.
   - **Refusals with no request,** each with exit 2:
     - an address on a host that a test registry's fetcher holds and does not take;
     - a redirect to that host;
     - a host on a test blacklist;
     - a host on a test stored public list;
     - a private address without `--allow-private`;
     - an address with a port that is not the default;
     - any address while the stop file is present.
   - **Lists and pacing.**
     - With no stored copy of a public list, the output carries `"lists": "owner blacklist only"`; with one, it does not.
     - With a test pacer and a test plan, the gap of a capture is the plan's `min_gap_s`, and an arXiv capture's is `min_gap_arxiv_s`.
   - **Limits.**
     - With `--pdf-max-mb 0`, an arXiv address is refused with the arXiv fetcher's reason.
     - With `--repo-max-mb 0`, a repository root is taken by `web` as a page.
     - A PDF larger than the page cap but within the PDF cap is filed.
2. Move the limits type into `fetchers` as `CallerLimits`, and keep `crawlfetch.CrawlLimits` as the same type.
3. Write `capture_any.capture(store, ident, address, *, index_root, plan, limits, allow_private, matcher, registry=None, pacer=None)`.
   `index_root` is the library's index root, which the command takes from `config.load()` as the other commands do. `plan` is the crawl
   plan as `crawlplan.read_plan` gives it. `pacer` replaces the shared one in tests.
   1. Put the address in canonical form, else refuse it with a `KbError`.
   2. `choose` its fetcher with `prepare(limits, {}, False)` and the given registry. A `Rejected` answer, or no fetcher, is a `KbError`
      with its reason.
   3. Build one `webclient.Policy`:
      - the generic user agent, whatever the plan's `user_agent` says, as `capture-url` sends, and `allow_private`;
      - the plan's pacing, as `crawlfetch.build` sets it: `min_gap_s` and `jitter` as its gap, and `min_gap_arxiv_s` as the site gap of
        `arxiv.org`, on the shared pacer, so a capture keeps the crawl's per-site spacing (`fetchers.md`, "What a fetcher is");
      - the matcher's suffixes;
      - types as `crawlfetch.build` sets them: pages, then text and PDF only when their limit is on;
      - as its check, `hop_check` for the chosen fetcher, with the same registry, wrapping `crawllists.address_hook(index_root, matcher)`.
        That check also refuses every hop while the stop file is present.
   4. Apply `apply_limits` and call `Fetcher.capture` with `auto_filed=False`.
   5. Return the capture's dict with `fetcher` added.
   6. A `webclient.Refused` from the capture is a `KbError` with the refusal's text. That text is already cleaned and cut by the client.
4. Add the subcommand, `kb capture <address> [--allow-private] [--page-max-mb N] [--pdf-max-mb N] [--text-max-kb N]
   [--repo-max-mb N] [--timeout S] [--total-timeout S]`.
   - **What it reads.** The command reads the crawl plan file with `crawlplan.read_plan`, or the spec's defaults when the file is
     missing. It takes the plan's `blacklist`, `allow` and `pinned_hosts`, and builds the matcher on the lists folder of the index root.
     A plan, blacklist or allow file that cannot be read is a refusal with exit 2.
   - **No stored copy.** When no stored copy of a public list is found, the output carries `"lists": "owner blacklist only"`. The
     command learns it from a new read-only method, `weblists.Matcher.stored_lists()`, which gives the names of the lists whose stored
     copy was read.
   - **Units.** Sizes are in MiB and KiB, as in the crawl plan.
   - **Defaults,** the assistant's call:
     - a page of 20 MiB;
     - a PDF of 50 MiB;
     - a text of 2,048 KiB, at most the page cap;
     - a repository archive of 50 MiB.
   - **The request cap** is the larger of the page cap and the PDF cap, as in `crawlfetch.build`.
   - **A value of 0** for a PDF, a text or a repository becomes `None` and turns that kind off. A repository root then goes to `web` as a
     page, and an arXiv address with PDFs off is refused.
5. Document the command in `engine/README.md`, in a section before "Capturing a web page", including:
   - the forms it refuses that `capture-url` takes;
   - that a repository root the library already holds as a page is answered `duplicate`;
   - that an arXiv version in an address is dropped.

   Add a `[builder]` line to `fetchers.md`.
6. Run the verification.

**Verification:** `test_capture_any`, `test_fetchers`, `test_crawlfetch` (for the moved limits type), `test_crawllists`,
`test_weblists`, `test_capture_url`, `test_capture_repo`, `test_capture_policy`.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-24-one-owner-command-captures-any-address-through-the-fetchers#B`.

## Verification for the plan as a whole

After the copy to main, run the union of the increments' tests once: `test_capture_any`, `test_fetchers`, `test_capture_url`,
`test_capture_arxiv`, `test_capture_repo`, `test_capture_policy`, `test_crawlfetch`, `test_crawlworks`, `test_crawllists`, `test_weblists`,
`test_crawllog`, `test_crawlstatus` and `test_card`.
The copy is the input that changed, and each increment's own run stands for its worktree commit.

No wider run is named. The card reads the source field, and its tests are in the union. The other readers of a source ignore a key they
do not know (Assumptions).

## Risks and sensitive actions

- **The crawl approval is voided** by the engine change. The owner runs `crawl-approve` in a terminal after the copy to main. The crawl does
  not run until then.
- **A new command makes requests.**
  - In the tests every request goes to the fake network, and the arXiv capture is replaced.
  - The command checks the owner's blacklist and the stored public lists on every hop.
  - Nothing stops an agent with a shell from running it, as with `capture-url` today. It takes PDFs, texts and repositories, which
    `capture-url` does not, but it is held to the same lists and the same per-site pacing as the crawl, so it is no route around them.
    The agent bounds and the crawl's day caps do not apply to it.
- **Owner-run PDFs and repositories are filed even where the memory of a tool cannot be read.** Their conversion may then fail, and the
  book stays unconverted with the reason. That is the owner's to judge when they run `kb process`.
- **A repository root the library already holds as a page** (from `capture-url`) is answered `duplicate`, and the archive is not taken.
  The README says so.
- **The crawl log gains an eleventh field.** Its own reader, `crawl-status`, is changed and tested with old and new lines. No other
  reader of the log is known in this repository or in the agents' helper.
- **The source of every new version gains a key.** The card's tests guard what a card keeps. A program outside the engine that reads
  version files strictly would see the new key; none is known.
- No commit is pushed.

## Review record

**Round 1, the reviewer agent (read-only), 2026-12-24.** 2 blocking findings and 8 others, plus one question. All were applied in this
text before approval.
- **Blocking, applied:**
  - **The crawl's real web captures went through the override path,** so they would never have recorded the fetcher. `crawlfetch.py`
    joins Increment A, with a crawl-level test.
  - **The test server's random port is refused by the canonical form.** The tests use the fake network of `test_webclient` instead.
- **Not blocking, applied:**
  - turning a kind off: 0 becomes `None`, arXiv with PDFs off is refused rather than passed on, and the policy's types follow the kinds
    that are on;
  - how the page, PDF and text caps combine, and the units, as the crawl does it;
  - a refusal's text is cleaned rather than fixed, and which refusals are exit 2;
  - the same registry for the choice and the hop check, and how the tests reach it;
  - **the owner's blacklist and the public lists,** which `fetchers.md` asks of every fetcher's fetch. The command now checks both,
    from the stored copies, so the plan follows the spec rather than changing it. This also answers the reviewer's question whether the
    command is a route around the lists;
  - the reviewer read Increment A against the roadmap's boundary ("Out, changes to what any fetcher does"). The Goal now says it changes
    what a version records, which the earlier plan deferred here, and not what a fetcher fetches;
  - **edge cases:** a repository root held as a page, an arXiv version dropped, a resumed version keeping its source;
  - `test_capture_policy` in the verification.

**Round 2, Codex (`gpt-5.6-terra`, through the review engine), its round 1 of 3.** 1 blocker and 2 major findings.
- **Applied:**
  - **Pacing.** The policy now takes the crawl plan's gap, jitter and arXiv site gap on the shared pacer, as `fetchers.md` asks, with a
    test.
  - **Where the command's inputs come from.** `index_root` and `plan` are arguments. A read-only `Matcher.stored_lists()` gives the
    lists' status. The stop file and the no-copy output each have a test.
- **Applied on the owner's word:** recording the fetcher's name was outside the candidate's boundary as written. The owner chose to
  widen the boundary rather than split Increment A out. The candidate now takes in the fetcher's name in each version's source, and
  leaves out changes to what any fetcher fetches or how.

**Round 3, Codex, its round 2 of 3.** 1 major finding, applied: `fetchers.md` also asks that the name be shown in the logs. Increment
A now adds a `fetcher` field to the crawl log, which the crawl's `fetch` lines fill and `crawl-status` reads, with tests of old and new
lines. The owner's command prints the name in its own output (Increment B).

**Round 4, Codex (`gpt-6.1-sol`), its round 3 of 3.** No findings: the review converged.

## Deferred work

- Retiring `capture-url` and `capture-arxiv` in favour of `kb capture`, once no other project calls them.
- Keeping the arXiv version named in an address, in the arXiv fetcher's claim.
- Taking a repository's archive when the library holds its root only as a page.

## Result

Completed on 2026-12-24. The work was built in a worktree, reviewed there increment by increment, and copied to main after a crawl run
had ended and before another began. It is two local commits: A `344c038`, and B, which also holds this Result.

**Approvals.** The plan was approved three times on the owner's word. The second and third approvals changed only Increment A, as
implementation showed two gaps:
- the existing checks of the log's form had to expect the new field;
- an existing contract test in `test_crawlrun` checks the fields of a whole log line, so it had to change too, and Increment A's
  verification gained a once-only run of the crawl test modules that read the log.

**Verification as run.** Each run was from the repository root, with `KB_CONFIG_DIR` set to an empty folder, using
`python -B -W error::ResourceWarning -m unittest`.
- **A, in the worktree:** its verification passed, 1136 tests, and again after the review fixes, 1137 tests. The once-only run of the
  14 crawl test modules that read the log passed, 1341 tests. That run found the `test_crawlrun` contract test, which was then
  updated; no other check of a whole line exists.
- **A, in main:** its verification with `test_crawlrun` added passed, 1265 tests.
- **B, in the worktree:** its verification passed, 636 tests, and again after the review fixes, 639 tests.
- **The plan as a whole, in main:** the union of the increments' tests passed, 1330 tests.
- The tests of A were written first and failed for the expected reasons: an unknown keyword, a missing `fetcher` key, and the old field
  lists.
- The tests of `test_capture_any` were written after a first draft of `capture_any.py`, not before. To show they can fail, three broken
  copies of the module were run:
  - with no lists hook, four tests failed (the blacklist, the stored list, a redirect to a blacklisted host, the stop file);
  - with every type on, the test of a turned-off type failed;
  - with the plan's gap ignored, the pacing test failed.

  The URLhaus test added in review was written first and failed.

**Review.** The reviewer agent reviewed each increment once, with none at its cap.
- **A: one blocking finding, applied after the third approval.** `test_crawlrun`'s contract test still expected the ten-field line.
  Also applied:
  - a test that every fetcher's name has the form the log takes, since a name outside it would stop every crawl run, and a spec line
    stating the form;
  - the field is described as the fetcher chosen for a candidate, since it is set once a fetcher is chosen, whatever the outcome;
  - a stale docstring in `crawlstatus`;
  - an arXiv test that could pass without checking anything;
  - a `book.md` sentence: a crash between writing the source and filing the payload can leave `fetcher` on a version whose next try
    fails, as `sha256` already can.
- **B: one blocking finding, applied.** `kb capture` did not check the URLhaus URLs that the crawl keeps. It now loads them from their
  saved state when the plan turns URLhaus recent mode on, reading no key and asking nothing of URLhaus, with a test of each case. Also
  applied, as lines in the README:
  - the pacing spaces the requests of one run only, and waits neither for a crawl running at the same time nor for another run of the
    command;
  - the command reads the current plan and allow file, not the copies `crawl-approve` approved.

**Differences from the plan's text.**
- **Risks overstates the pacing.** It says the command is held to "the same per-site pacing as the crawl, so it is no route around
  them". That holds for the lists, the stop file and the held hosts on every hop. The pacing holds only within one run of the command,
  as the README now says.
- **No plan file.** When there is no `crawl-plan.txt`, the command looks for the blacklist and the allow file in the config folder
  (`config.config_dir()`). The spec's defaults name a path under the home folder, which a test with its own config folder would
  otherwise read. A plan file with no `[files]` section still takes the spec's defaults. In normal use the two are the same file.
- **The override check.** The crawl's web capture is treated as no override by an identity check in `_Run` (`capture is
  capture_url.capture`), rather than in `make_step`. The effect is what step 4 asks.
- **`stored_lists()`** names the public block lists in use (the Public Suffix List is not one).
- **A plan file that opens and then fails on read** raises `OSError`, which exits 1 rather than 2. Only an error of the disk can do that.

**Not done.** See Deferred work. The owner runs `crawl-approve` in a terminal, because these commits change the engine and the crawl does
not run until then.
