# Count the theme texts that wait from their hashes, so the weave gets its turn in the idle window

Status: Completed
Created: 2026-12-31
Candidate: none (a correction that follows from a measured fault of the idle window, and a cleanup of two test files)
Specs: population

## Goal

In the idle window the theme vectors come just before the weave.

**What goes wrong today:**
- Their part begins with a count, `themevectors.waiting_texts`. The count reads the library's themes and reads and unpacks every
  stored vector of a file of 3.9 GB, about 77 seconds in all.
- If a build is begun, it reads the same again before its first call and writes the whole file again after its last, and the
  window allows 5 seconds for both (`BUILD_OVERHEAD_S`).
- The short windows reach this part with about 73 seconds left. After the count, less than the weave's reserve
  (`WEAVE_RESERVE_S`, 45 seconds) is left, so every weave is skipped.

**What is true when the plan is done:**
- The window does not count when the time left cannot hold a build: the reserve, the count, the build's own read and write, and a
  least batch.
  The weave then has its turn.
- When the window does count, the count reads the stored hashes and not the vectors.
- The batch a window begins allows for the build's own read and write, and the build is always held to that batch, so a build that
  is begun leaves the reserve to the weave.
- Two test files close the database connections they open.

## Scope

- `themevectors.waiting_texts` counts the texts that have no usable vector from the hashes the file holds and the length of each stored
  vector, read in SQL (`typeof(vector)` and `length(vector)`). It reads no vector's bytes.
- In `crawlidle._vectors`:
  - a look at the time before the count;
  - two measured constants: the seconds of the count, and the seconds of the build's own read and write;
  - the build's read and write allowed for in the batch, and the batch always passed to the build as its bound.
- The text that says what the count and the build cost: the docstrings, the comment of `BUILD_OVERHEAD_S`, and the idle window's
  paragraph of `docs/specs/population.md`.
- The unclosed sqlite connections that `engine/tests/test_agentworks.py` and `engine/tests/test_crawlrefill.py` leave behind.

## Non-goals

- The build of the theme vectors, which still reads and checks every vector it keeps; the read of the library's themes (about 21 seconds).
- The order of the parts of the window, `WEAVE_RESERVE_S`, `THEMES_SHARE`, `CARD_VECTORS_SHARE`, the window's length, and the card vectors' part.
- The weave's own repair.

## Assumptions and constraints

- **Measured.** At commit `6e9bf8a`, Python 3.15.0 and sqlite 3.54.1, on the owner's library (4,882 books, 298,864 theme texts,
  294,123 stored vectors), with the crawl loop running and nothing sent to any model:
  - `themevectors._library` took 21.1 seconds;
  - `themevectors._old_vectors` took 55.8 seconds;
  - a read of `text_sha256` alone from the same file took 4.8 seconds.

  Single runs, read only.
- **Seen in the crawl log of 2026-12-31:**
  - 36 windows logged `theme_vectors` `skipped` "waits for a longer window", with a median of 73 seconds. They reached that part
    with 72 to 81 seconds left (median 73): the time from the start of the part to the window's end at its deadline.
  - Every look at the four weaves that day, 22 of each, was `skipped` "too little time".
  - The weave was last repaired in a window on 2026-12-27, and the theme vectors were last built in a window on 2026-12-29.
  - Over 2026-12-24 to 2026-12-29, the 61 window builds of the theme vectors that went well spent a median of 117 seconds and a
    90th percentile of 144 seconds on what was not a model call: each line's seconds, less 0.35 seconds a text and 5 seconds a call
    of 40 texts. That time holds the count of that day, the build's read and its write of the whole file, on a smaller file than
    today's: at today's size the count and the read alone are about 154 seconds. So it is no bound on today's build, and the
    constant below rests on step 5's measurement.
