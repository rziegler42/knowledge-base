# Keep the card step's rejected journals when a queue call fails, and give back its units when no pass ran

Status: Completed
Created: 2026-12-31
Candidate: none (two small faults left by the plan `2026-12-31-stop-the-card-step-between-model-calls-and-take-up-a-stopped-book-where-it-left-off`)
Specs: population

## Goal

The crawl's card step (`kb/crawlcards.py`) keeps two things that it can lose today:

- **The journals that did not replay.** A carried journal that fails its replay is set aside, and its digest is kept in
  `<index>/crawl/card-run.json`, so that no later run carries it again. Today that happens in two ways:
  - `cardqueue.run` collects the digests in a list of its own and gives them back only in the report it returns. A call that
    raises loses them.
  - The step writes them once, in its `finally`, so a process killed after a queue call loses every digest of that run.

  A lost digest is carried again and fails again: it costs one more restart of that book, never a wrong card.
- **The card units of a step that never reached a queue call.** The step takes a unit of `cards_per_day` for each book it
  chooses, before it plans the queue run. It gives units back only for books that a cut pass never served. Two cases give
  none back:
  - a stop file or a disk floor seen at the look before the first pass (`_refusal`, which reads no time budget);
  - a plan the queue refuses (`StepRefused`).

  A time budget already spent is not among them: the first queue call then stops before serving any book, names every book in
  `"not_served"`, and the existing release of a cut pass gives their units back.

  Those books keep the units for the day, so fewer cards are made that day. The daily ceiling bounds the loss.

When the plan is done:

- A rejection reaches `card-run.json` after the queue call that found it, also when that call raises.
- A step that ends before it begins its first queue call gives back units on the day they were taken, for the books the
  Scope names.

## Scope

- `cardqueue.run` takes an optional list from its caller. `_serve` appends each rejected digest to it before it removes the
  journal and saves the manifest, so a save that fails still leaves the digest in the list. The report's `"rejected"` is
  unchanged: the digests rejected in that call.
- `crawlcards._work` passes its `pending` list, drops today's copy of the report's `"rejected"` into it, and writes
  `card-run.json` after each queue call that added to it. The write in `finally` stays, for a call that raised.
- `crawlcards._work` gives back, through `crawlstate.release_card`, units of chosen books whose unit day is still the plan
  day, when the step ends before it begins its first queue call. **No queue call begun** means the step ended, by a refusal or
  by any error, between taking the units and calling `cardqueue.run` the first time:
  - a refusal at the look before the first pass (the stop file or a disk floor): the units of the books the queue planned;
  - a `StepRefused` from the plan, or any other error before the first call: the units of every chosen book, since none was
    planned or the plan cannot be read. That includes an error while the books are still being chosen, for the units taken
    so far, so the guarded part begins at the first unit taken.

  The books the queue left out of a plan that worked keep their unit and are charged their `NOT_PLANNED` try, as today, once
  they are known. When the manifest cannot be read, they are not known: every chosen book gets its unit back, and no book is
  charged a try. An error after the left-out books are known gives back the units of the planned books, and the left-out books
  keep their unit and are charged their try. A
  chosen book that already has a card when the queue plans is neither planned nor left out, and keeps its unit, as the
  release of a cut pass does today.
- The docstrings that say when `card-run.json` is written and when units are given back (the `crawlcards` module,
  `cardqueue.run`, `crawlstate.release_card`), and the card step's sentence in `docs/specs/population.md`. That sentence
  also stops saying the step looks at the time budget between passes: it looks at the stop file and the disk floors there,
  and at the budget inside a pass.
- Tests in `test_cardqueue.py` and `test_crawlcards.py`. The four stand-ins of `cardqueue.run` in `test_crawlcards.py`
  (`stub_run` and three others) take the new keyword.

## Non-goals

- A rejection is kept for good once the write of `card-run.json` after its queue call completes. A process killed during
  the call, or after the call and before that write completes, still loses that call's rejections; those of earlier calls
  are kept. No write is made inside a call.
- A first queue call that was begun and then raised, before or after serving a book: its units keep today's rules. So do
  units of a pass that ran and then failed or tripped.
