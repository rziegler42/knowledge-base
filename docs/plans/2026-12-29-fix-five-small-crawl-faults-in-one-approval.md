# Fix five small crawl faults in one approval, with the README stop wording and a test escape

Status: Completed
Created: 2026-12-29
Candidate: none (small corrections that follow from findings of earlier reviews, checked against the code on 2026-12-29)
Specs: crawl-topics.md, population.md

## Goal

Five small faults of the crawl's code are corrected in one change, so that the owner runs `crawl-approve` once for all of them:

1. The read of the agent topics store, after it upgrades an old store, meets a store that vanished as a clear refusal and does not make
   a new store on that path.
2. `withdraw-kept` puts a book away only through the queue row that is that book's own row.
3. The shelf step writes no log line for a pass whose only news is books waiting for their cards.
4. The rows of removed requests that the requests step ends are counted in a log line.
5. The judge step, when an error that is not the book's fault ends it, names that error and not only the fixed settings sentence.

Beside them, with no engine code: both stop steps of the engine README say to wait for an empty `faults` as well as
`"running": false`, and a test file of the crawl compiles under `-W error` without an invalid escape.

## Scope

- `engine/kb/agenttopics.py` (`_open_read`), `engine/kb/crawlwithdraw.py` (`_row_status` and its caller in `apply`),
  `engine/kb/crawlshelves.py` (`_anything`), `engine/kb/crawlworks.py` (`run`, `end_removed`'s count), `engine/kb/crawlrefill.py`
  (the `works` log line), `engine/kb/crawlsteps.py` (the judge step's refusal).
- Their tests: `test_agenttopics.py`, `test_crawlwithdraw.py`, `test_crawlshelves.py`, `test_crawlworks.py`, `test_crawlrefill.py`,
  `test_crawlsteps.py`.
- Where a spec or the engine README states the behaviour changed (the shelf step's log line, the requests step's log line, the judge
  step's refusal, `withdraw-kept`'s check), the sentence is corrected in place.
- `engine/README.md`: the two stop steps (the placement order of steps for many proposals, and making `engine/.venv` again).
- `engine/tests/test_crawlrefill.py`: the bytes literals that hold `\u` and `\uff..` sequences.

## Non-goals

- Any other fault on the owner's list, the shelf name limit of the store included.
- A change to what `crawl-status` reports, or to how the runner reads the stop file.
- A change to which errors the judge step counts as the book's fault; only the text of the refusal changes.
- A change to what `withdraw-kept` lists or how its digest is made.
- Restarting or stopping the owner's crawl loop.

## Assumptions and constraints

- Read on 2026-12-29 at `a8e4c4f`:
  - `agenttopics._open_read` (lines 276-297): after an upgrade it calls `_write` (which opens with `create=True`) and then
    `_connect(..., create=False)`, which returns `None` when the file is gone; `_shape(None)` then raises an `AttributeError`, which
    neither `except` catches. If the file is removed between the first read and `_write`, `_write` makes a new empty store.
  - `crawlwithdraw._row_status` (lines 126-131) reads only the row's `status`; `apply` (lines 157-170) then rejects `row["row"]`, the
    candidate named by the book's `crawl_found` event, without checking that the row's `book_id` is that book.
  - `crawlshelves._anything` (line 43) counts `not_ready`, so a pass where nothing else happened writes a line each run.
  - `crawlworks.run` (line 599) discards `end_removed`'s count, and returns `None` before any count when no request is open;
    `crawlrefill.works` (lines 651-657), the only caller of `run`, logs only `said["ended"]`.
  - `crawlguard.acquire_run_lock` (line 119) takes the run lock as an exclusive, non-blocking `flock` on `<index root>/crawl.lock`,
    and a run takes it as its first check (`crawlrun`'s docstring, check 1).
  - `crawlsteps` (line 427): `raise crawlrun.StepRefused(JUDGE_SETTINGS) from None` for any `KbError` that is not the book's fault;
    `crawlrun` logs a refusal through `log.safe` (line 303).
  - `test_crawlrefill.py:1298-1300` holds `\u006c` and `\uff4c` sequences in bytes literals; in bytes they are not escapes, so the
    bytes are a backslash and the letters, which the test means (a JSON escape). Compiling the file with warnings as errors fails
    with `SyntaxError: "\u" is an invalid escape sequence`.
  - `crawl-status`'s `state` gives `"running": false` also when the run lock's state cannot be told, and lists that under `faults`
    (`crawlstatus.py:586-594`).
- Engine edits void the crawl approval, because its fingerprint covers `engine/kb/`. Increments A and B are built in a git worktree,
  committed there, and copied to the main tree in one sitting when no crawl run is under way (`pgrep -f 'python.*-m kb crawl-run'` finds
  none), then committed in main through the commit helper; the owner then runs `crawl-approve`. From the copy until then, the crawl's runs
  refuse. Nothing here makes or removes the stop file or restarts the loop.
- Increment C changes no file under `engine/kb/` and is made in the main tree.
- The tests are run from the root of the tree being tested with the main tree's pinned environment, with `KB_CONFIG_DIR` set to an
  empty folder: `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -W error::ResourceWarning -m unittest
  engine.tests.<module> ...`. Below, that interpreter and its options are written `PY`.

## Completion criteria

1. Each of the five faults has a test that failed before its change and passes after it.
2. The tests named in each increment pass.
3. `engine/README.md`'s two stop steps say to wait until `crawl-status` shows `"running": false` and an empty `faults`.
4. `test_crawlrefill.py` compiles with warnings as errors, and holds the same bytes as before in the literals changed.
5. The main tree holds the changes of A and B, and `crawl-status` says the code is not covered until the owner's `crawl-approve`.

## Increments

### Increment A — The agent topics read after an upgrade, and withdraw-kept's row check

**Outcome:** faults 1 and 2 are corrected.
**Dependencies:** none.
**Affected areas:** `engine/kb/agenttopics.py`, `engine/kb/crawlwithdraw.py`, their tests, any spec sentence on `withdraw-kept`'s
check (`docs/specs/crawl-topics.md`), and the engine README's account of `withdraw-kept`.
**Steps:**
1. In a worktree, write a test that removes the store between the upgrade write and the reconnect of `_open_read` (patching `_write`
   to remove the file after it runs) and expects a `KbError` that says the store went away; and one that removes the file before the
   upgrade write and expects that no store exists afterwards. See both fail.
2. In `_open_read`, raise the existing "went away while it was read" `KbError` when the reconnect returns `None`, and make the upgrade
   write one that cannot create a store: an option of `_write` (and of `_connect`) by which the write connection is opened with
   SQLite's `mode=rw` URI, which fails when the file is gone instead of making it, so that no check before the open can be raced;
   `_write`'s other callers are unchanged. With that option `_write` raises the same "went away" `KbError` when `_connect` returns
   `None` (the file gone before its look), and the `mode=rw` open fails into that `KbError` when the file goes between the look and
   the SQLite open. In that form `_connect` also tells a file that went away between its look that it exists and its look at its
   type (`os.path.lexists` false at the second look) from a path that is there and not a plain file, and raises the "went away"
   `KbError` for the first. Tests cover the three windows: the file removed before `_connect`'s first look, between its two looks,
   and after them and before the SQLite open (patching `sqlite3.connect` to remove it first); each expects that `KbError` and no
   file afterwards.
3. Write a test where the kept row named by a listed book's `crawl_found` event holds another book's id, and expect the book to be
   skipped as not put away and the row left as it was. See it fail.
4. Make `_row_status` take the book's id and return None when the row's `book_id` is not that book, and pass it from `apply`.
5. Correct any spec sentence that says what `withdraw-kept` checks of the row, and the engine README's account of `withdraw-kept`,
   which says it puts away exactly the books of the list read: it now says that a listed book whose queue row holds another book is
   skipped as not put away.
6. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_agenttopics engine.tests.test_crawlwithdraw` from the worktree root: OK, the new tests seen
failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-29-fix-five-small-crawl-faults-in-one-approval#A`.

### Increment B — The log lines of the shelf, requests and judge steps

**Outcome:** faults 3, 4 and 5 are corrected.
**Dependencies:** A (the same worktree; both are copied to main together).
**Affected areas:** `engine/kb/crawlshelves.py`, `engine/kb/crawlworks.py`, `engine/kb/crawlrefill.py`, `engine/kb/crawlsteps.py`,
their tests, and the spec or README sentences that describe those lines.
**Steps:**
1. Write a test of the shelf step where a pass has only books waiting for their cards and expect no `shelf` log line; keep a pass with
   waiting books and another event writing its line with the waiting count. See the first fail. Make `_anything` leave `not_ready` out.
2. Write a test of the refill's `works` that expects a `discover` line naming how many rows of removed requests were ended, with no
   request open; and one where the rest of the requests pass then fails (opening the library raises) and the line is still written
   before the failure line. See them fail. Make `works` call `crawlworks.end_removed` itself, first, and write the line at once when
   its count is above 0 (its own `try`, so that a log that cannot take a line does not lose the requests); `crawlworks.run` no longer
   calls it, and its docstring and the module's say so. Adjust the tests of `run` that relied on it ending the rows. Make
   `end_removed` end its rows in one transaction (`BEGIN IMMEDIATE`, then `COMMIT`, rolled back on any error, as `crawlstate` makes
   its changes), so that a failure part way leaves every row queued and a later pass ends and counts them all; test it with an update
   that fails after the first row, then a pass that succeeds and counts every row.
3. Write a test of the judge step where the judgement raises a `KbError` that is not the book's fault with a known text, and expect the
   `StepRefused` reason to hold both the settings sentence and that text. See it fail. Give the refusal the error's whole text after
   `JUDGE_SETTINGS`, still `from None`, with no cleaning or cut of its own: the run passes the whole reason to `log.safe` (`crawlrun`,
   line 303), which looks for the run's secrets in the whole text and for credential shapes in the cut text and a margin past it
   (`crawllog._text`, lines 98-114), and withholds the line if it finds one. Test that a credential-like value placed where a cut at the log's limit would split it is withheld from the log line and from
   the printed warning.
4. Correct the spec or README sentences that describe these three lines.
5. Run the verification and commit in the worktree. The files under `engine/kb/` that A changes and those that B changes are
   disjoint (A: `agenttopics.py`, `crawlwithdraw.py`; B: `crawlshelves.py`, `crawlworks.py`, `crawlrefill.py`, `crawlsteps.py`);
   if B needs to change a file under `engine/kb/` that A changed, stop and tell the owner. Then, when
   `pgrep -f 'python.*-m kb crawl-run'` finds no run, copy to main **while holding the crawl's run lock** every file under
   `engine/kb/` that A or B changed, as the commit that last changed it holds it (`git show <commit>:<path>`): one scratch script
   takes the lock with the main tree's own `crawlguard.acquire_run_lock` (the exclusive, non-blocking `flock` on
   `<index root>/crawl.lock` that every run takes first), stops without copying anything if the lock is held, replaces each file
   atomically, and releases the lock. A run that starts meanwhile finds the lock held and ends at its first check with `a run is in
   progress`, running no step, as when two runs meet; a run after the copy refuses at its fingerprint check until the owner's
   `crawl-approve`. Then, with no lock needed (nothing outside `engine/kb/` is in the fingerprint), copy every other file of A as A's
   commit holds it, check that main's diff against its HEAD for A's paths equals the worktree diff of A's commit, rerun A's
   verification in main and commit A through the helper with exactly A's paths; then copy every other file of B as B's commit holds
   it, check B's diff the same way, rerun B's verification and commit B with exactly B's paths. A file both changed (a spec or the
   README) is thus committed in A as A left it and in B as B left it. Run `python3 -m kb crawl-status` (read only, from `engine/` in main) and record in the Result whether it says the
   code is covered by the approval; it should say it is not. Tell the owner to run `crawl-approve`.
**Verification:** `PY engine.tests.test_crawlshelves engine.tests.test_crawlworks engine.tests.test_crawlrefill
engine.tests.test_crawlsteps` from the worktree root, and again with A's tests in main after the copy: OK, the new tests seen failing
first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-29-fix-five-small-crawl-faults-in-one-approval#B`.

### Increment C — The README stop wording and the test escape

**Outcome:** completion criteria 3 and 4 hold.
**Dependencies:** B (so that the test file changed here is the one B leaves).
**Affected areas:** `engine/README.md`, `engine/tests/test_crawlrefill.py`.
**Steps:**
1. In both stop steps of `engine/README.md` (the order of steps for many proposals, and making `engine/.venv` again with copies), say
   to wait until `crawl-status` shows `"running": false` and an empty `faults`, because `"running": false` is also shown when the run
   lock's state cannot be told.
2. In `test_crawlrefill.py`, write each `\u` and `\uff..` sequence of the bytes literals as `\\u` and `\\uff..`, so that the bytes are
   unchanged and the file compiles with warnings as errors. Check the bytes are the same by comparing the literals' values before and
   after in a scratch script.
3. Run the verification and commit in main through the helper.
**Verification:** `engine/.venv/bin/python -W error -c` compiling `engine/tests/test_crawlrefill.py`: no error; `PY
engine.tests.test_crawlrefill`: OK; the README change is read in the diff.
**Evidence:** the one commit in main with the trailer `Plan: 2026-12-29-fix-five-small-crawl-faults-in-one-approval#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. C changes `test_crawlrefill.py`, which B's
verification ran, so `PY engine.tests.test_crawlrefill` is rerun in C, as its verification says. Nothing wider is run: each fix is
inside one module and its own tests.

## Risks and sensitive actions

- The copy of A and B to main voids the crawl approval until the owner runs `crawl-approve`; the crawl's runs refuse until then. The
  copy is made only when no run is under way, and while the copy holds the crawl's run lock, so that no run starts during it. The lock
  is held for the copy alone, a few seconds; a run of the owner's loop that meets it ends as a run that meets another does.
- Fault 5 puts the text of an engine error into a log line and the run's refusal. The whole text passes through `log.safe` as every
  refusal does, before any cut, so a value that looks like a credential is withheld; the error texts of the judgement are made by
  the engine.
- No secret, network request or model call is added.

## Review record

Peer review of the plan through the review engine (bridge `ask-codex`): rounds 1 and 2 with `gpt-6.1-terra` (profile `standard`),
rounds 3 to 5 with `gpt-6.2-sol` (profile `second-opinion`, after the owner moved the Codex CLI from 0.163.0 to 0.180.0, which the
earlier version had refused). The bound was 3; the owner's level `ask` let it be extended twice, to the ceiling of 5. Outcome: not
converged at the ceiling; every finding applied, and the last round found one, in the same area as round 4's.

- Applied, R1-F1 and R2-F1 (major): the copy to main is made holding the crawl's run lock, so no run starts or runs during it.
- Applied, R1-F2, R4-F1 and R5-F1 (major): the write of an old-shape store cannot make a store that went away, in every window
  between `_connect`'s looks and the SQLite open (`mode=rw`), each with a test.
- Applied, R2-F2 and R3-F1 (major): the count of rows ended for removed requests is logged at once by the refill, and the rows are
  ended in one transaction, so no ended row goes uncounted.
- Applied, R3-F2 (major): the judge step's refusal carries the error's whole text, so the log's credential check sees all of it.
- Applied, R3-F3 (minor): `crawl-status` is read after the copy and its answer recorded.
- Applied, R4-F2 (major): A and B are committed in main each with its own versions of the files they share, the engine files being
  disjoint.
- Applied, R4-F3 (minor): the engine README's account of `withdraw-kept` is corrected in A.
- Rejected: none.
- Left for the owner: whether to go on with the plan although the review ended at its ceiling without converging.

## Deferred work

None.

## Result

### Increment A

- **Done:** `agenttopics._connect` takes `existing`: the write connection opens with SQLite's `mode=rw`, which makes no file, and a store gone
  between the two looks or before the open is the refusal "went away while it was read" (`WENT_AWAY`). `_write` takes `create`, which the
  upgrade inside `_open_read` sets false, and it raises the same refusal when there is no store. `_open_read` raises it when the reconnect
  after the upgrade finds none. `crawlwithdraw._row_status` takes the book's id and treats a row holding another book as changed, and `apply`
  passes it. The README's withdraw-kept paragraph says such a book is skipped; the spec's sentence (crawl-topics.md) says nothing about the row
  check, so it is unchanged.
- **Tests:** four tests in `VanishedDuringTheUpgrade` cover the four windows:
  - gone before the write's first look;
  - gone between its two looks;
  - gone before the SQLite open;
  - gone after the upgrade and before the read reconnects.

  Each expects the refusal and no file afterwards. One more test checks that the upgrade still narrows a group-readable store to 0600. The
  withdraw test gives a row another book's id and expects the book skipped as `NOT_PUT_AWAY`, with its events, its record and its row
  unchanged. Before the code change, the four window tests and the withdraw test failed (an AttributeError on None, a store made in two
  windows, the "not a plain file" message, the book put away). The permission test failed before its fix (mode 0640 kept).
- **Test fixture:** the shared fixture `RecordCase.crawl_book` leaves the row's `book_id` empty, so ten existing withdraw tests failed with the
  new check. The withdraw tests' `Case.crawl_book` now sets it, as the fetch step does when it files a row (`crawlstate`, the update of a
  fetched row). A read-only count of the live queue on 2026-12-29 found 4501 kept rows and none with an empty `book_id`.
- **Verification:** `PY engine.tests.test_agenttopics engine.tests.test_crawlwithdraw` from the worktree root: 205 tests OK. That is 208
  before the review fixes, less the four `Upgrade` tests the new class had inherited, plus the permission test.
- **Review:** one reviewer round, with the `reviewer` agent; nothing blocking.
  - Applied: the upgrade a reading makes again narrows a store others can read to 0600 (`_connect` narrows with `existing` as with
    `create`); the new tests take the old-shape store from a base class with no tests, so the four `Upgrade` tests no longer run twice; the
    README's skip sentence follows the steps of the move instead of coming before them.
  - Noted: the reviewer asked whether a rejected row of a book to finish or rescued could lack the book's id. `crawlstate.reject_kept` keeps
    `book_id`, and the only update that clears it moves a kept row back to `queued`, so no path was found. The live count covered kept rows
    only.

### Increment B

- **Done:**
  - `crawlshelves._anything` leaves `not_ready` out. A pass with only waiting books writes no `shelf` line, and a line written for another
    event still says `waiting N`.
  - The refill's `works` calls `crawlworks.end_removed` first and writes `requests for works: queued rows of removed requests ended: N`
    at once when N is above 0, under its own `try`. `crawlworks.run` no longer calls it, and its docstring and the module's say so.
  - `end_removed` lists the rows to end first. With none it writes nothing and takes no lock. Otherwise it ends them in one
    `BEGIN IMMEDIATE`/`COMMIT`, rolled back on any error.
  - The judge step's refusal for an error that is not the book's is `crawlsteps.judge_refusal(error)`: `JUDGE_SETTINGS` and the error's
    whole text in brackets, with no cut of its own, still `from None`.
  - The shelf sentences of crawl-topics.md and the README now say that waiting books alone write no line. population.md has a new sentence
    on the count line of the removed rows. No spec or README sentence described the judge refusal's text.
- **Tests:**
  - Two shelf tests: only waiting books give no line; another event gives a line with the waiting count.
  - Three refill tests: the count line with no request open; the count line written before the failure line when opening the library
    fails; no line with nothing to end.
  - One works test: a failure after the first row leaves every row queued and no transaction open, and the next pass ends and counts all 3.
  - Two judge tests: the refusal holds both texts and is raised `from None`; a full run, through the run tests' harness, withholds a
    credential that the log's cut splits from the `refuse` line and from the printed warning. The cut keeps `Bearer` and 3 characters of the
    token, so the cut text alone matches no credential pattern and only the margin finds it (checked in a scratch script).
  - Seen failing first: the waiting-only shelf test, the two refill count tests, the works test (run against the old `crawlworks.py`: one row
    was ended), the judge text test and the credential test.
  - Two existing tests of `run` that relied on it ending the rows now call `end_removed` before the pass, as the refill does.
- **Verification:** `PY engine.tests.test_crawlshelves engine.tests.test_crawlworks engine.tests.test_crawlrefill engine.tests.test_crawlsteps`
  from the worktree root: 500 tests OK, before and after the review fixes. B changed no file under `engine/kb/` that A changed.
- **Review:** one reviewer round, with the `reviewer` agent; nothing blocking.
  - Applied:
    - the run test class moved above the `__main__` guard;
    - `end_removed` opens its transaction only when there is a row to end;
    - a blank line after `judge_refusal`;
    - the count line reworded so it reads right for 1.
  - Left, outside the plan's files or scope, for the owner's list:
    - the docstring at the top of `crawlstate.py` still says `end_removed` ends a row in one statement of its own;
    - the rows the requests step ends for a variant of a removed address (`_end_vetoed`) are still counted by no line.
- **The copy to main (step 5):**
  - A scratch script waited until `pgrep -f 'python.*-m kb crawl-run'` found no run, which was at 17:30:22 UTC on 2026-12-29, after the run
    then in progress had ended.
  - It then took the run lock with the main tree's `crawlguard.acquire_run_lock`, and copied the six files under `engine/kb/` as the
    worktree commits hold them, each by atomic replace: A's two from `23bf308`, B's four from `a55dc0a`. It then released the lock.
  - A's other files were then copied from `23bf308` and committed through the helper as `31bb24b`. Its tree equals `23bf308`'s.
  - B's other files were copied from `a55dc0a`. Its main diff equals the worktree diff of `23bf308..a55dc0a`, and it was committed as
    `8d620e3`, whose tree equals `a55dc0a`'s.
  - Before the commits, the verification was rerun in main: A's tests gave 205 OK, and A's and B's six modules together gave 705 OK.
  - A first diff comparison for A and B compared empty diffs (zsh did not split a variable of paths). It was redone by comparing the
    commits' trees, which are identical.
  - `python3 -m kb crawl-status` (from `engine/`, read only) afterwards shows `"covered": false` and the reason that the engine's code
    changed since the plan was approved. The owner runs `crawl-approve`.

### Increment C

- **Done:**
  - Both stop steps of `engine/README.md` say to wait until `crawl-status` shows `"running": false` and an empty `faults`. They also say
    that `"running": false` is shown when the run lock's state cannot be told, and that `faults` names that and any fault of the lock
    file or the stop file. The two steps are the order of steps for accepting the picks, and making `engine/.venv` again with copies.
  - The three bytes literals of `test_crawlrefill.py` that held `\u` sequences write them with a doubled backslash. Because of B's tests,
    they are now at lines 1348-1350 rather than 1298-1300.
- **Verification:**
  - A scratch `ast` comparison of every bytes literal before and after found 39 and 39, equal.
  - `engine/.venv/bin/python -W error` compiling the file: no warning. The file before the change gave `SyntaxError: "\u" is an invalid
    escape sequence`.
  - `PY engine.tests.test_crawlrefill`: 179 tests OK.
  - The README change was read in the diff.
- **Review:** one reviewer round, with the `reviewer` agent; nothing blocking.
  - Applied: the README sentence no longer ties `faults` to the unknown lock state alone, since it also names a fault of the lock file or
    the stop file.

### The plan as a whole

- **Confirmed:** each increment's recorded verification stands. C changed `test_crawlrefill.py`, so it reran that module, as the plan says.
- **Not done:** nothing in the plan's steps.
- **Left for the owner's list:** the two items under Increment B's review.
- **Not pushed:** the commits.
