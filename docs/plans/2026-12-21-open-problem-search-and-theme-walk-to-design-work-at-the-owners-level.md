# Open problem-search and theme-walk to design work at the owner's level

Status: Completed
Created: 2026-12-21
Candidate: useful-sources#library-in-design-work
Specs: reading.md, card.md, theme-walk.md

## Goal

The workbench's drafting skills (release `7d10379` of project-workbench) allow a knowledge module's reads that change no stored content
and send nothing off the machine, and the owner-run commands the module itself declares and its policy names, at the level the owner
sets for each. Its knowledge-tools rule makes a command that can send content to a service owner-run, and the project-workbench side
answered on 2026-12-21 that no module's own spec can move that boundary (recorded in the Result of plan
`2026-12-21-name-the-kb-calls-design-work-may-make-and-stop-when-the-library-is-missing`, which this plan replaces). When this plan is
done the kb module declares `problem-search` and `theme-walk`, the two calls that send an agent's text to the owner's model server, as
owner-run, each offering the level `none`; the policy block names, call by call, what a drafting task may run and what it makes after
the task; and an agent that finds no library on its machine, or a command not open at the owner's level, says so once and stops asking.
Once the owner has set the two to `none` and re-rendered, agents use them as today in every task, drafting included. The plan
`2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding` stays `In Progress`; its Increment B, the real session, counts
what this plan opens.

## Scope

- In `package/kb/module.json`: `owner` lists `problem-search` and `theme-walk`, and `levels` maps each to `["none"]`. No argument offers
  `ask`, so no `preview` argument is declared. Every other argument stays as it is. Module version 0.1.10.
- In the policy block:
  - the reads a drafting task may run, each named in full: `wb run kb search`, `wb run kb read`, `wb run kb read-start`,
    `wb run kb compare`, `wb run kb card` and `wb run kb news --project '<project>'`;
  - the two owner-run calls a drafting task may run, at the level `wb settings` prints for each, as the drafting skill says:
    `wb run kb problem-search` and `wb run kb theme-walk`; at `none` run it, at any other reading it is not allowed;
  - the calls a drafting task does not make, made after it: `wb run kb used add` and
    `wb run kb news --project '<project>' --seen '<cursor>'`, which write a record, and every `wb run kb crawl-topic` and
    `wb run kb crawl-work` call, whatever its action (`list`, `books`, `add`, `renew`, `fulfill`), through `suggest-topics` or
    `ask-for-a-paper`: `add` reaches search services outside the owner's network, `renew` and `fulfill` write the crawl's state, and the
    reads `list` and `books` serve only a request, so they go with it;
  - when they are made: the drafting task ends with the drafting skill's last step (the owner's approval, or the owner's word on what was
    handed over), not when its document is written. The agent's report to the owner lists, under one heading, the used notes and the
    requests to the crawl the work calls for, or says that none is called for and why. Once the skill's last step is done, and before any
    other work, the agent makes them (`wb run kb used add` for each book whose passage it read, as step 7 of `find-a-passage` says when
    the work is settled), marks the news seen, and says which it made;
  - the rule of the missing library and of a closed command (below).
- In the five kb skills:
  - the paragraph of counts: the request to the crawl and the used note move to after the drafting task (at most 1 topic and 3 papers,
    for gaps the drafting found), and in a drafting task the paragraph overrides the news section of the skill: tell the user what the
    first reply holds, and mark it seen, and read a further page, after the task;
  - one sentence of the missing library, in the same words in each skill and outside the paragraph of counts, since it holds in every
    task. It replaces each skill's sentence on a refusal because of the helper's settings (`find-a-passage` step 6, and the pointer to
    it in its step 7; `pose-a-problem` step 3; `suggest-topics` step 1; `walk-from-themes` step 2, whose sentence is split so that its
    own case of a missing weave or theme vectors keeps its words) and is added to `ask-for-a-paper`: when the helper says it is refused
    because of its settings (a missing or wrong settings file, a launcher, an engine), as on a machine that holds no library, tell the
    owner once what it said, make no other library call for the rest of the task, go on with the work without the library, and do not
    try another way to reach it;
  - in `pose-a-problem` and `walk-from-themes`, one sentence that the command is owner-run and open to agents only at the level the
    owner sets: when it is refused because it is not open, or the harness denies the call, tell the owner once, make no other call of it
    for the rest of the task, and go on with the other kb skills.
