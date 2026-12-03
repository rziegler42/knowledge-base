# Make the theme search fast enough for the walk

Status: Completed
Created: 2026-12-03
Candidate: none (a correction that follows from a finding: the walk cannot finish through the `kb` helper, whose limit is 60 seconds)
Specs: docs/specs/theme.md, docs/specs/theme-walk.md

## Goal

An agent in another project can walk from themes through the `kb` helper. A walk of five questions on the owner's library finishes well within the helper's 60 seconds, with every result the same as now. The search by meaning of the themes (`theme-search`) is as fast, and gives the same results.

## Why (measured on 2026-12-03, read only, nothing sent)

These figures come from scratch scripts run with the engine's own Python (3.15.0, numpy 2.5.4) at `4110f65`. The model call was replaced by a stored vector, so nothing went to any model. The scripts are outside the repository and are not kept; Increment D measures again and records it.

- An agent in the project `cribbage` called `wb run kb theme-walk` twice on 2026-12-03, and both calls were stopped at the helper's 60-second limit. Increment C of the plan `2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together` had already measured 66.9 to 70.2 seconds for a walk of one question, run directly.
- One theme search took **57.6 s**. It scores the query against all **143,524** stored vectors of 2,560 numbers each (about 22,900 themes), in plain Python:
  - reading and unpacking the vectors, with each one's checks: 26.5 s;
  - making each a unit vector: 9.1 s;
  - the products with the query: about 15.8 s.
- With numpy, fetching the same vectors took 0.6 s, and making them unit vectors and scoring them, unoptimised and all at once, 6.2 s.
- The walk searches once for each question (one to five). It reads the theme rows of the vectors file once itself (5.3 s), and again in each search. Reading the weave takes 1.7 s at most (fit together), and building its graph 0.1 s.
- Plain Python cannot reach the limit: unpacking alone takes 26.5 s. numpy can.
- **The helper's Python has no numpy.**
  - `~/.config/knowledge-base/helper.json` names `/opt/homebrew/bin/python3`, which has none.
  - The engine's environment `engine/.venv` has numpy 2.5.4, but its `python` is a link to Homebrew's interpreter.
  - The helper resolves the path it is given and runs the resolved file. That file runs outside the environment.
  - So naming the environment's `python` in `helper.json` would not help today.
- **A venv made with `--copies` has a real `python` file, whose resolved path is itself.**
  - A throwaway one, made in the scratch folder from Homebrew's Python 3.15 with nothing installed, had a `python3.15` that is a real file.
  - Run by its resolved path, it kept its own `sys.prefix`, so the environment stayed active.
  - So the helper, unchanged, can run a Python that has numpy: it runs exactly the file it checks.

## Scope

