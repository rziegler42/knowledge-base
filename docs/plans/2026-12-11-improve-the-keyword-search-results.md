# Improve the keyword search results

Status: Proposed
Created: 2026-12-11
Candidate: none (work too small to need roadmap direction: three owner todo items from one search session that found the same gaps)
Specs: reading, book

## Goal

The keyword search (`python3 -m kb search`, `engine/kb/search.py`) stops giving results that mislead a reader, and says more about each result. Three
things go wrong today, all found in one real search for cribbage on 2026-12-10:

1. An all-words search found nothing while the books were in the library, and the empty result was read as a gap in the library.
2. The same work came back several times from different book ids, and one-word heading hits crowded out real passages.
3. A result does not say what kind of source it came from, its source id, its content hash or the shelf, and the search cannot be limited by kind, date or shelf.

The same feedback named two gaps next to the search: reading the abstract and introduction needs a locator copied by hand, and the list of a crawl topic's books shows only counts for its failed fetches, so a gap cannot be told from a fetch error.

When the plan is done: an all-words search with no hit falls back to ranked partial matches and says so; a work appears once with its other copies listed
under it, and a heading-only hit ranks below a passage; each result carries kind, source id, content hash, shelf and added date; and the search takes
filters on kind, date and shelf.

## Scope

- `engine/kb/search.py`, the `search` command in `engine/kb/__main__.py`, and the index schema in `engine/kb/index.py` (one format step).
- The tests of those three, and the lines of `docs/specs/reading.md` and `docs/specs/book.md` that say what a result holds.
- Two small changes from the same feedback that are not searches: a command that reads the start of a book by its id (`engine/kb/read.py`), and the queued and failed rows in the output of `crawl-topic books` (`engine/kb/agenttopics.py`). They touch neither the search nor the index, so they are Increments D and E and can be done in any order. They are listed after A to C only because all five increments edit `__main__.py` and some edit `reading.md`, so they are done one at a time in the order written.

## Non-goals

- Spelling variants such as modelling and modeling. They need stemming or a word list, which changes what a match is; recorded under Deferred work.
- A filter by topic. A topic is held by the crawl queue, not by the book's root file or the index; adding it would join two stores. Deferred.
- The search by meaning of cards and themes (`problem-search`, `theme-search`). Only the keyword search changes.
- Merging or removing duplicate books. This plan only shows them together; the item on the same work held as two active books stays as it is.
- Filtering navigation and advertising pages out of the library. That is a judgment about a page, not a property the index holds.

## Assumptions and constraints

- **[my call]** The result stays a JSON list, so a reader that takes a list today still works; new fields are added to each result, and nothing is renamed or removed.
- **[my call]** A hint for an empty result goes to standard error, so it never enters the list a reader parses.
- The index is derived and can be thrown away (`engine/kb/index.py`), so a change of its schema is a new `FORMAT` and a rebuild with `python3 -m kb index`; no data is lost.
- A query is text, never syntax (`engine/kb/search.py`): each word is quoted and bound as a parameter. Every new query path keeps that rule, and a filter value is a bound parameter too.
- The search reads the index file and nothing else, so everything a result shows is copied into it at index time.
- The root file of a book holds its kind, shelf, added date and identity keys (`docs/specs/book.md`, "Root details"). Increment B reads which of these the index code can reach, and names the content hash and source id from the store before it writes code.
- An engine change voids the crawl approval, because the approval hashes `engine/kb`. Build the change in a worktree, copy it to the main checkout only with the crawl stopped, and the owner approves again.

## Completion criteria

1. With no passage holding all the words of a query, `search` returns ranked partial matches, each marked as partial with the words it matched and the words it lacks; with a hit for all words, the results are the ones it returns today, plus the `match` field (and, after B and C, their fields and grouping).
2. An empty result prints one line on standard error that says to use fewer words or the search by meaning.
3. Each result carries `kind`, `source_id`, `content_hash`, `shelf` and `added`, and `search` takes `--kind`, `--since` and `--shelf`.
4. A work whose copies share a content hash, or are joined by a recorded same-work link, is one result with the other copies listed in a `copies` field, and a heading-only block ranks below a passage of the same query.
5. The tests of search and the command line pass. After B, and before C changes the order, a rebuilt index gives the same hits in the same order as before for a query that all-words search served; after C only the grouping and the heading demotion differ, and C's tests say how.
6. `read-start BOOK_ID` prints the start of a book without a hand-copied locator, and gives the same result as `read` at the locator of its first block.
7. `crawl-topic books` lists the queued, fetching, failed and blocked rows of a topic with host and reason, and shows no address.

## Increments

### Increment A — Fall back to ranked partial matches