- **How the count changes on a damaged file:**
  - Unchanged: a stored vector of the wrong length still counts as waiting. A file that `connect` or `check_entry` refuses (not this
    engine's, or another model, dimension or prefix), a missing file, a `sqlite3.Error` in the read, and `again` give every text as waiting.
  - Changed: a vector of the right length whose numbers are not finite, or are all zero, now counts as present. So may a vector whose
    bytes sit on a damaged page that `length(...)` does not read: that file gave every text as waiting before, and now gives a lower count. The build still
    finds it and makes it again. But a window builds only when something else waits too, so until then only the owner's
    `theme-vectors` makes it.

  This engine never writes such a vector.
- **The constants.**
  - The count's 26 seconds are the library's read plus the hashes, rounded up to 30 (`THEME_COUNT_S`).
  - The build's work apart from its calls is at least its read, 77 seconds (the library's read plus the old vectors), plus the write
    of the whole file, which is not measured yet. It is set to 150 (`THEME_BUILD_S`), and step 5 measures it before the copy.
  - Both are measured again in this plan's Result, the build's on a scratch copy of the file.
  - Windows short of the reserve, the count, the build's 150 seconds and a least batch of 20 texts then skip the theme vectors without
    counting. With the short windows of today (about 73 seconds left), the theme vectors are built only in longer windows.
  - So does a small backlog of fewer than 20 texts in such a window: it is built in a longer window, such as the long window of a
    day whose fetches are used up.
- The changes to `engine/kb/` void the crawl approval. A is built in a worktree, copied into main under the crawl run lock, and the
  owner runs `crawl-approve`. B changes only the two test files, which the approval does not cover.

## Completion criteria

1. `themevectors.waiting_texts` gives the same number as before for:
   - a file of this model;
   - a file of another model;
   - a missing file;
   - a file whose stored vector has the wrong length;
   - a file that `connect` refuses;
   - `again`;
   - an unmounted library, which still gives a refusal.

   It reads no vector's bytes: the SQL it runs names `vector` only inside `length(...)`.
2. A window with too little time for a build looks at no count and leaves the weave at least what it had on entry less the stop's
   looks. A window that begins a build allows the build's own read and write in its batch, and passes the batch to the build as its
   bound in every case.
3. The new count, on the owner's library read only, and the build's own read and write, on a scratch copy, are measured and recorded
   in the Result, and neither is over its constant.
4. `test_agentworks` and `test_crawlrefill`, run with `-W always::ResourceWarning`, print no "unclosed database" warning.

## Increments

### Increment A — Skip the count when no build fits, count from the stored hashes, and allow the build's read and write

**Outcome:** the theme vectors' part of the window spends no count when no build fits. The count reads hashes and lengths only. A batch
allows for the build's own read and write, and bounds the build.
**Dependencies:** none.
**Affected areas:** `engine/kb/themevectors.py`, `engine/kb/crawlidle.py`, `engine/tests/test_themevectors.py`,
`engine/tests/test_crawlidle.py`, `docs/specs/population.md`.
**Steps:**
1. Write the tests first. These are expected to fail before the change:
   - the count reads no vector's bytes: a trace of the SQL the count runs (`set_trace_callback` on the connection it opens) shows
     `vector` only inside `length(...)`;
   - the count gives a vector of the right length that is not finite as present;
   - the count gives a stored value that is text, not a blob, of the right length as waiting, as the reader of today refuses it;
   - a window entered with less than the reserve, the count, the build's 150 seconds and a least batch logs `theme_vectors` `skipped` "waits for
     a longer window", calls no `waiting_texts`, and then looks at the weave;
   - a window entered with time for a small batch only begins a batch that leaves the build's 150 seconds and the reserve;
   - existing tests of `test_crawlidle.py` change: the test that the themes get sixty percent of the window (around line 545), whose
     300-second window reaches the theme vectors with 120 seconds left, now expects the part skipped for time; the batch tests around
     lines 561-597, which patch the cost constants, also patch the two new ones;
   - a build is passed the batch as `max_texts` also when the count says the whole backlog fits, and a backlog of one ordinary text
     and more vectors of the right length that are not finite makes no more texts than that batch.

   These hold before and after, and are added where `test_themevectors.py` (around line 424) lacks them:
   - a file of another model;
   - a missing file;
   - a vector of the wrong length;
   - a file `connect` refuses;
   - a `sqlite3.Error` in the read;
   - `again`;
   - an unmounted library, which gives a `KbError`.
