# Keep the theme vectors current in every idle window, and give the themes the rest of it

Status: Completed
Created: 2027-01-01
Candidate: none (a correction that follows from a measured fault of the idle window: the theme vectors are built only in the long window of a day whose fetches are used up)
Specs: population, theme

## Goal

The vectors of the cards and of the themes are kept current in every idle window, short ones included, and the themes are still given time in each
window. The owner asked for this on 2027-01-01: "Vectors are cheap (fast), so we should try to keep those updated and give time once for themes as
well." The reading this plan builds on (the drafter's, for the owner to correct) is that **each window does the vectors first, within a share of
the window, then gives the themes the time that is left, less what the weave needs, then the weave its turn.**

What is measured, and what it means for the design:

- **The embedding calls are cheap; the build of the theme vectors is not.** The crawl log of 2026-12-31 has two builds of the theme vectors,
  both in long windows: 1,439 texts in 170 seconds (22:16Z) and 1,701 texts in 174 seconds (23:03Z). The seconds of a `theme_vectors` line run
  from the start of the part, so they hold the count too.
- **The fixed part.** The predecessor plan measured it directly, in its Result
  (`2026-12-31-count-the-theme-texts-that-wait-from-their-hashes-so-the-weave-gets-its-turn`): a count of 28.2 seconds, and a build of 40 texts
  that took 99.4 seconds apart from its calls. That is about 128 seconds in all. It leaves about 42 and 46 seconds for the calls of the two builds
  above, about 0.03 seconds a text. The constants of `kb/crawlidle.py` assume 0.35 seconds a text and 5 a call (measured on 2026-11-18). The log
  refutes the call's figure: the 36 calls of 40 texts of the first build alone would take 180 seconds by it.
- **Why the fixed part is large.** A bounded build reads the library's themes (21.1 seconds), then every stored vector (55.8 seconds), and then
  writes the whole 3.9 GB file again. The count before it reads the library once more.
- **So a short window can never build them.** With `themes_window_s = 300`, the themes take 60 percent (180 seconds), and the card vectors
  about 25 of the rest. The look before the count asks for about 245 seconds: the weave's reserve (45), the count (30), the build (150) and a
  least batch of 20 texts. In the crawl log of 2026-12-31 after the predecessor's change (from 20:37Z), every short window skips the theme
  vectors at once as "waits for a longer window". The two long windows built them.
- **The weave is looked at now.** Since the predecessor's change, the short windows look at the weave of the first two kinds, and sometimes of
  all four. Each look took 19 to 23 seconds in that log, and each said "not due". That is right while no new vectors reach it.
- **The inflow.** The library holds about 61 theme texts a book (298,864 texts over 4,882 books on 2026-12-31), and the windows of 2026-12-31 made
  the themes of 206 books: about 12,500 new texts in a day. 3,140 theme texts were embedded that day, all in the two long builds. The backlog
  grows by most of a day's themes whenever the fetches are not used up early.

The lever is the fixed part of the build, not the order alone. Putting the vectors first without cutting it would give them about 130 of every
300 seconds. So **this plan first makes a bounded build patch a private clone of the file and rename it into place. The build reads the library
once, and reads the stored hashes and theme rows instead of every stored vector. Then the plan puts the vectors first with costs from the log.**
That is the drafter's call.

The rename is kept on purpose. A reader's open connection keeps the file it opened until it closes, so a search, a walk or the weave reads one
whole file, as now. A writer killed part way leaves only its own folder. On APFS, which holds the owner's index root (`diskutil info`,
2027-01-01), a clone (`clonefile`) costs no copy of the data, and the patch writes only the pages it changes.

## Scope

