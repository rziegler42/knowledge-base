# Tell the walk skill when the warning is given

Status: Completed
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

### Increment A

Approved on 2026-12-03 (digest 80c455510bc7c712d40bd00ffb0f1993), on the owner's word "Commit, approve, implement".

**Step 1, the tests.** In `WalkSkillTests`: the phrase of the old warning in `test_it_says_what_the_reply_holds_that_an_agent_must_read`
is now "when it is not null (a repair of the weave is due"; `test_it_says_how_to_read_a_warning_that_the_weave_is_out_of_date` is now
`test_it_says_the_warning_is_given_only_when_a_repair_is_due_or_a_full_build_is_needed`, which keeps all its old phrases, adds the rule and the reference to `theme-links status`, and checks that step 3 no longer says "often set", "the weave is
out of date" or "themes were made after it was built"; and the new `test_it_names_the_results_passed_over_by_why_and_leaves_the_command_of_the_hint_to_the_owner`
pins the three counts, `not_yet_linked` and "at most five", `found_not_yet_linked` and that its command is for the owner. On the old text
the three tests failed.

**Step 2** (as first written; the review changed it, below). Step 3 of the skill says the warning is given only when a repair is due or a full build is needed, by the rule of
`theme-links status`, and that the header's `weave` gives `waiting` and `left_out` even with no warning; and it names the three counts of
the results passed over, the five named refs, which may be leads of a later walk, and the note `found_not_yet_linked`, whose command the
agent tells the owner and does not run.

**Step 3, the breaks,** each from the restored text, the file restored after by hash (sha256 d58037ed66e2…): the rule named otherwise
(`test_it_says_the_warning_is_given_only...` failed), `skipped_left_out` left out (`test_it_names_the_results_passed_over...` failed),
and the hint's command said to be runnable (the same test failed). All three caught.

**Verification** (Python 3.15.0): `engine/.venv/bin/python -m unittest engine.tests.test_package.WalkSkillTests`: 20 tests, OK. Then
`engine/.venv/bin/python -m unittest engine.tests.test_package`: 165 tests, OK, 100 skipped, all for want of `KB_WORKBENCH_CHECKOUT`. The
skipped tests are of the helper program (settings, launcher, search, read, problem search, walk, output, locators), which this plan does
not change, so they were not run with a checkout.

**Step 4, the review.** The `reviewer` agent, 1 round of 3. Recommendation: no blocking findings. It found the text in agreement with the
code on when the warning is given, the rule, the `weave` block, the three counts, the five refs, best ranked first, and the hint's commands.
Applied:
- F1: the skill said the note `found_not_yet_linked` always comes; the code gives it only without `--from`, and the hint is in `widen`.
  The skill now says both.
- F2: the skill's account of the rule said a theme waits until one has waited long enough; the age is that of the book, and a full build
  comes from the vectors as a whole (another model, too many themes changed or gone), not from waiting. The skill now says so, and that
  after a needed full build any link may be off.
- F3: the test pinned that the hint's command is the owner's but not "do not run it"; it now pins the whole sentence. The break of step 3
  that said the command was runnable had changed the pinned words, so it was caught; an edit that kept them would not have been.
- F4: "at most five" was not tied to the engine; `test_what_it_says_agrees_with_the_engine` now checks `walk.NAMED_WAITING` is 5.
- F5: the skill said the named refs may be leads of a later walk; they are not in the weave, so passed back now they are unknown to the
  walk. The skill now says not to pass them back until the owner has linked them, and the test checks the old words are gone.
- F6: the status was `Proposed` after the approval; it is now `In Progress`.
- A sentence of this Result said the renamed test dropped its phrase on the newest themes; it keeps all its old phrases, as now written.

**After the review, the breaks** from the new text (sha256 49cd8cbec9f8…, restored by hash after): the hint's command said to be run;
the condition on `--from` left out; the full build said to leave the leads standing; the named refs said to be passed back; the rule named
otherwise; `skipped_left_out` left out. Each failed one test. **Verification:** the same two commands: 20 tests, OK; 165 tests, OK, 100
skipped as before.