2. In `themevectors`, add a read of the stored hashes with `length(vector)`, which checks the file as `_old_vectors` does (`connect`
   read only and `check_entry`). It gives no hashes for a missing file, a refused file or a `sqlite3.Error`. It leaves out a hash whose
   value is not a blob or whose length is not `4 × dimension`.
   Make `waiting_texts` keep what it does today:
   - `models.choose` and the registry lookup;
   - `store._guard()`;
   - `_library`.

   It then counts the texts of the library whose hash is not among them, each text once, and every text with `again`. `_plan_build`,
   which the build uses, is unchanged.
3. In `crawlidle`:
   - Add `THEME_COUNT_S = 30` and `THEME_BUILD_S = 150`, with the measurement in their comment.
   - In `_vectors`, before the count: when `_fit(left − WEAVE_RESERVE_S − THEME_COUNT_S − THEME_BUILD_S)` is under `MIN_BATCH`,
     log `skipped` "waits for a longer window" and return `"limited"` without counting.
   - After the count, compute the batch from `left − WEAVE_RESERVE_S − THEME_BUILD_S`, and pass it to `themevectors.build` as
     `max_texts` in every case. The report of `"limited"` stays as it is.
   - The card vectors' part is unchanged.
4. Correct the text:
   - Docstrings, and the comment of `BUILD_OVERHEAD_S`: the 5 seconds hold for the card vectors and not for the build of the theme vectors.
   - The idle window's paragraph of `docs/specs/population.md`: the look before the count, the two constants and their measurement,
     the small backlog waiting for a longer window, and the two counts that change: a damaged vector of the right length, and a vector
     on a damaged page that the count does not read.
   - Acceptance item 20 of `docs/specs/population.md`: the theme vectors are embedded when the time left holds a batch with the build's
     own time and the reserve, and are otherwise skipped before the count so the weave keeps its turn.
   - Also in that paragraph: a window skipped for time before the count reports the part `"limited"`, so the window ends `deadline` and
     not `nothing to do`, even when nothing waited, because it could not know.
5. Measure the new count once on the owner's library, read only. Then measure the build's work apart from its model calls:
   - Copy the theme vectors' file into a scratch index root, and run `themevectors.build` there against the owner's library with
     `max_texts=40` and a fake launcher that answers every embedding call at once with a vector of the entry's dimension, so nothing is
     sent to any model.
   - The run selects whole themes and writes and publishes a file of today's size. Its time, less the fake's own, is the build's read and write.
   - Record whether the crawl loop was running, as the spec notes live windows run slower.

   Record both with their provenance in the Result. If either is over its constant, stop and tell the owner.
6. Copy A into main from its worktree commit under the crawl run lock, rerun the verification in main, commit it through the helper,
   run `python3 -m kb crawl-status` from `engine/`, and tell the owner to run `crawl-approve`.

**Verification:** from the root of the tree: `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_themevectors engine.tests.test_crawlidle`. The flag makes no unclosed connection fail a test: one is reported at
collection and printed, not raised. So the output is also read for "unclosed database", and none is new against main.
**Evidence:** one local commit in the worktree and one in main, each with the trailer
`Plan: 2026-12-31-count-the-theme-texts-that-wait-from-their-hashes-so-the-weave-gets-its-turn#A`.

### Increment B — Close the database connections two test files leave open

**Outcome:** `test_agentworks` and `test_crawlrefill` close every sqlite connection they open, and still pass.
**Dependencies:** none.
**Affected areas:** `engine/tests/test_agentworks.py` and `engine/tests/test_crawlrefill.py` only.
**Steps:**
1. Run both files with `-W always::ResourceWarning` and `tracemalloc` on, and find where each unclosed connection is opened. Among the
   candidates are `with sqlite3.connect(...) as conn`, which does not close, near `test_agentworks.py` line 287 and
   `test_crawlrefill.py` line 1582.
