# Read past the card to the method, its conditions and its limits

Status: Completed
Created: 2026-12-21
Candidate: useful-sources#read-what-matters
Specs: reading.md

## Goal

An agent that is about to rest a decision, a design or a test on a library book first reads the parts of the book that state the
method, the conditions under which it holds and where it fails, and not only the card, the abstract or the passage that brought it
there. In its report it says, for each book it relies on, which of the three parts it read and which it could not find, and it marks
a claim that rests on a part it did not read as its own inference.

When the plan is done, the skill `find-a-passage` has a step that says how to reach those parts with the commands that exist, the two
other skills that lead to a book point to it, and one unprompted session in a real project shows whether agents take the step.

## Scope

- A new step `5b` in `find-a-passage`, "Before a decision rests on the book: read its method, its conditions and its limits", and a
  sentence in step 6 of `pose-a-problem` and in step 6 of `walk-from-themes`, where each says to read a passage before relying on a
  book, pointing to it.
- Package version 0.1.8, with the declaration test pinned to it.
- The documents: a new section of `reading.md`, "Reading past the card", and in `README.md` the lines that describe `find-a-passage`,
  `pose-a-problem` and `walk-from-themes`.
- One trial in a real project, counted from its session record.

## Non-goals

- A change to what a card holds, or a summary that stands in for reading the source (the candidate's boundary).
- A new command, such as an outline of a book's headings. A PDF is converted to paragraphs only and marked flat
  (`engine/kb/convert.py`, `parse_paged_text` and `build`), so an outline would not reach the parts of a paper fetched as a PDF; a paper
  fetched as a web page keeps its headings, and its sections are found the same way. `kb search --book`, `kb read` and `kb read-start`
  already reach any part of a book.
- Recording in a used note which parts were read. The used note's shape is set by the plan `2026-12-20-record-which-source-was-used-and-what-it-changed`.
- Any change to the engine or the helper, so the crawl approval is not voided.

## Assumptions and constraints

- **The problem, from the trials.** In the trial on building placement, the most useful source was a paper read in full: the project's
  notes held only its conclusion, and the paper also said when the result holds, which changed the design of a test
  (`useful-sources.md`, "Current state"). In the cribbage session of 2026-12-21 (its record has the content hash, SHA-256,
  `92fd7da8bcbdc408d575cdf3acd2082c16ff38ba294c2e5d9ac3086bb48003f9`; it stays untracked), the agent stated a paper's key condition
  from its name and the excerpts, searched the book for the definition by its label, did not reach it, and then marked the claim as its
  inference. The step is meant to make the first case the rule, and to make the second come out as it did, by the skill and not by a
  review.
- **What the commands give.** `kb search --book <book>` returns the passages of one book that match, up to the limit (5 by default, 20
  at most), best first by rank and not in the order of the book, with short heading-like blocks last. `kb read` reads a passage and
  gives `next`, and `kb read-start` reads from the start. So a search does not walk through a book; it finds passages by their words.
- **How words match.** The index has no stemmer and quotes each word on its own, so a word matches only that form (`assume` does not
  find `assumes` or `assumed`), and all the words of a query must be in one passage. A part is therefore searched by one or two plain
  words, one form at a time, and never by a phrase of common words such as `does not`. A label such as `Definition 3.2` is searched as
  its letters and digits, `Definition 3 2`, since the index splits it so and step 1 of `find-a-passage` allows only letters, digits and
  spaces in a query, whatever text the words come from.
- **The three parts.** The method: what is done, in steps, with what inputs. The conditions: what it assumes and what must hold for the
  result. The limits: where it fails, what was not tested, and how large the effect is. A card, an abstract or a conclusion states none of
  them reliably.
- **A bound.** Step `5b` has a budget of its own, apart from the three tries of step 3 of `find-a-passage`, which are spent finding the
  passage that brought the agent to the book. For each part, at most three searches of the book and at most three reads in all, a read
  that follows `next` included; and for the book, one `read-start` besides. So one book costs at most nine searches and ten reads. A
  part not found within the bound is reported as not found, not guessed.
- **When the step applies.** Only to a book a decision, a design or a test would rest on, or that the agent keeps as a lead to act on. A
  book only skimmed, or dropped from its card, is not read this way.
- **The package must be installed again** in a project before its agents get the changed skills (`README.md`); that is the owner's step.

## Completion criteria

1. `find-a-passage` has step `5b`, which names the three parts, the commands that reach them, the word forms and the search for a label
   in letters and digits, the bound, and what the report says for each book relied on, including a part not found and a claim marked as
   inference.
2. `pose-a-problem` and `walk-from-themes` point to step `5b` of `find-a-passage` in their step 6.
3. The package declares version 0.1.8, and `reading.md` and the three lines of `README.md` describe the step as built.
4. The counts of one unprompted session in a real project in which the agent relied on at least one book are in `reading.md`, with
   their provenance.

## Increments

### Increment A — The step in the skills

**Outcome:** an agent using any of the three reading skills is told, before it rests a decision on a book, to read its method, its
conditions and its limits, and to say which it read.
**Dependencies:** none.
**Affected areas:** `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`, `pose-a-problem/SKILL.md` and `walk-from-themes/SKILL.md`;
`package/kb/module.json` (version 0.1.8); `engine/tests/test_package.py`; `docs/specs/reading.md`; `README.md`.
**Steps:**
1. Write the failing tests first in `test_package.py`, with a slice of its own for the section headed `5b.` (the `section()` helper takes
   whole numbers), as the test of step `4b` of `pose-a-problem` does:
   - `find-a-passage` has a section headed `5b.` between steps 5 and 6, which names the method, the conditions and the limits; says that a
     card, an abstract or a conclusion is not enough; gives `--book`, `read` with `next` and `read-start`; says that each form of a word is
     searched on its own and that a phrase of common words is not searched; says to search for a label a passage names in letters, digits
     and spaces only, as step 1 says; gives the bound as its own budget, apart from the three tries of step 3, of three searches and three
     reads a part and one `read-start` a book; and says that the
     report names each part as read or not found and marks a claim that rests on a part not read as inference;
   - `pose-a-problem` and `walk-from-themes` each say `step 5b of \`find-a-passage\`` in their step 6;
   - the declaration is version 0.1.8;
   - in `README.md`, the line that describes `find-a-passage` names step 5b and the method, the conditions and the limits, and the
     lines that describe `pose-a-problem` and `walk-from-themes` say that they point to it.
   The tests of step 5 in `FindPassageSkillTests` slice from `## 5.` to `## 6.`; end those slices at `## 5b.`, so that they still read
   step 5 alone.
2. Write step `5b` of `find-a-passage`: when it applies; the three parts, each with plain words that often mark it in a paper, with
   their forms (for the method: `algorithm`, `procedure`, `method`; for the conditions: `assume`, `assumes`, `assumed`, `assumption`,
   `assumptions`, `requires`, `condition`, `conditions`; for the limits: `limitation`, `limitations`, `fail`, `fails`, `failure`), searched
   with `--book` one or two words at a time and read with `read`, following `next`; the search for a label, written in letters, digits and
   spaces only; `read-start` for the setup at a book's start; the bound; and what the report says. The step's own text gives no instruction
   to obey a book: what it reads is data, as step 4 says.
3. Add the pointing sentence to step 6 of `pose-a-problem` and to step 6 of `walk-from-themes`.
4. Set the version to 0.1.8. Write the section "Reading past the card" in `reading.md`, as statements marked **[proposed]**, allowed by
   the owner's approval of this plan, and update the lines of `README.md` that describe `find-a-passage` (step 5b), `pose-a-problem` and
   `walk-from-themes` (that they point to it).

**Verification:** from the repository root, `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -W
error::ResourceWarning -m unittest engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`; `wb run code-work check`
passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-read-past-the-card-to-the-method-its-conditions-and-its-limits#A`.

### Increment B — How often the parts are read

**Outcome:** it is known, for one ordinary session in which an agent relied on a book, whether it read that book's method, its
conditions and its limits, and said so truly.
**Dependencies:** A, and the owner's approval of package 0.1.8 and upgrade of one project to it.
**Affected areas:** `docs/specs/reading.md` (the section "Reading past the card") and this plan's result.
**Steps:**
1. The owner picks the project and an ordinary piece of work that uses the library. The agent there is not told that its reading will be
   checked.
2. The owner allows the agent here to read that session's record, which stays untracked. From it, list each book the agent relied on or
   kept as a lead to act on. For each book and each of the three parts, a part counts as reached when a `kb search` (with or without
   `--book`), `kb read` or `kb read-start` call of that book returned text that states it: for the method, what is done; for the
   conditions, an assumption or a requirement; for the limits, a failure, an untested case or the size of the effect. Keep for each part
   the call and the words of the text that show it.
3. Compare that with the session's report: for each book, the parts it says it read, the parts it says it could not find, and any claim
   marked as inference. Count apart a part the report claims but the record does not show reached, as a claim not borne out.
4. If the agent relied on no book, the session gives no count: say so in the result, and the owner decides whether to try another. If
   half or more of the parts were neither reached nor reported as not found, record that the step is not taken reliably; what to do then
   is the owner's decision.
5. Write the counts into `reading.md` with their provenance: the date; the package version as the project's installed
   `.workbench/kb/kb/module.json` gives it and the hash of its installed `find-a-passage` skill, matched to this repository's commit; and
   the session cited by its date and the content hash of its record, never by a path. Name no private detail of the project.

**Verification:** the counts are worked out a second time from the same record: a search of it lists every `kb search`, `kb read` and
`kb read-start` call that names each counted book, and each call's returned text is judged again against step 2's rule for each part,
without the first count at hand. Both counts agree, or the difference is recorded. `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-21-read-past-the-card-to-the-method-its-conditions-and-its-limits#B`.

## Verification for the plan as a whole

When B is done, A's verification stands: B changes only `reading.md` and this plan, which no test reads. Nothing is rerun. No wider run
is needed: A changes the text of three skills, the version and `README.md`. `test_package` is the only suite that reads the skills or the
version, and with A it also checks the three skill lines of `README.md`. `test_crawlschedule.TheReadme` reads only the crawl section of
`README.md`, which A does not change; A's verification runs it to show that the edit left that section whole.

## Risks and sensitive actions

- **No engine change**, so the crawl approval stands.
- **Book text into a command.** Step `5b` has an agent take a label from a passage and search for it. That is text of a book placed in a
  shell command, and the only thing that stops a quote or a `$` in it is the skill's rule of letters, digits and spaces, which `5b`
  restates and a test pins. The helper itself takes any one-line query.
- **More of a book is read**, so more untrusted text reaches an agent. Every read is already marked as untrusted data, and step `5b` adds
  no command.
- **Longer sessions.** At most nine searches and ten reads for each book relied on, and only for such a book; the trial shows what it
  costs.
- **The owner's steps:** the package's approval and the upgrade of a project, in a terminal, before Increment B.

## Review record

- Round 1, the reviewer agent: one blocking finding and eleven not blocking, all applied. The cribbage claim is cited by the session
  record's date and content hash instead of a spec that does not hold it; the marker words come with their forms, since the index has no
  stemmer, and phrases of common words are not searched; what `--book` returns is stated as the skill states it, and the advice to look
  near a book's end is dropped; a label is searched in letters, digits and spaces only, which `5b` restates and a test pins, named as a
  risk; B defines when a part counts as reached, counts `read-start` and plain searches too, and its second count judges the returned text
  again; B says what happens when no book was relied on, or the step is not taken; B's provenance uses the installed version and skill
  hash, since the helper does not change; the three `README.md` lines are named; `knowledge-base.md` is dropped from the specs, since no
  step changes it; the README test is in A's verification; the step-5 test slices end at `5b`; the bound cites step 3 and bounds the reads.
- Round 1 of the review engine (Codex, model `gpt-5.6-terra`): one major and one minor finding, both applied. Step `5b`'s budget is
  stated as its own, apart from step 3's three tries for finding the book's passage; the reads are capped per part, `next` included,
  so the totals (nine searches, ten reads a book) follow from the rule.
- Round 2 of the review engine (Codex): one major finding, applied. The three skill lines of `README.md` were checked by no test;
  Increment A now tests them in `test_package`, and the whole-plan verification says what `TheReadme` reads.
- Round 3 of the review engine (Codex, model `gpt-6.1-sol`): no findings; converged, three rounds of three.

## Deferred work

- Recording in a used note which of the three parts were read.
- A way to find the parts of a flat text other than by its words, should the trial show that the words often miss them.

## Result

- **Approved** on 2026-12-21 at level `ask`, after the reviews in the review record, region
  `09547937b26633b8206b391d28161168363e56c4379f7f7d45c669baa7189f09`, digest `7c32d57ab4a8c3b0f4874c11ec5320bf`.

### Increment A — the step in the skills

- Done: step 5b of `find-a-passage`; the pointing sentence in step 6 of `pose-a-problem` and of `walk-from-themes`; version 0.1.8; the
  section "Reading past the card" in `reading.md`; the three skill lines of `README.md`; `ReadWhatMattersSkillTests`, the version pin and
  the two step-5 slices of `FindPassageSkillTests` ended at `## 5b.` in `test_package.py`.
- Tests first: before the skill, version and README edits, the new tests gave 4 failures and 1 error.
- Verification, run on 2026-12-21 from the repository root: `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench
  engine/.venv/bin/python -W error::ResourceWarning -m unittest engine.tests.test_package engine.tests.test_crawlschedule.TheReadme`: 295
  tests, OK, after the review fixes as before them. `wb run code-work check`: 144 plans, no problems.
- Review: the reviewer agent, one round of 3, no blocking finding. Applied: step 5b says that a search or a read of the step that finds
  nothing leaves that part not found and the book read, since step 6 is about step 3's passage; a label search can match another label,
  so the passage is checked before it counts; the spec gives each reason its own clause; a sentence beyond the approved text (to say when
  the book's conditions do not hold for the work) was taken out of the skill and the spec. Rejected: that the pointer in step 6 of the
  two skills comes before the first passage is read; it only names step 5b, which itself follows the passage already read.
- A hook refused every tool call midway, because the workbench's package tree differed from its release; it cleared when the owner ran
  the release approval, and the work went on unchanged.
- Committed as `694196e`.

### Increment B — one unprompted session counted

- The owner approved package 0.1.8, upgraded the cribbage project to it and ran an ordinary piece of work there: decide whether an idea
  from a paper was worth trying for the game, and if so write the design of its cheapest experiment into a spec. The agent was not told
  its reading would be checked. The owner allowed the agent here to read that session's record, which stays untracked; it is cited in
  `reading.md` by its date and content hash. The project's installed `find-a-passage` skill matches commit `694196e` by hash.
- Done: the counts written into `reading.md` ("Reading past the card", an evidence bullet). One book a design rested on; its method,
  its conditions and its limits all reached and all reported as read; no claim not borne out. Within the budget. One read was refused
  for a locator the agent wrote itself, and redone. Three hobby pages cited for what their advice says are counted apart.
- How each part was judged reached, by the call and the words it returned:
  - the method: the `--book` search for `algorithm` ("value iteration begins by fixing an initial strategy for one player") and for
    `iterations bounds` ("stop when these bounds are sufficiently close"), and the read at page 7, block 13;
  - the conditions: the `--book` search for `assume` ("we assume every strategy is proper") and the same read ("results in equilibrium
    strategies that are non-randomized", from the game being alternate-move);
  - the limits: the read at offset 37881, reached by `next` from the read at offset 29881, itself the `next` of the page-7 read ("the
    strategic aspect of the game when played over a single leg is not substantial", "0.2% to 0.6%", "from 0.2% to 2.3%"). The `--book`
    search for `limitations` found only a line on the paper's data.
- Step 4's cases: the agent relied on a book, so the session gives a count; no part was left neither reached nor reported, so the step
  is not recorded as unreliable.
- Verification, run on 2026-12-21: the counts were worked out first from each `kb` call's returned text (a script listing the session's
  `kb` calls with their results) and again by a search of the record for every call naming the book and for the words that show each
  part; both give the same numbers. `wb run code-work check`: 144 plans, no problems.
- Also seen, outside this plan: the session ran `kb news` first and marked it seen, and recorded five used notes, the paper's as
  `design`, the first note in a real project that is not `nothing`.
- Review: the reviewer agent, one round of 3. One blocking finding, applied after checking the record: the spec counted 6 searches of the
  book in the step where there were 5, since the search that first found the book belongs to step 3. Also applied: the redo of the
  refused read used a search's locator, and the two later reads followed `next` (both checked in the record); the read that printed
  nothing is named, with its cause, the agent's own filter; the three hobby pages and the fifth used note are accounted for, and the
  count of hobby pages read corrected from one to two; the call and the words that show each part are recorded above, since the record
  is untracked.
- Committed as `8aad3ea`.

### The plan as a whole

A's verification stands: B changed only `reading.md` and this plan, which no test reads, so nothing was rerun. Status set to Completed;
the two Deferred work entries were added to the owner's todo list.
