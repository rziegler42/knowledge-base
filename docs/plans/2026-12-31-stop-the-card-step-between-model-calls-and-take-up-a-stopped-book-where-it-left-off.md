# Stop the card step between model calls, and take up a stopped book where it left off

Status: Completed
Created: 2026-12-31
Candidate: none (a correction of the stop file's reach in the card step, which the spec already asks for: the spec says the stop file is looked at between every model call)
Specs: docs/specs/card.md, docs/specs/population.md

## Goal

The stop file and the run's time budget end the crawl's `card` step within about one model call, not at the end of a pass of the card
queue. A book whose card was cut short keeps the calls already made: a later run takes it up from them, instead of asking the models
again. A unit of `cards_per_day` taken for a book that a cut pass never served is given back. A run that is not stopped makes the same
calls in the same order as today, so each model is still loaded once a pass.

What is true now, measured from the crawl log on 2026-12-31 (the engine venv's Python, at commit 3886790): the run
`20261231T141800Z-ec5bb8` spent 14:50 to 15:40 UTC in the `card` step, which follows `judge` directly, for three books (two cards made,
one book with a failed call), so about 30 model calls at about a minute and a half each. A stop file made at 15:08 took effect at 15:40,
when the pass ended; the run held the run lock for 82 minutes against a time budget of 60 (`crawlrun.RUN_SECONDS`), because the budget
does not cut a card pass. The next run (15:43) planned the third book as a new queue run, and the calls saved for it under the first
run were not used. Of the 450 crawl runs since 2026-12-20 that made a card, the median made 3 cards; the card step's length is set by the
calls of a few books, not by their number, so a batch of books would not shorten it.

## Scope

- `cardmake.make_model_part` takes an optional `stop` (a function that returns the reason for stopping now, or `None`), which needs a
  journal as `allow` does, and looks at it before each call that is not in the journal (where it already pauses for a model it is not
  serving) and again before a refused answer is asked once more; a stop raises `cardmake.Stopped`, which, like `Pause`, is not a
  `KbError`, with the calls made so far in the journal.
- `cardqueue.run` takes the same optional `stop`, looks at it before each book it serves and passes it on; when it stops, the book stays
  `waiting` with no attempt counted, the manifest is saved, the cut pass is not counted as a pass, the catalog is rebuilt if a card was
  filed, and the report says why it stopped (`"stopped"`: the reason, or `None`) and which books it never served in this call. The
  `cards-queue` command gives no `stop` and so is never stopped this way; its printed report gains the `"stopped"` key and, from the
  plan, a count of carried journals (0).
- The crawl's `card` step gives the queue a `stop` that looks at the stop file and at the time budget, and looks at both again after
  each queue call returns and before its first probe, so a stop that came during the last call of a pass is a stop too. A pass that is
  stopped ends the step quietly with one `skipped` line and its fixed reason, no probe of a model, no count toward `cardqueue.PASS_CAP` and no
  `stage_bound` trip. **What is charged is as today, except for the cut pass itself**: a book whose call failed in the cut pass, which no
  probe has cleared, is not charged a try; books dropped by the queue, books it could not plan, and books whose failure a probe of an
  earlier pass of the same step showed to be the book's are charged as they are today.
- **Units given back**: each book the cut pass never served (still `waiting` with no attempt, no model call made for it in this step and no call saved in this run beyond those it was carried with, a stop inside the book before its first call included; a book whose card was filed, with or without a model call, a book dropped, and a book whose call failed are never one) gets its unit of
  `cards_per_day` back for the plan's day on which it was taken (`crawlstate.release_card`); a unit of an earlier day is not given back.
- The `card` step keeps the names of its own recent queue runs, newest first and at most 20 (`<index root>/crawl/card-run.json`,
  private, written whole), and plans the next run with `cardqueue.plan(..., carry_from=<those runs>)`: for each model book of the new run,
  the newest journal of that book and version among those runs, in a run that has a manifest naming the book, whose expected header and
  identity match, is copied into the new run before any call, and the manifest item is marked `carried` with the name of the run it came from. A book that a run leaves out (the
  ceiling, the batch limit, the order of requested works) can so be taken up by a later run while its run is among the 20. A journal that
  does not match, cannot be read, cannot be copied or is missing is not carried, and the book starts from nothing, as today; no refusal
  of the carry-over refuses the plan or ends the run.
- **A carried journal that fails on replay** (a saved call that is not the call being made, an answer that is not valid, calls the card
  does not make, raised while the saved calls are replayed: `cardmake.JournalFault` or `cardstate.Stale`) is removed from the new run, its
  content hash is remembered by the step (`card-run.json`) with the name of the run that rejected it, and kept until that run leaves the
  step's list of 20, so that no copy of it in any run the step can carry from is carried again (a copy is made only by a carry, which
  skips a rejected hash, so every copy is in a run that was on the list when it was rejected), and the
  book is made from nothing in the same call, once, instead of being dropped; the journals of other runs are never changed or removed; a fault in saving a new call, and a
  journal that was not carried, are treated as today. `carried` is optional when a manifest is read, so a run written before this change
  can be carried from.
- The text that says how far the stop file reaches and what a cut step costs: `docs/specs/card.md` (the stop of a card in the making,
  and the run of the queue), `docs/specs/population.md` (the card sentence of the crawl runner, the stop file), the README (the stop
  file; the notes on the card pass and on a card step cut short by the time budget), `engine/README.md` where it says the same, the
  `cardmake`, `cardqueue` and `crawlcards` docstrings, and the comment of `crawlrun.RUN_SECONDS`.

## Non-goals

- `themes-run` and the idle window do not call the card queue; they share its lock and its folder, which are unchanged.
- Batching the books of a card run: the measurements above show it would not shorten the step.
- The disk floors stay a look before each unit and each pass; they are not added to the look between calls.
- A book taken up from a carried journal, or one that made calls before a cut, keeps the unit it used and takes a new one in the run that
  takes it up, as a book that fails and tries again does today (the count is too much, never too little).
- The options of a model entry that are not in a journal's header (temperature, context): a change of them alone does not stop a carry,
  as it does not stop a queue run taken up today.
- Removing old queue runs under `card-runs`: they are kept as today.
- A call that is under way when the stop file appears is not cut: the stop takes effect before the next call.

## Assumptions and constraints

- The journal already keeps every call as it is made (`cardstate.Journal` with `save`), and `make_model_part` already raises `Pause`
  before an unsaved call for a model it is not serving; the new look goes at the same place and adds no call.
- `journal.check_header` refuses a journal made for another card (another title, kind, pieces or text digest, conversion, entry, server
  or model of a task, prompt version); the carry-over checks the same header before it copies, so a card is never made from another text
  or another model. The saved calls themselves are checked only when they are replayed, which is why a carried journal that fails on
  replay restarts the book rather than dropping it.
- The run lock of the crawl serialises the steps of the crawl; the copy of a journal is one whole-file write (`cardstate.write`), made in
  `plan` before the queue run starts.
- Engine edits void the crawl approval, whose fingerprint covers `engine/kb/`: the work is built in a git worktree and copied into main
  under the crawl run lock, one increment at a time, with one `crawl-approve` by the owner at the end.
- Model calls are refused from a git worktree; the tests use fake launchers and make no call.

## Completion criteria

1. With a `stop` that answers after the first call, `make_model_part` raises `Stopped` before the second call, and the journal holds the
   first; the same card made again from that journal makes no call the first run made. A stop that answers while a first answer is
   refused prevents the second ask; that one call, whose answer was not accepted and so not saved, is asked again by the run that takes
   the book up. A `stop` with no journal is refused.
2. `cardqueue.run` with a `stop` that answers inside a pass leaves the book `waiting` with no attempt, counts no pass, saves the manifest,
   rebuilds the catalog only if a card was filed, and reports the reason and the books not served; with no `stop` its calls are those of
   today.
3. The `card` step, with the stop file made or the time budget spent inside a pass, ends with one `skipped` line with the fixed reason,
   makes no probe, trips nothing, charges no try to a book whose call failed in the cut pass, still charges dropped and unplanned books,
   and gives back the units of the books it never served.
4. A later `card` step takes the stopped book up from its saved calls, also when an intervening run left it out: the fake launcher is
   asked none of the calls already made. A journal whose header does not match is not carried; a carried journal that fails on replay is
   removed and the book is made from nothing, not dropped; a remembered list that is missing, unreadable or names a folder with no
   manifest is ignored.
5. The specs, the READMEs, the docstrings and the comment of `RUN_SECONDS` say what the code does.
6. The three increments are in main, `crawl-status` has been run there, and the owner has been told to run `crawl-approve`.

## Increments

### Increment A — The card queue stops before an unsaved model call when it is told to

**Outcome:** `make_model_part` and `cardqueue.run` take an optional `stop`; a stop inside a pass leaves the book waiting with its saved
calls, charges it nothing and is reported with the books not served. With no `stop`, the calls are those of today.
**Dependencies:** none.
**Affected areas:** `engine/kb/cardmake.py`, `engine/kb/cardqueue.py`, `engine/tests/test_cardmake.py`, `engine/tests/test_cardqueue.py`,
`docs/specs/card.md`.
**Steps:**
1. Write the tests first and see them fail: a `stop` that answers after the first call (no second call, the journal holds the first, the
   card made again from it repeats no call); a `stop` that answers while a first answer is refused (the second ask is not made, the
   refused answer is still given to `on_refused`); a `stop` with no journal (refused before any call); a `stop` that answers before a book
   is served (it is not served, and the report names it as not served); a stop that answers at the first look inside a book, before its first call (the book is named as not served); a cut pass that files a card with no model call (a book of
   metadata only) before it stops (that book is done and not named as not served); the queue's report and manifest after a stop (the book `waiting`
   with no attempt, the pass not counted, the reason given, the catalog rebuilt only when a card was filed in that call); with no `stop`,
   the calls are those of today and the report's `"stopped"` is `None`.
