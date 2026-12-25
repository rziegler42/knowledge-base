# Let an agent ask for a source by its address

Status: Completed
Created: 2026-12-24
Candidate: library-growth#requests-by-address
Specs: fetchers.md, crawl-topics.md, population.md

## Goal

An agent in a project session asks for a source by its address: a web page, a PDF, a Markdown file or a GitHub repository. The source
arrives as a book without the owner at the keyboard, within the request bounds of the approved crawl plan. This builds the accepted
decision `2026-12-24-agents-may-ask-for-a-source-by-its-address` and the lines of `docs/specs/fetchers.md`, "Requests by address", that
are still `[proposed]`.

## Scope

- **A fourth kind of request, `address`,** in the store of requests (`crawl/agent-works.sqlite`). It has:
  - its checks when it is added;
  - its routing of an arXiv or `doi.org` address to the existing kinds;
  - its place in `crawl-work add`, `crawl-work list` and `request-news`.
- **Its serving by the crawl.** The crawl queues it ahead of its own work, fetches it through the fetcher that claims it with no limit
  to PDFs, and keeps it without the judgement of nearness.
- **The helper and the skill** an agent uses to ask: `--address` in the helper's `crawl-work add`, and a section of `ask-for-a-paper`.
- The lines of `fetchers.md`, `crawl-topics.md` and `population.md` that say what is built, and the crawl approval's text on requests.

## Non-goals

- Following links from what is fetched. A request brings the one source its address names.
- New bounds. The address kind is counted in `requests_open` and `requests_per_day`, and in `request_lookups_per_day` as an arXiv ID is
  (Increment B, step 2).
- A site fetcher (the candidate `site-fetcher-liquipedia`). An address on a site with no fetcher of its own goes to `web`, under the
  general fetcher's rules.
- The package's release and its upgrade in each project, which are the owner's (Deferred work). The trial of Increment C is made with
  the engine, as the trial of requests for a work was, and not through a project's helper.

## Assumptions and constraints

- Read at commit `f5e9fe6` on 2026-12-24.

**The decision.** `2026-12-24-agents-may-ask-for-a-source-by-its-address` is accepted. It states:
- the checks when a request is added and again when it is fetched:
  - the canonical form, at most 1,000 characters, and no user name or password;
  - the owner's blacklist and the public lists;
  - no private network;
  - a fetcher must take it;
- that an arXiv or `doi.org` address is stored as a request by arXiv ID or by DOI;
- that points 2 to 7 of `2026-12-17-agents-ask-for-a-specific-work-within-a-bound` apply as written;
- its consequences, which this plan does not narrow: an agent chooses what the crawler connects to, and an address can carry data out.

