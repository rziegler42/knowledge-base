# Bring stale statements in the docs up to date

Status: Completed
Created: 2026-12-04
Candidate: none (corrections that follow from findings: statements of the READMEs and three specs that later work made untrue)
Specs: docs/specs/theme-walk.md, docs/specs/shelf.md, docs/specs/knowledge-base.md

## Goal

The two READMEs and three specs say what is true now on six points that later work left behind, each a statement of fact and none a
change of direction. When the plan is done:

1. The READMEs say what the skills tell an agent since the plan `2026-12-03-let-an-agent-read-the-card-of-a-book-through-the-kb-helper`:
   `pose-a-problem` and `walk-from-themes` read a book's card first, and `find-a-passage` names `card`.
2. `docs/specs/knowledge-base.md` names `card` among the helper's arguments that send nothing out.
3. `docs/specs/theme-walk.md` gives its count of themes without a link as the count of the first build of the weave, not of the library now.
4. `docs/specs/shelf.md` gives its count of moved books as the first 20, checked on 2026-11-16, and says the crawl has moved books by the
   model's pick since, with a dated count; and its list of what is not built no longer counts the crawl's moves of the books it fetched
   itself as unbuilt.
5. The top README's status note and its paragraph "Planned, not built" no longer list the trial of cross-field search, the trial of the
   walk on the owner's problems and the program that adds sources unattended as not built, give the walk trial's result as unclear, and
   no longer say `theme-walk` has not been run through the package.
6. The top README's table "Where the work stands" says where it ends and where the later plans are.
7. `docs/specs/theme-walk.md` records, under "Reported, not measured", the second use by an agent in another of the owner's projects
   (2026-12-04, the first with `card`). The entry was written on the owner's word before this plan was approved and is committed with it.

## Scope

- `README.md`: the status note (about lines 10-16), the skill bullets (about lines 66-71), the paragraph after them that says
  `theme-walk` has not been run through the package, the paragraph "Planned, not built" (about lines 84-86), and one sentence under the
  heading of the table "Where the work stands".
- `engine/README.md`: the paragraph on the package's skills (about lines 913-919).
- `docs/specs/knowledge-base.md`: the sentence "`search` and `read` still send nothing out" (about line 89).
- `docs/specs/theme-walk.md`: the sentence "52 of the 1,805 themes of the owner's library have none." (line 45), and the entry of
  Goal 7 after the first "Reported, not measured" entry, already written and committed with this plan.
- `docs/specs/shelf.md`: the parenthesis "for the 20 books moved so far" (line 341) and the sentence "The moves so far are the 20 books
  the owner had answered" (line 343), and in the sentence after it, "Not built: moving books the owner has not answered", the words
  that make an exception of the books the crawl fetched itself.

## Non-goals

- Any file under `engine/kb`. The comment of `engine/kb/weave.py` and the docstring of `engine/kb/problem.py` on the owner's list stay
  there, to be folded into the next engine change, because an edit under `engine/kb` voids the crawl approval.
- Adding rows to the table "Where the work stands" for the plans after 2026-11-10 (about 80). The sentence of Goal 6 points to
  `docs/plans/` instead; the owner may ask for the rows as later work.
- Any statement of direction: no roadmap, no decision and no spec's direction changes.
- A new count of themes without a link in today's weaves.

## Assumptions and constraints

- The counts and facts each correction states come from the files named here:
  - the first build of the weave of same mechanism: 7,966 links over 1,805 themes, 52 with no link (`docs/specs/weave.md`, Evidence);
  - the trial of cross-field search: the plan `2026-11-10-trial-of-cross-field-search`, Completed, with the owner's decision not to go
    on to judging pairs now;
  - the unattended crawl: `docs/specs/population.md` and the plans `2026-11-16-…-unattended-crawl`; it runs today on the owner's
    machine;
  - a walk through the package by an agent in another of the owner's projects: `docs/specs/theme-walk.md`, "Reported, not measured";
  - the moves: the first 20 books, moved on 2026-11-16 by the owner's answers (the plan of the move, its Result); the count of books
    moved since is read from the owner's library, read only, when the increment runs, and given with its date.
- The trial of the walk on the owner's problems (`theme-weave#extrapolation-trial`) was run: the plan
  `2026-11-14-try-the-walk-on-the-owners-problems`, Completed, and `docs/specs/theme-walk.md` ("The agent trial was run"), whose result
  is that whether the wide call adds anything over asking the ordinary search for more is unclear.
- The crawl moves the books it fetched itself by the model's pick under the crawl plan's standing approval (`docs/specs/population.md`).
- No file under `engine/kb` changes, so the crawl approval stands.

## Completion criteria

