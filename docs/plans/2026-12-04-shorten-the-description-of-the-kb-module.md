# Shorten the description of the kb module

Status: Completed
Created: 2026-12-04
Candidate: none (a correction that follows from a finding: the workbench refused to install the package after commit `14ee855` made the module's description 216 characters)
Specs: none

## Goal

The package `kb` installs again. The workbench refused it in the owner's upgrade of `kb-scratch` on 2026-12-04 with "module 'kb'
(package 'kb'): description: must be one printable line of at most 200 characters", because Increment B of the plan
`2026-12-03-let-an-agent-read-the-card-of-a-book-through-the-kb-helper` added "read the card of a book" to the description of
`package/kb/module.json` and made it 216 characters. When this plan is done, the description is one printable line of at most 200
characters that still names reading a card, and a test holds it to that rule.

## Scope

- The `description` of `package/kb/module.json`.
- `DeclarationTests` in `engine/tests/test_package.py`: a test that the description is one printable line of at most 200 characters.

## Non-goals

- Any other change to the package, the helper, the skills or the engine.
- Installing the package in the owner's projects, which stays the owner's.

## Assumptions and constraints

- The workbench's rule is the one its refusal states: one printable line of at most 200 characters.
- The new description is "Search the owner's library of outside sources by keyword or by meaning, walk from themes along the links of the
  weave, and read a book's card or a passage back; the owner builds the library." (190 characters).
- No file under `engine/kb` changes, so the crawl approval stands.

## Completion criteria

1. The description of `package/kb/module.json` is one printable line of at most 200 characters and contains "card".
2. A test fails on a description of 201 characters or with a line break, and passes on the new one.
3. The owner's upgrade of a project no longer refuses the description (the owner runs it).

## Increments

### Increment A — The description and its test

**Outcome:** the module's description meets the workbench's rule, and a test holds it there.
**Dependencies:** none.
**Affected areas:** `package/kb/module.json`, `engine/tests/test_package.py`.
**Steps:**
1. Add the test to `DeclarationTests` and see it fail on the current description of 216 characters.
2. Replace the description with the one under Assumptions.
3. Break the description once to 201 characters and once with a line break, and see the test fail each time.
**Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -m unittest engine.tests.test_package`;
`git diff --stat HEAD -- engine/kb` empty.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-shorten-the-description-of-the-kb-module#A`.

## Verification for the plan as a whole

The increment's verification is the plan's. After the review, its result and review record are written here, and it is committed only
on the owner's word, through `wb run safe-git commit` with the full head it expects, exactly its Affected areas and this plan, and its
`Plan:` trailer.

## Risks and sensitive actions

None identified: a text of the declaration and a test; no engine change.

## Review record

### Increment A, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-04)

Outcome: no blocking finding; 1 exchange.
- **F1: the test did not refuse an empty or blank description, which the workbench refuses (`declarations.py`, its check of a
  description: not blank, at most 200 characters, printable).** Applied: the test also checks that the description is not blank, and a
  break to a description of only spaces is caught by that test alone.

## Deferred work

None.

## Result

### Increment A (committed on 2026-12-04)

- **Changed:** the `description` of `package/kb/module.json` (190 characters, the text under Assumptions); a test in `DeclarationTests`
  of `engine/tests/test_package.py`.
- **Tests first:** the new test failed on the description of 216 characters.
- **Deliberate breaks: 3 of 3 caught** by the new test alone: 201 characters; a line break; only spaces.
- **Verification:** `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -B -m unittest
  engine.tests.test_package`, 196 tests OK; `git diff --stat HEAD -- engine/kb` empty; `git diff --check` clean. A first placement of
  the test split the existing declaration test (a `NameError` in the run); it was moved, and the diff of the test file adds the test only.
- **The workbench's own preview** of the owner's upgrade of `kb-scratch` (`wb preview upgrade`, which changes nothing) no longer refuses
  the description; it stops at the next check, that the package's new hashes are not yet approved on the machine, which is the owner's.
- **Not run:** the upgrade itself (completion criterion 3), which is the owner's.