- **The theme search** (`engine/kb/themevectors.py`):
  - When numpy can be imported, it is imported where it is used, as in `weave.py`, and the search reads the vectors in blocks. Each row is checked as now: the bytes and their length, finite numbers not all zero, and its text hash against the theme's row. A whole block is scored at once, in 64-bit numbers.
  - The block reader goes through `iter_vectors`, with an option to give each row's bytes instead of a list of floats. The hooks the existing tests use to reorder the rows and to forbid a list of all the vectors therefore reach the numpy path too.
    - In that mode, `iter_vectors` checks only what it can without unpacking: the key, that the value is bytes, and its length.
    - numpy then checks each block's rows for finite numbers not all zero.
    - A row that fails any check is counted as stale exactly as the `lenient` mode counts it today, including a vector stored as text and a NaN.
    - So the 26.5 s of unpacking in Python does not come back.
  - The size of a block is set in bytes, as a module constant. It is small enough that the existing memory test passes unchanged: an extra peak under 2,000,000 bytes, and under 500,000 more when the vectors double.
  - **numpy finds, and the existing formula decides.** numpy's sums can differ from the plain formula's in the last bits: `vectors._unit` uses `math.hypot`, and the cosine is `math.fsum`. Such a difference could change which text of a theme wins a near-tie, and so the excerpt shown, or a score at a boundary of the rounding to 12 decimals. So:
    - **The pass.** For each theme, numpy keeps its best score and the texts whose score is within a margin `NEAR` of that best. `NEAR` is a module constant, far above numpy's error and far below any real difference, such as 1e-9; numpy's worst error on unit vectors of width 2,560 is about 3e-13.
    - **The page cut.** After the pass, the themes are ranked by numpy's scores and the per-book rule is applied, as now, which gives numpy's page and the score of its last result, the cut.
    - **The exact rescoring.** Every theme whose numpy best is at or above the cut less 2·`NEAR` is scored again exactly: each of its texts within `NEAR`, with `vectors._unit` and `math.fsum`, from the same values `struct.unpack` gives. Its vectors are fetched by key on the same connection. That is the page and the few themes near its edge, hundreds and not thousands.
    - **The page.** The rescored themes are ranked by their exact scores and the existing rules: the text chosen by the existing tie rule among exact scores, then the per-book rule, then the limit. A theme below that line cannot reach the page, the per-book rule included. Every theme whose exact score is above the cut less numpy's error lies inside the rescored set, those themes are a prefix of the exact ranking, and they hold numpy's page. Under the exact per-book rule each book therefore keeps at least as many of them as numpy's page held, so the exact page fills from them alone. Whether a theme is kept depends only on the themes above it, all of them rescored. The rounding cannot undo this: the gap below the line, more than 2·`NEAR` less twice numpy's error (about 2e-9), is far above the 12-decimal unit. Do not narrow the rescored set below this line.
    - **When there is no cut.** If no theme has a usable vector, nothing is rescored and the page is empty. If the page is shorter than the limit, the cut is its last result; the themes held back below it stay held back, since their book's kept themes are above them exactly.
    - `held_back`, `stale`, `without_vector` and `themes_searched` do not depend on scores, so they are counted as now.
    - **Conditions,** each held by a test:
      - the query's unit vector in numpy is `_unit`'s result taken as a 64-bit array;
      - numpy turns the 32-bit numbers into 64-bit ones, then normalises and scores in 64 bits;
      - numpy's error stays under `NEAR`.
    - The pages are then identical to the plain search's by construction: the results, their order, their texts and excerpts, and their rounded scores.
  - **Whether a row can be used is decided by the row checks on its raw numbers, never by numpy's norm or score.** numpy may run those checks on a block, but the norm and the score only shortlist. The vectors are stored as 32-bit floats (`vectors.pack`), and numpy works in 64 bits, so a square cannot overflow or underflow: the largest 32-bit value squared is about 1e77, the smallest about 2e-90, and their sum over 2,560 numbers stays far inside 64-bit range. A test holds this, with valid vectors of extreme and mixed magnitudes compared page for page and count for count with the plain path.
  - Without numpy it searches as now.
  - Both give the same page: the same results in the same order, the same texts and excerpts, the same scores rounded as now, and the same counts (`stale`, `without_vector`, `held_back`, `themes_searched`).
  - **Memory.** As now, the search keeps the theme rows and one best entry for each theme, and both grow with the themes. Beyond them, it holds the numbers of one block, and the vectors of the few themes it rescores, fetched one theme at a time.
- **One pass for several queries** (`engine/kb/themevectors.py`, `engine/kb/walk.py`):
  - The search can take several queries and score them all in one pass over the file.
  - Each query is still sent alone, in order, as now. A refusal of query k's reply (another model, a vector with no length) means that queries k+1 onward are not sent, as today, where each search stops on its own refusal.
  - The walk keeps its connection to the vectors file open, and passes that connection and its own theme rows to the search. The rows and the vectors therefore come from one file, and the rows are read once.
  - Each question's page is the same as a search of that question alone.
  - The walk's stand-in `search(question, limit)`, which the walk tests use, keeps its shape and is still called once for each question. The pass over several queries is used only when no stand-in is given, and is tested with the model call stubbed.
