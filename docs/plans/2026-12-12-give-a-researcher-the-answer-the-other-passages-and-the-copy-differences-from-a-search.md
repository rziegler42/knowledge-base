# Give a researcher the answer under a question heading, the other passages of one book, and how a copy differs

Status: Proposed
Created: 2026-12-12
Candidate: none (follow-ups to the retest of the keyword search by the cribbage session on 2026-12-11, which the owner asked to have planned together)
Specs: reading

## Goal

A researcher that searches the library gets more of what it needs in one call: the text under a question heading, the other matching passages of one book, and the blocks in which a copy differs from the book it is listed under. A measurement says what, if anything, should be built so that a one-word search can be narrowed to one sense of the word.

## Scope

- A search result that is a question heading carries the block after it. A heading ranks after every passage that matches, so this shows when few passages match, as in the retest.
- A search can be held to one book, and then returns more than two blocks of it.
- A read-only command shows what one book holds that another does not.
- A measurement, with no code, of how unrelated books come into a one-word search and whether an existing or a new filter keeps them out.

## Non-goals

- A command that reads the abstract and first page of a book by its id: `read-start` does this (added by commit `cefd7e8`, after the todo item was written).
- Building a topic filter, or any change to the ranking. Increment D only measures.
- Spelling variants.
- A change to the format of the index. No index rebuild is needed by this plan.

## Assumptions and constraints

- The index holds, for every row, its book, version, block number, locator, text and heading mark, which is all that A, B and C read. A block longer than a piece is several rows with one block number.
- A, B and C change `engine/kb`, which voids the approval of the crawl; the engine is built in the main checkout only while the stop file exists and no `kb` process runs, and the owner approves the crawl once after the last increment.
- A, B and C change the package (the skill, and for B and C the `kb` helper): the owner approves the package and brings each project that uses it up to it before an agent there has what is new.
- Every excerpt of fetched text carries the untrusted marker, and every address shown is cut as it is now.
- Every new locator is under the key `locator`. The helper writes quotation marks, backslashes and percent signs as codes only in objects under `locator`, `next` or `anchor`, and a locator holds text of the book that an agent pastes into a command between single quotes.
- **Builder's choices, for the owner to accept with the approval of the plan:** the narrowing to one book is an option of `search` and not a new command; the difference of two copies is a command of its own, because a search has a query and a comparison has none; a difference is told by whole blocks as a set, with case kept and white space ignored.

## Completion criteria

1. A search result that is a question heading carries the locator and a marked excerpt of the block after it, on a test index and through the helper.
2. A search held to one book returns every matching block of its current version up to the limit, without the cap of two, on a test index and through the helper.
3. The comparison of two books lists, on a test index and through the helper, the blocks that each holds and the other does not, at most 10 a side so that the reply is under the helper's limit of output; when a book was not read whole it gives no list and no count, and says why.
4. The Result of D names the words tried, the unrelated results in their top ten, what a filter by shelf and by topic would each have left out and lost, and a recommendation.
5. The spec, the two READMEs where they list what changed and the skill of the package say what is new; each increment with a change to code or documents is one reviewed local commit.

## Increments

### Increment A — Give the block after a question heading

**Outcome:** a result whose block is marked as a heading and ends, after closing quotation marks and brackets, in `?` or the fullwidth question mark has a field `followed_by`, an object with the keys `locator` and `excerpt` (marked), of the next block number present in the same version (its first piece, when that block is long). A result has no such field when it is the last block, is not such a heading, or is a piece of a long block.
**Dependencies:** none.
**Affected areas:** `engine/kb/search.py`, `engine/tests/test_search.py`, `engine/tests/test_package.py`, `docs/specs/reading.md`, `engine/README.md`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`.
**Steps:**
1. Write the tests first: a question heading with a block after it; one that is the last block of its version; a question that is a long passage, and the last piece of a long passage that ends in a question mark (no field); a heading that is not a question (no field); the fullwidth mark; a skipped block number; a next block that holds text shaped like an instruction (shown under the marker, on one line); a search that reaches its time limit; and, through the helper, a next block whose heading path holds a quotation mark and an apostrophe (coded in the locator).
2. Read the next block only for the results that are returned, within the time limit and grace that the search has now.
3. Say the field in the spec, the README and the skill.
**Verification:** `python3 -m unittest engine.tests.test_search`; `engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-give-a-researcher-the-answer-the-other-passages-and-the-copy-differences-from-a-search#A`.

### Increment B — Hold a search to one book