- A bounded build of the theme vectors (the idle window's, `max_texts` given) over a usable file:
  - reads the library's themes once, and the stored hashes, the rowids of the vectors and the theme rows, but not every stored vector;
  - embeds the texts that wait, up to the bound;
  - under the writers' lock, checks that the file is the one it read, clones it into a private folder of the build, and patches the clone in
    one transaction, writing only the rows that change;
  - renames the clone into place.

  It gives the count of the texts that wait from the same read, so the window no longer reads the library twice. A patch that changes nothing
  writes nothing and leaves `built` as it was.
- The clone falls back to a copy where `clonefile` is not available or refuses.
- The rewrite stays as it is for the owner's `theme-vectors` (no bound), for `--again`, and, with or without a bound, for a missing file and for a
  file of another format, model, dimension or prefix or a damaged one, which it replaces. A bounded rewrite keeps its bound as now: it writes a
  new file that holds the batch and the vectors it can keep, so a window never embeds the whole library at once.
- The idle window gets its own cost constants for the theme vectors, set from the log and from a measurement of the patch. The card vectors'
  constants are unchanged.
- The order of the idle window becomes:
  1. the vectors of the cards, then of the themes, together within `VECTORS_SHARE` of the window;
  2. the themes, until the window's end less the time the weave's looks need;
  3. the weave, as now.
- A cut of the vectors at the end of their share, and a failed build of the theme vectors, no longer end the window. Each is logged, and the
  themes and the weave keep their turn.
- The specs and the engine README are updated to match.

## Non-goals

- Changing `themes_window_s` or `themes_window_full_s`: the window's length is the owner's setting in the crawl plan.
- Changing the weave's repair, its reserve or its rule of when a repair is due.
- Changing the card vectors' build (`kb/vectors.py`) or its constants. Its part took 21 to 29 seconds a window in the log of 2026-12-31, and the
  new order accounts for that.
- Changing how themes are made, checked or chosen.
- The owner's Terminal loop and what ends it (a failed fork on 2026-12-31).

## Assumptions and constraints

- The readers (`theme-search`, `theme-walk`, the weave) open the file with `mode=ro` (`themevectors.connect`). A rename gives each open
  connection the file it opened until it closes, so the walk's check that the file's `model` and `built` did not change under it
  (`walk.py`, `found` against `vmeta`) keeps its present meaning. The weave records the `built` it was made from, and sees a patched file as it
  sees a rewritten one.
- Every writer of the file takes the writers' lock (`themevectors.lock`). So a file whose identity (device, inode, size, modification time) and
  `built` under the lock are those the build read has had no other writer since.
- The clone is made in a folder from `tempfile.mkdtemp` in the index root, checked with `vectors._identity` before the rename, as the rewrite
  does now, and kept at mode 600. A killed build leaves that folder, and the next build removes it (`_clean_leftovers`).
- The live file is never opened for writing, so no journal of a write is ever left beside it.
- A bounded build that is cut before its write changes nothing, as now.
- The engine edits void the crawl approval. They are built in a worktree, copied into main, committed through the helper, and the owner runs
  `crawl-approve` once after the last increment.
- A test run or a measurement can starve a crawl that runs meanwhile: on 2026-12-31 the machine ran out of processes during a test run and the
  owner's loop ended. `python3 -m kb crawl-status` is read before each test run and each measurement, and the owner is told when a run is active.
- The measurement of Increment A works on a scratch clone of the owner's file and sends nothing to any model (the embedding is stubbed, as in
  the predecessor). The clone is removed after.

## Completion criteria

1. After a bounded build patches the file, the file's rows equal those of a whole build of the same library, for every theme the bound took and
   every theme already embedded. This is tested against a rewrite on the same fixture. The one exception is a stored vector of the right length
   whose numbers are not finite or are all zero, which this engine never writes. The patch keeps it, because the build reads no bytes it does
   not copy, and the rewrite makes it again.
2. A bounded build that is cut, refused by the lock, finds the file changed by another writer, or fails, or whose process is killed, leaves the
   live file byte for byte as it was. It also leaves no folder after the next build.
3. A reader that opened the file before a patch was renamed into place reads the old file whole, and the walk's check still holds. This is
   tested.
4. The idle window makes the card vectors, then the theme vectors, within the vectors' share, then the themes, then the weave. A short window of
   300 seconds with theme texts waiting builds them. The weave is looked at, kind by kind, in the time kept for it. This is tested with the
   injected clock.
5. The constants have their measurement in their comments. `population.md` and `theme.md` say the new order, the patch and the costs.
6. `engine.tests.test_themevectors`, `engine.tests.test_walk`, `engine.tests.test_weave` and `engine.tests.test_crawlidle` pass in the
   worktree, and again in main after each copy.

