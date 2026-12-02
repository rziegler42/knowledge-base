# Make the repair of the weave of fit together cheaper

Status: Proposed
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

1. `repair_fit_links` gathers a theme again only on the side or sides where it lost a link. Every existing test of the fit-together
   repair passes unchanged, and the new tests of the tie rule, the repeated pass and the side-specific gather pass.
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
**Dependencies:** A, and A's stop rule not met.
**Affected areas:** `engine/kb/weave.py` (`repair_fit_links`, and `_directional_candidates` only if step 3 needs it), and
`engine/tests/test_weave.py`, in the worktree.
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
4. Deliberate breaks:
   - gather every theme on the provider side only;
   - swap the two sides;
   - leave out the side of the given links that `drop_given_at_least` drops;
   - leave out the side of the links of removed themes.
   Each must be caught by a test, or the miss is recorded with a reason.
5. The `reviewer` agent on the change.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_weave engine.tests.test_crawlidle` in the worktree.
`test_crawlidle` is included because the idle window calls `repair`. Then the breaks of step 4.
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

Empty until work starts.