**Outcome:** `search --book <book id>` returns the matching blocks of the current version of that book only, up to the limit (50 for the engine, 20 for the helper), with no cap of two; a row that repeats another of the book is still left out. A book that is not in the index is said in a note, as a kind or shelf is. An empty result says that the book has no such passage, not that no book has the words. A result held to one book has no `copies` field and no `same_text`, which were not looked for.
**Dependencies:** none.
**Affected areas:** `engine/kb/search.py`, `engine/kb/__main__.py`, `engine/tests/test_search.py`, `engine/tests/test_package.py`, `package/kb/helper/kb`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`, `docs/specs/reading.md`, `engine/README.md`.
**Steps:**
1. Write the tests first: more than two blocks of one book; no block of another book; a book with two versions (only the current one); the filter together with `--kind`, `--shelf` and `--since`; a partial match; the message of an empty result; no `copies` field; a book that is not there; an id that does not have the form of an id, refused by the helper before the engine runs.
2. Add the filter as a bound parameter, and the option to the engine and the helper.
3. Say the option in the spec, the README and the skill.
**Verification:** `python3 -m unittest engine.tests.test_search engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-give-a-researcher-the-answer-the-other-passages-and-the-copy-differences-from-a-search#B`.

### Increment C — Show how a copy differs