2. Close each in the test that opens it, or in a cleanup. That covers a connection a test opens through an engine function such as
   `crawlqueue.connect`. Stop and tell the owner in two cases:
   - the engine itself opens a connection and leaves it open, which would be a change to `engine/kb/`;
   - the fix needs a file other than these two.
3. Run both files again with the same flags, and see no "unclosed database" warning.

**Verification:** from the root of the tree: `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W always::ResourceWarning -m unittest
engine.tests.test_agentworks engine.tests.test_crawlrefill`. The tests pass, and the output holds no "unclosed database".
**Evidence:** one local commit in main, with the trailer
`Plan: 2026-12-31-count-the-theme-texts-that-wait-from-their-hashes-so-the-weave-gets-its-turn#B`.

## Verification for the plan as a whole

Each increment's verification is run as written. A is run in the worktree and again in main after its copy. B changes only its two
test files, which A's tests do not import, so A's verification is not rerun for B. No wider run is named:
- the only caller of `themevectors.waiting_texts` outside the tests is `crawlidle._vectors`;
- the owner's `theme-vectors` builds through `_plan_build`, which is unchanged.

## Risks and sensitive actions

- A count that is too low would make a window plan a smaller batch, or think nothing waits. The tests hold the counts of every case
  above. The two counts that change, a vector of the right length that is not finite or is all zero and a vector on a damaged page
  that the count does not read, are named in the spec; the owner's `theme-vectors` makes them again.
- Constants that are too large make the short windows leave the theme vectors to the long windows; with these values, the windows of
  today do so. Constants that are too small let a
  build start that runs past the reserve, as today. Both are measured in the Result, and a value over its constant stops the work.
- The copy into main voids the crawl approval until the owner runs `crawl-approve`. The copy waits for the run lock.

## Review record

