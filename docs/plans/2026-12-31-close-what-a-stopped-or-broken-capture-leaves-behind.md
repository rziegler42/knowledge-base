# Close what a stopped or broken capture leaves behind

Status: Completed
Created: 2026-12-31
Candidate: none (five small faults of the captures, found by reviews and test runs; no direction is needed)
Specs: pipeline, fetchers

## Goal

Five small faults in what a capture leaves when it is stopped or meets a broken answer or file:

- **A refused redirect leaves the redirect's answer open.** `capture_url.make_redirect_handler` refuses a redirect by
  raising from `redirect_request`. urllib calls it from `http_error_302` before it reads and closes the 3xx answer, so that
  answer's file, and the socket under it, stay open until they are collected.
  - A run of `test_capture_url`, `test_capture_arxiv`, `test_fetcher_liquipedia` and `test_crawlfetch` with
    `-W error::ResourceWarning` printed five lines about it (2026-12-31).
  - A run that collected after each test (`gc.collect`) put the two sockets in:
    - `test_capture_url.HeldHostTest.test_a_redirect_to_a_held_host_is_refused_and_the_book_is_failed`;
    - `test_capture_arxiv.HeldHostTest.test_a_redirect_to_a_held_host_fails_the_fetch`.
  - The same run put a third warning, a temporary folder never cleaned up, in
    `test_crawlfetch.Shared.test_the_capture_of_a_candidate_through_the_policy_refuses_a_private_address_and_makes_no_book`.
    It sets up a helper test case by hand and never runs that case's own cleanups.
- **A resumed Liquipedia capture keeps no title.**
  - A first capture sets the book's title from the query's `page.title` before its done mark.
  - A capture resumed after a stop goes through `capture_url._resume`, which gives a title only to a PDF.
  - The first of the fetcher's two calls of `_resume` comes before the query, so the fetcher has no title to give there. The
    second comes after the query, with `page.title` at hand, and gives none either.
- **The crawl's sweep says it leaves an orphan with a filed payload for the capture to adopt, and it weeds it.**
  - `crawlfetch._sweep` weeds every active orphan of the crawl's whose stage `fetched` is not done, payload or not.
  - The row of a dead run goes back to the queue (`crawlstate.requeue_stale`) unless it is at its tries. Its retry finds the
    weeded book with its `capture_failed` event, makes it active again (`crawlfetch` `adopt`) and adopts the payload.
  - A row at its tries is made `failed`, and its book stays weeded with its payload. The behaviour is sound for a crawl's book;
    the docstring is what is wrong.
- **A load of PDF files can leave a duplicate book in two rare cases** (the plan
  `2026-11-19-load-pdf-files-from-a-folder-into-the-library`, which states them as residue):
  - A hard kill between making the book and claiming its hash leaves an empty live book of the owner's that the index does
    not name. The next load of the file makes a second book.
  - A capture of the crawl that looked up the hash before the claim files a second book of the same bytes. That plan asks the
    owner to load with the stop file in place, and nothing checks it.
- **A book whose earlier filing by `capture-file` does not validate makes that file refuse on every load**, until the owner
  weeds the book by hand. That plan kept this on purpose, because the command did not weed a book it had not just made.

When the plan is done:

- a refused redirect closes its answer, and the run of those four modules prints no line about an unclosed socket, a
  temporary folder or an ignored exception;
- a resumed Liquipedia capture gives the book the page's title, once its payload is adopted;
- the sweep's docstring says what it does, and a test shows the retry adopting the payload of a swept orphan;
- `kb capture-file` refuses to run while a crawl run holds the run lock, and at its start finishes or sets aside an empty book
  that a kill left, so neither case leaves a duplicate between a load and the crawl;
- `kb capture-file` sets aside a book of its own whose earlier filing does not validate, and files the file as a new book.

## Scope

