# Replace the arXiv abstract-page books of the crawl with the papers

Status: Completed
Created: 2026-12-12
Candidate: none (a correction that follows from a finding: before the crawl could take PDF files it kept the abstract page of an arXiv paper as a book, and `2026-11-19-fetch-arxiv-papers-in-the-unattended-crawl` left those books for the owner to decide)
Specs: population

## Goal

A search of the library no longer finds an abstract where the paper is meant. For each book of the crawl that holds only the abstract page of an arXiv paper, the library holds the paper, and the abstract-page book is put away once the paper is kept. The owner decided this on 2026-12-12.

Measured on 2026-12-12, engine at commit `6bf9ca9`, on the books and the queue read only: 75 active books that the crawl filed are web pages at an arXiv `/abs/` address. 2 of their papers are already held as books of the crawl, so 73 are to be fetched. All 75 came from seed topics, none is on the default shelf, and none of the 75 papers is held by a book of the owner's. Their queue rows are `kept` (74 of source `openalex`, 1 of `web-search`), and 74 are keyed `arxiv:<id>`, so discovery or a new row cannot queue those papers again. The other row holds a `doi.org` address, and its paper is one of the 2 already held. All 75 have `reshelved` or `crawl_unplaced`.

## Scope

- A command, `kb abstract-refetch`, that lists and, with the digest of the list and in the owner's terminal, does two things: puts back into the queue the row of each abstract-page book whose paper is not held, and puts away each abstract-page book whose paper is held and kept.
- What says it: the population spec and the engine README.

## Non-goals

- A fetch outside the crawl: the paper is taken by the ordinary run, under its limits, blocklists, judgement, cards and shelving.
- Books of the owner's, including the books at arXiv `/abs/` addresses that the crawl did not file.
- Abstract pages of other sites than arXiv.
- Deleting a book. A book put away has the state `removed` and keeps its files.
- A second try of a paper that failed or was judged out: its abstract-page book stays.
- Moving the paper to the shelf of the abstract-page book; it is shelved as any new book.

## Assumptions and constraints

- **Which books.** A book that the crawl filed (`auto_filed`), active, of kind `web page`, whose identity key `url` is an `/abs/` address of `arxiv.org`, `www.arxiv.org` or `export.arxiv.org` (read by `webaddr.identity_key`), and that the crawl has finished with (`reshelved` or `crawl_unplaced`). An unfinished one is skipped.
- **The paper is held and kept** when an active book is one of these: the owner's, with the identity key `arxiv` of the same id; or the crawl's, with that key or as the kept book of an open-copy row of the same work (`found_from` `copy:<source_id>` of the abstract-page book's row), with a `crawl_judged` with `ok` true and `reshelved` or `crawl_unplaced`, so that no later step can weed it.
- **Put back into the queue** when the paper is not held, the abstract-page book's queue row (the `candidate` of its `crawl_found`) is `kept` with that book's id, the row's own address is an arXiv address of the same paper (the fetch step decides by the row's address), and the fetch step would not end the row as already held (the same identity lookup and the same test of the holding book). The row goes from `kept` to `queued` with `tries` 0 and no reason, next try or book. This is a new transition of `crawlstate`, the only one that changes a `kept` row besides `reject_kept`. The row keeps its source, topic and weight. The fetch step already takes such an address as a paper, and already lets a book of the crawl's own not block it.
- **Otherwise** the book is listed as skipped with the reason: the row is queued or being fetched (wait), failed or rejected (the paper could not be had; the abstract stays), missing, holding another book, or holding an address that is not the paper's; or the paper's key is held by a book that the fetch would not take over.
- **Put away** writes a new event, `crawl_replaced`, with the id of the paper's book (`replaced_by`), then sets the state `removed`. No queue row is changed. `crawl_withdrawn` keeps its one meaning and form, and `withdraw-kept` neither finishes nor acts on a book with `crawl_replaced`. A stop between the two writes leaves an active book with the event, which the next run of this command finishes. A book with a rejection in force is left alone: in force is read from the live events (`crawlbooks.live`), so a rejection that a later `crawl_rejudged` overturned does not count.
- **The list and the digest,** as `withdraw-kept` works: without `--digest` it reads only and prints both lists and a digest of them; with it, it needs the owner's terminal and the run lock free, so no crawl run is going, and refuses a list that changed. It calls no model and makes no request.
- **The command is run twice:** once to put the rows back, and again after the crawl has fetched the papers, to put the abstract pages away. A further run finishes any that were still waiting.
- **Cost.** 73 fetches from arXiv, out of 200 fetches a day (150 a day for one site), at the pace for arXiv; the rows put back are older than the rest of their topics' rows, so they are taken first; 73 judgements and card sets; up to 73 more books toward `filed_total` (4500; about 2,700 used).
- The change is in `engine/kb`, which voids the approval of the crawl. It is built and tested in a worktree and copied to the main checkout in one step.
- **Builder's choices, for the owner to accept with the approval of the plan:** the old rows are used again rather than new rows added; a paper judged out leaves its abstract page in the library; one command does both steps; the command stays after this use.

## Completion criteria