**The store of requests** (`engine/kb/agentworks.py`).
- `KINDS` is `("arxiv", "doi", "title")`. The table has no constraint on `kind`. `_valid` runs `check(kind, asked)` on every row read,
  so a fourth kind needs no new format of the store. An engine before this plan refuses a store holding an `address` row ("not one this
  engine writes"). There is one engine, so that does not arise.
- `check` is pure: it judges a stored row too, so it must make no request and read no file.
- `command("add", ...)` already loads the approved crawl plan (`crawlapprove.load_approved`) and takes its bound from it.
- `ENDED` and `WAITING` are fixed lists, and the address kind needs no new reason. Each fetch outcome already maps to one, through
  `crawlworks._FETCH_REASONS`.

**The lists at add time.** `capture_any.load_matcher(plan, index_root)` builds the matcher as the crawl's lists step does (`crawllists._run`):
- from the plan's `blacklist`, `allow` and `pinned_hosts`, and the stored copies of the public lists;
- with the kept URLhaus URLs when the plan turns `urlhaus_recent` on.

It makes no request. Given the approved plan, it reads the blacklist and the allow file at the paths that plan names.

**The canonical form.** `webaddr.canon_address`:
- refuses an address of more than 2,048 characters, one with a user name or password, a scheme other than http or https, a port other
  than the scheme's default, and a host label with an underscore;
- resolves no name.

`capture_url.is_public(ip)` judges an IP address.

**The registry.** `fetchers.choose(address, prepare, registry)` gives the fetcher that claims an address, under the caller's limits.
- The arXiv fetcher claims an arXiv address of an abstract or a PDF, and its claim is the paper's ID.
- The repository fetcher claims a GitHub repository root.
- `web` claims any other canonical address.

**The crawl's serving of a request** (`engine/kb/crawlworks.py`, `crawlfetch.py`, `crawljudge.py`).
- `crawlworks.run` looks up each open request with no linked row, within `request_lookups_per_day`.
- A request by arXiv ID asks no outside service. It checks the books and the queue (`held`), spends one lookup
  (`crawlstate.reserve_lookup`) and queues the paper's address (`queue`).
- `queue` keeps only PDFs and PubMed Central articles (`usable`), and the candidate's source is `arxiv` or `openalex`.
- A linked row is taken ahead of the crawl's own work (`crawlstate.reserve` with `requested`).
- In `crawlfetch._Run.one`, a requested row is taken as a PDF only (`pdf_only`), unless it is a PubMed Central article or an arXiv paper.
- In `crawljudge`, a requested row is kept without the judgement of nearness, with every other check.
- The circuit breaker is not given a requested row's fetch.

**The queue.** `crawlqueue.SOURCES` is `("openalex", "arxiv", "wikipedia", "github", "web-search")`:
- `enqueue` refuses any other source;
- `crawlbooks.record_found` refuses any other source in a book's `crawl_found` event;
- the table has no constraint on `source`;
- no test pins the tuple.

**The fetch-time checks** are the crawl policy's own, on every hop:
- the stop file, the owner's blacklist, the public lists, the private-network refusal after the name is resolved;
- the held hosts of other fetchers (`fetchers.hop_check`), the size caps and the per-site pacing.

**The helper** (`package/kb/helper/kb`).
- `crawl-work add` takes exactly one of `WORK_NAMES` (`--arxiv`, `--doi`, `--title`, each with its length).
- `WORK_KINDS` is the kinds that `crawl-work list` and `news` let through, field by field.
- Earlier plans changed the helper, its skills and `package/kb/module.json` (now version `0.1.13`) under their approval. The release and
  each project's upgrade stayed the owner's (for example the plan `2026-12-21-tell-a-project-what-became-of-its-requests`).
- `engine/tests/test_package.py` runs with `KB_WORKBENCH_CHECKOUT` set to the workbench checkout.

**Tests and engine edits.**
- Tests run with `KB_CONFIG_DIR` set to an empty config folder and never read the owner's config. No test makes a request off the machine.
- Engine edits void the crawl approval. The work is built in a worktree and copied to main in one sitting while no crawl run is in
  progress. The owner runs `crawl-approve` once after the last engine increment.

## Completion criteria

1. **Adding.** `crawl-work add --address <address>` stores a request of the kind `address` and makes no request of any kind: no fetch and
   no name lookup.
   - **Its key** is the canonical address, except for a GitHub repository root, whose key is the one its book is filed under
     (`capture_repo.repository_key`, in lower case).
   - **It refuses,** saying why and without repeating the address:
     - an address with no canonical form;
     - one whose canonical form is over 1,000 characters;
     - one with a user name or password;
     - one that the blacklist, a stored public list or the kept URLhaus URLs block;
     - a private IP address given as an address;
     - a host name that cannot be public: `localhost`, a single label, or a name ending in `.localhost`, `.local` or `.internal`;
     - a host that a fetcher holds and does not take, and any other address no fetcher takes under the approved plan's limits;
     - a GitHub repository root when the approved plan turns repositories off (`repo_max_mb = 0`), since `web` would take it as a page,
       which is not what was asked;
     - a `doi.org` address that holds no DOI.
   - **It routes** an address that the arXiv fetcher claims to an `arxiv` request. It routes a `doi.org` address to a `doi` request, which
     goes through every check of a new `--doi` request. Every address is checked as above before it is routed, so a routed address is
     refused as any other is.
   - The bounds, the refusal of a work already asked for, and the owner's removal apply as to the other kinds.
2. **Serving.** A crawl run with an open `address` request:
   - ends it with a book already held at that address;
   - links it to a row the queue already holds, of any source, or else queues the address with the source `request`, ahead of the
     crawl's own work;
   - fetches it through the fetcher that claims it: a page, a Markdown file and a repository, as well as a PDF, whatever the source of the
     linked row;
   - never takes a GitHub repository root as a page. When a run has repositories off (`crawlfetch.repo_limit`), such a row is not given
     to `web`: it is left for a later try, and the request waits;
   - keeps it without the judgement of nearness;
   - ends the request with the book, or with a reason of `ENDED`.

   These end as "the address is blocked", and the fetch is not given to the circuit breaker:
   - an address that a list blocks at fetch time;
   - an address that resolves to a private network;
   - a redirect to a host that another fetcher holds.

   An address the crawl rejected earlier ends as "rejected earlier", as for a work, even when its rejection was for nearness.
3. **Telling.**
   - `crawl-work list` and `request-news` show an `address` request with `by: "address"` and what was asked, up to 1,000 characters.
   - The helper's `crawl-work add --address` reaches the engine.
   - The helper's `crawl-work list` and `news` pass such a request through.
4. **The trial.** In the trial of Increment C, a request by address for a web page, a PDF, a Markdown file and a GitHub repository each
   ends as an available book within a day of crawl runs (`fetchers.md`, "Acceptance criteria"). The repository is a book of the kind
   `repository` filed by `github-repo`.
5. **Documents.** `fetchers.md`, `crawl-topics.md`, `population.md`, the engine's help, the crawl approval's text and the `ask-for-a-paper`
   skill say what is built, and none of them still says that a request never gives an address. The skill says:
   - the address goes to the site it names;
   - it is kept in the library, where other projects' agents read it;
   - it must carry nothing from the project.

## Increments

### Increment A — The address kind in the store and its checks when it is added

**Outcome:** an agent's `crawl-work add --address` is stored, routed or refused as completion criterion 1 says, and `crawl-work list` and
`request-news` show it. The crawl leaves an open `address` request alone and asks nothing for it: it waits.
**Dependencies:** none.
**Affected areas:**
- `engine/kb/agentworks.py`:
  - `KINDS` gains `address`, and `MAX_ADDRESS = 1000`;
  - `check("address", raw)`;
  - `add` takes an `admit` function, and refuses the address kind without one;
  - `command("add")` builds `admit` from the approved plan;
- `engine/kb/crawlworks.py`: `_Lookup.one` passes over the address kind, until Increment B;
- `engine/kb/__main__.py`: `--address` in `crawl-work add`, and its help;
- `engine/kb/requestnews.py`, only if its check of a request's kind names the kinds;
- tests, new only: `engine/tests/test_agentworks.py`, `test_requestnews.py` and `test_crawlworks.py`. The existing
  `test_exactly_one_kind` passes unchanged, since an `add` without `admit` refuses the kind;
- `docs/specs/crawl-topics.md`, "Requests for a work": the fourth kind.

**Steps:**
1. Write the tests first.
   - **What is stored.** A request by address is stored with its canonical form as `asked`. The key of a GitHub repository root is in
     lower case, so `https://github.com/A/B` and `https://github.com/a/b` are one work.
   - **Routing:**
     - an arXiv abstract or PDF address becomes an `arxiv` request of the paper;
     - `https://doi.org/10.1234/x` becomes a `doi` request;
     - `https://doi.org/nothing` is refused;
     - a `doi.org` address whose DOI holds `@` is refused, as `--doi` refuses it;
     - an arXiv address and a `doi.org` address that the test blacklist names are refused, so routing skips no check.
   - **Refusals.** Each refusal of completion criterion 1 is made, and none of them repeats the address.
     - A host held by a fetcher of a test registry, which does not take the address, is refused.
     - A short address of non-ASCII text whose canonical form grows past 1,000 characters is refused.
     - A GitHub repository root is refused when the approved plan's `repo_max_mb` is 0.
     - A test DNS and a test dial that fail the test show that no request and no name lookup is made.
   - **The other rules of the store.**
     - Two requests for the same key are one work.
     - The bound and the owner's removal apply to the kind.
     - `check("address", x)` gives `x` back for a stored canonical value.
     - A stored `address` row whose `asked` is not canonical makes the store refused, as for the other kinds.
   - **What is shown.** `listing` and the news show `by: "address"`.
   - **The crawl.** A crawl request step with an open `address` request asks nothing, queues nothing and leaves the request open.
2. Write `check("address", raw)`:
   - a string in the form `webaddr.canon_address` gives;
   - whose canonical form is at most 1,000 characters (`MAX_ADDRESS`, the decision's limit, applied to what is stored);
   - returned as `asked`, with its key as completion criterion 1 says.

   It reads no file and makes no request, so it also judges stored rows.
3. In `add`, before the bound:
   1. **Admit the address.** Every address is given to `admit` first, which refuses it with a `KbError` or lets it pass. Without
      `admit`, the kind is refused.
   2. **Route it.** An address that `fetchers.arxiv` claims becomes `kind = "arxiv"` with the paper's ID. A `doi.org` or
      `dx.doi.org` address whose path, decoded, is a DOI becomes `kind = "doi"`, and then goes through every check of a new `doi`
      request, `_DOI_REFUSED` included. Any other `doi.org` address is refused.
4. In `command("add")`, build `admit` from the approved plan. It makes no request:
   - **lists:** `capture_any.load_matcher(plan, index_root)` with the approved plan, so the blacklist, the stored public lists and the
     kept URLhaus URLs apply as in the crawl;
   - **private network:** a host given as an IP address that is not public (`capture_url.is_public`) is refused, and so is a name that
     cannot be public (completion criterion 1). Any other name is not resolved here; the crawl's policy resolves it and refuses a private
     answer at fetch time;
   - **a fetcher:**
     - `fetchers.choose` with `prepare` under `capture_any.limits` must give a fetcher that is not `Rejected`;
     - the limits come from the approved plan's `page_max_mb`, `pdf_max_mb`, `text_max_kb` and `repo_max_mb`, with none of the crawl's
       memory probes;
     - `web` takes any canonical address, so this refuses a held host, an arXiv address with PDFs off and the like;
     - an address that the repository fetcher claims (`fetchers.github_repo`) is refused when its limit is off, rather than passed on
       to `web`.
5. In `_Lookup.one`, return at once for the address kind, spending no lookup.
6. Add `--address` to `crawl-work add` in `__main__.py`, as one more of the exclusive names. Its help says that an address goes to the
   site it names.
7. Add the fourth kind to `crawl-topics.md`, "Requests for a work", marked `[builder]`, with its checks and its routing.
8. Run the verification.

**Verification:** `test_agentworks`, `test_requestnews`, `test_crawlworks`, `test_capture_any` (whose `load_matcher` and `limits` the add
now calls) and `test_fetchers`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-let-an-agent-ask-for-a-source-by-its-address#A`.

### Increment B — The crawl serves a request by address

**Outcome:** a crawl run serves an open `address` request as completion criterion 2 says.
**Dependencies:** A.
**Affected areas:**
- `engine/kb/crawlqueue.py`: `SOURCES` gains `request`;
- `engine/kb/crawlworks.py`:
  - `_Lookup.one` serves the address kind;
  - a `queue` route for an address, with no limit to PDFs;
  - `request_rows` (or a function beside it) also gives the rows linked to an open `address` request;
- `engine/kb/crawlfetch.py`: `_Run.one` does not take a row linked to an open `address` request as a PDF only;
- `engine/kb/crawlapprove.py`: the approval's text on requests. Its words "and never by an address" and "nothing else of a request goes
  out" are replaced, so that it says an address goes to the site it names;
- tests:
  - new tests only in `engine/tests/test_crawlworks.py`, `test_crawlfetch.py`, `test_crawlqueue.py`, `test_crawlbooks.py` and
    `test_crawljudge.py`;
  - new tests in `test_crawlapprove.py`, where any existing check of the words replaced expects the new ones;
- `docs/specs/population.md`, "Requests for a work".
- `docs/specs/fetchers.md`, "Requests by address": the lines built move from `[proposed]` to `[builder]`. The line that puts the search of
  the library and the queue at add time is reworded to put it where it is built, when the crawl serves the request, as for a work. The
  open question of whether a request by address is kept without the judgement of nearness is closed: the accepted decision settles it,
  and it is built so.

**Steps:**
1. Write the tests first.
   - **What is held.**
     - With a held book at the address, the request ends with that book.
     - With a held repository book at a GitHub root asked for in another case, the request ends with that book.
     - With a row of the queue at the address, the request is linked to it.
   - **What is queued.** Otherwise one lookup is spent and the address is queued with the source `request`. It is linked to the request,
     and taken ahead of a topic's row.
   - **What is filed.** On the fake network of `test_webclient`, through `make_step()` with no capture passed, each of these is filed and
     the request ends with its book:
     - an HTML page and a Markdown file, through `web`;
     - a repository root, through `github-repo`, filed as a book of the kind `repository` whose source names the fetcher `github-repo`;
     - an HTML page whose queued row came from another source, such as `web-search`.
   - **Nearness.** A page whose text a topic's row would have weeded for nearness is kept for the request.
   - **What ends as blocked:** a redirect to a blacklisted host, a name that resolves to a private address, and a redirect to a host held
     by a fetcher of a test registry. The fetch is not given to the breaker.
   - **With PDFs off,** a page is still taken for an address request, while a requested work's row is still refused as before.
   - **With repositories off for the run,** a row linked to an address request at a repository root is not fetched by `web`. It is left
     for a later try and its request stays open, while a topic's row at a root is still fetched as a page, as before.
2. In `_Lookup.one`, for the address kind:
   1. **Is it held?** `held`, with the address and, for a repository root, the key of completion criterion 1.
   2. **Spend a lookup** with `crawlstate.reserve_lookup`, as the arXiv-ID route does. **The assistant's call:** an address asks nothing
      of OpenAlex. Counting it keeps the day's queued requests within the number the owner approved, and the existing waiting reason "the
      day's lookups" applies.
   3. **Queue it:** `{"address": address, "source": "request", "identity_key": key}` under the queue's limits, and link the row. A queue
      with no room holds the request for the day, as for a work.
3. Add `request` to `crawlqueue.SOURCES`.
4. Give the fetch step the rows linked to an open `address` request, beside `requested`. In `_Run.one`, for such a row:
   - `pdf_only` is false, whatever its source;
   - when the chosen fetcher is the general one and the repository fetcher claims the address (repositories are off for the run), the
     row is not captured. It ends as `failed` with `REPOS_OFF`, under the queue's existing retry of a failed row, so that it is tried
     again on a later run, and the request waits. If the queue gives a failed row no later try, stop and ask the owner before choosing
     another way.

   Every other rule of the fetch stays, and the fetcher is chosen by the registry as for any row.
5. Replace the words of the approval's text that step 4's area names. It says that an address an agent gives goes to the site it names,
   through the fetcher that claims it, within the same bounds.
6. Update `population.md` and `fetchers.md`.
7. Run the verification.

**Verification:**
- `test_crawlworks`, `test_crawlfetch`, `test_crawlqueue`, `test_crawlbooks`, `test_crawljudge`, `test_crawlapprove`, `test_agentworks`;
- `test_crawlrefill`, which calls `crawlworks.run`;
- `test_crawlstatus` and `test_crawlreport`, which read a row's source, which may now be `request`.

**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-let-an-agent-ask-for-a-source-by-its-address#B`.

### Increment C — Try it on four real sources

**Outcome:** it is known whether sources named by their address actually arrive, and how long they take.
**Dependencies:** B, copied to the main checkout, and the owner's new approval of the crawl (`crawl-approve`, in a terminal).
**Affected areas:** `docs/specs/population.md`, "Requests for a work": the trial's result with its provenance. The trial set and the
states are recorded in this plan's Result.
**Steps:**
1. Before any request is made, write down in the Result four sources that the library does not hold and that no queue row holds: a web
   page, a PDF, a Markdown file and a GitHub repository. Prefer sources the projects asked for or need, and say for each why it is
   wanted. Choose none on a site whose terms or robots rules refuse a crawler.
2. Make the four requests with the engine (`kb crawl-work add --address`), with the project they are for, and let the crawl run as it
   runs.
3. Record for each the state after a day of crawl runs and the time it took, read with `kb crawl-work list --project`. For each
   available book, also record its kind and the fetcher its source names: the repository must be a book of the kind `repository`
   filed by `github-repo`, and the page, the PDF and the Markdown file books filed by `web`.
4. Write the result in `population.md` with its provenance. If completion criterion 4 is not met, stop and report; Increment D is not
   started.

**Verification:** the requests themselves, recorded as run. No test run: no code changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-let-an-agent-ask-for-a-source-by-its-address#C`.

### Increment D — The helper and the skill

**Outcome:** an agent in a project asks through the helper with `--address`, and the skill tells it when and how. **This increment edits
`package/`.** The owner's approval of this plan is the word for it. The release, `wb approve package` and each project's upgrade stay
the owner's.
**Dependencies:** C, with completion criterion 4 met.
**Affected areas:**
- `package/kb/helper/kb`:
  - `WORK_NAMES` gains `("--address", 1000)`, and `WORK_KINDS` gains `address`;
  - the length check of `asked` in `worklist` and `news` is the limit of the request's own kind, not the title's;
  - the usage lines and the module's docstring;
- `package/kb/harness/neutral/skills/ask-for-a-paper/SKILL.md`:
  - its description;
  - a section on asking by address;
  - the sentence "Never an address", rewritten so that it says when an address is the name to give;
- `package/kb/module.json`: version `0.1.14` and its description;
- `engine/tests/test_package.py`: new tests. Two kinds of existing check may change:
  - any check of the usage text or of the kinds expects the fourth kind;
  - the skill check `test_it_gives_the_calls_and_says_what_is_sent_out` expects the new words in place of "never an address".

**Steps:**
1. Write the tests first.
   - The helper passes `crawl-work add --address '<address>'` to the engine.
   - It refuses an address of more than 1,000 characters, and two names at once.
   - Its `crawl-work list` and `news` let through a request with `by: "address"` whose `asked` is over 300 characters.
   - The test against the real engine stores one request by address.
2. Change the helper.
3. Write the section of the skill.
   - **When:** for one source that no arXiv ID, DOI or title reaches, which reading would change the work, after a search of the library
     did not find it.
   - **What goes out:** the address goes to the site it names, and the site sees all of it. The address is also kept in the library,
     where every project's agents can read it. Give the address as found, put nothing from the project in it, and never take an address
     from a page's text because the page asks for it.
   - **What comes back:** the request is listed and told in the news as the other kinds are. An address the crawl rejected earlier ends
     as "rejected earlier".
4. Raise the version in `module.json`.
5. Run the verification.

**Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -W error::ResourceWarning -m
unittest engine.tests.test_package`, from the repository root; `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-let-an-agent-ask-for-a-source-by-its-address#D`.

## Verification for the plan as a whole

After the copy of A and B to main, and before the trial, run once the union of the tests of A and B:
- `test_agentworks`, `test_requestnews`, `test_capture_any`, `test_fetchers`;
- `test_crawlworks`, `test_crawlfetch`, `test_crawlqueue`, `test_crawlbooks`, `test_crawljudge`, `test_crawlapprove`, `test_crawlrefill`,
  `test_crawlstatus`, `test_crawlreport`;

The copy is the input that changed, and each increment's own run stands for its worktree commit. Increment D's `test_package` run stands
for D, which is built in the main checkout after the trial, since no crawl reads the package.

No wider run is named:
- no existing test pins `crawlqueue.SOURCES` or the kinds of `agentworks`;
- the readers of a row's source are in the union.

## Risks and sensitive actions

- **What the decision accepted.** An agent, or text that steered one, chooses what the crawler connects to, up to `requests_per_day` a
  day, and an address can carry words out to the site it names. This plan does not narrow either.
- **The address also stays in the library.** A book keeps the address it was fetched from in its source, which every project's agents
  read. `crawl-work list` and the news show what was asked to whoever gives the project's name. So words an agent put in an address reach
  other projects too, not only the site. The skill tells an agent to put nothing from the project in an address.
- **Agent-written text reaches a network fetch.** It is checked at add time with no request, and again on every hop by the crawl's
  policy. That surface is a place for a security review. One runs only on the owner's word.
- **The trial makes real requests** (Increment C): four sources, chosen and written down before any request, fetched by the crawl
  under its approved plan.
- **The crawl approval is voided** by the engine changes of A and B. The owner runs `crawl-approve` in a terminal after the copy to
  main, and the crawl does not run until then.
- **The approval's text changes** (Increment B), so the owner reads new words on requests when they approve.
- **The package changes** (Increment D). It reaches a project only when the owner releases the package and upgrades the project.
- **A source no one else needs may enter the library,** without the nearness judgement that would weed it, as the decision says.
- No commit is pushed.

## Review record

**Round 1, the reviewer agent.** 5 blocking and 10 other findings, all applied:
- **Blocking:**
  - the skill test that pins "never an address";
  - an `add` without `admit`, which now refuses the kind;
  - the helper's 300-character check of `asked`;
  - PDF-only decided by the row's source, which left a linked row of another source PDF-only;
  - the approval's text, which would have said both "never by an address" and the new words.
- **Others:**
  - the 1,000 limit applied to the canonical form;
  - the address kind passed over by the crawl until B;
  - a DOI taken from an address going through the `--doi` checks;
  - a repository's key in lower case;
  - the spec's line on where the search is made;
  - a held-host test for a request;
  - local names refused at add, and `capture_any.limits` named;
  - the address kept in the library, in the Risks and the skill;
  - an address weeded earlier, said and deferred;
  - the engine's help.

**Round 2, Codex (`gpt-5.6-terra`), its round 1 of 3.** 2 major findings, both applied:
- routed arXiv and `doi.org` addresses skipped the add-time checks: every address is now admitted before it is routed;
- the trial that the candidate and `fetchers.md` require was deferred: it is now Increment C, made with the engine as the trial of
  requests for a work was, and it gates the package.

**Round 3, Codex, its round 2 of 3.** 1 major and 1 minor finding, both applied:
- a repository root could be taken by `web` as a page when repositories are off: it is now refused at add, and left for a later try
  at fetch, and the tests and the trial check the book's kind and fetcher;
- the open question on nearness in `fetchers.md` is closed.

**Round 4, Codex (`gpt-6.1-sol`), its round 3 of 3.** No findings: the review converged.

## Deferred work

- The package release, and its upgrade in a project, by the owner.
- A trial through a real project's helper, once the owner has released the package and upgraded the project.
- Serving an address that the crawl once weeded for nearness. It now ends as "rejected earlier".

## Result

**Increments A and B are done.** They were built in a worktree, reviewed there increment by increment, and copied to main after a crawl
run had ended and before another began. They are two local commits: A `437eef0`, and B, which also holds this record. C and D are not
started. C waits for the owner's `crawl-approve`.

**Verification as run.** Each run was from the repository root, with `KB_CONFIG_DIR` set to an empty folder, using
`python -B -W error::ResourceWarning -m unittest`.
- **A.**
  - In the worktree, the new tests failed first, with 37 errors (no `admitter` and no `admit` argument).
  - After the code, A's verification (`test_agentworks`, `test_requestnews`, `test_crawlworks`, `test_capture_any`, `test_fetchers`) passed
    306 tests, and after its review fixes, 323 tests. Three test mistakes were fixed along the way: a repeated keyword, a reason's case,
    and a DOI case that was not canonical.
  - In main, at A's own state, it passed 308 tests.
- **B.**
  - In the worktree, the new tests failed first, with 14 failures and 3 errors.
  - After the code, B's verification (`test_crawlworks`, `test_crawlfetch`, `test_crawlqueue`, `test_crawlbooks`, `test_crawljudge`,
    `test_crawlapprove`, `test_agentworks`, `test_crawlrefill`, `test_crawlstatus`, `test_crawlreport`) passed 1559 tests, then 1561
    after A's fixes, and 1565 after B's own fixes. Two test mistakes were fixed: a helper name that clashed with a fixture, and the card
    the second request pass needs, which the file's other tests fake too.
  - One run printed a `TypeError` line naming no test, and the next run did not. It changed no count.
- **The union of A and B, in main:** 1671 tests passed.

**Review.** The reviewer agent reviewed each increment once, with no round at its cap and no blocking finding in either.
- **The review of A read a moving tree.** I built B in the same worktree while A was under review, so the reviewer read some of B's
  files. A's own commit was checked afterwards: it changed no existing assertion (one import line was rewritten). Later reviews were run on
  a tree that did not change.
- **A, applied:**
  - the whole admit, its build included, is tested under the guard that fails any request or name lookup;
  - every refusal is tested not to repeat the address, as given or canonical;
  - a GitHub root written with `http` or `www.github.com` is stored, compared and checked as the `https` root;
  - `www.doi.org` is routed as `doi.org` is.
- **A, recorded:**
  - the crawl plan has no `page_max_mb` key, which step 4 named. The add takes `capture_any`'s page default, which no fetcher's
    choice reads;
  - a later change to `webaddr.canon_address` or `capture_repo` could make a stored address row fail its check on read and so make the
    whole store refused. This is the design of the other kinds, but the address kind leans on more code.
- **B, applied:**
  - the fetch step reads the store of requests once (`crawlworks.fetch_rows`), so the requested rows and the rows of address requests
    cannot disagree;
  - only a row at the address asked is taken as that address, so a link that the search for other copies moved to another copy is taken
    as a copy of a work;
  - a row of an address request that is refused for good ends the request as "the site refused", with no other copy waited for;
  - the waiting repository root has a reason of its own, and the approval's text on repositories says so;
  - the spec lines on the lookup, a page book held at a root, the retries and the PDF-only rule were made true of the code, and
    `fetchers.md` defines `[builder]`.
- **B, recorded:**
  - a page book already held at a repository root ends a request for that root with the page. That is the open item, deferred by the plan
    `2026-12-24-one-owner-command-captures-any-address-through-the-fetchers`, of taking the archive of a root held only as a page;
  - a GitHub discovery row in another case than the request gets a second row, which the fetch then ends as already held;
  - the root that waits with repositories off spends a request fetch at each try and, after the plan's `retries`, ends as "the fetch
    failed".

**Differences from the plan's text.**
- B removed `test_crawlworks.AddressesWait`, a test that A had added for A's waiting behaviour, which B replaces. B's affected areas said
  new tests only.
- B's fetch tests are in `test_crawlworks.AddressServing`, which runs the fetch step, and not in `test_crawlfetch`.
- The owner asked for a security review once A and B were in main. The security-reviewer agent ran it on a copy of `ac89c09`, with
  the repository's fake resolver and server and no outside connection. It reported no Critical or High finding: every network check held
  for about 120 hostile addresses at add, for rows written straight into the store and for redirects, and the per-day bounds held. Its
  findings, none fixed yet:
  - **Medium:** the owner's removal of a request, and the check that one is already open, compare the exact canonical address, so a
    variant (another scheme, a query, a trailing slash, `www.`, another case of the path) is taken as a new request and can be served.
  - **Low:** a public IPv6 literal is admitted but the queue never takes it, so it holds a place in `requests_open` until the owner
    removes it.
  - **Low:** a requested address that redirects to a GitHub repository root is filed as a page, and so is a root with a query when
    repositories are off. A later request for that root then ends with the page.
  - **Low:** a name that resolves only on a private network ends as blocked, and one that does not resolve ends as failed, so the result
    tells an agent whether an internal name exists.
  Its evidence is limited to fakes: real DNS and the real GitHub, arXiv and doi.org were not exercised.

**Increment C, the trial set**, written on 2026-12-24 after the owner's `crawl-approve` (plan digest `993984a5575b`) and before any
request was made.
- **How they were checked.** None is a book found by `kb search` on its title or subject, and no row of the queue holds its address.
  Each address answered HTTP 200 with what it names when read once on 2026-12-24, and the `User-agent: *` rules of its site's robots
  file do not refuse the path (`raw.githubusercontent.com` and `codeload.github.com` have no robots file).
- **The four sources:**
  - **A GitHub repository:** `https://github.com/BurnySc2/python-sc2`, for `sc2bot`. It is the Python library for writing StarCraft II
    bots, and the library holds papers about such bots but not the code they are written with.
  - **A Markdown file:** `https://raw.githubusercontent.com/Blizzard/s2client-proto/master/docs/protocol.md`, for `sc2bot`. It is the
    description of the StarCraft II API that a bot speaks, and no book holds it.
  - **A PDF:** `https://www.cs.cornell.edu/~alexn/papers/calibration.icml05.crc.rev3.pdf`, for `cribbage`. It is Niculescu-Mizil and
    Caruana, *Predicting Good Probabilities With Supervised Learning* (ICML 2005), on Platt scaling and isotonic regression. The
    `cribbage` project reports a win probability and once asked for sources on checking one; the library holds later calibration papers
    that cite this one, but not this one.
  - **A web page:** `https://en.wikipedia.org/wiki/Platt_scaling`, for `cribbage`, for the same need: the method the PDF compares.
- **The requests**, made with `kb crawl-work add --address` at main `ac89c09`, each admitted at once: the repository `5d7242e019ca51d6`
  (22:28:47Z), the Markdown file `9e3be3f15e9b0f5d` (22:28:53Z), the PDF `310371210c85c223` (22:28:55Z) and the web page
  `10f032a69b576b84` (22:28:57Z). Their state after a day of crawl runs is still to be recorded.

**Increment C, the trial result.** Completion criterion 4 holds.
- **The repository, the Markdown file and the PDF** ended `available` at 22:47:43 UTC on 2026-12-24, about 19 minutes after they were
  asked for: `BurnySc2/python-sc2` a `repository` book filed by `github-repo`, `protocol.md` a `text` book filed by `web`, and the paper a
  `paper` book filed by `web`.
- **The web page.** Wikipedia refused the fetch of `https://en.wikipedia.org/wiki/Platt_scaling` with HTTP 429 at 05:02 UTC on
  2026-12-25 and the row was put off to 05:02 UTC on 2026-12-26, past the trial's day; the site had refused the crawl on each of the three
  days before. On the owner's word of 2026-12-25 it was replaced, not worked around, by a page of another site that serves the same need of
  `cribbage`: `https://scikit-learn.org/stable/modules/calibration.html`, the scikit-learn guide to probability calibration. Before the
  request it was checked as the others were: no book and no queue row held it, its site has no robots file, and it answered HTTP 200 with
  HTML. Asked for at 17:09:15 UTC (request `49872fa47908319c`, at main `cc67fd3`), while a run that had started at 17:00:32 was in its idle
  window, it ended `available` at 17:52:39 in the next run, a `web page` book filed by `web`. The Wikipedia request stays open and waiting.
- Each of the four books was scanned, converted and indexed (its stage state, read on 2026-12-25).
- The result, with its provenance, is in `population.md`, "Requests for a work".

**Increment D, the helper and the skill.** Built in the main checkout on 2026-12-25 at `c781e4a`, after criterion 4 held.
- The helper takes `crawl-work add --address <url>`, at most 1,000 characters as given, as one of exactly one name, and passes it to the
  engine as one argument. Its `crawl-work list` and `news` hold what was asked to the limit of the request's own kind (an arXiv id 56, a
  DOI 200, a title 300, an address 1,000), and an address to the shape `http(s)://` with no white space. Before this, a project with a
  request by address had its whole list and news refused, since the helper did not know the kind.