- **Codex, through the review engine (the profile in the owner's settings):** 3 rounds out of the bound of 3; not converged. Every
  finding was applied:
  - Round 1:
    - a damaged vector would leave the count;
    - the build's own read was not allowed for;
    - a test of the vector column itself.
  - Round 2:
    - the build's write of the whole file;
    - a build bounded to its batch in every case.
  - Round 3:
    - a value that is text and not a blob;
    - how to time the build without a model;
    - the spec's acceptance item 20.
- **The reviewer agent:** 3 exchanges out of the cap of 6. The first had two blocking findings, both applied, and six more:
  - the goal overstated what a cheaper count gives;
  - the count criterion contradicted the damaged-vector assumption;
  - a damaged vector alone triggers no window build;
  - the refusals the count keeps;
  - the caller sentence was wrong;
  - the tests expected to fail first;
  - the shared test helper;
  - what `-W error` checks.

  The second had one blocking finding (the write of the file, also Codex's), applied, with three more: the existing tests that
  change, the window's reason change, the damaged-page case. The third had no blocking finding; its two notes were applied (the log
  figure is no bound on today's file, and the wording of read and write).
- Left for the owner: whether the review, at its bound and not converged, is enough to approve.

## Deferred work

None yet.

## Result

### Increment A

Built in the worktree `themecount` on 46765b8.

- `themevectors._stored_hashes` reads `text_sha256` of the stored vectors whose `typeof` is a blob and whose `length` is four times the
  dimension. It checks the file as `_old_vectors` does, and gives none for a file that is missing, refused or of another entry, and for a
  database error.
- `waiting_texts` keeps `models.choose`, the registry, `store._guard()` and `_library`. It counts the library's texts whose hash is not
  among those, each once, and every text with `again`. `_plan_build` is unchanged.
- `crawlidle._vectors`:
  - `THEME_COUNT_S = 30` and `THEME_BUILD_S = 150`, with their measurement in the comments.
  - The look before the count, and the batch after it from the time left less the reserve and the build.
  - `max_texts=batch` in every case. The card vectors' part is unchanged.
- The idle window paragraph and acceptance item 20 of `docs/specs/population.md`.
- Beyond the plan's list of changed tests: the test of a final backlog of fewer than the least was given a 140-second window, and a
  short-window twin shows such a backlog waits.
- Two tests reach the skip after the count and pin the count's seconds in the look:
  - a count that runs past its seconds;
  - the look allowing for the count.
- Step 5 replaced `models.embed` with a stand-in that answers at once, not the launcher, so the bridge's subprocess is left out of the
  build's time.

**Measurement (step 5).** On 2026-12-31, at 46765b8 with A applied in the worktree, Python 3.15.0 and sqlite 3.54.1, with the crawl loop
running and nothing sent to any model:
- The count on the owner's library, read only: 4,781 texts wait, 28.2 seconds, against `THEME_COUNT_S = 30`.
- A build of the theme vectors with `max_texts=40` against the owner's library, with a scratch index root holding a copy of the 3.9 GB file:
  - the copy took 2.7 seconds;
  - 40 texts were sent, 99.4 seconds in all, 0.00 seconds in the stand-in;
  - so 99.4 seconds apart from the calls, against `THEME_BUILD_S = 150`.

  The scratch copy and the file it built were removed.

Both are under their constants; the count's margin is thin. Single runs.

**Verification as run.**
- The new and changed tests against 46765b8's code failed or errored: 6 failures and 5 errors. The errors are tests that patch constants
  not there yet.
- The plan's line, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
  engine.tests.test_themevectors engine.tests.test_crawlidle`, from the worktree root:
  - 273 tests, OK;
  - after the review's fixes, 275, OK;
  - "unclosed database" 0 times, as on the code before A.
- With the count's seconds dropped from the look, the test of the look fails.

**Review.** The reviewer agent gave no blocking finding. Applied:
- the spec names the theme a bounded build can leave out until a later build;
- tests of the skip after the count and of the count's seconds in the look;
- the SQL test asserts the count's own read is traced;
- an all-zero vector;
- the spec's sentence on the 5 seconds;
- the measurements in the comments.

Not changed: the names of the sixty-percent test and of two older batch tests, which now reach the look.
A second exchange closed the findings and gave no blocking one. Its one new note was applied: the test of a count that runs past its
seconds now checks that the count ran. The plan's line after it: 275 tests, OK, with no "unclosed database".

### Increment B

Made in main on b79af99.

- Found with `PYTHONTRACEMALLOC=40` and `-W always::ResourceWarning`, grouped by the deepest test frame: all 36 unclosed connections came
  from two helpers that used `with sqlite3.connect(...) as conn`, which commits but does not close. There were 35 at
  `test_agentworks.py` line 287 (`rows`) and 1 at `test_crawlrefill.py` line 1582. No engine frame was among the openers.
- Each is now `with contextlib.closing(sqlite3.connect(...)) as conn`. Both run a single `SELECT` and read it whole inside the block, so
  dropping the context manager's commit changes nothing.

Verification as run from the repository root, with an empty `KB_CONFIG_DIR`:
- Before: 328 tests, OK, 36 "unclosed database".
- After, the plan's line, `engine/.venv/bin/python -W always::ResourceWarning -m unittest engine.tests.test_agentworks
  engine.tests.test_crawlrefill`: 328 tests, OK, 0 "unclosed database".

Review: the reviewer agent, one exchange, no blocking finding. Not changed: two tests of `test_crawlrefill.py` (around lines 1500 and
1513) close their connection with a plain `close()` after a write, which a failing test would skip. They warn nothing on a passing run.

### The plan

Both increments are done. Criteria 1 to 4 hold as recorded above. A's verification is not rerun for B, which changed only its two test
files. The owner runs `crawl-approve` for A's change to the engine.