- A time budget spent before the first pass: the first queue call stops before serving any book, names every book in
  `"not_served"`, and the existing release of a cut pass gives their units back. No look at the budget is added.
- The units and tries of the books the queue left out of a plan that worked.
- `release_card`'s rule, the manifest, the carry and the replay checks are unchanged.

## Assumptions and constraints

- Engine edits void the crawl approval. The increment is built in a worktree and copied into main under the run lock. The
  owner approves the crawl once, after the copy.
- `_write_history` is one atomic write of a file of at most `MAX_HISTORY_BYTES`. One more write after a queue call with a
  rejection costs little, since rejections are rare.
- `release_card` never goes below zero, and gives back only on the day the unit was taken. A step that crosses midnight
  before its first pass gives back nothing for the earlier day, as the existing release does.
- `release_card` runs in a transaction that raises any error again, a `sqlite3` error included.

## Completion criteria

1. A test shows that a digest rejected by a call of `cardqueue.run` that then raises is in the caller's list, and that the
   step writes it to `card-run.json`. A second test shows that a failing manifest save after the rejection still leaves the
   digest in the list. Both fail on today's code.
2. A test with two queue calls shows that `card-run.json` holds the rejection of the first call when the second call
   begins. The test fails on today's code.
3. Tests show the units given back on that day, and none on another day:
   - a stop file and a disk floor seen before the first pass each give back the units of the planned books;
   - a left-out book keeps its unit and is charged its try;
   - a plan refusal gives back the unit of every chosen book;
   - an error raised while the books are chosen, after at least one unit was taken, gives back the units taken so far, and
     the error reaches the caller;
   - an error raised reading the manifest after a plan that worked gives back the unit of every chosen book, charges no try,
     and the error reaches the caller;
   - a release that fails is one `failed` line, and the step still ends with its own reason or error.

   They fail on today's code. A test also shows that a time budget spent before the first pass still gives the units back,
   through the cut pass; it passes on today's code too.
4. The existing tests of the two modules pass, with these changes only:
   - the four stand-ins of `cardqueue.run` take the new keyword;
   - `test_the_disk_floor_is_read_before_each_unit` expects the unit of the book its floor stopped to be given back;
   - any other test that asserted the old behaviour, which the Result names.
5. The population spec and the three docstrings say what the step now keeps and gives back, and the spec says what the step
   looks at between passes.

## Increments

### Increment A — Keep the rejections as they are made, and give back the units of a step that began no queue call

**Outcome:** the two faults of the Goal are closed.
**Dependencies:** none.
**Affected areas:** `engine/kb/cardqueue.py` (`run`, `_serve`), `engine/kb/crawlcards.py` (`_work`, the module docstring),
`engine/kb/crawlstate.py` (the docstring of `release_card` only), `engine/tests/test_cardqueue.py`,
`engine/tests/test_crawlcards.py`, `docs/specs/population.md`.
**Steps:**
1. Write the tests of criteria 1 to 3, and give the four stand-ins of `cardqueue.run` the new keyword. See the new tests
   fail on today's code.
2. Give `cardqueue.run` an optional keyword `keep_rejected`, a list or None; refuse anything else. `_serve` appends a rejected
   digest to the call's own list and to `keep_rejected` before it removes the journal and saves the manifest.
3. In `crawlcards._work`:
   - pass `pending` as `keep_rejected`, and drop the line that extends `pending` from the report;
   - after each queue call that returned and added to `pending`, write `card-run.json` with the rejections so far;
   - keep the write in `finally`, so a call that raised is still written.
