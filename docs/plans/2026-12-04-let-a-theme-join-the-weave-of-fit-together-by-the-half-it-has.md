# Let a theme join the weave of fit together by the half it has

Status: Completed
Created: 2026-12-04
Candidate: none (a correction that follows from a finding: 1,558 themes are left out of the weave of fit together, most for want of one of its two directional texts, though a link needs only one of them at each end)
Specs: docs/specs/weave.md

## Goal

A link of the weave of *fit together* runs from a theme that provides to a theme of another book that needs, and its closeness is
provides(A)·needs(B) (`docs/specs/weave.md`, the bullet on the built weave). The provider's needs and the needer's provides play no part
in it. Yet a theme is in the weave only with a usable summary, provides and needs vector: a choice of the plan
`2026-12-02-link-what-one-theme-provides-to-what-another-needs` (its point 6), approved with that plan and not a decision of the owner.

Read on 2026-12-04, read only, from the file of theme vectors on the owner's machine (22,932 themes; the weave in place, generation 3):
1,558 themes are left out, every one for want of a text and none for a bad vector. 983 lack only the needs, 70 only the provides, and 505
both. The model that made the themes (`gemma4:12b`, prompt `v4`) left those parts empty; no later check removed them.

When the plan is done:

1. A theme with a usable summary and a usable provides vector is in the weave as a **provider**; one with a usable summary and a usable
   needs vector as a **needer**; one with both as both, as today. A theme with neither half, or with no usable summary, is left out.
2. The weave file records an absent half (below, "How a row records an absent half"), and a theme whose recorded halves match its
   texts reads as unchanged, so a one-half theme never reads as changed by itself.
3. The floor of strength (the median of provides·needs) is taken over the ordered pairs of a provider and a needer of different books;
   the bands are still taken over the summaries of every theme in the weave.
4. A provider-only theme takes outgoing slots only and a needer-only theme incoming slots only, in a build and in a repair; the floor on
   incoming links gives links only to needers, from providers only.
5. A repair links a new or changed theme by the half it has, and drops the links of a theme on a side it no longer has.
6. `theme-links status`, `show` and the build's counts count by halves, for fit together, with these meanings:
   - `halves`, a new object in the output of `build`, `repair` and `status`: `both`, `provider_only` and `needer_only`, three disjoint
     counts of the themes in the weave, whose sum is `themes_in_weave` (`themes_processed` in a build);
   - `left_out`: the themes with no usable summary or with neither usable half; `left_out_reasons` keeps its two keys, decided in this
     order so that each left-out theme has exactly one: `no_text` when the theme has no summary text or no text for either half, and
     otherwise `no_usable_vector` (it has a summary text and at least one half's text, but not a usable summary and a usable half, for
     example one half with a text and no usable vector and the other with no text); their sum is `left_out`;
   - `pairs`: the ordered pairs of a provider and a needer of different books (a theme of both halves counts on each side);
   - `no_provider`: the needers left with fewer than K incoming links; a provider-only theme is never counted in it;
   - `show` of a provider-only or needer-only theme says which half it has, and its message for a left-out theme says it has no usable
     summary or neither half.
   The other kinds' outputs do not change.
7. A walk of fit together can start from a needer (only a needer has a link to follow, as the walk follows a link from the needer to the
   provider) and can reach a provider; a provider-only theme that a question finds is counted as found with no link to follow, and the
   hint says so in those words.
8. The weave of fit together is built again on the owner's library, within a stop line, and the spec records the numbers before and
   after.

## How a row records an absent half