2. Add `class Stopped(Exception)` beside `Pause` in `cardmake`, with the reason, and the `stop` argument of `make_model_part`: refused
   without a journal, as `allow` is; looked at in `ask` just before the `allow` check of an unsaved call, and again just before the second
   `models.run_job` of a refused answer.
3. Add `stop` to `cardqueue.run` and `_serve`: look before each book, pass it on, catch `Stopped` in `_serve` as "stopped", end the pass
   and the loop at once, save the manifest, and return in the report `"stopped"` (the reason, or `None`) and `"not_served"` (the books
   that are still `waiting` with no attempt counted, for which no model call was made in this call, a stop inside `make_model_part` before
   the book's first call included, and whose journal in this run holds no call beyond those it was carried with; a book that ended in this call, a card
   filed with no model call included, a book dropped, and a book whose call failed in an earlier pass are never in it). A cut pass is not added to `manifest.passes`.
4. Say in the `cardmake` and `cardqueue` docstrings, and in `docs/specs/card.md` (the stop of a card in the making, and the run of the
   queue), that a caller may also stop a card before any unsaved call and that the calls made are kept.
**Verification:** from the root of the tree: `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_cardmake engine.tests.test_cardmake_earlier engine.tests.test_cardqueue`.
**Evidence:** one local commit, with the trailer `Plan: 2026-12-31-stop-the-card-step-between-model-calls-and-take-up-a-stopped-book-where-it-left-off#A`.

