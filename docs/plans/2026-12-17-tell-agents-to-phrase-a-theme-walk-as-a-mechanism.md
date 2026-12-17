# Tell agents to phrase a theme walk as a mechanism

Status: Completed
Created: 2026-12-17
Candidate: researcher-experience#phrase-a-walk
Specs: theme-walk.md

## Goal

The skill `walk-from-themes` tells an agent to write the questions of a walk as what happens mechanically, and not as the situation the
agent is in or the decision it wants to make, and gives an example of each. When the plan is done the skill says so in step 1, the spec
of the walk records the advice and where it comes from, and the package is at 0.1.5 so that a project can be upgraded to it.

## Scope

- The wording of step 1 of `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`: one short paragraph with a pair of examples, a
  question phrased as a situation or a decision and the same problem phrased as a mechanism.
- A sentence in `docs/specs/theme-walk.md` that records the advice and its evidence.
- The package version in `package/kb/module.json` and the pin in `engine/tests/test_package.py`.
- A test of the skill that holds the advice, in the existing `WalkSkillTests`.

## Non-goals

- The walk's lanes, thresholds, ranking and kinds of link, and any change to `engine/`.
- Measuring how much the advice helps. The evidence is one observation, below; this plan does not add a trial.
- Upgrading any project. That is the owner's act, and a project gets the text only then.
- The other skills (`pose-a-problem`, `find-a-passage`).
- A rule for asking the walk again, a new option or any new call: the candidate is wording only.

## Assumptions and constraints

- The evidence is one observation, from the research sessions of 2026-12-14 to 2026-12-16 on the game bot (roadmap
  `researcher-experience`, "Current state"): one problem asked of a walk as a situation gave nothing, and asked as a mechanism gave a lead
  from another field that found a real fault in the bot. The walk matches the themes of books, which a model wrote as a problem, a method,
  needs and provides, so a question that describes a mechanism is closer to them in kind than a question that describes a situation.
  The second sentence is a reason for the advice, not a measurement of it, and the skill and the spec say that they are one observation.
- Step 1 already tells the agent to put the problem in general terms: no field, product or file name. The new paragraph adds to that; it
  does not replace it, and the rule that the questions are sent out over the owner's network stays as it is.
- The examples are invented and carry nothing from the owner's projects, since the skill is read by agents in any project.
- A skill is text that an agent follows, so the examples must not contain an instruction or a command, and the advice must not make the
  agent put anything into a question that step 1 forbids.
- The package is checked by `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set to the workbench checkout, as for 0.1.4.

## Completion criteria

1. Step 1 of the skill tells the agent to write each question as what happens mechanically (what acts on what, what limits it, what
   changes), not as the situation it is in or the decision it wants, and shows one example of each way of writing the same problem.
2. Step 1 still says that the questions leave out the names of fields, products, people and files, and that what is written is sent out.
3. The skill and the spec say that the advice rests on one observation and has not been measured.
4. `docs/specs/theme-walk.md` records the advice, and `package/kb/module.json` says `0.1.5`.
5. `engine.tests.test_package` passes and has a test that fails on the skill without the advice, by phrases that only the advice contains,
   looked for in step 1 alone.

## Increments

### Increment A — Write the advice into the walk skill and the spec

**Outcome:** the skill, the spec, the version and its pin say what the completion criteria say.
**Dependencies:** none.
**Affected areas:** `package/kb/harness/neutral/skills/walk-from-themes/SKILL.md`, `docs/specs/theme-walk.md`,
`package/kb/module.json`, `engine/tests/test_package.py`.
**Steps:**
1. In `WalkSkillTests`, add a test that cuts step 1 out of the skill (the text between the heading `## 1.` and the heading `## 2.`, so that a hit
   elsewhere in the file does not count) and asserts that it holds each of these phrases, which are written to be absent from the skill today:
   `what happens mechanically`, `as a situation`, `as a mechanism`, `one observation`, and the two example markers `Situation:` and
   `Mechanism:`; and that it still holds the phrases the existing test for step 1 asserts about general terms and what is sent out. The word
   "mechanism" alone is not a check, since the kind `same-mechanism` already uses it all through the skill. Run it and see it fail.