The weave's theme rows keep a hash for the summary, the provides and the needs, each `TEXT NOT NULL` and read only as 64 hex characters
(`engine/kb/weave.py`, `_read`). The plan's choice: in the file of fit together, a half's column holds the hash of its text when the
theme was linked by that half (a text and a usable vector), and the empty string when it was not (no text, or a text with no usable
vector). `_read` accepts the empty string for the provides or the needs of fit together, never for the summary, never for both in one
row, and never in another kind's file. For fit together, `_same_theme` compares each recorded value with the value the half would be
given now (its hash if it has a text and a usable vector, the empty string if not), so an unchanged one-half theme is the same theme, and
a theme whose half gains a usable vector, or loses one, reads as changed and is linked again by a repair; the other kinds compare as
today. `_check_rows_fit` refuses a link whose provider records an empty provides or whose needer records an empty needs. The format
number stays: every file written so far has three hashes and reads as before; a file with an empty column is read only by the engine of
this plan, which replaces the one before.

## Readings of the spec for the owner's approval

- The `[agreed]` rule that a theme with fewer than 2 earned incoming links is given links from the providers closest to its needs
  (`docs/specs/weave.md`, "Given links"; the reachability rule above it) is read as applying to a theme that needs: a provider-only
  theme has no needs to be close to, so it is given none, and it is reached only by the links that run to it from the side of the needer.
- The `[agreed]` floor of strength, "the median closeness of all pairs of themes of different books", is read as the median over the
  pairs that have a closeness of this kind: a provider and a needer of different books. With every theme of both halves this is the same
  set as today.

## Scope

- `engine/kb/weave.py`: the preparation of the themes for fit together (a separate step: `_prepare`'s result for the other three kinds
  does not change), `select_fit_together`, `_directional_candidates` (its rows and its columns limited to providers and needers),
  `_ordered_passes`, `_give_incoming`, `repair_fit_links`, `_build_fit` and the repair command code, the counts of `build`, the state
  that `status` reads and `judge`, `show` and its message, `_read`, `_same_theme`, `_check_rows_fit`.
- `engine/kb/walk.py`: the hint for a found theme with no link to follow, and anything a test shows is handled wrongly.
- `engine/tests/test_weave.py`, `engine/tests/test_walk.py`, including the existing tests and reference implementations that assume
  three vectors (`test_a_theme_missing_any_of_its_three_vectors_is_left_out_and_named`, `reference_fit`, `reference_given`,
  `no_earned_pair_that_fits_is_left_out`), changed on purpose and named in the Result.
