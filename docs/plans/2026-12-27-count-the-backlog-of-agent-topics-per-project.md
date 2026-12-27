# Count the backlog of agent topics per project

Status: Completed
Created: 2026-12-27
Candidate: none (a change to the bound of an existing candidate's work, decided by the owner in the record `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project`)
Specs: docs/specs/crawl-topics.md, docs/specs/population.md

## Goal

An agent's add of a crawl topic is refused by the backlog of its own project, not by the backlog of every project's topics, as the
decision `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project` says. A ceiling over all projects stays as the crawl plan's
`max_outstanding`, with a default of 60, and the default of `max_live` rises to 120 to stay above it.

When the plan is done:
- a project with no outstanding topic can add one while other projects hold the 3 days of the old shared backlog;
- `crawl-status` shows each project's backlog in days, beside the count over all projects;
- the text the owner approves with `crawl-approve` says that the backlog is a project's own;
- the agents' `suggest-topics` skill no longer says that the bound is one for the whole library.

## Scope

- `engine/kb/agenttopics.py`: the backlog in `_check_room`, which the add and the renewal of a finished topic both use, counts only
  the outstanding topics of the project that adds, compared as the bound groups projects (`key_of`). The backstops `max_outstanding`
  (over all projects) and `max_per_project` stay as they are. The rate stays the rate over all projects, with its floor and its cap.
  The module docstring's paragraph "The bound" says so.
- `agenttopics.report`: its `backlog` gains, for each project with outstanding topics, its count and its backlog in days. Its
  top-level `outstanding` and `days` stay, as the count and the wait over all projects, and its docstring and that of
  `crawlstatus._agent_store` stop saying that this is what refuses an add.
- `engine/kb/crawlstatus.py`: `by_project` in the backlog changes from `{name: count}` to `{name: {"outstanding": count, "days":
  days}}`, from `report`.
- The refusal at `max_outstanding` gives the wait over all projects; the refusals at `max_per_project` and at the backlog give the
  project's own.
- `engine/kb/crawlplan.py`: the defaults of `max_outstanding` (30 to 60) and `max_live` (60 to 120). The check that `max_live` is not
  under `max_outstanding` stays.
- `engine/kb/agenttopics.py`'s `DEFAULT_BOUND`: the same two defaults.
- `engine/kb/crawlapprove.py`: the sentence under Requests that says when an add is refused names the project's own topics, and
  `max_outstanding` as the ceiling over all projects.
- `docs/specs/crawl-topics.md`: "The bound: a backlog of a few days", the `max_live` (60) of the read side, what `crawl-status`
  shows of the backlog, the acceptance criterion on the backlog, the table of keys, and the list of governing decisions, which gains
  the record of 2026-12-27. `docs/specs/population.md`: the example plan's `[agents]` lines. `engine/README.md`: the paragraph on the
  bound and the paragraph on the backlog in `crawl-status`.
- `engine/kb/requestnews.py`: the comment on `MAX_COUNTED`, which names the old default of `max_outstanding`; the value stays.
- `package/kb/harness/neutral/skills/suggest-topics/SKILL.md`: the paragraph under "4. Add the topic" that says the bound is one for
  the whole library, which also tells the agent to add every topic under its one project name and never another; and the package's
  version in `package/kb/module.json`.

## Non-goals

- A rate per project. The decision rejects it.
- Any change to the read side of the crawl (`for_refill`), which already keeps at most `max_outstanding` outstanding topics and
  `max_per_project` from one project, the oldest added first, then finished ones up to `max_live`.
- The limits that follow `max_outstanding` (the cap on the rate, the topics marked fulfilled in 24 hours, and the new-topic searches
  a day outside the refill): they keep following it, and so rise with its default, as the decision records.
- The value of `requestnews.MAX_COUNTED` (30), the topics whose books are counted in one reply of request news. It bounds the
  reply, whose topics are a project's changed and live ones, finished ones included; that set was never bounded by the backlog, and
  this change does not widen it.
- A guard against a caller that invents project names to reach more backlogs (Risks). The project stays the agent's own claim.
- The owner's crawl plan file. A file that sets `max_outstanding` or `max_live` itself keeps its values; the owner changes them there.
- Upgrading the package in the owner's projects, which is the owner's.

## Assumptions and constraints

- The bound is checked and written in one transaction under the store's lock (`BEGIN IMMEDIATE`), as today; the change only narrows
  which outstanding topics the backlog counts.
- Projects are grouped as the bound groups them today: `key_of(project)`, with no case, spacing or punctuation.
- Engine edits void the crawl's approval, which covers every file under `engine/kb/`. The engine work is built in a worktree, copied
  to main while no crawl run is in progress, and committed through the helper; the owner then runs `crawl-approve` once. The
  approval text itself changes (`crawlapprove.py`), so the owner reads the new sentence when approving.
- The package change is checked by `test_package`, which needs `KB_WORKBENCH_CHECKOUT`.
- **At the defaults, the limit a project meets is `max_per_project`.** The rate's floor gives `start_rate` × `backlog_days` = 15,
  the same as `max_per_project`, and `max_per_project` is checked first. So at the defaults a project may hold 15 outstanding topics
  whatever the others hold, and the per-project backlog refuses first only when `max_per_project` is set above it. The tests use a
  bound with `max_per_project` above `start_rate` × `backlog_days`, so that each check is seen to refuse on its own.
- The decision record and this plan are committed together before work starts, so that the specs that cite the record in A point to
  a tracked file.

## Completion criteria

1. An add from a project with no outstanding topic succeeds when the other projects' outstanding topics alone would pass the old
   shared backlog, and is refused when its own project's would pass `backlog_days`; shown by tests in `test_agenttopics`.
2. A renewal that makes a finished topic outstanding again is checked against its own project's backlog; shown by a test.
3. `max_outstanding` still refuses an add over all projects, and `max_per_project` still refuses one from one project; shown by the
   existing tests, still passing, and a test of the ceiling with several projects.
4. The defaults are `max_outstanding` 60 and `max_live` 120, in `crawlplan` and in `DEFAULT_BOUND`; shown by `test_crawlplan`.
5. `crawl-status` shows each project's count and backlog in days; shown by `test_crawlstatus`.
6. The approval text names the project's own backlog and the ceiling; shown by `test_crawlapprove`.
7. The `suggest-topics` skill says the backlog is the project's own, and the package version is raised; shown by `test_package`.

## Increments

### Increment A — The backlog counts the adding project's topics only

**Outcome:** `_check_room` refuses by the adding project's own backlog, under the unchanged backstops; `report` and `crawl-status`
show each project's backlog; the defaults of `max_outstanding` and `max_live` are 60 and 120; the approval text and the specs say so.
**Dependencies:** none.
**Affected areas:** `engine/kb/agenttopics.py`, `engine/kb/crawlplan.py`, `engine/kb/crawlstatus.py`, `engine/kb/crawlapprove.py`,
`engine/tests/test_agenttopics.py`, `engine/tests/test_crawlplan.py`, `engine/tests/test_crawlstatus.py`,
`engine/tests/test_crawlapprove.py`, `engine/kb/requestnews.py` (a comment), `docs/specs/crawl-topics.md`,
`docs/specs/population.md`, `engine/README.md`.
**Steps:**
1. Write the tests first and see them fail:
   - in `test_agenttopics`, with a bound whose `max_per_project` is above `start_rate` × `backlog_days`: with other projects'
     outstanding topics past the old shared backlog, an add from a third project succeeds; with its own project's past
     `backlog_days`, and under `max_per_project`, it is refused with its project's backlog in days; a project name in another case
     or spacing counts as the same project; a renewal of a finished topic is checked against its own project's backlog; at a ceiling of
     `max_outstanding` over several projects, an add is refused although its project's own backlog has room, and that refusal gives
     the wait over all projects;
   - in `test_agenttopics` and `test_crawlstatus`: `report`'s backlog gives each project's count and days;
   - in `test_crawlplan`: the defaults 60 and 120;
   - in `test_crawlapprove`: the sentence on the bound.
2. In `_check_room`, compute the backlog as the adding project's outstanding topics, with the new one, over the rate. Keep the checks
   against `max_outstanding` and `max_per_project` first, as today. Update the module docstring's paragraph "The bound".
3. In `report`, add each project's outstanding count and days; in `crawlstatus`, carry them in `by_project`.
4. Change the defaults in `crawlplan.py` and in `DEFAULT_BOUND`.
5. Change the approval sentence in `crawlapprove.py`.
6. Update `docs/specs/crawl-topics.md`, `docs/specs/population.md` and `engine/README.md`, marking the owner's decision of 2026-12-27.
**Verification:** from the root of the worktree,
`KB_CONFIG_DIR=<an empty config folder> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_agenttopics engine.tests.test_crawlplan engine.tests.test_crawlstatus engine.tests.test_crawlapprove engine.tests.test_discover engine.tests.test_crawlrefill engine.tests.test_requestnews`,
and `wb run code-work check`. `test_discover`, `test_crawlrefill` and `test_requestnews` are run because they read the bound and its
defaults (the new-topic search cap and the counted topics).
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-27-count-the-backlog-of-agent-topics-per-project#A`.

### Increment B — Tell the agents that the backlog is their project's own

**Outcome:** the `suggest-topics` skill says that the backlog is counted per project, under a ceiling over all projects, and the
package's version is raised.
**Dependencies:** A.
**Affected areas:** `package/kb/harness/neutral/skills/suggest-topics/SKILL.md`, `package/kb/module.json`,
`engine/tests/test_package.py`.
**Steps:**
1. Change the test's expected phrases in `test_package` for the paragraph under "4. Add the topic", and its expected package
   version, and see them fail.
2. Rewrite that paragraph: the backlog is the project's own, an add may still be refused with a wait, and a ceiling over all
   projects can refuse one too; add every topic under the one name of the project you work in, never another; still add one topic
   for each gap and no more.
3. Raise the package's version in `module.json` by one patch.
**Verification:** from the root of the worktree,
`KB_CONFIG_DIR=<an empty config folder> KB_WORKBENCH_CHECKOUT=<the workbench checkout> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_package`,
and `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-27-count-the-backlog-of-agent-topics-per-project#B`.

## Verification for the plan as a whole

A's recorded run stands unless B changes its files; B changes only the package and its test, so A's line is not rerun. After the
copy to main and the owner's `crawl-approve`, the owner's next add of a topic for a project shows the bound live; no run is made for
it by the agent.

## Risks and sensitive actions

- **More text goes out.** At the new default ceiling, up to 60 topics may be outstanding, and up to 60 new-topic searches a day may
  go out outside the refill, twice today's. Each topic passes the same checks before it is stored and again when the crawl reads it.
- **A longer total wait.** Several busy projects can hold a backlog over 3 days in all. The ceiling bounds it; the owner lowers
  `max_outstanding` in the crawl plan to tighten it.
- **A project's name is a claim, and it now picks the backlog.** Today one caller is held to the shared backlog whatever names it
  uses. After the change, a caller that varies `--project` on each add, such as an agent steered by text it read, can fill the
  ceiling of 60 alone and send up to 60 new-topic searches a day, shutting other projects out. The ceiling still bounds it, the
  topics pass the same checks, and the owner removes topics with `crawl-topic remove`. B tells agents never to vary the name. A
  guard against invented names is left out (Non-goals) and recorded for the owner to decide.
- **The owner's crawl plan file.** A file that sets `max_live` alone, under 60, would be refused once the default
  `max_outstanding` is 60 (`max_live` may not be under it), and the crawl would not run until the file is changed. The owner checks
  the file before running `crawl-approve`.
- **The crawl's approval.** Copying A to main voids the approval until the owner runs `crawl-approve`; the copy is made while no run
  is in progress, and the loop refuses runs until the owner approves.
- **The package.** B changes what agents are told; the owner upgrades the package in each project, as for every package change.

## Review record

- **Reviewer:** the project's `reviewer` agent, one round of 3, on the whole plan, before approval. No blocking finding.
- **Applied:**
  - at the defaults `max_per_project` refuses before the per-project backlog can, so the tests use a bound that separates them, and
    Assumptions says so;
  - a project's name is a claim that now picks the backlog: named in Risks, and B tells agents never to vary it;
  - places missed by the scope: four more in `crawl-topics.md`, one more in `engine/README.md`, the comment in `requestnews.py`, the
    docstrings of `report` and `_agent_store`, the new shape of `by_project`, and what each refusal reports;
  - B's test step names the version assertion too;
  - the reason given for leaving `MAX_COUNTED` was wrong, and is corrected;
  - a crawl plan file that sets `max_live` alone under 60 would be refused: named in Risks;
  - the decision record is committed with this plan, before the specs cite it.
- **Rejected:** none.
- **Left for the owner:** the approval; whether to add a guard against invented project names.

## Deferred work

- A guard against a caller that invents project names to reach more backlogs, such as a limit on new project names a day like the
  one request news has. Left for the owner to decide.

## Result

### Increment A

- **What was done:**
  - `engine/kb/agenttopics.py`:
    - `_check_room` checks the ceiling over all projects first, then `max_per_project`, then the adding project's own backlog: its
      outstanding topics, with the new one, over the rate over all projects;
    - the ceiling's refusal gives the wait over all projects in days, and the other two give the project's own;
    - `report` adds `by_project`, each project's count and backlog in days, keyed by `key_of`;
    - `DEFAULT_BOUND` and the module docstring's paragraph "The bound" were updated.
  - `engine/kb/crawlplan.py`: the defaults of `max_outstanding` (60) and `max_live` (120), and the comments on `backlog_days` and
    `max_outstanding`. The last comment was a finding of A's review.
  - `engine/kb/crawlstatus.py`: `by_project` carries `report`'s figures under each project's name, as `{"outstanding", "days"}`;
    `_agent_store`'s docstring says what refuses an add.
  - `engine/kb/crawlapprove.py`: the Requests sentence says the backlog is a project's own, and names the ceiling over all projects.
  - `engine/kb/requestnews.py`: the comment on `MAX_COUNTED`.
  - `docs/specs/crawl-topics.md`, `docs/specs/population.md` and `engine/README.md`: every place the plan names, with the owner's
    decision of 2026-12-27 marked.
- **Tests:**
  - `test_agenttopics`: a new class, `PerProject`, with 6 tests, on a bound with `max_per_project` above `start_rate` ×
    `backlog_days`;
  - `test_crawlapprove`: a test of the approval sentence;
  - `test_crawlplan` and `test_crawlstatus`: the new defaults and the new shape of `by_project`.
  - Before the code changed:
    - 5 of the 6 `PerProject` tests failed, refused by the shared backlog;
    - the sixth, a project name in another case or spacing, passed on the old code as well, because its store holds only that
      project's topics. Under the new code it checks the grouping;
    - the approval test, the defaults test and two `crawl-status` tests failed.
- **Verification as run:** from the root of the worktree at `2e98aa3` plus this change:
  `KB_CONFIG_DIR=<an empty config folder> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_agenttopics engine.tests.test_crawlplan engine.tests.test_crawlstatus engine.tests.test_crawlapprove engine.tests.test_discover engine.tests.test_crawlrefill engine.tests.test_requestnews`
  gave "Ran 1207 tests in 27.660s / OK". `wb run code-work check` found no problems. After the review's comment fix,
  `test_crawlplan` was run again: OK.
- **Not run:** `test_crawlfetch`, which reads `DEFAULT_BOUND` for a single add.
- **Review:** the project's `reviewer` agent, one round of 3. No blocking finding.
  - Applied: the stale comment on `backlog_days` in `crawlplan.py`.
  - Noted, no change: the case-and-spacing test cannot tell the old rule from the new one. It still checks the grouping that the new
    rule needs.

### Increment B

- **What was done:** `package/kb/harness/neutral/skills/suggest-topics/SKILL.md`:
  - in step 4, the paragraph on the bound says:
    - the backlog is the agent's own project's, and other projects' topics do not count against it;
    - a ceiling over all the owner's projects can refuse an add too;
    - the agent adds every topic under the one name of the project it works in, never another;
    - it still adds one topic for each gap;
  - step 4's bullet on a refusal says which limit the refusal names and whose wait it gives, and forbids a retry under another
    project name;
  - from the review, step 3 says that a renewal counts in the backlog of the project that last added the topic. That sentence lies
    outside the paragraph B's step 2 names, and serves B's outcome.
  - `package/kb/module.json`: version 0.1.15.
- **Tests:** in `test_package`, the step-4 test was adjusted, there is a new test of the per-project wording (steps 3 and 4), and the
  version test was updated. Before the skill and version changed, the new wording test and the version test failed.
- **Verification as run:** from the root of the worktree at `b6529af` plus this change, after the review's edits:
  `KB_CONFIG_DIR=<an empty config folder> KB_WORKBENCH_CHECKOUT=<the workbench checkout> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_package`
  gave "Ran 316 tests / OK". `wb run code-work check` found no problems.
- **Review:** the project's `reviewer` agent, one round of 3. No blocking finding. Both of its findings were applied:
  - the refusal bullet described the figures loosely;
  - step 3 did not say whose backlog a renewal counts in.

### The plan as a whole

A's recorded verification stands, since B changed only the package and its test. The owner's next steps:
- `crawl-approve` after the copy to main, having checked the crawl plan file's `max_outstanding` and `max_live`;
- upgrading the package to 0.1.15 in their projects.
