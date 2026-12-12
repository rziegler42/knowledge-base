# Store the heading mark of a block in the index, and rank tables, captions and boilerplate lower in the keyword search

Status: Proposed
Created: 2026-12-11
Candidate: none (corrections that follow from findings: the retest of the keyword search by the cribbage session on 2026-12-11 found two table rows with captions and two pieces of sales copy among the top ten passages of `cribbage`, and the todo items that earlier plans left on the heading rule)
Specs: reading

## Goal

A keyword search of a word puts real passages first, and rows of a table of numbers, textbook captions, notes that start with a caret and the boilerplate of a web page (menus, cookie notices, sales copy) after them, as the heading rule already does for bare headings, contents lines, captions with a marker, table rows with a bar and reference entries. To pay for the new rules the heading mark of a block is worked out once, when the index is built, and stored with the block, so that a search no longer runs a long SQL expression over every block that holds the query's word. When the plan is done, a search of `the` costs no more than it does now, and the top ten of `cribbage` on the real library holds no table row, no caption and no sales copy that a measured rule can name.

## Scope

- The rules of the heading mark move from one SQL expression in `engine/kb/search.py` to a Python function that the index calls for each block it writes. The index holds the result in a new column of `blocks`, its format number goes from 3 to 4, and the search orders by the column.
- Three rule changes, each measured on the real index before it is built (todo items "Rank tables of numbers with no marker as headings in the keyword search", "Rank textbook captions and caret references as headings in the keyword search" and "Rank navigation and advertising pages lower in the keyword search").
- The spec (`reading.md`) and the README of the engine say the new rules and the new format.

## Non-goals

- The one-word `Cribbage` heading of the Sturtevant thesis stays below the passages: a heading ranks after the passages by design, and no rule here changes that.
- No new ranking by meaning, by topic or by book, and no change of the two blocks of one book that a search shows (`MAX_BLOCKS_PER_BOOK`).
- No change of the helper or the skills in `package/`.
- No removal of any block from the index: a table row, a caption or a piece of sales copy can still be found, after the passages.
- The decision of the cost todos ("Cut the cost of the heading rule for a word most blocks hold", "Measure cuts b and c of the heading rule cost, or accept the cuts as made") is not taken here, except that increment A removes the cost they name.

## Assumptions and constraints

- The index of the real library holds 1,002,508 blocks in a file of 0.64 GB (read on 2026-12-11), and a search of a very common word asks the heading rule of every block that holds it; it takes about 3 seconds for `the` against a limit of 10.
- **Builder's recommendation, for the owner to accept with the approval of the plan:** the mark is stored in the index. The alternative, more terms in the SQL expression, makes each new rule cost on every search of a common word, and an earlier plan found that a cheaper rule needs the mark stored. The cost of the recommendation is a format change: the search, the trials (`trial.py`, `problemtrial.py`) and the card step of the crawl (`crawlcards.py`) all open the index, so they refuse the old one with `run python3 -m kb index` until the owner has built it again, and an agent that searches in the meantime is refused too. A build holds the lock of the index for all of it (`rebuild`), a writer waits at most `LOCK_WAIT` of 120 seconds for it and then refuses, so the owner stops the crawl (the stop file) for the real build, builds, approves the crawl again and starts it; the plan does not do any of that.
- The rules read the same pieces of text that the index writes to its full-text table (a long block is in pieces of at most `CHUNK_CHARS`). The mark is worked out in `_indexable` of `index.py`, where the rows of a version are made, so that it is part of the rows and of the facts of the version.
- The Python function must give the answer of the SQL expression, not that of the nearest Python idiom: it trims only the characters 32, 9, 10 and 13 (not `str.strip()`), folds case for ASCII only where the SQL `LIKE` does, takes a digit to be `0` to `9` only, and sees a text as SQLite does operation by operation where it holds a NUL (measured on SQLite 3.54.1: `length` and `substr` stop at a NUL, `LIKE` does not match across it, while `instr`, on text or on bytes, and the byte tests find what comes after it, so a dot leader after a NUL is still a leader). The parity test holds a case for each of these, among them a dot leader after a NUL. It uses no regular expression, only the tests and counts the SQL uses, so its cost on a block of at most `CHUNK_CHARS` is linear. A difference that the builder chooses is written in the spec and has a test.
- A rule that changes after the first build must not leave an index that holds the marks of two sets. `index_version` returns at once for a version whose stage `indexed` is done, and `process` skips that stage, so neither would rewrite a version for a changed rule; a signature would not help. The rule set is therefore part of the format: `headingrule.RULES` is a number of the rule set (1 for the rules of today; each increment that builds a rule raises it by one, B first and C after), `index.FORMAT` is `3 + headingrule.RULES` (4 after A, 5 and 6 after B and C when they build a rule), and `connect` refuses an index of another format with the command to build it again. The only way to take a changed rule set into the index is the full build (`python3 -m kb index`), and the Result and the README say so.
- How long a rebuild takes on the real library is not known. Increment A finds out on a scratch index root and records it. If the engine cannot build into a scratch root without writing the real index, the increment stops and asks.
- Every rule is measured first (a count and a look at a sample of what it flags, by eye) and is built only when few of the flagged blocks are real passages. The few is the builder's choice: at most 5 in 100 sampled, and the figure is recorded in the Result. If no rule reaches it, nothing is built for that item and the Result says so.
- A block of boilerplate is ranked in the same tier as a heading (after the passages, ordered by the measure inside it); no third tier is made.
- The change of the engine voids the approval of the crawl again. Nothing here starts or stops the crawl.

