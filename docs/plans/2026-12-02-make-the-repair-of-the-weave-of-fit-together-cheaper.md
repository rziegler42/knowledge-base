# Make the repair of the weave of fit together cheaper

Status: Completed
Created: 2026-12-02
Candidate: none (a follow-up to the completed candidate theme-weave#theme-links-fit-together: a cost its measurement found, with three small leftovers of its reviews)
Specs: docs/specs/weave.md, docs/specs/population.md

## Goal

A due repair of the weave of *fit together* costs clearly less than a full build, so that the idle window of the crawl, which repairs
it unattended (the owner, 2026-12-02: "leave the third weave's repait on the idle window for now"), overruns its deadline by less and
holds the memory for less time. When the plan is done:
- the repair gathers a theme again only on the side where it lost a link;
- a due repair is measured again on the same scratch setup as before;
- the two rules of the repair that no test pins (the tie rule and the repeated pass) have tests;
- the comment on `WEAVE_RESERVE_S` gives the measured costs.

## Scope

- `repair_fit_links` in `engine/kb/weave.py`. A link that is dropped is recorded with the side each end lost: the provider lost an
  outgoing link, the needer an incoming one. The re-gather (`fill`) then gathers each theme as provider only if it lost an outgoing
  link, and as needer only if it lost an incoming one.
- The theme that takes a new candidate in the gather of the new themes, at the end where it takes it, gains no free slot: one link is
  dropped and the new one put in its place. It no longer gathers on that side for that reason alone (a choice of this plan, checked
  by the equality test of B).
- A keyword of `repair_fit_links`, `both_sides`, false by default, that keeps today's re-gather: it hands `fill` today's set of
  themes, the taking ends included, on both sides. It is used by the tests, as the reference the cheaper repair must equal, and a test
  pins it to the links today's code gives. Nothing else passes it. C's comparison on the real library uses the file today's unchanged
  code made, not this keyword.
- **Added after A, on the owner's word (2026-12-02: "go with option 1"):** the candidates are sorted once and not once for each of
  their five columns. Today `np.lexsort` is worked out again for each column, with the same key, in `fill`, in the gather of the new
  themes and in `_give_incoming`. A measured this as the largest single cost of the repair (72 s of 193 s, almost all of it in `fill`).
  Sorting once gives the same order, so the same links.
- Where the profile of Increment A shows a cost inside the re-gather that the same change can remove without changing what is
  gathered, that too. An example is the summary closeness of a theme worked out twice when it gathers on both sides.
- Tests in `engine/tests/test_weave.py`:
  - a hand case where a new candidate ties the weakest link of a full slot and is refused;
  - a case, by hand or from a search of seeds, where one pass of drop and re-gather leaves a slot free that the repeated pass fills;
  - tests that the side-specific re-gather keeps the invariants the repair has today.
- The comment on `WEAVE_RESERVE_S` in `engine/kb/crawlidle.py`. Only the comment: the value of 45 seconds is not changed.
- A due repair measured again, and `docs/specs/population.md`, `docs/specs/weave.md` and `engine/README.md` where they give the cost
  of the repair.

## Non-goals

- The build of the weave, its file, its reader (`check_rows`), `show` and the other two weaves. None of these change.
- The rules of the repair as the spec states them: the strongest-first order, the strictly-stronger replacement, the one book per
  band, the given links, the floor on incoming links and its cap. Only *which themes gather on which side* changes.
- A bound on the candidates, below 300 or by an index. That is a separate item on the owner's list, for when the library grows.
- When a repair is due, the value of `WEAVE_RESERVE_S`, and whether the idle window repairs this weave. The owner decided the last.
- The model check of each link and the walk over the new weaves.
- Any call to a model or use of the network, and any package other than numpy.

## Assumptions and constraints

- **The cost, as measured on 2026-12-02** (plan `2026-12-02-link-what-one-theme-provides-to-what-another-needs`, Increment E):
  - 892 waiting themes of 16,400 were repaired in 178 seconds, peak footprint 8.97 GB.
  - That is more than the 130 seconds of the full build the repair started from.
  - 11,272 links were displaced, and 12,077 themes gathered again on both sides.
- **The cause, as read in the code.** `fill` hands every theme that lost a link to `_directional_candidates` both as provider and as
  needer. Each side costs a full row of closeness against every theme. (12,077 is the final count of themes that lost a link, which
  also holds the ends of the given links turned earned, so it is not exactly the number handed to `fill`.) A dropped earned link frees
  an outgoing slot and book at its provider, and an incoming slot and book at its needer, and nothing else. A dropped given link frees
  only a book and a unit of the cap at its provider, and an incoming slot and book at its needer. So **a theme needs to gather only on
  the side it lost**. This is my reading, and Increment A measures it before
  Increment B relies on it.
- **Why the result stays right.** The invariant the tests check (`no_earned_pair_that_fits_is_left_out`, with `top` above the
  number of themes) is that every pair above the median that is not linked is kept out by a full slot or by a book already linked in
  the band. A pair can stop being kept out only if its provider lost an outgoing slot or book in that band, or its needer lost an
  incoming one. In the first case the provider gathers as provider and finds the needer. In the second the needer gathers as needer
  and finds the provider. The same holds for a given link becoming earned, which needs a free earned outgoing slot at its provider.
  The plan's reviewer checked this against the code. Every drop goes through `drop()` or through not putting back the links of removed
  or gone themes, and a dropped link frees nothing else. So with `top` above the number of themes, as in every random case of the
  tests, the cheaper repair should give exactly today's links. B tests that equality.
- **The cost is not only the rows.** Today's repair gathers about 26,000 rows against the build's 32,800, yet it took longer than the
  build. So the per-candidate loop of `fill`, its sorting of the whole candidate set, or repeated passes of the loop may weigh as much
  as the rows. A's profile splits these before B starts.
- **The cut of 300 candidates** makes the repair differ from a full build already. With side-specific gathering, a pair that only the
  other end would have put forward can now be missed where today it would be found. Increment C counts how often this happens on the
  real library, against today's repair and against a full build. The owner judges the count. The plan does not drop or change a rule
  for it.
- **Target:** a due repair on the same scratch setup at most 90 seconds, about half of today's. A result above it stops the plan at
  Increment C, for the owner to decide.
- **Engine edits void the crawl approval.** A and B are built in a worktree and held as snapshots. C replays them into the main tree,
  commits each through the git helper with its trailer, and asks the owner to approve the crawl once, in a terminal, at a time the owner
  picks.
- Python 3.15.0 and numpy 2.5.4 as pinned. The measurements are run on scratch copies of the file of theme vectors in a scratch index
  root, never on the real weave file, and nothing tracked names a scratch path.

## Completion criteria

1. `repair_fit_links` gathers a theme again only on the side or sides where it lost a link, and the repair sorts its candidates once.
   Every existing test of the fit-together repair passes unchanged, and the new tests of the tie rule, the repeated pass and the side-specific gather pass.
2. A deliberate break of each new rule is caught by a test, or the miss is recorded with a reason.
3. On the scratch setup of 2026-12-02 (seed 2026, the themes of 93 books taken out), a due repair takes at most 90 seconds, or the plan
   has stopped for the owner with the figure.
4. The difference in links between the cheaper repair, today's repair and a full build of the same copy is counted and recorded.
5. The comment on `WEAVE_RESERVE_S`, `docs/specs/population.md`, `docs/specs/weave.md` and `engine/README.md` give the new measured
   cost. No text marked `[agreed]` is changed.
6. The engine changes are in the main tree as one commit per increment, and the owner has approved the crawl again.

## Increments

### Increment A — the tests of today's repair, and where its time goes

**Outcome:** the tie rule and the repeated pass of today's repair are pinned by tests, and a profile shows where a due repair spends
its time. No behaviour changes.
**Dependencies:** none.
**Affected areas:** `engine/tests/test_weave.py`, in a worktree; the plan's Result.
**Steps:**
1. Hand cases of the tie rule, one for each of the four places where the repair refuses a candidate that only ties:
   - the weakest link of a full incoming slot at the needer;
   - the weakest earned link of a full outgoing slot at the provider;
   - a link at the needer to a theme of the candidate's book in the band;
   - a link at the provider to a theme of the candidate's book in the band.
   In each the candidate is refused and the old link kept. Break each place on its own (`>=` to `>`) and see its case fail.
2. A case where one pass of drop and re-gather is not enough: a given link dropped after the first re-gather frees a slot that an
   earned pair takes only in the second pass. Build it by hand. If it cannot be built by hand, search seeds of the random cases for one
   that a one-pass break fails. If neither finds one within the session, record that and keep the loop, as today.
3. Profile a due repair on a scratch copy set up as on 2026-12-02 (the full copy of the file of theme vectors; the themes of 93 books
   drawn with seed 2026 taken out; a build from that copy; then the full copy back, and a status and a repair), with `cProfile` and
   `/usr/bin/time -l`. Keep the repaired file of this run on the scratch root, for C's comparison. Record:
   - how the time splits between the gather of the new themes, `drop_given_at_least`, `_give_incoming`, and, inside `fill`, the gather
     of the candidates apart from the loop that takes them;
   - how many passes the loop makes, and how many themes each pass hands to `fill`;
   - for every pass of the loop, how the themes handed to `fill` split into those that lost only an outgoing link, only an incoming
     one, and both, and how many of them only took a new candidate in the gather of the new themes.
   The counts are taken by a script outside the repository that wraps today's functions while the profile runs. The engine is not
   changed.
4. **Stop rule:** from these counts, estimate the time of a repair that gathers each theme only on the side it lost. The rows of the
   gather scale with the themes on each side, and the loop with the candidates, which are at most `top` × 4 bands a row. The parts
   that do not change (the reading of the weave, the gather of the new themes, `_give_incoming`, the writing) are carried at their
   measured values. Record the estimate and its working in the Result. If the estimate is above 90 seconds, stop and bring the
   profile to the owner before B.
5. Record, on the random cases of `FitTogetherRepairLinksTest`, the links today's code gives, as the fixture that pins `both_sides`
   in B.
6. The `reviewer` agent on the tests, the fixture and the profile.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave` in the worktree, and the breaks of steps 1 and 2.
**Evidence:** a snapshot of the worktree's test file, held until C, and the profile recorded in the Result. The commit is made in C,
with the trailer `Plan: 2026-12-02-make-the-repair-of-the-weave-of-fit-together-cheaper#A`.

### Increment B — the re-gather on the side that lost a link

**Outcome:** `repair_fit_links` records, for every link it drops, that the provider lost an outgoing link and the needer an incoming
one. It gathers each theme as provider, as needer, or both, accordingly.
**Dependencies:** A. A's stop rule was met, at an estimate of about 110 s; the owner then added the sort of step 4, with which the
estimate is about 88 s. That estimate can be wrong by more than 2 s either way (A's Result), so C's measured stop rule decides.
**Affected areas:** `engine/kb/weave.py` (`repair_fit_links`, `_give_incoming` for the sort only, and `_directional_candidates`
only if step 3 needs it), and `engine/tests/test_weave.py`, in the worktree.
**Steps:**
1. Tests first:
   - **the reference:** with `both_sides=True`, the repair gives exactly the links that A step 5 recorded from today's code;
   - **equality:** on the random cases of `FitTogetherRepairLinksTest`, and on the fixed grid of `FitTogetherRepairTest` called
     through `repair_fit_links` directly, the repair gives the same links as the same repair with `both_sides=True`, compared on
     `(provider, needer, band, given)`. The closeness is not compared exactly: a
     pair found only from the needer's end carries the value worked out that way round, which can differ by rounding;
   - **sides:** on hand cases, with `_directional_candidates` wrapped to record its calls, the `fill` calls gather a theme that lost
     only an incoming link only as needer, and one that lost only an outgoing link only as provider. The wrapper tells the `fill` calls
     apart from the gather of the new themes and from the call of `_give_incoming` (which passes no providers);
   - the existing invariants (`fit_invariants`, `no_needer_left_with_an_available_provider`, `no_earned_pair_that_fits_is_left_out`)
     still hold after every repair of the random cases.
   See the sides tests fail on today's code.
2. Record the side at every place that drops a link and frees something:
   - the links of removed or gone themes: the end that stays lost an outgoing or an incoming link;
   - links displaced by a stronger candidate: the other end of the displaced link lost it. The end that takes the candidate in its
     place gains no free slot and is not recorded for this;
   - given links dropped by `drop_given_at_least`: the provider lost an outgoing book, the needer an incoming slot and book. It
     returns the two sets instead of one.
   The turning of a given link into an earned one in `fill` drops and puts back the same pair, frees nothing, and records no side.
   `touched` and the count it gives (`themes_that_lost_a_link`) stay as they are. Hand `fill` the two sets and pass them to
   `_directional_candidates` as its `providers` and `needers`. The loop and `_give_incoming` are unchanged. Update the docstrings of
   `repair_fit_links` and `fill`, which say "as provider and as needer".
3. Only if A's profile shows it: work out the summary closeness of a theme once when it gathers on both sides. The candidates it
   returns must be identical, which a test compares on the random cases.
4. Sort the candidates once, with the same key as today, and take the five columns in that one order: in `fill`, in the gather of
   the new themes, and in `_give_incoming` (whose key is its own, `(a, -c, b)`, and stays so). The reference test of A, the equality
   tests and the tests of the floor on incoming links must pass unchanged.
5. Deliberate breaks:
   - gather every theme on the provider side only;
   - swap the two sides;
   - leave out the side of the given links that `drop_given_at_least` drops;
   - leave out the side of the links of removed themes;
   - sort the candidates in `fill` by closeness alone, leaving out the order of the keys that breaks a tie.
   Each must be caught by a test, or the miss is recorded with a reason.
6. The `reviewer` agent on the change.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_crawlidle` in the worktree.
`test_crawlidle` is included because the idle window calls `repair`. Then the breaks of step 5.
**Evidence:** a snapshot of the two files, held until C. The commit is made in C, with the trailer
`Plan: 2026-12-02-make-the-repair-of-the-weave-of-fit-together-cheaper#B`.

### Increment C — measured on the real library, replayed, and documented

**Outcome:** the cheaper repair is measured on the scratch setup and compared, the comment and the documents give the cost, and the
engine changes are committed in the main tree, with the crawl approved again.
**Dependencies:** B, and the owner's word for the replay at a time the owner picks.
**Affected areas:** `engine/kb/crawlidle.py` (the comment only), `docs/specs/population.md`, `docs/specs/weave.md`,
`engine/README.md`, the plan's Result; the main tree.
**Steps:**
1. On the scratch setup of A, step 3, with B's code: time a status and a due repair under `/usr/bin/time -l`.
2. Compare three sets of links on the same full copy: the repair with B's code, the repair with today's code (the repaired file
   that A step 3 kept on the scratch root), and a full build. Count the links in each, the links that differ, and how many of the differences are earned, given, and in which band.
3. **Stop rule:** a repair above 90 seconds stops the plan here, with the figures, for the owner to decide.
4. Update the comment on `WEAVE_RESERVE_S`. It gives the fit-together status and repair of step 1, and for the first two kinds the
   due repairs of the live crawl log of 2026-12-02 (same mechanism 76 and 80 seconds, same problem 88 and 97 seconds), with their
   dates. The other two kinds are not measured again. The value stays 45.
5. Record the new cost in `docs/specs/population.md` and `engine/README.md`. In `docs/specs/weave.md`, change the `[proposed]` bullet
   on the built weave where it says which themes gather again (the repair sub-bullet) and that the cut is put forward "from both ends"
   (the slots sub-bullet), to say what the repair now does. No `[agreed]` text changes.
6. The `reviewer` agent on the comment and the documents.
7. With the owner's word, replay the snapshots of A and B and the changes of C into the main tree, one commit for each increment,
   through the git helper with its trailer. Then ask the owner to approve the crawl in a terminal.
**Verification:** the measurement of steps 1 and 2 as run. In the main tree after the replay, `engine/.venv/bin/python -m unittest
engine.tests.test_weave engine.tests.test_crawlidle engine.tests.test_crawlstatus`, because the replay is a copy and a copy can miss a
file. `test_crawlstatus` compares the spec's step list.
**Evidence:** the three local commits of the replay, the last with the trailer
`Plan: 2026-12-02-make-the-repair-of-the-weave-of-fit-together-cheaper#C`.

## Verification for the plan as a whole

The verification recorded for A and B stands unless a later increment changes their files. If C's review changes the engine, the
tests of B are rerun. The run in the main tree after the replay is the plan's final check. No wider run is planned: the change is
inside `repair_fit_links`, which only `repair` and its tests call.

## Risks and sensitive actions

- **The repair's result changes.** With the cut of 300 candidates, a side-specific gather can miss a pair that today's repair finds
  from the other end. C counts it on the real library, and the owner judges the count.
- **Memory while measuring.** A's profile and C's measurement each build a weave from a scratch copy (about 10 GB) and repair it
  (about 9 GB) on the 16 GB machine. The owner chose to stop the crawl while they run (2026-12-02: "stop the crawl"). The stop file
  is made, with the owner's word, just before A's profile and C's measurement, and removed when each ends.
- **The crawl approval.** Replaying the engine into the main tree stops new runs until the owner approves again. The owner picks the
  time.
- Nothing is sent to any model or over the network, and nothing is pushed.

## Review record

**The plan, before approval, round 1 (2026-12-02).** The `reviewer` agent (the project's read-only reviewer; model not reported).
Recommendation: blocking findings. All ten were applied:
- 1, blocking: Increment A had no review step. A step 6 added.
- 2: the argument under "Why the result stays right" was checked against the code and holds. Recorded in the assumptions.
- 3: the invariants alone may miss a wrong side, because the floor on incoming links can fill a slot the re-gather skipped. B now
  tests equality with today's re-gather, kept as the keyword `both_sides`, and says how a test sees the sides.
- 4: today's repair gathers fewer rows than a build yet takes longer, so the rows are not the whole cost. A's profile now splits
  `fill` into its gather and its loop, and counts the passes and the sides.
- 5: A's stop rule could not predict the 90-second target. It now estimates the time from A's counts.
- 6: the end that takes a new candidate in place of a displaced link gains no free slot. It no longer gathers for that reason.
- 7: the turning of a given link into an earned one frees nothing and must record no side; `touched` and its count stay;
  `drop_given_at_least` returns two sets. All named in B step 2.
- 8: the tie tests now cover all four places that refuse a tie, each broken on its own.
- 9: the docstrings and the two spec sub-bullets that say "both ends" or "as provider and as needer" are named in B and C.
- 10: the comment's figures for the first two kinds now come from the live log of 2026-12-02, and A keeps its repaired file for C.

No security risk was named.

**Round 2 (2026-12-02).** The same reviewer. Recommendation: no blocking findings. It confirmed all ten round-1 findings resolved,
and checked case by case that the end taking a new candidate gains no free slot. Its six small findings were applied:
- R2-1: `both_sides` was not pinned to today's links, so the equality test could not check the exclusion of the taking ends. It now
  hands `fill` today's set on both sides, and A step 5 records today's links as a fixture that a test of B checks.
- R2-2: C's comparison uses the file today's unchanged code made, not the keyword. Said in Scope.
- R2-3: A step 4 now says which parts are carried at their measured values, counts the sides for every pass, records the estimate
  in the Result, and says the counts come from a script outside the repository.
- R2-4: the cost assumption now says what a given link frees and what the 12,077 holds.
- R2-5: `FitTogetherRepairTest` is a fixed grid. B step 1 calls it through `repair_fit_links` directly.
- R2-6: the unclear "choices listed with it" is replaced below.

Left for the owner: the plan's approval, and with it the plan's own choices: the 90-second target, that the taking end no longer
gathers, that a difference from today's repair on the real library is counted rather than ruled out, and that `WEAVE_RESERVE_S` stays
45. The owner chose to stop the crawl while A and C measure.

## Deferred work

- A bound on the candidates of the weave of fit together, for when the library grows.
- The model check of each link that writes which part of the need the provider supplies.
- Letting the walk follow the second and third weaves.

## Result

**The owner's word (2026-12-02):** "commit, approve, start implementation". The plan was committed (`b48a785`) and approved by the
`ask` route, with digest `8cce0480557f0d595cd39932e6ee9813` shown to the owner first.

### Increment A — in progress, stopped at its stop rule (not committed)

Work is in a worktree branched from `e5de9ca`; the engine is not changed.

**Steps 1, 2 and 5, the tests.** In `engine/tests/test_weave.py`:
- `FitTogetherRepairRulesTest`, 5 hand cases:
  - one for each of the four places that refuse a candidate that only ties: the weakest link of a full incoming slot, the weakest
    earned link of a full outgoing slot, a link from the same book at the needer, and a link to the same book at the provider;
  - a case where a given link dropped after the first re-gather frees a slot and its book at the needer, which a second re-gather
    fills.
- `FitTogetherRepairReferenceTest`: the links the repair gives on the 15 random cases of
  `test_a_repair_that_adds_and_removes_themes_keeps_the_rules_and_the_floor_on_incoming_links`, from the code at `e5de9ca` (the
  worktree's engine did not differ from it), each as a hash of all six fields of its links, sorted. (First made of four fields,
  without the closeness and the wording; widened after the review, below.)
- `engine/.venv/bin/python -B -m unittest engine.tests.test_weave` in the worktree, after the review's fix: 230 tests, OK.
- Breaks, by a script outside the repository that edits one line of `engine/kb/weave.py`, runs `FitTogetherRepairRulesTest` and puts
  the file back: each of the four `>=` turned into `>`, and the loop cut to one pass. Each was caught by its own case and no other.
- **Found while doing so:** a break that changes the file by the same number of bytes within the same second can run the cached
  bytecode of the break before. The first run of the breaks showed two of them failing the wrong case. The script now deletes the
  cached bytecode and runs with `-B`. The break runs of the earlier plan did not, so a rerun of them is on the owner's list.

**Step 3, the profile, as run on 2026-12-02**, with the crawl stopped by the stop file each time (21:37 to 21:42Z and 21:44 to
21:47Z), at commit `e5de9ca`, Python 3.15.0, numpy 2.5.4.
- The setup: the scratch index root of the plan before, which holds the same full copy of the file of theme vectors (sha256
  e4d5e507ba49ddd0…) and the weave built from it without the themes of 93 books (seed 2026). Both were copied into a fresh scratch
  root, and the repair was run there as `theme-links repair` runs it.
- **Two departures from step 3, and why.** No new build was made: the build code is unchanged, and the earlier build from the same
  copy is the same starting point. And the repaired file kept for C is not this run's but the one the plan before made on 2026-12-02
  from the same start, with the engine unchanged, because this run used an instrumented copy of the repair; Scope asks C to compare
  with a file made by today's unchanged code.
- `repair_fit_links` was replaced, for these runs only, by a copy of its own source with lines added that record or time its steps,
  by scripts outside the repository. Both copies give exactly the reference links on the 15 random cases, on all six fields (checked
  again after the reference was widened).
- **Under cProfile** the repair took 290 s, against 178 s on 2026-12-02 without it. The profiler inflates the parts made of many
  small Python calls (the reading of the theme vectors makes about 300 million), so its shares were not used for the estimate.
- **By a plain clock** (201 s in all, peak footprint 8.60 GB): status 6.8 s, repair 193.1 s.
  - Reading the weave and the theme vectors (`_inspect`): 30.7 s.
  - `repair_fit_links`: 152.1 s, of which the first pass of `fill` 137.3 s and the second 0.5 s:
    - the gather of the candidates in `fill`: 34.0 s;
    - the sort of the candidates and their turning into lists: 72.3 s. The sort, `np.lexsort`, is worked out once for each of the
      five columns, with the same key each time, so five times over 23.1 million candidates;
    - the loop that takes the candidates: about 31 s.
  - The gather of the new themes 2.2 s, `_give_incoming` 0.2 s, writing the file 3.6 s, and about 20 s for the rest.
- **The sides**, counted on the first pass (12,070 themes, 24,140 rows today):
  - 3,235 lost only an outgoing link, 3,303 only an incoming one, and 1,461 both;
  - 4,071 lost nothing: they only took a new candidate in the gather of the new themes;
  - so a gather by side needs 9,460 rows, 39 percent of today's. The second pass had 23 themes, each on one side. No given link
    turned earned.

**Step 4, the estimate and the stop rule.**
- The first pass of `fill` scales with its rows, and its candidates and its loop with them: 0.39 × 137.3 s ≈ 54 s.
- The rest is carried at its measured value: 193.1 − 137.8 ≈ 55 s.
- **Estimate: about 110 s, above the target of 90 s. The stop rule is met, and the plan stops before B, for the owner.**
- What the profile shows beyond the plan: sorting the candidates once instead of five times gives the same order. From the measured
  72.3 s, one sort is about 14 s and the lists about 2 s. With that as well, the estimate is about 88 s. The same five-fold sort is in
  the gather of the new themes and in `_give_incoming`, where the candidates are few. Sorting once is not in the plan's scope.
- **How far the estimate can be trusted** (from the review). Its error is larger than the 2 s between 88 and 90, in both directions:
  - today a row puts forward about 957 candidates against a cap of 1,200, because a pair found from both ends counts once. A gather
    by side has fewer such pairs, so the candidates, the sort and the loop may scale above 0.39;
  - the repair took 193 s by the plain clock against 178 s on the earlier run, which the clock readings or a difference between runs
    may explain.
  The stop decision does not depend on it: scaled to 178 s, B as first planned is still about 101 s. C's measurement decides.

**Step 6, the review.** The `reviewer` agent, 1 round, on the tests, the reference and the profile. Recommendation: no blocking
findings. It traced each hand case through `repair_fit_links` and confirmed each reaches the place it names and fails for the reason
it states, the second-pass one included (the floor on incoming links cannot put the link back, since the needer is not short). Applied:
- the reference hashed only four fields, though it compares two runs that gather the same rows, so it could not catch a sort that
  put the closeness or the wording out of line, which is the risk of B step 4. It now hashes all six; the equality test of B keeps
  four. The digests were made again from the engine of `e5de9ca`;
- the check of the instrumented copies covered four fields only. Rerun on six: both agree;
- the second-pass case frees a slot as well as a book. Its comment and the wording above say so;
- which repaired file C uses, and that no new build was made: recorded above as departures;
- the estimate's error: recorded above.
Not acted on: the 16-hex digest, which the reviewer found sufficient for 15 fixed inputs.

**A is done and reviewed, held as a snapshot until C:** `engine/tests/test_weave.py`, sha256 f7ab494d…, the only file A changes.

**The owner's word on the stop (2026-12-02):** "go with option 1": amend the plan so that B also sorts the candidates once. The plan
was amended in its Scope, its first completion criterion and Increment B (its dependency, affected areas, a new step 4, a fifth break,
and the renumbered review step), and needs the owner's new approval before B begins. After A's review, B's dependency line also
says the estimate cannot decide alone. **The owner's word: "approve".** Approved by the `ask` route, digest
`cd03b4a3368d8ecd842f8d59696ae2db` shown to the owner first.

### Increment B

Done on 2026-12-02 in the worktree, at base `e5de9ca`, Python 3.15.0, numpy 2.5.4. Not yet committed: the commit is made in C.

**Step 1, the tests, written first.**
- `FitTogetherRepairReferenceTest`: the repair with `both_sides=True` gives the recorded links of A on all six fields; the repair
  gives the same links as with `both_sides=True` on `(provider, needer, band, given)` on 20 random cases (seeds 0 to 19).
- `FitTogetherRepairTest`: the same equality on the fixed grid, through `repair_fit_links` directly, with the themes of one book gone
  (left out of the input, as a removed book's are) and a book added.
- `FitTogetherRepairSidesTest`: with `_directional_candidates` wrapped to record the gathers of `fill`, on hand cases: the provider
  of a gone theme gathers as provider only; its needer as needer only; the ends of a dropped given link each on their own side; a
  theme whose link was displaced gathers on its side, and the theme that took the candidate, at either end, does not gather.
- `FitTogetherRepairRulesTest`: twenty providers that tie for one slot are taken in the order of their keys.
- The invariants: the existing random test of `FitTogetherRepairLinksTest` now runs the repair by side and checks them.
- On today's code the four sides tests then written failed on the sides gathered, and the reference tests on the unknown keyword.

**Step 2, the sides.** `repair_fit_links` records `lost_out` and `lost_in` for the links of removed or unusable themes and for the
links displaced in the gather of the new themes, leaving out the end that took the candidate; `drop_given_at_least` returns its
providers and its needers apart; `fill` takes the two sets. `touched` and its count are unchanged. The docstrings say so.

**Step 3, skipped.** A's profile put the cost in the sort and the loop. Themes gathering on both sides are 1,461 of 9,460 rows.

**Step 4, sorting once:** in `fill`, in the gather of the new themes and in `_give_incoming` (its own key kept). The order in `fill`
also rests, as before, on the gather returning its candidates in `(provider, needer)` order, which `np.unique` gives.

**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_weave engine.tests.test_crawlidle` in the worktree,
after the review's fixes: 341 tests, OK.

**Step 5, the breaks,** by a script outside the repository, each one line of `engine/kb/weave.py`, the cached bytecode deleted, run
with `-B` over the six repair test classes, the file put back after:
- every theme gathers as provider only; the sides swapped; the provider, or the needer, of a dropped given link not gathered; the
  provider, or the needer, of a link to a removed theme not gathered: each caught, by between 1 and 11 tests;
- the taker at the provider, or at the needer, gathers too: each caught by its own sides test only;
- ties in `fill` broken by the last key first: caught by the tie test only;
- `fill`'s closeness column, or the wording column of the gather of the new themes, taken out of line: caught by the reference;
- sorting by closeness alone, **as the plan names it, with a stable sort:** not a change. The candidates arrive in key order, so a
  stable sort on closeness gives the same order. Replaced by the break of the tie order above;
- sorting by closeness alone **with numpy's unstable sort: not caught.** It may reorder ties; with this numpy it kept the twenty tied
  providers in order, though it reorders ties of other arrays here. A test aimed at it would depend on numpy's internals. Accepted as
  a miss; the tie order is pinned by the break above.

**Step 6, the review.** The `reviewer` agent, 1 round. Recommendation: no blocking findings. It traced every place a link leaves
the weave and found each recorded on the right side, found the taker exemption sound for every shape of drop, and found each single
sort in the same order and alignment. Applied:
- the two sort breaks not caught were not recorded with a reason: recorded above;
- no test caught removing the exemption at the provider: a sides test added, and both exemptions broken;
- the grid test kept the gone themes in its input: they are now left out;
- step 3 was not said to be skipped: said above.
Not acted on: the spec text still says "both ends", which C step 5 changes.

**B is done and reviewed, held as a snapshot until C:** `engine/kb/weave.py`, sha256 09b6fcf1…, and `engine/tests/test_weave.py`,
sha256 38025dfa….

### Increment C

**Steps 1 and 2, measured on 2026-12-02,** with the crawl stopped by the stop file from 22:15:33Z (the crawl ended at 22:15:42Z)
to 22:20:29Z. B's code in the worktree (base `e5de9ca` with B's snapshot), Python 3.15.0, numpy 2.5.4, by scripts outside the
repository. The same full copy of the file of theme vectors (sha256 e4d5e507ba49ddd0…) and the same reduced build as A step 3.
- **Status 11.4 s; repair 78.3 s** (90.5 s in all under `/usr/bin/time -l`, peak footprint 5.85 GB, against 8.60 GB in A's timed
  run). The stop rule of step 3 is not met.
- The repair: 892 themes added, 11,267 links dropped, 20,606 added, 12,076 themes that lost a link, 169,489 links, 274 given, no
  theme without a provider.
- A full build from the same copy: 168,845 links, 281 given, 131.9 s, peak footprint 10.1 GB.
- **B's repair against today's** (the file the plan before repaired from the same start with today's code): 169,489 links against
  169,729. 154 links are only in B's (148 earned, 6 given), 394 only in today's (all earned, about evenly over the four bands); no
  pair differs in band or kind. Earned outgoing links: 265 themes have fewer, 24 more. Earned incoming: 294 fewer, 67 more. The
  links that differ lie near the median of closeness (median closeness 526 million for those only in today's, 530 million for those
  only in B's, against 683 million for all of today's links and a median cut of the weave near 500 million).
- **Each against the full build:** B's repair differs by 19,010 and 18,366 links, today's by 19,159 and 18,275 (229 pairs in a
  different band or kind in both). A repair departs from a build by about 11 percent either way; B's departs slightly less.
- This is the difference the plan named as a risk: with the cut of 300 candidates, a theme gathering on one side misses a pair
  that today's repair found from the other end. **The owner judges the count before C goes on.**
- **The owner's word on the count (2026-12-02): "Accept it".**

**Steps 4 and 5, the comment and the documents.** The comment on `WEAVE_RESERVE_S` in `engine/kb/crawlidle.py` gives the due
repairs of the first two kinds from the crawl log of 2026-12-02 and the fit-together status and repair of step 1; the value stays 45.
`docs/specs/weave.md`: the `[proposed]` bullet on the built weave says which side a theme gathers on in a repair, that the cut is
from both ends only in a build, and the repair's new cost; a `[measured]` sub-bullet holds this measurement and the owner's word. No
`[agreed]` text changed. `docs/specs/population.md` and `engine/README.md` give the new cost.

**Step 6, the review.** The `reviewer` agent, 1 round. Recommendation: no blocking findings. It checked that the texts describe
`repair_fit_links` rightly, that no `[agreed]` text changed, that no tracked text names an untracked path, and every figure against
this Result. All six of its findings were applied:
- the new evidence lacked the commit and Python's version: each now names the engine of `e5de9ca` with this plan's change, Python
  3.15.0 and numpy 2.5.4;
- "all near the floor" claimed more than a median shows: now "mostly";
- the 72 seconds were said to come from the 178-second repair: they come from A's timed run of 193 seconds, now said so;
- the comment gave 17,292 themes where the spec gives 16,400 for the same run: the comment now says 16,400 with 892 waiting;
- the README gave only the side gather as the cause of the old cost: it now names the five-fold sort too;
- the 78 seconds were set beside live windows: the texts now say they were measured with the crawl stopped, and that a loaded
  machine takes longer.

**Step 7, the replay (2026-12-02), on the owner's word "Yes".** The snapshots were copied into the main tree and committed through
the git helper: A as `744b020` (`engine/tests/test_weave.py`), B as `fb56cd6` (`engine/kb/weave.py`, `engine/tests/test_weave.py`),
and C as the commit that holds this Result (`engine/kb/crawlidle.py`, the two specs, `engine/README.md` and this plan). The three
engine files are byte for byte those of the worktree. **Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave
engine.tests.test_crawlidle engine.tests.test_crawlstatus` in the main tree, before C's commit: 678 tests, OK.

**Left for the owner:** the approval of the crawl in a terminal, which the new engine needs before the next run begins.