- **No change to the helper's code.** Its documents say that `helper.json` should name the Python of an environment made with `--copies` that holds numpy, and why.
- **Documents:**
  - `engine/README.md`: which commands use numpy and what they do without it; the theme search's speed; and the setup of a copies environment for the helper.
  - `README.md`: the sentence on numpy, and the same setup in short.
  - `docs/specs/theme.md`: the search's measured speed.
  - `docs/specs/theme-walk.md`: the walk still runs without numpy, as before, but cannot finish within the helper's limit on today's library without it. This records what is true of what is built, and changes no direction.
  - The skill `walk-from-themes`: that a call stopped at the helper's limit is a fault for the owner to see, and to tell the owner and not retry with the same questions.

## Non-goals

- Changing what the search or the walk returns, ranks, counts or sends. Any difference is a defect of this plan.
- Raising the helper's 60-second limit.
- Changing the helper's code, or how it runs the Python it is given.
- The search by meaning of the cards (`vectors.py`, used by `card-search` and `problem-search`). It has the same plain-Python loop, but over far fewer vectors today; deferred to the owner's list.
- An index for nearest neighbours, or a cache of the vectors in another form. The accepted decision on numpy leaves that to a decision of its own.
- Making the theme rows faster to read (5.3 s). They are read once per walk after Increment B.
- Installing numpy into Homebrew's Python. It would not be pinned by hash, which goes against the numpy decision's proposed detail 3.

## Assumptions and constraints

- **numpy.** The accepted decision `2026-11-13-the-engine-may-use-numpy` allows numpy "where it is needed or where it helps". Its proposed detail 2, that the search commands still run on the standard library alone, stays true, because without numpy the search runs as now. So no new decision is needed. If the owner reads detail 2 as forbidding numpy in the search, this plan stops.
- numpy is already pinned in `engine/requirements.lock` and installed in `engine/.venv`.
- **The crawl approval.** Increments A and B change `engine/kb`, which voids it. They are built in a worktree, as before. On the owner's word they are copied to the main tree together, with one commit each, so that the owner approves the crawl again once.
- **The environment with copies is the owner's act.** It installs the pinned packages again. Increment C gives the owner the steps and runs none of them. Whether to make `engine/.venv` again with `--copies`, with the crawl stopped since the crawl runs from it, or to make a second environment for the helper alone, is the owner's choice. Increment C states both.
- **The existing tests hold the search's behaviour.** These are the class `ReadOneRowAtATimeTest` (the same results as a search that read every vector, ties, stale rows, bounded memory, no list of all the vectors) and the refusals. They must pass unchanged with numpy and without it, and through the block path, not around it.
- **Two Pythons cover the two paths:** the engine's `.venv` (numpy) and `/opt/homebrew/bin/python3` (none), both 3.15.0. In a test, numpy is also hidden in-process with `patch.dict(sys.modules, {"numpy": None})`, as `test_walk.py` already does.
- **Results are compared exactly,** on the test fixtures and on the library. Exactness comes from the exact rescoring, not from rounding: numpy's last bits never decide a choice, a rank or a shown score.

## Completion criteria

1. With numpy, a theme search on the owner's library takes under 10 s, and a walk of five questions under 30 s. Both are measured with the model call stubbed out.
2. On the test fixtures, every page and walk output is identical with numpy and without it. On the library, the pages of 20 queries (stored vectors used as queries) are identical between the code at `4110f65` and the new code.
3. The tests of the search and of the walk pass under both Pythons, with no test weakened, and the existing hooks reach the numpy path.
4. The helper's code is unchanged. Its documents say what `helper.json` should name, and why.
5. After the owner makes the copies environment, names its Python in `helper.json`, and updates the projects, one walk through the helper in a project finishes. The owner runs it, or it runs on the owner's word.
6. The documents say which commands use numpy, and give the measured times.

## Increments

### Increment A — Score the theme search with numpy in blocks

