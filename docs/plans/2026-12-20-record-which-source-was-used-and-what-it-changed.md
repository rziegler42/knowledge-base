# Record which source was used and what it changed

Status: Completed
Created: 2026-12-20
Candidate: useful-sources#record-what-changed
Specs: reading.md, knowledge-base.md

## Goal

The owner can see how often a source from the library changed a decision, a design or a test in a real project, and how often a source
was read and changed nothing.

`reading.md` already has an agreed statement that the library keeps a record of where its items were used, the *used note*, and none of
it is built. This plan builds it in a small form. A note holds fixed words, a book, a project and a date, and no text of the project.

## Scope

- A store of used notes in the index root, beside the crawl's stores and outside the books.
- `kb used add --book <book> --changed <word> --found-by <word> --project <name>`, in the engine and through the package's helper.
  - `--changed` is one of `decision`, `design`, `test`, `nothing`.
  - `--found-by` is one of `search`, `problem-search`, `theme-walk`, `asked-for` (a topic or paper the project requested), `known` (the
    agent went to the book by name).
- `kb used report [--project <name>] [--since <YYYY-MM-DD>]`, for the owner, in the engine only: the notes counted by project, by what
  changed and by how the book was found, with the number of different books.
- `kb used clear --before <YYYY-MM-DD>`, for the owner, in the engine only.
- When an agent records a note, in the skills `pose-a-problem`, `walk-from-themes` and `find-a-passage`.
- A check in one real project of how many uses were recorded.

## Non-goals

- No free text in a note. What changed, and why, stays in the project's own documents, with the citation.
- No use of the notes to order results, to judge a source or to change a card, theme, link or shelf.
- No usage log of searches and no feedback note, which `reading.md` also describes.
- No warning on a weeding list, since weeding is not built.
- No reading of a project's files by the library, and no notes made from past logs.

## Assumptions and constraints

- **Three changes to what `reading.md` says about a used note.** The first changes an [agreed] statement, which is the change-direction
  checkpoint: the owner's approval of this plan is the owner's word for all three.
  - A note is made for a source that was read for a piece of work, with `nothing` when it changed nothing, and not only for one cited in
    a document. Without the second kind there is nothing to compare the first with.
  - A note holds what changed in place of the kind of document, and how the book was found. It names the book and not a theme.
  - The project is the agent's own claim, as for a crawl topic, and not taken from a token, since tokens are not built.
- **A third store that the helper writes.** `knowledge-base.md` lists two stores that an agent may write through the helper, each allowed
  by the owner. The owner's approval of this plan allows the used notes as a third, and the spec cites this plan for it.
- The project name is free text of at most 80 characters, checked as a crawl topic's project is (`agenttopics`), and it is the one field
  of a project's own text in a note. It is shown to the owner in the report, and this is accepted.
- A project is grouped by the same key the topic store uses (`agenttopics.key_of`), so that two spellings of one name are one project, for
  the repeated note of one day and for the report.
- The agreed retention stands: notes are kept 180 days and can be cleared by the owner. An add that is stored deletes notes older than
  that; a refused add deletes nothing. The report counts only notes of the last 180 days and says which days it covers. The bound on rows
  below keeps the file far under the agreed 100 MB.
- A note is an agent's claim. The report gives counts of claims and says so.
- The same book, project, `--changed` and `--found-by` on one UTC day are one note, so that a repeated call does not count twice. The
  second call succeeds and says the note was there.
- At most 200 new notes in any 24 hours over all projects, and at most 50 of them for one project, so that one project cannot use up the
  day for the others. Both numbers are guesses to stop a loop, and not measured.
- An add needs the library's disk, to check that the book exists and is active, and is refused, storing nothing, when it cannot be read.
  Nothing is sent out and no model is called.
- **The engine code changes, so the crawl stops being approved from the moment Increment A is on main, until the owner approves it
  again.** A is built and reviewed in a worktree and copied over when it is ready. The owner is told before the copy.

## Completion criteria

1. An agent in a project can record a note with `wb run kb used add`, and the note holds only the book, the two words, the project and
   the time.