### Increment B — The crawl's card step stops inside a pass at the stop file and at the time budget

**Outcome:** the `card` step gives the queue a `stop` for the stop file and the time budget; a pass cut short ends the step quietly with
no probe, no count toward `PASS_CAP` and no trip, charges as today except the books whose call failed in the cut pass, and gives back the
units of the books it never served.
**Dependencies:** A.
**Affected areas:** `engine/kb/crawlcards.py`, `engine/kb/crawlstate.py`, `engine/kb/crawlrun.py` (the comment of `RUN_SECONDS` only),
`engine/tests/test_crawlcards.py`, `engine/tests/test_crawlstate.py`, `README.md`, `engine/README.md`, `docs/specs/population.md`.
**Steps:**
1. Write the tests first and see them fail: the stop file made after the first call of a pass (one `skipped` line with `STOPPED`, no
   probe, the breaker not tripped, the book's journal kept, no try charged to it); the same for the time budget (`SPENT`); a cut pass
   with a book that the queue dropped and one it could not plan (both still charged); a cut after a probe cleared an earlier pass (the
   books that failed in that earlier pass still charged); the units of the books not served given back, none for a book whose card was filed in the cut pass (one of metadata only
   included), and none for a unit of
   an earlier plan day; `crawlstate.release_card` (one unit back, never below zero); the last call of a pass failing as the stop file appears or the budget is spent (no probe, the
   step ends with `STOPPED` or `SPENT`, the failure not charged); a pass with no stop is as today. Update the fakes of
   `cardqueue.run` in `test_crawlcards.py` to take `stop=` and to give `"stopped"` and `"not_served"`.
2. Add `crawlstate.release_card(conn, plan, day)`: one unit of `cards_per_day` back for that plan day, never below zero.
3. In `crawlcards._work`, note the plan day of the units it takes, pass `stop=` a function that returns `STOPPED` when
   `crawlguard.stop_requested(ctx.index_root)` and `SPENT` when `crawlrun.spent(ctx)`, and `None` otherwise; when the report says it
   stopped, or when the stop file or the budget answers after the queue call returns, end the loop with `stopped` set to that reason, before the probe and before the `waiting` count, so it is not a bound; give
   back the unit of each book that every pass of this step reported in `"not_served"` (a book for which a call was made in any pass of
   the step keeps its unit; a first answer refused and not asked again before a stop is a call made), when its day is still the plan's day; and in `_close` leave uncharged only the books whose
   call failed in the cut pass, charging the others as today.
4. Update the `crawlcards` docstring (the stop file, the disk floors, the passes, the units), the comment of `crawlrun.RUN_SECONDS`, the
   README (the stop file, between requests, model calls and moves, the card step included; the note that the card pass looks only between
   passes, removed; the note on a card step cut short by the time budget, which now gives back the units of the books not served),
   `engine/README.md` where it says the same, and the spec sentences on the crawl runner's cards and on the stop file in
   `docs/specs/population.md`.
**Verification:** from the root of the tree: `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_crawlcards engine.tests.test_crawlstate engine.tests.test_crawlrun engine.tests.test_crawlchain engine.tests.test_cardqueue`.
**Evidence:** one local commit, with the trailer `Plan: 2026-12-31-stop-the-card-step-between-model-calls-and-take-up-a-stopped-book-where-it-left-off#B`.

### Increment C — A later card step takes up a stopped book from its saved calls

**Outcome:** the `card` step remembers its last 20 queue runs and carries over the newest journal of each book that still matches, so a
book stopped part way repeats no call, also when a run in between left it out; a carried journal that fails on replay restarts the book.
Then the three increments are copied into main and the owner is told to approve the crawl again.
**Dependencies:** B.
**Affected areas:** `engine/kb/cardqueue.py`, `engine/kb/cardstate.py`, `engine/kb/crawlcards.py`, `engine/tests/test_cardqueue.py`,
`engine/tests/test_cardstate.py`, `engine/tests/test_crawlcards.py`, `docs/specs/card.md`, `docs/specs/population.md`.
**Steps:**
1. Write the tests first and see them fail: a step stopped after some calls, then a second step, asks the fake launcher none of the calls
   already made and files the card; a stopped book that the second step leaves out (the ceiling) is taken up by the third from its saved
   calls; a journal of another version, another conversion or another model entry (its name, server or model) is not carried, and that
   book starts from nothing with no failed try; a carried journal whose header matches but whose saved calls fail on replay is removed
   from the new run, and the book is made from nothing in the same pass, not dropped; the next run carries no copy of it, also one copied
   through a run in between that stopped before serving the book; the source journal in the older run is left as it is; a fresh step, reading the file from disk, does not carry a rejected
   copy from an older run; more than 200 rejections are all kept while their run is on the list, and one is dropped when its run leaves it; a fault in
   saving a new call of a carried book is handled as today; a run whose manifest was written before the change is carried from; a remembered list that is missing, unreadable, too long, holds a name
   that is not a valid run name, or names a folder with no manifest or whose manifest does not hold the book, is ignored for that name,
   and the step plans as today; a journal that cannot be read or written in the carry-over leaves that book with no journal and does not
   refuse the plan.
2. Add `carry_from` (a list of run names, newest first) to `cardqueue.plan`: after the items are planned and before the manifest is
   written, for each model item look through those runs that have a manifest naming the book and version, read the journal
   (`cardstate.read`), skip it when its content hash is one the step has rejected (`carry_reject`, given by the caller), check its header against the item's expected header and identity (`cardmake.new_journal`'s header and
   `check_header`), and write the first that matches under the new run, marking the item `carried` with that run's name; any `KbError` or `OSError` of a
   carry leaves that book with no journal. Let `cardstate` accept the `carried` mark of an item as optional when read (a valid run name),
   so a manifest written before the change is read as before. Report how many journals were carried.
