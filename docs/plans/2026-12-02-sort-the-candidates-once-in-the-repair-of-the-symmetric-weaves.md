# Sort the candidates once in the repair of the symmetric weaves

Status: Proposed
Created: 2026-12-02
Candidate: none (a follow-on of plan `2026-12-02-make-the-repair-of-the-weave-of-fit-together-cheaper`: the same change, applied to the other two kinds)
Specs: docs/specs/weave.md, docs/specs/population.md

## Goal

The repair of the weaves of same mechanism and same problem (`repair_links` in `engine/kb/weave.py`) works out the order of its
candidates once, not once for each column it takes. It gives exactly the links it gives today, and a due repair of each kind takes
measurably less time, so that it overruns the idle window by less.

## Scope

- In `repair_links`, the gather of the new themes and the second gather (`again`) each sort their candidates by the same key as today,
  `np.lexsort((b, a, -m))`, once, and take every column (`a, b, m, s_, bd` and the extra columns of the same-problem weave) in that one
  order.
- Before the change: a test that pins today's links of `repair_links` on random cases of both kinds, every field of each link, the
  extra method closeness of the same-problem weave included; and a timed due repair of each kind on a scratch copy, with the sort
  timed apart.
- After the change: the same timed repairs, a comparison of their links with those of today's code, and the cost recorded in the
  comment on `WEAVE_RESERVE_S` and the documents.

## Non-goals

- No change to which themes gather again, to the rule of the repair, or to the build (`select` already sorts once).
- No change to the weave of fit together, which plan `2026-12-02-make-the-repair-of-the-weave-of-fit-together-cheaper` changed.
- `WEAVE_RESERVE_S` stays 45.

## Assumptions and constraints

