# Do not call a book partly converted only because its two extractors disagreed

Status: Completed
Created: 2026-12-12
Candidate: none (a correction that follows from a sample of the books the engine marks partial)
Specs: reading, book

## Goal

A keyword search result, a read and a comparison no longer call a book's text partial only because the two extractors of a web page returned different amounts, when the longer of the two is of some length. The disagreement is still said, as its own fact.

Why: 390 of 3,072 current versions were marked partial on 2026-12-12, 380 of them only because one extractor returned much less than the other. The converter keeps the longer output of such a page. In a sample of 21 of them, seven from each of three ranges of the size ratio, the kept text was the longer in all; what it had beyond the shorter was text of the work in 14 and mostly menus and other page furniture in 7. `compare` gives no answer for any of these books, and a researcher is told their text is partial.

## Scope

- One rule in the engine that tells a mark made only by the disagreement of the extractors, with a longer output of at least 1,000 characters, from every other.
- `completeness` of a search result and of a read: `partial` is false for such a version, and a new field `extractors_differ` says that they disagreed, whether or not other reasons stand beside it. The reasons stay as they are.
- `compare` reads such a book whole and lists the differences, and says `extractors_differ` for that side.

## Non-goals

- The rule of the converter, which extractor's output is kept, and the stored check of a version: unchanged, so no book is converted again.
- A change to the format of the index or a rebuild of it.
- Cards, which take `partial` from the stored check, and so card and meaning search results: unchanged (see Deferred work).
- Finding a page behind a paywall, or text that both extractors missed.

## Assumptions and constraints

- The index holds the reasons of each version as the converter wrote them, and the reason for a disagreement starts with the fixed words `one extractor returned much less text than the other`.
- The mark is lifted only when a version is marked partial, has at least one reason, every reason is that one and the larger count the reason names is at least 1,000 (`DIFFERS_FLOOR`). With any other reason (the end of the file not read, little text for the size of the file, one the engine does not know, or none), a smaller larger count or a count that cannot be read, it stays partial. A page built by scripts, where one extractor returns nothing and the other a few lines of menus, so stays marked. None of the 380 is under the floor on 2026-12-12; 18 are under 1,500.
- A floor on length cannot tell a page behind a paywall whose menus are long: one such page of the sample has 2,733 characters and would no longer be marked.
- A read of a conversion other than the one in use, which for such a page is the shorter one, keeps `partial` true.
- The kept text of such a page is the longer output but need not hold everything the shorter one had: in the sample two books had about 1,400 characters that only the shorter held.
- The change is in `engine/kb`, which voids the approval of the crawl: it is built in the main checkout only while the stop file exists and no `kb` process runs, and the owner approves the crawl again.
- The skill of the package changes, so the owner approves the package and brings each project that uses it up to it.
- **Builder's choice, for the owner to accept with the approval of the plan:** the rule is applied when the index and the version are read, not by changing what the converter stores.

## Completion criteria

1. On a test index, a version marked only for the disagreement, with the larger count at or over the floor, has `partial` false and `extractors_differ` true in a search result and in a read. A version under the floor, or marked for another reason together with the disagreement, has `partial` true and `extractors_differ` true; one marked for another reason alone has `partial` true and `extractors_differ` false. A read of the conversion that is not in use has `partial` true.
2. `compare` lists the differences for a pair whose version has the mark lifted and says `extractors_differ` for its side, and gives no list for a version that stays partial.
3. On the real index, read only, the Result records how many current versions stay partial (10 are expected: the 390 marked less the 380), and what `compare` says of the books `01M9A7DQS7A6R6DK6SRP8TT15Y` and `01M9A7GSVQMK1WVCNGP3RQTK11`, the cribbage copies of the retest.
4. The two specs, the README of the engine where it speaks of a partial extraction and the skill say what `partial` and `extractors_differ` mean.

## Increments

### Increment A — Say that the extractors disagreed instead of calling the text partial

**Outcome:** as the completion criteria say. `extractors_differ` is a boolean in every `completeness` and in each side of a comparison.
**Dependencies:** none.
**Affected areas:** `engine/kb/convert.py` (the words of the reason as one name and the function that tells the case; no change of what the check stores), `engine/kb/search.py`, `engine/kb/read.py`, `engine/tests/test_convert.py`, `engine/tests/test_search.py`, `engine/tests/test_read.py`, `docs/specs/reading.md` (the comparison is described under an item marked agreed), `docs/specs/book.md`, `engine/README.md`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`.
**Steps:**
1. Write the tests first: the function on no mark, only the disagreement at, over and under the floor, a count that cannot be read, each other reason alone and with it, a mark with no reason and reasons that are not a list of texts; a search result and a read for the disagreement and for another reason; a read of the conversion not in use; a comparison of each.
2. Add the function and use it where `completeness` is built in a search and a read and where a comparison decides whether a book was read whole.
3. Say the two fields in the specs, the README and the skill.
**Verification:** `python3 -m unittest engine.tests.test_convert engine.tests.test_search engine.tests.test_read`; `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; `wb run code-work check`; the read-only run on the real index of completion criterion 3.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-do-not-call-a-book-partly-converted-because-its-two-extractors-disagreed#A`.

## Verification for the plan as a whole

The one increment's verification is the verification of the plan. No wider run: the stored check, the converter's choice and the index format do not change.

## Risks and sensitive actions

- A page where the shorter extractor held something the longer lacks is no longer called partial (two books of the sample, about 1,400 characters each), and `compare` can list that text as held only by the other copy. This gives up, for these books, the caution that made `compare` refuse them. The field and the reasons still say that the two disagreed.
- No new input, permission or network access.

## Review record

- Reviewer agent (read only, whole plan, nothing run), one exchange: one blocking finding and seven others. Applied: the mark is lifted only when the longer output holds at least 1,000 characters; a read of the conversion not in use keeps the mark; what `extractors_differ` is for a mixed mark; the goal names keyword search and card results are deferred; `docs/specs/book.md`; the expected result of criterion 3; the risk to `compare`. The count on the real index: 380 marked for the disagreement only, none under 1,000 characters and 18 under 1,500.
- Codex (`gpt-5.6-terra`), 1 round of 3, converged with no findings.

## Deferred work

- What a card says of such a book: card and meaning search results still call it partial while keyword search does not, a card marked partial may keep fewer key ideas, and stored cards would not change by this plan.

## Result

### Increment A

- Done: `shown_partial` tells a reader `partial` and `extractors_differ` in a search result, a read and a comparison. The stored check and the converter are unchanged.
- The read cases are tested in `engine/tests/test_search.py`; `engine/tests/test_read.py` needed no change.
- Verification: `engine.tests.test_convert`, `test_search` and `test_read` 529 tests OK, then `test_convert` 207 OK with the cases of a cut file added; `engine.tests.test_package` 242 OK; `wb run code-work check` no problems.
- Real index, read only: of 3,072 current versions, 390 are marked, 10 are told partial (all for little text for the size of the file) and 380 say `extractors_differ`. `compare` of `01M9A7DQS7A6R6DK6SRP8TT15Y` and `01M9A7GSVQMK1WVCNGP3RQTK11`, the two cribbage copies, reads both whole and finds one block on each side that the other does not hold.
- Review: reviewer agent, no blocking findings; applied: two docstrings, the two places of the README of the engine, the read of the conversion not in use in the spec of books, the cases of a cut file, this Result. Codex (`gpt-5.6-terra`), 1 round, converged with no findings.
- Left for the owner: take up the new package in the projects that use it; approve the crawl again and restart it.
