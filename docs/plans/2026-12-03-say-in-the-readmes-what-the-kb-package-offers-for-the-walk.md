# Say in the READMEs what the kb package offers for the walk

Status: Completed
Created: 2026-12-03
Candidate: none (a correction that follows from a finding: two READMEs lag the package after the walk took a kind)
Specs: none (text only in two READMEs; `docs/specs/theme-walk.md` is read as the source of what the walk does, and is not changed)

## Goal

A reader of either README learns what the `kb` package gives an agent for the walk, as it is built at `3df4e01`:
- the helper's `theme-walk` with `--kind`;
- the four skills, `walk-from-themes` among them.

The top README also says, as step 5 of the skill `pose-a-problem` does, that whether the books of the problem's own field are set aside depends on what the owner asked for.

## Scope

- **`engine/README.md`:**
  - The walk paragraph, the sentence "From a project, through the `kb` helper": add `[--kind same-mechanism|same-problem|fit-together]` to its synopsis. Say that the helper checks the kind against the three words and, when given, passes it first, after the launcher. Name the skill `walk-from-themes` there as the one that tells an agent how to walk.
  - The problem-search paragraph, the sentence "The package also ships a skill, `pose-a-problem`": say the package ships four skills, name the other three and what each is for, and keep what it says of `pose-a-problem`.
- **`README.md`:**
  - The bullet "Takes a problem in sub-problems": its sentence "The engine does not set aside the books of the problem's own field ... the caller does" says that the caller decides by what the owner asked for, and points to step 5 of `pose-a-problem` for the three cases (set aside, keep, keep both when it cannot tell).
  - The bullet "Gives an agent in another project a way in":
    - it names the four skills of the package and what each is for (`pose-a-problem`, `find-a-passage`, `suggest-topics`, `walk-from-themes`);
    - it says that `walk-from-themes` follows one kind of link, chosen with `--kind`;
    - it says that setting aside the books of the problem's own field depends on what the owner asked for, as step 5 of `pose-a-problem` says;
    - it says that the package must be installed again in a project before its agents get a changed skill or helper, as `engine/README.md` already says.
  - The sentence of the status note on the package: it names the walk beside search, read and problem-search, and speaks of skills, not "a skill".
  - The status note's "cannot be searched yet" and its "Not built yet: ... the search and links between themes", and the paragraph "Planned, not built": they say that themes can be searched by meaning from the engine's command line (`theme-search`, which the package does not offer) and are linked in three weaves that the walk follows, the one way an agent in another project reaches themes, as `engine/README.md` and `package/kb/module.json` show, and they no longer list the search and links between themes as not built. The rest of those two lists is not judged here and stays as it is, except that "while the owner is away" in the sentence edited becomes "unattended".

## Non-goals