- `capture_url.make_redirect_handler`: when `redirect_request` refuses a redirect, for any reason including
  `check_host_allowed`, it closes `fp` (the 3xx answer) before it raises. A redirect that is followed is left to urllib, which
  reads and closes it. Nothing else in the fetch changes.
- `test_crawlfetch.py`: the test that sets up a helper case by hand also registers that case's cleanups.
- `capture_url._resume` gets a keyword `page_title`, used by the Liquipedia fetcher:
  - `_finish_adopted` sets it with `_set_title` after a good adoption, whatever the payload's primary file, as it sets `title`
    for a PDF. A title is set only when the book has none, so a repeat changes nothing.
  - A payload that fails its check gets no title.
- `fetchers/liquipedia.py`:
  - The version's source keeps the query's `page.title` (`title`).
  - The first call of `_resume` passes the current version's source `title`, only when it is a `str`; the second passes
    `page.title`.
  - A version filed before this change has no `title` in its source, so the book keeps no title at the first call, as today.
    No such book is half done today: the count of 2026-12-31 found none in the library.
  - The title in a source was written after the fetcher's check against the contact's name (`_repeats`) passed, and is
    cleaned by `set_metadata` as every title is.
- `capture_url._resume`'s docstring no longer says that a resumed Liquipedia page keeps no title.
- `crawlfetch._sweep`: the docstring says that an orphan with a filed payload is weeded as well. The retry of its row, if its
  row has tries left, makes it active again and adopts the payload. The code does not change.