- `docs/specs/weave.md`: the fit-together bullets that go stale ("The themes in the weave", "Bands and floor", "Given links", "The
  repair" and the status text), and a measured entry; `engine/README.md`: the paragraph on fit together.

## Non-goals

- The weaves of same mechanism, same problem and alike. The 342 themes with a problem but no method are left for a later look.
- Asking the model again for the empty parts of a theme: a separate step after this plan, starting with a sample the owner reads.
  Nothing is sent to the owner's server in this plan.
- The number of slots, the cut on the candidates, the number K and the cap of the given links, the bands' rule, the order of a walk.
- Any change to the themes or to the file of vectors.
- Bounding the candidates of the build (an item on the owner's list); if the stop line of Increment C is reached, that comes first.

## Assumptions and constraints

- No decision record governs which themes a weave holds; the accepted decision
  `2026-11-11-the-library-equips-a-research-agent-to-extrapolate` says the weave is meant to help the agent reach distant themes, which
  this widens.
- The fit-together build peaked at 10.13 GB with 17,292 themes on the owner's machine of 16 GB (`docs/specs/weave.md`, its measured
  entry), and the peak grows about as the themes do; with about 22,400 themes in the weave after this plan the peak may be about 13 GB.
  Increment C runs under a watchdog with a stop line.
- An edit under `engine/kb` voids the crawl approval, which hashes the engine on disk. Increments A and B are built in a worktree and
  each copied to the main tree only once it is verified and reviewed; the crawl makes no step from the commit of A until the owner
  approves it again in a Terminal, once, after B. Increment C runs after that approval or with the crawl stopped.
- In a worktree, which has no `engine/.venv`, the tests are run from the worktree's root with the main tree's interpreter by its absolute
  path; the tests take `kb` from the tree they run in.

## Completion criteria

1. Each point of the Goal holds.
2. Tests fail on the current code and pass after the change for points 1 to 7: one-half themes in a build and in a repair, linked on the
   side they can take and never on the other; the median over provider and needer pairs; a theme with neither half or no summary left
   out; an unchanged one-half theme read as unchanged by `status`; a theme that lost a half losing its links on that side in a repair;
   the counts of Goal 6, each field asserted with its value on a fixture of all three roles and a left-out theme of each reason, including one with a half's text whose vector is not usable and no text for the other half;
   `show` of a one-half theme; a walk that starts from a needer-only theme and reaches a provider-only one.
3. With every theme of both halves, a build and a repair give the same links, counts and file as today (a test on a fixture), and the
   other three kinds give the same results as today (their existing tests, unchanged).
4. Deliberate breaks are caught: a provider-only theme given an incoming link; a needer-only theme given an outgoing link; the median
   over every pair; a theme with neither half put in the weave; an empty hash accepted for the summary; an unchanged one-half theme
   read as changed; a half that gains a usable vector read as unchanged; a file with a link from a provider whose provides is empty
   read without refusal.
5. The rebuild on the owner's library leaves out about 505 themes of fit together instead of 1,558, give or take the themes that changed
   since, and reports no repair due and no full build needed.

## Increments

### Increment A — The build by halves and the row that records them

**Outcome:** `theme-links build --kind fit-together` puts a theme with one half in the weave, links it on the side it can take, records
its absent half, and reads its own file back.
**Dependencies:** none.
**Affected areas:** `engine/kb/weave.py`, `engine/tests/test_weave.py`, `docs/specs/weave.md`, `engine/README.md`.
**Steps:**
1. In a worktree, write the tests of completion criteria 2 and 3 for a build, the file and `_same_theme`, and see them fail.
2. Prepare the themes of fit together by halves, apart from `_prepare`; take the median over provider and needer pairs; limit the rows and
   the columns of the candidates; give incoming links only to needers; record an absent half as above; make `_read`, `_same_theme`,
   `_check_rows_fit` and the counts of `build` follow. Change the existing tests that assume three vectors on purpose. Make the tests pass.
3. Break the change as completion criterion 4 says for the build and the file, and see a test catch each break.
4. Update the stale fit-together bullets of the spec and the paragraph of the engine README.
5. After the review, copy the changed files to the main tree, verify there again, and commit.
**Verification:** from the worktree's root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest
engine.tests.test_weave`; in the main tree, `engine/.venv/bin/python -B -m unittest engine.tests.test_weave`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has#A`.

### Increment B — Repair, status, show and the walk

**Outcome:** a repair links a theme with one half and drops links on a side a theme lost; `status`, `judge` and `show` count and show
by halves; a walk starts from a needer and reaches a provider, and says why a provider-only theme cannot start.
**Dependencies:** Increment A.
**Affected areas:** `engine/kb/weave.py`, `engine/kb/walk.py`, `engine/tests/test_weave.py`, `engine/tests/test_walk.py`,
`docs/specs/weave.md`.
**Steps:**
1. In the worktree, write the tests of completion criteria 2 and 3 for the repair, `status`, `judge`, `show` and the walk, and see them
   fail where the code does not handle them.
2. Make them pass: `repair_fit_links` and its command code by halves, including a theme that lost a half; the state of `status` and
   `judge`; `show` and its message; the walk's hint.
3. Break the repair as completion criterion 4 says, and see a test catch it.
4. After the review, copy to the main tree, verify there again, and commit.
**Verification:** from the worktree's root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest
engine.tests.test_weave engine.tests.test_walk`; in the main tree, `engine/.venv/bin/python -B -m unittest engine.tests.test_weave
engine.tests.test_walk`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has#B`.

### Increment C — Build it again on the owner's library and measure

**Outcome:** the weave of fit together on the owner's library holds the themes with one half, and the spec records what changed.
**Dependencies:** Increment B; the owner's approval of the crawl again, or the crawl stopped; the owner's word to run the build.
**Affected areas:** `docs/specs/weave.md` (a measured entry).
**Steps:**
1. Read `theme-links status --kind fit-together`, read only, and note the numbers before.
2. On the owner's word, run the full build of fit together under a watchdog, a scratch script fixed and hashed before it runs, that
   ends the build if its physical footprint (as `footprint` reports it, in decimal gigabytes: 12,000,000,000 bytes) passes **12 GB**
   or it runs past **30 minutes**, and under `/usr/bin/time -l` for the peak. It reads
   the file of theme vectors and sends nothing out; it writes only the weave of fit together, the generation before kept. If the
   watchdog ends it, stop and report: the weave in place is unchanged, and bounding the candidates comes first.
3. Read `status` again and record its `halves` and `left_out`; read 10 links that touch a theme with one half, 5 that start at a
   provider-only theme and 5 that end at a needer-only theme (fewer of one kind only if fewer exist), and note whether each reads as a fit.
4. Record a measured entry with its provenance (the command, the versions, the commit, the numbers and the conclusion).
**Verification:** `theme-links status --kind fit-together` reports the new generation with no repair due and no full build needed;
`wb run code-work check`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has#C`.

## Verification for the plan as a whole

Increment B reruns the weave tests of A, since it changes the same file. Each increment is reviewed by the `reviewer` agent, and its
result and review record are written here; each is committed only on the owner's word, through `wb run safe-git commit` with the full
head it expects, exactly its Affected areas and this plan, and its `Plan:` trailer.

## Risks and sensitive actions

- **The crawl approval** is voided by Increment A until the owner approves the crawl again in a Terminal, after Increment B; the crawl
  makes no step in between.
- **The build writes the owner's index** (a new generation of the weave file, the old one kept as the file before); it runs only on the
  owner's word, under the weave's lock and the watchdog.
- **Memory:** the build may come near the machine's memory (Assumptions); the stop line ends it first.
- **Links that end at a theme with one half may read worse** than the others, as the model may have left a half empty because the
  theme is thin; Increment C reads a sample and records it.
- **No new input reaches a privileged use:** the change chooses which themes of a local file are linked, and `_read` accepts an empty
  hash only where the plan says.

## Review record

### The plan, review by the `reviewer` agent (read only; 2026-12-04), 2 rounds of 3, 2 exchanges

- **Round 1, blocking finding (F1): a missing half had no way into a theme row** (the hash columns are read only as 64 hex characters),
  and `status` would have read every one-half theme as changed, keeping a repair always due. Applied: the section "How a row records an
  absent half". Ten not blocking, all applied: the repair drops links on a side a theme lost (Goal 5); the counts that assume three
  vectors (Goal 6); the walk's start and hint (Goal 7); `show` and `judge`; the two readings of `[agreed]` texts stated for the owner;
  the stale spec bullets named; the existing tests and reference implementations changed on purpose; `_prepare` kept for the other
  kinds; a watchdog and a stop line for the build; the encoding settled in Increment A.
- **Round 2, no blocking finding.** Three not blocking, applied: a half is recorded by its hash only when the theme was linked by it,
  so a half that gains or loses a usable vector reads as changed; the stop line in decimal gigabytes of the physical footprint;
  `_check_rows_fit` refuses a link on a side the file records as empty, with a break for each.

### The plan, review by Codex through the review engine (`wb run review-engine`; 2026-12-04), 3 rounds of 3

- **Round 1** (`gpt-5.6-terra`): R1-F1 (major), the counts by halves were not defined as fields; applied: Goal 6 names each field and
  its meaning, and the tests assert them. R1-F2 (minor), the sample of Increment C missed links from provider-only themes; applied.
- **Round 2** (`gpt-5.6-terra`): R2-F1 (major), the two left-out reasons did not classify a mixed case; applied: an order of the two
  reasons and a fixture of the mixed case.
- **Round 3** (`gpt-6.1-sol`): no meaningful findings; converged.
- The location class of the bridge's server was reported as `unknown`.

### Increment A, review by the `reviewer` agent (read only; 2026-12-04), 2 rounds of 3, 2 exchanges of 6

- **Round 1, no blocking finding.** Six not blocking:
  - F1, applied: `_same_theme` asked whether a half has a usable vector only for a half recorded empty, so a half recorded by its hash
    that lost its vector read as unchanged. It now compares each half with the value it would be recorded as now, as the plan says;
    without the probe, a half counts as usable exactly when the weave recorded it by its hash. A test and a ninth break were added.
  - F2, applied: the spec stated as current a rule that `status` does not apply until Increment B; it now says so.
  - F3, deferred to Increment B, where the plan puts it: until B, `judge`, `status` and the repair take a theme whole, so a manual
    repair of fit together on a file this increment built drops the one-half themes with their links. The crawl stays paused until
    the owner approves it again after B.
  - F4, applied: the build test asserts `pairs` against a count from the fixture, and the given links and `no_provider` against
    `reference_given`.
  - F5, applied: `_build_fit` no longer takes the three-field reasons it ignored.
  - F6, applied: a stale comment on what the fit-together code shares.
- **Round 2, no finding.** The six are resolved or covered; converged.

### Increment B, review by the `reviewer` agent (read only; 2026-12-04), 3 rounds of 3, 3 exchanges of 6

- **Round 1, no blocking finding.** Six not blocking:
  - F1, applied: with every vector the repair read a half that lost its vector under an unchanged text as changed, so `status` and
    the repair could disagree on whether a full build is needed. Now all of them ask the same probe; the repair finds such a theme
    apart, counts it in `themes_lost_vectors` and links it again by its halves.
  - F2, applied by recording it here (the Result): the plan's rule that a half that loses its vector reads as changed is narrowed.
  - F3, applied: the walk counted a theme recorded as only providing that now waits as provider-only; waiting is checked first.
  - F4, applied: a provider-only theme given with `--from` now has the hint `from_provider_only`.
  - F5, deferred to the owner's list: the engine README and the walk-from-themes skill, outside this increment's Affected areas.
  - F6, applied: the helper no caller used removed, the docstring of `show` corrected, two sets built once in the repair.
- **Round 2, no blocking finding.** Three not blocking, applied: N1, themes linked again for a lost half count toward the share
  of a full build and a repair over it refuses before writing; N2, the `--from` hint leaves out a theme that waits; N3, the spec
  names the function of the current code.
- **Round 3, no finding.** Converged. The reviewer asked that the trade-off of N1 be shown to the owner with F2 (the Result).

## Deferred work

- The 342 themes with a problem and no method in the weave of same problem.
- Asking the model again for the empty parts, starting with a sample the owner reads.

## Result

Increment A (2026-12-04), built in a worktree and copied to the main checkout:

- **Changed:** `engine/kb/weave.py` (`_unit`, `_prepare_fit`, `_fit_pairs`, `_roles`, `_fit_theme_row`, `_fit_halves`, `_fit_reasons`
  new; `_ordered_passes`, `_directional_candidates`, `_give_incoming`, `select_fit_together`, `build`, `_build_fit`, `_read`,
  `_check_rows_fit` and `_same_theme` by halves), `engine/tests/test_weave.py`, `docs/specs/weave.md` (the fit-together bullets on
  bands and floor, the themes in the weave and given links), `engine/README.md` (the paragraph on the weave of fit together).
- **Tests first:** the new tests, run against the weave module as committed: 37 tests, 33 failures and 4 errors. The test that any
  missing vector left a theme out was replaced on purpose; `reference_fit` and `reference_given` take a missing half; the golden
  test of fit together keeps its hash, with the new `halves` count asserted as all `both` before the hash.
- **Breaks:** nine, each caught by the new tests: a provider-only theme given an incoming link; a needer-only theme given an
  outgoing link; the median over every pair; a theme with neither half in the weave; an empty hash accepted for the summary; an
  unchanged one-half theme read as changed; a half that gains a usable vector read as unchanged; a half that loses one read as
  unchanged; a file with a link on a side it records as empty read without refusal.
- **Verification as run** (Python 3.15.0, numpy 2.5.4, on f328f0b with the change): in the worktree, `engine.tests.test_weave` ran
  288 tests, OK; in the main checkout, `engine/.venv/bin/python -B -m unittest engine.tests.test_weave` ran 288 tests, OK;
  `git diff --check` printed nothing in both.
- **Not run:** any test outside `engine.tests.test_weave`; nothing on the owner's library (Increment C).
- **Not done here:** repair, status, show and the walk by halves (Increment B); until B, a manual repair of fit together would drop
  one-half themes.
- **Review:** the `reviewer` agent, 2 rounds, no blocking finding (the review record).

Increment B (2026-12-04), built in the worktree and copied to the main checkout:

- **Changed:** `engine/kb/weave.py` (`_in_fit`, `_recorded_halves`, `_usable_fields` new, `_has_usable_vectors` removed; `judge`,
  `repair_fit_links`, `repair` and `show` by halves; the docstrings of `status` and `show`), `engine/kb/walk.py` (`starting_themes`
  counts `skipped_provider_only`; the notes and hints `found_provider_only` and `from_provider_only`), `engine/tests/test_weave.py`,
  `engine/tests/test_walk.py`, `docs/specs/weave.md` (the fit-together bullets on the themes in the weave, `show`, the walk, which is
  new, and the repair).
- **Changed on purpose in the tests:** `no_needer_left_with_an_available_provider` and `no_earned_pair_that_fits_is_left_out` take a
  missing half; the golden test of fit together asserts the repair's new `halves` count as all `both` and keeps its hash, so a
  repair with every theme of both halves gives the same file as before.
- **A reading the owner should see (F2 and N1 of the review).** The plan says a half that loses its usable vector reads as changed.
  Looking up every half in `status`, `show` and the walk would add about 3 to 11 seconds to each call on the owner's library
  (measured read only; the spec gives the provenance), so they take a half recorded by its hash as usable while its text is the
  same, and only a repair, which reads every vector, finds a half that lost its vector, counts it in `themes_lost_vectors` as the
  other kinds do and links the theme again by its halves. A half that gains a usable vector is still seen by `status`. The
  consequences: `status` does not show a lost half, and a lost half alone makes no repair due; and when lost halves with the changed
  and gone themes pass 5 percent, the repair refuses and asks for a full build while `status` says only that a repair is due, so the
  idle window would log the refusal each time until the owner builds.
- **Tests first:** the new tests run against Increment A's `weave.py` and `walk.py`: 17 tests, 25 errors (subtests counted); two new
  tests pass on A's code (the walk from a needer-only theme to a provider-only one, and a kept link whose end is no longer of its
  side, since A's repair left such a theme out whole).
- **Breaks:** fourteen, each caught: a repair taking only themes of both halves; a provider-only theme given an incoming link in a
  repair; the floor of a repair giving links to a provider-only theme; a kept link whose end is no longer of its side kept; a repair
  not seeing a lost half; a repair reading a lost half as a change; `status` not seeing a half that gained a usable vector; a
  repaired row recording every half; `show` naming a one-half theme as of both; lost halves not counted toward the share; the walk
  not counting a provider-only theme; the walk counting a waiting theme as provider-only; a waiting theme given with `--from` told
  it only provides; a provider-only theme given with `--from` with no hint. Increment A's nine breaks, rerun, are each still caught.
- **Verification as run** (Python 3.15.0, numpy 2.5.4, on 9312313 with the change): in the worktree,
  `engine.tests.test_weave engine.tests.test_walk` ran 502 tests, OK; in the main checkout,
  `engine/.venv/bin/python -B -m unittest engine.tests.test_weave engine.tests.test_walk` ran 502 tests, OK; `git diff --check`
  printed nothing in both.
- **Not run:** any test outside those two modules; nothing on the owner's library but the read-only timings (Increment C).
- **Deferred:** the engine README and the walk-from-themes skill, and the theme-walk spec, for the new counts and hints (the owner's
  list).
- **Next:** the crawl stays paused until the owner approves it again in a Terminal; Increment C runs on the owner's word.
- **Review:** the `reviewer` agent, 3 rounds, no blocking finding (the review record).

Increment C (2026-12-04), stopped by its stop line:

- **Before** (`theme-links status --kind fit-together`, read only, at 7ed4b21): generation 3, 22,932 themes in the file of vectors,
  21,098 in the weave (all of both halves), 1,329 waiting (new: the themes with one half), 505 left out, a repair due.
- **The build**, on the owner's word, with the crawl paused for it (`crawl.stop`, the owner's choice, removed after): the full build
  of fit together under a watchdog (a scratch script, SHA-256 `10b9605d72c87efb5b12c330c47689181df9f22751f49aa95eb3557e81835d67`)
  that sampled `footprint` every 5 seconds, under `/usr/bin/time -l`, at 7ed4b21 with Python 3.15.0, numpy 2.5.4, macOS 26.7.1.
  The footprint rose to 9.6 GB at 146 s, fell to about 6.8 GB, then rose to 10.7 GiB at 167 s and 12 GiB at 172 s (as `footprint`
  rounds it, at least 12.35 billion bytes), past the stop line of 12,000,000,000 bytes, and the watchdog ended the build at 177 s.