**Outcome:** the search is fast with numpy and the same without it, and its pages are identical either way.
**Dependencies:** none.
**Affected areas:** `engine/kb/themevectors.py`, `engine/tests/test_themevectors.py`.
**Steps:**
1. Write tests first:
   - the same page with numpy and with numpy hidden, on the fixtures of `SearchCase` and `ReadOneRowAtATimeTest`;
   - the existing reorder and no-list hooks reach the block path, shown by a test that fails if the block path bypasses `iter_vectors`;
   - a block boundary that falls inside one theme's vectors;
   - ties across blocks, which go to the first text in the order of the texts;
   - near-ties: two texts of a theme whose exact scores differ by less than numpy's error, and a score at a boundary of the 12th decimal, in vectors of the real width, 2,560; the page must be the exact one;
   - numpy's score of each fixture row is within `NEAR` of the exact one, by a margin;
   - stale and damaged rows inside a block;
   - at the page's edge: two themes of different books whose exact scores are within numpy's error of each other, so numpy and the exact formula order them differently; and a theme of numpy's page held back exactly by a near-tie with another theme of its own book; both at width 2,560;
   - a page shorter than the limit with `per_book` 1, and a file with no usable vector;
   - valid vectors with the largest and smallest 32-bit magnitudes, and mixed ones, give the same page and counts on both paths;
   - the existing memory test, unchanged, with numpy and without.
2. Score in blocks when numpy can be imported, rescore exactly the themes near and above the page cut, and keep the plain loop otherwise. The block's size in bytes, and `NEAR`, are module constants.
3. Run the tests under both Pythons, then the deliberate breaks:
   - a wrong block boundary;
   - the tie rule dropped;
   - the exact rescoring skipped, so numpy's scores decide;
   - `NEAR` set to 0;
   - the rescoring line set at the cut, not 2·`NEAR` below it;
   - the row checks done on numpy's norm instead of the raw numbers;
   - a damaged row scored instead of counted;
   - 32-bit scores;
   - the block path reading the file around `iter_vectors`.
4. Before the commit, run on the owner's library, with the model call stubbed by stored vectors so that nothing is sent:
   - compare the pages of 20 queries from the code at `4110f65` and from the new code, under the engine's Python;
   - time each search with numpy; each must take under 10 s.

   A difference or a slow search stops the increment, and is fixed in it.
5. Get a review by the `reviewer` agent.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_themevectors`, and the same with `/opt/homebrew/bin/python3`; step 3's breaks; and step 4's comparison on the library.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-make-the-theme-search-fast-enough-for-the-walk#A`.

### Increment B — One pass for all of a walk's questions

**Outcome:** the walk reads the theme rows once and scores all its questions in one pass over one file, with the same output.
**Dependencies:** A.
**Affected areas:** `engine/kb/themevectors.py`, `engine/kb/walk.py`, `engine/tests/test_themevectors.py`, `engine/tests/test_walk.py`, `engine/README.md`, `docs/specs/theme.md`, `docs/specs/theme-walk.md`.
**Steps:**
1. Write tests first:
   - a search of several queries gives each query the page a search of it alone gives;
   - each query is sent alone and in order;
   - a refusal before the first query sends nothing;
   - a refused reply to query k sends no query after it;
   - the walk's output is unchanged for one and for five questions, with its stand-in and with the model call stubbed;
   - the walk reads the theme rows once, and the rows and the vectors come from one connection.
2. Add the search of several queries, taking an open connection and its theme rows. Have the walk keep its connection open and use it when no stand-in is given.
3. Update `engine/README.md`, `docs/specs/theme.md` and `docs/specs/theme-walk.md`: which commands use numpy, and the walk without it.
4. Run the tests under both Pythons, then the deliberate breaks:
   - pages swapped between queries;
   - the theme rows of another connection;
   - a query sent before the checks;
   - a query sent after a refused reply.
5. Before the commit, time walks of five questions of each kind on the owner's library, with the model call stubbed by stored vectors so that nothing is sent; each must take under 30 s. A slow walk stops the increment, and is fixed in it.
6. Get a review.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_themevectors engine.tests.test_walk`, and the same with `/opt/homebrew/bin/python3`, with step 4's breaks and step 5's timing. A's tests are rerun here, since B changes `themevectors.py`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-make-the-theme-search-fast-enough-for-the-walk#B`. On the owner's word, A and B are copied to the main tree together, and the owner approves the crawl again.

### Increment C — Say how the helper gets a Python with numpy

