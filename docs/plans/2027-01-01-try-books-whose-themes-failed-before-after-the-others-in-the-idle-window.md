# Try the books whose themes failed in earlier windows after the others, in the idle window

Status: Completed
Created: 2027-01-01
Candidate: none (a correction that follows from a measured fault: since the new order of the idle window, one book whose themes are refused uses all of the themes' time)
Specs: population

## Goal

In each idle window, the books whose themes have not failed are planned first. A book whose themes were refused, or met an unexpected
error, in an earlier window is planned only when the batch has room after the others. It is not set aside: a refusal by a model can pass, so
the book is still tried whenever there is room and time.

What is measured (the crawl log of 2027-01-01):

- One book, whose id ends `WC9K1V`, has been `failed` with the reason `refused` in every window since 13:12Z.
- The books are planned oldest first (`crawlidle._eligible` walks `sorted(library.list_books())`), so this book is the first of each batch,
  and the first call of each run.
- Before the new order of the plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`, the themes had about 180 seconds of a
  300-second window. The book took its share, and 3 to 5 other books were made after it in each window (13:46Z to 14:38Z).
- Since that plan the themes have about 112 seconds: the window of 15:56Z gave them 15:57:43Z to 15:59:39Z. The refused book's first try took
  most or all of it (an inference: a `themes` line is written after the run and has no seconds), and the windows of 16:00Z and 16:11Z made no book.

That is the drafter's reading; the owner may correct it.

**Why a note and not the run records.** The records of earlier runs cannot carry the memory. `themerun.plan` writes a new record for every
batch (`themerun.py`, `plan`), and `_earlier_records` reads the 20 newest (`RUNS_READ`, which also serves `_made_with` and stays as it is). A
book moved to the back leaves no new failure: it is either out of the batch, with no item, or cut before its first call, `waiting` with no
attempt (`Cut` charges no try). So after about 20 batches its failure would age out and it would come back to the front by age, then be moved
back again, in a cycle. A note per book, kept until its themes are made, does not age out. The design is the drafter's call.

## Scope

- A new module `kb/themerefused.py`: one small note for each book and version whose themes failed in the idle window for a reason that is the
  book's, holding the number of such failures. It is kept in the index root with the functions of `cardstate` that `themeoverflow` uses
  (private folders, no link followed, one rename, a file of another user or readable by others refused), in the folder `card-runs/theme-refused`.
  It holds no text of a book and none of a reply, and it is derived data that can be deleted at any time.
- `themerun._run_names` leaves that folder out of the runs it lists, as it leaves out `themeoverflow.RUN`.
- In `crawlidle`, after each run of themes (`_book_lines`): a book whose item ended `failed`, or `waiting` with an attempt charged (a first
  try that failed and whose retry the window's end cut, which `_book_lines` already writes as `failed`), with the reason `refused` or
  `an unexpected error (...)`, has its note's count raised by one; a book made (`done`) has its note removed. An item keeps only the reason of
  its last try, so a refusal followed by a retry that failed as a call reads `failed`. So the reason `failed` counts too, **once the window's
  probe of the model entries (`_answers`, which the window already asks after a run with a failed try) asked at least one entry for this
  batch and every entry it asked answered**, and the run was not stopped by `STOP_AFTER` failures in a row (`report["stopped"]`, the engine's
  own sign that the cause is not the books): a call that failed while the models answer is then taken as the book's. An `ok` from a probe
  that asked nothing, because every entry had answered for an earlier batch of the window, does not count `failed`. When the probe says an entry is down, or is not asked (the themes' time or the stop file
  came first), `failed` does not count, since "a model that does not answer is not the book's fault". An overflow is set aside by
  `themeoverflow` and never counts. Each failed item raises its note once a run.
- In `crawlidle._eligible`: the walk keeps its order (oldest first) and its early stop at `BATCH`. A book with a note for its current version
  is kept aside instead of being assessed; if the walk ends with fewer than `BATCH` chosen, the books kept aside are assessed and chosen after
  the others, fewest failures first, then by id. The walk goes on past a noted book to fill the batch, so it reads at most one more book
  for each noted book it passes, and its note besides; `_assess` is called on no noted book while the others fill the batch, and only until
  the batch is full.
- `population.md`, item (3) of the idle window's "What it does" bullet: the order, the note, and what counts. The same sentence says the window
  plans "a run when none is open"; the code plans a new run for every batch and never takes up an open one, so the sentence is corrected.
- The module docstring of `crawlidle.py` ("Which books").

## Non-goals

- A limit on the tries of a book whose themes are refused, or setting it aside. That would be a new rule with a way back for the owner.
- `themes-run`, the owner's command: it neither reads nor writes the note, and its order is unchanged.
- Why this book's themes are refused. That is a question about the book and the model, for the owner.

## Assumptions and constraints

- A refused answer is never saved in the journal, so each try of the book asks its refusing call again, and the ask after the refusal. A book
  placed last is often reached just before the themes' end; its call is looked at only before it starts, so it can run into the 120 seconds
  kept for the weave, as any call in flight at that end does. That is accepted.
- A book cut between its refused call and the ask after it is charged no try, and its note is not raised. The note stays as it was.
- A book whose note cannot be read is treated as having none (it is planned by age, as today): the read of the note turns a `KbError` into no
  note itself, before the handler of `_eligible` that passes over a book on a `KbError` could leave the book out. A note that cannot be written
  leaves the book as it was: the window goes on.
- The change is in `engine/kb/`, so the owner runs `crawl-approve` after it is in main.

## Completion criteria

1. In a window with a book that has a note and books that have none, the books with none are planned and made first; the noted book is planned
   after them in the same batch when there is room, and is made when time is left. Tested with the injected clock and the scripted model.
2. A noted book is still planned when it is the only book left, and its note is removed when its themes are made.
3. A refusal and an unexpected error raise the note's count, and so does a failed call when the probe says the models answer; a failed call
   with an entry down or not asked, an overflow, a cut and a book made by the owner's `themes-run` do not. A note of another version of the
   book does not count, and a note that cannot be read is no note.
4. Among noted books, fewer failures come first, then the lower id.
5. The books are assessed (`_assess`) in the new order only until the batch is full, and a noted book is not assessed while the batch fills
   without it. Tested by noting the books assessed.
6. The note refuses what is not a book, a version or a count (a whole number from 1 to 1000000; a raise past the top keeps the top), a file of another user, a link and a file readable by others, as `themeoverflow`'s
   does; a note that cannot be read holds nothing.
7. `population.md` says the order and the note, and no longer says that an open run is taken up.
8. `engine.tests.test_themerefused`, `engine.tests.test_crawlidle` and `engine.tests.test_themerun` pass in the worktree, and again in main after the copy.

## Increments

### Increment A — Note the books whose themes the window could not make, and plan them after the others

**Outcome:** the idle window's themes go first to the books with no note; a noted book waits for room in the batch and is still tried.
**Dependencies:** none.
**Affected areas:** `engine/kb/themerefused.py` (new); `engine/kb/themerun.py` (`_run_names` only); `engine/kb/crawlidle.py` (`_eligible`,
`_book_lines`, the module docstring); `engine/tests/test_crawlidle.py`; a new `engine/tests/test_themerefused.py`; `docs/specs/population.md`
(item (3) of the idle window's "What it does").
**Steps:**
1. Write the tests first, and see them fail:
   - the note: written, raised, read, removed; refused for a bad book, version or count, a link, a file of another user or readable by others;
     a note that cannot be read holds nothing; the folder is not listed as a run;
   - a window whose first run refuses a book (scripted as the existing failure tests script it, `REFUSED`) writes the note with a count of 1;
     an unexpected error does too; an overflow does not; a refusal whose retry the window's end cuts (the item left `waiting` with one
     attempt) writes it too; a refusal followed by a retry that fails as a call (`failed`) writes it when the probe says the models answer,
     and a failed call writes nothing when the probe says an entry is down;
   - a book with a note that cannot be read is planned by age, as one with no note;
   - with a note written directly (not by a record, whose names come from real time), the next window plans the books with no note first and
     the noted book after them, and makes it when time is left;
   - with no time left after the others, the noted book is not begun, and its note is unchanged;
   - a noted book alone is planned and made, and its note removed;
   - two noted books: fewer failures first, then the lower id; a note of an older version does not count;
   - the books assessed: in the new order, only until the batch is full, and no noted book when the others fill it.
2. Write `kb/themerefused.py` after `kb/themeoverflow.py`: `raise_count`, `count`, `remove`, with `RUN = "theme-refused"`, and leave `RUN`
   out in `themerun._run_names`.
3. In `_book_lines`, raise the note of an item that it writes as `failed` (status `failed`, or `waiting` with an attempt) with `refused` or
   an unexpected error, and return the items it wrote as `failed` with the reason `failed`. In the themes loop of `make_step`, after
   `_answers` returns `ok` having asked at least one entry for this batch (the set `answered` grew), and when `report["stopped"]` is not set,
   raise the note of each of those items, once a run; and remove the note of an item made; a
   `KbError` of the note is passed over.
4. In `_eligible`, keep a book with a note for its current version aside in the walk, and add the books kept aside, sorted, when the walk ends
   short of `BATCH`.
5. Update the docstring and item (3) of `population.md`.

**Verification:** from the root of the tree under test, with the standing environment:
`engine/.venv/bin/python -m unittest engine.tests.test_themerefused engine.tests.test_crawlidle engine.tests.test_themerun`.
It is run in the worktree, and again in main after the copy.
**Evidence:** the one local commit, with the trailer `Plan: 2027-01-01-try-books-whose-themes-failed-before-after-the-others-in-the-idle-window#A`.

## Verification for the plan as a whole

Increment A's verification, run in main after its copy. After the owner's `crawl-approve`, the next windows of the crawl log are read, and the
result reported, not gated: the books made in each short window, where the refused book comes, and whether it is reached.

## Risks and sensitive actions

- **The engine changes, so the crawl approval is void until the owner runs `crawl-approve`.** The change is built in a worktree and copied
  into main, as before.
- **A new file in the index root.** It is written with the same guarded functions as the other notes of the card runs and holds only ids and
  a count. Deleting the folder returns every book to its place by age.
- **A note for a failed call that was not the book's.** The probe is one short call: a timeout on a long piece, a server under load, or a
  local fault that `themerun` also names `failed` (a journal or filing write) can note a book whose models answer the probe. A note changes
  only the order, and it lasts until the window makes the book; deleting the note or the folder undoes it.
- **Notes left behind.** A note is removed only when the window makes the book. When the owner's `themes-run` makes it, or the book's version
  changes, the note stays; it changes no order (the book has themes, or the note is of another version), and the folder may be deleted.
- **A noted book can wait long in a library with many books waiting for themes.** It is planned whenever a batch has room, which happens when
  fewer than 20 books wait; the log will show whether it is reached.

## Review record

- Codex (review engine), round 1 of 3: one finding, applied (a criterion on the calls of `_assess` that could not be met became a bound by the
  batch being full).
- Reviewer agent, exchange 1 of 6: two blocking findings, applied by this redesign (the records age a failure out; the spec sentence named did
  not exist), and five not blocking, applied (the walk of the whole library, the count of `_assess`, the reasons that count, the cost of a
  refused call, the tests' records).
- Codex (review engine), round 2 of 3: two findings, applied (an item left `waiting` after a first failure is counted; the bound on the walk
  was corrected). Round 3 of 3, the bound: two findings, applied (a refusal whose retry failed as a call is counted, through the probe that
  the window already asks; a note that cannot be read is no note, before the handler of `_eligible`). No round is left.
- Reviewer agent, exchange 2 of 6: no blocking findings; three not blocking, applied (a repeated `failed` of the book's own, now counted when
  the models answer; a bound on the count; the notes left behind, named under Risks).
- Reviewer agent, exchange 3 of 6, on round 3's changes: no blocking findings; four not blocking, applied (the raise for `failed` sits in the
  loop after the probe; only a probe that asked counts; a run stopped by failures in a row counts no `failed`; the risk of a note for a call
  the book did not cause, under Risks).

## Deferred work

- A limit on the tries of a book whose themes are refused, with the owner's way back, if the log shows refused books pile up.

## Result

The whole plan: Increment A is done, and the plan is Completed. Its verification was run in the worktree and is run again in main after the copy; the
reading of the crawl log after the owner's `crawl-approve` is reported, not gated.

### Increment A

- **Done:** `kb/themerefused.py` (the note: `write`, `read`, `count`, which reads a note that cannot be read as 0, `raise_count`, capped at `TOP`, and
  `remove`); `themerun._run_names` leaves `theme-refused` out; `crawlidle._eligible` keeps noted books aside and adds them, sorted by (count, id), only
  when the walk ends short of `BATCH`; `_book_lines` raises the note for a refusal or an unexpected error, removes it for a book made, and returns the
  books that failed as a call, whose notes the themes loop raises only when `_answers` asked an entry for that batch (the set `answered` grew), said
  `ok`, and the run's `stopped` is not set; the module docstring and item (3) of the idle window in `population.md`, which no longer says an open
  run is taken up.
- **Verification as run,** from the worktree root with the standing environment:
  `engine/.venv/bin/python -m unittest engine.tests.test_themerefused engine.tests.test_crawlidle engine.tests.test_themerun`: 259 tests, OK. The first
  run had one failure: a test read the order of two run records made in the same second, whose names end in a random suffix; it now reads the order
  of the log lines, and the class then passed five runs in a row. With the old `crawlidle.py` in place, 9 of the first 12 new window tests failed;
  the 3 that passed are those that no note is written.
- **Not run:** the rest of the engine's tests; nothing outside the three modules reads the note or `_book_lines`.
- **Review:** reviewer agent, exchange 1 of 6 for the increment: no blocking findings; five not blocking. Applied: two tests renamed for the stop
  file they use, and a test added that drives the themes' deadline past a noted book (F1); a test that a refusal is noted when an entry is down
  (F2); a test that a note of another user counts 0 (F3). Accepted as written: an unexpected error is noted even when three failures in a row
  stopped the run, as the plan's Scope says (only `failed` depends on the stop), and its effect is on the order only (F4); the check of the whole
  `stopped`, not only a stop by failures in a row, behaves the same, since a run cut by the window's stop never reaches the probe (F5).
