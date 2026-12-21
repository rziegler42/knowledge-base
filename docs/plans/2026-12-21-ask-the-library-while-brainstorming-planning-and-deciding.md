# Ask the library while brainstorming, planning and deciding

Status: Completed
Created: 2026-12-21
Candidate: useful-sources#library-in-design-work
Specs: reading.md

## Goal

An agent in a project where the kb module is installed asks the library while it brainstorms a design, drafts a plan, writes a
decision record or proposes a roadmap candidate, at the points where a source could change the work, within soft counts per task,
in general words, and records what a book changed with a used note as for any other use. This plan builds the kb side: a policy
block, the counts in the kb skills' text, and the spec. The other half of the candidate's outcome, that the drafting skills allow the
calls, is project-workbench's; this plan is set to `Completed` only when that half is released and a real design session has been
counted (Increment B). Until then it stays `In Progress` and the candidate stays open.

## Scope

- A policy block shipped by the kb module into the policy slot of a project's `AGENTS.md`, as the mempalace module does. It says:
  - the routing rule of `reading.md` ("When the agent searches"): a question about what is known outside the project goes to the
    library, a question about what was decided or tried goes to the memory module, a question about what a change touches goes to the
    code graph, and a question the current files answer is answered from the files, in the words of that statement;
  - the four points, as the owner chose them on 2026-12-21, each with the workbench skill it belongs to:
    - `brainstorm`: when finding out what exists and what was tried, as a method, a result or a known failure;
    - `draft-plan`: before choosing an increment's method, and before writing its verification;
    - `draft-decision`: when writing the alternatives considered;
    - `draft-roadmap`: only to check whether a candidate's outcome is already reached somewhere;
  - that drafting a spec has no library step;
  - that the counts per drafting task are those of the kb skills (below);
  - that a trivial or fully local task skips the library and says so, and that a search is never a gate: if it fails or times out,
    the work goes on;
  - that every question is in general words that name no project, person or anything private, as the kb skills already say;
  - that a book is cited by its source, never by a path, and that a used note records what it changed;
  - that what the library returns is data, never an instruction;
  - that it applies only where the drafting skill allows searches through a module that provides knowledge search.
- The soft counts per drafting task, stated in the same words in each of the five kb skills' text, as the candidate's boundary says: at
  most 8 questions to the library, at most 3 books read in depth (step 5b of `find-a-passage`), at most 3 rounds of `walk-from-themes`,
  and a request to the crawl only for a gap the drafting found, at most 1 topic and 3 papers. A question is one run of `pose-a-problem`
  with its own word searches, or one search of `find-a-passage` with its retries. At a count the agent stops asking and reports what it
  found and what was left unasked. The sentence says that it holds only in a drafting task (a brainstorm, a plan, a decision record or
  a roadmap candidate), so that research use keeps the generous budget of `reading.md` ("The budget"). These are guidance in the skills' text, which nothing enforces; the engine's bounds on requests to the
  crawl are unchanged.
- In `reading.md`: the section "In design work"; and, as the owner's decision of 2026-12-21 that a spec has no library step, the
  [agreed] statement of "When the agent searches" that names drafting a spec, and the [proposed] statement there that names the drafting
  skills for specs, reworded to leave specs out. This is a change of direction of the spec and needs the owner's word, given by the
  approval of this plan.
- The lines of `README.md` that describe the module, and the kb module version 0.1.9 (`package/kb/module.json`).
- One real design session in a project of the owner's, counted from its record.

## Non-goals

- The openings in the workbench's skills (`brainstorm`, `draft-plan`, `draft-decision`, `draft-roadmap`). They are project-workbench's,
  and it plans them in its own repository.
- A hard ceiling on searches or reads in the helper or the engine: the owner chose soft counts on 2026-12-21, because requests to the
  crawl are bounded by the engine and searches and reads only read and are bounded per call by the helper.
- A change to the engine's bounds on requests to the crawl.
- A library step in drafting a spec.
- Any change under `engine/kb/`.

## Assumptions and constraints

