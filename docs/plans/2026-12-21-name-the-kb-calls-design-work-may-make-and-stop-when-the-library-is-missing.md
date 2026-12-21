# Name the kb calls design work may make, and stop when the library is missing

Status: Superseded
Created: 2026-12-21
Candidate: useful-sources#library-in-design-work
Specs: reading.md

## Goal

The workbench's drafting skills allow a knowledge module's searches and reads that change no stored content and send nothing off the
machine, "as its policy gives them". This project's spec already treats the owner's own library host as inside the machine boundary of
that rule (`reading.md`, "Failure and safety", [agreed]). When this plan is done the kb policy block cites that exception, stated for the
library as it runs today, and names call by call the kb calls a drafting task may make: the word search, the reads, the card, the
meaning search, the walk and the news, each of which changes no stored content. Calls that write a record or reach services outside the
owner's network (a used note, marking the news seen, a request to the crawl) are named as not made inside a drafting task and are made
after it. An agent that finds no library on the machine it works on says so once and makes no other library call for the rest of the
task. No kb command changes how it is declared or run. The plan `2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding`
stays `In Progress`; its Increment B, the real session, counts what this plan names.

## Scope

- In `reading.md`, "Failure and safety": one new statement, marked [agreed] as the owner's decision of 2026-12-21 and allowed by the
  approval of this plan, that states the exception for the library as it runs today: the helper runs the engine on the machine that
  holds the library, and the engine's calls to the owner's model server, on another of the owner's own machines on the owner's network,
  count as inside the machine for the rule on agent-safe reads; a vendor cloud does not. The two [proposed] statements there are left as
  they are. This is a change of direction of the spec and needs the owner's word, given by the approval of this plan.
- In the policy block:
  - the exception, cited from the spec of the kb library ("Failure and safety"), in the words of that new statement;
  - the calls a drafting task may make, each named in full: `wb run kb search`, `wb run kb read`, `wb run kb read-start`,
    `wb run kb compare`, `wb run kb card`, `wb run kb problem-search`, `wb run kb theme-walk`, and `wb run kb news --project '<project>'`;
  - the calls a drafting task does not make, made after it: `wb run kb used add` and `wb run kb news --project '<project>' --seen '<cursor>'`,
    which write a record, and every `wb run kb crawl-topic` and `wb run kb crawl-work` call, whatever its action (`list`, `books`,
    `add`, `renew`, `fulfill`), through `suggest-topics` or `ask-for-a-paper`: `add` reaches search services outside the owner's network,
    `renew` and `fulfill` write the crawl's state, and the reads `list` and `books` serve only a request, so they go with it. The block
    names these two commands as wholes, so no crawl call is left unclassified;
  - when a drafting task ends: when the drafting skill's own steps end, that is when its document is written, and before the agent
    reports it to the owner. In that same turn, once the skill's steps are done and before the report, the agent runs
    `wb run kb used add` for each book whose passage it read, marks the news seen, and makes any request to the crawl the drafting found
    a gap for; the report names the used notes made, or says that none was made and why. The work is not reported done without them;
  - the rule of the missing library (below).
- In the five kb skills:
  - the paragraph of counts: the request to the crawl and the used note move to after the drafting task (at most 1 topic and 3 papers,
    for gaps the drafting found), and in a drafting task the paragraph overrides the news section of the skill: tell the user what the
    first reply holds, and mark it seen, and read a further page, after the task;
  - the rule of the missing library, in one sentence that replaces each skill's sentence on a refusal because of the helper's settings
    (`find-a-passage` step 6, and the pointer to it in its step 7; `pose-a-problem` step 3; `suggest-topics` step 1; `walk-from-themes`
    step 2, whose sentence is split so that its own case of a missing weave or theme vectors keeps its words) and is added to
    `ask-for-a-paper`: when the helper says it is refused because of its settings (a missing or wrong settings file, a launcher, an
    engine), as on a machine that holds no library, tell the owner once what it said, make no other library call for the rest of the
    task, go on with the work without the library, and do not try another way to reach it. The rule holds in every task and sits outside
    the paragraph of counts, which holds only in drafting.
- In `reading.md`, "In design work": the calls a drafting task may make and why, the calls made after it, and the rule of the missing
  library. In `README.md`, the module's description says the same in a line.
- The kb module version 0.1.10, its declaration otherwise unchanged.

## Non-goals

- Making any kb command owner-run or giving it a level: the owner chose on 2026-12-21 to rely on the recorded exception.
- Changing the two [proposed] statements of "Failure and safety", including the vendor cloud they allow for: left for the owner.
- The workbench's sentence in the drafting skills, and its knowledge-tools rule: project-workbench's.
- A library host that machines without the library can reach (`library.md`, "The host and its clients"): not built, and a project of its
  own.
