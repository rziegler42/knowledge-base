# Tell the walk skill when the warning is given

Status: Proposed
Created: 2026-12-03
Candidate: none (a correction that follows from a finding: the review of plan `2026-12-03-warn-from-the-walk-only-when-the-weave-is-due` found the skill still describes the old warning)
Specs: docs/specs/theme-walk.md

## Goal

The skill `walk-from-themes` that an agent reads says what the walk gives since commit `fef8f6d`. The warning is given only when a repair
of the weave is due or a full build is needed, not "often". The header counts the results a question passed over by why: without a link,
not yet linked (waiting, some named), or left out. A `found_not_yet_linked` note may name a command for the owner.

## Scope

- Step 3 of `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`: the paragraph on the warning, and the sentence on what the
  `header` says of what the questions found.
- The tests of that text in `engine/tests/test_package.py` (`WalkSkillTests`): the phrases of the old warning are replaced by phrases of
  the new one, and the new counts are pinned.

## Non-goals

- Installing the package in any project. That stays with the owner, as for earlier changes of the skills.
- Any change of the engine, the walk's output or `pose-a-problem`.
- The other items of the owner's list on this skill (the locator between single quotes).

## Assumptions and constraints

- The walk's output is that of `fef8f6d` (`engine/kb/walk.py`, `weave.warning_of`, `weave.standing`): a `warning` that is null unless a
  repair is due or a full build is needed, and then names the reasons and a command; a `weave` block in the header with `waiting`,
  `left_out`, `repair_due` and `full_build_needed`; per question `skipped_without_link`, `skipped_not_yet_linked`, `not_yet_linked` (at
  most five refs) and `skipped_left_out`; and the note `found_not_yet_linked` with a hint naming `theme-links repair --now` or a build.
- What the skill tells the agent to do stays: read the warning first, tell the owner once at the start of the answer, go on, and run no
  command the reply names.
- A theme not yet linked can still be a lead later. The skill says the agent may tell the owner, not that it should run the command.

## Completion criteria

1. Step 3 no longer says the weave is out of date because themes were made after it was built, nor that the warning is often set.
2. Step 3 says the warning is given only when a repair of the weave is due or a full build is needed, and what that means for the leads.
3. Step 3 names `skipped_not_yet_linked`, `not_yet_linked` and `skipped_left_out` beside the results passed over for having no link, and
   says the command in the hint of `found_not_yet_linked` is for the owner.
4. The tests pin the new phrases, fail on the old text, and pass on the new.

## Increments

### Increment A — The skill's step 3 and its tests

**Outcome:** the skill says what the walk gives since `fef8f6d`, and the tests hold it.
**Dependencies:** none.
**Affected areas:** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `engine/tests/test_package.py`.
**Steps:**
1. In `WalkSkillTests`, replace the phrase "when it is not null (the weave is out of date" and the expectations of
   `test_it_says_how_to_read_a_warning_that_the_weave_is_out_of_date` (renamed for the new rule) with phrases of the new text: the
   warning only when a repair is due or a full build is needed, the three counts, and that the hint's command is the owner's. Add a check
   that step 3 no longer says "often set". Run them and see them fail on the current text.
2. Edit step 3 of the skill to that text; keep everything else the tests pin.
3. Break the text once for each new phrase group (the rule, the counts, the owner's command) and see a test fail each time.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package.WalkSkillTests`, then
`engine/.venv/bin/python -m unittest engine.tests.test_package` once, since the package tests also check the files of the package as a
whole.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-tell-the-walk-skill-when-the-warning-is-given#A`.

## Verification for the plan as a whole

The increment's recorded verification is the plan's.

## Risks and sensitive actions

- Projects that have the package installed keep the old text until the owner installs it again there.
- None else identified: the change is text an agent reads and its tests.

## Review record

Empty until a review is asked for.

## Deferred work

- Installing the package where the owner uses it.

## Result

Empty until work starts.