2. Add the paragraph to step 1 of the skill, after the paragraph about writing in general terms and before "What you write is sent out".
   Two invented examples of one problem, marked `Situation:` (what is happening to me and what I will decide) and `Mechanism:` (what is
   claimed faster than it is released, and what keeps a queue from growing). The paragraph keeps the two uses of the word apart: it says a
   question is written as what acts on what, what limits it and what changes, and does not call that a kind of link. The examples hold no
   backtick, apostrophe, quotation mark, `$` or other character that step 2 forbids in a question, and say that a mechanism too is written in
   general terms. Say that a walk matches how things work and not what someone is in the middle of, and that this is advice from one
   observation, not a measured rule. The paragraph adds no call and no
   option: it changes how the questions of the walk are written, and step 5's advice to try another question in other words stands as it is.
3. Add a sentence to the spec's "Built" section where it describes the skill, with the observation and its date.
4. Raise the version in `module.json` to `0.1.5` and the pin in `test_package.py`.
5. Run the verification and read the skill once as an agent would, to see that the example holds no instruction and nothing forbidden by
   step 1.
**Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench` with
`engine/.venv/bin/python -m unittest engine.tests.test_package` from the repository root, which covers the skill and the version pin. No
wider run: nothing in `engine/` changes, so the engine's own tests cannot be affected.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-17-tell-agents-to-phrase-a-theme-walk-as-a-mechanism#A`.

## Verification for the plan as a whole

The one increment's verification is the plan's. Nothing else is confirmed or rerun: the plan changes text and a version number only.
That the advice helps in use is not checked here (non-goals); the owner may ask a project's agent a problem as a situation and see
whether it now writes the questions as mechanisms after an upgrade, and what that shows goes to the roadmap, not to this plan.

## Risks and sensitive actions

- The advice could push an agent to put project details into a mechanism-style question. The paragraph keeps step 1's rule and the test
  asserts that rule is still in the step.
- The paragraph adds no call, no retry and no option, so the number of calls an agent makes and the data a call sends do not change: only
  how its questions are written, under the rule of step 1 that stays. A rule for a retry was considered and left out, because the roadmap
  candidate is wording only and step 5 already offers another question in other words.
- No secret, network boundary, dependency or permission is touched: the questions still go where they went, in the same number, under the same
  rule. A security review is not asked for.
- The upgrade of a project to 0.1.5 is the owner's act.

## Review record

`reviewer` agent, one exchange, no blocking findings. Applied: the test is limited to step 1 and names phrases that only the advice
contains (the word "mechanism" alone would already pass); the examples avoid every character that step 2 forbids in a question and keep
the word apart from the kind `same-mechanism`. The agent's note on the retry clause was met by removing the clause, below.

`review-engine` (codex), converged in 2 rounds of 3. Round 1, two findings. R1-F2 applied: the clause that let an agent ask the walk
once more as a mechanism went beyond the roadmap candidate, which is wording only, and its safeguards were untested; it was removed and a
rule for asking again became a non-goal. R1-F1 rejected: it asked whether to run a security review because of that clause's extra call; with
the clause gone the change adds no call and no option. Round 2, no findings. Nothing left for the owner.

## Deferred work

- Measure whether the advice changes what a walk returns, on problems asked both ways. This needs a set of problems and a judgment of the
  leads, and is the roadmap's work on the walk, not a text change.

## Result

### Increment A

Built as planned. The test came first and failed on its first phrase (`what happens mechanically` not found in step 1); after the skill
edit it passed. Verification: `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -m unittest
engine.tests.test_package` from the repository root, 266 tests, OK, run again after the review fixes. Package 0.1.5.

Review: `reviewer` agent, one exchange, no blocking findings. Applied: the phrase "the decision you want" became "the choice you are
facing", since step 1 says what has to be decided or found and the two could read as opposed; the test's check for forbidden characters
now covers the two examples only and says what it found. Not applied: the two examples stay in a bare list under their labels, which
carry the difference. The skill's text was read through once as an agent would: the examples hold no instruction, command or
character that step 2 forbids in a question, and the paragraph adds no call or option.

Not run, as the plan says: any use by an agent. The owner upgrades a project to 0.1.5, asks a problem as a situation and sees how the
questions are written; the effect of the advice is not measured.