- `capture_file`:
  - The command holds the crawl's run lock (`crawlguard.acquire_run_lock`) for the whole load, inside its own lock, as a
    `with` around its loop over `load`, as it holds its own lock today.
    - A new context manager, `capture_file.locks(index_root)`, takes both locks in that order and releases both when its block
      ends, however it ends. It is not left to the generator's `finally`, which runs only when the generator is closed.
    - While a crawl run holds the run lock, it is refused with a fixed reason that names the stop file, before any file is
      read, and nothing is filed.
    - `load`'s docstring says the caller holds `locks`. `capture` called alone, and the command's other refusals, stay as they
      are.
    - The run lock makes the second case impossible for the crawl: no capture of the crawl runs during a load.
  - At its start, with both locks held, `load` looks once through the library for an **empty book of this command's**:
    - active and not `auto_filed`;
    - of the kind `paper`;
    - with no version;
    - whose only identity key is `sha256`.

    Such a book is what a kill leaves, before or just after the claim of its hash. Then:
    - When the index names this very book for its hash (a kill after the claim), it is left: the next load of the file finishes
      it as an unfinished holder, as today.
    - Otherwise (no entry, a stale one, or another book) it is weeded with a `capture_failed` event and a fixed reason. It has
      no version, so nothing is lost, and the next load of the file files a fresh book. Its hash is not claimed for it: an
      empty book of the owner's that held the hash would make the crawl answer `held` for that PDF and drop it.
    - A weeded book's state is read back. If the state cannot be set or does not read `weeded`, the whole load is refused
      with a fixed reason before any file is read, so that no second live book is made beside it. (`_weed` passes over a
      failed write; the pass does not use it as it is.)
    - A root that cannot be read (`KbError`) is passed over; the pass neither fails nor refuses the load. A book whose `sha256`
      key holds more than one value is not of this shape and is left.

    The pass reads every book's root once: 1.4 s over the 7,884 books of 2026-12-31, which held no such book.
  - The order in `capture` stays: the book is made before its hash is claimed, so that the owner's own captures of an address
    (`capture-url`, `capture-arxiv`, `capture`), which take neither lock, find a live book.
  - `_file` writes the new source of a holder with an earlier payload only once `stages.reconcile` has adopted that payload,
    not before the check as today. A payload that fails its check leaves the version's source as it was, so a book of another
    capture is never taken for one of this command's at a later load.
    - The order for such a holder is: `_holds`, the `filed` event (`_note_filed`), `stages.reconcile`, the source write, the
      mark. The event stays before `reconcile`, as the earlier plan's review set it, so that a stop after the done mark cannot
      leave a finished book with no event. The `_file` docstring says this order.
    - A payload that holds these bytes and fails its check still gets the `filed` event, as today. No rule reads that event
      (E's rule reads the source, `_state` the stage), and it is written once for each hash.
    - A stop between the done mark and the source write leaves the earlier source on a finished book. A source of this
      command's names the same bytes; another holder keeps its own source, as it would if this command had not adopted it.
    - The new source of a fresh version, and of a version with no payload, is written as today.
  - A holder that is `unfinished` is weeded when both of these hold:
    - It is a book of this command's: it has one version, and that version's source, **read before** `_file` writes the new
      source, has a `file_name` and no `address_asked`.
    - Its earlier payload is filed and either reads as a regular file whose bytes are not this file's, or fails
      `stages.reconcile`'s check.
    - A payload that cannot be opened or read (an `OSError`) is not taken for a wrong one: the file is refused, as today.

    The weeding:
    - The book gets a `capture_failed` event with a fixed reason, and the state `weeded`.
    - Its state is read back. The file is filed as a new book, as for a stale holder, only when the state reads `weeded`.
    - A state that cannot be set or read back refuses the file with a fixed reason, and nothing new is made. (`_weed` passes
      over a failed write, which suits a book the run just made; here it would leave two active books.)

    Any other unfinished holder is refused as today.
- The paragraph on `capture-file` in `docs/specs/pipeline.md`:
  - the load needs the run lock free;
  - an empty book a kill left is finished or set aside at the next load;
  - a book of the command's whose filing does not validate is set aside;
  - the sentence on the order says why the book is made first.

  The case the spec keeps: a capture of the same bytes by one of the owner's address commands, run during a load, can still
  file a second book.
- Tests in `test_capture_url.py`, `test_fetcher_liquipedia.py`, `test_crawlfetch.py`, `test_capture_file.py` and
  `test_capture_file_command.py`, and the docstrings of the changed functions.

## Non-goals

- The other faults of the arXiv fetch that its security review recorded (an old id spelled with a subject class, permanent
  failures that are retried, the PDF address before a redirect, a blacklisted `www.arxiv.org`).
- A load that waits for the crawl: it is refused, and the owner writes the stop file and runs it again.
- A capture by one of the owner's address commands of the same bytes during a load (above).
- A crawl's book that the sweep weeded and whose row ran out of tries: it stays weeded with its payload, as today.
- The aliases that the Liquipedia fetcher adds after `_resume` (a non-goal of the plan
  `2026-12-31-finish-a-resumed-capture-after-a-stop-and-find-a-paper-filed-from-an-arxiv-mirror-page`).
- Repairing books that the two rare cases may already have made. Listing two live books with one hash is an owner's
  question; nothing here weeds a finished book.

## Assumptions and constraints

- Engine edits void the crawl approval. Each increment is built in a worktree and copied into main under the run lock, and
  the owner approves the crawl once, after the last copy.
- `crawlguard.acquire_run_lock` is the lock every owner command that writes beside the crawl takes (`crawlrefetch.apply`,
  `crawlrelease`, `crawlrewall`, `crawlrejudge`, `crawlwithdraw`), and is refused as they refuse it. Both it and the
  command's own lock are non-blocking, so their order cannot deadlock.
- urllib's `http_error_302` calls `redirect_request` before it reads and closes the answer (Python 3.15). `do_open` closes
  the connection on any error while the head is read.
- A version made by `capture-file` has a source with `file_name` and no `address_asked`, and the command makes one version.
  A capture of an address writes `address_asked`.

## Completion criteria

1. A test shows that a refused redirect, for each kind of refusal in `redirect_request`, closes the 3xx answer it was given.
   The test fails on today's code. The run of `test_capture_url`, `test_capture_arxiv`, `test_fetcher_liquipedia` and
   `test_crawlfetch` with `-W error::ResourceWarning` prints no line about an unclosed socket, an implicitly cleaned temporary
   folder, or an ignored exception.
2. Tests show:
   - a Liquipedia capture stopped after its payload is filed, then resumed, leaves the book with the page's title, the kind and
     the keys of a first capture, and one `filed` event; this fails on today's code;
   - the same through the second call of `_resume` (another address that leads to the page);
   - a version whose source has no title, or a title that is not text, leaves the title empty and does not fail;
   - a payload that fails its check gets no title.
3. A test shows that an orphan of the crawl's with a filed payload, weeded by the sweep, is made active by the retry of its row
   and holds the adopted payload with one `filed` event.
4. Tests show:
   - the command is refused while the run lock is held, files nothing and leaves the lock with its holder;
   - `locks` takes both locks when they are free, and both are free again when its block ends normally, by an error, and
     with a `load` generator broken out of early and still referenced;
   - the command runs a load when the run lock is free, and leaves it free;
   - an empty book of the command's left by a kill before the claim (simulated with the weeding after an error switched off)
     is weeded at the next load, which files the file as one live book; this fails on today's code (two live books);
   - the same when another live book holds the hash, and when the entry is stale;
   - an empty book that the index names for its hash (a kill after the claim) is left by the pass and finished by the load,
     as today;
   - the pass leaves alone a book with a version, one with a `url` or `arxiv` key, an `auto_filed` book, a book of another
     kind, one that is not active, and one with two `sha256` values, and passes over a root it cannot read;
   - when the state of an empty book cannot be set, the load is refused, files nothing, and no second live book exists.

   The existing tests of the order pass unchanged.
5. Tests show:
   - a book of `capture-file`'s whose earlier payload holds other bytes is weeded with a `capture_failed` event, and the file is
     filed as a new book; this fails on today's code;
   - the same for an earlier payload that fails its check;
   - when the state cannot be set, the file is refused, no new book is made, and the next load (with the store working)
     weeds the book and files the file;
   - a payload that cannot be read, and an unfinished holder of another kind of source, are refused as today;
   - an unfinished holder of another kind of source whose payload holds these bytes but fails its check keeps its source, and
     is refused at the first load and again at a second. Today's code refuses it too, though it rewrites the source; the test
     checks the source, which fails on today's code, and guards E's rule, which without the change to `_file` would weed the
     book at the second load.
6. The existing tests named in each increment's verification line pass.

## Increments

### Increment A — Close a refused redirect's answer, and the test that leaves a folder

**Outcome:** the first fault of the Goal is closed.
**Dependencies:** none.
**Affected areas:** `engine/kb/capture_url.py` (`make_redirect_handler`), `engine/tests/test_capture_url.py`,
`engine/tests/test_crawlfetch.py`.
**Steps:**
1. Write the test of criterion 1: a stand-in answer handed to `redirect_request` for each refusal. See it fail.
2. Close `fp` before each refusal is raised, and register the helper case's cleanups in the crawlfetch test.
3. Write the docstring.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_capture_url engine.tests.test_capture_arxiv engine.tests.test_fetcher_liquipedia engine.tests.test_crawlfetch
engine.tests.test_fetchers`. The output is read for the lines of criterion 1. The fetchers build on `capture_url.fetch` for
captures without a policy. The crawl's fetches go through `webclient`, which has its own connection code and is not changed.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind#A`.

### Increment B — Give a resumed Liquipedia capture the page's title

**Outcome:** the second fault of the Goal is closed.
**Dependencies:** none.
**Affected areas:** `engine/kb/capture_url.py` (`_resume`, `_finish_adopted`), `engine/kb/fetchers/liquipedia.py`,
`engine/tests/test_fetcher_liquipedia.py`, `engine/tests/test_capture_url.py`.
**Steps:**
1. Write the tests of criterion 2. See the first fail.
2. Add `page_title`, keep the title in the source, and pass it at each call, as the Scope says.
3. Write the docstrings.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_fetcher_liquipedia engine.tests.test_capture_url engine.tests.test_capture_arxiv engine.tests.test_crawlfetch`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind#B`.

### Increment C — Say what the sweep does with an orphan whose payload is filed

**Outcome:** the third fault of the Goal is closed.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlfetch.py` (the docstring of `_sweep`), `engine/tests/test_crawlfetch.py`.
**Steps:**
1. Write the test of criterion 3. It is expected to pass on today's code, and guards the behaviour. If it fails, stop and
   report: the retry does not adopt what the sweep weeded, and the fix is not this plan's.
2. Correct the docstring.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_crawlfetch`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind#C`.

### Increment D — Load PDF files only while no crawl runs, and take up an empty book a kill left

**Outcome:** the fourth fault of the Goal is closed.
**Dependencies:** none.
**Affected areas:** `engine/kb/capture_file.py`, `engine/tests/test_capture_file.py`, `engine/tests/test_capture_file_command.py`,
`docs/specs/pipeline.md`.
**Steps:**
1. Write the tests of criterion 4. See the test of the empty book whose hash the index does not name fail.
2. Add `locks` and use it in the command, and add the pass at the start of `load`, as the Scope says.
3. Write the module's docstring and the paragraph of the spec.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_capture_file engine.tests.test_capture_file_command engine.tests.test_crawlguard`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind#D`.

### Increment E — Set aside a book of capture-file's whose earlier filing does not validate

**Outcome:** the fifth fault of the Goal is closed.
**Dependencies:** D, which changes the same module.
**Affected areas:** `engine/kb/capture_file.py`, `engine/tests/test_capture_file.py`, `docs/specs/pipeline.md`.
**Steps:**
1. Write the tests of criterion 5. See the first two fail.
2. Weed such a holder and file the file as a new book, as the Scope says.
3. Write the docstring and the sentence of the spec.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_capture_file engine.tests.test_capture_file_command`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind#E`.

## Verification for the plan as a whole

A and B both change `capture_url.py`, in different functions: B's line runs `test_capture_url` after both. C changes a
docstring and adds a test. D and E change the same module, and E's line covers it after both. After each copy into main its
verification is rerun there. After the last copy, `python3 -m kb crawl-status`, run from `engine/`, shows that the code is
not covered until the owner runs `crawl-approve`.

## Risks and sensitive actions

- The change voids the crawl approval: the owner runs `crawl-approve` after the copies.
- `kb capture-file` now holds the crawl's run lock while it runs:
  - It refuses while a crawl runs. The owner writes the stop file, waits for the run to end, and loads.
  - A crawl run that starts during a load exits at once and logs that a run is in progress.
  - `crawl-status` then shows the load's process as the holder of the run lock.
  - The owner's other commands that need the run lock refuse until the load ends.
- Increment E reverses a choice of the plan `2026-11-19-load-pdf-files-from-a-folder-into-the-library`. The command weeds an
  owner's book it did not just make, though only one it made itself, by the source it wrote, that never finished and whose
  filed payload reads as wrong. The weeded book keeps its files and events. Increment D weeds an empty book of its own (active,
  of the owner's, a `paper`, with no version and one `sha256` value) when the index has no entry for its hash, a stale one,
  or one naming another book; it leaves one the index names, which the load finishes. Such a book holds no file, and keeps
  its events.
- No model call, network request or secret is involved. Increment A adds the closing of a refused redirect's answer, in the
  code every capture without a policy goes through. Increment B writes a title from a page's source into a book; it passed
  the same check as a first capture's title, and is cleaned as every title is.

## Review record

**Codex, through the review engine** (rounds 1 and 2 `gpt-6.1-terra`, round 3 `gpt-6.2-sol`): 3 rounds of a bound of 3, not
converged. Every finding was applied:
- Round 1: a broken holder is replaced only once it reads back as weeded.
- Round 2: the locks are held by a context manager around the command's loop, not by the generator's `finally`.
- Round 3:
  - the pass at the start of a load refuses the load when an empty book does not read back as weeded;
  - `_file` writes a holder's new source only after the adoption, so a failed check cannot erase what marks a book as one of
    this command's;
  - the Risks name every case of the pass.

**The reviewer agent**, 3 exchanges of a cap of 6.
- The first exchange gave ten findings, two blocking:
  - The cause of the open sockets was wrong. urllib closes the connection on any error; the leak is a refused redirect's
    answer. A run that collected after each test confirmed it, and found the test that leaves a temporary folder.
  - Claiming the hash before making the book would let the owner's own address captures, which take no lock, file a
    duplicate. The order stays, and a pass at the start of a load takes up the empty book a kill leaves instead.

  The others were applied:
  - the title from the query, and set only after a good adoption;
  - the source read before it is rewritten;
  - a payload that cannot be read is not taken for a wrong one;
  - the sweep's rows out of tries;
  - the spec's sentence on the order;
  - the verification's reasons.
- The second exchange closed all ten and gave no blocking finding. Applied:
  - the pass leaves an empty book the index names, and weeds the rest rather than claiming a hash, which would make the
    crawl drop that PDF;
  - negative tests of the pass;
  - a source title that is not text is not passed.
- The third exchange, on the round-3 changes, gave no blocking finding. Applied:
  - the order in `_file` is stated, with the `filed` event kept before the check, as the earlier plan's review set it;
  - why a payload that fails its check keeps that event;
  - which sources name the same bytes after a stop.

Nothing is left open for the owner.

## Deferred work

None yet.

## Result

### Increment A

Built in a git worktree on top of 7644d8f.
- `capture_url.make_redirect_handler`: `redirect_request` now wraps the old body, moved to `_checked`. On any refusal it
  closes `fp` and re-raises the refusal.
  - When `fp` is `None`, as four existing tests hand it, there is nothing to close.
  - A failure to close is passed over, so the refusal is what is reported.
- `test_crawlfetch.py`: the helper case's cleanups run (`doCleanups`), and a failing one fails the test.
- Test: `RefusedRedirectTest` in `test_capture_url.py`, one subtest for each refusal in `redirect_request`, each pinned to its
  `FetchError` and reason.

Verification, run from the worktree root with the engine's venv and an empty `KB_CONFIG_DIR`:
- The new test on the code before the change: all six subtests failed, because the answer was not closed.
- A first form of the fix closed `fp` always. Four existing tests that hand `None` then raised `AttributeError`, so the close
  became conditional.
- The plan's line (`test_capture_url test_capture_arxiv test_fetcher_liquipedia test_crawlfetch test_fetchers`,
  `-W error::ResourceWarning`): 580 tests, OK, 4 skipped.
  - No line about an unclosed socket, an ignored exception or an implicitly cleaned folder.
  - The same modules printed five such lines before the change.

Review: the reviewer agent, 1 exchange of a cap of 6, gave no blocking finding.
- Applied:
  - each subtest asserts the refusal's type and reason, not any exception;
  - a failure of the helper case's cleanups is no longer silent.
- Noted:
  - an `HTTPError` from urllib's own `redirect_request` cannot be reached from `_fetch`, which sends a GET to a redirect code;
    if it were, the answer would be closed twice, which is harmless;
  - no new test shows a followed redirect; the existing redirect tests pass.

Not run: the whole suite.

### Increment B

Built in the same worktree on top of Increment A's commit.
- `capture_url._resume` takes `page_title`. `_finish_adopted` sets it after a good adoption, only when it is text.
- `fetchers/liquipedia.py`:
  - the source keeps the cleaned `page.title` (`title`);
  - the first call of `_resume` passes the source's title when it is text;
  - the second passes `page.title`.
- The docstrings of `_resume` and `_set_title` say so.
- Tests: six in `test_fetcher_liquipedia.py` (`Capture`), and `title` among the pinned keys of a Liquipedia source.

Verification, run from the worktree root with the engine's venv and an empty `KB_CONFIG_DIR`:
- The new tests on the code before the change: the two title tests failed, with the title empty. The four others passed, as
  the criterion expects.
- A first run of the plan's line failed only on the pinned keys of a source, the planned change; `title` was added there.
- The plan's line (`test_fetcher_liquipedia test_capture_url test_capture_arxiv test_crawlfetch`,
  `-W error::ResourceWarning`): 549 tests, OK, 4 skipped, no warning lines.
  - The count includes Increment C's one new test, which was in the tree, uncommitted, at the time.