2. `kb used report` gives counts that match the notes stored, by project, by what changed and by how the book was found.
3. An add is refused for a word outside the lists, for a book that is unknown or not active, when the library cannot be read, and past
   either limit of 24 hours, and a refusal stores nothing.
4. The helper refuses `report` and `clear`, so an agent sees no other project's notes through it.
5. The share of uses that were recorded in one real piece of work is written down, whatever it is.

## Increments

### Increment A — The store, the add and the report in the engine

**Outcome:** the engine can record a used note, count the notes and clear old ones.
**Dependencies:** none.
**Affected areas:** a new `engine/kb/usednotes.py` and its test `engine/tests/test_usednotes.py`; `engine/kb/__main__.py`;
`engine/README.md`; `docs/specs/reading.md`.
**Steps:**
1. Write the failing tests: criteria 2 and 3; the repeated note of one day, also in another spelling of the project; the limit of one
   project while others can still add; the retention at an add, none at a refused add, and a report that leaves out notes older than 180
   days; `clear`; a project name with hidden characters; a store that is a link, that others can write, or that holds a row this engine
   would not write; two adds at once; a report with no store, which makes none.
2. Write the store as `agentworks.py` writes its own: one SQLite file, mode 600, not a link, each write one immediate transaction, each row
   checked when it is read. Check the project and group it by importing `agenttopics._check_field` and `agenttopics.key_of`, unchanged.
3. Add `used add`, `used report` and `used clear`. The report names the days it covers and says that the counts are agents' claims.
4. Write the three changes into "Used notes" in `reading.md`, with the owner and the date of the approval, the fields as built, and the
   matching acceptance criterion. Leave the other statements and their marks.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_usednotes`. `agenttopics` is only imported and not changed, so
its tests are not run.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-20-record-which-source-was-used-and-what-it-changed#A`.

### Increment B — The helper and the skills