3. In `cardqueue._serve` and `cardmake`, tell a fault raised while saved calls are replayed (the sequence check, `_recheck`, the check of
   calls the card does not make) from a fault in saving a new call; when a `carried` item's journal fails on replay, remove it from this
   run only, note its content hash in the report (`"rejected"`), clear the mark, save the manifest and make the card from nothing in the
   same call; any other fault and any
   other item are handled as today.
4. In `crawlcards._work`, read `<index root>/crawl/card-run.json` (a private file holding a list of at most 20 valid run names, and the
   rejected journal hashes, each with the name of a run on that list; anything else is read as none), and plan with `carry_from` and
   `carry_reject`. Write the file (private, through a temporary file and a rename) once the plan is made, with the new run's name first
   and the oldest names past 20 left off, and the rejections whose run has left the list dropped; and again after each queue call that
   reports rejected hashes, adding them with the new run's name, in the step's `finally` so a stop or a trip does not lose them. A failure
   to write it is a log line and not a failure of the step.
5. Say in `docs/specs/card.md` (the run of the queue) and in the crawl runner's card sentence of `docs/specs/population.md` that a book
   stopped part way is taken up by a later run of the crawl from its saved calls.
6. Copy A, B and C into main from their worktree commits under the crawl run lock (`crawlguard.acquire_run_lock` on the index root, held
   while the files are written), one increment at a time; rerun each increment's verification in main and commit each through the helper
   with its own trailer; then run `python3 -m kb crawl-status` from `engine/` in main and tell the owner to run `crawl-approve`.