Review: the reviewer agent, 1 exchange of a cap of 6, gave no blocking finding.
- Applied: `_set_title`'s docstring names a page's own title.
- Not done here:
  - `docs/specs/book.md`, which lists what a Liquipedia source adds, does not name `title`. The plan does not name that spec,
    so the edit is on the owner's list.
  - The test checks a first capture's keys through `sha256` only.
  - `test_capture_url.py` needed no change, though the plan names it.

Not run: the whole suite.

### Increment C

Built in the same worktree on top of Increment B's commit. No code changed.
- `crawlfetch._sweep`'s docstring says that an orphan whose payload was filed but not marked done is weeded too. The retry of
  a row with tries left revives it and adopts the payload; a row out of tries is made `failed`, and its book stays weeded.
- Test: `test_an_orphan_whose_payload_was_filed_but_not_marked_done_is_weeded_by_the_sweep_and_the_retry_revives_and_adopts_it`
  in `test_crawlfetch.py`. A death at the `done` mark, then the stale sweep and the retry. It checks the sweep's
  `capture_failed` reason, the row `kept` with the same book, the book active, the stage done, one `filed` event, no new
  request and no second book.

Verification, run from the worktree root with the engine's venv and an empty `KB_CONFIG_DIR`:
- The new test passed on the code before the change, as the plan expects; it guards the behaviour.
- The plan's line (`-W error::ResourceWarning -m unittest engine.tests.test_crawlfetch`): 295 tests, OK, after the review
  fixes.