4. In `crawlcards._work`, give back the units of a step that began no queue call, as the Scope says.
   - Do it before `_close` runs, and before the `StepRefused` or other error is raised again.
   - A `KbError` or a `sqlite3.Error` from a release must not hide why the step ended: log one `failed` line with a fixed sentence of its own (a new constant beside the
     step's other reasons, so no error text reaches the log) and go on.
5. Edit the three docstrings and the card step's sentence in `docs/specs/population.md`, and change
   `test_the_disk_floor_is_read_before_each_unit` to expect the unit back.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_cardqueue engine.tests.test_crawlcards engine.tests.test_crawlstate`. The tests outside these modules don't call
`cardqueue.run` with the new keyword, nor `_work`. `test_crawlstate` is run because a docstring of `crawlstate` changes.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-31-keep-the-card-steps-rejected-journals-when-a-queue-call-fails-and-give-back-units-when-no-pass-ran#A`.

## Verification for the plan as a whole

There is one increment, so its verification is the plan's. After the copy into main it is rerun there, and
`python3 -m kb crawl-status` shows the code is not covered until the owner runs `crawl-approve`.

## Risks and sensitive actions

- The change voids the crawl approval: the owner runs `crawl-approve` after the copy.
- Giving back a unit lets the crawl make one more card that day than it would have today, never more than `cards_per_day`.
- No model call, network request or secret is involved.

## Review record

**Codex, through the review engine** (rounds 1 and 2 `gpt-6.1-terra`, round 3 `gpt-6.2-sol`): 3 rounds of a bound of 3, not
converged. Every finding was applied:
- Round 1: a spent time budget was named as a case, but no look before the first pass reads the budget. It is dropped: the
  cut first call already gives those units back, and a test shows it.
- Round 2: the promise for any error before the first call lacked tests. Tests are added for an error while the books are
  chosen, an error after the plan, and a release that fails.
- Round 3:
  - When the manifest cannot be read, the left-out books are not known: every chosen book gets its unit back and no try is
    charged.
  - A rejection is kept once the write after its call completes.

**The reviewer agent**, 2 exchanges of a cap of 6. The first gave ten findings, three of them blocking:
- the spent budget, as above;
- the test stand-ins of `cardqueue.run`, which would break on the new keyword;
- the left-out books, which the steps contradicted.

All ten were applied, as were the three small findings of the second exchange, which gave no blocking finding:
- the Goal points to the Scope's rule;
- a book that already has a card keeps its unit;
- the release failure has a fixed sentence.

Nothing is left open for the owner.

## Deferred work

None yet.

## Result

### Increment A

Built in the worktree `cardunits` on 3545231.

- `cardqueue.run` takes `keep_rejected`, a list or None; anything else is refused. `_serve` appends a rejected digest to the
  call's own list and to that list before it removes the journal and saves the manifest.
- `crawlcards._work`:
  - It passes `pending` as `keep_rejected`; the extend line is gone.
  - It writes `card-run.json` after each queue call that added to `pending`, and in `finally` as before.
  - From the first unit taken to the plan read back, an error or `StepRefused` gives back every unit taken (`_give_back`) and
    is raised again, with no try charged.
  - When no queue call was begun, the `finally` gives back the units of the planned books before `_close`, which charges the
    left-out books as before.
  - A release that fails is one `failed` line, `RELEASE_FAILED`, and the step stops releasing and goes on to its own end.
    Criterion 3 asks for one line, so the other releases of that step are not tried.
- The docstrings of the `crawlcards` module, `cardqueue.run` and `crawlstate.release_card`, and the card sentence of
  `docs/specs/population.md`. The sentence now also says what the step looks at between passes (the stop file and the disk
  floors) and inside a pass (the stop file and the time budget).
- The four stand-ins of `cardqueue.run` take the new keyword. `test_the_disk_floor_is_read_before_each_unit` now expects the
  unit back, as criterion 4 names. No other existing test changed.

**Verification as run**, from the worktree root, with an empty `KB_CONFIG_DIR`:
- The new and changed tests against 3545231's code: 10 failures and 8 errors. The errors come from the unknown keyword and the
  missing constant.
- The other-day test and the spent-budget test pass on that code too, as criterion 3 expects.
- The plan's line, `engine/.venv/bin/python -W error::ResourceWarning -m unittest engine.tests.test_cardqueue
  engine.tests.test_crawlcards engine.tests.test_crawlstate`: 325 tests, OK, with no "unclosed" or "Exception ignored" in
  the output. This was after a new test that left a file open was fixed, and again after the review's text fixes.

**Review:** the reviewer agent, one exchange, no blocking finding. Applied:
- the module docstring names an error after the plan was read back;
- the spec sentence says the day rule, and which case charges a try.

The early return of `_give_back`, on which it asked, is kept as said above.