- In `reading.md`: "In design work" says what a drafting task runs, what it makes after, and the two rules above; "Failure and safety"
  gains one **[proposed]** statement that `problem-search` and `theme-walk` are owner-run with the level `none` offered, because they
  send an agent's text to the owner's model server and the workbench's knowledge-tools rule makes such a command owner-run. The
  [agreed] and [proposed] statements already there are not changed: they describe where kb's calls go, not what the workbench lets an
  agent run.
- In `reading.md`, "Assumptions and constraints": the first two items are reworded so the spec states one rule. An agent may run
  reads that change nothing stored and send nothing out of the machine, and the owner-run commands the module declares at the level the
  owner sets; `problem-search` and `theme-walk` are of the second kind. The exception the second item records stays as the module's
  description of where its calls go, with the project-workbench side's answer of 2026-12-21 that it does not move the workbench's
  boundary. The network and data limits it states are kept.
- In `card.md` (the `kb` helper's `problem-search`) and `theme-walk.md` (the helper's `theme-walk`): one clause each, that the command is
  owner-run and open to agents at the level the owner sets.
- In `README.md` (its lines on the helper's arguments that send out, and the line that an agent is allowed only reads) and
  `engine/README.md` (the line that `problem-search` is one of the two arguments that send anything out): those sentences are already
  wrong and are corrected, not only extended. What each argument sends, as the helper's own text says: `problem-search` and `theme-walk`
  send the agent's text to the owner's model server; `crawl-topic add` sends a topic's text to the model and, through the crawl, to
  search services outside; `crawl-work add` sends an identifier or a title to outside services; and an agent may write records (`used
  add`, `news --seen`, the crawl requests). They also say that `problem-search` and `theme-walk` are owner-run, that the owner sets
  `wb run kb problem-search` and `wb run kb theme-walk` to `none` in the personal settings and then re-renders each project, on each
  machine, and that until then agents are refused them in every task. They give the owner's steps for each project in order: approve
  the new kb package; upgrade both kb and the workbench there (a workbench release that holds the owner-run clause of the drafting
  sentence, or the drafting skills allow reads only); set the two keys to `none`, once per machine, since the personal settings are one
  file shared by every project on it; re-render that project; and see `wb check` say the rendering is current. The design-work line of
  `README.md` says the same in short.
- The block and the two skills tell an agent to run each of the two owner-run commands as one simple command, with its free text in
  single quotes, and not to name their words in another command, as the workbench's command gate reads every call for a relaxed key's
  words. No paragraph or list item that names either command says "never run", "do not run" or "don't run", which the workbench's drift
  check flags; "it is not allowed" is the form used.

## Non-goals

- Making any other kb command owner-run (`used`, `news`, `crawl-topic`, `crawl-work`): a question of its own, on the owner's list, with
  the accepted decisions `2026-12-04-agents-add-crawl-topics-within-a-bound` and `2026-12-17-agents-ask-for-a-specific-work-within-a-bound`.
  The project-workbench side confirmed on 2026-12-21 that by its knowledge-tools rule, which classes a command by what it does and not
  when it runs, `used add`, `news --seen`, the crawl requests and the crawl's `renew` and `fulfill` should be owner-run; moving them to
  after a drafting task does not meet that rule. This is a known difference, left as it is by the owner's choice of 2026-12-21.
- The level `ask` and a `preview` argument: not needed while both offer only `none`.
- Setting the levels or running `wb rerender`: the owner's acts.
- Changing the statements of "Failure and safety" that are already there, the vendor cloud one of them allows included.
- The workbench's sentence and its knowledge-tools rule: project-workbench's.
- A library host that machines without the library can reach (`library.md`, "The host and its clients").
- Any change under `engine/kb/`, or to the helper.

## Assumptions and constraints

- The module contract lets `levels` map an `owner` argument to `["none"]` with no `preview`; the launcher reads the level of the key
  `wb run kb <argument>`, which starts at `block`; a level the owner sets holds only once the harness has been re-rendered since
  (`module-contract.md` of project-workbench, `commands[].levels`; `command-permissions.md`, the levels of an owner-run argument; read
  2026-12-21). A level holds for every task, not only drafting.
- The drafting skills of release `7d10379` carry the clause for owner-run commands; a project needs that release for drafting to use
  them.
- The change to the declaration needs the owner's new approval of the kb package; the declaration hash covers `owner` and `levels`, and
  the owner reads the declaration before approving and before setting a level.
- The refusal for a missing library is the helper's own (`there is no ~/.config/knowledge-base/helper.json; ...`); the rule names what
  it means, not its exact words. On a machine without the library an agent may first meet a refusal from the workbench's launcher or a
  harness rule; the block's rule that a search is never a gate covers it.
- The block writes each kb call in full and also names `wb settings`, and no owner-only command: the owner's step of re-rendering is
  given in the two READMEs, not to agents. The test of the block's quoted spans allows `wb settings` besides `wb run kb` commands and the
  kb and drafting skills.
- Nothing under `engine/kb/` changes, so the crawl approval stays valid; `engine/README.md` is outside it.

## Completion criteria

1. `package/kb/module.json` declares version 0.1.10, `owner` of exactly `problem-search` and `theme-walk`, `levels` mapping each to
   `["none"]`, and no `preview`; `wb verify package --no-harness-required` accepts it.
2. The block names the six reads, the two owner-run calls with the level rule, the calls made after a drafting task and when they are
   made, and the rule of the missing library and of a closed command.
3. The five kb skills hold the new paragraph of counts in the same words and the sentence of the missing library in the same words
   outside it, with no earlier settings sentence left; `pose-a-problem` and `walk-from-themes` hold the sentence of a closed command.
4. `reading.md`, `card.md`, `theme-walk.md`, `README.md` and `engine/README.md` say what the scope gives; a test reads each.
5. The tests of `engine/tests/test_package.py` and `engine.tests.test_crawlschedule.TheReadme` pass, and `wb run code-work check` passes.

## Increments

### Increment A — The two commands owner-run at `none`, the calls of a drafting task, and the two rules

**Outcome:** criteria 1 to 5 hold.
**Dependencies:** none.
**Affected areas:** `package/kb/module.json`; `package/kb/files/blocks/policy.md`; the five `package/kb/harness/neutral/skills/*/SKILL.md`;
`engine/tests/test_package.py`; `docs/specs/reading.md`, `card.md`, `theme-walk.md`; `README.md`; `engine/README.md`.
**Steps:**
1. Write the tests first, in `engine/tests/test_package.py`:
   - the declaration test pins version 0.1.10, `owner` of the two arguments, their `levels` of `["none"]` and no `preview`;
   - `DesignWorkBlockTests` checks that the block names each of the six reads, the two owner-run calls with the level rule, `wb run kb used
     add`, the news marked seen and every `wb run kb crawl-topic` and `wb run kb crawl-work` call as made after a drafting task, when
     they are made and what the report names, and the rule of the missing library and of a closed command; its check of quoted spans
     allows `wb settings` besides what it allows today; its check of the two rules that hold wherever the skills are
     used is kept or rewritten to agree with the text;
   - the paragraph of counts the five skills share is the new one; each skill holds the sentence of the missing library outside it; no
     skill holds the earlier settings sentence (its words "a launcher, an engine), stop and tell the owner") or "a refusal because of
     the helper's settings stops you"; the case of a missing weave or theme vectors in `walk-from-themes` keeps its own words;
     `pose-a-problem` and `walk-from-themes` hold the sentence of a closed command; no paragraph or list item of the block or a skill
     that names `problem-search` or `theme-walk` holds "never run", "do not run" or "don't run";
   - `reading.md` "Assumptions and constraints" (no longer "an agent may run only reads"), "In design work" and "Failure and safety", `card.md`, `theme-walk.md`, `README.md` and `engine/README.md` say what the
     scope gives.
   See them fail.
2. Change the declaration and the version.
3. Change the block and the five skills.
4. Change the specs, the new statements marked **[proposed]**, allowed by the owner's approval of this plan, and the two READMEs.

**Verification:** from the repository root, `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W
error::ResourceWarning -m unittest engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`; `wb verify package
--no-harness-required` prints the module at 0.1.10 with no refusal; `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-21-open-problem-search-and-theme-walk-to-design-work-at-the-owners-level#A`.

## Verification for the plan as a whole

The plan has one increment; its recorded verification is the plan's. The checks of plan
`2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding` Increment A that this plan changes (the declaration, the block,
the counts) are rewritten in step 1 and rerun by the same line.

## Risks and sensitive actions

- **The two commands are closed until the owner opens them.** After a project upgrades to 0.1.10, and until the owner sets
  `wb run kb problem-search` and `wb run kb theme-walk` to `none` and runs `wb rerender` there, agents in that project are refused
  meaning search and the walk in every task, on every machine whose settings the workbench reads. The other kb skills go on; the new
  sentence keeps an agent from retrying.
- **What `none` opens.** At `none` the two run on any agent's call with no stop, as today: the text goes to the owner's model server, over
  plain HTTP on the owner's network, and the rule of general words is the guard.
- **A new package approval**, for a declaration whose hash covers `owner` and `levels`.
- **The block reaches the `AGENTS.md` of every project that installs or upgrades kb**, by the owner's upgrade.

## Review record

Before approval, at the owner's request: the `reviewer` agent, a check of the workbench assumptions by the project-workbench session,
then codex through the review engine.

- **Reviewer agent (model not reported), 2 rounds of 3, 2 exchanges of 6; converged with no blocking finding.**
  - Round 1, blocking, applied: a drafting task ended when its document was written, which put the used note and the crawl requests
    inside the drafting skill's steps; it now ends with the skill's last step, the report lists what the work calls for, and they are
    made after. Not blocking, applied: the block names no owner-only command; the README sentences on what sends out are corrected, not
    extended; a harness denial counts as a refusal for the closed-command rule.
  - Round 2: none blocking.
- **The project-workbench session** (asked by the owner's leave, read only): the levels of `["none"]` with no preview, the launcher, the
  drafting sentence and the refusal at `block` hold as planned. Applied: the owner's steps in full, the upgrade of the workbench included
  and the settings once per machine; the drift check's phrases avoided, with a test; the gate's form of a command. Its one difference,
  that the other kb commands should be owner-run by its rule, is recorded as a non-goal by the owner's choice.
- **Codex through the review engine, `gpt-5.6-terra`, profile `standard`.** A first try refused before a round, `reply_too_large`, no
  round spent; the owner said to try once more. Round 1 of 3: R1-F2 applied, the spec's section on assumptions is reworded so it states
  one rule; R1-F1 rejected, it asks to make the other kb commands owner-run or drop the agent's post-task calls, which the owner chose on
  2026-12-21 to leave as their own question (Non-goals). Round 2: no findings, verdict `no_meaningful_changes`, converged.
- Left for the owner: the known difference with the workbench's rule for the other kb commands (on the owner's list), and the owner's
  steps per project and machine.

## Deferred work

- Whether `used`, `news`, `crawl-topic` and `crawl-work` become owner-run too: on the owner's list.
- A library host reachable from the owner's other machines, if the owner wants the library there.

## Result

**Increment A, done on 2026-12-21 (the owner said to implement all).**

- What was done:
  - `module.json` is at 0.1.10 and declares `owner` `problem-search` and `theme-walk`, with `levels` `["none"]` each and no `preview`.
  - The policy block names the six reads, the two owner-run calls at the level `wb settings` prints, and the calls made after a
    drafting task, with when they are made and what the report lists. It also gives the rule of the missing library and of a closed
    command, and says those two hold in every task.
  - The five skills share the new paragraph of counts and carry the missing-library sentence in place of their settings sentences.
    `walk-from-themes` keeps its case of a missing weave. `pose-a-problem` and `walk-from-themes` carry the closed-command sentence.
  - `reading.md` ("Assumptions and constraints", "In design work", "Failure and safety"), `card.md`, `theme-walk.md`, `README.md` and
    `engine/README.md` are changed as the scope says.
- Verification, run from the repository root at base b9f6c7f:
  - `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W error::ResourceWarning -m unittest
    engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`: before the change the new tests failed (22 failures); after
    it, 312 tests OK, and again after the review fixes.
  - `wb verify package --no-harness-required`: `kb/kb 0.1.10 declaration 30ec9ccdd0f8 tree 62238dd6d6dd`.
  - `wb run code-work check`: 147 plans, no problems.
- Not run: anything wider. No test checks what the launcher does at run time; that needs the owner's upgrade and re-render.
- Review: the `reviewer` agent, 1 round of 3, 1 exchange of 6, no blocking finding.
  - Applied:
    - `engine/README.md` now gives the owner's steps and the records an agent writes;
    - the block says the two rules hold in every task;
    - the block names the books of a topic;
    - a stale sentence of `reading.md` on the workbench's opening is updated;
    - a stray blank line is removed.
  - Deferred, on the owner's list: two other specs (`knowledge-base.md`, `library.md`) still call the two commands exceptions to
    agent-safe reads; and the helper's docstring keeps the older wording, since the plan left the helper out.
- Nothing under `engine/kb/` changed, so the crawl approval stays valid.
- Left for the owner, in each project that uses kb:
  1. Approve the kb package at 0.1.10.
  2. Upgrade kb and the workbench.
  3. Set the two keys to `none`, once per machine.
  4. Re-render the project.
  5. See `wb check` say the rendering is current.