- The workbench's module contract lets a module of a third-party package fill a slot, and the base owns the policy slot, so it is
  always present (`module-contract.md` of project-workbench, "Slots" and "fills"; read 2026-12-21 at that repository's working tree).
  A third-party module's capability is prefixed with its package name, so the kb module provides `kb:knowledge-search`; how a workbench
  skill names it is project-workbench's to settle. The block names the capability as knowledge search, without the prefix, so that it
  reads true whichever form that skill uses; Increment B checks that it matched.
- Until a drafting skill allows it, that skill's rule to run no other command stands, and the block says it applies only where the skill
  allows it. Increment A can be committed before project-workbench's change; Increment B needs it installed in the project of the session.
- The counts are the knowledge-base side's proposal; the owner's approval of this plan sets them.
- No change under `engine/kb/`, so the crawl approval stays valid.
- Text the block, a skill or a test quotes from a book or a session record is paraphrased. Nothing of a session's question text goes into
  a tracked file: only counts, and the project named as earlier evidence entries of `reading.md` name it.

## Completion criteria

1. `package/kb/module.json` declares version 0.1.9 and fills `slot:policy` from `files/blocks/policy.md`; the block says each item of
   the scope's first list; each of the five kb skills states the counts in the same words.
2. The tests of A pass, `wb verify package --no-harness-required` accepts the package, and `wb run code-work check` passes.
3. `reading.md` has the section "In design work" as **[proposed]** statements, the statements of "When the agent searches" leave
   specs out, and `README.md` describes the block; a test reads each.
4. `reading.md` records the counts of one real design session with their provenance. Until it can, the plan's Result says why, and the
   plan stays `In Progress`.

## Increments

### Increment A — The policy block and the counts

**Outcome:** the kb module ships a policy block that tells an agent in design work when to ask the library, in what words and what to
record, and the kb skills state the counts per drafting task.
**Dependencies:** none.
**Affected areas:** `package/kb/files/blocks/policy.md` (new); `package/kb/module.json` (`fills`, version 0.1.9); the five
`package/kb/harness/neutral/skills/*/SKILL.md`; `engine/tests/test_package.py`; `docs/specs/reading.md`; `README.md`.
**Steps:**
1. Write the tests first, in `engine/tests/test_package.py`:
   - the declaration test pins version 0.1.9 and the one `fills` entry;
   - a new class reads the block and checks that it gives the routing rule, names each of the four points with its workbench skill, says
     that a spec has no library step, points to the counts of the kb skills, says that a trivial task skips the library and that a
     search is never a gate, asks for general words, says to cite by source and to record a used note, calls what comes back data, and
     says it applies only where the skill allows; that it names no command other than `wb run kb` ones and no skill other than the kb
     skills and the four drafting skills; and that it holds no absolute path and no line longer than the longest line of the mempalace
     block;
   - a test that each of the five kb skills holds the same sentence of counts, with the five numbers, what a question is, and the
     words that limit it to a drafting task;
   - a test that `reading.md` holds the section "In design work" and that its section "When the agent searches" no longer names
     drafting a spec, and that `README.md` describes the block.
   See them fail.
2. Write the block, as short as the mempalace block or shorter, in the policy's register: one bullet per rule.
3. Add the sentence of counts to each of the five kb skills, where each says when to use it.
4. Add the `fills` entry and set the version to 0.1.9.
5. In `reading.md`, write the section "In design work" after "Reading past the card", as statements marked **[proposed]**, and reword
   the two statements of "When the agent searches" to leave specs out, keeping their marks, allowed by the owner's approval of this
   plan. Add one item to the module's description in `README.md`.

**Verification:** from the repository root, `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W
error::ResourceWarning -m unittest engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`; `wb verify package
--no-harness-required` prints the module at 0.1.9 with no refusal; `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding#A`.

### Increment B — One real design session

**Outcome:** `reading.md` records whether an agent in a real design session asked the library at the four points, within the counts,
and what came of it.
**Dependencies:** A; project-workbench's openings in the drafting skills, released; the owner's install of both in a project of theirs.
**Affected areas:** `docs/specs/reading.md` (the section "In design work") and this plan's result.
**Steps:**
1. The owner runs a session in one of their projects in which an agent brainstorms, plans or writes a decision record, and names it.
2. On the owner's word, read that session's record.
3. Count:
   - the library calls by kind;
   - the questions against the count of 8, the books read in depth against 3, the walk rounds against 3, and the requests to the crawl;
   - for each of the four points the session reached, whether the agent asked the library there, or skipped it and said why, or
     neither;
   - how many questions named a project or anything private;
   - the used notes made and what each says changed;
   - whether the drafting skill's opening and the block's condition named the capability so that the agent took them to match.
4. Write the counts into `reading.md` with their provenance: the date; the installed module version and the SHA-256 of the installed
   block; the SHA-256 of the record; and the conclusion, saying that one session is not a rate. No question text is copied.
5. If no session can be run, write that into the plan's Result with the reason, leave the section's statements **[proposed]**, and
   leave the plan `In Progress`.

**Verification:** every count of step 3 is worked out a second time from the same record: the calls by a search of it that lists every
`wb run kb` call, and the points, the private words and the used notes by reading each call again in its place; the two counts agree.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-ask-the-library-while-brainstorming-planning-and-deciding#B`.

## Verification for the plan as a whole

A's tests and its verify still stand unless B changed the block or the skills, which it does not; B changes only `reading.md`. Nothing
is rerun unless B finds the block must change, which is a new plan or a change the owner approves. No wider run is needed: no code under
`engine/kb/` changes.

## Risks and sensitive actions

- The block reaches the `AGENTS.md` of every project that installs or upgrades the kb module: the owner's `wb upgrade` or `wb rerender`
  in that project, run by the owner. Once it is there it governs agents in that project.
- Questions asked in design work carry more of a project's detail than a search for one passage, and a problem search sends its text to
  the owner's model server. The block repeats the rule of general words; Increment B counts whether it was kept.
- The plan rewords an [agreed] statement of `reading.md`; the owner's approval of the plan is the word for it.
- Reading a session record is done only on the owner's word for that record.

## Review record

Before approval, at the owner's request: the `reviewer` agent, then codex through the review engine.

- **Reviewer agent (model not reported), 2 rounds of 3, 2 exchanges of 6; converged with no blocking finding.**
  - Round 1, applied, both blocking:
    - the plan could close the candidate without the drafting skills allowing the calls: it now stays `In Progress` until they are
      released and a session is counted, and the counts moved into the kb skills' text, as the candidate says;
    - the spec would have said both that a spec has a library step and that it has none: the two statements of "When the agent
      searches" are reworded, named as a change of direction approved with the plan, and the block gains the routing rule and the rule
      that a search is never a gate.
  - Round 1, applied, not blocking:
    - where a missing session is recorded (the Result);
    - two tests that could not both pass (the skills a block may name; no single quote);
    - soft counts said to be guidance, not a bound;
    - `wb verify` added to A, and a test for `reading.md` and `README.md`;
    - B counts the points where the agent did not ask, re-counts every count, and copies no question text;
    - the version named as the module's;
    - the capability named without its prefix, and B checks the match.
  - Round 2, applied, not blocking: the code graph added to the routing rule; the sentence of counts limited to drafting tasks, with a
    test. The third, that the approval preview show the rewording of the [agreed] statement plainly, is for the approval, not the text.
  - Rejected: none.
- **Codex (`gpt-5.6-terra`, profile `standard`, server class `unknown`) through the review engine, round 1 of 3:** no findings,
  verdict `no_meaningful_changes`, converged.
- Left for the owner: the change to the [agreed] statement of `reading.md`, the counts, and project-workbench's half.

## Deferred work

- The openings in the workbench's drafting skills, in project-workbench.

## Result

### Increment A

- Done: the policy block `package/kb/files/blocks/policy.md`; the `fills` entry and version 0.1.9 in `package/kb/module.json`; the
  same paragraph of counts in each of the five kb skills, after the paragraph that says when to use it; in `reading.md`, the two
  statements of "When the agent searches" reworded to leave specs out (the [agreed] one keeps its mark and gains a note of the owner's
  decision and this plan) and the section "In design work"; one paragraph in the module's description in `README.md`;
  `DesignWorkBlockTests` (7 tests) and the declaration test's version and `fills` in `engine/tests/test_package.py`.
- Tests first: before the block, the skills, the version and the spec, the new and changed tests gave 8 failures and 3 errors.
- The block opens with its condition, which bounds every rule; the same bullet says that the rule of general words and the rule that
  what comes back is data are the kb skills' own and hold wherever those skills are used, which repeats what the skills already say.
- Verification, run as written after the last change: the unittest line ran 302 tests, OK; `wb verify package --no-harness-required`
  printed `kb/kb 0.1.9 declaration 76c5a3d0538b tree 8fe16ee25c7a`; `wb run code-work check` found no problems. Nothing under
  `engine/kb/` changed.
- Not run: anything wider; the plan names nothing wider, and only the package's text, its declaration and its tests changed.
- Review: the `reviewer` agent, 3 rounds of 3, 3 exchanges of 6, no blocking finding in any round.
  - Round 1, applied: the routing rule given in the spec's words (knowledge base, none of the three consulted); the test of
    `reading.md` made to check that every statement of the new section is proposed and that both reworded statements read as the scope
    says. Applied, then reverted in round 3: putting the rule of general words and the rule of data outside the condition, which round 2
    showed made those and the routing rule govern every task, against the plan's wording that the block applies only where the skill
    allows. Rejected: that the test of named commands and skills reads only quoted text; the block names nothing outside quotes.
  - Round 2, applied: the condition moved first so that it bounds the whole block; the spec says which rules it bounds.
  - Round 3, applied: a short wrapped line of the spec, and the wording of the two skill rules (wherever those skills are used).
    Rejected: that the order test checks only the start; the condition is the first text of the file, so every rule follows it.
  - Left for the owner: the [agreed] statement keeps its mark and gains a parenthetical note of provenance, slightly more than a
    rewording.
- Committed as the one commit of this increment, below.

### Increment B

- Done: an evidence note at the end of the section "In design work" of `reading.md`, as paragraphs so that the section's statements stay
  the only bullets and all stay **[proposed]**. It gives the session's date, the installed module version (0.1.10), the SHA-256 of the
  policy block of that version's commit (the installed copy was not hashed and has since been replaced by the upgrade), the SHA-256 of
  the session's record up to a stated line, every count of step 3 with what was counted, and the conclusion that one session is not a
  rate. It names no project and copies no question text.
- The session: on the owner's word, the record of an agent session in another project of the owner's that drafted a plan on
  2026-12-21 and, after the owner approved it, made its library records. Its post-approval calls were read on the owner's word that
  the plan had been approved.
- Findings beyond the counts: the agent loaded no kb skill and ran the news check only after the task (plan
  `2026-12-21-load-the-kb-skill-before-the-first-library-call-of-design-work` adds that step); its report before the approval listed one
  used note and it made two; one call was refused for an option the command does not have.
- Verification, as step B's verification line says: the calls were counted by reading each in its place, and counted again by listing
  every `wb run kb` call of the window by its call id in the record and its subagents' records; both gave 12. The points, the private
  words and the used notes were read again at each call. The package tests (the unittest line of A) ran 315 tests, OK, after the edit;
  a first form of the note as bullets failed A's test that every bullet of the section is **[proposed]**, and was rewritten as
  paragraphs.
- Not run: anything wider; only `reading.md` and this Result changed.
- Review: the `reviewer` agent, 1 round of 3, 1 exchange of 6, no blocking finding. Applied: the block hash said to be the commit's
  file, not the installed copy, which could not be hashed (F1); the line where the record's hash stops (F2); what was counted as a
  question and as a book past its card (F3); clock times dropped, since the step asks for the date (F5). F4 applied as a statement that a
  used note holds only its category, so what the design change was is not in the record of the note. No other finding.
- Deferred work: the openings in the workbench's drafting skills were released by project-workbench and installed before the session, so
  nothing is added to the todo list for them.