**Verification:** from the root of the tree: `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_cardqueue engine.tests.test_cardstate engine.tests.test_crawlcards engine.tests.test_crawlsteps engine.tests.test_crawlchain`.
**Evidence:** one local commit in the worktree, with the trailer
`Plan: 2026-12-31-stop-the-card-step-between-model-calls-and-take-up-a-stopped-book-where-it-left-off#C`; in main, one commit for each
increment, each with its own trailer.

## Verification for the plan as a whole

Each increment's verification is run in the worktree, and again in main after its copy. B's line includes `test_cardqueue` so that A's
queue tests are rerun against B; C's line includes `test_crawlsteps`, which calls `cardqueue.plan`, and `test_crawlchain`, which runs
the steps in their chain. No wider run is named: the change is confined to the card queue, the card step, one counter of the crawl state
and the text that describes them, and the one other caller of the queue (`cards-queue`) gives no `stop` and no `carry_from`.

## Risks and sensitive actions

- A journal carried in error would give a book a card made from the wrong text or models. The carry-over copies a journal only when the
  header that `make_model_part` checks matches, and the header holds a digest of the text of the pieces read and the entry, server and
  model of each task; a test shows that a changed version, conversion or model entry is not carried.
- The remembered run names are read from a file in the index root: a name is used only when it is a valid run name (`cardstate._RUN`), so
  it cannot name a path outside `card-runs`, and only when that folder has a manifest naming the book, so a folder of the themes is never
  carried from.
- A unit given back lets one more card be made that day; only units of books for which no call was made are given back, and only on the
  plan day they were taken.
- The copy into main voids the crawl approval until the owner runs `crawl-approve`; the copy waits for the run lock, and the owner may be
  asked to allow the stop file.

## Review record

Two reviews of the plan, before approval.

- **Peer review**, through the review engine: codex, `gpt-6.1-terra` in rounds 1 and 2 and `gpt-6.2-sol` in rounds 3 and 4; the bound
  of 3 extended by one round on the owner's word; 4 rounds of 4, not converged at the bound. Every finding applied:
  - R1: a look before the second ask of a refused answer; a carry from the step's last 20 runs, not only the last; a carried journal that
    fails on replay restarts the book instead of dropping it.
  - R2: a book whose card was filed with no model call is never given its unit back.
  - R3: a look at the stop file and the budget after the queue returns and before the first probe; no journal of another run is changed
    or removed; the content hash of a journal that failed on replay is remembered, so no copy of it is carried again.
  - R4: a book stopped before its first call is not served, so it gets its unit back; the rejected hashes are written after each queue
    call, not only once the plan is made; a rejection is kept until the run that rejected it leaves the list of 20, with no count cap.