## Increments

### Increment A — Patch a clone of the file of theme vectors in a bounded build, and rename it into place

**Outcome:** `themevectors.build`, given `max_texts` and a usable file of the same format, model, dimension and prefix, patches a private clone of
the file and renames it into place. It reads the library once, and reads only the stored hashes, the vectors' rowids and the theme rows before
its calls. Its result also says how many texts were waiting before it (`waiting`). It takes a `least`: when the bound is below the smaller of
`least` and `waiting`, it sends nothing, writes nothing, and says so (`limited`). Every other build rewrites the file, as now, and keeps its bound
when one is given.
**Dependencies:** none.
**Affected areas:**
- `engine/kb/themevectors.py`: `build`, `_plan_build`, `_stored_hashes`, and new helpers for the clone and the patch.
- `engine/tests/test_themevectors.py`.
- `engine/tests/test_walk.py` and `engine/tests/test_weave.py`: a reader open across a patch.
- `docs/specs/theme.md`: a new sentence on how the file is written.
- `docs/specs/population.md`: the sentences of the idle window that say the build reads every stored vector and writes the whole file again,
  whose costs Increment B then sets.
- `engine/README.md`: the theme-vectors paragraph.

**Steps:**
1. Write the tests first, and see them fail:
   - a patch over a fixture library gives the same `themes` and `vectors` rows (the `built` time aside) as a rewrite of the same library
     bounded to the same themes;
   - a theme whose texts changed has its old vector rows replaced, and a theme, version, book or field no longer in the library has its rows
     removed, vector rows with no theme row included;
   - a theme that needs no new text but whose row changed (a new card generation, title or citation, or a new version with the same texts)
     keeps its vector bytes, copied from the stored rows with no text sent, even where its old rows are deleted;
   - a kept vector that the patch copies is read and checked with `unpack` before the calls. One that fails is sent again within the bound,
     or its theme is left out whole when the bound has no room;
   - a file renamed in by another writer during the build's read is `Busy`, with nothing written;
   - a stored vector of the right length that is not finite, and that the patch does not copy, is kept by the patch and made again by a
     rewrite;
   - a stop that comes during the last call, during the wait for the lock, or during the patch, a patch that changes only rows and sends no
     text included, is a cut: the live file is unchanged and the caller goes on;
   - a cut (the stop), a refused lock (`Busy`), a file replaced or patched by another writer after the read (`Busy`), a failed write and an
     exception before the rename each leave the live file byte for byte and no folder of the build after the next build;
   - a patch that changes no row writes nothing and keeps `built`;
   - `waiting` is the count `waiting_texts` gives, and a bound below `least` sends nothing;
   - a file of another model, dimension or prefix, or a damaged one, is still rewritten and says `replaced`, and a bounded build over a missing
     or unusable file sends at most its bound;
   - a connection opened before the rename reads the old rows whole, the walk's check of `model` and `built` still refuses a file changed
     under it, and the weave records the patched file's `built`;
   - the clone falls back to a copy when `clonefile` is not there.
2. In `_plan_build`, for a bounded build over a usable file, read in one pass the hash, rowid, type and length of each stored vector, and the
   theme rows. Do not read the vectors' bytes, and keep the whole read for the rewrite. From the diff, read by rowid the bytes of only the
   kept vectors that rows to insert will need, and check each with `unpack`; a text whose vector fails joins the texts to send. Note the file's
   identity and its `built` before the read and again after it, and refuse with `Busy` if they differ. An error of
   the read that is a lock or a busy file (`sqlite3.OperationalError` for a locked or busy database) is a `Busy`, not an unusable file, so it
   never leads to a rewrite that holds one batch.