**Outcome:** an agent in a project can record a note and knows when to.
**Dependencies:** A.
**Affected areas:** `package/kb/helper/kb`, `package/kb/module.json` (version 0.1.6, and `used` in the command's `arguments`), the skills
`pose-a-problem`, `walk-from-themes` and `find-a-passage`, `engine/tests/test_package.py`, `README.md`, `docs/specs/knowledge-base.md`
(the list of what the helper writes, with the third store and this plan cited for it).
**Steps:**
1. Write the failing helper tests: the four options pass as single arguments; a missing, extra or repeated option, a word outside the
   lists and a book that is not an identifier are refused before the engine starts; `report` and `clear` are refused; the helper's
   lists of words are those of the engine.
2. Add `used add` to the helper, its usage and its module text, which names the commands that write, and add `used` to the command's
   `arguments` in `module.json`.
3. Add one short step to each of the three skills. The step that matters is in `find-a-passage`, which every route to a passage goes
   through, a book from `ask-for-a-paper` or `suggest-topics` included; the other two point to it. When the piece of work is settled,
   record one note for each book whose passage was read for it: what it changed, or `nothing`. A card alone is not a read. If the book
   later changes something else, record that as a new note. If the command is refused, say so in a line and go on with the work.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set, so that the helper's
tests run and are not skipped.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-20-record-which-source-was-used-and-what-it-changed#B`.

### Increment C — How much of real use is recorded

**Outcome:** it is known whether agents record what they use when nobody reminds them.
**Dependencies:** B, the owner's new approval of the crawl, and the owner's upgrade of one project to package 0.1.6.
**Affected areas:** `docs/specs/reading.md` (the open question on how a used note is triggered reliably) and this plan's result.
**Steps:**
1. The owner picks the project and an ordinary piece of work that uses the library. The agent there is not told that its notes will be
   checked.
2. The owner gives the agent here that session's record, the transcript of the project's session, which stays untracked. From it, list
   the books whose passages were read (each `kb read` of a book), and what each changed as far as the project's documents show.
3. Compare the list with the notes from `kb used report` for that project and day: recorded, missing, and recorded with another word. A
   refused add that the session shows is counted apart, not as missing.
4. Write the counts into the spec with their provenance: the date, the package version and the commit, and the session cited by its date
   and the content hash of the record, never by a path. Name no private detail of the project.
**Verification:** the counts are worked out a second time from the same session record, by a search of it for each `kb read` and each
`used add` rather than by reading it again, and `wb run code-work check` passes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-20-record-which-source-was-used-and-what-it-changed#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands. `test_usednotes` and `test_package` are run once more on main only if a file they cover
changed while it was copied over. After the owner has approved the crawl again, `crawl-status` is read once to confirm that it runs.

## Risks and sensitive actions

- **The notes may be incomplete.** They depend on agents following a skill, and an agent may remember a success more readily than a source
  that changed nothing, which would make the library look better than it is. Increment C measures this in one piece of work. If half or
  more of the uses are missing, the counts are not to be relied on, and what to do then is the owner's decision.
- The crawl stops between the copy of Increment A to main and the owner's approval. Requests already made wait and are not lost.
- Project agents get a new write to the owner's index root, through the helper. Its inputs are two fixed words, a book identifier and a
  project name, and the name is shown to the owner in the report. A security review of this surface can be run on the owner's word.
- The notes tie a project's name to the books it used. They stay in the index root and go into no tracked file, except the counts of
  Increment C.

## Review record

Reviewed on 2026-12-21, after the approval of the region `f1d7b2ea`.

- **Reviewer agent** (read-only, this harness), one exchange of 6: no blocking finding, twelve not blocking. It ran no command.
- **Codex** through the review engine (`gpt-5.6-terra`, profile `standard`), round 1 of 3: no findings, converged.

Findings of the reviewer agent, as judged against the files:

- Applied on the owner's word of 2026-12-21, which changed the plan's text and needs the owner's new approval:
  - The spec still says the project comes from a token (`reading.md`, "Used notes"); make it a third change.
  - Say that approving the plan is also the change-direction word for the changed `reading.md` statements.
  - Say that approving the plan allows a third store that the helper writes, so `knowledge-base.md` can cite it as it cites the others.
  - Add `used` to the helper's `arguments` in `package/kb/module.json`.
  - Make Increment A's verification match its affected areas: the name checks are imported from `agenttopics`, not changed.
  - Test that an add is refused, storing nothing, when the library cannot be read.
  - Group a project by the same key the topic store uses, for the day's repeated note and for the report.
  - The report counts only the last 180 days; a refused add deletes nothing.
  - A limit for each project inside the overall limit, so one project cannot use up the day for the others.
  - Say who supplies the session record for Increment C and that it is cited without a path.
  - Say that the read step goes in `find-a-passage`, which every route to a passage passes through.
- Stated, not changed: the project name is free text up to 80 characters, as for a crawl topic. It is shown to the owner and
  accepted as the one field of project text (in Assumptions).

Left for the owner: the new approval of the changed plan.

## Deferred work

- Whether the idea was new to the agent, which the next trial for `novel-finds` would need.
- Notes that name a theme.
- Telling from the crawl's own records that a book came from a project's request, in place of the agent's word.

## Result

### Increment A — built and reviewed in a worktree, then copied to main

- Done: `engine/kb/usednotes.py` (the store, `add`, `report`, `clear`), the `used` command in `engine/kb/__main__.py`,
  `engine/tests/test_usednotes.py`, the section "Used notes" in `engine/README.md`, and the three changes in `reading.md` ("Used notes" and
  the matching acceptance criterion). The store is `used-notes.sqlite` in the index root, outside what the crawl approval covers.
- Verification, run on 2026-12-21 from the worktree root: `engine/.venv/bin/python -W error::ResourceWarning -m unittest
  engine.tests.test_usednotes`: 25 tests, OK. The tests were run first with no module and failed on its import.
- Review: the reviewer agent, one round of 3. Applied: the two changed statements in `reading.md` that had been marked [agreed] are kept
  [proposed] with their new content, since the plan changes only the first [agreed] one; the test of two adds at once now checks that the
  refusal is the project's limit. Rejected: that the plan was not approved (`wb plan-status` reads approved); that the report's first day is
  partly covered (it is the day the 180-day window starts in, as the retention keeps). Deferred: `library.md` still says a used note needs a
  token (to the owner's todo list); the open question on how a note is triggered is Increment C's. Noted: the limits stop a loop and not
  misuse, since the project is a claim (said in `engine/README.md`).
- Not run: any other engine test, since no other module was changed.

### Increment B — built and reviewed in a worktree, then copied to main

- Done: `used add` in `package/kb/helper/kb` (with `report` and `clear` refused), `package/kb/module.json` (0.1.6, `used` in `arguments`),
  step 7 of `find-a-passage` and a paragraph in step 6 of `pose-a-problem` and `walk-from-themes`, the classes `UsedNoteTests` and
  `UsedNoteSkillTests` in `engine/tests/test_package.py`, `README.md` and `docs/specs/knowledge-base.md` (the third store).
- Verification, run on 2026-12-21 from the worktree root with `KB_WORKBENCH_CHECKOUT` set: `engine/.venv/bin/python -W
  error::ResourceWarning -m unittest engine.tests.test_package`: 273 tests, OK. The new tests failed first (12 failures, 1 error).
- Review: the reviewer agent, one round of 3, no blocking finding. Applied: step 7 says to leave shell characters out of the project's
  name, and that a `refused:` or `failed:` reply to `used add` never stops the work; the helper's opening sentence names used notes.
  Rejected: that the plan was not approved (as for A). Noted: the same point on the limits as for A.

Both increments were copied to main on 2026-12-21 on the owner's word, and each verification was run again there with the same result (25 and 273 tests, OK). The engine README was left for the owner to commit, as the commit helper could not show its whole change. Left for the owner: that commit, `crawl-approve`, since the engine code changed; then Increment C.

### Increment C — one unprompted session counted

- The owner upgraded the cribbage project to package 0.1.7 (which holds B's `used add`) and did an ordinary piece of work there that
  used the library, without telling the agent its notes would be checked. The owner allowed the agent here to read that session's
  record, which stays untracked; it is cited in `reading.md` by its date and content hash.
- Done: the counts written into `docs/specs/reading.md` ("Used notes", an evidence bullet). Books read with `kb read`: 2; recorded: 2;
  missing: 0; with another word: 0; refused: 0. One more note, for a book seen only in search excerpts, is counted apart. All three
  notes say `nothing`, which fits the session's documents.
- Also seen, outside this plan: the same session ran `kb news` before its first library call, told the user what arrived and marked
  it seen (plan `2026-12-21-tell-a-project-what-became-of-its-requests`).
- Verification, run on 2026-12-21: the counts were worked out first from the record's tool calls (a script listing each Bash call that
  names `kb`) and again by a search of the record for each `kb read` and each `used add`; both give the same numbers. `wb run code-work
  check`: 143 plans, no problems.
- Not counted: an earlier session of the same day in the same project, a baseline trial the owner started before the upgrade, which
  ran no `kb news` and so ran on the old skills.
- The open question in `reading.md` on how a used note is triggered reliably stays open: one session is not a rate.
- Review: the reviewer agent, one round of 3, no blocking finding. Applied, after checking: the commit is the one whose helper the
  project holds (`88a01de`, by hash), not the head when the text was written; `nothing` is checked against the project's files (only
  the trial record changed under `docs/` during the session) rather than the session's summary; "at the end of the work" replaced by
  the order of calls in the record. Noted: the plan names package 0.1.6 and the trial ran 0.1.7, which holds it.

### The plan as a whole

Each increment's recorded verification stands: no file that `test_usednotes` or `test_package` covers changed while it was copied,
and later changes to those files were verified by the plans that made them. After the owner approved the crawl again, `python3 -m kb
crawl-status` was read once on 2026-12-21: it runs and shows the plan approved, digest `6ee12bc7143c`. Increment C committed as
`b58802a`. Status set to Completed; the three Deferred work entries were added to the owner's todo list.