- **The reviewer agent**, two exchanges. The first gave three blocking findings, all applied: the units of `cards_per_day` that a cut
  pass would waste are given back for the books it never served; a cut pass leaves uncharged only the books whose call failed in it;
  `docs/specs/card.md` is named and changed. Its twelve other findings were applied too: test fakes, the stated output keys, the
  wording on `themes-run`, a `stop` needing a journal, a remembered run needing a manifest, carry errors not refusing the plan, the lock
  and the commits in main, and the verification lines. The second exchange closed all fifteen and gave no blocking finding. Its five
  points were applied: what counts as not served; `carried` optional when read; a restart only on a replay fault; and the one call a stop
  before a retry repeats.

Rejected: none. Left for the owner: whether the plan is approved after the peer review stopped at its bound with round 4's findings
applied but not reviewed again.

## Deferred work

None yet.

## Result

### Increment A

Built in the worktree `cardstop`.

- `cardmake.Stopped` (with the reason, and `called` when a refused first answer was not asked again), and the `stop` of
  `make_model_part`: refused without a journal, looked at before each call that is not saved and before the second ask of a refused
  answer. `stop` must not raise.
- `cardqueue.run` and `_serve` take `stop`: a look before each book, the run ends at a stop with the book waiting and no attempt, the
  pass not counted and the manifest saved. The report gives `"stopped"` and `"not_served"`: the books waiting with no attempt, no model
  call in this call (noted from the journal in memory, or from `Stopped.called`) and no call saved in the run beyond those carried
  (`_carried_calls`, 0 until Increment C). With a `stop`, every call gives the list, stopped or not, because Increment B gives a unit back
  only for a book named in every pass; it is read under the queue's lock. With no `stop` the list is empty and the calls are as before.
- Spec: `docs/specs/card.md`, the stop of a card in the making and the run of the queue.