## Completion criteria

1. A block of the index holds its heading mark; the search orders by it and builds no heading expression in SQL; a test shows that for each case of the old rule the stored mark equals what the old expression gave.
2. For increment A, on two scratch indexes built from the same store at the same time, one by the engine as it is at the start of A (an export of its commit) and one by the new code, the ten results of each of `the`, `of`, `a`, `cribbage`, `quantile`, `agent`, `strategy`, `poker` are the same, and the time of `the`, `of` and `a` on the new one is no more than on the old one (the median of five runs of each, compared with the noise of the machine, which is stated). After B and C the same comparison is made against the build of A and the differences are listed book by book as the blocks that the new rules moved.
3. The tables of numbers, the captions and the carets that increment B names are ranked after the passages on a test index, and the sample of what each rule flags is recorded with its count and its false positives.
4. Increment C either ranks the boilerplate that its sample names after the passages, or the Result records that no signal separated it from passages within the stated limit, and the todo item says so.
5. The specs and the README say the rules and the format of the index that the last increment leaves (`3 + headingrule.RULES`: 4 after A, higher after B and C when they build a rule); each increment is one reviewed local commit.

## Increments

### Increment A — Store the heading mark of a block in the index

**Outcome:** `blocks` has a column `heading` (0 or 1) that the index writes with a Python function holding the rules the search has today (the short block, the dot leader, the caption with a marker, the table row with a bar, the reference entry), `index.FORMAT` is 4, the search orders by `b.heading`, and the SQL expression and its constants in `search.py` are removed. The results of the real library do not change.
**Dependencies:** none.
**Affected areas:** `engine/kb/index.py` (the schema, `_indexable`, the write of a block, the format number and its comment, and `rebuild` if it keeps rows), `engine/kb/search.py` (the two statements `_SQL` and `_PARTIAL_SQL`, the constants of the rule move to the new module), a new module `engine/kb/headingrule.py` for the function and its constants, `engine/tests/test_search.py`, `docs/specs/reading.md`, `engine/README.md`.
**Steps:**
1. Find out, read only: how the index is built (`index`, `process`, the crawl) and whether the engine can build into a scratch index root without writing the real index. If a scratch build is not possible without writing the real index, stop and ask.
2. Write the tests first: a table of blocks for every case the SQL rule has today (the test names of the earlier heading plans give them), each asked of the Python function, and a test that runs the function over the blocks of `HeadingRuleCostTest` (its edge cases with NULs, form feeds, no-break spaces and the random blocks) against the frozen copy of the SQL there (`OLD`), and gives the same mark for each. They fail because the function does not exist.
3. Write `headingrule.py` with `RULES = 1`, the function `heading(text, rules=None)`, which reads the module constant `RULES` when it is called with none (a default of `RULES` in the signature would be fixed when the function is defined), and the constants (it imports nothing from the engine, so that `index.py` and `search.py` can both import it), and make the tests of step 2 pass with the SQL expression still in place. The tests of `test_search.py` that read `search.CAPTION_LABELS`, `search.LEADERS`, `search.HEADING_CHARS`, `search.HEADING_WORDS` and the like are changed to read `headingrule`.
4. Add the column (`heading INTEGER NOT NULL`) to the schema, work the mark out in `_indexable`, write it in `_insert_block`, set the format number to `3 + headingrule.RULES`, which is 4 (with its comment and the docstring of `index.py`), and make the search order by the column; remove the SQL expression from `search.py` but keep `OLD` and its comparison with the function (`rules=1`), which is the guard for B and C too, since they change only `rules` 2 and 3. A format 3 index is refused with the command to build it again, an index of the format of another rule set is refused the same way, and a test says each, and one that the index writes the marks of the current `RULES` when `heading` is called with none (the constant is replaced by the test). Whether `kb index` rebuilds from nothing, or keeps rows that `_current` finds up to date, is read in step 1: if it keeps them, the build for a changed format drops the old file first, and a test says so.
5. Export the engine as it is at the start of A, build a scratch index of the real library with it and another with the new code, both from the same store and the same day, and compare for the queries of criterion 2 the ten results of each, and time `the`, `of` and `a` on both (five runs each, the median). Record the build time.
6. Update the spec and the README: where the mark is worked out, the format number, the command to build the index again.
**Verification:** `python3 -m unittest engine.tests.test_search engine.tests.test_trial engine.tests.test_problemtrial engine.tests.test_crawlcards` (the search and its index tests, and the three modules that open the index or call the search; `test_discover` and the two source tests only mention `search.search` of their own and are read to see that they do not use the index); the comparison and the timing of step 5; `wb run code-work check`. Not run: the whole suite.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-store-the-heading-of-a-block-in-the-index-and-rank-tables-captions-and-boilerplate-lower#A`.

