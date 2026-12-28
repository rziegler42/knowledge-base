# Let a theme with no method join the weave of same problem

Status: Completed
Created: 2026-12-28
Candidate: none (a correction that follows from a finding: 757 themes with a usable problem are left out of the weave of same problem only because they have no method, whose closeness decides no link)
Specs: docs/specs/weave.md, docs/specs/theme-walk.md

## Goal

A link of the weave of *same problem* is decided by the closeness of the two themes' problem vectors, with the bands cut by their
summaries. Each link also carries the closeness of their method vectors, which "decides nothing" (`docs/specs/weave.md`, the bullet on
the built weave of same problem). Yet a theme is in the weave only with a usable summary, problem **and** method vector: a choice of the
plan `2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs`, approved with that plan and not a decision of the
owner. The plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has` left these themes "for a later look" (342 then).

Read on 2026-12-28, read only, from the file of theme vectors on the owner's machine (46,082 themes; the weave of same problem in place,
generation 20, 42,879 themes): 3,203 themes are left out of same problem. 2,446 of them have no problem text, and **757 have a summary
and a problem but no method text**. The same day an agent of another project walked the weave and reported the 3,203 as a part of the
library the walks could not see, though the walk gave no warning; nothing in its output said why they were left out.

When the plan is done:

1. A theme with a usable summary and a usable problem vector is in the weave of same problem, with or without a usable method vector. A
   theme with no usable summary or no usable problem is left out, as today.
2. A link whose two themes both have a usable method vector carries its method closeness, as today; a link with an end that has none
   carries no method closeness (`null`), and nothing else about the link changes: its closeness, band, floor and slots are those of today.
3. The weave file records a method that was not used (below, "How a row records an absent method"), and a theme whose recorded method
   matches its texts reads as unchanged, so a theme with no method never reads as changed by itself.
4. A repair links a new or changed theme with no method. A theme recorded with no method that now has a method text with a usable
   vector reads as changed (`status`, `show`, the walk and the repair agree). A theme recorded with a method whose text is unchanged but
   whose vector no longer counts is not seen by `status` (a part recorded by its hash is taken as usable while its text is the same, the
   rule the fit-together plan settled on for a half); the repair finds it apart, drops its links, links it again by its problem with no
   method, and counts it toward the share of a full build, as the fit-together repair does for a lost half (`lost_half`).
5. `theme-links show --kind same-problem` and the walk of same problem show a missing method closeness as `null` and the theme's method
   as absent; the walk's `why` gives the problems and, where a theme has one, its method.
6. Wherever a weave's `left_out` is reported to a reader (`theme-links status`, `show` and the walk's header), a short fixed note beside
   it, in a field of its own named `left_out_note`, says what the number means for that kind: these themes have no text, or no usable
   vector, for a part the kind links by; no repair or build of the weave can link them; they may be in the other weaves, and their books
   are still found by the other searches. The number itself does not change, and a left-out count is still not a warning. `status`
   prints `judge`'s own dict, so the note is put there and in `standing`, which `show` and the walk use; in `show` it does not take the
   name `note`, which is the warning.
7. The `walk-from-themes` skill of the `kb` package says that a step of same problem may have no `method_closeness`, and what the note of
   point 6 means for the agent.
8. The themes that wait on the owner's library are linked by a repair, and the spec records the numbers before (those of this Goal) and
   after.

## How a row records an absent method

The weave's theme rows keep a hash for the problem, the summary and the method, each `TEXT NOT NULL`, and `_read` accepts only 64 hex
characters (`engine/kb/weave.py`). The plan's choice, the same as the one the fit-together plan made for a half: in the file of same
problem, the method column holds the hash of its text when the theme was linked with a usable method vector, and the empty string when
it was not (no text, or a text with no usable vector). A build and a repair write the column from the vectors used, not from the text's
hash alone (today both write `by_theme[k]["hashes"][h]`, which would raise for a theme with no method text and would record a method
with no usable vector). `_read` accepts the empty string for the method of same problem only, never for the problem or the summary,
and never in another kind's file. `_same_theme` compares the recorded method with the value it would be given now, asked the way
`judge` already asks it for the halves of fit together: a method recorded by its hash is taken as usable while its text is the same,
and a method recorded empty is looked up. A lost vector under an unchanged text is the repair's to find (Goal 4).

The link column `method_closeness` is `INTEGER NOT NULL` today (`_schema`). It becomes nullable in a file of same problem, and only
there; `check_rows` refuses a `null` on a link whose two ends both record a method, and refuses a number on a link with an end that
records none. `_check_shape` compares the column names only, so a file written before this plan, with the column `NOT NULL`, reads as
before; the next file written, by the first repair after Increment B, has the nullable column. The format number stays, so an engine
from before this plan refuses such a file once it holds a `null` (Risks).

## Readings of the spec for the owner's approval

- "A link is kept or dropped for nothing but the problem closeness" (the method closeness "decides nothing") is read as covering its
  absence too: a link to a theme with no method is kept on the same terms as any other.
- The note of Goal 6 is a fixed sentence for each kind, not a count by reason: the reasons are already in `build`'s
  `left_out_reasons`, and the reader needs what the number means, not how it splits.

## Scope

- `engine/kb/weave.py`: `_prepare` (an optional third vector), `select`, `select_same_problem`, `_candidates`, `repair_links` (a link
  with no third closeness), `_schema`, `check_rows`, `_read`, `_same_theme`, `judge` (its usable rule and the note in its status), the
  counts and the theme rows of `build` for same problem, the function `repair` (its filter of the keys, a lost method found apart as
  `lost_half` is for fit together, and its theme rows), `show` (its test of a left-out theme and its message, the method closeness of a
  link, which may be `null`, and `ABOUT_PROBLEM`), and `standing` (the note of Goal 6).
- `engine/kb/walk.py`: a step of same problem with no method closeness, the `why` of such a link, and the note in the header.
- `engine/tests/test_weave.py`, `engine/tests/test_walk.py`, including the existing tests that assume a theme of same problem has
  three vectors, changed on purpose and named in the Result.
- `docs/specs/weave.md` (the same-problem bullet, the bullet on the repair that says a theme which no longer has a method vector that
  counts is dropped with its links, the status text, and a measured entry), `docs/specs/theme-walk.md` (the header's `left_out`; "One
  lead", where a step of same problem shows `method_closeness` and `why` gives the methods of both; and the acceptance criterion that
  says a step of same problem shows the closeness of the methods: each says that a theme with no method gives a `null` closeness and an
  absent method text),
  `engine/README.md` (the paragraph on the weave of same problem).
- `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `package/kb/module.json` (the package version, 0.1.15 to 0.1.16) and
  `engine/tests/test_package.py` (which asserts the version and reads the skill's text).

## Non-goals

- The weaves of same mechanism, fit together and alike: their links and counts do not change; only the note of Goal 6 is added to what
  they report.
- The 2,446 themes with no problem text, and asking the model again for the empty parts of a theme.
- A full build of any weave. A full build of same problem took 7 GB at 16,134 themes (`docs/specs/weave.md`, its measured entry), and
  the weave now holds about 43,000; bounding the candidates of a build is an item of its own.
- The floor, the bands, the slots, the cut on the candidates and the order of a walk.
- Any change to the themes or to the file of vectors.

## Assumptions and constraints

- **The plan changes what the weave spec says about direction** (which themes the weave of same problem holds), the
  `change-direction` checkpoint. On 2026-12-28 the owner was shown the change (let a theme with a problem and no method in, with its
  method closeness shown as absent) and asked for this plan; the owner's approval of the plan is the owner's word on that change, and
  no increment edits the spec before it.
- No decision record governs which themes a weave holds; the accepted decision
  `2026-11-11-the-library-equips-a-research-agent-to-extrapolate` says the weave is meant to help the agent reach distant themes, which
  this widens.
- The 757 themes come into the weave as new themes that wait, so a repair links them with the edges and the median the weave already has;
  new themes do not count toward the share of a full build. 757 is about 1.8 percent of the weave, under the 5 percent share, but a
  repair is also due when the oldest waiting book was added 30 days ago or more, which is likely for these books. **The plan's choice:
  the crawl's idle window, which repairs a weave whenever it is due, makes the repair**, as it repairs the weaves every day; if it has
  not by Increment D (the age rule did not fire), the owner's word runs it with `--now`. Until it runs, `show` and the walk of same
  problem may warn that the weave is behind. A repair of 725 themes of same problem took 2.4 minutes on 2026-12-28.
- An edit under `engine/kb` voids the crawl approval, which hashes the engine on disk. Increments A and B are built in a worktree and
  each copied to the main tree only once it is verified and reviewed, with no crawl run in progress; the crawl makes no step from the
  commit of A until the owner approves it again in a Terminal, once, after B. Increment C touches only the package, not `engine/kb`.
- The package reaches other projects only when the owner approves the new version and upgrades them in a Terminal.
- In a worktree, which has no `engine/.venv`, the tests are run from the worktree's root with the main tree's interpreter by its absolute
  path; the tests take `kb` from the tree they run in.

## Completion criteria

1. Each point of the Goal holds.
2. Tests fail on the current code and pass after the change: a theme of same problem with no method in a build and in a repair, linked
   by its problem; its links carrying `null` and the others their number; a theme with no problem or no summary left out; an unchanged
   theme with no method read as unchanged by `status`; a theme recorded with no method whose method gains a usable vector read as
   changed; a theme whose method vector no longer counts under an unchanged text found by the repair, its links dropped, linked again
   with no method closeness, and counted toward the share of a full build; `show` of a theme with no method and of a link to one; a walk of same problem whose route passes a theme with no
   method; the note of Goal 6 in `status`, `show` and the walk for each kind.
3. With every theme of same problem having a method, a build and a repair give the same links, counts, theme rows and meta as today (a
   test on a fixture; the schema differs only in the nullable column), and the other three kinds give the same links and counts as today (their existing tests, unchanged but for the added note).
4. Deliberate breaks are caught: a theme with no problem put in the weave; an empty hash accepted for the problem or the summary, or for
   the method in another kind's file; a `null` method closeness on a link of two themes that record a method; a number on a link to a
   theme that records none; an unchanged theme with no method read as changed; a method that gains a usable vector read as unchanged;
   a lost method vector left unfound by the repair, or its links kept with their old method closeness.
5. The repair on the owner's library leaves about 2,446 themes out of same problem instead of 3,203, give or take the themes that changed
   since, and reports no repair due and no full build needed.

## Increments

### Increment A — The build and the file take a theme with no method

**Outcome:** `theme-links build --kind same-problem`, and `select_same_problem` under it, put a theme with no method in the weave, link
it by its problem, record its absent method and a `null` method closeness, and read their own file back.
**Dependencies:** none.
**Affected areas:** `engine/kb/weave.py`, `engine/tests/test_weave.py`, `docs/specs/weave.md`, `engine/README.md`.
**Steps:**
1. In a worktree, write the tests of completion criteria 2 and 3 for a build, the file, `check_rows` and `_same_theme`, and see them fail.
2. Make the third vector of `_prepare` optional per theme for same problem; carry `null` from `_candidates` where an end has none; record
   an absent method as above; make `_schema`, `check_rows`, `_read`, `_same_theme`, and the counts and theme rows of `build` follow. Change the existing
   tests that assume three vectors on purpose. Make the tests pass.
3. Break the change as completion criterion 4 says for the build and the file, and see a test catch each break.
4. Update the same-problem bullet of the spec and the paragraph of the engine README.
5. After the review, copy the changed files to the main tree with no crawl run in progress, verify there again, and commit.
**Verification:** from the worktree's root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest
engine.tests.test_weave`; in the main tree, `engine/.venv/bin/python -B -m unittest engine.tests.test_weave`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem#A`.

### Increment B — Repair, status, show, the walk and the note on left-out themes

**Outcome:** a repair links a theme with no method and links again a theme whose method gained or lost a usable vector; `status`, `show`
and the walk show a missing method closeness as `null` and carry the note of Goal 6 beside `left_out` for every kind.
**Dependencies:** Increment A.
**Affected areas:** `engine/kb/weave.py`, `engine/kb/walk.py`, `engine/tests/test_weave.py`, `engine/tests/test_walk.py`,
`docs/specs/weave.md`, `docs/specs/theme-walk.md`.
**Steps:**
1. In the worktree, write the tests of completion criteria 2 and 3 for the repair, `judge`, `status`, `show` and the walk, and see them
   fail where the code does not handle them.
2. Make them pass: `repair_links` with an absent third closeness; the function `repair` (its keys, a lost method found apart, its theme
   rows); the usable rule of `judge` for same problem and the note in its status; `show` (its left-out test and message, a `null` method
   closeness) and `ABOUT_PROBLEM`; the walk's step, `why` and header; the note in `standing`, one fixed sentence for each kind.
3. Break the repair as completion criterion 4 says, and see a test catch it.
4. Update the bullet on the repair and the status text of the weave spec, and in the theme-walk spec the header, "One lead" (a step's
   `method_closeness` and `why`) and the acceptance criterion on a step of same problem, each saying that a theme with no method gives a
   `null` closeness and an absent method text.
5. After the review, copy to the main tree with no crawl run in progress, verify there again, and commit. The owner then approves the
   crawl again in a Terminal; from then on its idle window repairs the weave of same problem when it is due.
**Verification:** from the worktree's root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest
engine.tests.test_weave engine.tests.test_walk`; in the main tree, `engine/.venv/bin/python -B -m unittest engine.tests.test_weave
engine.tests.test_walk`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem#B`.

### Increment C — The walk skill says what a missing method closeness and the note mean

**Outcome:** an agent that walks the weave of same problem knows that a step may have no `method_closeness`, and reads the note beside
`left_out` as what it is, not as a fault to report.
**Dependencies:** Increment B.
**Affected areas:** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `package/kb/module.json`,
`engine/tests/test_package.py`.
**Steps:**
1. In the skill's paragraph on the header's `weave`, say what the note means, naming only what the agent can run through the helper; in
   "How to read a route of each kind", say that a step of same problem with no `method_closeness` joins a theme that has no method, so
   nothing is known of how the methods differ.
2. Raise the package version to 0.1.16, and the version the package test asserts with it.
3. Run the package's tests.
**Verification:** `engine/.venv/bin/python -B -m unittest engine.tests.test_package`; `wb run code-work check`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem#C`.

### Increment D — See the weave repaired on the owner's library and measure

**Outcome:** the weave of same problem on the owner's library holds the themes with no method, and the spec records what changed.
**Dependencies:** Increment B; the owner's approval of the crawl again.
**Affected areas:** `docs/specs/weave.md` (a measured entry).
**Steps:**
1. Read the crawl's log for a `weave-same-problem` step after B's commit, and `theme-links status --kind same-problem`, read only. If the
   idle window has repaired the weave, take its numbers from the log line and the status.
2. If it has not, and nothing is due, then on the owner's word, with the crawl stopped (the stop file, and no run in progress), run
   `engine/.venv/bin/python -m kb theme-links repair --kind same-problem --now` under `/usr/bin/time -l` for the time and the peak. It
   reads the file of theme vectors and sends nothing out; it writes only the weave of same problem, the generation before kept. If it
   refuses for a full build, stop and report: a full build is out of this plan.
3. Record `left_out` and the themes in the weave; read 10 links that touch a theme with no method, and note whether each reads as the
   same problem.
4. Record a measured entry with its provenance (the command, the versions, the commit, the numbers and the conclusion).
**Verification:** `theme-links status --kind same-problem` reports the new generation with no repair due and no full build needed;
`wb run code-work check`; `git diff --check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem#D`.

## Verification for the plan as a whole

Increment B reruns the weave tests of A, since it changes the same file; C changes the package and its test, and runs that test; D
changes no code, so the tests of B and C stand. Each
increment is reviewed by the `reviewer` agent, and its result and review record are written here; each is committed through
`wb run safe-git commit` with the full head it expects, exactly its Affected areas and this plan, and its `Plan:` trailer.

## Risks and sensitive actions

- **The crawl approval** is voided by Increment A until the owner approves the crawl again in a Terminal, after Increment B; the crawl
  makes no step in between.
- **The repair writes the owner's index** (a new generation of the weave of same problem, the old one kept as the file before). The
  crawl's idle window makes it when it is due, as it makes every repair, once the owner has approved the crawl after B; a repair by hand
  runs only on the owner's word, under the weave's lock, with the crawl stopped.
- **Rolling back:** the format number stays, so an engine from before this plan refuses a file of same problem that holds a `null`,
  and asks for a full build. The generation before is kept as `weave-same-problem.previous.sqlite`; putting it back in place is the
  way back without a full build, losing only the links the repair added.
- **The package** reaches other projects only after the owner approves version 0.1.16 and upgrades them; until then their walks show
  `null` for a missing method closeness with the old skill text, which does not mention it.
- **Links to a theme with no method may read worse** than the others, as the model may have left the method empty because the theme is
  thin; Increment D reads a sample and records it.
- **No new input reaches a privileged use:** the change chooses which themes of a local file are linked, and `_read` accepts an empty
  hash and a `null` only where the plan says.

## Review record

**Plan review, round 1 of 3, the `reviewer` agent (read only), 2026-12-28.** Recommendation: blocking findings. Each finding was checked
against the code before it was applied. All nine applied:

- The age rule of a due repair (30 days) would make the crawl's idle window repair the weave before Increment D, unasked: applied by
  making the idle window's repair the plan's choice and D a reading of it, with a repair by hand only if none has run.
- A theme whose method vector is lost under an unchanged text cannot be "read as changed" by the probe the plan adopted, which the
  fit-together plan had already narrowed; and the function `repair` and the theme rows of `build` and `repair` assume three parts:
  applied by taking the fit-together rule (the repair finds the loss apart and counts it toward a full build) and naming `repair` and
  the rows in Scope and in the steps.
- The package test asserts the version: applied, `engine/tests/test_package.py` in C with its test run.
- The note would not reach `status`, and would collide with `show`'s `note`: applied, the field `left_out_note` in `judge`'s status and
  in `standing`.
- `show`'s left-out test and its `null` method closeness: applied, named in Scope.
- The spec bullet on a repair that drops a theme with no method vector: applied, named among the spec edits.
- Rolling back to an older engine: applied, a Risks entry.
- "The same file" cannot hold to the byte: applied, the same rows and meta.
- The note named `theme-search`, which an agent of another project cannot run: applied, the note and the skill name only what the
  reader can run.

**Peer review through the review engine, 3 rounds of 3, 2026-12-28.** Rounds 1 and 2 by `gpt-5.6-terra`, round 3 by `gpt-6.1-sol`, as
the owner's profiles name them. Converged in round 3 with no meaningful findings. All three findings applied:

- Round 1: the plan changes what the spec says about direction without recording the owner's word: applied, an Assumptions entry
  saying the owner was shown the change and asked for the plan, and that the plan's approval is that word.
- Round 1: `engine/tests/test_package.py` was missing from Increment C's Affected areas: applied.
- Round 2: the theme-walk spec's lead section and acceptance criterion also say a step of same problem shows the closeness of two
  methods: applied, both named in Scope and in Increment B's step 4.

Left for the owner: the two readings of the spec, and the approval.

**Increment A, the `reviewer` agent (read only), round 1 of 3, 2026-12-28.** Recommendation: no blocking findings. Applied: the set of
themes with no method was rebuilt for every theme in `build` (hoisted); the docstrings of `check_rows` and `read` did not say the sixth
value may be `None` or the method hash empty (updated). Left to Increment B, as the plan has it: `show` raises a bare `TypeError` on a
`null` method closeness; `repair` keeps only themes with all three vectors, so before B a repair would drop the themes a build of A adds
(safe: nothing crashes and no file `check_rows` refuses is written, and no build or repair runs before B); `repair_links`, changed in A
because it shares `_prepare` and `_candidates`, has no test of a missing third yet. Noted: the changed existing tests are named in the
Result.

**Increment B, the `reviewer` agent (read only), round 1 of 3, 2026-12-28.** Recommendation: no blocking findings. Applied: the
docstrings of `status`, `_inspect`, `show`, the probe of `judge` and `standing` still described the rule before B (updated); a theme
with a method text and no usable method vector gets a `null` closeness while its text is still shown, which the spec's "has no
method" did not cover (the walk spec and `ABOUT_PROBLEM` now say "no method or no usable vector for it"); the note was tested in
`status` for every kind but in `show` and the walk for same problem only (the status test now also reads `show` for every kind; the
walk takes the note from the same `standing`).

**Increment C, the `reviewer` agent (read only), round 1 of 3, 2026-12-28.** Recommendation: no blocking findings. Applied: the first
step of every same-problem route carries a `null` method closeness, which the new sentence could be read to cover (now "a step after
the first"); "no repair will" now says "no repair or build will", as the engine's note does.

## Deferred work

None yet.

## Result

**Increment A (2026-12-28).** `_prepare` keeps a theme whose third vector (the method, for same problem) is missing or not usable, and
`select` names such themes in a new `without_extra`; `_candidates` gives `NO_THIRD` for a pair with an end that has none, which becomes
`None` on the link (`_thirds`, `_third_of`). `select_same_problem`, `repair_links` (for the shared signatures), `_SPECS` (an
`optional` part, read by `_optional`), `_schema` (`method_closeness` nullable), `_read` (an empty hash for the method of same problem
only), `check_rows` (a `null` exactly where an end records no method), `_same_theme` (the method compared as an optional part) and
`build` (the reasons over the needed parts; theme rows by `_theme_row`, the method empty for a theme linked with none) follow. The spec
bullet on the weave of same problem and the README paragraph say it.

Tests: 8 new (`test_a_theme_with_no_method_vector_is_linked_by_its_problem_and_its_links_carry_no_method_closeness`, the six of
`NoMethodBuildTest`, and `test_a_theme_with_no_method_vector_is_in_the_weave_with_its_method_recorded_empty`, which replaces
`test_a_theme_with_no_method_vector_is_left_out_of_the_new_weave_too`). Existing tests changed on purpose:
`test_a_theme_missing_a_summary_a_problem_or_a_method_vector_is_left_out_and_counted` (now
`test_a_theme_missing_a_summary_or_a_problem_vector_is_left_out_and_counted`, the method case moved to the new test);
`test_a_theme_missing_two_or_three_vectors_is_left_out_once_and_named_once` (a theme missing only its method is kept);
`SymmetricSelectionGoldenTest.test_the_symmetric_selections_are_as_they_were` (pops `without_extra`, asserted empty; with it popped the
hash is the old golden value, checked).

Verification as run: the new and changed tests against the old `weave.py`: 8 failures and 4 errors; six deliberate breaks (an empty
hash in any column, the null check removed, the method not optional in `_same_theme`, the hash recorded for an unused method, a `null`
where both ends have a method, a theme with no problem kept) each caught. From the worktree's root,
`/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest engine.tests.test_weave`: 308 tests, OK, after the
review's fixes; `git diff --check` clean. Copied to the main tree at 14:58 UTC with no crawl run in progress: `engine/.venv/bin/python -B -m unittest engine.tests.test_weave`, 308 tests, OK; `git diff --check` clean.

**Increment B (2026-12-28).** `judge` and `show` decide a theme's place by the parts the kind needs (`_needed`: for same problem the
summary and the problem); the probe of optional parts serves the method of same problem as it served the halves of fit together, so
a theme recorded with no method whose method gains a usable vector reads as changed. `repair` keeps the themes with the needed parts,
finds a method vector lost under an unchanged text apart (the `lost_half` block, now for every kind with optional parts), drops its
links, links it again with no method closeness and counts it toward the share of a full build; its theme rows come from `_theme_row`.
`show` shows a `null` method closeness and names the needed parts when it refuses a left-out theme; `ABOUT_PROBLEM` says what `null`
means. The walk's `why` gives a method line only for a theme that has a method text. `LEFT_OUT_NOTES`, one fixed sentence for each
kind, is `left_out_note` in `judge`'s status and in `standing`, so in `status`, `show` and the walk's header. The weave spec (the
repair bullet and the status text) and the theme-walk spec (the header, "One lead" and the acceptance criterion) say it.

Tests: 10 new (`NoMethodRepairTest`, 5; `NoMethodShowTest`, 3; `NoMethodWalkTest`, 2 in `test_walk.py`); no existing test changed.
Verification as run: B's 10 tests against A's code: 5 failures and 9 errors, all 10 failing; seven deliberate breaks (the lost method
left unfound, its links kept with their old closeness, a gained method read as unchanged, the repair's rows recording an unused
method, a theme with no method still left out by `judge`, `why` showing the summary for a missing method, the note missing from
`standing`) each caught. From the worktree's root, `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest
engine.tests.test_weave engine.tests.test_walk`: 529 tests, OK, after the review's fixes; `git diff --check` clean. Copied to the main
tree at 15:00 UTC with no crawl run in progress: `engine/.venv/bin/python -B -m unittest engine.tests.test_weave engine.tests.test_walk`,
529 tests, OK; `git diff --check` clean. The crawl approval is void until the owner approves the crawl again. The owner approved the crawl again on 2026-12-28 (digest
851b52f0a755f7d6c604852c9347c717), and the next run, at 15:03 UTC, passed the check.

**Increment C (2026-12-28).** The `walk-from-themes` skill says what `left_out_note` means (those themes are not reached by a walk of
that kind and no repair or build will link them; not a fault to report; their books are still found by `search`, and another `--kind`
may reach them) and what a `null` method closeness after the first step means (a theme with no method or no usable vector for it, and
no method line in `why` for a theme with no method text). The package is version 0.1.16. A first wording named `problem-search` in the
paragraph that also says not to run the warning's command, which the package test of owner-run commands refused; it now names only
`search`. Tests: one new (`test_the_walk_says_what_the_note_on_left_out_themes_and_a_missing_method_closeness_mean`); the asserted
version changed on purpose. Verification as run: the new test against the old skill text: 1 failure;
`engine/.venv/bin/python -B -m unittest engine.tests.test_package`: 317 tests, OK (185 skipped, as on every run on this machine), after
the review's fixes; `wb run code-work check`: no problems; `git diff --check` clean. The package reaches other projects once the owner
approves version 0.1.16 and installs it in them.

**Increment D (2026-12-28).** The crawl's idle windows after B skipped the weave for too little time, so, on the owner's word, the
crawl was stopped by its stop file at 15:32 UTC with no run in progress and `engine/.venv/bin/python -m kb theme-links repair --kind
same-problem` ran under `/usr/bin/time -l` at `724b9bf`: a repair was due (the oldest waiting book 51.6 days old), so `--now` was not
needed. 151.7 seconds, peak footprint 11.13 GB; generation 20 to 21, 757 themes added (the 757 with no method), 42,879 to 43,636 in
the weave, 213,190 to 217,497 links, 8,278 links with no method closeness, every one of the 757 with a link; `left_out` 2,446, as
before for want of a problem or a summary. The stop file was removed after it. Ten links read by the agent (not the owner): five the
same problem, three loosely, two not. The spec records it as a measured entry. Verification as run: `theme-links status --kind
same-problem`: generation 21, nothing waiting, no repair due, no full build needed; `wb run code-work check` and `git diff --check`
below. The plan as a whole: each increment's recorded verification stands, since D changes no code. Not done: the owner's own reading
of the links.