**Outcome:** the documents and the skill say what `helper.json` should name and how to make it, and what a timeout means. No code changes.
**Dependencies:** none (it can be written while A and B are under review).
**Affected areas:** `README.md`, `engine/README.md`, `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `engine/tests/test_package.py` (a test phrase for the skill).
**Steps:**
1. Write in `engine/README.md` and `README.md`:
   - why the helper needs a Python whose resolved path is itself and that has numpy;
   - the two ways to get one, each the owner's act:
     - make `engine/.venv` again with `--copies`, with the crawl stopped, then install `engine/requirements.lock` by hash as now;
     - or make a second environment for the helper alone in the same way;
   - that `helper.json`'s `python` then names that environment's `bin/python3.15`;
   - a one-line check that it is right: its resolved path is itself, and `import numpy` works with it. A linked `python` named by mistake would make the helper run Homebrew's interpreter quietly, and time out again;
   - that the environment may need to be made again after Homebrew upgrades `python@3.15`.
2. Update the skill: a call stopped at the helper's limit is a fault for the owner to see; tell the owner, and do not retry with the same questions. Add the test phrase.
3. Get a review.
**Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -m unittest engine.tests.test_package`, and `wb run code-work check`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-make-the-theme-search-fast-enough-for-the-walk#C`.

### Increment D — Measure on the library, and the owner's steps

**Outcome:** the measured times are recorded, and the owner has what is needed to use the fast walk from a project.
**Dependencies:** A, B and C, committed and in the main tree.
**Affected areas:** `docs/specs/theme.md` and this plan's Result. No code.
**Steps:**
1. With the model call stubbed by stored vectors, so that nothing is sent, time one search, and walks of one and five questions of each kind, with numpy. Fix and hash the script before it runs.
2. Record the result as a measured entry in `docs/specs/theme.md`, with its provenance.
3. Give the owner the steps:
   - make the copies environment;
   - name its Python in `helper.json`;
   - approve the package;
   - update and rerender `kb-scratch` and `cribbage`;
   - run one walk through the helper. It sends its question to `ned` in the clear.
4. Get a review, and record the result in this plan.
**Verification:** step 1's measurement as run, and `wb run code-work check`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-make-the-theme-search-fast-enough-for-the-walk#D`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. B changes `themevectors.py` after A, so A's tests are rerun under both Pythons in B. A's comparison against `4110f65` on real data checks the search, and D's measurement the speed.

## Risks and sensitive actions

- **The crawl approval.** A and B edit `engine/kb`, which voids it. They are built in a worktree and copied together, so the owner approves once.
- **The environment.** Making `engine/.venv` again stops the crawl while it is made, and installs packages; both are the owner's. A second environment avoids touching the crawl's.
- **Memory.** The block is small, about the existing test's bound, so the search's memory beyond the themes stays as it is.
- **Sending.** Nothing new is sent. Only the one live walk of D step 3 sends a question to `ned`, in the clear, and only when the owner runs it.
- **The helper.** Its code is unchanged, so its checks and what it runs stay as reviewed. The copies environment's `site-packages` runs in the engine process, as `engine/.venv`'s does for the crawl today. It lies outside every calling project, which the helper's check on the resolved file already requires.

## Review record

**The `reviewer` agent, 3 rounds of 3.** Converged: round 3 had no blocking findings.
- Round 1, 4 blocking and 5 not blocking, all applied:
  - F1, security: running the given `python` path would have run a calling project's own venv in the engine process. Following its F9, the helper's code is no longer changed; the owner makes an environment with `--copies`, whose `python` is a real file. A throwaway one was tested in the scratch folder: its resolved path is itself, and run by that path it stays the venv.
  - F2: the existing memory test caps the extra peak at 2,000,000 bytes, so the block is set in bytes to pass it unchanged.
  - F3: a block reader around `iter_vectors` would bypass the tests' hooks; it goes through `iter_vectors`.
  - F4: numpy cannot promise identical pages; exact rescoring decides (also Codex R1-F2).
  - F5: no query after a refused reply. F6: one connection, passed with the rows; the stand-in keeps its shape. F7: the walk spec change records what is built. F8: full trailers. F9: the copies environment.