1. With a test store and queue: the listing changes nothing; with the digest, the rows of books without a paper are `queued` as described and no book changes; books whose paper is held and kept are `removed` with the event naming the paper, and no row changes. A second run with nothing new does nothing.
2. An unfinished abstract-page book, a paper that is active but not yet judged or not yet finished, a paper judged out, a failed or rejected row, a row holding another book or another address, a book of the owner's, a page of another site and a book with a rejection in force are not acted on, and each listed one says why.
3. With no digest of the right form, a changed list, a held run lock or no terminal, nothing is written.
4. A row put back is fetched by the fetch step as a paper beside the abstract-page book, and ends `kept` with the paper's book.
5. The report of the day an abstract-page book was first filed, made again, shows it as replaced by the paper, not as moved or withdrawn by the owner. A kept open copy of the same work counts as the paper. Topic sampling skips a replaced book as it skips a withdrawn one.6. On the real library, the listing alone (read only) names the books by group; the Result records the counts. It is expected to give 73 to queue and 2 to put away.
7. A book with a rejection in force is left alone, and one whose rejection was overturned is acted on. A book left half done by a stop is finished by this command and left alone by `withdraw-kept`.

## Increments

### Increment A — List, queue again and put away the abstract-page books

**Outcome:** `kb abstract-refetch` does both steps as described.
**Dependencies:** none.
**Affected areas:** a new `engine/kb/crawlrefetch.py`, `engine/kb/__main__.py`, `engine/kb/crawlstate.py` (the transition), `engine/kb/crawlbooks.py` (the event), `engine/kb/crawlreport.py`, `engine/kb/topicsample.py` and `engine/kb/crawlwithdraw.py` (the readers), `engine/kb/crawlfetch.py` only to share its test of a holding book, their tests, `docs/specs/population.md`, `engine/README.md`.
**Steps:**
1. In a worktree, write the tests of criteria 1 to 5 and 7 first, then the change. Each reader of `crawl_withdrawn` is taught `crawl_replaced` where it must act on it.
2. Say it in the population spec and the README, with the two runs and that the crawl is stopped for them.
3. Copy the change to the main checkout and run the listing of criterion 6.
**Verification:** the new `engine/tests/test_crawlrefetch.py`, `test_crawlstate.py`, `test_crawlbooks.py`, `test_crawlfetch.py`, `test_crawlreport.py` `test_crawlwithdraw.py` and the tests of `topicsample`; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-replace-arxiv-abstract-page-books-with-the-papers#A`.

## Verification for the plan as a whole

That of the one increment. No whole-suite run. The two runs of the command with `--digest` on the real library are the owner's and are not part of the increment.

## Risks and sensitive actions

- The command changes the queue and the state of books. It does so only in the owner's terminal, on a list that was shown. A book put away keeps its files; no command puts it back yet.
- A row that was `kept` counts again as queued, so the report of the day it was first kept, made again, shows one fewer kept.
- A paper may be over `pdf_max_mb` (10) or held by the PDF scans; its abstract page then stays, or the paper waits as any held book does.
- A row put back that is taken in a run where the crawl takes no PDF file is rejected for good, and its abstract page stays.

## Review record

- Reviewer agent (read only), 2026-12-12: no blocking findings. Applied: the row's own address must be the paper's; the fetch step's own test of a held paper; a kept open copy counts as the paper; the paper and the abstract-page book must be finished; the order of the rows and the PDF-off case stated. Not applied: the default limits of one site and of queued rows of one site, since the owner's plan sets 150 and 400.
- Codex (`gpt-5.6-terra`), 2026-12-12, 2 of 3 rounds, converged. Round 1, both applied: a new event `crawl_replaced` in place of a second form of `crawl_withdrawn`; a rejection is in force only by the live events. Round 2: no findings.

## Deferred work

- Abstract-only pages of other sites, such as publishers' record pages.

## Result

Increment A, 2026-12-12. Built in a worktree and copied to the main checkout in one step.

- **Done:** `kb abstract-refetch`, the transition `requeue_kept`, the event `crawl_replaced` and its readers, the population spec and the engine README.
- **Tests:** the seven named modules with `-W error::ResourceWarning`, 576 tests, all pass. The ResourceWarning lines ignored at collection appear on the unchanged checkout too. `wb run code-work check`: no problems.
- **Criterion 6, the listing on the real library (read only):** 73 to queue, 2 to put away, none skipped.
- **Review:** the reviewer agent found nothing blocking; its three points were applied (a scan-held paper is said to be held, a replaced book is not also counted as left on default, a module docstring). Codex reviewed the increment: 1 of 3 rounds, no findings.
- **Not done:** the two runs with `--digest`, which are the owner's, and the new approval of the crawl. No security review was run.
- **Known limit:** `withdraw-kept` checks the status of a book's row and not which book it holds, so on an abstract-page book of an agent topic whose row was queued again it could reject the paper's row. None of the 75 is of an agent topic.

Completed on 2026-12-13: the completion criteria are met. The owner ran the first `--digest` run (73 rows queued, 2 books put away) and approved the crawl. On 2026-12-13, 72 of the papers were still waiting to be fetched and 1 had been rejected, so that its abstract page stays. Putting away the abstract-page books of the fetched papers is a later run of the same command.
