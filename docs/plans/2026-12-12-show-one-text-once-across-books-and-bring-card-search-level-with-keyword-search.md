# Show one text once across books, and bring card search level with keyword search

Status: Completed
Created: 2026-12-12
Candidate: none (follow-ups from the use of the search by a researcher, which the owner asked to have planned together)
Specs: reading, card

## Goal

A page of keyword search results is not filled by one text that many books hold. Card search says a text is partial only where keyword search would, and finds a word in either its British or American spelling.

One measured case: the word `loading` matched 652 different texts, yet one notice held by 79 books filled all ten results.

## Scope

- Keyword search: one result for a text that several books hold, with the other books named on it.
- The `find-a-passage` skill: say what the new field means, and name the shelf `default` beside `holding` as a shelf not to narrow to.
- Card search: the `partial` field of a result, the label on newly made cards, and British and American spellings in the word search of cards.
- What says it: the reading and card specs, the engine README and the skill.

## Non-goals

- Plurals and other word forms. How often they hide a passage is not measured.
- Saying that two books share sentences inside blocks that differ. It needs the owner's design decision.
- Leaving out a second result of one book that adds little. What counts as a different passage is not decided.
- The heading rules (table rows without a bar, tables of words, reference entries without a year, a caption verb behind a quotation mark). They change what the index stores, so they need a rebuild and their own samples.
- The difference in character counts of two copies. It needs a diagnosis first.
- Making stored cards again.
- Ranking. The order of the results that are shown does not change.

## Assumptions and constraints