- Round 2, 1 blocking and 2 not blocking, applied:
  - R2-1: rescoring each theme's first row and each running best would cost about 4 to 10 s per query, against the plan's own limits, and nothing timed it before D. The design is now: numpy ranks, then only the themes at or above the page cut less 2·`NEAR` are rescored. A timing gate is in A before the commit.
  - R2-2: the bytes mode checks key, type and length; numpy checks the raw numbers; failures are counted as now.
  - R2-4: the setup check and the note on Homebrew upgrades.
  - R2-3 found the rescoring sound, and its conditions are stated.
- Round 3, 4 not blocking, applied, with one gap:
  - R3-1: the reason a theme below the line cannot reach the page now covers the per-book rule, and the rounding margin.
  - R3-2: no cut, and a short page.
  - R3-3: tests at the page's edge across books and within a book.
  - R3-4: usability is decided on the raw numbers.
  - The gap: the five-question timing now runs in B before its commit.

**Codex, through the review engine** (rounds 1 and 2 `gpt-5.6-terra`, round 3 `gpt-6.1-sol`):
- Round 1, 2 major, applied: R1-F1, the memory claim matches the existing test; R1-F2, exact rescoring decides.
- Round 2, 1 major, applied: R2-F1, the 32-bit vectors cannot overflow in 64 bits; usability is decided by the row checks; an extreme-magnitude test.
- Round 3: no findings. Converged.

The changes after Codex's round 3 are the reviewer agent's round 3 points above.

## Deferred work

- The search by meaning of the cards (`vectors.py`) has the same plain-Python loop. It will slow down as cards are added.
- The theme rows take 5.3 s to read.

## Result

**Increment A: done, committed as `e3df960` on the owner's word; the owner approved the crawl again after it.**

What it does: with numpy, the search reads the vectors through `iter_vectors` in a bytes mode and scores them a block at a time (`BLOCK_BYTES`, 256 KiB). It checks each row on its raw numbers, then rescores exactly the themes at or above the page's cut less 2·`NEAR`. Without numpy, the search runs the plain loop.

**Tests**, run at `2d8b27d` with numpy 2.5.4:

| Python | Command | Result |
|---|---|---|
| `engine/.venv/bin/python` (3.15.0) | `-B -m unittest engine.tests.test_themevectors engine.tests.test_walk` | 309 tests, OK |
| `/opt/homebrew/bin/python3` (no numpy) | the same | 309 tests, OK, 83 skipped |

**Deliberate breaks**, each run on `engine.tests.test_themevectors`; all ten were caught:

| Break | Failures | Errors |
|---|---|---|
| Wrong block boundary | 249 | 20 |
| Tie rule dropped | 94 | |
| Exact rescoring skipped | 95 | |
| `NEAR` = 0 | 4 | |
| Rescoring line at the cut | 10 | |
| Row checks on numpy's norm | 15 | |
| Damaged row scored | 57 | |
| 32-bit scores | 3 | |
| 32-bit query (added) | 1 | |
| Reading around `iter_vectors` | 1 | 30 |

**Library comparison.** The model call was stubbed with stored vectors, so nothing was sent. 20 queries were each run with `per_book` 2 and with 0, at limit 50, against the code at `4110f65`:
- All 40 replies were identical.
- The old code took 57.4–63.3 s per search; the new code took 7.33–9.82 s. The 9.82 s search was the first, run cold, close to the 10 s gate; the rest took 7.3–7.9 s. About 5.3 s of each search is `read_themes`, which this increment does not touch.

**Review by the `reviewer` agent: 2 rounds of 3, converged.**
- Round 1. It found no fault in the code, and checked the cut proof, `held_back`, the plain path and the row checks. Its findings:
  - F1, blocking, was only the pending comparison, which has since come back identical.
  - F3: the 12th-decimal boundary test was missing. Added.
  - F4: numpy's error was not checked on every fixture row. Added.
  - F5: a test that the query reaches numpy as `_unit`'s 64-bit numbers was missing. Added, with a new break for it.
  - F6 was applied: the near-tie test had not in fact put numpy's order wrong; a spy assertion confirmed this. The test now uses a real difference below `NEAR`, with noise set against the exact order, and asserts that numpy misordered the pair.
