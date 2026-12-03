# Walk the alike weave at narrow by default

Status: Completed
Created: 2026-12-03
Candidate: none (a correction of one default that follows from the measurement of plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`, Increment B, and an outside agent's first use)
Specs: docs/specs/theme-walk.md

## Goal

A walk of the alike weave with no `--level` walks at `narrow`, so that each starting theme gives its 3 strongest alike links: the
exploration lane then holds the nearest band's links under 0.66 where a start has them, and a third-band link only where a start has fewer
than 3 nearest-band links. Every other kind keeps `wide` as its default, and an agent may still ask alike for `--level wide`. The accepted
decision `2026-11-11-the-library-equips-a-research-agent-to-extrapolate` gets a dated note that says its "leans wide" is about walks toward
distant material, which the owner chose on 2026-12-03.

## Why

- **The measurement.** On the owner's library (`docs/specs/theme-walk.md`, the measured entry "The kind alike on the owner's library"),
  every walk of alike at `wide` filled its exploration lane with 4 third-band leads at 0.42, and the cap of 3 leads of one start in a lane
  held back the nearest-band leads under 0.66. At `narrow` the exploration leads were of the nearest band (0.59 to 0.66) where it had them.
  22,275 of the weave's 22,932 themes have three third-band links, so this is the usual case at `wide`.
- **A first use.** An agent in another of the owner's projects walked alike and called its exploration lane "all noise" (the spec's
  entry "Reported, not measured").
- **The owner's reading** of five alike themes found the third band "mostly unhelpful", with an occasional useful link
  (`docs/specs/weave.md`), which `--level wide` still reaches on request.
- **The owner's decision.** The owner asked for this plan on 2026-12-03 after the agent recommended `narrow` as alike's default.
- **The accepted decision.** Point 6 of `docs/decisions/2026-11-11-the-library-equips-a-research-agent-to-extrapolate.md` says "with no
  weighting given the default leans wide because that is the purpose and narrow search is already provided by other tools", and leaves
  "which level the default is" to the spec. An accepted decision outranks a spec, so a narrow default for one kind needs the decision read
  narrowly. The review of this plan found the conflict, and the owner chose on 2026-12-03 a clarifying note after the decision's unchanged
  body (the skill `draft-decision`: "a narrow clarification of an accepted record needs the owner's approval and is a dated note after the
  unchanged body"): the "leans wide" of point 6 is the
  default of walks toward distant material, the purpose that point names; the alike weave, a reference of the agent's own field walked
  only on request, may default to `narrow`. The same principle stated in `docs/specs/theme-walk.md`, `weave.md`, `knowledge-base.md` and
  `reading.md` is of the walk toward distant material and is not changed.

## Scope

- **The decision's note.** A section `## Note, 2026-12-03` after the existing note of
  `docs/decisions/2026-11-11-the-library-equips-a-research-agent-to-extrapolate.md`, in the words of "The accepted decision" above, naming
  this plan. The decision's text, its status and its row in `docs/decisions/README.md` are not changed. The note is confined to alike,
  walked only on request, which may default to `narrow`; wording that let any other kind, or a kind added later, default to narrow would be
  a changed decision and need a superseding record, and the review of A checks the note's text against this.
- **The engine.** `engine/kb/walk.py`: the level a walk takes when none is given depends on the kind: `narrow` for alike, `wide` for the
  other three. The header's `defaults_used` lists `level` as before, and the header's `level` says which was taken. The docstrings of
  `theme_walk` and of the module say so. `engine/kb/__main__.py`: the `--level` help names the default of alike.
- **The helper** (`package/kb/helper/kb`) passes `--level` only when the agent gives one, so it needs no change; a test confirms it for
  alike.
- **The skill** `walk-from-themes`: its line on alike and its sentence on the levels say that alike walks at `narrow` unless asked, and
  that `--level wide` adds the weaker links of the third band; its passage on reading an alike route, which says the third band comes
  first in the exploration lane and the cap of one start may hold a nearer lead back, says that this is at `--level wide`; and its advice to
  widen ("for `alike`, only `wide` adds anything") is checked against the new default.
- **The texts.**
  - `docs/specs/theme-walk.md`: the line "**Defaults [my call]:**" (which gives `--level wide` for every kind, and is to cite the
    decision's new note, so that the spec's "the default leans wide" and alike's `narrow` read together), the table row "wide
    (default)", the note under the table on alike, the bullet "The kind alike" (which also records the owner's answer to the measured
    entry's first question, with the date), criterion 2 and criterion 12's sentence on alike. In the entry "Reported, not measured", "(the
    default is `wide`)" becomes "(the default was then `wide`)", since the entry is dated evidence. The measured entry, including "At
    `wide`, the default,", is dated evidence of `723f949` and is not rewritten.
  - `engine/README.md`: the alike section and the walk paragraph.
- **The direction.** Changing the walk spec's default for one kind is a change of direction, the `change-direction` checkpoint, which
  always stops for the owner. The owner's own word covers it: the request for this plan, the choice of the decision's note, and the
  approval of this plan, which must be one the owner makes or confirms, not a delegated record.

## Non-goals

- The lanes, their order, the cap of one start in a lane and the threshold, for alike or any kind. B's other questions stay open.
- The default level of the other kinds, the decision's text, and the roadmap's "the default leans wide", which the note reads as about
  leads from other fields.
- The alike weave itself, including whether it keeps its third band (the owner's todo).
- A run on the owner's library. The measurement of B already shows what `narrow` gives; the next real use will show more.
- Installing the package in the owner's projects again. That stays with the owner.

## Assumptions and constraints

### Choices made by the drafter, which the owner confirms with the approval

1. **A default by kind, in one place.** `walk.DEFAULT_LEVELS` maps alike to `narrow`; a kind not in it takes `wide`. Only `theme_walk`
   reads it, where it now writes `"wide"`. `select`'s own default (`level="wide"`) is a default of a pure function its callers always
   pass, and is left alone.
2. **Narrow and not medium.** At one step the two give the same leads for alike (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`,
   choice 3), and `narrow` is the level whose name says what it does.
3. **The header is unchanged in shape.** `level` holds the level taken, as for every kind, and `defaults_used` holds `level` when none was
   given.

### What the code holds (at `6a1e6d9`)

- `walk.theme_walk` sets `level = "wide" if level is None else level`, after `_kind`, and records `level` in `defaults_used` when it was
  `None`. `_check` takes the level and the kind.
- The helper's tests check that it passes `--level` only when given.
- The `--level` help in `__main__.py` says "wide (3, the default); a walk of alike takes 1 step at every level".

### Constraints

- An edit of `engine/kb` voids the crawl approval. The increment is built in a worktree, copied to the main tree and committed there, and
  the owner approves the crawl again once.

## Completion criteria

1. `theme-walk --kind alike` with no `--level` walks at `narrow`: the header's `level` is `narrow` and `defaults_used` holds `level`; its
   leads are those of `--kind alike --level narrow`.
2. `--kind alike --level wide` gives what it gave at `6a1e6d9`.
3. A walk of any other kind with no `--level` walks at `wide`, and gives what it gave at `6a1e6d9`.
4. The helper passes no `--level` for a call of alike without one.
5. The help, the skill, the walk spec and the engine README say that alike's default is `narrow` and the others' is `wide`.
6. The decision of 2026-11-11 carries a dated note that reads its "leans wide" as the default of walks toward distant material, and its
   text and status are unchanged.

## Increments

### Increment A — The walk takes narrow as alike's default level

**Outcome:** criteria 1 to 6.
**Dependencies:** none.
**Affected areas:** `engine/kb/walk.py`, `engine/kb/__main__.py`, `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`,
`engine/tests/test_walk.py`, `engine/tests/test_package.py`, `docs/specs/theme-walk.md`, `engine/README.md`,
`docs/decisions/2026-11-11-the-library-equips-a-research-agent-to-extrapolate.md` (its dated note).
**Steps:**
1. In a worktree, write the tests first and see them fail:
   - with an alike weave in the walk's fixture: no `--level` gives `level` `narrow` in the header, `level` in `defaults_used`, and the
     same leads as `level="narrow"`; `level="wide"` still gives the leads of wide. The test first asserts that the fixture's leads at
     `narrow` and at `wide` differ, and where the shared fixture does not separate them it uses one that does (a start with more than 3
     alike links), so that the comparison can fail;
   - the default kind and the two other kinds with no level still take `wide`, and their output is unchanged;
   - the `--level` help names alike's default;
   - `test_package`: the helper passes no `--level` for `--kind alike` without one; the skill says alike walks at `narrow` unless asked.
2. Make them pass: `DEFAULT_LEVELS` and its use in `theme_walk`; the docstrings; the help; the skill.
3. Make the deliberate breaks the project uses after tests pass, and record each that no test catches.
4. Write the texts of the Scope and the decision's note.
5. Run the verification. Review with the `reviewer` agent.
6. On the owner's word, copy the changed files to the main tree, compare each with the worktree's byte for byte, run the verification
   again there, and commit with the trailer `#A`. Tell the owner the crawl approval is void until they approve it again.
**Verification:** in the worktree and again in the main tree, each command run from the tree's root:
`/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest engine.tests.test_walk`;
`KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench /Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -B -m unittest engine.tests.test_package`;
then `wb run code-work check`; and `git diff` of the decision's file before the commit, recorded in the Result, showing only lines added after
its existing note. `test_weave` is not run: `weave.py` and the `theme-links` help are not changed.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-walk-the-alike-weave-at-narrow-by-default#A`.

## Verification for the plan as a whole

The plan has one increment; its recorded verification is the plan's.

## Risks and sensitive actions

- **The crawl approval.** A edits `engine/kb`, so the crawl stops being approved until the owner approves it again in a Terminal.
- **Agents in the owner's projects** keep `wide` for alike until the package is installed there again, which is the owner's.
- **Fewer weak leads.** An agent that wanted the third band's occasional useful link must now ask for `--level wide`; the skill says so.
- **More overlap with the ordinary search.** In the measured entry, `narrow` gave 10 of 12 leads in the ordinary set for the first
  question, against 6 at `wide`. For a reference of the agent's own field that overlap is expected; the hint for
  `everything_reached_is_in_the_ordinary_set` ("a wider level") still points to `wide`.
- **Fewer leads than asked.** At `narrow` a start gives at most 3 leads, against up to 6 at `wide`, so with at most 5 starts a call of one
  question cannot fill a `--limit` above 15 at the default, before the cap of one book.

## Review record

### Plan review, round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: one blocking finding. The reviewer found the plan's claims about the code accurate and leaving `test_weave` out sound.
- **F1 (blocking): the accepted decision of 2026-11-11 says the default leans wide, and the plan did not name it.** Brought to the owner,
  who chose a dated clarifying note on the decision over a superseding decision or keeping `wide`. Applied: the Goal, the Why, the Scope,
  A and criterion 6.
- **F2 (not blocking): the change of direction was folded into the approval, which a delegated approval would not stop for.** Applied:
  the Scope names the `change-direction` checkpoint and the owner's own word that covers it.
- **F3 (not blocking): `Candidate: none` fits, as a correction that follows from a finding, if F1 is resolved.** No change.
- **F4 (not blocking): the spec's line of defaults, its table row and the reported entry's "the default is `wide`" were not named.**
  Applied, and the measured entry is named as dated evidence that stays.
- **F5 (not blocking): the skill's passage on alike's exploration lane and its advice to widen were not named.** Applied.
- **F6 (not blocking): the Goal said `narrow` keeps the third band out of the exploration lane, which is not always so.** Applied.
- **F7 (not blocking): the risks left out the overlap with the ordinary search and a limit above 15.** Applied.
- **F8 (not blocking): the test of the default might not tell `narrow` from `wide` on the shared fixture.** Applied: the test first shows
  they differ.
- **F9 (not blocking): where the owner's answer to the measured entry's question is written.** Applied: in the bullet "The kind alike",
  dated.

### Plan review, round 2 of 3 (the same `reviewer` agent; 2026-12-03)

Outcome: no blocking findings; every finding of round 1 resolved, and the planned note a narrow clarification if its wording stays confined.
- **R2-1 (not blocking): the rule on dated notes was cited to `docs/decisions/README.md`; it is in the skill `draft-decision`.** Applied.
- **R2-2 (not blocking): the note must stay confined to alike.** Applied: the Scope says so and A's review checks it.
- **R2-3 (not blocking): the plan assumed the approval level.** Applied: an approval the owner makes or confirms, not a delegated one.
- **R2-4 (not blocking): nothing verified that the decision gained only a note.** Applied: a recorded diff of its file.
- **R2-5 (not blocking): the spec's "leans wide" left without a pointer.** Applied: the line of defaults cites the note.

### Codex review through the review engine, rounds 1 to 3 of 3 (2026-12-03)

Outcome: converged at round 3 with no findings.
- **Round 1, R1-F1: the note changes an accepted decision and should be a new record that supersedes it.** Rejected: the owner chose the
  dated note on 2026-12-03 over a superseding record; the skill `draft-decision` allows a narrow clarification as a dated note with the
  owner's approval; point 6 leaves which level is the default to the spec, and the note is confined to alike. The `reviewer` agent judged
  the note a narrow clarification if so confined (round 2, R2-2). Left for the owner: both positions are reported.
- **Round 1, R1-F2: the test commands were not runnable as written.** Applied.
- **Round 2, R2-F1: the commands still used an unassigned name and no explicit environment assignment.** Applied: both are written in full.

### Increment A, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-03)

Outcome: no blocking findings. The reviewer found the decision's note confined to alike, the tests able to fail, no text left giving
`wide` as alike's default and nothing outside the Scope changed.
- **F1 (not blocking): the module docstring said `narrow` keeps the third band out of the exploration lane, which is not always so.**
  Applied: it says the lane holds the nearest band where a start has it.
- **F2 (not blocking): the test of alike at `wide` checked only the header, and the older alike walk tests now run at `narrow`.**
  Applied: the test now checks that every partner of a start is a lead unless a cap held it back, and that `wide` reaches more than
  `narrow`; a break that walked `narrow` under a header saying `wide` is caught by it.
- **F3 (not blocking): a continuation line of criterion 12 is indented 3 spaces.** Rejected: the indent is in the base at `39205ba`,
  not from this increment.

## Deferred work

- **The lanes, the cap of one start and the third band of alike**, the other questions of B's measured entry and the owner's todo.

## Result

### Increment A (alike walks at narrow by default; built in a worktree and committed from the main tree on 2026-12-03)

- **Done.** `walk.DEFAULT_LEVEL` (`wide`) and `walk.DEFAULT_LEVELS` (`alike`: `narrow`), read in `theme_walk` after the kind is checked;
  the module and `theme_walk` docstrings; the `--level` help; the skill's level sentence, its alike line, its passage on alike's exploration
  lane (now said of `--level wide`) and its advice to widen; the walk spec (the defaults line, the table row, the note under the table,
  the bullet "The kind alike" with the owner's answer, criteria 2 and 12, and "the default was then `wide`" in the reported entry); the
  engine README; the dated note on the decision of 2026-11-11. The helper is unchanged: it passes `--level` only when given.
- **Tests first.** New: `AlikeWalkTest` checks that the fixture's leads at `narrow` and `wide` differ (it passed before the change, so the
  fixture separates them), that no level gives `narrow` with `level` in `defaults_used` and the output of `level="narrow"` but the header,
  that `wide` is still taken when asked, that same mechanism with no level walks at `wide`, and the help; `ProblemWalkTest` and
  `FitWalkTest` check that same problem and fit together with no level walk at `wide` (the alike fixture builds neither weave, so they are
  in their own classes); `test_package` checks that the helper passes no `--level` for `--kind alike` and the skill's phrases. Before the
  change the default test and the help test failed for the right reason (`'wide' != 'narrow'`; the help without the phrase), and the
  skill test failed; the helper test passed, as the plan expected.
- **Deliberate breaks: 12 of 12 caught.** Alike's default back to `wide`; alike at `medium`; every kind at `narrow`; the default read for
  no kind; `level` left out of `defaults_used`; the help reverted; the helper always passing a level; the skill's level sentence reverted;
  its alike line changed; same problem at `narrow`; fit together at `narrow`; and, after the review, alike walked at `narrow` under a
  header that says `wide`.
- **Verification in the worktree, run again after the review's fixes** (`/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python`, Python 3.15.0): `test_walk` 200 tests
  OK; `test_package` 173 tests OK; `wb run code-work check` no problems. `git diff` of the decision's file shows only 7 added lines after
  its existing note (`@@ -87,3 +87,10 @@`, no line removed). Criteria 2 and 3 (unchanged output at `wide` and for the other kinds) rest on
  the existing tests of those walks, which pass unchanged.
- **Verification in the main tree**, after the owner's word to copy and commit: the 9 changed files copied from the worktree, each
  identical by `cmp`, onto a clean main tree at `39205ba`; `test_walk` 200 tests OK; `test_package` 173 tests OK; `wb run code-work check`
  no problems; `git diff --stat` of the decision's file 7 insertions and no deletion; `wb plan-status` approved.
- **Not run:** `test_weave` (the plan leaves it out); any walk on the owner's library.
- **The crawl approval** is void from this commit until the owner approves the crawl again in a Terminal. Agents in the owner's projects
  keep `wide` for alike until the package is installed there again.
