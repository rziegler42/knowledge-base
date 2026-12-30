# Fix the crawl's handling of requests in one approval

Status: Completed
Created: 2026-12-30
Candidate: none (small corrections that follow from findings of the reviews of the request plans, checked against the code on 2026-12-30, with the owner's decisions of the same day)
Specs: population.md, fetchers.md, crawl-topics.md

## Goal

The faults that the reviews of the request plans (`2026-12-17-let-an-agent-ask-for-one-specific-paper`,
`2026-12-24-let-an-agent-ask-for-a-source-by-its-address`, `2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address`,
`2026-12-29-fix-five-small-crawl-faults-in-one-approval`) recorded and left are corrected in one change, so that the owner runs
`crawl-approve` once for all of them. When the plan is done:

1. A removed address is matched however it is escaped: an escaped arXiv address routes to its paper, and an escaped non-ASCII
   letter, another case, a decomposed or fullwidth form or a backslash does not get past the removal.
2. A request row that passes every check of the store but one, that `check` now gives another `(asked, key)` than the one stored (as
   after a change of the canonical form), is skipped and counted, and the count is shown in `crawl-status`; such a row is never served.
   A removed row of that kind still vetoes, by its stored form and by the form `check` now gives. Any other fault still refuses the
   whole store.
3. arXiv addresses on the mirror hosts route to the arXiv paper capture.
4. `kb capture` of an arXiv address that names a version captures that version; the crawl still takes the latest, and the identity
   key stays without the version.
5. A request by address ends on a name that does not exist, or that resolves only to addresses that are not fetched, only when that
   answer is a definite one: given at two tries in a row, each while a control lookup of a public name succeeds. **An outage costs
   no try:** a lookup failure of any kind while the control fails is given back (it does not count against the plan's `retries`), so
   a long outage ends no request. A first ending answer does not count against `retries` either, so the second always comes, even with
   `retries` at 1. A temporary failure of the resolver or a lookup that times out, while the control succeeds, is a failed try that
   counts, and the row ends as "the fetch failed" when its tries reach `retries`, as now. A private name and a name that does not exist
   meet the same rule in every case, so the ending tells nothing.
6. An OpenAlex lookup for a request that got no answer at all is held for the day only when its address could not be sent; when the
   network failed, it is asked again at the next run. The holds that follow an answer (an HTTP refusal, or an answer that is not what
   was expected) stay as they are.
7. A paper request refused by its site ends while PDF files stay off, instead of waiting for a mark that is never written.
8. The refill's counts leave out every row a request has set apart, linked or made; a GitHub discovery row in another case is found
   by a request for that repository; a queued landing page no longer sits beside a requested copy of the same work, and a work the
   crawl rejected or held is not fetched again through it.
9. The rows the requests step ends for a variant of a removed address are counted in its log line, and the `crawlstate` docstring
   describes `end_removed` as it is.
10. The rows a requested work queues carry its title, and a book resumed after a stop gets the kind of what it holds.

## Scope

- `engine/kb/agentworks.py` (`_routed`, `loose`, `_compared_path`, `_valid`, `_rows`), `engine/kb/webaddr.py` (the arXiv hosts),
  `engine/kb/fetchers/arxiv.py` and `engine/kb/capture_any.py` (the version of an owner capture), `engine/kb/crawlstatus.py` (the
  skipped request rows), `engine/kb/capture_url.py` (`resolve_checked`, `_resume`), `engine/kb/webclient.py` (the lookup's deadline),
  `engine/kb/crawlcopies.py` (`_place`), `engine/kb/crawlfetch.py` (`classify`, `outcome`, the control lookup),
  `engine/kb/srcopenalex.py` (`_fetch`, `SourceRefused`), `engine/kb/crawlworks.py` (`ask`, `_refused`, `_outcome`, `_Lookup.row_of`,
  `_Lookup.held`, `_Lookup.queue`, `run`, `_end_vetoed`), `engine/kb/crawlrefill.py` (the `works` log line), `engine/kb/crawlstate.py`
  (`takeable_count`, `made_queued` or a function beside it, the module docstring), `engine/kb/discover.py` (the two queue counts).
- Their tests: `test_agentworks.py`, `test_webaddr.py`, `test_fetchers.py`, `test_capture_any.py`, `test_crawlstatus.py`,
  `test_capture_url.py`, `test_webclient.py`, `test_crawlcopies.py`, `test_crawlfetch.py`, `test_srcopenalex.py`, `test_crawlworks.py`, `test_crawlrefill.py`,
  `test_crawlstate.py`, `test_discover.py`.
- Where a spec or the engine README states a behaviour changed here, the sentence is corrected in place: at least
  `docs/specs/fetchers.md` lines 257-260 (a private name, a lookup that times out, a resolver outage).

## Non-goals

- The `crawl-work` list of the project helper for a project with many requests, and the README's count of the helper's skills: they
  change the package, which needs a release and an install in each project, and wait for the next one.
- A change to how a row of the crawl's own discovery is retried when its name does not resolve; only requests by address change.
- Re-keying any stored row or book. No row of the queue, book identity or request is on an arXiv mirror host (read below), so none is.
- A change to what `kb capture-arxiv` does with a version; it already takes the one named.
- Restarting or stopping the owner's crawl loop, and making or removing the stop file.

## Assumptions and constraints

- **The owner's decisions of 2026-12-30**, on the recommendation in this session:
  - Count the rows the requests step ends for a variant of a removed address in its log line.
  - One rule for a failed name lookup of a request by address: only a definite "no such name" answer ends it at once; a temporary
    failure of the resolver, and a lookup that times out, get the normal retries.
  - Hold an OpenAlex lookup of a request for the day only when the address cannot be sent; a network error is asked again at the next run.
  - Add the arXiv mirror hosts, because a count showed none in use (below).
  - Keep the arXiv version named in an address for the owner's capture, not for the crawl; the identity key stays without it.
  - Skip and count a request row whose only fault is a changed canonical form, shown in `crawl-status`; any other fault still
    refuses the store. This is built before the mirror hosts.
- **Counts read on 2026-12-30**, read only (SQLite `mode=ro`) from the index root: the queue has 1,540 rows on `arxiv.org`, none on
  `www.arxiv.org` or `export.arxiv.org`, and none on any other host with `arxiv` in its name or on `lanl.gov`; the identity store holds
  1,537 `arxiv` keys and no `url` key on such a host; the request store holds 48 requests (29 by address), none on such a host.
- **Read on 2026-12-30 at `b254a28`:**
  - `agentworks._routed` (line 207) asks `arxiv.arxiv_id` about the address as it is, and the `doi.org` branch decodes the path
    with `unquote` and no removal of dot segments; `_compared_path` (line 153) is used only by `loose` and `github_root`. `loose`
    (lines 168-182) decodes only escapes of characters kept safe in a path, and lower-cases with `.lower()`.
  - `agentworks._valid` (line 310) runs `check(kind, asked) == (asked, key)` for every row, and `_rows` (lines 313-318) refuses the
    whole store when any row fails `_valid`.
  - `webaddr._ARXIV_HOSTS` (line 44) is `arxiv.org`, `www.arxiv.org`, `export.arxiv.org`. `fetchers/arxiv.arxiv_id` drops the
    version on purpose; `capture_arxiv.capture` takes an id with a version and captures that one.
  - `capture_url.resolve_checked` (lines 112-117) turns every `socket.gaierror` into `cannot resolve <host>: ...`;
    `crawlfetch.classify` (lines 254-257) makes a timeout `TIMED_OUT` and a `cannot resolve` `RESOLVE`, both retryable; and
    `crawlfetch`'s `outcome` (lines 448-449) makes every `RESOLVE` of a request by address a final `rejected`. A retryable failure ends
    when the row's tries reach the plan's `retries` (`crawlstate.py:415`).
  - `crawlworks.ask` (lines 520-524) holds the request for the day whenever nothing came back, and `srcopenalex._fetch` (lines
    131-134) turns every `KbError` of the client into one `SourceRefused`.
  - `crawlworks._refused` (line 216) waits until `crawlstate.copy_looked_up(conn, number, "permanent")`, which `crawlcopies` never
    writes while PDF files are off; `_outcome` does not know whether PDF files are taken.
  - `crawlstate.takeable_count` (lines 123-141) and `discover` (lines 468 and 701) leave out only the rows made for a request
    (`made_rows`, `made_queued`), while `reserve` sets apart every row linked to a request (`apart`, around lines 283 and 302).
  - `_Lookup.row_of` (lines 367-377) looks up the canonical address and the lower-case key of a GitHub root, but a discovery row of
    GitHub keeps the repository's own case (`srcgithub.py`, lines 168-189).
  - `_Lookup.held` (lines 434-437) drops a queued row that does not serve the request and leaves it queued while `queue` adds the
    copy; and when the book has ended held or rejected, `said` is a reason and the request returns `False`, so the work is queued again.
  - `_Lookup.queue` (lines 462-468) and `_Lookup.address` (line 495) queue rows with no `title`; `crawlcopies` does carry it
    (`6934840`).
  - `capture_url._resume` (lines 373-391) adopts a filed payload and never sets the book's kind; only a fresh capture does (lines
    588-590).
  - `crawlworks.run` drops the result of `_reject_queued` in `_end_vetoed` (lines 640-652), and returns only `{open, ended}`;
    `crawlrefill.works` writes only `end_removed`'s count. The `crawlstate` docstring (lines 3-4) still says `end_removed` ends a row
    "in one guarded statement of its own", while it now ends its rows in one transaction.
- Engine edits void the crawl approval, because its fingerprint covers `engine/kb/`. Every increment is built in one git worktree and
  committed there in order. When all six are committed, and only when `pgrep -f 'python.*-m kb crawl-run'` finds no run, they are
  copied to main one increment at a time, in order: each copy takes the crawl's run lock with the main tree's own
  `crawlguard.acquire_run_lock` (stopping without copying if it is held), replaces each file of that increment atomically as that
  increment's worktree commit holds it (`git show <commit>:<path>`), and releases the lock. **The copies of A and B first recheck the
  live stores while holding the lock**, read only, and copy nothing if a check fails: for A and for B, every row of the request store
  reads under the worktree's `agentworks` with none refused, none skipped and each `check` giving the stored pair; for B also, no queue
  row, `url` identity key or request is on a host that B adds to the arXiv hosts. A run cannot add a row while the lock is held. The
  request store is written outside runs too (an agent's `crawl-work add`, the owner's `crawl-work remove`), and every write of it is
  one `BEGIN IMMEDIATE` transaction (`agentworks.py`, line 26), so for A and B the script also opens the live request store and holds
  a `BEGIN IMMEDIATE` transaction on it from before the check until after the files are replaced, then rolls it back, having written
  nothing. A write that comes meanwhile waits on SQLite's busy timeout (30 s) and then goes on, or is refused and can be made again;
  the copy takes a few seconds. **What the lock cannot cover:** `agentworks.add` admits, routes and canonicalizes a request before
  it opens its write transaction, so an add that a process running the old code began before the copy can write its row after the
  lock is released, under the old rules. Such a row is not a danger once B is in main: a row whose stored pair is not what the new
  `check` gives is skipped, never served, and shown with its id. Between A's copy and B's (seconds, while the crawl's runs refuse
  at their fingerprint check anyway) it would make reads of the store refuse until B lands. So after B's copy, and again after F's,
  the store is read once more with main's code, read only, and any skipped or refused row is recorded in the Result and told to the
  owner, who can remove it by its id (Increment B) and let the agent ask again. After each copy, main's diff against its
  HEAD for those paths must equal the worktree diff of that commit; the increment's verification is rerun in main, and the increment
  is committed through the commit helper with exactly its paths. A run that meets the lock ends at its first check as when two runs
  meet; a run after the first copy refuses at its fingerprint check until the owner's `crawl-approve`.
- The tests are run from the root of the tree being tested with the main tree's pinned environment and `KB_CONFIG_DIR` set to an
  empty folder: `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -W error::ResourceWarning -m unittest
  engine.tests.<module> ...`. Below, that interpreter and its options are written `PY`.
- Model calls from a git worktree are refused; nothing here calls a model.

## Completion criteria

1. Each goal above has a test that failed before its change and passes after it (goal 9's docstring aside).
2. The tests named in each increment pass, in the worktree and again in main.
3. The specs and the engine README say what the code now does on each changed behaviour.
4. Main holds the six increments as six commits, and `crawl-status` says the code is not covered until the owner's `crawl-approve`.

## Increments

### Increment A — A removed address, however it is escaped

**Outcome:** goal 1.
**Dependencies:** none.
**Affected areas:** `engine/kb/agentworks.py`, `engine/tests/test_agentworks.py`, the spec sentence on how a removed address is
compared (`docs/specs/fetchers.md` or `docs/specs/crawl-topics.md`, where it is stated).
**Steps:**
1. In a worktree, write tests: after a removed request for the arXiv paper `2101.00001`, an address request for
   `https://arxiv.org/abs/2101%2E00001` routes to the paper and is held for the owner; a `doi.org` address whose decoded path holds a
   `.` or `..` segment is refused as an address that holds no DOI; and a `doi.org` address whose DOI holds `//` or an escaped printable
   character outside the path-safe set (such as `%3C`) gives the same DOI as now, equal to the direct DOI request. See the first two fail.
2. In `_routed`, ask `arxiv_id` about the address rebuilt with its path in the compared form (`_compared_path`). The DOI is **not**
   read from the compared form: it is read as now (the whole path decoded, nothing collapsed), and an address whose decoded path holds
   a `.` or `..` segment is refused with the existing "holds no DOI" text (the agent can give the DOI itself), since a server would
   read those segments away. For an address whose path holds no escape, dot segment or run of `/`, what is stored and fetched is
   unchanged; `_valid` runs `check` again on every stored row, so step 6 shows that no stored row is changed by it.
3. Write table tests of `loose`: a removed `https://example.org/Straße` against the escaped UTF-8 of the same word in another case, its
   NFD form, a fullwidth dot in the path, and a backslash in place of a slash; each gives the same loose form. See them fail.
4. In `loose` only: decode escapes that form valid UTF-8, apply NFKC and `casefold`, and map `\` to `/`, before the dot segments and
   runs of `/` are made one; `_compared_path` and every stored form are unchanged.
5. Correct the spec sentence that says how a removed address is compared.
6. Copy the live request store (`<index root>/crawl/agent-works.sqlite`, read with SQLite `mode=ro`) to a scratch folder, and read the
   copy with the worktree's `agentworks` (a scratch script; nothing is written to the index root): every row reads, none is refused,
   and each row's `check` gives the stored `(asked, key)`. Record the count in the Result. If any row would change, stop and tell the
   owner.
7. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_agentworks` from the worktree root: OK, the new tests seen failing first; and step 6's read.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval#A`.

### Increment B — Request rows that drift, the arXiv mirror hosts, and the version of an owner capture

**Outcome:** goals 2, 3 and 4.
**Dependencies:** A (the same worktree; `agentworks.py` is changed in both).
**Affected areas:** `engine/kb/agentworks.py`, `engine/kb/crawlstatus.py`, `engine/kb/webaddr.py`, `engine/kb/fetchers/arxiv.py`,
`engine/kb/capture_any.py`, their tests (`test_agentworks`, `test_crawlstatus`, `test_webaddr`, `test_fetchers`, `test_capture_any`),
and the spec and README sentences on the request store, `crawl-status`, the arXiv hosts and `kb capture`.
**Steps:**
1. Write tests of the request store: a row whose stored `asked` and `key` were valid under an earlier canonical form, and whose `check`
   now gives another form (made by patching `check` for that row), is left out of every read and counted; a row with any other fault
   (a wrong kind, an `ended` not in `ENDED`, a bad book id, a project or reason that is not clean, more than `MAX_ROWS` rows) still
   refuses the whole store. See the first fail.
2. In `_valid` tell the two apart: a row that passes every check but `check(kind, asked) == (asked, key)`, and whose `check` gives a
   form without an error, is a drifted row. The store cannot prove that such a row was once valid (a changed key looks the same as a
   changed rule), so a drifted row is never trusted to be served: that is what makes skipping it safe. A row whose `check` raises is
   still a fault of the store. **A drifted removed row is not dropped:** its veto (`removed_loose`) holds the loose form of its stored
   `asked` and of the `asked` that `check` now gives, so a drift or a changed value can only add to what is held, never weaken it. A
   drifted row that is not removed is skipped by `_rows` from every read that serves, lists or counts requests, and the reads return how
   many were skipped. A queue row linked to a skipped open request stays set apart, as a linked row is, so it is not fetched as the
   crawl's; nothing is written by a read. Tests: a drifted removed row still vetoes a variant of its stored address and of its new
   form; a row whose key was changed by hand is skipped and not served, with the count; a drifted open row's linked row is not taken
   by `reserve`; every other fault still refuses. **Routing counts as part of the stored form:** `check` is given the stored kind, so
   for a row of kind `address` `_valid` also asks `_routed` about its `asked`, and a row that would now route to another kind (an
   arXiv paper, a DOI, a GitHub root) is a drifted row too, skipped and shown. Test: an address row on a mirror host, as the old code
   would have stored it, written after the new code lands, is skipped and not served.
3. Write a test that `crawl-status` shows the count of skipped request rows (0 when none) and their request ids, and make it so.
   **The owner can still remove a skipped request:** the owner's `crawl-work remove <id>` finds a drifted open row by its id (the read
   it uses takes drifted rows, and no read that serves, lists for an agent or counts does) and removes it as any request is removed;
   from then it is a removed row that vetoes by both forms, and its linked queue row is ended by `end_removed` as a removed request's
   row is. Tests: the remove of a skipped request succeeds, the request is not served before or after, and its queue row ends at the
   next requests step.
4. Write tests of `webaddr.identity_key` and `fetchers/arxiv.arxiv_id`: `/abs/` and `/pdf/` addresses on `xxx.lanl.gov`,
   `lanl.arxiv.org` and a country host such as `de.arxiv.org` give `arxiv:<id>`; a host that only ends in `arxiv.org` without the dot
   (`notarxiv.org`) does not. See them fail. Add those hosts: `xxx.lanl.gov`, `arxiv.org` and every host under `.arxiv.org`
   (**[builder]** the host list is the builder's, confirmed by the owner with this plan; the paper itself is still fetched from
   arXiv's own API and PDF hosts by its id).
5. Write a test that `kb capture` of `https://arxiv.org/abs/2101.00001v1` captures version 1 (the capture is called with
   `2101.00001v1`) while the identity key of the book is `arxiv:2101.00001`, and that the crawl's claim of the same address is still
   `2101.00001`. See the first fail. `capture_any` gets the fetcher and its claim from `fetchers.choose` (line 86) and passes the
   claim to `fetcher.capture` (line 94): add to `fetchers/arxiv.py` a function that gives the id with the version an address names
   (or None), and in `capture_any`, when the chosen fetcher is `arxiv`, pass that id in place of the claim when there is one. The
   fetcher's `claim`, which the crawl uses, is unchanged.
6. Correct the spec and README sentences, run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_agentworks engine.tests.test_crawlstatus engine.tests.test_webaddr engine.tests.test_fetchers
engine.tests.test_capture_any` from the worktree root: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval#B`.

### Increment C — A failed name lookup of a request by address

**Outcome:** goal 5.
**Dependencies:** B (the same worktree).
**Affected areas:** `engine/kb/capture_url.py` (`resolve_checked`), `engine/kb/webclient.py` (the resolver call under its deadline,
line 561), `engine/kb/crawlfetch.py` (`classify`, `outcome`, the control lookup), `engine/kb/crawlstate.py` (the end of a try that
gives it back), their tests (`test_capture_url`, `test_webclient`, `test_crawlfetch`, `test_crawlstate`), and `docs/specs/fetchers.md`
lines 257-260.
**Steps:**
1. **The error code alone cannot tell an outage.** On macOS, `getaddrinfo` is believed to give `EAI_NONAME` both for a name that does
   not exist and when no resolver can be reached (Linux gives `EAI_AGAIN` for the second), and a failing server of one domain can
   also be read as "no such name". So an **ending answer** (a "no such name", or the refusal of a name that resolves only to addresses
   that are not fetched) is definite only when (a) a **control lookup** of a known public name (`arxiv.org`, a host the crawl reaches
   anyway) succeeds in the same fetch batch, and (b) the row's previous try ended with an ending answer too, also with the control
   succeeding (its stored reason says so). The first such answer is a failed try; the second in a row makes the queue row `rejected`
   in that run, and the next requests step ends the request as "the fetch failed" (the requests step runs before the fetch in a run,
   as today, where the spec already says the next request step ends it). Any other result between them starts the count again. When the control fails, any lookup failure of a
   request by address (an ending answer, `RESOLVE` or `LOOKUP_TIMED_OUT`, never a timeout of the connection or the answer) is an outage: the try is given back (the row's `tries` is
   lowered by the one `reserve` added, in the same guarded update that queues it again with its usual `next_try`) and nothing is
   counted toward an ending. A first ending answer with the control succeeding is also given back, so two ending answers can always
   come before `retries` is reached. **[builder]** The control lookup, the two tries and the tries given back are the builder's way to
   keep the owner's rule (2026-12-30: only a definite answer ends a request; an outage ends none) on this machine, after two review
   rounds showed one answer is not definite and that retries alone would end requests in a long outage; the owner confirms them with
   this plan. The control is made at most once a fetch batch (its answer is kept for the batch), only when a request by address meets
   a lookup failure, through the same resolver with the same deadline.
2. Write tests of `resolve_checked` with `socket.getaddrinfo` patched: `EAI_NONAME` (and `EAI_NODATA` where the platform has it)
   gives a `FetchError` whose text says the name does not exist; `EAI_AGAIN`, `EAI_FAIL` and any other `gaierror` give the
   `cannot resolve` text as now. See the first fail. Make it so, with the new text as a constant of `capture_url`.
   **A lookup timeout is told from other timeouts:** the shared client runs `resolve_checked` under `_with_deadline`
   (`webclient.py`, line 561), and today a lookup timeout reads as any other timeout, which `classify` maps to `TIMED_OUT`. Write tests
   of `webclient.get` with a resolver that never answers (patched) and one with a server that answers too slowly: the first raises a
   `FetchError` with a lookup-timeout text of its own (a constant of `capture_url`), the second the timeout text as now. See the first
   fail. Make the resolver call's deadline raise that text, and make `classify` tell it apart with a mark on its outcome, stored as
   `TIMED_OUT` is and retryable as `TIMED_OUT` is for every row. **No new text joins `crawlfetch.REASONS`:** the agents' helper keeps a
   copy of that list (a package release this plan does not make), and an installed helper refuses a topic listing that holds a reason
   it does not know; so a row of the crawl's own stores the reasons it stores today.
3. Write tests of `crawlfetch`: the new text is told apart by a mark on its outcome and stored as `RESOLVE` is, retryable for a row of
   the crawl's own as `RESOLVE` is, and `crawlfetch.REASONS` is unchanged. The stored reason that marks a first ending answer of a
   request by address is a text of its own that is not in `REASONS` (a request row is listed with no reason; in a topic listing it
   would read as another reason). For a request by address, with the control patched both ways: a first ending answer is a failed try with a
   stored reason that marks it; a second in a row, with the control succeeding both times, is a final `rejected` as "the fetch
   failed"; any lookup failure with the control failing gives its try back, so a row with `retries` at 1 and ten outage tries in a row
   is still queued; a first ending answer gives its try back, so with `retries` at 1 the second ending answer still ends the request;
   a `RESOLVE` or a `LOOKUP_TIMED_OUT` with the control succeeding counts, and the row ends when its tries reach `retries`; a
   `TIMED_OUT` of the connection or the answer counts whatever the control says (only a lookup's try is given back). See them fail.
   Make it so.
4. **Finding 4 of the 2026-12-24 security review stays closed:** a host that resolves only to a private address and a name that does
   not exist are both ending answers and follow the same steps, with the same stored reasons, the same ending and the same run in which
   it comes, in each case: control succeeding, control failing, and a private name that still resolves while the public control
   fails. A table test drives both kinds through each case and expects equal results, so one listing still cannot tell an agent
   whether an internal name exists.
5. Correct `docs/specs/fetchers.md` lines 257-260 to say the rule of goal 5: an ending answer ends a request by address at its second
   try in a row with the control lookup succeeding; a lookup failure while the control fails costs no try, so a resolver outage that
   is under way when a fetch step makes its control lookup ends no request, however long it lasts (the control is made once a step, so
   an outage that begins after it within the same step is not seen until the next); a resolver that fails or does not answer in time
   while the control succeeds is a failed try that counts.
6. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_capture_url engine.tests.test_webclient engine.tests.test_crawlfetch engine.tests.test_crawlstate` from the worktree root: OK, the new tests seen
failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval#C`.

### Increment D — Paper requests that wait too long

**Outcome:** goals 6 and 7.
**Dependencies:** C (the same worktree).
**Affected areas:** `engine/kb/webclient.py` and `engine/kb/capture_url.py` (the category of each `FetchError` raised),
`engine/kb/crawlrefill.py` (`make_get`), `engine/kb/srcopenalex.py` (`_fetch`, `SourceRefused`), `engine/kb/crawlworks.py` (`ask`, `_refused`,
`_outcome`, `run`), `engine/kb/crawlcopies.py` (`_place`), `engine/kb/crawlstate.py` (the mark that only PDF copies are left), their
tests (`test_srcopenalex`, `test_crawlworks`, `test_crawlcopies`, `test_crawlstate`), the tests of the other OpenAlex steps of a run
(`test_crawltitles`, `test_discover`, `test_crawlcopies`), and the spec sentences on these waits (`docs/specs/population.md`,
`docs/specs/fetchers.md`).
**Steps:**
1. **The live caller hides the cause today:** `crawlrefill.make_get` (lines 478-483) turns the client's `webclient.FetchError` into a
   plain `KbError` with a fixed text, outside the `except`, so that no server's words go on. And the error's class does not tell the
   cause: `webclient.Refused` is a subclass of `FetchError` (`webclient.py`, line 64) and covers both a refusal before sending and an
   answer the client will not take, and a plain `FetchError` is also raised for an answer received with bad headers or over the size.
   So the client gives each `FetchError` it raises a **category**, a fixed word set where it is raised: `refused` (nothing was sent:
   a policy or address refusal), `transport` (the name, the connection or a timeout before any answer came) or `answer` (an answer
   came and was not taken). `make_get` keeps its fixed text but raises a `KbError` subclass of its own (`NetworkFailed`, no cause, no
   server words) only for `transport`, and the plain `KbError` for the other two. Write tests of the client's raise sites (each
   category at least once), of `make_get` (a `transport` error with a server's words in it raises `NetworkFailed` holding none of
   them; `refused` and `answer` do not), and of `srcopenalex._fetch` (a `NetworkFailed` gives a `SourceRefused` marked as a network
   failure, any other `KbError` one that is not). See them fail. Add the mark to `SourceRefused` (default: not a network failure, as now).
2. Write tests of `crawlworks.ask`: when nothing came back and the refusal is a network failure, the request is not held for the day
   and the run's asking stops (`source_down`); when it is not sendable, it is held for the day as now; an HTTP refusal or an
   unusable answer holds it as now. Three tests go through the refill's own `get` (`make_get` with a client that raises a
   `FetchError` of each category) into the request step, so the live path is the one tested: only `transport` is asked again at the
   next run. See the first fail. Make it so.
2a. **The other OpenAlex steps of a run must not turn the source off for the day on a network failure**, or the request step skips
   every request for the rest of the day anyway: the copy search (`crawlcopies.run`), the title lookup (`crawltitles`) and discovery
   (`discover.fill`) each write `source_off:openalex` for the day on a refusal whose `for_day` is not False, and the request step
   skips requests while that is set. So `srcopenalex._fetch` gives the refusal for a `NetworkFailed` `for_day` False as well as the
   network mark: the source is off for the rest of that run only, as for a 429 with budget left, and those three callers stay as
   they are. Write tests that a network failure in each of the three writes no `source_off` for the day, that an HTTP refusal still
   does, and one across two runs: a network failure in the copy search of the first run, then at the second run, with the network
   back, the request is asked. See them fail. Make it so. The cost is one failing OpenAlex call in each run while the network is down.
3. **Where the answer comes from.** `crawlcopies._place` (lines 66-108) already tells the case apart: while PDF files are off it skips
   each PDF copy and sets `pdf_left`, queues a usable PMC copy if there is one (which moves the request's link to it, so `_refused`
   never sees the refused row again), and only when nothing was queued writes the mark for today alone (`mark_copy(..., today)`).
   Write a test of `_place` that, in that last case, it also records a mark of its own for the work **for that day only**, as fresh as
   the copy search's own mark, that only PDF copies were left (`copy-pdf-only:<work>` under that day in the `counters` table, through
   a `crawlstate` function); and that no such mark is written when a PMC copy is queued, when a PMC copy was found but not queued
   (its site refused, blocked, or the placing stopped early), or when no copy at all is left. See it fail.
   Make it so.
4. Write tests of the request step: a request linked to a refused OpenAlex row whose work has that mark **for today** ends as `PDF
   files are not taken` while PDF files are off; a mark of an earlier day does not end it (it waits for that day's copy search); a
   later day's search that finds a usable PMC copy queues it and moves the link, and the request is served, not ended; with PDF files
   on, it still waits until the copies are looked up for good. See the first fail. Pass whether PDF files are taken from `run` through
   `_outcome` to `_refused`, and end the request there when they are off and today's mark is there.
5. Correct the spec sentences, run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_webclient engine.tests.test_capture_url engine.tests.test_srcopenalex engine.tests.test_crawlworks engine.tests.test_crawlcopies engine.tests.test_crawlstate engine.tests.test_crawlrefill engine.tests.test_crawltitles engine.tests.test_discover` from the worktree root: OK, the new tests seen
failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval#D`.

### Increment E — Linked rows, and the count of rows ended for a removed address

**Outcome:** goals 8 and 9.
**Dependencies:** D (the same worktree; `crawlworks.py` is changed in both).
**Affected areas:** `engine/kb/crawlstate.py`, `engine/kb/discover.py`, `engine/kb/crawlworks.py` (`_Lookup.row_of`, `_Lookup.held`,
`run`, `_end_vetoed`), `engine/kb/crawlrefill.py` (`works`), their tests (`test_crawlstate`, `test_discover`, `test_crawlworks`,
`test_crawlrefill`), and the spec sentences on the refill's counts and the requests step's log line.
**Steps:**
1. Write tests: a queued row that was the crawl's before an open request linked it is not counted by `takeable_count` nor by the two
   queue counts of `discover`; once the request ends, it is counted again. See them fail. Leave out of all three exactly the rows
   `reserve` sets apart, through one function of `crawlstate` that `reserve` and the counts share.
2. Write a test: a GitHub discovery row at `https://github.com/Owner/Repo` is found by a request for `https://github.com/owner/repo`,
   and no second row is queued. See it fail. In `row_of`, look up a GitHub root also by its address without regard to case.
3. Write tests of `held`: a queued landing page that does not serve the request is set apart (ended with a reason of its own, in a
   guarded update that changes only a row still queued and linked to no open request) once the copy is queued or kept, and is not
   fetched; a landing page that an open request by address links to (the page itself is what it asked for) is left queued and
   still serves that request while a work request queues a separate copy; and a request for a
   work whose book has a `crawl_rejected` or `crawl_held` event is not queued again through such a page, but ends with the reason
   the book gives (`_of_book`: `rejected earlier`, or `held for the owner`), as a request that finds that book directly does. See
   them fail. Make it so.
4. Write a test of `crawlrefill.works` that expects the `discover` line to name how many queued rows were ended for requests by a
   variant of a removed address. See it fail. Make `_end_vetoed` return whether it ended a row, add the count to what `run` returns
   (a key of its own), and write it in the line.
5. Reword the `crawlstate` module docstring, lines 3-4: `end_removed` ends the queued rows of removed requests in one transaction.
6. Correct the spec sentences, run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_crawlstate engine.tests.test_discover engine.tests.test_crawlworks engine.tests.test_crawlrefill`
from the worktree root: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval#E`.

### Increment F — Titles on the rows of a requested work, and the kind of a resumed book; the copy to main

**Outcome:** goal 10, and completion criterion 4.
**Dependencies:** E (the same worktree; `crawlworks.py` is changed in D, E and F).
**Affected areas:** `engine/kb/crawlworks.py` (`_Lookup.queue`, `_Lookup.address`), `engine/kb/capture_url.py` (`_resume`), their
tests (`test_crawlworks`, `test_capture_url`).
**Steps:**
1. Write a test that a row `_Lookup.queue` makes for a work found by OpenAlex carries the work's title, cleaned as `crawlcopies`
   cleans it, and that a row for an arXiv id or an address with no known title has none. See it fail. Pass the title through.
2. Write a test that a capture resumed after a stop, which adopts a filed `paper.pdf` or a text file in a book of kind `web page`,
   sets the kind to `paper` or `text` as a fresh capture does, and leaves any other kind as it is. See it fail. Make `_resume` do so.
3. Run the verification and commit in the worktree.
4. Repeat Increment A's step 6 with the worktree as F leaves it, against a fresh read-only copy of the live request store, and
   expect every row read, none refused and none skipped; if any is, stop and tell the owner. (This is an early warning; the check
   that counts is the one made under the run lock at each copy.)
5. Copy A to F to main as the constraints say, one increment at a time and each under the run lock, checking each diff, rerunning each
   increment's verification in main and committing each through the helper with exactly its paths. If a file of a later increment
   would need to change in main before its own copy, stop and tell the owner.
6. Run `python3 -m kb crawl-status` (read only, from `engine/` in main) and record in the Result whether it says the code is covered by
   the approval; it should say it is not. Tell the owner to run `crawl-approve`.
**Verification:** `PY engine.tests.test_crawlworks engine.tests.test_capture_url` from the worktree root, and again in main after the
copy: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval#F`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. `test_crawlworks` runs in D, E and F,
`test_capture_url` in C, D and F, `test_webclient` in C and D, `test_crawlstate` in C, D and E, and `test_crawlrefill` in D and E, so the last run of each is the one that counts for the earlier
increments too; each increment's
tests are run again in main before its commit there. Nothing wider is run: each fix is inside the modules its increment names and
their own tests.

## Risks and sensitive actions

- The copy to main voids the crawl approval until the owner runs `crawl-approve`; the crawl's runs refuse until then. Each copy is
  made only when no run is under way, while it holds the crawl's run lock, for a few seconds.
- Increment A widens what counts as a removed address. It can only hold more requests for the owner, never fetch one that was held.
- Increment B lets the request store skip a row instead of refusing. The store still refuses for a row of the wrong shape (kind,
  ending, book id, project, reason, a `check` that raises) and for more than `MAX_ROWS` rows. A row that passes all of those but whose
  stored `(asked, key)` is not what `check` gives now is skipped, whether a rule changed or a hand changed it: such a row is never
  served, and its count and id are shown. A drifted removed row is not dropped and vetoes by both forms, so no removal loses its
  veto; a skipped open request's linked row stays set apart and is not fetched, and the owner can remove the request by its id. Adding hosts to `webaddr` changes identity keys only for addresses on those
  hosts, of which none is stored (read above).
- Increment C makes a request by address whose resolver fails be retried instead of ended, and makes a name that does not exist or
  resolves privately end at its second such answer instead of its first, one run later. The tries counted against the plan's
  `retries` are bounded, but a lookup made while the control fails, and a first ending answer, give their try back, so the number
  of lookups actually made for one request is not bounded by `retries`: during an outage a request by address is looked up again at
  each of its turns, at most once a fetch batch with the control, until the resolver answers. Every try still goes through the
  client's checks of the name's addresses; a private address is never connected to. Its control lookup of `arxiv.org` is one
  more name lookup at most once a fetch batch, of a host the crawl already reaches; nothing is sent to it. If the control's belief
  about macOS is wrong (the codes do differ), the control is only an extra check and the rule still holds.
- Increment D makes an OpenAlex lookup of a request asked again at the next run after a network failure, spending at most one more
  lookup a run while the network is down.
- No secret, new network destination or model call is added.

## Review record

Before the review, a second look by the advisor model of the session (2026-12-30) led to: the control lookup for macOS, a removed row
never dropped by the drift skip, and the read of a copy of the live request store before the copy to main.

Peer review of the plan through the review engine (bridge `ask-codex`): rounds 1 and 2 with `gpt-6.1-terra` (profile `standard`),
rounds 3 to 5 with `gpt-6.2-sol` (profile `second-opinion`). The bound was 3; the owner's level `ask` let it be extended by 2, to the
ceiling of 5, on the owner's word. Outcome: not converged at the ceiling; all 18 findings applied, none rejected; the findings of round
5 were applied and not reviewed again.

- R1-F1 (major): a drifted row is never served; a removed one vetoes by both forms.
- R1-F2 (major): an ending answer is definite only at two tries in a row with a control lookup succeeding.
- R1-F3 (major): a private-only name follows the same rule as a missing one in every case, with a table test.
- R1-F4 (major): the stores are rechecked under the run lock at the copy.
- R2-F1 (major): the copy also holds a write transaction on the request store.
- R2-F2 (major): an outage, and a first ending answer, give their try back, so an outage ends no request and `retries` at 1 works.
- R3-F1 (major): the DOI is read as before; only dot segments are refused.
- R3-F2 (major): the owner can remove a skipped request by its id; `crawl-status` names the ids.
- R3-F3 (major): a lookup timeout has its own text and reason; only lookup failures give a try back.
- R3-F4 (major): the copy search records that only PDF copies were left, and the request step reads it.
- R3-F5 (minor): the risks name which faults still refuse and that lookups given back are not bounded by `retries`.
- R4-F1 (major): a network failure is carried through `make_get`, tested on the live path; the holds after an answer stay.
- R4-F2 (major): the PDF-only mark lasts only its day.
- R4-F3 (major): the window an old writer leaves is stated, and the store is read again after the copies of B and F.
- R4-F4 (major): the request ends at the next requests step after its row is rejected.
- R5-F1 (major): routing is part of the stored form, so an old mirror-host address row is skipped.
- R5-F2 (major): the client gives each error a category (`refused`, `transport`, `answer`); only `transport` is a network failure.
- R5-F3 (major): a landing row linked to an open request is not set apart.

Left for the owner: whether the plan, unconverged, is approved as it stands, reviewed again in a new review, or cut down; the three
builder's calls marked in the plan (the mirror host list, the control lookup with the two tries and the tries given back, and the end
of a request reached through a rejected or held book); and the security review of increments A to C once they are built, which the
owner asked for.

## Deferred work

- The project helper's `crawl-work` list for a project with hundreds of requests, and the engine README's count of the helper's
  skills: with the next package release.

## Result

### Increment A — built in the worktree, not yet copied to main

- Done: `_routed` asks the arXiv fetcher about the address with its path as it is compared, so an escaped spelling names the paper and
  meets a removed request for it. The DOI is read from the whole path decoded, as before, and a decoded path that holds a `.` or `..`
  segment is refused with the existing text (only an escaped one can reach it; the canonical form reads a written one away). `loose` now
  decodes each escaped character that is valid UTF-8, wherever it stands in a run of escapes (a byte that is not valid UTF-8 stays
  escaped), applies NFKC, case-folds and reads `\` as `/`, before the compared path. The spec sentences on the removal and the routing
  in `crawl-topics.md` are corrected.
- Verification as run: `engine.tests.test_agentworks`, from the worktree root, Ran 130 tests, OK; the new tests failed first (16
  failures before the code). The ResourceWarning lines printed by this module are printed the same in main, by tests that were already there.
- Step 6, run with the worktree's code on a read-only copy of the live request store (2026-12-30): 48 rows, all valid, and `check` gives
  the stored pair for all 48. The store holds no open request, so no open request would be newly vetoed by the loose form or routed
  to another kind.
- Review: the `reviewer` agent, 2 exchanges of 6. Round 1 had one blocking finding, applied: an invalid escaped byte in front of an
  escaped letter kept the letter escaped in one form and not in the other, so a variant of a removed address got past the veto. The
  fix decodes byte by byte, and a test of that case was added. Four findings that did not block were applied: the spec's wording,
  the DOI test now compares with a direct DOI request, the dot-segment refusal folded into one condition, and the live count above.
  Round 2: no blocking findings; it notes, as accepted by design, that case folding and a doubly escaped `%2E` can hold more
  requests than a server would treat as one, which only holds more requests for the owner.

### Increment B — built in the worktree, not yet copied to main

- Done: `agentworks._judged` tells a drifted row (every check passes, but `check` gives another stored pair, or an address row would now
  route to another kind) from a bad one. `_rows` leaves a drifted row out of every read that serves, lists or counts, keeps a removed
  drifted row, and `_forms` makes it veto by its stored and its new form (`add` and `removed_loose`). `skipped` gives the ids, and
  `crawl-status` shows them as `works.skipped` (count and ids). The owner's `remove` reads drifted rows, so a skipped request can be
  removed by its id, and `end_removed` then ends its made row. `crawlworks.request_rows` and `fetch_rows` set apart every queue row linked
  to a skipped request, made for it or not. `webaddr.is_arxiv_host` takes `arxiv.org`, every host under `.arxiv.org` and `xxx.lanl.gov`
  in `identity_key` and `arxiv_paper`. `fetchers/arxiv.named_version` gives the id with the version an address names, and `capture_any`
  passes it to the arXiv capture of the owner's `kb capture`; the fetcher's claim is unchanged. The sentences in `crawl-topics.md`,
  `fetchers.md` and the engine README are corrected.
- Two older tests changed their expectation, as step 2 says: a key changed by hand, and a stored address that is not canonical, are now
  skipped rather than refusing the store.
- Verification as run: `engine.tests.test_agentworks engine.tests.test_crawlstatus engine.tests.test_webaddr engine.tests.test_fetchers
  engine.tests.test_capture_any`, from the worktree root, Ran 631 tests, OK. The new tests were seen failing first: with the code of
  `webaddr`, `fetchers/arxiv` and `capture_any` taken out (9), with `crawlstatus` taken out (2), and with the `crawlworks` change taken
  out (1).
- Not run: `engine.tests.test_crawlworks`, which the increment does not name, though the review fix changed `crawlworks.request_rows`
  and `fetch_rows`; it is named in the verification of D and E.
- Read with this code on a read-only copy of the live request store (2026-12-30): 48 rows, 48 ok, 0 drifted, 0 bad.
- Review: the `reviewer` agent, 1 exchange. No blocking findings. Applied: a queue row of the crawl's own linked to a skipped request
  was not set apart (now it is, with a test through `reserve`), and the spec now says a skipped request holds no place in
  `requests_open` and does not stop a new request for the same work. Left open: `crawlworks.book_at_arxiv_page` still looks a book up
  only under the three main arXiv hosts, so a book filed from a mirror's page would not answer a paper request; no such book exists today,
  and the hosts under `.arxiv.org` cannot be listed for that lookup.

### Increment C — built in the worktree, not yet copied to main

- Done: `capture_url.resolve_checked` raises a text that starts with `NO_SUCH_NAME` for `EAI_NONAME` and `EAI_NODATA`, keeps `cannot
  resolve` for every other lookup failure, and raises `PrivateName` (a `PolicyError`) for a private answer. The shared client runs the
  lookup under a deadline whose text is `LOOKUP_TIMED_OUT`, and raises `PrivateAnswer` (a `Refused`) for both private answers.
  `crawlfetch.classify` marks each failed lookup on its outcome (`Outcome.lookup`, and `Outcome.ending` for the two ending answers) and
  stores the reasons of before: a missing name as `RESOLVE`, a lookup timeout as `TIMED_OUT`, a private answer as `NOT_ALLOWED` for a
  row of the crawl's own; `crawlfetch.REASONS` is unchanged. For a request by address, `_Run.lookup_failed` makes the control lookup
  of `arxiv.org` at most once a fetch step: with the control failing any lookup failure gives its try back (stored as `RESOLVE` for both
  ending answers, so they stay alike); with it succeeding the first ending answer gives its try back with `ENDING_ANSWER` (a stored
  text that is not in `REASONS`), the second in a row rejects the row, and a resolver failure or a lookup timeout counts. A try given
  back waits as a counted try would (`crawlstate.finish(usual_wait=True)`). `crawlworks._outcome` ends a request whose row was rejected
  with `ENDING_ANSWER` as "the fetch failed". `fetchers.md` says the rule.
- **Plan changed and approved again (2026-12-30):** the first build added three texts to `crawlfetch.REASONS`; the review found that the
  agents' helper keeps a copy of that list, refuses a topic listing with a reason it does not know, and would fail the package's sync
  test. On the owner's word, steps 2, 3 and 5 were reworded (no new text in `REASONS`; the outage guarantee holds for an outage under
  way when a step makes its control lookup), approved again with digest `a64c6eb47a3ad85b19460d5fec9138c0`, and the code changed to match.
- Verification as run, from the worktree root: `engine.tests.test_capture_url engine.tests.test_webclient engine.tests.test_crawlfetch
  engine.tests.test_crawlstate`, Ran 659 tests, OK; the new tests were seen failing first (5 in the client modules, 11 in the fetch
  step). On the owner's word, also `engine.tests.test_package engine.tests.test_crawlworks`: Ran 475, OK, 185 skipped (the package tests
  that need a workbench checkout, the reason-list sync test among them). So the sync was read directly instead: the helper's
  `FETCH_REASONS`, read as a literal from `package/kb/helper/kb`, and `crawlfetch.REASONS` hold the same 39 texts. One run printed a
  stray `KbError: the site is taken only by its own fetcher` line with the tests passing; it did not come back in three more runs, and is
  taken for the output of a thread from another test.
- Review: the `reviewer` agent, 1 exchange. Blocking, applied by the plan change above: the new reasons in `REASONS`. Applied: the spec
  no longer says an outage of any length ends no request (it says what the control once a step guarantees). Not changed, and left as a
  risk: whether the system resolver answers `arxiv.org` from its cache during an upstream outage while other names fail, which could
  let two steps in a row end a request; reading the code cannot settle it. Found sound by the review: a private name and a missing name
  give the same stored reasons, ending and run in every order of control answers, and redirect hops raise the same refusal.

### Security review of A to C (2026-12-30, on the owner's word)

- Reviewer: the `security-reviewer` agent, run `requests-abc`, with experiments on a copy of the worktree; it ran the system Python
  3.15, not the project's environment. No Critical or High finding; one Medium and four Low, all in `agentworks.py`, each fixed with a
  regression test seen failing first and folded into the increment it belongs to (the worktree commits were rebuilt, so A, B and C have
  new ids):
  - Medium, into A (and B for the mirror hosts): the veto against a removed address ran only for a request still of kind `address`
    after routing, so a variant of a removed address that routes to an arXiv paper was admitted. `add` now compares the address as
    given, before routing, whatever kind it is stored as.
  - Low, into A: the loose form was not normalized again after the case fold (some Greek letters with marks); it is now NFKC again.
  - Low, into B: a drifted removed row vetoed only by what its stored value routes to; it also vetoes by what the value `check` now
    gives routes to.
  - Low, into B: a key or value that is not text was judged drifted and skipped, and one case made every add raise; it now refuses the
    store. This is stricter than step 2's reading of "a key changed by hand is skipped", and fails closed.
  - Low, into B: a removed drifted row was listed with its stored text, unchecked; it is listed with the value `check` gives.
- Found sound, tested: a private and a missing name look the same to an agent in every order of control answers tried, and no private
  address is connected to; an outage under way at the control lookup ends no request; hostile values do not raise or slow `loose` or
  `_routed`; `named_version` passes only checked ids; the skipped ids are checked.
- Residual, accepted by the spec ("vetoes a name, not a page"): spellings a server may serve as the same page (`;jsessionid=`,
  `/index.html`, a trailing `.` or `%20`, Latin-1 or overlong escapes, double escapes) are admitted; dotless `ı` and `I` still differ.
- Verification as run after the fold, from the worktree root: at A, `engine.tests.test_agentworks`, Ran 132, OK; at B, B's five modules,
  Ran 636, OK; at C, `engine.tests.test_crawlworks`, Ran 157, OK (C's own four modules are unchanged by the fold and stand). The read of
  a fresh read-only copy of the live request store with the fixed code: 48 rows, 48 read, 48 ok, none drifted or refused.
- Re-check of the fixes (run `requests-abc-fix`, same reviewer, system Python 3.15): each of the five reproductions and its variants
  is refused or listed as intended, and no veto reaches too far; a fuzz of 800 stores edited by hand raised nothing but `KbError` in any
  read, add or remove. No Critical, High or Medium finding. One Low, accepted by the owner on 2026-12-30 and written into
  `crawl-topics.md` (this commit): a request routed to a paper, a DOI or a GitHub root keeps no given address, so the removal of an
  address request of the same loose form does not end it; it is the same work by another name. Residual: dotless `ı` and `I`, and three
  Greek title-case letters with an iota subscript, still differ from their other cases.

### Increment D — built in the worktree, not yet copied to main

- Done: every `FetchError` of the shared client carries a `category` (`webclient.REFUSED`, `TRANSPORT`, `ANSWER`; None for an error
  raised elsewhere, on `capture_url.FetchError`). It is set nearest to where it is raised: whatever the body of an answer fails on is
  `ANSWER`; past that, in `_exchange`, an error after a redirect came is `ANSWER`, a refusal before any answer `REFUSED`, and any other
  error `TRANSPORT` (the name, the connection, a timeout before an answer, or the deadline that cuts an exchange). A rebuilt, scrubbed
  error keeps its category. `crawlrefill.make_get` raises `srcopenalex.NetworkFailed` (a `KbError`, fixed text, no cause) for
  `TRANSPORT` only, and the plain `KbError` for the rest; `srcopenalex._fetch` turns it into a `SourceRefused` with `network=True`;
  `crawlworks.ask`, when nothing came back, still stops the run's asking but holds the request for the day only when it is not a
  network failure. `crawlcopies._place` marks `copy-pdf-only:<work>` for that day (`crawlstate.mark_pdf_only`) when PDF files are off
  and only PDF copies were left; `crawlworks._refused`, given `pdfs` and today from `run` through `_outcome`, ends a request on that
  day's mark as `PDF files are not taken` while PDF files are off. `population.md` says both.
- Verification as run, from the worktree root: `engine.tests.test_webclient engine.tests.test_capture_url engine.tests.test_srcopenalex
  engine.tests.test_crawlworks engine.tests.test_crawlcopies engine.tests.test_crawlstate engine.tests.test_crawlrefill`, Ran 849, OK.
  The new tests were seen failing first: the category, mark and `pdf_only` tests for want of the new names; the network tests of
  `crawlworks.ask` and of the refill's own `get` also against the old `crawlworks.py` and `crawlrefill.py` with the new client in place
  (the request was held). The test of a later day's PubMed Central copy covers behaviour that was already there.
- Review, exchange 1 (the `reviewer` agent): five findings, all checked against the code. Applied: (1, blocking) a network failure in
  the search for other copies, the title lookup or discovery still turned OpenAlex off for the day, and the request step skips every
  request while it is off, so goal 6 failed in a real outage; (2) the PDF-only mark was also written when a PubMed Central copy was
  found and skipped; (3) a status line or headers that came and were not HTTP counted as a network failure; (4) the new refill test
  classes stood after the file's `unittest.main()` guard. Recorded, not changed: (5) the deadline that cuts a slow answer counts as a
  network failure (the request is asked again at the next run, which is the safe side), and no test shows that a rebuilt, scrubbed
  error keeps its category.
- Plan changed and approved again (owner's word, at the `ask` level, digest 1198bfda389b5025cabca522151b0696): step 2a, the added
  words of step 3, the two added test modules of the verification and the affected areas.
- Done after the review: `srcopenalex._fetch` gives a network failure's refusal `for_day=False` as well as `network=True`, so the
  three other OpenAlex steps leave the source off for the rest of that run only, as for a 429 with budget left, with their own code
  unchanged. `_place` writes the PDF-only mark only when no PubMed Central copy was among the copies found. In `webclient`, an
  `http.client.HTTPException` raised after the request was sent is `ANSWER`, except `RemoteDisconnected` (closed before an answer),
  which stays `TRANSPORT`. The refill test classes were moved above the guard. `population.md` says the run-only rule in the OpenAlex
  paragraph and under "Requests for a work", and the PubMed Central condition of the PDF-only ending; `fetchers.md` needed no change.
- Verification as run after the review, from the worktree root, the plan's line: `engine.tests.test_webclient
  engine.tests.test_capture_url engine.tests.test_srcopenalex engine.tests.test_crawlworks engine.tests.test_crawlcopies
  engine.tests.test_crawlstate engine.tests.test_crawlrefill engine.tests.test_crawltitles engine.tests.test_discover`, Ran 1140, OK.
  Seen failing first: the network tests of the copy search, the title lookup, discovery and the two-run request test (each wrote
  `source_off:openalex` for the day); the PubMed Central skip test; the two malformed-answer subtests of the category test, against
  the old `webclient.py`. The subtest of a server that closes before answering passes on both, as it should.
- Review, exchange 2 (the `reviewer` agent): no blocking finding; the four applied findings of exchange 1 checked as resolved in the
  code, and no other reader of `for_day` or of the network mark affected. Applied: the run-only wording was too strong. Nothing carries
  the off-state from one OpenAlex step of a run to the next (the request lookup, the copy search and discovery each read only the
  day's counter; the title lookup is skipped after a refusal of the copy search), so a network failure leaves OpenAlex off for the
  rest of that step, and a run in an outage sends at most three failing OpenAlex calls, not one. The same was already true of a 429
  with budget left. `population.md` now says so; step 2a's sentences "for the rest of that run only" and "one failing OpenAlex call in
  each run" read as "of that step" and "one in each OpenAlex step", and the earlier lines of this Result as the same. Recorded, not
  changed: while PDF files are off, a work whose PubMed Central copy is found and blocked by the owner (or refused) beside a PDF copy
  is searched again each day and its request waits as long as that lasts, the case step 3 chose to leave waiting.
- Rounds: 2 exchanges of 6.

### Increment E — built in the worktree, not yet copied to main

- Done: `crawlstate.set_apart(requested, held)` is the one set of rows a request sets apart; `reserve` uses it, `takeable_count` and
  `discover.fill` take it as `apart` (without it, as before, the rows made for a request; `crawlstate.queued_apart` counts those
  queued), and the refill reads it from `crawlworks.rows` after the requests and the copy search, just before discovery, and passes it
  to both counts. `_Lookup.row_of` also finds a GitHub repository root by its identity key without regard to case. In `held`, a queued
  landing page that does not serve the request is remembered, and once the copy (queued or already held) is linked, it is ended as
  rejected with `crawlworks.BESIDE_ROW` in one guarded statement that changes only a row still queued and linked to no open request;
  a work whose book has a `crawl_rejected` or `crawl_held` event ends the request there with what `_of_book` says. `_end_vetoed` returns
  whether it ended a row, `run` returns the count as `rows_vetoed`, and the refill writes it in a `discover` line of its own. The
  `crawlstate` docstring says what `crawlworks` ends. `population.md` says all of it.
- Verification as run, from the worktree root, the plan's line: `engine.tests.test_crawlstate engine.tests.test_discover
  engine.tests.test_crawlworks engine.tests.test_crawlrefill`, Ran 746, OK. Seen failing first: the set-apart tests of `crawlstate`
  and `discover` (no such names), the refill's linked-row test (the queue held enough), the GitHub case test (a second row was queued),
  the landing page test (no such reason) and the rejected or held work test (it waited), and the count line test. The test that a
  landing page linked by a request by address stays queued, and the refill test that a row counts again once its request ended,
  passed before as well: they guard the new code.
- Review, exchange 1 (the `reviewer` agent): one blocking finding, four not blocking, all checked against the code and applied.
  (1, blocking) the landing page was ended whatever state the linked copy was in: the queue calls a held key a duplicate in any
  status, so a copy that had failed or been rejected ended the page too, and the work came through neither; now the page is set apart
  only when the copy is queued, being fetched or kept. (2) a `crawl_rejected` or `crawl_held` that the owner's rejudge or release put
  aside ended the request; now only an event in force (`crawlbooks.live`) on a book that is not active does. (3) the docstrings of the
  module and of `run`, and the spec on the rows of a skipped request, were behind the code. (4) the new log line was not guarded as
  the line before it is; now a log that refuses it loses nothing. (5) the guard of the landing page did not count the links of a
  skipped request; it does now (no test: a skipped request needs a drifted row of the store, which the tests of B make, and this
  guard was checked by reading only). Left as it is: a page ended this way, asked for later by address, ends that request as
  `rejected earlier`, as a row ended with `REMOVED_ROW` does.
- Verification as run after the review, the plan's line: Ran 748, OK. Seen failing first: the test of a copy that had already ended
  (the page was rejected) and the two subtests of a released or rejudged book (the request ended).
- Review, exchange 2 (the `reviewer` agent): no blocking finding; the five findings of exchange 1 checked as fixed in the code. Applied:
  two tests were weaker than their names. The test of a copy that had ended now checks that the request was linked to that copy, and
  a test of an active book the owner released, holding its file and with no card, checks that the request waits through its kept row
  (both failed, the second with an error, against the code as first committed).
- Verification as run after exchange 2, the plan's line: Ran 749, OK. Rounds: 2 exchanges of 6.

### Increment F — built in the worktree, not yet copied to main

- Done: `_Lookup.queue` takes a `title` and puts it on the row it queues; the DOI and title path passes the work's title cleaned by
  `srcopenalex.title_of` (as `crawlcopies` cleans it), and the arXiv path and a request by address pass none. `capture_url._resume`
  sets the kind `paper` or `text` on a book of the kind `web page` when the payload it adopts is `paper.pdf` or `text.txt`/`text.md`,
  as a fresh capture on a retry does, and leaves any other kind. `population.md` says what the row carries.
- Verification as run, from the worktree root, the plan's line: `engine.tests.test_crawlworks engine.tests.test_capture_url`, Ran 283,
  OK. Seen failing first: the title test (no title on the row) and the paper and text subtests of the resume test (the kind stayed
  `web page`). The no-title test, the web page subtest and the test that another kind is left passed before as well: they guard.
- Review, exchange 1 (the `reviewer` agent): no blocking finding. Applied: the test that another kind is left now checks that the
  second capture resumed (`held`, the same book), and a test that the row of a work found by its title carries the work's title was
  added (the title path reaches the same call as the DOI path). Recorded, not changed: (1) a stop between the moment `stages.reconcile`
  marks the fetch done and the moment `_resume` sets the kind leaves the book a `web page` for good, since the next capture takes the
  early return of a done fetch; the title and the identity keys set after `reconcile` already had this gap, and closing it means
  changing that early return, which F does not name. (2) F's affected areas name `_Lookup.address`, which F leaves unchanged: a
  request by address builds its own row and carries no title, as step 1 asks. The test of step 1 for an address is that path's
  existing code, not a new test.
- Verification as run after the review, the plan's line: `engine.tests.test_crawlworks engine.tests.test_capture_url`, Ran 284, OK.
- Step 4, the early warning: a fresh read-only copy of the live request store, read with the worktree's `agentworks` as F leaves it:
  48 rows, 48 valid, `check` gives the stored pair for all 48; none open, none vetoed by a loose form, none routed elsewhere; 48 read
  as sound, none drifted, none refused.

### The copy to main (Increment F, steps 5 and 6)

- Each increment was copied to main in order, while no crawl run was in progress, by a scratch script that took the crawl's run
  lock with main's own `crawlguard.acquire_run_lock` and replaced each file as that increment's worktree commit holds it. The first
  copy waited about 18 minutes for a run that held the lock. For A and B the script held a `BEGIN IMMEDIATE` transaction on the live
  request store from before the check until after the files were replaced, then rolled it back, having written nothing. The check,
  made under the lock with the `agentworks` of that increment's own commit (read through an SQLite backup): for A and for B, 48 rows,
  48 valid, `check` giving the stored pair for all 48, the store read with none refused and none skipped; for B also, no queue row,
  no `url` identity key and no request on a host that B adds to the arXiv hosts.
- After each copy, main's diff against its HEAD for that increment's paths was the same, byte for byte, as the worktree commit's
  diff for them. The plan file was left out of the copies of A to E, since each worktree commit holds the plan as it then stood and
  A's holds the region approved before C's rework; it is in F's commit, as the worktree's last commit holds it with this section
  added, and its text above the review record was checked equal to main's approved text first.
- Each increment's verification was rerun in main and committed through the helper with exactly its paths and its `Plan:` trailer:
  A, `test_agentworks`, Ran 132, OK (`d7a2a72`); B, the five modules, Ran 636, OK (`6105577`); C, the four modules, Ran 659, OK
  (`a6435c6`); D, the nine modules, Ran 1140, OK (`f317527`); E, the four modules, Ran 749, OK (`875afbe`); F, `test_crawlworks`
  and `test_capture_url`, Ran 284, OK.
- The store was read again with main's code after B's copy and after F's: both times 48 rows, all valid, none skipped, none refused.
- `python3 -m kb crawl-status`, read only, from `engine/` in main after F's copy: the code is not covered by the approval ("the
  engine's code or its model settings have changed since the plan was approved: approve again"), as it should be until the owner
  runs `crawl-approve`.
- Not run: the whole suite. The plan names none wider than each increment's modules.