**Outcome:** `compare <book id> <other book id>` reads the index only. Of the current version of each it takes the blocks by block number, the pieces of a long block joined again, and compares them as a set with all white space taken out, so that where a long block was cut makes no difference and a block that moved or is repeated is no difference. The reply says first whether each book was read whole and, when both were, the count of the blocks of each side that the other does not hold; then for each side at most 10 of those blocks, each with the keys `locator` and `excerpt` (marked). A book was not read whole when it is larger than `MAX_COMPARE_CHARS`, when the time limit stops the reading, or when the index records its current version as partly converted. Then the reply gives no list and no count and says which of these it was, because a part that was not read would show as missing. Two copies made by different converters may differ in where their blocks end and so list many blocks of one text; the spec and the skill say so.
**Dependencies:** B (the same files of the helper and the package).
**Affected areas:** `engine/kb/search.py`, `engine/kb/__main__.py`, `engine/tests/test_search.py`, `engine/tests/test_package.py`, `package/kb/helper/kb`, `package/kb/module.json`, `package/kb/harness/neutral/skills/find-a-passage/SKILL.md`, `docs/specs/reading.md`, `engine/README.md`, `README.md` (its list of the helper's commands).
**Steps:**
1. Write the tests first: two books with the same text (nothing listed); a changed block, an added one and a moved one (a moved block is no difference); a block twice in one book and once in the other (no difference); a block longer than a piece with a change in a block before it; more than 10, with the counts whole and the reply under the helper's limit; a book that is too large, a time limit reached, and a version that is partly converted (no list, no count); a locator with a quotation mark and an apostrophe, coded by the helper; a book that is not there or has no current version; the same id twice.
2. Build the comparison from the rows of the index and add the command to the engine and the helper.
3. Say the command in the spec, the READMEs and the skill.
**Verification:** `python3 -m unittest engine.tests.test_search engine.tests.test_package` with `KB_WORKBENCH_CHECKOUT` set; `wb run code-work check`; a read-only run on one pair of books that a search of the real index lists as copies with `same_text` false, the pair and what it shows recorded in the Result.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-give-a-researcher-the-answer-the-other-passages-and-the-copy-differences-from-a-search#C`.

### Increment D — Measure how unrelated books come into a one-word search

**Outcome:** the Result says, for ten one-word queries whose word has more than one sense in the library, which of the top ten results are about another sense, and what a filter by shelf, or by the crawl topic of the book, would have left out and lost; and whether a filter should be planned. No code and no change of the ranking.
**Dependencies:** B (a run of the measurement may use `--book` to look into a book).
**Affected areas:** this plan's Result, and the todo list.
**Steps:**
1. Before looking at results, record ten words of the library that have two plain senses (the owner may give the words of the cribbage sessions instead), the sense wanted for each, and for each the one shelf and the one crawl topic that a researcher after that sense would name.
2. Read only, on the real index: the top ten of each, marked by eye; for each result, the shelf of its book and the crawl topic that brought it, read from the books' `crawl_found` events, so that no database is opened. A book added by hand has no topic, and a topic filter would leave it out.
3. Count, for the shelf and topic recorded in step 1, what each filter would leave out and what wanted results it would lose, and recommend. A topic filter needs the topic in the index, which is a change of its format, and the recommendation says so.
**Verification:** the counts in the Result, with the words and the date of the index; `wb run code-work check`.
**Evidence:** the one local commit of the Result, with the trailer `Plan: 2026-12-12-give-a-researcher-the-answer-the-other-passages-and-the-copy-differences-from-a-search#D`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. A, B and C change `search.py`, so the whole of `engine.tests.test_search` runs after the last of them, with `engine.tests.test_package`. No whole-suite run is planned: no other engine module is changed apart from the command line. After the last increment the owner approves the package, brings the projects that use it up to it and approves the crawl again.

## Risks and sensitive actions

- The helper takes new arguments that an agent chooses: a book id, in two places. Each is checked against the form of an id in the helper and bound as a parameter in the engine. The new command reads the index and writes and sends nothing. The owner is asked once whether to run a security review of this surface; it runs only if the owner asks.
- The comparison and the next block show fetched text to an agent: it carries the untrusted marker, is cut to the excerpt length on one line, and its locator is under the key whose quotation marks the helper codes.
- A comparison of two large books reads up to twice `MAX_COMPARE_CHARS`; the time limit of the search applies to it.

## Review record

- Reviewer agent (read only, whole plan, nothing run), one exchange: two blocking findings and ten others. Applied: a comparison that did not read both books whole gives no list and no count; every new locator is under the key `locator`, which the helper codes, with a test; blocks are rejoined by block number and compared as a set; `--book` is the current version, with its own empty message and no `copies`; the dependencies on the package and the crawl approval are said for all three increments; the root `README.md`; the limit of 10 a side; and the method of D is fixed before results are seen.
- Codex (`gpt-5.6-terra`, then `gpt-6.1-sol` in round 3), 3 rounds of 3, converged: R1-F1 applied (the same stopped-comparison gap; round 1 read the draft before the reviewer's changes were in the file, because a refused command had not written them) and R2-F1 applied (a partly converted version counts as not read whole).

## Deferred work

- A topic or shelf filter, or a change of the ranking, if D recommends one: its own plan.
- Spelling variants in the keyword search.

## Result

### Increment A

- Done: a result that is a question heading carries `followed_by`. The next row is chosen before its text is read, so that no other block's text is read.
- Verification: `engine.tests.test_search` 235 tests OK; `engine.tests.test_package` 240 OK; `wb run code-work check` no problems. Not run: a timing of the two new reads on the real index.
- Built in a worktree while the crawl ran; copied into the main checkout after the crawl was stopped with the stop file.
- Review: reviewer agent, one blocking finding (the time-limit test the step names was missing; added), one not blocking (README wording; applied), one question on the cost of the reads (the text is now read for the chosen row only). Codex (`gpt-5.6-terra`), 1 round, converged with no findings.

### Increment B

- Done: `search --book <book id>` searches the current version of one book, with no cap of two, through the engine and the helper. An empty result under `--kind`, `--shelf` or `--since` says "under these filters".
- Verification: `engine.tests.test_search` 240 tests OK; `engine.tests.test_package` 241 OK; `wb run code-work check` no problems. Not run: a search of the real index with `--book`.
- Review: reviewer agent, no blocking findings, four others applied (the message under filters, shelf and since shown excluding, the two documents and two comments). One question left: whether an indexed book can have no current version. Codex (`gpt-5.6-terra`), 1 round, converged with no findings.

### Increment C

- Done: `compare <book id> <other book id>` through the engine and the helper, with `compare` added to the module's commands.
- Beyond the plan's words: a version with text the index left out (`skipped`) also counts as not read whole, so that what was left out does not show as missing. No current version of the index has any.
- Verification: `engine.tests.test_search` 249 tests OK (the whole file, run after the last change to `search.py`); `engine.tests.test_package` 242 OK; `wb run code-work check` no problems. Not measured: the reply size through the helper with the longest locators.
- Real index, read only: the two "Game theory: Difference between revisions" books `01M7TABCPGG6H7WKEBEW1TN13K` and `01M7TG685N09ZJHNV43NENK4N2`, copies with `same_text` false, were both read whole and hold 19 and 4 blocks the other does not (line headers of the diff, revision notes and changed passages). The two cribbage copies of the retest give no list: both are recorded as partly converted. 390 of the 3,072 current versions are recorded so, and 2 are larger than the size limit.
- Review: reviewer agent, no blocking findings; applied: the helper's opening text names `compare`, and the skill says the excerpt is the start of the block. Codex (`gpt-5.6-terra`), 1 round, converged with no findings.