Review: the reviewer agent, 1 exchange of a cap of 6, gave no blocking finding.
- Applied:
  - the docstring and the test's name say "filed but not marked done", so they no longer read against the existing test
    of a book whose payload was filed and marked done;
  - the test checks that no new request is made and that the sweep's reason is on the `capture_failed` event.

Not run: the whole suite.

### Increment D

Built in the same worktree on top of Increment C's commit.
- `capture_file.locks` takes the command's own lock, then the crawl's run lock. It refuses with a fixed reason that names
  the stop file while a crawl run holds the run lock, and it releases both however its block ends. The `capture-file`
  branch of `__main__.py` holds it around its loop. The increment's Affected areas leave that file out, though the Scope
  asks for the change.
- At the start of `load`, `_take_up_empty` makes one pass over the library for an empty book of the command's:
  - a book the index names for its hash is left;
  - any other is weeded with `capture_failed`, and its state is read back; a book that does not read `weeded` refuses
    the load;
  - a root that cannot be read is passed over;
  - so are a root whose keys are not a mapping, and a book with a version folder but no current version;
  - an index that cannot be read refuses the load;
  - an event log that cannot be read does not stop the weeding.
- Docs:
  - the module docstring and the spec's `capture-file` paragraph (`docs/specs/pipeline.md`) say so;
  - so does `engine/README.md`: its lines on the command's refusals and on the stop file had become false. The plan does
    not name that file; AGENTS.md asks that a changed command be recorded where the project documents it.