3. Embed the batch's texts as now (`_batch`, `group`, `stop` before each call, and the check of the model against the kept vectors' model).
4. Look at `stop` after the last call and before the lock, again once the lock is held, and again just before the rename; a stop at any of
   them is a cut (`themeextract.Cut`) with nothing put in place. Under the writers' lock with `lock_wait`:
   1. check that the live file's identity and `built` are those noted in step 2, and refuse with `Busy` if not;
   2. clone the live file into a private folder of the build (`clonefile` through `ctypes` from the system library, with `CLONE_NOFOLLOW`,
      or a copy that opens the source with `O_NOFOLLOW`), and check the folder's identity;
   3. in one transaction on the clone, with the kept bytes of step 2 in hand,
   4. delete the rows the library no longer wants and the rows that differ, insert the new rows, and set `built`, `model` and the other meta
      keys as the rewrite sets them;
   5. commit, check the library is still there (`store._guard()`), check the folder's identity, and rename the clone into place.

   A `sqlite3.Error` or an `OSError` is a `KbError`, and the folder is removed whatever happens, as in the rewrite.
5. Measure on a scratch clone of the owner's file, after reading `crawl-status`, with the embedding stubbed:
   - the read of step 2;
   - a patch of 40 texts and one of 1,500 texts, apart from the calls;
   - the size of the file after ten patches of 40 texts, against the size before.

   Record the figures, the commit, the Python and SQLite versions and whether the crawl loop ran. Remove the clone.
6. Update `theme.md`, the sentences of `population.md` on the build's read and write, and the README. A bounded build over a usable file patches
   a clone and renames it into place. Every other build writes a new file and renames it into place.

**Verification:** from the root of the tree under test, with the standing environment (`KB_CONFIG_DIR` set to an empty folder,
`-W error::ResourceWarning`): `engine/.venv/bin/python -m unittest engine.tests.test_themevectors engine.tests.test_walk engine.tests.test_weave engine.tests.test_crawlidle`.
It is run in the worktree, and again in main after the copy.
**Evidence:** the one local commit, with the trailer `Plan: 2027-01-01-keep-the-theme-vectors-current-in-every-idle-window#A`, and the
measurement of step 5 in the Result.

### Increment B — Put the vectors first in the idle window, with costs from the log, and give the themes the rest

**Outcome:** the idle window makes the card vectors, then the theme vectors, within `VECTORS_SHARE` of the window. Then it makes the themes until
the window's end less `WEAVE_KEEP_S`, then looks at the weave. The theme vectors have their own measured constants. A cut at the end of the
vectors' share and a failed build of the theme vectors are logged, and the window goes on.
**Dependencies:** Increment A.
**Affected areas:** `engine/kb/crawlidle.py` (the order in `make_step`, `_vectors`, `_card_vectors`, the constants, the module docstring);
`engine/tests/test_crawlidle.py`, whose tests of the count and of `THEME_COUNT_S` change; `docs/specs/population.md` (the bullets of "The idle
window" on the order, the 60 percent share in both windows, the count and the build, and the reasons a window ends, and acceptance item 20);
`engine/README.md` (the idle-window paragraph).
**Steps:**
1. Write the tests first, and see them fail:
   - the order of the parts in the log of a window: card vectors, theme vectors, themes, weave;
   - a 300-second window with theme texts waiting builds them. It gives the themes the time from the end of the vectors to the window's end
     less `WEAVE_KEEP_S`, and looks at every kind of the weave when their looks take the measured time;
   - a 300-second window whose vectors use their whole share still makes the themes of a book whose calls take the measured time, with at
     least 100 seconds given to the themes;
   - a build that the share's end cuts writes nothing, logs `skipped` with the reason that the share ended, and the themes and the weave still
     run;
   - a failed build of the theme vectors is a `failed` line, and the themes and the weave still run;
   - the stop file in the vectors' part ends the window as `stopped`, as now;
   - a bound below the least batch is `limited`, with nothing written;
   - the long window of a used-up day keeps its length, and its shares are of its own length.
2. Define the window's parts. "The window" is `end - began`, for the short and the long window alike.
   - The vectors' part ends at `began + VECTORS_SHARE × (end - began)`, and the builds of both kinds get that end as their stop. The card vectors
     take at most `CARD_VECTORS_SHARE` of the vectors' part, with no weave reserve taken from it (`WEAVE_KEEP_S` keeps the weave's time).
   - The theme vectors are not built when the time to the vectors' end, less `THEME_FIXED_S`, cannot hold a least batch by `MARGIN`; the part is
     then `limited` with no read. One build sends at most `THEME_BATCH_MAX` texts (a starting value of 2,000, about a minute of calls and 20 MB
     of vectors held), and the part runs builds one after another while the time holds another, so a late stop loses one build at most.
   - A stop file ends the window as now, and so does a disk floor.
   - Where the build's result says the copy fallback was used, the overrun it causes is accepted and logged: the part is not begun again in
     that window.
   - The themes end at `end - WEAVE_KEEP_S`. `WEAVE_KEEP_S` is `(len(KINDS) - 1) × WEAVE_LOOK_S + WEAVE_RESERVE_S`, so that each kind after the
     first can be looked at and the last can begin a repair. A themes call in flight at that end finishes, as now.
   - The weave keeps its own rule of 45 seconds left for each kind.
   - The drafter's starting values, guesses to tune: `VECTORS_SHARE` 0.25, and `WEAVE_LOOK_S` 25, from the looks of 19 to 23 seconds in the
     log of 2026-12-31. In a 300-second window the vectors' part is then at most 75 seconds: about 25 for the card vectors, about 30 for the
     theme vectors' fixed part (Increment A measures it), and about 20 for calls, some 600 texts at 0.03 seconds a text. That is more than the
     window's themes make (about 4 books, some 250 texts, on 2026-12-31), so a backlog drains. `WEAVE_KEEP_S` is 120 seconds, about what the
     weave has now. The themes then get at least 105 seconds, and the time the vectors leave unused.
   - If Increment A measures a fixed part that leaves the themes under 100 seconds in a 300-second window with the vectors' part spent, stop and
     tell the owner before setting the constants.