### Increment B — Rank tables of numbers, captions with a number and text, and caret notes lower

**Outcome:** the Python rule also marks as headings (a) a block that is mostly numbers and short cells, such as the results table of the Sturtevant thesis, (b) a caption that is a label, a number and text with no colon or full stop (`FIGURE 17.10 text`) and (c) a note that starts with a caret and holds a year and a mark of a reference, each as far as its measurement allows.
**Dependencies:** A.
**Affected areas:** `engine/kb/headingrule.py`, `engine/tests/test_search.py`, `docs/specs/reading.md`, `engine/README.md`.
**Steps:**
1. Measure, read only on the real index with a script in the scratchpad: for each of the three candidate rules, the count of blocks it flags in the index and a look by eye at 100 of them taken at random with a fixed seed (or all, if fewer), counting the real passages among them (the limit is 5 of 100), and, for the blocks of the top 30 of the queries of step 4 that are tables, captions or notes by eye, how many the rule misses. A candidate for (a) is the share of the words of a block that hold a digit and the number of its words; the builder picks the cut-off from the sample and records it. Record every count.
2. Write the tests first from the blocks of the sample: the real table rows and captions that must be flagged and the passages that look like them (a sentence that starts with a figure, a list of results in prose, a note with a caret that is a sentence) that must not be.
3. Build each rule whose false positives are within the limit of the assumptions, as the next rule set of the function (`RULES` is raised to 2); leave out a rule that is not, and say so. The comparison with `OLD` at `rules=1` still passes.
4. Build a scratch index and read the top ten of `cribbage`, `quantile`, `strategy` and `poker` before and after; record what moved and that nothing that is a passage moved down. Time `the`.
5. Update the spec and the README with the rules and their cut-offs.
**Verification:** `python3 -m unittest engine.tests.test_search`; the comparison of step 4; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-store-the-heading-of-a-block-in-the-index-and-rank-tables-captions-and-boilerplate-lower#B`.

### Increment C — Rank the boilerplate of web pages lower

