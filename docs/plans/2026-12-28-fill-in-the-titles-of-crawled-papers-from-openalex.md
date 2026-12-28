# Fill in the titles of crawled papers from OpenAlex

Status: Completed
Created: 2026-12-28
Candidate: none (a correction that follows from a finding: papers filed before the title fix of 2026-12-22 have no title)
Specs: population.md, card.md

## Goal

A paper that the crawl filed from an OpenAlex work, and that has no title, gets the title OpenAlex gives the work, and the card search, its
citations, the theme rows and `card-show` show that title, though the card was made with none.

The crawl gives a paper the title of its OpenAlex work since commit `b60841f` (plan `2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#C`),
through the `title` column of the queue that the fetch hands to the capture. The papers filed before it, and a few filed since from rows that
carried no title, have none: their PDF holds no title in its metadata, so the conversion gave none either. Their cards were made then, and a
card copies the book's title when it is made and is never edited (`card.md`, "What a card holds"), so the card search, its citation lines and
the theme rows say `untitled` even when the book's title is later set.

Counted on 2026-12-28, read only, at commit `6e48eed`, with the engine's own `Store` and `card.read` and a read-only open of the queue and the
theme vectors file, by scratch scripts that printed counts and book ids only: of 4,837 active books, 91 have an empty title; 80 are papers the
crawl filed, 72 of them before 2026-12-23; all 80 have a card of their current version whose title is empty and rows in the theme vectors file.
79 of the 80 have one kept queue row of the source `openalex` whose `source_id` is a work number (`openalex:W...`; 21 of them rows of another
open copy, whose `source_id` is the work's too); 2 also have a rejected row of the same work; the eightieth came from a request by address and
has no work. Of the OpenAlex rows queued since the fix, 424 of 434 carry a title.

The owner chose, on 2026-12-28, that the titles are filled in by a pass of the refill, unattended under the crawl approval, and that the
readers of a card take the book's title where the card's is empty, with no card file changed and no model called.

## Scope

- A pass of the refill that asks OpenAlex for the titles of such works, at most 20 a run in one request, and writes each title found into the
  kept queue row of the book.
- A sweep of the fetch step that sets that title on the book, only when the book still has none.
- The card index (its citation line and its title column), the theme vectors build (`book_title`) and the card shown by `card-show` take the
  book's current title where the card's title is empty.
- The spec text of each, in `population.md` and `card.md`.

## Non-goals

- No title for a book that has no OpenAlex work: the paper of a request by address, the 7 web pages the crawl filed and the 4 of the owner's
  with no title.
- No title taken from the first line of a book's text.
- No title replaced: a book or a row that has one keeps it.
- No card made again, no card file changed and no themes extracted again.
- No owner command, and no change to how a new paper gets its title.

## Assumptions and constraints

- The refill opens the library read only (`crawlrefill._library_and_entry`, `wall_site`), and the fetch step holds it writable
  (`crawlfetch._Run.library`). The refill can write the queue through `crawlstate`, so the title goes through the row, as the capture's title
  does for a new paper.
- The request goes through OpenAlex's own `get` of the refill (the key, the list check, the stop file and a policy that follows no redirect),
  as `crawlcopies.run` and `crawlworks.run` call it, and sends only work numbers. It is not made with `openalex` off or after a refusal of
  OpenAlex for the day (`source_off:openalex`), and a refusal for the day is written as discovery writes it. The gap `gap_openalex_s` is kept
  after it.
- A title is cleaned as a source title is (`srcopenalex.title_of`), and the store cleans it again (`store.set_metadata`). One with nothing left is
  no title.
- The catalog is rebuilt as a whole after each card run (`cardqueue`), and the theme vectors file as a whole at each build of the idle step, so a
  reader's change shows at the next rebuild of each; nothing forces one.
- Engine edits void the crawl approval. The increments are built in a worktree and copied to main in one sitting while no crawl run is in
  progress, each committed through the helper; the owner runs `crawl-approve` once after the last.

## Completion criteria

1. A kept OpenAlex row whose active paper has no title is asked about at most once for good, at most 20 works in one request a run, and a title
   found is in the row after that run.
2. The next fetch step gives the book that title, only if the book still has none, and changes nothing else of it.
3. A refusal of OpenAlex marks no work and writes no title; one for the day turns the source off for the day, as discovery does.
4. Where a card's title is empty, the card index, the theme rows and `card-show` show the book's current title; a card with a title is
   shown as before; no card file changes.
5. No count of titles filled is promised: a work for which OpenAlex gives no title is marked as asked and left as it is, and the run's log
   line counts the works asked and the titles found.

## Increments

### Increment A — Ask OpenAlex for the titles of untitled papers in the refill, and keep each in the book's queue row

**Outcome:** a refill run asks OpenAlex, in one request of at most 20 work numbers, for the titles of the works whose kept row holds an active
paper of the crawl with no title, and writes each title found into that row.
**Dependencies:** none.
**Affected areas:** `engine/kb/srcopenalex.py`, `engine/kb/crawlstate.py`, a new `engine/kb/crawltitles.py`, `engine/kb/crawlrefill.py`,
`docs/specs/population.md`, and their tests (`test_srcopenalex.py`, `test_crawlstate.py`, a new `test_crawltitles.py`,
`test_crawlrefill.py`).
**Steps:**
1. Write the tests first and see them fail.
2. `srcopenalex.titles(numbers, get)`: one request to `/works` with `filter=openalex:W1|W2...`, `per_page` the count and `select=id,display_name`,
   for 1 to 20 work numbers, giving `{number: title or None}` for the works the answer holds, each title through `title_of`. It refuses a bad
   argument before any request, as `copies` does, and a refusal of the source is a `SourceRefused`.
3. `crawlstate`: `title_looked_up(conn, work)`, and `record_titles(conn, found)`, which in **one transaction** writes, for each work of
   `found` (`{work: (title or None, [row ids])}`), the `title` of each named row that is `kept` and has none, and bumps the counter
   `title:<work>` under the day `permanent`, and nothing else. A stop leaves either every title and mark of the answer or none of them, so no
   row holds a title whose work is unmarked.
4. `crawltitles.run(conn, get, now, open_store)`: with `source_off:openalex` set for the UTC day, nothing. Else the kept rows of the source
   `openalex` whose `source_id` is a work number, with no title and a `book_id`, oldest first, whose book, read through `open_store()`, is
   active, `auto_filed`, of the kind `paper` and has an empty title, and whose work is not marked; at most 20 works. A book that cannot be read is
   left out. For the rows of a work, only those that hold the book are written. With none, nothing is asked. On an answer, one call of `record_titles`
   writes each title found to the rows of its work and marks each work asked, found or not. On a `SourceRefused`, nothing is written or marked, and one
   whose `for_day` is not `False` turns `source_off:openalex` on for the day. It returns `None` when nothing was asked, else
   `{"asked", "found", "refused"}`.
5. Call it in `crawlrefill._run` beside `copies()`, after it, through `(gets or {}).get("openalex") or get` and the read-only `open_store`,
   only with `plan["openalex"]` on; log `discover ok` with `titles: N works looked up, M titles found`, or the refusal as `copies()` logs it, and
   keep the gap after a request.
6. `population.md`: a paragraph after "Another copy after a refusal" saying what the pass asks, how often, what it writes and when it does not.
**Verification:** `test_srcopenalex`, `test_crawltitles`, `test_crawlrefill`, and `test_crawlstate`, with the engine's venv Python and
`KB_CONFIG_DIR` set to the scratch empty config folder; then a deliberate break of each rule of step 4 (the source off, a titled book, a
marked work, a refusal) seen caught; a test that a failure inside `record_titles` after the first row leaves no title and no mark.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex#A`.

### Increment B — Give the book the title of its row in the fetch step

**Outcome:** the fetch step gives an active paper of the crawl that has no title the title of its kept row, and nothing else changes.
**Dependencies:** A.
**Affected areas:** `engine/kb/crawlfetch.py`, `engine/kb/crawlstate.py`, `docs/specs/population.md`, `engine/tests/test_crawlfetch.py`,
`engine/tests/test_crawlstate.py`.
**Steps:**
1. Write the tests first and see them fail.
2. `crawlstate`: the works that A marked (`title:<work>` under `permanent`) and that are not yet settled, oldest mark first;
   `settle_title(conn, work)`, a counter `titled:<work>` under `permanent`; and `title_try(conn, work)`, a counter `title_tries:<work>` under
   `permanent` that gives the count after it is bumped.
3. At the start of the fetch step's run, after the sweep of orphans, take at most 100 such works. For each, the kept rows of the work with a
   title and a `book_id`: a book that is active, `auto_filed`, of the kind `paper` and has an empty title is given the row's title as
   `capture_url._set_title` does, which writes only an empty title. The work is settled once each of its rows has been seen: titled now,
   already titled, not such a book, or a row with no title. A book that cannot be read or written bumps the work's tries and leaves it for the
   next run, and a work at 3 tries is settled with its book left as it is; neither fails the step. So no work is taken more than 3 times, and a
   work that keeps failing cannot hold the place of a later one. No event is written, as the capture writes none for the title it sets.
4. `population.md`: one sentence in the paragraph of A saying the fetch step sets the title, at most 3 tries a work.
**Verification:** `test_crawlfetch`, `test_crawlstate` and `test_capture_url`, as in A; a test that a work whose book cannot be written is
settled after 3 runs and that a later work is reached while it fails; a deliberate break (a book with a title overwritten, a web page given a
title, the tries not counted) seen caught.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex#B`.

### Increment C — Show the book's title where the card's is empty

**Outcome:** the card index, the theme vectors build and `card-show` take the book's current title where the card's title is empty; the
card file is never changed.
**Dependencies:** none (A and B give the books their titles; C shows them).
**Affected areas:** `engine/kb/catalog.py`, `engine/kb/themevectors.py`, the card shown by `card-show` (`engine/kb/card.py`, and `engine/kb/__main__.py` if the title is taken there),
`docs/specs/card.md`, and their tests (`test_catalog.py`, `test_themevectors.py`, `test_card.py`).
**Steps:**
1. Write the tests first and see them fail.
2. One helper gives a card's shown title: the card's when it is not empty, else the book root's current title cleaned as `card.mechanical`
   cleans it, else empty, as now. A root that cannot be read gives the card's.
3. The catalog build stores in each row a copy of the card whose `title` is the shown title (the card file is not changed), so that the
   title column, the citation line and the text of a search result, which `result_of` renders from that stored copy and checks against it, all
   show it; the copy must still pass `card.validate`. The theme vectors build uses the shown title for `book_title`, and `card-show` renders a
   copy of the card with it.
4. `card.md`: a sentence beside the rule on the shelf, saying a card's title is the book's at its making and that a reader shows the book's
   current title where the card's is empty.
**Verification:** `test_catalog`, `test_themevectors`, and `test_card`, as in A, with tests of the title column, the citation and the
returned text of a keyword search result and of a search by meaning for a card with an empty title and a titled book; a deliberate break (a
card with a title shown with the book's, the stored copy left with an empty title) seen caught.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex#C`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. B changes `crawlstate.py`, which A changes too,
so A's `test_crawlstate` and `test_crawltitles` are run again after B; C touches no file of A or B. After the copy to main, the tests of all three increments are run once there. No live run is part of
the plan; the owner's next crawl run after `crawl-approve` is the first, and its log line of A shows the works asked.

## Risks and sensitive actions

- Text from outside (a work's `display_name` from OpenAlex) is written into book records unattended. It goes through the same cleaning as the
  title a new paper gets since `b60841f` (`title_of`, then `store.set_metadata`). Asked on 2026-12-28 whether to run a security review of this
  surface, the owner said no.
- The pass makes requests to OpenAlex with the owner's key, through the refill's existing `get`; only work numbers are sent.
- The engine change voids the crawl approval until the owner runs `crawl-approve` after the last increment.

## Review record

- Reviewer: the review engine's peer review (bridge `ask-codex`, model `gpt-6.1-terra`, profile `standard`), asked for by the owner on
  2026-12-28. Rounds 2 of 3; round 3 was refused before it ran (the profile `second-opinion` names a model the bridge reports as not available
  to the account; no round was spent), so the review did not converge.
- Round 1, applied: the search result's text is rendered from the card copy the catalog stores, so Increment C now stores a copy of the card
  that carries the shown title, and tests the returned text as well as the title column and citation.
- Round 1, applied: books that keep failing could fill the 100 places of the fetch sweep for good, so Increment B now takes only the works the
  pass marked, settles each once seen, and settles one after 3 failed tries.
- Round 2, applied: a stop between writing a row's title and marking its work would strand the book, so Increment A now writes both in one
  transaction.
- Rejected: none.
- Left for the owner: whether to approve with round 3 not run, or to have round 3 run once the profile's model is available.

## Deferred work

- The paper of a request by address and the 11 web pages with no title, which have no OpenAlex work to ask.
- A title from the first line of a book's text, which can take a running header or a repository notice.
- Why about 10 of the OpenAlex rows queued since the fix carry no title; the pass asks again for those whose book is kept.

## Result

Approved on 2026-12-28 (region `f0078c08b00e6131cf5fd66eca1f2a41a36b01184f1d237282a42e273e308f9f`, digest `811bae6f268e6d1c0d17b248501e1897`). Asked whether to run a
security review of the outside text written into book records, the owner said no. The increments are built in a git worktree from `6e48eed`
and copied to main at the end.

### Increment A

- Built: `srcopenalex.titles` and `TITLES_BATCH` (20); `crawlstate.title_looked_up` and `record_titles` (one transaction, every argument
  checked first); `kb/crawltitles.py`; the call in `crawlrefill._run` after `copies()`; the section "Titles of papers filed with none" of
  `population.md` and its cell in the table of what is built.
- Verification: the four named modules (`test_srcopenalex`, `test_crawltitles`, `test_crawlrefill`, `test_crawlstate`), with the engine's
  venv Python and an empty scratch config folder: 407 tests, OK. The new tests were seen failing before the code (the names missing).
  13 deliberate breaks on scratch copies (the source off, a titled book asked, a marked work asked, a refusal not turning the source off, a
  refusal marking works, no batch bound, an unreadable book skipping only its row, works needing no title marked, the titles request after
  a refused copies lookup, titles written outside one transaction, a titled row overwritten, the pass not called, the locations asked): all
  13 caught. `git diff --check` clean. The warnings seen (an invalid escape in `test_crawlrefill`, an unclosed database from
  `test_discover`) are on the base commit too.
- Where the code reads the plan's steps more strictly, recorded here for the owner:
  - Step 4 says a book that cannot be read is left out. The code leaves out the **whole work** for that run when any of its books cannot be
    read, because leaving out only that row let a later mark of the work strand it; a book that can never be read so holds back the
    other rows of its work. Almost every such work has one row (the counts above).
  - The code skips the titles request in a refill where the search for other copies was refused, even for that refill only, as
    `srcopenalex.SourceRefused` says a source is off for the rest of the refill; step 5 says only that it runs after `copies()`.
  - Works whose books need no title are not marked, as step 4 says, so the pass reads the root of every untitled kept OpenAlex row's book
    at each refill: 1,159 rows, one book each, counted read only on 2026-12-28.
- Review: the `reviewer` agent, 2 rounds of 3. Round 1: one blocking finding (a refusal still marked the works that needed no title),
  applied; marking works with no request (not in step 4), applied by dropping it; an unreadable book stranded by a mark of its work, applied;
  a refusal of the copies lookup for one refill not stopping the titles request, applied; only `KbError` caught around the call, rejected as
  the same as `copies()`. Round 2: no blocking finding; the three points above, recorded.

### Increment B

- Built: `crawlstate.titles_due`, `settle_title` and `title_try` (counters `titled:<work>` and `title_tries:<work>` under `permanent`);
  `crawlfetch._titles` with `TITLE_WORKS` (100) and `TITLE_TRIES` (3), called after `_sweep`; one passage of the spec section.
- Verification: the 8 new tests seen failing first. `test_crawlfetch`, `test_crawlstate`, `test_capture_url` and, as the plan asks after B,
  A's `test_crawltitles`: 524 tests, OK. 10 deliberate breaks (the sweep not called, a titled book overwritten, a web page given a title,
  tries not counted, a failing work settled at once, no bound, a work never settled, settled works still due, the newest mark first, a mark
  of another day counted): all 10 caught. `git diff --check` clean.
- Checked for the non-goal "no card made again": the card queue leaves out every book that has a card (`cardqueue.py`, `has_card`),
  whatever its title, and all 80 books have one.
- Review: the `reviewer` agent, 1 round. No blocking finding. Not changed, and recorded: the order of due works rests on the rowid of the
  counters, which only a hand-run `VACUUM` could renumber (a different order, no work starved); a database error in the sweep fails the
  step, as one in `_sweep` does; a failing row stops the other rows of its work for that step, as step 3 allows.

### Increment C

- Built: `card.with_book_title` (a copy of a card with no title, given the book's title now, cleaned as `card.mechanical` cleans a title;
  the card itself otherwise); its use in `catalog.rebuild` (the stored copy, so the title column, the citation and the text of a result of
  either search show it, and `result_of`'s check of the citation holds), in `themevectors._library` (`book_title` and the citation base) and
  in `card-show`; one bullet in `card.md`, "What a card holds".
- Verification: the new tests seen failing first (4 errors, the helper missing; 3 failures in the catalog, by-meaning and theme tests).
  `test_catalog`, `test_themevectors`, `test_card` and `test_vectors`: 501 tests, OK. `test_vectors` was added to the three the plan names
  because its verification asks for a test of a search by meaning, and those tests live there. 6 deliberate breaks (a titled card shown
  with the book's title, the card itself changed, the book's title not cleaned, the catalog storing the untitled card, the theme vectors
  taking the card's title, `card-show` not using the copy): all 6 caught. `git diff --check` clean.
- The search by meaning embeds only three neutral fields (`vectors.FIELDS`), not the title, so no card vector turns stale.
- Review: the `reviewer` agent, 1 round. No blocking finding. Applied: the spec sentence named "the readers" where three are built; it now
  names the three and says that placement and the card samples still show the card's own title. Left for later (a todo item): placement
  (`place-propose`, `place-review`, `place-apply`) and the card samples, outside the plan's three readers, still show an empty title for
  these cards.

### The plan as a whole

- Commits in main: A, B and C, each copied from its worktree commit (`a2fb3f2`, `a7b4eb1`, `fcc9da4`) and committed through the helper with
  its trailer; this plan and its review files go with C.
- Confirmed: each increment's recorded verification stands. B changed `crawlstate.py`, which A changed too, and A's `test_crawlstate` and
  `test_crawltitles` were run again after B (in B's 524). C touched no file of A or B. The tests of the three increments are run once more
  in main after the copy.
- Not run: no live crawl run or refill; the owner's next crawl run after `crawl-approve` is the first, and its refill log line
  (`titles: N works looked up, M titles found`) shows the pass. The titles reach the card search at the next catalog rebuild (after a card
  run) and the theme rows at the next build of the theme vectors.
- The crawl approval is void from the copy to main until the owner runs `crawl-approve`.