- Any change under `engine/kb/`, or to the helper.

## Assumptions and constraints

- **The workbench side's reading.** The plan relies on the drafting sentence's "as its policy gives them" letting the kb policy say that
  a call reaching the owner's model server is inside the machine under the module's recorded exception. Project-workbench's plan
  `2026-12-21-knowledge-search-calls-the-owners-servers` keeps the knowledge-tools rule unchanged and opens owner-run commands at a level
  instead, which points to a stricter reading. So before Increment A starts, the owner asks the project-workbench side whether the kb
  policy may name `problem-search` and `theme-walk` that way, and records the answer in this plan's Result. If the answer is no, this
  plan stops and the owner chooses again; the word search, the reads, the card and the news need no exception and are covered either way.
- Every call named for a drafting task changes no stored content: `news` without `--seen` changes nothing (helper docstring).
- The refusal for a missing library is the helper's own (`there is no ~/.config/knowledge-base/helper.json; ...`); the rule names what
  it means, not its exact words. On a machine without the library an agent may first meet a refusal from the workbench's launcher; the
  block's rule that a search is never a gate covers it.
- The block writes each call in full, so the test that its quoted spans are only `wb run kb` commands and kb or drafting skills holds,
  and cites the spec without quoting a file name.
- Nothing under `engine/kb/` changes, so the crawl approval stays valid. The new version needs the owner's approval of the kb package.

## Completion criteria

1. `reading.md` "Failure and safety" holds the new [agreed] statement, and its two [proposed] statements are unchanged.
2. The block cites the exception, names the eight calls of a drafting task and those made after it (the used note, the news marked
   seen, and every call of the two crawl commands), and gives the rule of the missing
   library.
3. The five kb skills hold the new paragraph of counts in the same words, and the sentence of the missing library in the same words
   outside it; no sentence that a settings refusal stops the work is left.
4. "In design work" and `README.md` say so; a test reads each.
5. `package/kb/module.json` declares version 0.1.10 and nothing else changes in it; `wb verify package --no-harness-required` accepts it.
6. The tests of `engine/tests/test_package.py` and `engine.tests.test_crawlschedule.TheReadme` pass, and `wb run code-work check` passes.

## Increments

### Increment A — The calls of a drafting task, the calls after it, and the rule of the missing library

**Outcome:** criteria 1 to 6 hold.
**Dependencies:** the owner's answer from the project-workbench side, recorded in this plan's Result (Assumptions, first item).
**Affected areas:** `docs/specs/reading.md`; `package/kb/files/blocks/policy.md`; the five `package/kb/harness/neutral/skills/*/SKILL.md`;
`package/kb/module.json` (version); `engine/tests/test_package.py`; `README.md`.
**Steps:**
1. Write the tests first, in `engine/tests/test_package.py`:
   - `reading.md` "Failure and safety" holds the new statement marked [agreed], naming the owner's own machines and excluding a vendor
     cloud, and its two [proposed] statements are unchanged;
   - `DesignWorkBlockTests` checks that the block cites the exception, names each of the eight calls, and names `wb run kb used add`, the
     news marked seen, and every `wb run kb crawl-topic` and `wb run kb crawl-work` call as made after a drafting task, and gives the rule of the missing library; its check that every quoted span is a `wb run kb` command or a kb or
     drafting skill stays; its check of the two rules that hold wherever the skills are used is kept or rewritten to agree with the text;
   - the paragraph of counts the five skills share is the new one; each skill holds the sentence of the missing library outside it; no
     skill holds the earlier settings sentence (its words "a launcher, an engine), stop and tell the owner") or "a refusal because of
     the helper's settings stops you"; the case of a missing weave or theme vectors in `walk-from-themes` keeps its own words;
   - the block and the paragraph of counts say that the used notes, the news marked seen and the requests to the crawl are made once the
     drafting skill's steps are done and before the report, and that the report names the used notes made or says why none was;
   - "In design work" names the calls of a drafting task, and `README.md` says the same;
   - the declaration test pins version 0.1.10.
   See them fail.
2. Write the new statement of "Failure and safety" and change "In design work", the new statements there marked **[proposed]**.
3. Change the block.
4. Change the five skills.
5. Change the line of `README.md` and set the version to 0.1.10.

**Verification:** from the repository root, `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W
error::ResourceWarning -m unittest engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`; `wb verify package
--no-harness-required` prints the module at 0.1.10 with no refusal; `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-21-name-the-kb-calls-design-work-may-make-and-stop-when-the-library-is-missing#A`.

