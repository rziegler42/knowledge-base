# Tune the keyword search after its first real use

Status: Completed
Created: 2026-12-11
Candidate: none (a correction that follows from a finding: the cribbage session's first use of the new search on 2026-12-11 showed that the heading demotion of the plan `2026-12-11-improve-the-keyword-search-results` does not work on real queries, and the owner chose a cap of two blocks per book)
Specs: reading

## Goal

A keyword search of a one-word term returns passages first, at most two blocks of any one book, with no block repeated in a book, and says plainly what went wrong when a filter names a kind or shelf that does not exist. When the plan is done, the search of `cribbage` on the real library does not return ten headings of one book, a repeated page header shows once, a copy shows its content hash, and a partial result says in one line how many of the words it holds.

## Scope

- `engine/kb/search.py` (the heading tier, the cap and the dropping of repeated text, the `content_hash` of a copy, the notes), `engine/kb/__main__.py` (the lines printed on standard error), `engine/tests/test_search.py`.
- `docs/specs/reading.md` and `engine/README.md` where they describe the ranking and the grouping, and the skill `package/kb/harness/neutral/skills/find-a-passage/SKILL.md` and its tests in `engine/tests/test_package.py` where they describe the results.

## Non-goals

- A change of the index (`FORMAT` stays 3): the heading rule and the cap are computed when a search runs, from what the index already holds.
- Stemming, a filter by topic and the demotion of navigation and advertising pages: the owner's todo list holds them.
- The reason of a failed fetch in `crawl-topic books` (it is the queue's own text), the time a walk took in the helper, and the exploration lane of the theme walk: separate items.
- Removing a reference-list entry that matches the words by chance: it is a match.

## Assumptions and constraints

- The first heading rule (a block of at most 4 words and 60 characters) was set from a small look at three queries. On 2026-12-11 the cribbage session found that the top 12 of `cribbage` are all headings of 5 to 8 words, and that the demotion moved the one-word heading of the one academic cribbage thesis behind them. This plan sets the rule from a measurement over the library and says what was measured.
- A measurement of 30,000 random blocks of the real index on 2026-12-11 (read only): the large majority of blocks of 12 words or fewer do not end in a sentence mark (`.`, `!`, `?`, `:`, `;`), and among blocks of 12 or more words the share that does end in one rises to about half. So a heading is a short block with no sentence end; its limit in words is chosen in Increment A from a second measurement.
- The cap of two blocks of one book is the owner's choice of 2026-12-11. It applies to the blocks of the book that leads a work; the blocks of the copies that were left out stay out.
- This changes `engine/kb` and so voids the crawl approval. The work is built in a worktree and copied into the main checkout only with the crawl stopped, and only on the owner's word, as for the earlier search plan.
- Every behaviour is tested first, then checked against the real index read only, with the results shown to the owner.

## Completion criteria

1. A block is a heading when it has no sentence end (the marks are set in step 3 of Increment A), holds fewer spaces than the limit that Increment A sets from the measurement, and is at most `HEADING_CHARS` characters (the character cap stays, because text of a script with no spaces, a URL or a hash line is a passage however few spaces it holds); a heading ranks after every passage that matches, and inside the heading tier by the index's own measure, as the tier does today. A one-word heading is therefore still found when nothing but headings match.
2. At most two blocks of one leading book are in the results, the best two by the order of the query (in a partial search that order puts the blocks that hold most of the words first); a block whose text, with the case and the white space folded, is the same as that of a better block of the same book is left out. The limit counts the results after the cap, and the window of rows grows until the limit is met or the rows are exhausted or `MAX_WINDOW` is reached, as now; a search that reaches `MAX_WINDOW` with fewer results than the limit returns fewer, as it does today. The copies of a capped book are still listed.
3. A search with `--kind` or `--shelf` that names a value no book has says so on standard error (`the kind ... is not in the library`), and the old line that none of the words is in the library is not printed with it; a filter that matches books but not the words keeps the message for the words. The value in the line is written with `textutil.literal` (an escaped, cut ASCII literal), so a newline or a terminal escape in it cannot forge a line.
4. Each entry of `copies` carries the `content_hash` of that book, or null.
5. A search that returns partial results prints one line on standard error: how many distinct words the best result holds and how many the query has.
6. On the real library, the search of `cribbage` returns no more than two blocks of one book, and passages before headings when passages exist; the figures are recorded in the Result.
7. `python3 -m unittest engine.tests.test_search` and, with `KB_WORKBENCH_CHECKOUT` set, `engine.tests.test_package` pass.

## Increments

### Increment A — A heading is a short block with no sentence end

**Outcome:** the heading tier is set by the shape of the block, with a limit in words that comes from a measurement, and passages rank before headings of 5 to 12 words.
**Dependencies:** none.
**Affected areas:** `engine/kb/search.py` (`HEADING_WORDS`, `HEADING_CHARS`, `_HEADING`), `engine/tests/test_search.py`, `docs/specs/reading.md`, and the one sentence of `package/kb/harness/neutral/skills/find-a-passage/SKILL.md` that says a heading is a passage of four words or fewer, with the test of `engine/tests/test_package.py` that pins it (so the skill is not wrong after this increment).
**Tests that pin the old rule and are changed here, by name:** `test_a_long_block_with_no_spaces_is_a_passage_not_a_heading`, `test_a_block_that_is_only_a_heading_ranks_below_a_passage_that_matches_less_well` (its 15-word passage has no final stop and would become a heading), the fixtures of `PartialMatchTest` that rank by passages with no final stop, `test_the_search_still_returns_the_limit_of_distinct_works_when_duplicates_come_first` (its crowd block is eight words with no end), and the fixtures of `WorkGroupingTest`. Fixture passages get a sentence end, or the limit is read from the constant.
**Steps:**
1. Measure, read only on the real index (with the crawl allowed to run: nothing is written): for the queries `cribbage`, `quantile`, `agent`, `strategy` and `poker`, take the top 100 blocks by the index's measure and count how many are blocks of at most 6, 8, 10, 12 and 16 words with and without a sentence end; and say how many blocks of the 30,000-block sample that end in a mark are of at most 12 words. Choose the limit in words so that, on those five queries, the blocks it calls headings are headings (read 30 of them by eye) and the blocks it calls passages are passages (read 30 of them). Record the table and the choice in the Result.
2. Write the tests first, with the limit taken from the constant: a block of the limit's words with no sentence end ranks after a passage that matches worse; the same block ending in a full stop is a passage; a block of the limit plus one words with no sentence end is a passage; a block ending in a closing quotation mark after a full stop counts as ending in a sentence; a one-word heading is still found when only headings match; a long block with no spaces is a passage, as now. See them fail.
3. Change the rule in SQL, keeping the character cap: a block is a heading when `substr(rtrim(trim(text), '<closers>'), -1)` is not in the set of sentence marks, the count of spaces is below the limit, and `length(trim(text)) <= HEADING_CHARS`. SQLite's `substr` and `rtrim` count characters, not bytes, so the non-ASCII marks work. The closers are the straight and curly quotes, the closing brackets and the CJK closing quotes and brackets, so that a heading in quotes or brackets (`"Cribbage (game)"`) stays a heading and a sentence that ends in `."` or `.”)` stays a passage. The marks are `.` `!` `;`, the ellipsis `…`, and the CJK and fullwidth `。` `！` `；`; the ellipsis counts as a sentence end. `?` and `:` and their fullwidth forms `？` `：` are not sentence marks for this rule (the owner's decision of 2026-12-11, taken when Increment A was built: on the real library 18 of the 25 short blocks that end in a mark in the search of `cribbage` were question headings of a FAQ, and a short block that ends in `:` is the lead-in of a list), so a short block that ends in one of them is a heading; the set is one constant (`SENTENCE_MARKS`) and a test fixes it. The cap `HEADING_CHARS` is raised from 60 to 120 characters, because a title of nine to twelve words is longer than 60 characters and the limit in words is 12. A block keeps its line breaks and the rule counts only spaces, so a block of several short lines with few spaces counts as short, as it does today; a test says so. Keep the tier first and the measure second. Update the reading spec's line on the demotion and the skill's sentence.

The tests of step 2 include these cases, written before step 3: a block ending in `."`, `.")` and `.”)` is a passage; `"Cribbage (game)"` is a heading; a block ending in `。` or `…` is a passage; a block of several lines with few spaces. Step 1's measurement counts the same set of marks as step 3, not only the five ASCII ones, so that the limit is chosen on the rule that is built.
**Verification:** `python3 -m unittest engine.tests.test_search`; then the same five queries on the real index, read only, with the share of headings in the top 10 before and after recorded. No wider run: nothing outside `search.py` changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-tune-the-keyword-search-after-its-first-real-use#A`.

### Increment B — At most two blocks of one book, and no repeated text

**Outcome:** the results show at most two blocks of any one leading book, and a block that repeats a better block of the same book is dropped.
**Dependencies:** A (the order inside a book is the order of the tiers).
**Affected areas:** `engine/kb/search.py` (`_group` and the loop that fills the window), `engine/tests/test_search.py`, `docs/specs/reading.md`, `engine/README.md`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md` and `engine/tests/test_package.py` (the skill's test of the result fields).
**Tests that pin the old behaviour and are changed here, by name:** `WorkGroupingTest.test_the_blocks_of_the_leading_book_stay_results_and_the_blocks_of_its_copies_are_left_out` (three blocks of one book become two), and `test_the_search_still_returns_the_limit_of_distinct_works_when_duplicates_come_first` where the cap changes what it counts.
**Steps:**
0. The rows of `_group` carry no text today; the text is read only for the final leads. Decide where the folding of a block's text is done and say how much text is compared: the text of a row is read with `substr(text, 1, 2000)`, folded in Python (lower case and white space collapsed), and compared only among the rows of one leading book, only for the rows that the cap would otherwise keep, so that the read is bounded by two blocks per book plus the dropped repeats. The cost is checked on the real index in the verification, with the time of a search of `cribbage` recorded before and after.
1. Write the tests first, with the cap as a constant: a book with five matching passages gives two results, the best two; a book with the same running title on five pages gives one result; two blocks that differ only in case or in white space are one; a block of one book is not dropped for matching a block of another book; the blocks of a copy that was left out stay out; with many books each holding many blocks, the search still returns the limit of results, from as many books as it takes (the window grows as it does now); the limit counts results after the cap; a copy of a capped book is still listed in `copies`; in a partial search the two kept blocks are the two that hold most of the words. See them fail.
2. In `_group`, after the leading books are chosen, keep for each leading book its first `MAX_BLOCKS_PER_BOOK = 2` rows in the order of the query, leaving out a row whose text with the case and the white space folded is the same as that of a kept row of the same book. The window loop counts the rows kept.
3. Update the reading spec, `engine/README.md` and the skill `find-a-passage` (it says what `copies` and the results hold): at most two blocks of one book, no repeated text, and what that means for an agent that wants more of a book (`read-start`, or a search with other words).
**Verification:** `python3 -m unittest engine.tests.test_search`, and `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set because the skill's tests change; then the search of `cribbage` on the real index, read only, with the count of books in the first 10 results recorded.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-tune-the-keyword-search-after-its-first-real-use#B`.

### Increment C — Say what the search found, and show the hash of a copy

**Outcome:** an unknown kind or shelf is named as such; a partial result says how many words it holds; a copy shows its content hash.
**Dependencies:** B (the same results and the same notes list).
**Affected areas:** `engine/kb/search.py` (the `copies` entries, the `notes` the search fills), `engine/kb/__main__.py` (the lines on standard error), `engine/tests/test_search.py`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`, `engine/tests/test_package.py`, `docs/specs/reading.md`, `engine/README.md`.
**Steps:**
**Tests that pin the old behaviour and are changed here, by name:** the test at `test_search.py` line 403 that asserts the exact key set of a copy (`book_id`, `title`, `added`, `joined_by`) gains `content_hash`.
1. Write the tests first: `--kind nonsense` and `--shelf nonsense` with words that exist print a line that names the kind or the shelf as not in the library, and the old line about the words is absent (the test checks its absence, not only the presence of the new line); a real kind with words that no book of it holds prints the line about the words; a value with a newline and a terminal escape appears in the line only as an escaped literal; a partial result prints one line `no result holds all N words; the best holds K` (N and K count distinct words) on standard error and nothing is printed for a full match; every entry of `copies` has a `content_hash` key, a hash or null. See them fail.
2. In `search()` (it holds the connection), when the result is empty and a filter was given, check whether the kind or the shelf is held by any version (a read of the `versions` table, which has no index on these columns; the table is small and the time is recorded), and append the note, in a form the command line can tell from a note about the time limit; `__main__.py` prints the old line about the words only when no note names a filter. Add the note for a partial result and the `content_hash` of each copy (it is already one of the selected columns). Update the skill and the specs.
**Verification:** `python3 -m unittest engine.tests.test_search`, and `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; then a search of `cribbage zxqvbn` and of `cribbage` with `--shelf nonsense` on the real index, read only.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-tune-the-keyword-search-after-its-first-real-use#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. B changes which rows are kept, so A's tests are rerun after B, and A's and B's after C. `engine.tests.test_package` is rerun after C, because the skill and the field of `copies` are tested there. The trial modules (`trial.py`, `problemtrial.py`) take the distinct books in order of first appearance, so the cap cannot change a place, but the heading tier of A changes the order of the blocks, and with the cap the 50 blocks of `trial.py` (`FULL_TEXT_LIMIT`, with `text_limit_reached`) reach more books, so recall and noise rise. Unit tests will not show this. `engine.tests.test_trial` and `engine.tests.test_problemtrial` are run after A and after B, and the trial reports from before and after are not comparable; the Result says so and records the last report from before the change. No whole-suite run: the owner has a separate item for that. The engine change is copied into the main checkout with the crawl stopped and needs the owner's new approval of the crawl; the helper is unchanged, so no `wb rerender` is needed, but the skill changes reach a project only through the owner's `wb rerender` (cribbage, after an upgrade).

## Risks and sensitive actions

- The engine change voids the crawl approval, and a copy into the main checkout needs the crawl stopped and a new approval. The owner decides when.
- The heading rule can still be wrong for some library: a short block with no sentence end that is a real passage (a list item, a caption) ranks lower. The measurement and the eye check of Increment A bound this, and the tier only changes the order, never what is found.
- The cap hides blocks of a book that did match. It is the owner's choice; the text says so, and `read-start` and other words reach the rest of a book.
- The new notes print a kind or shelf the caller gave: they are cut and cleaned as the filter values are today. Ask the owner whether to run a security review with `security-review`; this plan adds a line of text from a filter value and no new input.

## Review record

Reviewer agent (one exchange): 11 findings, 3 blocking, all applied or answered in the text.
- Blocking, applied: the character cap stays in the heading rule (a block of a script with no spaces, a URL or a hash line is a passage, and the old test of it stays); the rule is written in SQL with the character set of the sentence marks (the ASCII five, the ellipsis and the fullwidth and CJK marks), the closers that are stripped first, and tests for a closing quote, a bracket, a CJK mark, an ellipsis and a block of several lines; the tests that pin the old behaviour are named in each increment.
- Not blocking, applied: where the folding of repeated text is done and how much text is compared (B, step 0); the window ending at `MAX_WINDOW` with fewer results; the order of a partial search under the cap and a test that a copy of a capped book is still listed; how the old line is kept from printing beside the new note, and a test of its absence (C); the existence check being a read of an unindexed table; a filter value written with `textutil.literal`, with a test of a newline and an escape; the skill's sentence on headings moved into A; the effect on the trial modules, which are run after A and after B; the count in the partial note is of distinct words.
- Not applied: none.

Codex (`review-plan`, round 1 of 3): converged with no findings.

Left for the owner: the approval of the plan, whether to run a security review (the plan names the one new input, a filter value in a note, which is escaped), and when to copy the engine change into the main checkout with the crawl stopped.

## Deferred work

- The reason of a failed fetch in `crawl-topic books`: it is the queue's own text, so a better reason needs the fetch step to record one.
- The time a call took, reported by the helper.
- Stemming, a filter by topic, the demotion of navigation and advertising pages: on the owner's todo list.

## Result

The three increments were built together in the worktree `tune-search` (the engine is copied into the main checkout only with the crawl stopped) and are committed one at a time from the saved state of each.

**Increment A.**

*Measurement (2026-12-11, read only, the real index, Python 3 with the standard library).* For each of five queries the top 100 blocks by the index's own measure, counted by the number of spaces (a block of n words holds n - 1) and by whether the last character, after the closers, is a sentence mark:

| query | spaces < 6 | < 8 | < 10 | < 12 | < 16 | of the < 12: with no end / with an end |
|---|---|---|---|---|---|---|
| cribbage | 26 | 44 | 50 | 56 | 64 | 31 / 25 |
| quantile | 61 | 76 | 79 | 80 | 83 | 71 / 9 |
| agent | 93 | 94 | 95 | 95 | 97 | 95 / 0 |
| strategy | 79 | 81 | 84 | 86 | 87 | 83 / 3 |
| poker | 55 | 65 | 73 | 79 | 80 | 64 / 15 |

A random sample of 30,000 blocks: of the blocks of fewer than 6, 8, 10, 12 and 16 spaces, 4, 5, 6, 7 and 8 percent end in a mark (of those with fewer than 12 spaces, 1,382 of 20,902). I read 32 blocks without a sentence end (8 each of 5 to 6, 7 to 8, 9 to 11 and 12 to 15 spaces) and 30 blocks of fewer than 12 spaces with a sentence end. Without an end and up to 11 spaces they are titles, captions, table rows and list lead-ins; at 12 to 15 spaces a share are titles of several lines or fragments. The limit is 12 words (`HEADING_WORDS`), and `HEADING_CHARS` is 120 (a title of nine to twelve words is longer than the 60 of the first rule).

*Departure, the sentence marks.* Of the 25 short blocks that end in a mark among the top 400 for `cribbage`, 18 end in `?` (question headings of a FAQ: `Is cribbage hard to learn?`); with `?` and `:` as sentence marks, as the plan first said, the top 10 of `cribbage` stayed question headings. The owner decided on 2026-12-11 that `?` and `:` and their fullwidth forms are not sentence marks, and the plan text was amended and approved again (the marks and the cap of 120 are in step 3).

*Real library (search of `cribbage`, limit 10).* Before: by eye, every one of the top results was a title or question heading of 5 to 9 words (the first rule took none of them for a heading, being over four words), six from one book. After A with the final marks: the question headings are gone from the top 10; what remains are three table-row lines that end in a full stop, sentences of the rules pages, a caption, a bibliography entry and a table of contents line. After A, B and C: 10 results from 7 books, at most 2 from one book.

*Verification as run.* In the worktree: `python3 -m unittest engine.tests.test_search`, 152 tests OK after A (11 tests of `HeadingRuleTest`, of which the new ones failed before the rule was written; three old fixtures got a sentence end because their blocks became headings: the ranking test, the crowd test and the long block test, whose cap is read from the constant). In the main checkout after the copy: `engine.tests.test_search`, 153 tests OK. The new `FindPassageSkillTests` test reads the limit from `engine/kb/search.py` and pins the skill's sentence; it was written after the skill sentence, and it fails when the limit in the source is changed without the skill. `engine.tests.test_trial`, `engine.tests.test_problemtrial` and `engine.tests.test_package` were run with the checkout set: 311 tests OK on two of three runs; one run had one failure of `test_with_a_query_prefix_the_queries_carry_it_and_the_report_says_so_without_showing_it`, which did not repeat in three more runs, in the worktree or the main checkout, and is not a test of the search.

*Review.* Reviewer agent: no blocking findings (the gap of whitespace other than the four trimmed characters, and the missing tests of an ellipsis of three dots and of the cap boundary: the boundary test was added). Codex round 1 (rejected): it read the main checkout, where the files were not yet changed. Codex round 2: four findings; the two about the marks and the cap were met by changing the plan (approved again), the test of the skill was added, and this Result records the measurement. Codex round 3 of 3 (the bound): two findings, both applied (the set of closers lacked some CJK and fullwidth closing brackets, now added with a test that tries every closer; a grouping fixture was still a bare heading). The bound was reached with these two applied and not looked at again by codex; they were verified by the tests (`engine.tests.test_search` 154 OK, `engine.tests.test_package`, `test_trial` and `test_problemtrial` 312 OK).

**Increment B.**

*What was built.* `MAX_BLOCKS_PER_BOOK = 2` and `FOLD_CHARS = 2000`; the new `_cap(conn, rows)` runs after `_group` in both places where the window is looked at, keeps for each leading book the first two rows in the order of the query, and leaves out a row whose first 2,000 characters, in lower case with the white space folded, are those of a kept row of the same book (the text of a row is read only while its book has a place left). The limit counts the results after the cap, and the window loop is unchanged. The skill, `docs/specs/reading.md` and the search paragraph of `engine/README.md` say it; a test of the skill reads the cap from the engine source.

*Departures from the plan's text.* (1) The cap is a function of its own, `_cap`, run after `_group`, not a change inside `_group`: it reads the text of a row and `_group` has no connection to the index; `copies` is built by `_group` and is not touched, and a test says a copy of a capped book is still listed. (2) The cap counts result rows, and the pieces of one long block are rows of one book: a long block gives at most two results, and pieces of the same text give one. (3) Four older tests that the plan did not name changed because they pinned the uncapped behaviour: the long repeated block of `CostTest` (one result, not the default limit), the tie order of the pieces of a long block (the test sets `_cap` aside, since its pieces are the same text), the trial test of the full-text limit (now thirty books of two blocks: the limit of fifty blocks is reached by twenty-five books), and the grouping test (two results, not three). (4) The partial-search test and the others of `CapPerBookTest` build their library with the helpers of a new base class `GroupingCase`, which `WorkGroupingTest` also uses.

*Real library (search of `cribbage`, limit 10).* 10 results from 7 books, at most 2 from one book; 0.15 to 0.26 seconds, against 0.11 to 0.13 before (the text reads of `_cap`). The trial reports from before this change and after it are not comparable: the cap lets the 50 blocks of a full-text query reach more books.

*Verification as run.* Worktree: `engine.tests.test_search` 163 tests OK (the ten tests of `CapPerBookTest` failed before `_cap` existed); `engine.tests.test_package`, `test_trial` and `test_problemtrial` 311 OK. Main checkout after the copy: `engine.tests.test_search` 164 OK; the other three, 313 OK on three of four runs, and the one failure was `test_with_a_query_prefix_the_queries_carry_it_and_the_report_says_so_without_showing_it` again (it failed once in four runs in the worktree too, passes alone, and does not touch the search; it is on the owner's todo list).

*Review.* Reviewer agent: no blocking findings (not applied: a time-limit interrupt during `_cap` ends the search with "took too long" and the results found so far are lost, where an interrupt in the fetch returns them; the window of 100,000 rows is bounded by the 10 seconds, and the case needs a book of thousands of repeated rows). Codex round 1: one finding, applied (the engine README did not say the cap); round 2 of 3: converged with no findings.

**Increment C.**

*What was built.* `search()` appends a note when nothing was found and a `--kind` or `--shelf` was given that no row of `versions` holds (`the kind 'x' is not in the library`; the value written with `textutil.literal`, the column name from a fixed pair of names, the value a bound parameter), and the command line prints the old hint about the words only when no note says so (`search.NOT_IN_LIBRARY`). A partial result adds the note `no result holds all N words; the best holds K` (N the distinct words of the query, K the most any result holds). Each entry of `copies` carries the `content_hash` of that book, or null. The skill, the spec and the engine README say it, and two skill tests pin the wording (one reads the cap and the limit from the engine source).

*Departures.* The existence check reads the `versions` table, which has no index on kind or shelf (the plan said one indexed read); the table is small and the search of `cribbage --shelf nonsense` took no longer to the eye. The old command-line test that pinned an empty standard error for a partial search now expects the one-line note.

*Real library.* `--shelf nonsense cribbage` prints `the shelf 'nonsense' is not in the library`; `--kind nonsense --shelf nonsense` prints both lines; a real kind with absent words prints the old hint; `cribbage zxqvbn` prints `no result holds all 2 words; the best holds 1`; a kind written with a line break and an escape is shown as an escaped literal on one line. A copy in the results of `strategy poker` shows its `content_hash`.

*Verification as run.* Worktree: `engine.tests.test_search` 167 OK (the new tests failed before the code), the other three modules 311 OK. Main checkout after the copy: `engine.tests.test_search` 168 OK; `engine.tests.test_package`, `test_trial` and `test_problemtrial` 314 OK. Reviewer agent: no blocking findings (not applied: an interrupt during the existence check gives the generic "took too long" error). Codex round 1 of 3: converged, one minor finding applied (a word in the README).

**The plan as a whole.** Each increment's recorded verification stands; A's and B's tests were rerun in the final state (`engine.tests.test_search` 168 OK). The helper is unchanged, so no `wb rerender` is needed for it; the skill text reaches a project only by the owner's `wb rerender`. The engine change voids the crawl approval: the crawl was stopped by the owner for the copy and needs the owner's new approval. No security review was run (not asked for); the one new input is a filter value echoed in a note, written as an escaped literal and tested with a line break and an escape. Not done and left on the owner's todo list: the reason of a failed fetch in `crawl-topic books`, the time a helper call took, and a test of the search that fails now and then (`test_with_a_query_prefix_the_queries_carry_it_and_the_report_says_so_without_showing_it`, which does not touch the search).
