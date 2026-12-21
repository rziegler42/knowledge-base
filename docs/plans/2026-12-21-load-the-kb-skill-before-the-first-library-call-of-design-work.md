# Load the kb skill before the first library call of design work

Status: Proposed
Created: 2026-12-21
Candidate: useful-sources#library-in-design-work
Specs: reading.md

## Goal

In the first real design session under the kb policy block (sc2bot, 2026-12-21, a `draft-plan` task), the agent asked the library from
the block alone. It ran `problem-search`, word searches and cards, but loaded none of the five kb skills. So it never ran the news check
that each skill asks for once before the first library call of a session. It also planned a used note for a book whose passage it never
read, which step 7 of `find-a-passage` rules out. The block already says "Ask through the kb skills", but it does not say to load one.
The session record was read with the owner's leave; the plan cites what it showed, not the record. That session is the one Increment B
of the plan `2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding` counts. B is not done yet, since the session has not
reached the owner's approval, and B's Result is where its counts and their provenance go; that plan says a change to the block that
its session calls for is a new plan, which this is.

When this plan is done, the block tells the agent, in a drafting task, to load each kb skill before its first call of that skill's
commands and follow its steps, starting with the first command of the news check once in the session, with the block winning where it
and a skill differ. The specs and the README say so, and a test pins the sentence.

## Scope

- In `package/kb/files/blocks/policy.md`, in the bullet that begins "Ask through the kb skills", one sentence:
  before your first call of a kb skill's commands, load that skill (`find-a-passage`, `pose-a-problem`, `walk-from-themes`,
  `suggest-topics` or `ask-for-a-paper`), and each other kb skill whose commands you then use, and follow its steps, starting with the
  first command of its news check once in the session, as a drafting task allows. Where the block and a skill differ on what a drafting
  task may run, the block wins; the skill says how to make the calls, what counts as a read, and when a used note is recorded.
  The trigger, once in the session, is the skills' own.
- In `package/kb/module.json`: version 0.1.11.
- In `docs/specs/reading.md`, "In design work": one **[proposed]** statement saying the same, with the reason in one line (an agent
  in design work followed the block without loading a kb skill). The session's counts and its provenance are not recorded here: they
  are Increment B's of the plan `2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding`, which records them once the
  session is over.
- In `README.md`, the design-work lines: the same in short.
- In `engine/tests/test_package.py`: a test that the block holds the sentence and that it names each of the five skills; the
  declaration test pins 0.1.11.

## Non-goals

- Changing the five kb skills. Their steps are right; they were not loaded.
- Repeating in the block what a read is, or when a used note is recorded. The skill says it; whether loading the skill is enough is
  an open question for a later session.
- Rules outside a drafting task. The block's opening condition stands.
- Any change under `engine/kb/`, or to the helper.

## Assumptions and constraints

- The block reaches a project's `AGENTS.md` only through the owner's approval of the kb package, an upgrade and a re-render, as for
  0.1.10. Until then the projects keep the 0.1.10 block.
- "Load" means reading the skill's instructions, through the harness's skill tool or by reading its file. The drafting skills allow
  "reading, searching and editing"; a skill load runs no command. Whether every harness treats it as a read is not checked; where one
  does not, the agent reads the skill's file.
- The block stays within the width test and one bullet per rule, and quotes only kb and drafting skills, `wb run kb` commands and
  `wb settings`.
- Nothing under `engine/kb/` changes, so the crawl approval stays valid.

## Completion criteria

1. The block holds the sentence in the bullet "Ask through the kb skills", naming the five skills, the first command of the news check
   once in the session, and that the block wins where it and a skill differ.
2. `package/kb/module.json` is at 0.1.11, and `wb verify package --no-harness-required` accepts it.
3. `reading.md` "In design work" and `README.md` say the same; a test reads each.
4. The tests of `engine/tests/test_package.py` and `engine.tests.test_crawlschedule.TheReadme` pass, and `wb run code-work check` passes.

## Increments

### Increment A — The block says to load the kb skill first

**Outcome:** criteria 1 to 4 hold.
**Dependencies:** none.
**Affected areas:** `package/kb/files/blocks/policy.md`; `package/kb/module.json`; `engine/tests/test_package.py`;
`docs/specs/reading.md`; `README.md`.
**Steps:**
1. Write the tests first, in `engine/tests/test_package.py`: the bullet that begins "Ask through the kb skills" holds the sentence, and
   the sentence itself names each of the five skills, the first command of the news check once in the session, and that the block wins
   where it and a skill differ; the declaration test pins 0.1.11; `reading.md` "In design work" and `README.md` hold the statement.
   See them fail.
2. Add the sentence to the block, and set the version.
3. Add the **[proposed]** statement to `reading.md`, allowed by the owner's approval of this plan, and the line to `README.md`.

**Verification:** from the repository root, `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W
error::ResourceWarning -m unittest engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`; `wb verify package
--no-harness-required` prints the module at 0.1.11 with no refusal; `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-21-load-the-kb-skill-before-the-first-library-call-of-design-work#A`.

## Verification for the plan as a whole

The plan has one increment; its recorded verification is the plan's.

## Risks and sensitive actions

- **A new package approval and a re-render in each project** that uses kb, by the owner, before agents see the sentence.
- **A longer start to each drafting task.** Loading a skill and running the news check adds a call or two; the news check never stops
  the work.

## Review record

Before approval, at the owner's request: the `reviewer` agent, then codex through the review engine.

- **Reviewer agent (model not reported), 1 round of 3, 1 exchange of 6; no blocking finding.** Applied:
  - the sentence asks for only the first command of the news check, and says the block wins where it and a skill differ, so marking the
    news seen stays after the task;
  - the trigger is once in the session, as the skills say, not once per task;
  - each kb skill whose commands are used is loaded, not only one;
  - the test checks the sentence itself, not the block, since the block already names the five skills;
  - the Goal says how this plan relates to Increment B of `2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding`, and
    the spec records only the reason, leaving the session's counts and provenance to that increment;
  - the open question on the used note is stated as a question, not as an item of the owner's list;
  - the assumption on what loading a skill is now says what is not checked, and what the agent does then.
- **Codex through the review engine, `gpt-5.6-terra`, profile `standard`, 1 round of 3:** no findings, verdict
  `no_meaningful_changes`, converged.
- Left for the owner: a new package approval, an upgrade and a re-render in each project that uses kb.

## Deferred work

- Whether an agent that loads the skill still plans a used note for a book whose passage it did not read: a later design session,
  read with the owner's leave, answers it.

## Result

Empty until work starts.