**Outcome:** a query with no all-words hit returns ranked partial matches, each marked, and an empty result says what to try. A query with a full match behaves exactly as before.
**Dependencies:** none.
**Affected areas:** `engine/kb/search.py`, the `search` command in `engine/kb/__main__.py`, `engine/tests/test_search.py`.
**Steps:**
1. Write the tests first: a library of three blocks where no block holds both words of a two-word query, so the all-words search is empty; the fallback returns the blocks that hold one word, those with more matched words first; each result has `match: "partial"`, `matched` and `missing` word lists; a query that has a full match returns no partial result and every result has `match: "all"`, with the rest of each result as before; an empty library result prints the hint and is still `[]`. See them fail.
2. In `search()`, when the all-words query returns no row, run the same query with the words joined by `OR`, each word quoted and bound as now. A limit applied before a count of matched words could drop the rows that hold the most words, so the count is made exactly and before any cut: one subquery for each query word (at most 20) gives the rowids that hold it, `UNION ALL` of them grouped by rowid gives the number of query words each row holds, and the rows are taken from the highest count down until `limit` rows are covered; the rows of the last count taken are then ordered by `bm25` of the `OR` query, then by the fixed tie-break order of today. The 10-second bound covers the whole of it. `matched` and `missing` come from the same per-word membership that gives the count (each subquery carries its word), not from `spells`, which finds substrings and would report `art` as matched in `cart`; a test has a row where a query word occurs only inside a longer word and shows it as missing. The test corpus holds high-`bm25` one-word hits that would hide a two-word hit under a cut made first.
3. Mark each fallback result `match: "partial"` with `matched` and `missing`; a full match result gets `match: "all"`. The excerpt rule, the marker and the other fields are unchanged.
4. In the command, when the list is empty, print one line on standard error: fewer words, or `problem-search`. The list on standard output is unchanged.
**Verification:** `python3 -m unittest engine.tests.test_search`, then `python3 -m unittest engine.tests.test_package` for the command line. No wider run: the change is inside `search()` and one print in the command.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-improve-the-keyword-search-results#A`.

### Increment B — Carry kind, source id, content hash and shelf, and filter by them