- Round 2 applied two wording and fixture points: R2-2 and R2-3.

**Not done, noted:**
- F7: each theme now holds a small dict for each query. It is larger than before, and Increment B multiplies it by the number of questions.
- F8: the memory test has no damaged rows, so it never reaches the extra block copy that a damaged row adds.
- F9: the thin timing margin.

**Increment B: done, committed as `3889ced` on the owner's word; the owner approved the crawl again after it, and A, B and the plan were pushed.**

What it does: `themevectors.search_open` searches several queries over a connection the caller holds open, using the theme rows read on that connection. Everything is checked before the first query is sent. Each query is then sent alone and in order, none after a refused reply, and all are scored in one pass. `search` is `search_open` with one query. With no stand-in, `theme_walk` keeps its connection open and calls `search_open` with its own rows, after every check of its own. The stand-in path is unchanged. The documents now say which commands use numpy, that the walk makes one pass with or without it, and the measured times.

**Tests**, run at `e3df960` with numpy 2.5.4:

| Python | Command | Result |
|---|---|---|
| `engine/.venv/bin/python` (3.15.0) | `-B -m unittest engine.tests.test_themevectors engine.tests.test_walk` | 319 tests, OK |
| `/opt/homebrew/bin/python3` (no numpy) | the same | 319 tests, OK, 88 skipped |

One existing test now stands in `search_open` instead of `search`, since the walk no longer calls `search`; its check that the launcher reaches the search is unchanged.

**Deliberate breaks**, each run on both modules; all five were caught:

| Break | Failures |
|---|---|
| Pages swapped between queries | 14 |
| The walk passing rows of another connection | 3 |
| The row checks moved after the queries are sent | 9 |
| The questions checked only as they are sent | 2 |
| The model checked only at the last query | 8 |

**Timing on the library.** The model call was stubbed with stored vectors, so nothing was sent. Five-question walks, with numpy:

| Kind | New code | `e3df960`, one search per question |
|---|---|---|
| Same mechanism | 9.6 s | 47.0 s |
| Same problem | 10.1 s | 46.3 s |
| Fit together | 11.0 s | 46.7 s |

The gate is under 30 s. The JSON outputs of the new code and of `e3df960` were byte-identical for all three kinds.

**Review by the `reviewer` agent.**
- Round 1: the code does what the scope asks. Its findings:
  - F1, blocking, applied: the documents called the 47 s "without numpy", but it was measured with numpy, one search per question. The wording is corrected, and says that a walk without numpy was not measured.
  - F4, applied: `search_open` refuses a single text, and more than `MAX_QUERIES` (20).
  - F5, applied: `search` reads the config's entry before opening the file again.
  - F2, not applied: memory per query. The state now grows with the number of questions, at most five for the walk. This is A's F7, on the todo list.
  - F3, kept on purpose: `search_open` checks the file itself whatever its caller checked. It costs one key scan, inside the measured time.
  - F6, applied: this Result.
- Round 2, converged with no blocking finding. F1, F4 and F5 were found fixed. N1 (a test for bytes given as the queries) and N2 (the README naming the limit of 20 queries) were applied. The 319 tests then passed again under the venv Python, and under `/opt/homebrew/bin/python3` with 88 skipped.

**Increment C: done, not committed. It waits for the owner's word.**

What it does, with no code change:
- `engine/README.md` has a new section, "A Python with numpy for the `kb` helper". It says:
  - why the helper needs a Python made with `--copies`;
  - the two ways to make one: `engine/.venv` again with the crawl stopped and no run going, or a second environment outside every project;
  - that `python` in `helper.json` names its `bin/python3.15`;
  - a one-line check;
  - what to do after Homebrew changes its Python.
- `README.md` gives the same in short, and its sentence on numpy now covers the theme search.
- The `walk-from-themes` skill says that a call stopped at the helper's limit is a fault for the owner to see: tell the owner, and do not call again with the same questions. A new test in `engine/tests/test_package.py` holds the phrases, and that the quoted message is the helper's.