- Tests:
  - `EmptyBooks` and `Locks` in `test_capture_file.py`;
  - in `test_capture_file_command.py`, a run refused while a crawl run holds the run lock, then a load once it is free.

Verification, run from the worktree root with the engine's venv and an empty `KB_CONFIG_DIR`:
- The new tests on the code before the change:
  - six failed as expected: the two of `locks`, the empty book before the claim, the empty book with another holder or
    a stale entry, the refusal when the state cannot be set, and the command test;
  - the guards of a book the index names and of books of other shapes passed.
- The plan's line (`test_capture_file test_capture_file_command test_crawlguard`, `-W error::ResourceWarning`): 176
  tests, OK, after the review fixes.

Review: the reviewer agent, 1 exchange of a cap of 6, gave no blocking finding.
- Applied:
  - the module docstring had not been written;
  - `engine/README.md`, as above;
  - a root whose keys are not a mapping no longer ends a load in a traceback;
  - an index error in the pass is a refusal;
  - an event log that cannot be read no longer stops the weeding;
  - tests of these, and of the book with a version folder.
- Left:
  - the refusal names no book;
  - an `OSError` from listing the library is the command's exit 1, as for other commands;
  - no test covers a state that is set but does not read back `weeded`.

Not run: the whole suite.

### Increment E