3. Give the theme vectors their own constants in place of `THEME_COUNT_S` and `THEME_BUILD_S`, which go:
   - `THEME_FIXED_S`, from Increment A's measurement of the read and the patch only;
   - `THEME_SECONDS_A_TEXT`, from the two logged builds: their seconds less the old path's measured fixed part (the count's 28.2 and the
     build's 99.4 seconds), over their texts;
   - each with its source in its comment.

   The card vectors keep `_fit` and its constants as they are. `max_texts` for the theme vectors is what the time to the vectors' end holds by
   those constants, with `MARGIN` taken of the time left after `THEME_FIXED_S` and not of the whole: `(time left - THEME_FIXED_S) × MARGIN /
   THEME_SECONDS_A_TEXT`, and at most `THEME_BATCH_MAX`, with `least = MIN_BATCH`. The fixed part is measured closely (33 to 36 seconds in
   Increment A), and a margin on it would refuse a build that fits: in a 300-second window whose card vectors take the logged 21 to 29 seconds,
   the 46 to 54 seconds left would hold 0 to 150 texts with the margin on the whole, and hold about 250 to 450 with it on the calls alone. A build
   that runs past the share's end is cut and its work lost, as step 2 says; the owner chose this on 2027-01-01 ("option a"). "Nothing waits" and
   `limited` come from the build's result.
4. Make a cut at the vectors' end return None after its line, and make a failed build of the theme vectors return None after its `failed` line
   and the probe of the embedding entry, as the card vectors do. A trip of the entry's down clock still ends the run, and the stop file still
   ends the window.
5. Update the idle-window bullets and acceptance item 20 of `population.md`, and the README: the order, the shares, `WEAVE_KEEP_S`, the costs and
   their sources, the reasons a window ends without the count's, and that a window with nothing waiting still spends the build's read of the
   library and hashes.

**Verification:** from the root of the tree under test, with the standing environment: `engine/.venv/bin/python -m unittest engine.tests.test_crawlidle engine.tests.test_themevectors`.
It is run in the worktree, and again in main after the copy.
**Evidence:** the one local commit, with the trailer `Plan: 2027-01-01-keep-the-theme-vectors-current-in-every-idle-window#B`.

## Verification for the plan as a whole

Increment A's verification was run in main after its copy. If Increment B changes `themevectors.py`, `engine.tests.test_themevectors`,
`engine.tests.test_walk` and `engine.tests.test_weave` are run again in main. Increment B's is run in main after its copy. After the owner's
`crawl-approve`, `python3 -m kb crawl-status` shows the code covered. The effect is read from the crawl log of the next day, and reported, not
gated:
- the share of short windows with a `theme_vectors ok` line;
- the texts embedded, against the texts the themes made;
- the books whose themes were made, against 2026-12-31.