1. Each of the seven points of the Goal holds, in the files named under Scope.
2. No other text changes, and no file under `engine/kb` changes (`git diff --stat HEAD -- engine/kb` empty).
3. `wb run code-work check` reports no problems, and `git diff --check` is clean.

## Increments

### Increment A — The six corrections and the recorded use

**Outcome:** the READMEs and the three specs say what is true now on the six points, and the spec of the walk records the second use.
**Dependencies:** none.
**Affected areas:** `README.md`, `engine/README.md`, `docs/specs/knowledge-base.md`, `docs/specs/theme-walk.md`, `docs/specs/shelf.md`.
**Steps:**
1. Count the books the crawl has moved by the model's pick, read only from the owner's library, and note the date.
2. Make the corrections of the Goal, in the words of each file, each citing its source as listed under Assumptions.
3. Search the five files for the old statements ("52 of the 1,805", "20 books moved so far", "`search` and `read` still send nothing",
   "has not been", "Not built yet", "Planned, not built") and check that each that remains is still true.
**Verification:** `wb run code-work check`; `git diff --check`; `git diff --stat HEAD -- engine/kb` empty; `git diff --stat` lists only
the five files of Affected areas. No tests: the change is text that no test reads, except the skill and package texts, which are not
changed.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-04-bring-stale-statements-in-the-docs-up-to-date#A`.

## Verification for the plan as a whole

The increment's verification is the plan's. After the review by the `reviewer` agent, its result and review record are written here, and
it is committed only on the owner's word, through `wb run safe-git commit` with the full head it expects, exactly its Affected areas and
this plan, and its `Plan:` trailer.

## Risks and sensitive actions

None identified: text of documents only; reading the library for one count, read only.

## Review record

### Increment A, review round 1 of 3 (the `reviewer` agent, read only; 2026-12-04)

Outcome: blocking finding; 1 exchange. Stopped for the owner, who said to fix F1 and F2; the plan was revised for both (Goal 4 and 5,
Scope, Assumptions) and approved again.
- **F1 (blocking): the walk's trial was run.** The plan `2026-11-14-try-the-walk-on-the-owners-problems` (Completed, candidate
  `theme-weave#extrapolation-trial`) ran it on five problems the owner chose, and `theme-walk.md` records the result; the assumption
  of this plan that it is not built is wrong, and the README still says so in two places. Confirmed against both files. Not applied:
  correcting it changes an assumption and the Goal of this plan, which needs the owner's new approval.
- **F2 (not blocking): `shelf.md` now says the crawl moves books on the model's pick, and the next sentence, outside the Scope, still
  says that moving books the owner has not answered is not built.** Confirmed against `population.md`. Not applied: outside the Scope;
  left for the owner with F1.
- **F3 (not blocking): the README named three of the cross-field trial's four searches.** Applied: it names the keyword search of the
  text and of the cards.

### Increment A, review round 2 of 3 (the same reviewer; 2026-12-04)

Outcome: no blocking finding; 2 exchanges in all.
- F1, F2 and F3 found fixed against the revised plan and the sources.
- **Wording (not blocking): the exception in `shelf.md` read as if it took in the next item of the list.** Applied: the exception is in
  parentheses.
- **A question, outside the Scope: whether "placement at capture", still in the list of what `shelf.md` says is not built, is now done
  by the crawl, which proposes and moves a book in the run that captured it.** Not applied; put on the owner's list.

## Deferred work

- The comment of `engine/kb/weave.py` and the docstring of `engine/kb/problem.py`, for the next engine change.
- Rows of the table "Where the work stands" for the plans after 2026-11-10, if the owner wants them.

## Result

### Increment A (committed on 2026-12-04)

- **Changed:** `README.md`, `engine/README.md`, `docs/specs/knowledge-base.md`, `docs/specs/theme-walk.md`, `docs/specs/shelf.md`, on
  the seven points of the Goal; the entry of Goal 7 was committed with this plan in `f5dc7ee`.
- **The count of moves**, read on 2026-12-04, read only, from the `reshelved` events of the books' event logs in the owner's library:
  1,923 books, 20 on 2026-11-16 and 419 on 2026-11-20 by `place-apply`, 1,484 by the crawl on the model's pick.
- **Revised once:** the first review found that the walk's trial had been run, which the plan assumed it had not, and a contradiction
  in `shelf.md`; the owner said to fix both, the plan was revised and approved again, and both were fixed.
- **Verification:** `wb run code-work check` no problems; `git diff --check` clean; `git diff --stat` lists the five files and this plan;
  `git diff --stat HEAD -- engine/kb` empty; the old statements of Step 3 are gone from the five files, and the rest that the search
  found are about other things and still true.
- **Not run:** no tests, as the plan says: no text that a test reads changed.