Verification as run: the new tests, against the committed engine code, errored (the six first written; two existing tests that the
`-k stop` filter also picked errored, because the test helper now passes `stop=`). With `_no_call_saved` made to say yes always, the test of
calls saved by an earlier call fails. The plan's line, `PY engine.tests.test_cardmake engine.tests.test_cardmake_earlier
engine.tests.test_cardqueue` from the worktree root: 463 tests, OK; after the first review, 468, OK; after the second, 469, OK.

Review: the reviewer agent, two exchanges. Round 1 had one blocking finding: the new test of a stop with no journal had the name of an
existing test and so never ran (renamed). Applied too: `not_served` also needs no call saved in the run; the calls are counted from the
journal in memory instead of two reads of the file a book; both docstrings say `stop` must not raise; `StopTest` is above the main guard;
four tests for the cases step 1 names. Round 2 closed all seven and gave no blocking finding; applied: `not_served` read under the lock;
the docstring of `_serve`; a test of a `stop` that never answers.

### Increment B

Built in the worktree `cardstop` on A.

- `crawlcards._work` gives the queue a `stop` (`inside`: the stop file, then the time budget, never the disk) and looks at it again
  after every queue call, before any probe and the count of waiting books. A pass cut short ends the step with one `skipped` line, no
  probe, no bound and no trip. `_close` spares only the books that are `failed` after the cut pass and were not after the pass before;
  dropped books, books the plan left out and failures of an earlier pass are charged as before; a stop between passes and one between the
  probes are as before.
- The plan day of each unit taken is noted; on a cut, the books named not served by every pass of the step get their unit back through
  the new `crawlstate.release_card` (one unit, a checked day, never below zero) while the plan's day is still that day.
- The comment of `crawlrun.RUN_SECONDS`, the `crawlcards` docstring, the README (the stop file; the note that the card pass looks only
  between passes, removed; the note on a card step cut short by the time budget) and the two sentences of `docs/specs/population.md`.
  `engine/README.md` says nothing about the card pass and the stop file, and is unchanged.
- Recorded, not changed: a stop between taking the units and the first pass is today's stop before a pass and gives no unit back; a pass
  that ends with nothing waiting while the stop file appeared during its last call now writes the `skipped` line, and a book that failed
  for good in it is spared.

Verification as run: the new tests, against d904368 with the new test files, failed or errored (7 of 8 in `StopInsideAPass` and the
`release_card` test; the one that passed is a pass with no stop). After the review, with the look after the queue returns removed, both
subtests of the last-call test and the between-passes test fail. The plan's line, `PY engine.tests.test_crawlcards engine.tests.test_crawlstate
engine.tests.test_crawlrun engine.tests.test_crawlchain engine.tests.test_cardqueue` from the worktree root: 484 tests, OK; after the
review fixes, 484, OK.

Review: the reviewer agent, two exchanges. Round 1 had one blocking finding: the test of a last call failing as the stop came never
reached the look after the queue returns (the queue's own look caught it first); it now makes the stop after the pass, for the stop file
and the budget, and the between-passes test checks that no probe is made. Applied too: a book left out is charged in a cut pass; the
fakes give the two new keys; the look after the queue returns runs after every call. Round 2 closed them and gave no blocking finding.

### Increment C

Built in the worktree `cardstop` on B.

- `cardqueue.plan(carry_from=, carry_reject=)` copies, for each book the models card, the newest journal of that book and version from
  the listed runs whose manifest names them, whose digest (`cardstate.digest`) is not rejected and whose header is the one the card will
  be made with (every key, and the same keys). It marks the item and reports `"carried"`. Any refusal of a copy leaves that book with no journal.
- `cardmake.ReplayFault` (a `JournalFault`) is raised at the four replay checks. In `cardqueue._serve`, a carried item whose journal
  fails on replay, or is stale, has the copy removed from this run only. Its digest goes into the report's `"rejected"`, the mark is
  cleared, the manifest is saved, and the card is made from nothing in the same call. Any other fault is handled as before.
- `crawlcards` keeps `<index root>/crawl/card-run.json`: at most 20 run names, and the rejected digests, each with a run on that list;
  anything else is read as none. It is written privately, through `crawlguard._crawl_dir`, after the plan and, when a queue call
  reports rejections, in the step's `finally`. A failed write is one `failed` line.
- The two specs (`card.md`, the run of the queue; `population.md`, the crawl runner's card sentence) and the `crawlcards` docstring.
- Beyond the plan's text:
  - The item holds `carried_calls` beside `carried`, optional as a pair. Increment A's not-served rule needs the number of calls a journal was carried with.
  - `crawlguard._read_small` takes a size limit (default unchanged) and reads in a loop. That file is not in C's affected areas. The
    16 KB cap would have refused the 200-plus rejections step 1 asks to keep.
  - "Another version" was taken to mean the book's version. The source manifest must name the same version, and the journal's file
    name and header hold it. A prompt version is covered only by the check of every header key.
- Recorded, not changed:
  - The book that a step in between leaves out is made by a patch of `_waiting`, not by the ceiling.
  - A manifest from before the change is covered only by the reading test of an item with no mark, and by carrying from runs planned without a carry.
  - The digest of a carried journal is taken on each serve, and the mark is kept after a clean replay; the review found no path where
    that matters.
  - Rejections are lost if `cardqueue.run` raises, and are written once in `finally` rather than after each call; a lost rejection
    costs one more restart, never a wrong card.
  - A list with one bad entry is read as none, and the next write keeps only the new run.

Verification as run:
- The new tests, against cb49c16 with the new test files: all 21 failed or errored, counting subtests.
- The plan's line, `PY engine.tests.test_cardqueue engine.tests.test_cardstate engine.tests.test_crawlcards engine.tests.test_crawlsteps
  engine.tests.test_crawlchain`, from the worktree root: 424 tests, OK. After the review fixes, with `engine.tests.test_crawlguard`
  added for the change to it: 534, OK.
- With `carry_reject` emptied in the step, both tests of a rejection fail.

Review: the reviewer agent, two exchanges.
- Round 1 had two blocking findings, both tests that passed without reaching their case:
  - The test of a carry that could not be written made its source run inside the patch, so there was nothing to copy.
  - The test of a fresh step reading a rejection could not tell a skipped carry from a carried one that restarted.
- Both are fixed. Also applied:
  - a test of a rejected copy passed on through a run that stopped before serving the book;
  - a changed server, a changed model and another entry name;
  - the same-pass check;
  - the write through `_crawl_dir`;
  - the spec sentence moved to the run of the queue.
- Round 2 closed them and gave no blocking finding.

### The copy into main

A, B and C were copied into main from their worktree commits (d904368, cb49c16, 933988e), one at a time. Each copy waited for the crawl
run lock and held it while the files were written. For each copy, the diff in main over the increment's paths was the same as the worktree commit's.

Verification as rerun in main from the repository root, each before its commit:
- A's line: 469 tests, OK; committed 3ae15c8.
- B's line: 484 tests, OK; committed 148e009.
- C's line with `engine.tests.test_crawlguard`: 534 tests, OK; committed with this Result.

The engine changed, so the crawl approval must be renewed: the owner runs `crawl-approve`.