## Risks and sensitive actions

- **The patch is a new way to write a file that three readers use.** A fault in the diff could leave rows that a rewrite would not write: a stale
  theme, or a vector of an old text. Completion criterion 1 tests it against a rewrite. The owner's `theme-vectors --again` remains the way back
  to a clean file.
- **The file can grow.** Deleted rows leave free pages that SQLite reuses for later inserts, and nothing vacuums the patched file. Step 5 of
  Increment A measures the growth. A rewrite compacts the file.
- **A clone that falls back to a copy writes 3.9 GB.** On the owner's APFS volume the clone is used. Where the copy is used, every window writes
  the whole file, as the long windows do now. The build's result says which was used.
- **`clonefile` is reached through `ctypes`.** It is a call into the system library with two paths the engine makes: the live file's, cloned
  with `CLONE_NOFOLLOW` so that a link swapped in is refused, and a new name in the build's own private folder. Nothing from a book reaches it.
- **A file that is truly unusable is still replaced by one batch in a window**, as now: a file of another model or prefix, or a damaged one.
  The owner's `theme-vectors` then fills it. A locked or busy file is `Busy` and never leads there.
- **The engine edits void the crawl approval.** The owner runs `crawl-approve` once after Increment B is in main. Until then runs are refused.
- **Tests and the measurement can load a machine that runs the crawl.** `crawl-status` is read first, and the owner is told if a run is
  active.
- **Fewer themes a window.** In a 300-second window the themes get the window less the vectors' part (at most 75 seconds) and `WEAVE_KEEP_S`
  (120): at least 105 seconds, against about 180 now, when the themes stop at 60 percent and the weave has the rest. This is the owner's stated
  trade. The weave's looks cost more than the vectors do. A later plan can skip a look when no vector changed since the last one, which would
  give most of the 120 seconds back to the themes.

## Review record

**Before approval, 2027-01-01.**

- **The reviewer agent** (read only, two exchanges of six):
  - The first exchange found five blocking problems in the first draft, which wrote the live file in place:
    - readers would no longer see one whole file;
    - the diff was not checked again under the lock, and the draft deleted rows before keeping their bytes;
    - a killed writer could lead the next build to replace the file with one batch;
    - the weave lost its time;
    - the vectors' stop was not specified.

    It also raised six smaller points. Increment A was redesigned to patch a private clone and rename it into place, and all of them were
    applied.
  - The second exchange found all earlier findings closed and eight smaller points. The following were applied:
    - the bytes a patch copies are read and checked before the calls;
    - the file's identity is taken before and after the read;
    - a cap on one build's batch, and the `MARGIN`;
    - the card vectors' share without the weave's reserve;
    - a disk floor ends the window;
    - no read when the time cannot hold a build;
    - the copy fallback's overrun is accepted;
    - `test_crawlidle` is in Increment A's line;
    - `CLONE_NOFOLLOW` and `O_NOFOLLOW`.

    Its figure of the themes' time was for the earlier share of 0.5, which the second Codex round had already changed. Its question on the
    day's total is answered in the Goal: 3,140 theme texts and, besides, 218 card texts.
- **Codex through the review engine** (three rounds of three, at the bound):
  - Round 1: four findings, all applied. The copied vectors are checked, the bytes are kept before any delete, the file's identity is checked
    under the lock, and the bounded rewrite keeps its bound.
  - Round 2: one finding, applied. The vectors' share went from 0.5 to 0.25, so the themes keep at least 105 seconds in a 300-second window.
  - Round 3: two findings, both applied. The stop is looked at after the last call, under the lock and before the rename. The cost a text
    subtracts the old path's fixed part.

  No finding was rejected, and none is open.
- **Left for the owner:** the reading of "give time once for themes" in the Goal; the starting values `VECTORS_SHARE` 0.25, `WEAVE_LOOK_S` 25
  and `THEME_BATCH_MAX` 2,000; and the trade in the themes' time under Risks.

## Deferred work