- **Nothing written:** the weave in place is generation 3 as before, no build folder is left, and `status` reads as before.
- **As the plan says, the increment stops here:** bounding the candidates of the build comes first (plan
  `2026-12-04-hold-the-candidates-of-fit-together-in-less-memory`). The crawl
  runs again; its idle window may repair the weave of fit together, which is due, by halves (Increment B).

Increment C, run again (2026-12-04), after the plan `2026-12-04-hold-the-candidates-of-fit-together-in-less-memory`:

- **Before** (`status`, read only): generation 4 (the idle window had repaired the weave by halves), 22,427 themes in the weave, 0
  waiting, 505 left out; halves 21,374 both, 983 provider only, 70 needer only.
- **The build**, on the owner's word, with the crawl paused for it (`crawl.stop`, removed after), under the same watchdog (SHA-256
  `10b9605d72c87efb5b12c330c47689181df9f22751f49aa95eb3557e81835d67`) and `/usr/bin/time -l`, at `8e1d813`: 176.8 seconds, peak footprint
  **6.40 GB**, below the stop line. Generation 5: 212,985 links, 263 given, no needer left under K without a provider.
- **After** (`status`): generation 5, no repair due, no full build needed, nothing waiting; halves and left out as before. No build
  folder is left.
- **Step 3**, ten links that touch a theme with one half (5 from a provider-only theme, 5 to a needer-only theme, seed 20261204), read
  by the agent: none reads as a fit; most share a word, not a need, and three of the five provider-only themes are bibliographies or
  a biography. The owner then had the ten, shown in full, read by a model of another vendor (not named), which accepted none of
  them as a demonstrated fit and kept three only as comparisons or analogies; its answer is recorded in the spec's measured entry.
- **Step 4:** the measured entry in `docs/specs/weave.md`.
- **Changed:** `docs/specs/weave.md` (the measured entry) and this Result.
- **Verification:** `theme-links status --kind fit-together` as above (generation 5, halves 21,374, 983 and 70, 505 left out, nothing
  due); `wb run code-work check`: 102 plans, no problems; `git diff --check`: clean.
- **Not run:** a count of the provider-only themes that are lists of sources or
  biographies (deferred).
- **Review:** the `reviewer` agent, 1 round, no blocking finding. Applied: the verification results written out; the Changed, Not run
  and Review lines; the scripts of the reading cited by hash; an unsupported clause on fewer candidates dropped; the claim on the
  themes that only provide narrowed to what was counted.