Built in the same worktree on top of Increment D's commit.
- `capture_file._holds` tells the same bytes, other bytes and a payload that cannot be read apart.
- `_file`'s order for a holder with an earlier payload is now `_holds`, the `filed` event, `reconcile`, the source write,
  then the mark. The source is written only when `reconcile` has adopted the payload. `_file` returns `WRONG` for other
  bytes or a failed check.
- `capture` reads `_of_ours` before `_file`. A book of the command's whose payload is wrong is set aside with `_set_aside`,
  which reads its state back, and the file is filed as a new book. A book that cannot be set aside refuses the file, and
  nothing new is made. Any other unfinished holder is refused as before, with the same reason.
- The module docstring, `_file`'s docstring and the spec's `capture-file` paragraph say so.
- Tests in `test_capture_file.py` (`Filing`): six. The old test of a holder with other bytes being refused is replaced,
  since E reverses it, as the Risks say; its checks of the stage and the payload are kept in the new test.

Verification, run from the worktree root with the engine's venv and an empty `KB_CONFIG_DIR`:
- The new tests on the code before the change:
  - failed as planned: other bytes, a failed check, the refusal when the state cannot be set, and the source of another
    holder, at both attempts;
  - passed as guards: another source, and two versions.
- The plan's line (`test_capture_file test_capture_file_command`, `-W error::ResourceWarning`): 72 tests, OK, after the
  review fixes.