- **The same text** means the whole text of the row the search returns (a block, or one piece of a block longer than a piece, at most `CHUNK_CHARS`), folded as `_cap` folds it (lower case by `casefold`, runs of white space to one space), is equal. A row that differs in one word is another text, and two long blocks that share a piece show that piece once. No length limit: a short repeated line is what fills a page.
- **Which result stands for it:** the best-ranked one. It gets `also_in`, at most 5 entries of `book_id` and `title` (cut to 100 characters, so that 20 results stay under the helper's limit of output), and `also_in_count`, the number of other books seen with that text, which may be fewer than the library holds. A book left out this way can still be searched with `--book`.
- **With the cap and the window:** collapsing happens as the rows are capped, in each window, before the limit is counted. A row that is collapsed does not use one of its book's two places. A book that has its two results is not read further, so its rows add nothing to `also_in`. A book all of whose rows are collapsed is named in `also_in`, and its copies of the same work are not listed.
- **A question heading with a following passage** (a result that would carry `followed_by`) is never collapsed, because the passages that follow differ.
- **The measuring tools** `trial` and `problemtrial` ask the search for uncollapsed results, so their counts of books found mean what they meant.
- A search held to one book (`--book`) is unchanged and has no `also_in`.
- Collapsing is done at search time, on the index as it is. No rebuild.
- **Card partial:** a card is shown as not partial when every reason it gives is a conversion reason that `convert.shown_partial` would lift, read without the prefix `the conversion is partial: `. Any other reason keeps it partial. Card search, search by meaning, `problem-search` and `card-show`'s `partial` field use that one rule. The stored card and its printed text do not change, so an old card's text can still say why it was marked while the field says `false`.
- **A newly made card** leaves lifted reasons out of `partial_reasons`, so its text does not call it partial; `conversion` keeps the stored mark and its reasons.
- **Card spellings:** the same list, `engine/kb/spelling.py`. Both spellings are asked, the groups joined by an explicit `AND`; `matched`, the excerpt and `excerpt_mark` follow either spelling; the card search does not weigh them as one word as keyword search does, so a rare spelling may rank higher.
- Search by meaning is not changed, apart from the `partial` field, which both card searches build in one place.
- A change in `engine/kb` voids the approval of the crawl. The three increments are built in one worktree, so the owner can have them copied to the main checkout together and approve the crawl once.
- The skill is part of the package, so the changed package needs the owner's approval before other projects get it.
- **Builder's choices, for the owner to accept with the approval of the plan:** identical text is collapsed even when it is a real passage that several books quote; `default` is named in the skill; old cards are corrected in the result field only.

## Completion criteria

1. On a test index, a text that three books hold is one result with the other two in `also_in`, the places it freed go to other texts up to the limit (also a third passage of a book whose first two were shared), a text that differs by a word is its own result, a question heading with a following passage is not collapsed, and a search asked for uncollapsed results gives all three. With seven books holding one text, one with an overlong title holding control characters, the best-ranked is the result, `also_in` has exactly five entries with cleaned titles of at most 100 characters, and `also_in_count` is six.
2. A search held to one book gives the same results as before.
3. On the real index, read only, for `loading` and the twenty queries of the 2026-12-12 boilerplate measurement: a comparison of the whole row text of each top ten, read from the index by the result's book and locator, finds no two equal but for question headings; no search gives a note that it reached its time limit; and the Result records the times before and after.
4. A card whose only reasons are lifted ones has `partial` false in a card search result, in `card-search --meaning`, in `problem-search` and in `card-show`; one with any other reason stays true in each; a newly made card with a lifted reason only is not partial and lists no such reason.
5. A card search for one spelling, alone and with a second word, finds a card that holds the other, in each `--in` side, with `matched` naming the field, an excerpt that shows the word and the item's `excerpt_mark` where the field is a list of marked items.

## Increments

### Increment A — One result for one text

**Outcome:** keyword search shows a text once, with the other books that hold it.
**Dependencies:** none.
**Affected areas:** `engine/kb/search.py`, `engine/kb/trial.py`, `engine/kb/problemtrial.py`, `engine/tests/test_search.py`, `docs/specs/reading.md`, `engine/README.md`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`.
**Steps:**
1. Write the tests of criteria 1 and 2 first, then the change.
2. Say it in the spec, the README and the skill, and name `default` beside `holding` in the skill.
3. Run the searches of criterion 3 before and after.
**Verification:** `engine/tests/test_search.py`, `test_trial.py`, `test_problemtrial.py`, `test_package.py`, criterion 3; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-show-one-text-once-across-books-and-bring-card-search-level-with-keyword-search#A`.

### Increment B — The partial label of cards

**Outcome:** card results and new cards say partial by the rule keyword search uses.
**Dependencies:** none.
**Affected areas:** `engine/kb/card.py`, `engine/kb/catalog.py`, `engine/kb/__main__.py`, `engine/tests/test_card.py`, `engine/tests/test_catalog.py`, `engine/tests/test_vectors.py`, `engine/tests/test_problem.py`, `docs/specs/card.md`, `engine/README.md`.
**Steps:**
1. Write the tests of criterion 4 first, then the change.
2. Read what else uses a card's `partial` for one that would act differently, and record it in the Result.
**Verification:** `test_card.py`, `test_catalog.py`, `test_vectors.py`, `test_problem.py`, `test_cardmake.py`; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-show-one-text-once-across-books-and-bring-card-search-level-with-keyword-search#B`.

### Increment C — Spellings in the card search

**Outcome:** the word search of cards finds either spelling.
**Dependencies:** none.
**Affected areas:** `engine/kb/catalog.py`, `engine/kb/search.py` if its matching of a listed word is shared, `engine/tests/test_catalog.py`, `docs/specs/card.md`, `engine/README.md`.
**Steps:**
1. Write the tests of criterion 5 first, then the change.
2. Say it in the spec and the README.
**Verification:** `test_catalog.py`, and `test_search.py` if `search.py` changed; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-show-one-text-once-across-books-and-bring-card-search-level-with-keyword-search#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands. `test_catalog.py` is rerun after C, which changes a file B changed. No whole-suite run.

## Risks and sensitive actions

- A passage that several books truly share now shows as one result; a reader who counts results as sources would count fewer, and `also_in` says which books were left out.
- Reading whole blocks to compare them costs time on a query with many matches. Criterion 3 measures it.
- Book titles in `also_in` are outside text, shown cleaned and cut as other titles are.

## Review record

- Reviewer agent (read only), 2026-12-12: one blocking finding, what is compared (the row, not the whole block), applied. Also applied: how collapsing meets the cap, the window and copies; question headings; the trial tools; a checkable criterion 3; the size of `also_in`; what a new card stores; `card-show`; the query and matching of spellings; the skill's one path.
- Codex, 2026-12-12, 3 of 3 rounds, converged (`gpt-5.6-terra`, the last round `gpt-6.1-sol`). Applied: the bound of `also_in` tested with seven books; the partial rule tested for search by meaning and `problem-search`.
- Built increments, reviewer agent (read only), 2026-12-12: one blocking finding, that a listed word's other spelling was found inside other words in a card's excerpt (`labor` in `laboratory`), applied. Also applied: the README sentence that said card search keeps to the spelling typed; a test of a larger window with a shared text. Left as it is: the older grouping and cap tests ask for uncollapsed results, because their books share text on purpose.
- Codex, built increments, 2026-12-12 and 13 (`gpt-5.6-terra`): A and B no findings in one round each; C two findings in two rounds, both missing test cases of criterion 5 (a marked topic and key idea found by the other spelling; a two-word search of the neutral side), both applied, and no finding in the third.

## Deferred work

The non-goals that are on the todo list stay there.

## Result

Built on 2026-12-12 in a separate worktree from commit `6e7b2bd`, increments A, B and C together, then copied to the main checkout and committed one increment at a time: A `029acb3`, B `769c0d3`, C in the commit that holds this line. Each state was tested before its commit: after A, 606 tests (148 skipped); after B, 601 tests; after C, `test_catalog` (103 tests) with the two tests added in review, and `test_search_once`.

**Verification**, run there with `python -m unittest`: `test_search_once`, `test_search`, `test_catalog`, `test_card`, `test_vectors`, `test_problem`, `test_cardmake`, `test_trial` and `test_problemtrial`, 967 tests with one failure, a new test that asked for too few results; corrected, `test_search_once` passed (7 tests). `test_package` passed with 148 tests skipped, as no workbench checkout was named, so the packaged skill was not exercised.

**Criterion 3**, read only on the real index, the twenty queries, engine before (`6e7b2bd`) and after, each result's whole row text read from the index by book, version and locator. Before, a text repeated within the top ten in 8 of the queries (9 of 10 results for `loading` and for `community and excellence`; two results of the other queries could not be read back this way). After, every result was read back, no text repeated in any top ten, and no search gave the time-limit note. `loading` gave ten distinct results, the first naming 77 other books. Times: the first run before took up to 0.51 s with a cold cache; run again, before and after were each 0.00 to 0.03 s for every query. The times were taken before the last change, which touches card excerpts and not the search of passages.

**What else reads a card's `partial`** (step B.2): `catalog.result_of`, `card-show`, the validation rules of `card.py` and the report of `cardmake.py`. Nothing was found that acts wrongly on a new card that lists no lifted reason.

Completed on 2026-12-13: the three increments are committed and pushed, and the owner approved the crawl again for the changed engine.