**Verification**, at `3889ced`:
- `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -m unittest engine.tests.test_package`: OK. Against the skill as committed, the new test failed (1 failure).
- `wb run code-work check`: no problems.
- The check line was tried:
  - on a throwaway venv made with `/opt/homebrew/bin/python3 -m venv --copies` in the scratch folder, without the numpy import: it printed `True` and its folder. The venv was then deleted.
  - on the current `engine/.venv/bin/python3.15`: it printed `False`, its folder and numpy 2.5.4. Run by its link path, numpy imports, but the helper would run the link's target.

**Review by the `reviewer` agent, round 1: no blocking findings.** All seven were applied:
- F1: the step for making `engine/.venv` again now waits until `crawl-status` shows `"running": false`, since `state` says `stopped` as soon as the stop file exists.
- F2: the claim is limited to what was tried: at a terminal, with nothing installed.
- F3: the timings say the model call was stubbed, and the skill no longer promises a margin.
- F4: `README.md` gives the setup in short.
- F5: `README.md`'s sentence on numpy is corrected.
- F6: each command of the step says the folder it is run from.
- F7: this Result.

**Not changed:** the review noted that the same stop-file-then-act pattern appears in the engine README's steps for accepting the model's placement picks.

**Increment C** was committed as `2dc54d4` on the owner's word, and pushed.

**Increment D: done, committed on the owner's word in the commit that marks this plan Completed.**

**The owner's steps**, each done by the owner:
- made a second environment with `--copies` (`helper-venv`, outside every project) and installed the lock by hash;
- named its `bin/python3.15` in `helper.json`;
- gave the package its new approval;
- updated and rerendered `kb-scratch` and `cribbage`.

**Checked afterwards:**
- The check line on the helper's Python printed `True`, the environment's folder and numpy 2.5.4.
- The installed `walk-from-themes` skill has the package's hash (`93613da6…`) in both projects, and the rendered skill holds the timeout paragraph.
- A rerender preview of each project said "nothing to change".

**Step 1, the measurement.** The script's SHA-256 is `f8bb1bd01f814cae69f36333014014330ef2325ac4a0f0f2f8f13d9e8ac77b8e`. It ran at `2dc54d4`, with the embedding stubbed so that nothing was sent:

| What | Time |
|---|---|
| One search, limit 50 | 7.47 s |
| Walk, same mechanism, 1 question / 5 questions | 9.61 s / 9.64 s |
| Walk, same problem, 1 question / 5 questions | 9.62 s / 9.98 s |
| Walk, fit together, 1 question / 5 questions | 10.51 s / 10.99 s |

**The live walk**, on the owner's word. `ned`'s check was run first. The walk ran from `kb-scratch` through `wb run kb theme-walk`, with five general questions sent to `ned` in the clear. It took 16.9 s end to end and gave 12 leads, 8 follow-through and 4 exploration. Each question found 50 themes, and there was no warning.

**Step 2:** the measured entry is in `docs/specs/theme.md`, with its provenance.

**`wb run code-work check`:** no problems.

**Review by the `reviewer` agent, round 1: no blocking findings.** It checked the entry's figures against the runs, that nothing tracked points to an untracked path, and the plan's criteria. All five of its points were applied:
- F1: this plan's status is now Completed.
- F2: this check and this review are recorded.
- F3: the live walk's provenance now names its kind, the embedding model, the skill's commit and the workbench version.
- F4: the conclusion keeps to what this run measured, and names the earlier split as such.
- F5: the entry says how the stored vectors stood in, and that each figure is one run.

**The plan as a whole:**
- **Results:** A's comparison against `4110f65` covers them; all 40 pages were identical.
- **Speed:** D's measurement covers it.
- **Every criterion is met:**
  - a search takes under 10 s, and a five-question walk under 30 s;
  - the pages are unchanged;
  - the helper's code is unchanged;
  - a live walk through the helper finished in 16.9 s, and the owner's own project then ran two walks through the helper, of the kinds same problem (five questions) and fit together (three), and both finished with no warning;
  - the times are recorded.