Review: the reviewer agent, 2 exchanges of a cap of 6.
- First exchange, one blocking finding: the test of a payload that cannot be read failed every open, so the input file was
  refused before the payload was reached. Fixed: only the payload's open fails, and the test checks that it was reached.
- Also applied:
  - the source is not written when `reconcile` is blocked;
  - the other-bytes test checks the stage and the payload;
  - the module docstring;
  - the next step of the refusal test runs through `load`.
- Second exchange: all closed, no new finding.
- Left: no test covers `reconcile`'s `blocked` outcome here.

The edit to `capture_file.py` was first refused by the command gate as an inline script. A run of the same script from a
scratch file was then stopped by the harness, and the owner allowed that one run.

Not run: the whole suite.

### The plan as a whole

Each increment was copied into main in turn, its diff compared with the worktree commit's (the same each time), and its
verification line rerun in main, with the engine's venv and an empty `KB_CONFIG_DIR`:
- A, 580 tests OK with no warning lines.
- B, 548 tests OK. The first run had 7 errors, all `BlockingIOError` (`Errno 35`) where a test starts a child process,
  while the machine could start no new process; the rerun passed.
- C, 295 tests OK.
- D, 176 tests OK.
- E, 72 tests OK.

B's line ran `test_capture_url` after both A and B. E's line ran after D and E, the two increments that change
`capture_file`. Every recorded verification stands, and nothing was invalidated by a later increment. The crawl approval is
voided by the engine changes; the owner runs `crawl-approve`.

Not run: the whole suite.