- Any code, test, skill, spec or roadmap. Text-only: the crawl approval is not touched.
- The docstring of `engine/kb/problem.py`, which says the same about setting aside. A change there voids the crawl approval, so it waits for other engine work.
- The other entries of the two not-built lists in the top README (the trial on the owner's problems, and the program that adds sources by itself). Whether each is built is a different question; step 3 puts it on the owner's list.
- The table "Where the work stands". Its rows record each plan and its result as of that plan (the first row says the package "has since gained `problem-search`"); bringing it up to date is a different topic, added to the same item.
- Whether `theme-walk` has been run through the package. The README says it has not. No plan's Result records a run of `wb run kb theme-walk`; the trial of 2026-11-14 called `python3 -m kb theme-walk` directly. So the sentence stays.
- Installing the package; that is the owner's.

## Assumptions and constraints

- What the package holds, read at `3df4e01`:
  - the four skills in `package/kb/harness/neutral/skills/`;
  - the helper's `WALK_KINDS`, its `USAGE` and `theme_walk`, which adds `--kind` only when the caller gave one;
  - the skill `walk-from-themes` as Increment B of the plan `2026-12-03-let-an-agent-walk-the-weaves-of-same-problem-and-fit-together` left it;
  - step 5 of `pose-a-problem`, with its three cases.
- **What reads `README.md`.** `engine/tests/test_crawlschedule.py` (`TheReadme`) reads its crawl section and a count of headings. The edit does not touch them, but the test is run to show it.
- Each sentence added is checked against the file it describes before it is written.
- The owner's list has `add`, `show`, `list` and `drop`, and no command to change an item.

## Completion criteria

1. **`engine/README.md`:** the helper's synopsis of `theme-walk` names `--kind` with its three words, as the helper's `USAGE` does, and says it is passed only when given. The paragraph names `walk-from-themes`. The sentence on the skills names all four.
2. **`README.md`, the package and the problem search:**
   - The package bullet names the four skills and says the walk takes a kind.
   - Both statements on setting aside (the problem-search bullet and the package bullet) are conditioned as step 5 of `pose-a-problem` is.
   - It says a project needs the package installed again to get a change.
3. **`README.md`, the status note and "Planned, not built":** the note names the walk among what the package lets an agent do and speaks of skills in the plural; neither passage says that themes cannot be searched or that the search and links between themes are not built.
4. Step 2's search finds no other unconditioned statement on setting aside a field and no other stale statement on the package's skills or walk synopsis, or that theme search or links are not built, in either file, or each such statement is recorded as deferred with a reason; hits that are about neither are noted as unrelated. No other passage of either file is changed, and `TheReadme` passes.

## Increments

### Increment A — The two READMEs

**Outcome:** criteria 1 to 4.
**Dependencies:** none.
**Affected areas:** `README.md`, `engine/README.md`.
**Steps:**
1. Read the helper's `USAGE` and `theme_walk`, the four skills' opening paragraphs, step 5 of `pose-a-problem`, and the paragraphs of `engine/README.md` on `theme-search` and the weaves at `3df4e01`. Edit the seven passages from them.
2. Search both files after the edit, with patterns that also catch a phrase wrapped across a line:
   - `grep -n -i -E 'set aside|aside the|set$' README.md engine/README.md`;
   - `grep -n -i -E 'skill|has since gained|kb theme-walk' README.md engine/README.md`;
   - `grep -n -i -E 'not built|searched yet|owner is away' README.md`.
   Read each hit. Record a hit outside the seven passages that is a statement on setting aside a field, on the package's skills or walk synopsis, or that theme search or links are not built, as deferred with a reason; note the others as unrelated.
3. Add one item to the owner's list for the other entries of the top README's two not-built lists (the trial, and the program that adds sources) and the table "Where the work stands".
4. Get a review by the `reviewer` agent, and judge and record its findings.
5. On the owner's word, commit through `wb run safe-git describe commit` and `wb run safe-git commit`, with the expected head, the two paths and the trailer `#A`. Then, keeping the printed text of each drop in the reply:
   - drop the item on the README synopsis without `--kind`;
   - drop the item on setting aside, and add it again for the `problem.py` docstring alone.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_crawlschedule.TheReadme`; step 2's three searches; and `wb run code-work check`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-03-say-in-the-readmes-what-the-kb-package-offers-for-the-walk#A`.

## Verification for the plan as a whole

A's recorded verification is the plan's.

## Risks and sensitive actions

None identified: text only, in two documents. No engine file changes, so the crawl approval stands.

## Review record

**The `reviewer` agent, 3 rounds of 3.** Converged: rounds 2 and 3 had no blocking findings.
- Round 1, 2 blocking and 8 not blocking, all applied:
  - F1: the problem-search bullet of `README.md` also says the caller sets aside the books of the problem's own field. It is added to the scope, and the setting-aside item is added again for the docstring alone.
  - F2: the Goal promised the skills in either README, but `engine/README.md` was only to get `--kind`. Its sentence on the skills, and the naming of `walk-from-themes`, are added.
  - F3: the status note's "a skill" becomes plural.
  - F4, F5: the deferred item names all three statements that theme search is not built, and the table.
  - F6: the owner's list has no command to change an item, so the item is dropped and added again.
  - F7: step 2 names two searches that catch a phrase wrapped across a line.
  - F8: `--kind` is passed only when given.
  - F9: the commit names the git helper.
  - F10: `Specs:` is none, with the reason.
  - The non-goal on the package run cites the record, not this session.
- Round 2, 2 not blocking, applied:
  - N1: only hits about setting aside a field, or the package's skills or synopsis, are recorded as deferred; others are noted as unrelated.
  - N2: the problem-search bullet points to step 5's three cases.
- Round 3, on the widened scope (below), 3 not blocking, applied:
  - N3: the verification names three searches.
  - N4: a hit saying theme search or links are not built is recorded as deferred.
  - N5: the status note says `theme-search` runs from the engine, not the package, which reaches themes only through the walk.

**Codex, through the review engine** (rounds 1 and 2 `gpt-5.6-terra`, round 3 `gpt-6.1-sol`):
- Round 1, on the first draft: no findings.
- Round 2, on the revision: R2-F1 (major), applied. The plan kept the README's claims that theme search and links are not built while adding the walk beside them. The scope now corrects those claims in the status note and "Planned, not built"; the other entries of those lists stay deferred.
- Round 3, on the widened scope: no findings. Converged.

## Deferred work

- The docstring of `engine/kb/problem.py` on setting aside, with the next engine change.
- The other entries of the top README's two not-built lists, and the table "Where the work stands".

## Result

Approved by the owner at level `ask` after the plan commit `c0e8f45`.

### Increment A

**Steps 1 and 2.** The seven passages were edited from the sources at `3df4e01`. `git diff -U0` shows six hunks, which are those passages, since the two package bullets are adjacent, and nothing else. Step 2's three searches found every hit inside an edited passage or in one of these:
- already conditioned: `engine/README.md`, the problem-search bullet;
- the table "Where the work stands": deferred;
- the remaining not-built entries, the trial and the program that adds sources: deferred.

**Step 3.** One item was added to the owner's list for the deferred entries and the table.

**Step 4.** The `reviewer` agent, 1 round of 3, found no blocking findings and checked each new statement against the helper, the four skills, `module.json` and `engine/README.md`. It raised one finding, applied: in the problem-search bullet an "it" could be read as the engine; it now says "the caller".

**Verification:**
- `engine/.venv/bin/python -m unittest engine.tests.test_crawlschedule.TheReadme`: 7 tests, OK, rerun after the last edit;
- step 2's three searches, as above;
- `wb run code-work check`: no problems.

No engine file changed, so the crawl approval stands.
