# Finish a resumed capture after a stop, and find a paper filed from an arXiv mirror page

Status: Completed
Created: 2026-12-31
Candidate: none (two small faults left by the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`)
Specs: fetchers

## Goal

Two faults that the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval` left:

- **A capture that adopts a filed payload and is stopped right after it marks the fetch done leaves the book unfinished.**
  `capture_url._resume` calls `stages.reconcile`, which marks the stage `fetched` done when it adopts the payload. Only then
  does `_resume` do the rest:
  - give a book of the kind `web page` the kind `paper` or `text`;
  - give a PDF the title from discovery;
  - record the identity keys (`_register_from_source`);
  - write the `filed` event.

  A stop between the two leaves the stage done. The next capture of that address sees the done fetch and returns `held` at
  once, so the book stays a web page with no title, without its keys and its `filed` event. The Liquipedia fetcher
  (`kb/fetchers/liquipedia.py`) calls the same `_resume`, so it has the same gap.

  `capture_arxiv._resume` has the same gap for its keys (`_register`) and its `filed` event. On a done fetch,
  `_held_or_resumed` repairs only the title, authors and year (`_finish`).
- **A paper request does not find a book filed from an arXiv mirror page.** `crawlworks.book_at_arxiv_page` looks for the
  paper's `/abs/`, `/pdf/` and `/html/` pages under the three hosts of `webaddr._ARXIV_HOSTS` only. Since that plan's
  Increment B, `webaddr.arxiv_paper` also reads every host under `.arxiv.org` and `xxx.lanl.gov`. So a book captured from
  such a page answers no request for that paper: the request fetches it again. No such book exists today: the owner's index
  holds no address on a mirror host (read on 2026-12-31).

No book is left half done today. On 2026-12-31, every one of the library's 6,718 books with a done fetch had a `filed`
event with its version's hash (a read-only count over the library). So closing the gap from now on is enough.

When the plan is done:

- A resumed capture does its finishing work before the fetch is marked done, so a stop at any point leaves either a fetch that
  is not done, which the next capture resumes, or a finished book. For `capture_arxiv` the current version and its title,
  authors and year are still set after the done mark, and the next capture repairs them, as today (Scope).
- A paper request finds a book filed under any page address of the paper that `webaddr.arxiv_paper` reads.

## Scope

- `capture_url._resume`, which the Liquipedia fetcher also calls. When the stage is not done and a payload is filed:
  1. It adopts the payload with `store.adopt_payload`, which checks it against its hash list and is safe to repeat. A payload
     that fails the check is left to `stages.reconcile`, which marks the stage failed as today.
  2. After a good adoption, it does the finishing work: the kind, the title, the keys and the `filed` event.
  3. Then it calls `stages.reconcile`, which adopts again and marks the stage done.

  Each part of the finishing work keeps today's rule, so a repeat after a stop between steps 2 and 3 changes nothing:
  - the kind changes only from `web page`;
  - the title is set only when the book has none;
  - the keys are set and reassigned to this same book;
  - the `filed` event is written once.
- `capture_arxiv._resume`: the same order for `_register` and its `filed` event. `_finish` (the current version, and the title,
  authors and year from it) stays after the done mark: a stop between them leaves those for the next capture of a done fetch,
  which `_held_or_resumed` repairs today with `_finish`. So for `capture_arxiv` a finished book means its keys and its event;
  its current version and its metadata follow on the next capture, as today.
- The title from discovery is the one the caller gives, as today; it is not stored. The crawl's web fetcher
  (`kb/fetchers/web.py`) gives its candidate row's title on every try, so the crawl's next capture has it again. A capture given
  no title leaves the title empty, as a first capture given none does. The crawl's title step (`crawlfetch._titles`) later
  fills an empty paper title from OpenAlex.
- `crawlworks.book_at_arxiv_page`:
  - It keeps its ranges over the three hosts it reads today.
  - It adds one search of the `url` identities whose value, in lower case, holds `arxiv.org` or `lanl.gov` (with `instr`, the
    texts as bound values, no wildcard), or holds any character outside ASCII. A host is never percent-encoded, while a path
    may be (`/%61bs/`, which `webaddr.arxiv_paper` reads as `/abs/`), so a search by host finds every page address a search by
    path would miss. A host a capture kept in letters that `webaddr` folds to ASCII (full-width `ａｒｘｉｖ`) is among those
    that hold a character outside ASCII. The index's 8,189 addresses (2026-12-31) are read in a few milliseconds, and few of
    them are on arXiv's hosts.
  - Each value found is kept only when `webaddr.arxiv_paper` reads it as that paper, as today. That drops another paper, a
    longer id that begins the same way, a host that only holds those letters, an address with a query, and a version
    (dropped as today).
  - The values are looked at once each: those of the ranges first, in order of value, as today, then the rest in order of
    value. So the book returned when two match is fixed.
- Tests in `test_capture_url.py`, `test_capture_arxiv.py` and `test_crawlworks.py`, and the docstrings of the changed
  functions.

## Non-goals

- Books left half done by an earlier engine: there are none (above), and nothing repairs one after the fact.
- The aliases that the Liquipedia fetcher adds after `_resume` when another address led to the adopted book. A stop before
  them leaves that address without an alias; the next capture of it reaches the done book through the canonical address
  and aliases it there (`liquipedia.py`'s branch for a done book).
- `capture_repo`, which adopts with `_register` and writes no `filed` event, and `capture_file`, which already writes its
  event before the done mark.
- A version that is `skipped` (a duplicate) is left as today.
- Recording an `arxiv` identity key for a book filed from a page: a page stays a page, found by its address.
- The `fetchers` spec, which already names the mirror hosts.

## Assumptions and constraints

- Engine edits void the crawl approval. Each increment is built in a worktree and copied into main under the run lock, and
  the owner approves the crawl once, after both copies.
- `store.adopt_payload` is safe to repeat and never writes to the payload's files (its docstring), so calling it before
  `stages.reconcile`, which calls it again, changes nothing that `reconcile` relies on.
- The search by text in `book_at_arxiv_page` is a scan of the `url` identities. Its cost grows with the index. It runs once for
  each paper request a fetch serves, after the lookups by key.

## Completion criteria

1. Tests for `capture_url`, each of a book first made by a failed fetch (so of the kind `web page`) and then given a filed
   payload by a try stopped before its done mark:
   - A capture that adopts a PDF and is stopped right after `stages.reconcile` returns leaves a finished book: the kind
     `paper`, the title from discovery, its keys in the book and in the index, and one `filed` event.
   - The same for a text file and the kind `text`.
   - A capture that resumes a filed PDF with no title given (after a stop before the done mark) finishes the kind, the keys
     and the event, and leaves the title empty.

   The first two fail on today's code; the third passes on it too, and guards the rule.
2. A test shows that a capture stopped after the finishing work and before the done mark is finished by the next capture,
   with one `filed` event and nothing else changed.
3. A test shows that a `capture_arxiv` capture stopped right after the adoption leaves its keys and one `filed` event. The
   test fails on today's code.
4. A test shows that `book_at_arxiv_page` finds an active book filed under an `/abs/`, `/pdf/` or `/html/` address of the
   paper on a host under `.arxiv.org` and on `xxx.lanl.gov`, one whose stored path is percent-encoded (`/%61bs/`), and one
   whose stored host is in full-width letters that `webaddr` folds to a mirror; it
   fails on today's code. It also finds none for a longer id that begins the same way or for a host that only holds the
   letters `arxiv.org`, and returns the same book when two match.
5. The existing tests named in each increment's verification line pass unchanged.

## Increments

### Increment A — Do a resumed capture's finishing work before the fetch is marked done

**Outcome:** the first fault of the Goal is closed in `capture_url` (and so for the Liquipedia fetcher) and in
`capture_arxiv`.
**Dependencies:** none.
**Affected areas:** `engine/kb/capture_url.py` (`_resume`), `engine/kb/capture_arxiv.py` (`_resume`),
`engine/tests/test_capture_url.py`, `engine/tests/test_capture_arxiv.py`.
**Steps:**
1. Write the tests of criteria 1 to 3.
   - The set-up of criterion 1: a failed fetch, then a try stopped between filing the payload and the done mark (as an
     existing test does, by patching `stages.mark`).
   - The stop after the adoption: a stand-in of `stages.reconcile` that calls the real one and then raises.
   - For `capture_arxiv` with an id without a version, the stand-in server answers the metadata request first.

   See the tests of criteria 1 and 3 fail on today's code.
2. In `capture_url._resume`, adopt with `store.adopt_payload` and do the finishing work before `stages.reconcile`, as the
   Scope says.
3. In `capture_arxiv._resume`, the same for `_register` and the `filed` event.
4. Write the docstrings.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_capture_url engine.tests.test_capture_arxiv engine.tests.test_fetcher_liquipedia engine.tests.test_crawlfetch`. The
Liquipedia fetcher calls `capture_url._resume`, and the crawl's fetch calls the captures and reads their results.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-31-finish-a-resumed-capture-after-a-stop-and-find-a-paper-filed-from-an-arxiv-mirror-page#A`.

### Increment B — Find a book filed from any arXiv page address of the paper

**Outcome:** the second fault of the Goal is closed.
**Dependencies:** none (after A only so that the two copies into main go in order).
**Affected areas:** `engine/kb/crawlworks.py` (`book_at_arxiv_page`), `engine/tests/test_crawlworks.py`.
**Steps:**
1. Write the test of criterion 4 and see its first part fail on today's code.
2. Add the search by text to `book_at_arxiv_page`, as the Scope says.
3. Write the docstring.
**Verification:** from the root of the tree, `KB_CONFIG_DIR=<empty folder> engine/.venv/bin/python -W error::ResourceWarning -m unittest
engine.tests.test_crawlworks engine.tests.test_webaddr`.
**Evidence:** the one local commit, with the trailer
`Plan: 2026-12-31-finish-a-resumed-capture-after-a-stop-and-find-a-paper-filed-from-an-arxiv-mirror-page#B`.

## Verification for the plan as a whole

The two increments touch different modules. Each increment's verification stands, and B changes nothing A's tests read.
After each copy into main its verification is rerun there. After the second copy, `python3 -m kb crawl-status`, run from
`engine/`, shows that the code is not covered until the owner runs `crawl-approve`.

## Risks and sensitive actions

- The change voids the crawl approval: the owner runs `crawl-approve` after the copies.
- The finishing work now runs before the done mark, so a stop between them repeats it on the next capture. The `filed` event
  is written once, the kind and the title change nothing on a repeat, and the keys are reassigned to the same book.
- The search in Increment B reads addresses from the index that a page chose. The texts it looks for are the fixed host
  fragments `arxiv.org` and `lanl.gov`, bound as values; no address and no id reaches the query text. A value found counts
  only when `webaddr.arxiv_paper` parses it and the id it gives equals the request's checked id.
- No model call, network request or secret is involved.

## Review record

**Codex, through the review engine** (rounds 1 and 2 `gpt-6.1-terra`, round 3 `gpt-6.2-sol`): 3 rounds of a bound of 3, not
converged. Every finding was applied:
- Round 1: the title from discovery is not stored. The Scope says where it comes from on each try, and a test covers a capture
  given none.
- Round 2:
  - The search by path missed a percent-encoded path. It now goes by host.
  - The arXiv capture's metadata still follow the done mark. The promise is narrowed to say so.
- Round 3:
  - A host in full-width letters missed the ASCII search. Stored addresses with any character outside ASCII are also read.
  - The Risks said the id was bound. They now name the bound host texts.

**The reviewer agent**, 2 exchanges of a cap of 6. The first gave nine findings, two of them blocking:
- the Liquipedia fetcher has the same gap;
- the marker "no `filed` event" was wrong for repository books and skipped versions.

Its ninth finding pointed to `capture_file`, which writes its event before the done mark. The plan was rewritten on that
design, which closes both blocking findings. A read-only count of the library (6,718 done books, each with its `filed` event)
showed that nothing needs repairing after the fact.

The second exchange closed all nine and gave no blocking finding. Its notes were handled as follows:
- one criterion's wrong claim of failing on today's code: corrected;
- a broad sentence in the Goal: already narrowed;
- a defect older than this plan, in the crawl's sweep: put on the owner's list.

Nothing is left open for the owner.

## Deferred work

None yet.

## Result

### Increment A

Built in a git worktree on top of edd73f7.
- `capture_url._resume` adopts a filed payload with `store.adopt_payload`, then does the finishing work in the new
  `_finish_adopted` (the kind, the title, the keys, one `filed` event), then calls `stages.reconcile`.
- `capture_arxiv._resume` does the same for its keys and event (the new `_keys_and_event`); `_finish` still follows the done
  mark.
- Two guards beyond the Scope's words, both following what `reconcile` does:
  - The finishing work runs only when `stages._needs_met` allows the adoption, so a blocked stage is left as it is.
  - When the first adoption raises a `KbError` that is not a failed check (an unreachable library) and `reconcile`'s own
    adoption then succeeds, the finishing work runs after it.
- Tests: in `test_capture_url.py`, four tests in `TextTest`, for criteria 1 and 2 and the refused first adoption. In
  `test_capture_arxiv.py`, one test, for criterion 3.

Verification, run from the worktree root with the engine's venv and an empty `KB_CONFIG_DIR`:
- The new tests on the code before the change:
  - The PDF and text cases of criterion 1 failed (kind `web page`, no title).
  - The test of criterion 3 failed (no sha256 key).
  - The test given no title and the test of criterion 2 passed, as the criteria expect.
  - The test of the refused first adoption failed on a scratch copy with only its branch removed.
- The plan's line (`test_capture_url test_capture_arxiv test_fetcher_liquipedia test_crawlfetch`, `-W error::ResourceWarning`):
  541 tests, OK, 4 skipped.
  - The output holds five lines about an unclosed socket. The same line on a scratch copy of edd73f7 printed the same five,
    so they are older than this change.

Review: the reviewer agent, 1 exchange of a cap of 6, gave no blocking finding.
- Applied:
  - The test of criterion 2 checks the state the stop leaves (the finishing work done, the fetch not done) and that the
    repeat changes nothing in the book's root.
  - A refused first adoption is finished after the one that succeeds, with a test.
  - The guard calls `stages._needs_met` instead of copying its rule.
  - A small wording fix in a test helper.
- Narrowed: the docstring of `_resume` no longer promises a finished book to a caller with work of its own after it. A
  resumed Liquipedia page keeps no title. This is older than the plan, and is on the owner's list.
- Noted: a failure inside the finishing work would now recur on each capture, because the stage stays not done. No path
  was found that files a payload without the source fields that work reads.

Not run: the whole suite.

### Increment B

Built in the same worktree on top of Increment A's commit.
- `crawlworks.book_at_arxiv_page` keeps its ranges over arXiv's own hosts. It then reads the `url` identities in two
  searches, not one: one whose lower-case value holds `arxiv.org` or `lanl.gov` (`instr`), and one whose value holds a
  character outside ASCII (a bound `GLOB` pattern).
- It merges the two, drops the values the ranges already gave, and sorts the rest by value. Each value still counts only
  when `webaddr.arxiv_paper` reads it as the paper.
- Tests: in `test_crawlworks.py`, five tests in `AlreadyHeld`.

Verification, run from the worktree root with the engine's venv and an empty `KB_CONFIG_DIR`:
- The new tests on the code before the change:
  - The mirror cases failed (request left waiting): `.arxiv.org` hosts, `xxx.lanl.gov`, `/%61bs/` and full-width.
  - The test of two mirror addresses failed.
  - The tests of non-matches and of arXiv's own host first passed, as guards.
- The upper-case host case failed on a scratch copy with only `lower()` removed.
- The plan's line (`test_crawlworks test_webaddr`, `-W error::ResourceWarning`): 237 tests, OK, no warnings.
- A read-only timing on the owner's identity index, 2026-12-31:
  - the search by host matched 199 values in 0.02 s;
  - the search for a character outside ASCII matched none in 0.007 s.

Review: the reviewer agent, 1 exchange of a cap of 6, gave no blocking finding.
- Applied:
  - The docstring says no address or id reaches the query text, and that the ranges cover arXiv's own hosts in canonical
    form only. An own-host address in another form is looked at with the rest.
  - New cases:
    - a valid longer id that begins with the asked one;
    - a `lanl.gov` lookalike host;
    - an upper-case mirror host.
  - The redundant ordering in SQL is dropped; the merge sorts.
- Left as it is: the two searches by host do not depend on the paper, and run again for each paper of a request. They cost
  milliseconds.

Not run: the whole suite.