- Skip the weave's look when no theme vector changed since its last look, which would give its time back to the themes.
- The card vectors' fixed part (21 to 29 seconds a window), if the log shows it matters once the theme vectors are in every window.

## Result

**The plan as a whole.**
- Both increments are in main, each with its line run there after its copy: A, 826 tests OK; B, 295 tests OK.
- B does not change `themevectors.py`, so A's run of `test_walk` and `test_weave` stands.
- The effect on the crawl log is read after the owner's `crawl-approve`, from the next day's windows, and reported, not gated.
- Left open: the 2.5 seconds spare of the worst short window, to watch in the log as `the share of the vectors ended`.

### Increment A

Built in the worktree `vecpatch` on 473b6ba.

- `themevectors.build` sends a bounded build over a usable file to `_patch`:
  - `_read_for_patch` reads, with the file open once: the meta, the key, hash, type and length of each vector, the theme rows and the library.
    With `_batch_for_patch` it reads the batch and the bytes of only the kept vectors its rows copy, each checked with `unpack`; one that fails
    is sent again, or its theme is left out whole.
  - The file's identity (device, inode, size, modification time) and its `built` are compared after the read and again under the lock. A
    change is `Busy`, and so is an error of the database that says it is locked or busy.
  - Under the lock a private clone is made (`clonefile` with `CLONE_NOFOLLOW` through `ctypes`, or a copy with `O_NOFOLLOW`, mode 600). The
    rows that change are written in one transaction, and the clone is renamed into place.
  - `stop` is looked at before each call, after the last one (or for a patch that sends nothing), once the lock is held, and before the
    rename.
  - A patch that changes nothing writes nothing. The leftovers of a killed build are removed first, when the lock is free.
- `build` also takes `least` and gives `waiting`, `patched`, `copied`, `written` and `limited`, on the rewrite too, whose bound is kept.
- Docs: `theme.md` and `population.md` (the bullet on bounded batches), the README's theme-vectors paragraph, and the module's docstrings.
- Beyond the listed areas: `test_crawlidle`'s test of the lock's waits now allows the patch's look for leftovers, which does not wait.

**Measurement (step 5).** On 2027-01-01, over 473b6ba with this increment applied in the worktree, with Python 3.15.0 and sqlite 3.54.1. The
owner's library was read read-only, a crawl run was active, the embedding was a stub (nothing sent), and these are single runs.
- The clone of the 3.9 GB file took 0.00 seconds (`clone`).
- The read took 32.9 to 33.5 seconds, with 10,024 texts waiting.
- A patch of 40 texts took 33.0 seconds in all, its own read included, and one of 1,500 texts 33.1.
- Ten patches of 40 in a row took 362.1 seconds, about 36 seconds each: the figure `THEME_FIXED_S` is taken from.
- The 1,500 texts made the file 20 MB larger, and ten patches of 40 another 5 MB, about the size of the vectors added.
- The scratch clone was removed.

**Verification as run.**
- Against 473b6ba's `themevectors.py`, 10 of the 15 first tests of `PatchTest` failed or errored. The five that passed test what the rewrite
  already did: kept bytes for a changed row, a bad kept vector sent again, orphan rows removed, a failure before the rename, a reader that is
  open.