**Outcome:** a block of a menu, a cookie notice, a sign-up line or sales copy that a measured rule names ranks with the headings, after the passages; or, if no signal separates it from real passages within the limit, nothing is built and the finding is recorded.
**Dependencies:** A and B. C runs after B, so that the rule set it adds comes after the one B adds (if B builds no rule, C takes the next number all the same).
**Affected areas:** `engine/kb/headingrule.py`, `engine/tests/test_search.py`, `docs/specs/reading.md`, `engine/README.md`; the todo item "Rank navigation and advertising pages lower in the keyword search" is dropped only if a rule is built.
**Steps:**
1. Sample, read only on the real index: the top 30 passages of ten queries (`cribbage`, `game`, `strategy`, `agent`, `poker`, `search`, `download`, `free`, `play`, `guide`) among books of the kind `web page`, and list the blocks that are menus, notices or sales copy by eye, with their text. Look for a signal that names them: phrases (`cookie`, `subscribe`, `sign up`, `download`, `free to play`), the shape of a list of short items joined by bars or line breaks, or the host of the page. Record what each candidate flags and misses in the sample.
2. Choose the signal with the fewest false positives within the limit (5 of 100 of the blocks it flags, 100 taken at random with a fixed seed, or all if fewer) and the most blocks of the sample named, or stop and record that none is.
3. Write the tests first from the sampled blocks, the boilerplate that must be flagged and the passages that share its words that must not be (a passage about downloading a game's rules).
4. Build the rule as the next rule set (`RULES` is raised by one, to 3 if B built a rule and to 2 if it built none), with every rule that B built still in it, build a scratch index, and read the top ten of the sampled queries before and after; time `the`.
5. Update the spec and the README.
**Verification:** `python3 -m unittest engine.tests.test_search`; the comparison of step 4; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-store-the-heading-of-a-block-in-the-index-and-rank-tables-captions-and-boilerplate-lower#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. B and C change the rule that A moved, so the tests of A's table run again after each of them (they are in `test_search.py`). No whole-suite run is planned: the engine modules other than the index and the search do not read the heading mark. The other modules that open the index (`trial.py`, `problemtrial.py`, `crawlcards.py`, `__main__.py`) are covered by the tests named in A. A trial that holds the hash of the old index file fails its own check once the index is built again; the owner starts a trial after the build. After the last increment the owner builds the real index again (`python3 -m kb index`) and runs the searches of criterion 2 on it; until then the search refuses.

## Risks and sensitive actions

- The format change makes every search, trial and card step refuse (and the format changes again with B and C, each of which raises the rule set, so an owner who builds the index after A builds it again after C unless the plan stops at A) until the owner has built the index again; the agents of other projects (cribbage) are refused in the meantime. The build time on the real library is not known and is measured in A on a scratch root, and the lock of a build stops any other writer of the index for its whole length, which is why the owner stops the crawl for the real build.
- The change of the engine voids the approval of the crawl again; the owner approves it once more after the last increment.
- A rule that flags too much hides real passages after headings. The limit on false positives and the look by eye on a sample are the guard; the Result records them.
- The rules read untrusted text from fetched pages, but only to rank it: they remove nothing from the index and show nothing new. The rules look at the first characters of a block, its length and counts of characters, as the present ones do, and use no pattern that backtracks over the whole text. The owner is asked once whether to run a security review of this surface; it runs only if the owner asks.

## Review record

- Reviewer agent (read only, whole plan, nothing run), one exchange, two blocking findings and six others, all checked in the code: applied are the rule set in the facts of a version (the first form was later replaced, see codex R2-F1), the exact parity of the Python function with the SQL expression (the trim set, ASCII case folding and digits, the NUL cases) and the frozen copy `OLD` in `HeadingRuleCostTest` kept as the guard (compared at the first rule set), the moving of the constants that the tests read from `search` to `headingrule`, the other modules that open the index (`trial.py`, `problemtrial.py`, `crawlcards.py`, `__main__.py`) and their tests in the verification, the place where the mark is worked out (`_indexable`), a comparison of two scratch builds of the same store for criterion 2 with a stated margin for the time, a sample of 100 for the limit of 5 in 100 with a fixed seed and a count of what a rule misses, and the stop of the crawl for the real build because a build holds the lock. Its claim that `instr` stops at a NUL was too broad (see R3-F1).
- Codex (`gpt-5.6-terra`, then `gpt-6.1-sol` in round 3), 3 rounds of 3, converged: R1-F1 applied (the function takes none as its default and reads the constant when called, with a test), R1-F2 applied (C depends on B and keeps every rule B built), R2-F1 applied (verified: `index_version` and `process` skip a version whose stage is done, so a signature cannot take a changed rule set into the index; the rule set is part of the format, `3 + headingrule.RULES`, and the full build is the only way), R3-F1 applied (checked on SQLite 3.54.1: `instr` finds text after a NUL while `length` and `substr` stop at it; the plan states each operation and a parity case), R3-F2 applied (the documentation names the format the last increment leaves).
- Left for the owner: the stored mark (recommended, see Assumptions), and whether to run a security review (asked once, see Risks).

## Deferred work

- The topic filter and the spelling variants of the keyword search are separate todo items and are not touched here.

## Result

Empty until work starts.