**Outcome:** each result carries `kind`, `source_id`, `content_hash`, `shelf` and `added`, and `search` takes `--kind`, `--since` and `--shelf`.
**Dependencies:** A (the same `search()` and result shape).
**Affected areas:** `engine/kb/index.py` (schema and `FORMAT`), `engine/kb/search.py`, `engine/kb/__main__.py`, `engine/tests/test_search.py` (there is no `test_index.py`; the index is tested from `test_search.py`, which holds the index tests B adds), `docs/specs/reading.md` and `docs/specs/book.md` where they say what a result holds.
**Steps:**
1. Read `engine/kb/store.py` and the root file of one book of each kind, and name in this plan's Result which stored field is the source id and which is the content hash of the current version (the `sha256` of its primary file in the version's manifest is the expected one). If either cannot be read at index time, stop and ask.
2. Write the tests first: an indexed book carries the five fields; a rebuild gives the same values; each filter keeps only the matching books and a filter with no match returns `[]`; a filter value that is SQL or an operator is a plain value; an old index file of the earlier format is refused with the message that says to run `python3 -m kb index`. See them fail.
3. Add the columns to `versions` (the five fields, and the book's `same_work` links as a list of book ids, which C groups by), raise `FORMAT` to 3, and fill them from the root file when a version is written; they are part of the version signature, so a changed value is written again.
4. Add the fields to each result and the three filters to `search()` as bound parameters on `versions`; `--since` takes a date and compares it with the date part of `added` in the form `agenttopics._book_added` gives, and a date that does not parse is refused with a plain message. The `shelf` held in the index is the shelf at the last index; read in step 1 whether a move re-indexes the version, and if it does not, say so in `reading.md` (a rebuild refreshes it), so a `--shelf` filter is not taken for a live one. The `INSERT INTO versions` is positional, so its placeholders and the schema change together.
5. Update the two specs where they list what a result holds.
**Verification:** `python3 -m unittest engine.tests.test_search engine.tests.test_package`. Also run the tests that build or read an index file, which the format change reaches: `engine.tests.test_crawlsteps` (`ConvertAndIndex`, `IndexFailures`, `FakeIndex`), `engine.tests.test_crawlrun` and `engine.tests.test_catalog`; name the files run in the Result. After the copy to the main checkout, a rebuild of the real index with `python3 -m kb index`, with the crawl stopped, and one search to see the fields.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-improve-the-keyword-search-results#B`.

### Increment C — Show each work once and rank heading-only hits lower

**Outcome:** results that are copies of one work are one result with the others in `copies`, and a block that is only a heading ranks below a passage.
**Dependencies:** B (the content hash).
**Affected areas:** `engine/kb/search.py`, `engine/tests/test_search.py`, `docs/specs/reading.md`.
**Steps:**
1. Read the real index (read only) for the cribbage duplicates of 2026-12-10, and say in the Result whether they share a content hash or a recorded `same_work` link. If neither groups them, stop and ask: a rule by title alone is not used (see the next step). Write the tests first: two books with the same content hash are one result with the other in `copies` (book id, title, added); two books joined by a recorded `same_work` link are one result; two books with the same title and a different hash and no link are two results, because an equal title does not show the same work (`docs/specs/book.md` keeps such books apart, with a "same work" note); the best-ranked copy leads; a one-to-four-word block ranks below a longer block that holds the same words; with a limit of 3 and more duplicate hits ahead of the distinct works than any fixed window holds, the search still returns 3 distinct works when they exist. See them fail.
2. Group the rows as the connected components of the union of two relations: the same content hash, and a recorded `same_work` link between two books (a chain, such as A and B sharing a hash while B and C are linked, is one work, and the test asserts exactly one result for it). Keep the best row of each group with the others as `copies`. Page through the ranked rows (each page a fixed number, by `OFFSET` or by the last rank) until `limit` distinct groups are found or the rows are exhausted, within the `SEARCH_SECONDS` bound; at the bound the search returns what it has and says so in the hint on standard error. The search runs with the owner's access, as today, so no link is redacted for a token.
3. Demote a heading-only block by a fixed amount added to its rank, decided by the word count of the scanned text. **[my call]** the threshold is four words or fewer. Before fixing it, read a sample of heading-only and short passage blocks of the real index (read only) and the `bm25` values of a real query, and set the threshold and the size of the demotion in `bm25` units (which are negative and small) from what is read; the numbers are constants of `search.py` the owner may tune, and the Result says what was read.
4. Update `docs/specs/reading.md`: the line that says results from one book are grouped (the hub rule) now says how a work is shown once with its `copies`, by hash and recorded link only, and that the hub reduction is unchanged. Cut the list to `limit` after grouping. The tie-break order stays fixed, so the same library gives the same results.
**Verification:** `python3 -m unittest engine.tests.test_search engine.tests.test_package`. One search on the real index for the query that showed the fault (cribbage, 2026-12-10) to see each work once; the result is read, not asserted.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-improve-the-keyword-search-results#C`.

### Increment D — Read the start of a book by its id

**Outcome:** `python3 -m kb read-start BOOK_ID` prints the start of the book's current version in a bounded piece, so a reader no longer copies a locator by hand to read the abstract and introduction.
**Dependencies:** none (it does not touch the search or the index).
**Affected areas:** `engine/kb/read.py`, the command in `engine/kb/__main__.py`, `engine/tests/test_read.py`, `docs/specs/reading.md`.
**Steps:**
1. Read `engine/kb/read.py` and `engine/kb/locator.py`, and name in the Result how the locator of the first block of a version is made (`locator.make` with block 0 is the expected form). If a version has no first block that can have a locator, the command says so and exits non-zero, as `read` does for a passage it did not read.
2. Write the tests first: a book of a plain text, a web page and a paper each give their first block text under the untrusted marker, with the book's citation and caveats exactly as `read` gives them; `--chars` is bounded by the same minimum and maximum as `read`; an unknown book id, a book that is not active and a book with no converted version are refused with the same statuses `read` uses; the result of `read-start` equals the result of `read` called with the locator of block 0. See them fail.
3. Add `read.start(store, book_id, version_id=None, chars=DEFAULT_CHARS)`. `locator.make(ref, conversion, 0)` needs the `ref` and `conversion` that `_read` loads itself after its checks, so a small refactor comes first: `_read` takes `loc=None` to mean the first block and builds the locator once the conversion is loaded, so the bound, the marker, the root scrub, the checks and the status values stay in one place; the tests of `read` are run unchanged to show nothing else moved. **[my call]** "first page" means the start of the text, whatever the kind; the abstract is not detected, because for a paper, a web page and a text the first piece of the converted text holds it, and a rule per kind would be a guess.
4. Add the command `read-start` with `--version` and `--chars`, printing the same JSON as `read` and exiting 1 on a status that is not found.
5. Update the reading spec where it describes `read`.
**Verification:** `python3 -m unittest engine.tests.test_read engine.tests.test_package`. One run on a real book id to see its start; the output is read, not asserted.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-improve-the-keyword-search-results#D`.

### Increment E — Show the queued and failed fetches of a topic with their reason

**Outcome:** `crawl-topic books --topic …` lists each queued, fetching, failed and blocked row of the topic with its host and its reason, so a gap can be told from a fetch error. The counts stay as they are.
**Dependencies:** none (it does not touch the search or the index).
**Affected areas:** `engine/kb/agenttopics.py` (`books`), the `crawl-topic books` command, `engine/tests/test_agenttopics.py`, `docs/specs/crawl-topics.md`.
**Steps:**
1. Read `agenttopics.books` and the queue columns (`reason`, `domain`, `status`, `tries`, `next_try`), and name in the Result which of them a reply may carry. The function states that no address is shown, because an address can hold a token; this increment keeps that rule.
2. Write the tests first: a topic with two failed rows, a queued row and a blocked row lists each under `fetches` with its status, host and reason; the counts are the same as before; a row of another topic is not listed; an address that holds a token never appears, only its host; a reason is cleaned and cut by `textutil.clean`, so a reason that imitates the untrusted marker or holds control characters is plain text; the reply is still within `MAX_BOOKS_REPLY`, and a topic with more rows than the limit says how many were left out. See them fail.
3. In `books`, read `domain` with each queued, fetching, failed and blocked row, and return up to a fixed number of them (newest first) in a new `fetches` list with `status`, `host`, `reason` and `tries`; the number left out is a field of its own. The reason is shown through the function's own `_shown_reason`, so the rule that no number with a fraction is shown still holds, and the loop that keeps the reply within `MAX_BOOKS_REPLY` trims `fetches` as well as `books`. **[my call]** the host and not the address, because of the existing rule; the todo asks for the title or address, and a title does not exist for a fetch that never made a book. The owner may allow the address if a token is stripped; that is a separate decision.
4. Print the list in the command, and update the crawl-topics spec where it says what `books` shows.
**Verification:** `python3 -m unittest engine.tests.test_agenttopics engine.tests.test_package`. One run for the cribbage topic on the real queue, read to see whether its two failed fetches now show a reason. The queue is read only.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-11-improve-the-keyword-search-results#E`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. B changes the result shape and the index schema, so A's tests are rerun after B, and
A's and B's are rerun after C. D and E touch other modules (`read.py`, `agenttopics.py`) and are confirmed by their own tests; the search tests are not rerun for them. No whole-suite run: the owner has a separate item for that. Outside the tested area, the change to the index format could break any
test that builds an index file by hand or reads `FORMAT`; B names the crawl tests it runs for that.

## Risks and sensitive actions

- The engine change voids the crawl approval, and a copy into the main checkout needs the crawl stopped and a new approval. The owner decides when.
- The new filter values and the partial query reach the index as input from the command line. Each is a bound parameter and the words are still quoted; B and A test a hostile value. Ask the owner whether to run a security review with `security-review` for this surface.
- Rebuilding the real index rewrites `search.sqlite`; it is derived, so nothing is lost, but a search during the rebuild waits or fails.
- A search result shows text from outside the library; the marker rule on the excerpt is unchanged, and `copies` carries titles, which are already scrubbed by the same rule as today.

## Review record

**Reviewer agent (`reviewer`), one exchange, whole plan.** Eight findings, one blocking. Applied: the test module `test_index` does not exist, so B names `test_search`, `test_crawlsteps`, `test_crawlrun` and `test_catalog`; the partial-match count is made before any cut; the completion criteria are qualified for B and C; C's threshold is read from the real index; D refactors `_read` so the first-block locator is built where `ref` and `conversion` exist; E reuses `_shown_reason` and trims `fetches` to the reply bound; B states how `shelf` staleness and the `added` date form are handled; the wording of D and E dependencies. Rejected: none.

**Codex (`wb run review-engine`, plan `plan-b7bdc38295fcd856`), 4 rounds of a bound of 3, extended to 4 by the owner (digest `f5d5d8955b9b5be8135b35a01527c12b`).** Round 1: 3 findings, all applied (exact count before any cut; paging until the limit of distinct works; grouping by hash and recorded same-work links, not by title). Round 2: 4 findings, 3 applied (`match: "all"` on full hits; a step that updates the reading spec; connected-component grouping) and 1 rejected (R2-F2: a row is at most 2000 characters, so the scan limit never cuts it). Round 3: 1 finding, applied (`matched` and `missing` from the per-word membership, not substrings). Round 4: converged, no findings.

**Left for the owner:** whether the address of a failed fetch may be shown with a token stripped (E shows the host only); the filters of the searches by meaning (an older todo item); the threshold and size of the heading demotion, which C sets from a read of the real index; the stop of the crawl and a new approval when the engine change is copied into the main checkout.

## Deferred work

- Spelling variants (modelling and modeling): needs stemming or a word list.
- A filter by topic: the topic lives in the crawl queue, not the index.
- Demoting navigation and advertising pages.
- Filters by shelf or kind for the searches by meaning (`problem-search`, the card and theme searches): the todo item from 2026-11-20 is the owner's decision and stays listed.
- The address of a failed fetch in `crawl-topic books`, with a token stripped: the owner's decision, since the function withholds addresses on purpose.

## Result

Empty until work starts.