- The plan's line, from the worktree root with the standing environment: `engine.tests.test_themevectors engine.tests.test_walk
  engine.tests.test_weave engine.tests.test_crawlidle`. Ran 826 tests, OK, with no warning lines, a crawl run being active.
- In main after the copy (the diffs of the copy compared the same): the same line, Ran 826 tests, OK.

**Review.** The reviewer agent, one exchange of six, found no blocking findings. These were applied:
- `built` is checked with the identity;
- the reference of the tests makes every vector again, so that the bytes are checked too;
- tests of a refused lock, a leftover, a bad kept vector with no room, and `clonefile` refusing with `ENOTSUP` and failing with `EACCES`;
- a patch whose bound leaves a candidate out, and the bad kept vector with no room, are each compared with a bounded rewrite over a copy of the
  same file from before the patch (the patch refused), bytes included;
- leftovers removed at the start;
- `keeps` counts only the bytes copied;
- the model of a file with nothing kept is chosen as the rewrite chooses it;
- a `limited` rewrite does not say `replaced`;
- the docstrings of `Busy` and `_stored_hashes`, and the two untrue sentences of `population.md`.

Not applied:
- a text whose first stored row fails its check is sent again even if a second row of the same hash is good (rare, and the rows still equal
  a rewrite's);
- any error of the read that is not busy falls to the rewrite, which keeps the old vectors;
- the locked-file test sets the error's text and does not lock a real database.

A stale theme left out of a bounded patch loses its rows, as in a bounded rewrite, so its texts are all sent again later.

### Increment B

Built first in the worktree `vecpatch` on A's worktree commit. The first review stopped it (below). The owner chose to take the margin of the
time after the fixed part ("option a"); the plan was amended and approved again, and committed in main. The work then went on in the worktree
`vecpatchb`, on main at that commit.

- `kb/crawlidle.py`:
  - The window's order is card vectors, then theme vectors, within `VECTORS_SHARE` (0.25), each with the share's end as its stop. Then the
    themes, until `end - WEAVE_KEEP_S` (120 = 3 × `WEAVE_LOOK_S` 25 + 45). Then the weave.
  - `THEMES_SHARE`, `THEME_COUNT_S` and `THEME_BUILD_S` are gone. The new `THEME_FIXED_S` 36, `THEME_SECONDS_A_TEXT` 0.03 and
    `THEME_BATCH_MAX` 2000 carry their sources.
  - `_theme_fit` is `(time left - 36) × 0.75 / 0.03`, at most 2,000.
  - The theme vectors are not counted first. Builds follow one another with `least = MIN_BATCH`, and nothing is read when no least batch fits.
  - A cut at the share's end is `skipped` with `the share of the vectors ended`, and the window goes on. So does a failed build, after its
    probe. The stop file and a disk floor end the window.
  - A build that had to copy the file says so on its `ok` line and is the window's last. A build that sends nothing while texts wait says `no
    theme fitted the bound` (or `ok` with none sent if it patched rows) and is not made again.
  - The card vectors take half the share, with no weave reserve.
- `test_crawlidle`:
  - `VectorsTest` is rewritten for the new order, including 300-second windows with a card part of 29 seconds.
  - `TimeBeforeTheCountTest` is gone with the count.
  - The card, long-window, deadline, window and weave tests are fitted to the new order. Their comments on the 60 percent share now give the
    themes' end.
- `population.md` ("The idle window" bullets, the log, acceptance item 20) and the README's two paragraphs.
- In a 300-second window whose card vectors take 21 to 29 seconds, a build holds about 250 to 450 texts. The worst case leaves about 2.5
  seconds spare, so a build whose fixed part runs past about 38.5 seconds is cut at the share's end and its read lost. The next day's log
  should be read for `the share of the vectors ended`.

**Verification as run.**
- The rewritten `VectorsTest`, run in a scratch copy against A's window: 14 failures and 3 errors of its 24 tests.
- The plan's line, from the worktree root with the standing environment: `engine.tests.test_crawlidle engine.tests.test_themevectors`. Ran
  295 tests, OK.
- In main after the copy (the diffs of the copy compared the same): the same line, Ran 295 tests, OK.
- Not run: `engine.tests.test_crawlchain`. It builds the chain with the real idle step, and by reading, its one idle check (`settings`) comes
  before the parts that moved. `themevectors.py` is unchanged by B, so A's `test_walk` and `test_weave` stand.

**Review.** The reviewer agent, two exchanges of six.
- The first exchange raised one blocking finding. With the margin on the whole time, a short window held 0 to 150 texts, and the window
  tests hid it by leaving the card part out. The owner chose to amend the plan.
- These were applied:
  - the 300-second tests time the card part;
  - the `limited` branch is exercised through the build;
  - the old cost sentences are marked as the card vectors';
  - the copy is named in the log;
  - short windows with no themes are stated and tested;
  - a build that sends nothing has a line of its own.
- The second exchange raised no blocking findings. One edge was applied: a patch that wrote rows with no text sent is an `ok` line.
- Not changed: the weave's time has no slack for a themes call in flight at the themes' end, which the plan accepts.
- The `limited` answer of the build cannot be reached from the window, whose bound is never below its least. It stays as a guard.
