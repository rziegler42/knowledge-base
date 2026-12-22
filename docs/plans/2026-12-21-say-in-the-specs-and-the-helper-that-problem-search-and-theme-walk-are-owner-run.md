# Say in the specs and the helper that problem-search and theme-walk are owner-run

Status: Completed
Created: 2026-12-21
Candidate: none (a correction that follows from an increment review: three texts still give the rule that the plan `2026-12-21-open-problem-search-and-theme-walk-to-design-work-at-the-owners-level` replaced)
Specs: knowledge-base.md, library.md

## Goal

The plan `2026-12-21-open-problem-search-and-theme-walk-to-design-work-at-the-owners-level` made `problem-search` and `theme-walk`
owner-run, open to agents only at the level the owner sets for each, and `reading.md` says so in "Assumptions and constraints". Three
texts still give the old rule, that an agent may run only reads, with the two as exceptions the owner allowed:

- `docs/specs/knowledge-base.md`, "Assumptions and constraints", the first bullet, which also says that reconciling the exception with
  the workbench's `knowledge-tools` spec is the owner's to do;
- `docs/specs/library.md`, "Assumptions and constraints", the first bullet;
- `package/kb/helper/kb`, the module's description and the descriptions of `problem_search` and `theme_walk`.

When this plan is done, the three say what `reading.md` says: an agent may run reads that change nothing stored and send nothing out,
and the owner-run commands the module declares, at the level the owner sets for each; the two are owner-run because they send an
agent's text to the owner's model server. What each sends, and where, is unchanged, and the dates on which the owner allowed it stay as
history.

## Scope

- `docs/specs/knowledge-base.md`, the first bullet of "Assumptions and constraints": the rule of what an agent may run reworded as in
  `reading.md`; "Two exceptions, allowed by the owner" reworded as the two owner-run commands, keeping the dates, the plans and what is
  sent where; the sentence that the reconciling is the owner's replaced by the project-workbench side's answer of 2026-12-21, as
  `reading.md` gives it (no module's own spec moves the workbench's boundary, so a call that sends text out is owner-run at the
  owner's level). The rest of the bullet, on the stores the helper writes, is unchanged.
- `docs/specs/library.md`, the first bullet of "Assumptions and constraints": the same rewording, pointing to `knowledge-base.md` as it
  does now.
- `package/kb/helper/kb`: in the module's description, the sentence that calls the two "the two exceptions, which the owner allowed for
  these two commands alone" says they are owner-run, open to agents only at the level the owner sets for each, and the two
  descriptions call each "one of the two owner-run arguments of the helper that send anything out". No code changes.
- `package/kb/module.json`: version 0.1.12, since the package tree changes.
- `engine/tests/test_package.py`: the declaration test pins 0.1.12; a test that the helper's text names the two owner-run and no longer
  calls them exceptions, and that neither spec bullet says an agent may run only reads.

## Non-goals

- Whether `used add`, `news --seen` and the crawl commands become owner-run. That is a decision for the owner, on the todo list.
- Any change to what the two commands send, to where, or to the helper's code.
- Any change under `engine/kb/`, or to `reading.md`, the block or the skills.

## Assumptions and constraints

- Rewording the two specs to match `reading.md` changes no direction: the direction was set by the owner's approval of the plan that
  made the two owner-run, and `reading.md` already records it.
- The helper is outside `engine/kb/`, so the crawl approval stays valid. The package's tree changes, so the owner approves kb 0.1.12
  and upgrades and re-renders the projects that use it.

## Completion criteria

1. Neither spec bullet says an agent may run only reads, and both name the two as owner-run at the owner's level, with the dates kept.
2. The helper's text calls the two owner-run and not exceptions; its code is unchanged.
3. The module declares 0.1.12, the tests pass, `wb verify package --no-harness-required` accepts it, and `wb run code-work check`
   passes.

## Increments

### Increment A — The two specs and the helper's text

**Outcome:** the two specs and the helper say what `reading.md` says about the two commands.
**Dependencies:** none.
**Affected areas:** `docs/specs/knowledge-base.md`; `docs/specs/library.md`; `package/kb/helper/kb` (text only); `package/kb/module.json`;
`engine/tests/test_package.py`.
**Steps:**
1. Write the tests first: the declaration pin at 0.1.12; the helper's text names `problem-search` and `theme-walk` owner-run and does
   not hold "the two exceptions"; neither spec's first bullet of "Assumptions and constraints" holds "may run only reads". See them fail.
2. Reword the two specs and the helper's three descriptions as the scope says.
3. Set the version to 0.1.12.
4. Check that `git diff -- package/kb/helper/kb` changes only text inside the descriptions.

**Verification:** from the repository root, `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W
error::ResourceWarning -m unittest engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`; `wb verify package
--no-harness-required` prints the module at 0.1.12 with no refusal; `wb run code-work check` passes; `git diff --stat -- engine/kb`
shows nothing.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-say-in-the-specs-and-the-helper-that-problem-search-and-theme-walk-are-owner-run#A`.

## Verification for the plan as a whole

The plan has one increment; its verification is the plan's. No wider run: only text, a version and tests change.

## Risks and sensitive actions

- The helper is part of the package: the owner approves kb 0.1.12 before projects can take it, and the upgrade in each project is the
  owner's.

## Review record

Empty until a review is asked for.

## Deferred work

None.

## Result

### Increment A

- Done: the first bullet of "Assumptions and constraints" in `knowledge-base.md` and in `library.md` gives the rule of `reading.md`
  (reads, and the owner-run commands the module declares at the owner's level) and names the two as owner-run, with the dates and
  plans kept and the 2026-12-21 plan added; `knowledge-base.md` gives the project-workbench side's answer in place of the sentence that
  the reconciling was the owner's. The helper's module description and the descriptions of `problem_search` and `theme_walk` call the
  two owner-run; only text inside the descriptions changed. Version 0.1.12. `OwnerRunInTheSpecsAndTheHelperTests` (2 tests) and the
  declaration pin in `engine/tests/test_package.py`.
- Tests first: the two new tests and the pin gave 4 failures before the edits.
- Verification, run as written after the last change: the unittest line ran 317 tests, OK; `wb verify package --no-harness-required`
  printed `kb/kb 0.1.12 declaration 35272c144a40 tree 13712c60e654`; `wb run code-work check` found no problems; `git diff --stat --
  engine/kb` showed nothing.
- Not run: anything wider; only text, a version and tests changed.
- Review: the `reviewer` agent, 1 round of 3, 1 exchange of 6, no blocking finding. Applied: the spec test also checks that the dates
  are kept, and the class names its plan (F3). Deferred to the todo list, both outside the scope: the clause of `library.md` on
  `problem-search --names`, which was there before this plan, does not say that the helper lacks the option (F1); a later line of
  `library.md` still names exceptions to the rule that agent-safe means reads only, for the backup commands and proposals (F2).
- Left for the owner: approving kb 0.1.12 and upgrading and re-rendering the projects that use it.