- The two loops of `repair_links` take `zip(*(v[np.lexsort((b, a, -m))].tolist() for v in (...)))`, which works out the same sort
  for each column. One sort taken by each column gives the same order and therefore the same links. In the weave of fit together the
  sort and the turning into lists took 72.3 of 193 seconds of a due repair, of which one sort was about 14 seconds and the lists about
  2, so sorting once saved about 56 seconds (that plan's Result, Increment A).
- The due repairs of the live crawl log of 2026-12-02 took 76 and 80 seconds (same mechanism) and 88 and 97 seconds (same problem).
  They ran in live windows on a loaded machine, so the before and after of this plan are measured instead on one scratch copy.
- `RepairLinksTest` already compares `repair_links` with a plain-Python rule (`reference_repair`) on random cases, and
  `SameProblemRepairLinksTest` compares the repair with and without the extra column. On random vectors exact ties are practically
  absent, so neither sees the order of ties, which is the one thing the sort decides; and `RepairTest` compares the file with
  `repair_links` itself. A pin of today's output of every field, and hand cases of ties, are added.
- A random case reaches the second gather (`again`) only when a link is lost: by a gone or changed theme, or by a link displaced.
  The cases of A step 1 are chosen so that both gathers run, for both kinds.
- Engine edits void the crawl approval: the engine change is built in a worktree and copied to the main tree at the end, and the
  owner approves the crawl once, in a terminal. Increment A changes only a test and is committed in the main tree.
- A build of the weave of same mechanism peaked at 5.7 GB and one of same problem at 7.1 GB at 15,763 themes on 2026-12-02
  (`docs/specs/population.md`), and the themes are about 17,300 now, so somewhat more is expected, on the 16 GB machine. The crawl is
  stopped with the stop file, on the owner's word, while the builds and the measured repairs run; the measuring waits for the running
  crawl to end, and the file is removed as soon as they end.
- An instrumented copy of the repair runs slower than the code itself (193 against 178 seconds in the plan before, on the same
  setup), by about the size of the expected saving. So the before and after are each timed on unchanged code, and the instrumented
  copy is used only to split the time.

## Completion criteria

1. `repair_links` sorts the candidates of each of its two gathers once, and gives on the random cases exactly the links recorded
   from today's code, on every field.
2. On the scratch copy, the repair of each kind with the change gives exactly the links today's unchanged code gives from the same
   start, and each is timed the same way.
3. The time of a due repair of each kind before and after is recorded in the plan's Result, the comment on `WEAVE_RESERVE_S`,
   `docs/specs/population.md`, `docs/specs/weave.md` and `engine/README.md`.
4. Each increment is verified, deliberately broken where it changes the engine, reviewed by the `reviewer` agent, and committed
   through the git helper on the owner's word.

## Increments

### Increment A — the links pinned, and the sort measured

**Outcome:** a test pins today's links of `repair_links` for both kinds, and a timed due repair of each kind on a scratch copy says
how much of it the sort takes.
**Dependencies:** none.
**Affected areas:** `engine/tests/test_weave.py`, in the main tree; a scratch index root outside the repository.
**Steps:**
1. Tests, which pass on today's code:
   - **the pin:** `repair_links` on random cases (several seeds and slot counts, with gone, changed and added themes), with and
     without the extra column, compared by a hash of every field of the sorted links with values recorded from today's code. The
     cases are checked to send links through both gathers, for both kinds;
   - **ties:** a hand case for each gather (the new themes, and `again`) in which equally close candidates compete for one slot,
     compared with `reference_repair`, which orders ties by the keys. The median passed is below the tied closeness, since the
     repair keeps only candidates above it.
2. With the owner's word, make the stop file and wait for the running crawl to end.
3. On a scratch root: a copy of the real file of theme vectors; the weave of each symmetric kind built from it without the themes of
   books drawn at random (seed 2026) until at least 5.2 percent of the themes are gone; then the full copy put back. Whether a repair
   is due is reckoned for each weave from its own themes, so the status of each kind is read and recorded, and it must say
   `repair_due: true` and `full_build_needed: false`; if a kind is short, more books are drawn in the same order and both are built
   again. A copy of each built weave is kept aside, and put back before every later repair, so that each runs from the same start.
4. For each kind, from that start:
   - time a status and a due repair with today's unchanged code under `/usr/bin/time -l`; this gives the time before, and the file
     of today's links that B compares with, which is kept;
   - then, from the start again, run a copy of `repair_links` that times the sort, the turning into lists and the rest apart, and
     check first that the copy gives the recorded links of step 1. This run gives the split only.
   Remove the stop file when the runs end. The Result records, for each kind: the sha256 of the copy of the file of theme vectors
   and of each kept start, the books and themes taken out, the commit, Python's and numpy's versions, the command of each run, the
   status and the counts of each repair, its time and peak footprint, and the split.
5. **Stop rule:** the split of step 4 records, for each gather, both the time of all k sorts together and the time of one sort. The
   expected saving of a kind is the time of all k sorts of its two gathers times (k − 1) / k, k being the number of columns (5 for
   same mechanism, 6 for same problem). If it is under 15 seconds for both kinds, the gain is too small for an engine change and a new
   approval of the crawl: A is still reviewed (step 6) and, on the owner's word, committed, since its tests pin today's repair, and
   the plan then stops before B and reports to the owner. If it is 15 seconds or more for either kind, go on, since the change is the
   same code for both.
6. The `reviewer` agent on the tests and the measurement, whichever way the stop rule falls.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave` in the main tree; the measurement as run.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-02-sort-the-candidates-once-in-the-repair-of-the-symmetric-weaves#A`.

### Increment B — sorted once, measured, documented and replayed

**Outcome:** `repair_links` sorts once in each gather, gives the same links, is measured on the scratch copy, and the cost is
recorded; the change is in the main tree and the owner approves the crawl again.
**Dependencies:** A, and its stop rule not met.
**Affected areas:** `engine/kb/weave.py` (`repair_links` only) and `engine/kb/crawlidle.py` (the comment only), in a worktree;
`docs/specs/population.md`, `docs/specs/weave.md`, `engine/README.md` and the plan's Result, in the main tree, which the crawl's
approval does not cover.
**Steps:**
1. In a worktree: in each of the two gathers of `repair_links`, work out `np.lexsort((b, a, -m))` once and take every column in that
   order.
2. Deliberate breaks, the cached bytecode deleted and the tests run with `-B`, in each gather: each column in turn taken out of line
   (the closeness, the wording, the band, and the extra column); the ties broken by the last key first. Each must be caught by a
   test, or the miss recorded with a reason.
3. With the owner's word, make the stop file and wait for the running crawl to end. On the scratch root of A, from the kept start,
   time a status and a due repair of each kind with the change under `/usr/bin/time -l`, as A timed today's code, and compare their
   links with today's files that A kept: they must be identical. If they differ, stop and report to the owner. Remove the stop file.
   The Result records the same provenance as A step 4, and the result of the comparison; the measured entry of
   `docs/specs/weave.md` gives the inputs' hashes, the versions, the commit and the conclusion for each kind.
4. Update the comment on `WEAVE_RESERVE_S` with the due repairs of the two kinds after the change; record the before and after in
   `docs/specs/population.md`, in the `[measured]` evidence of `docs/specs/weave.md`, and in `engine/README.md`. No `[agreed]` text
   changes.
5. The `reviewer` agent on the change, the breaks, the measurement and the documents.
6. With the owner's word, copy the engine files into the main tree, run the verification, and commit through the git helper. Then
   ask the owner to approve the crawl in a terminal.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_weave engine.tests.test_crawlidle` in the worktree, then
the breaks of step 2, the measurement of step 3, and in the main tree after the copy `engine/.venv/bin/python -m unittest
engine.tests.test_weave engine.tests.test_crawlidle engine.tests.test_crawlstatus`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-02-sort-the-candidates-once-in-the-repair-of-the-symmetric-weaves#B`.

## Verification for the plan as a whole

A's test stands unless B changes it. B's run in the main tree after the copy is the plan's final check. No wider run is planned: the
change is inside `repair_links`, which only `repair` and its tests call.

## Risks and sensitive actions

- **Memory and the crawl.** The scratch builds and repairs need the crawl stopped; the stop file is made only on the owner's word and
  removed as soon as each measurement ends.
- **The crawl approval.** Copying the engine into the main tree stops new runs until the owner approves again, in a terminal.
- **The links change.** Not expected: the order is the same. B step 3 compares the links on the real library and stops the plan if
  they differ.
- Nothing is sent to any model or over the network, and nothing is pushed.

## Review record

**The plan, before approval, round 1 (2026-12-02).** The `reviewer` agent (the project's read-only reviewer; model not reported).
Recommendation: blocking findings. It confirmed that one sort gives the same order and links in both gathers, the extra column
included; that A's test, outside `engine/kb`, does not touch the crawl's approval; and the plan's form. All nine findings were applied:
- F1, blocking: no named test could see the order of ties, since random vectors have practically no exact ties and `RepairTest`
  compares with `repair_links` itself. A step 1 adds a hand tie case for each gather, compared with `reference_repair`.
- F2, blocking: B compared with a file made by an instrumented copy, which runs slower by about the expected saving. A now times
  today's unchanged code for the before and the reference file, and uses the copy only for the split; B times the same way.
- F3: nothing kept the start: A step 3 keeps each built weave aside and puts it back before every repair.
- F4: the stop rule was unclear for one kind above and one below, and tested the sort and lists while the change saves only part
  of the sort. It now tests the expected saving per kind, and goes on if either reaches 15 seconds.
- F5: B step 3 now waits for the running crawl to end.
- F6: A's random cases are checked to reach the second gather for both kinds.
- F7: B's breaks take each column out of line, the wording and the band included.
- F8: the 72 seconds were the sort and the lists, now said with their split; B says where the documents are edited; B's
  verification runs with `-B`.
- F9: the memory figure now cites its source, with the growth since.

No security risk was named.

**Peer review by the project's review engine (2026-12-02), on the owner's request,** after the round above: the bridge the owner's
profile names (`ask-codex`, location reported as unknown; the plan holds no secret). Three rounds of the bound of 3; the third
converged with no meaningful findings. Applied:
- R1-F1: whether a repair is due is reckoned per weave, so one kind could fall short of 5 percent. A step 3 reads and records each
  kind's status and draws more books if a kind is short.
- R1-F2: the measurements did not require their provenance. A step 4 and B step 3 list what the Result and the spec entry record.
- R1-F3: a met stop rule left A unreviewed and uncommitted. A is reviewed and, on the owner's word, committed either way.
- R2-F1: "the sort time" was ambiguous between one sort and all k. Step 4 records both, and the saving is reckoned from all k.
None rejected.

## Deferred work

None yet.

## Result

Empty until work starts.