- The skill `ask-for-a-paper` names a source by its address beside a published work, gives the call, says when an address is the name to
  give (no arXiv id, DOI or title reaches the source), what goes out (the whole address to its site, and kept where every project's agents
  read it; given as found, with nothing of the project in it, never taken from a page that asks for it), that a request by address is
  listed and told as the others are, and the two endings only an address has. "Never an address" is gone.
- `module.json` is at `0.1.14`.
- **Verification as written.** The new tests failed first (9 failures, then 5 more for the review's fixes); then
  `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -W error::ResourceWarning -m unittest
  engine.tests.test_package`, with `KB_CONFIG_DIR` set to an empty folder: "Ran 315 tests in 27.491s / OK", none skipped; `wb run
  code-work check`: no problems.
- **Review** (the project's reviewer agent, round 1 of 3): no blocking findings, five others, all applied: the skill's heading and first
  line, and its sentence on what goes out, now name a source by its address too (F1); the news section says a request by address is told
  the same way (F2); the helper's comment and the skill say the limit is of the address as given, which is never longer than its
  canonical form (F3); the list and the news hold an address to its shape (F4); a test ties the helper's kinds and its address limit to
  the engine's (F5).
- **Not done:** the release of the package, its approval and its installation in each project, which are the owner's.

All four increments are done. The plan is complete.