## Verification for the plan as a whole

The plan has one increment; its recorded verification is the plan's. The checks of plan
`2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding` Increment A that this plan changes (the block, the counts) are
rewritten in step 1 and rerun by the same line.

## Risks and sensitive actions

- **Two readings of the boundary.** The workbench's knowledge-tools rule says a command that sends content out is owner-run; this
  project's spec treats the owner's own machines as inside the machine. The dependency on the project-workbench side's answer settles it
  before anything is built.
- **What the covered calls send.** The text of a problem search or a walk goes to the owner's model server, over plain HTTP on the
  owner's network; the rule of general words is the guard.
- **A change of direction of the spec.** One new [agreed] statement; the approval of the plan is the owner's word for it, and its words
  are the ones the approval shows.
- **The block reaches the `AGENTS.md` of every project that installs or upgrades kb**, by the owner's upgrade.

## Review record

Before approval, at the owner's request: the `reviewer` agent, then codex through the review engine.

- **Reviewer agent (model not reported), 3 rounds of 3, 3 exchanges of 6.**
  - Round 1, on an earlier uncommitted draft that made four kb commands owner-run at a level: blocking. The level would hold only after
    a terminal re-render; and `reading.md` already treats the owner's own host as inside the machine, which the draft contradicted. The
    owner then chose to rely on that exception; the draft was deleted and this plan written in its place.
  - Round 2, on this plan: blocking. Applied: a drafting task makes only calls that change no stored content, and the used note, the news
    marked seen and the crawl requests come after it; the project-workbench side's answer is a stated dependency of Increment A; the two
    [proposed] statements are left unchanged and one new [agreed] statement covers the owner's own machines only, excluding a vendor
    cloud; every call is written in full in the block; the settings sentence of `find-a-passage` is in step 6, with its step 7 pointer.
  - Round 3: no blocking finding. Applied: the news call written in full; the test narrowed to the settings sentence, so the weave case
    of `walk-from-themes` keeps its words; in a drafting task the paragraph overrides the news section; the end of a drafting task
    defined. Left for the owner: the new [agreed] statement will sit beside a [proposed] one that allows a vendor cloud (deferred work);
    nothing checks which endpoint the owner's config names.
- **Codex through the review engine, 3 rounds of 3; converged.** Rounds 1 and 2 on `gpt-5.6-terra`, round 3 on `gpt-6.1-sol` (the model
  of the profile changed between rounds).
  - Round 1, R1-F1, applied: the deferred used note had no moment or actor; it is now made in the same turn, once the drafting steps end
    and before the report, which names the notes made or says why none was.
  - Round 2, R2-F1, applied: the crawl reads and the writes `renew` and `fulfill` were unclassified; every call of the two crawl
    commands now comes after a drafting task.
  - Round 3: no findings, verdict `no_meaningful_changes`.
- Rejected: none. Left for the owner: the answer from the project-workbench side, the new [agreed] statement, and the deferred
  [proposed] statements.

## Deferred work

- A library host reachable from the owner's other machines (`library.md`, "The host and its clients"), if the owner wants the library
  there.
- The two [proposed] statements of "Failure and safety", which allow a vendor cloud for the embedding endpoint and describe a host not
  yet built: for the owner to revisit.

## Result

### The answer the plan waited for (2026-12-21)

The owner asked the project-workbench side and brought back its answer: **no**. As that side reads its own texts:

- the knowledge-tools rule ("Reads and writes") makes a command that can send content to a service owner-run, with no exception for a
  server on the owner's network, and no text there lets a module's own spec move the machine boundary;
- "as its policy gives them" in the drafting sentence governs when and how an allowed read is used, not which commands count as reads;
- its decision `2026-12-21-knowledge-modules-may-let-the-agent-write-their-records-and-ask-the-owners-servers` proposed this widening and
  was rejected; the route that exists is to list the commands in `owner` with `levels`, which its release `7d10379` lets the drafting
  skills run at the level the owner sets;
- its bookkeeping exception covers a store's own rows rewritten on a read, not text sent to another host;
- the planned [agreed] statement would have no effect there, and kb's agent-run calls that send text or write records already differ
  from its rule.

So, as the Assumptions say, this plan stops before Increment A and the owner chooses again. Nothing of Increment A was built.

The owner chose to make `problem-search` and `theme-walk` owner-run at a level. This plan is superseded by
`2026-12-21-open-problem-search-and-theme-walk-to-design-work-at-the-owners-level`.
