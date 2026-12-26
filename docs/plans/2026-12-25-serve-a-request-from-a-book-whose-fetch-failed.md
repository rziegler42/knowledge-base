# Serve a request from a book whose fetch failed

Status: Completed
Created: 2026-12-25
Candidate: none (a correction that follows from a defect seen in the first project trial of requests by address)
Specs: docs/specs/fetchers.md, docs/specs/population.md

## Goal

A capture by the owner that fails leaves an active book with no file in it. `capture-url` makes the book and its identity entry first,
so that a stop still finds them, and marks the fetch `failed`. `capture-arxiv` and `capture-repo` do the same. The crawl's own failed
captures are weeded (`crawlfetch.drop`, `crawlfetch._sweep`), but an owner's book stays active.

The crawl's request step takes such a book as held. On 2026-12-25 a project asked for a Liquipedia page by its address. An earlier
failed capture by the owner had left an empty book at that address, so the request ended as available on that book and nothing was
fetched. If the step stopped taking the book as held, the fetch would still refuse the row. Its gates turn down an address or a key
that names a book of the owner's before any capture is called (`crawlfetch.owners`, `crawlfetch.adoptable`). The request would then
end with nothing filled.

The owner decided on 2026-12-25 that the crawl may fetch into a book of the owner's that holds no filed file, when a request asks for
it. Nothing of the owner's is in such a book.

When it is done:
- the request step does not take a book with no filed file as held, whatever the kind of request, the title included;
- a row the queue already holds on such a book, for an address or a key an open request asks for, is queued again for that request;
- the fetch of a row linked to an open request takes over a book of the owner's that holds no filed file at the address or key the
  request asked for, just before the capture, and fills it with one capture. If the capture does not file it, the book's mark is given
  back to the owner;
- no request ends with a book that has no filed file.

## Scope

- The request step (`engine/kb/crawlworks.py`): how a book found by address, arXiv id, DOI or title is read, what `_of_book` says of a
  book with no filed file, and what becomes of a row already on such a book.
- The fetch step (`engine/kb/crawlfetch.py`): the take-over just before the capture, and the give-back in `drop` and `_sweep`.
- Two store methods (`engine/kb/store.py`): one that marks a book with no filed file the crawl's, and one that gives it back. Each writes
  the root file's `auto_filed` and nothing else, and the first refuses a book that holds a filed file in any version.
- Their tests, the docstrings that state the rule on the owner's books (`crawlbooks.py`, `crawlfetch.py`), and the spec lines.

## Non-goals

- **A book of the owner's that holds a file, in any version.** The crawl still writes nothing into it, as today.
- **A book the request did not ask for.** A book found only at a redirect target, or by the hash of what came back, is not taken: the
  take-over happens before the capture, at the address or key of the request.
- **The crawl's own rows that are not linked to an open request.** A discovered address that meets an owner's empty book is refused
  as `already held`, as today.
- **The owner's other empty books.** When this plan was written, the library held five active books of the owner's whose only fetch
  had failed, all web pages. Nothing is done to them unless a request asks for one, and the owner's own `kb capture` of the address
  still fills one, as today.
- **A new ending.** No new end reason is added, so the copy of the list in the agents' helper (`WORK_ENDED`) and the skill in
  `package/` do not change.
- Weeding an owner's failed book when the owner's capture fails. That is a change to the owner's command, not to the crawl.

## Assumptions and constraints

- Main is at `50f6325` or later.
- **A book holds a filed file** when any of its versions has a `fetched` stage that is `done` or `skipped`, or has an `original` payload
  folder (`store.payload_dir`), whatever its stage says: a stop between `file_payload` and the stage's mark leaves a filed payload under a
  `failed` stage, and the capture's resume would adopt it. A book with no version holds none. Every version is read, not only the
  current one: a capture adds a version and makes it current before it is fetched, so a book whose current version failed can still
  hold an older filed one.
- **A book the crawl may take over** is active, not `auto_filed`, holds no filed file, has no `crawl_found`, and the `fetched` stage of
  its current version is `failed`. A stage that is still `pending` may be an owner's capture that is running, and is left alone. So is a
  book with no version, which is also what an owner's capture looks like between making the book and its version: the request step
  looks past it, and the request ends as "the fetch failed" without filling it. That is intended.
- **Which rows may take a book over:** a row linked to an open request by address while it is at the address asked (`run.by_address`),
  and a row of an open request by arXiv id whose key is that id, a DOI request for an arXiv paper (`10.48550/arxiv.`) served as an
  arXiv row included. `crawlworks.fetch_rows` gives the fetch step that second set beside `by_address`. The OpenAlex copies queued for a DOI or a title request, and a row a
  link was moved to by the search for other copies, never take a book over: their address was not chosen by the request.
- Once a book is the crawl's, every later step treats it as one: the scan, the conversion, the judgement as a requested work (the
  nearness verdicts not applied, `crawljudge`), the card and the move. Its `found` event and its identity entries stay.
- Engine edits void the crawl's approval. The work is built in a worktree and copied to main in one sitting while no crawl run is in
  progress, and the owner then runs `crawl-approve` once in a terminal.

## Completion criteria

1. An open request by address, arXiv id, DOI or title whose only book is an owner's empty book is not ended by the request step. It is
   queued and linked, or, when the queue already holds a row on that book at the asked address or key, that row is queued again and
   linked.
2. The fetch of that row takes the book over just before the capture, with an event `crawl_took_empty` written before the flag, files the
   source into the same book with one capture, and keeps the row. No second book is made and no second request is sent.
3. If that capture does not end with the book filed or held as the crawl's, the book is given back: `auto_filed` false, with an event
   `crawl_gave_back` written before the flag, and it is not weeded. Only the mark is restored: the state, the stages, the failure reason,
   the versions and the identity entries stay as the capture left them (a Liquipedia `duplicate` leaves the book `duplicate`, its
   entries moved to the other book; a failed retry rewrites the failure reason; a failed paper capture may add a version). The request
   ends as "the fetch failed" or as the capture's ending says. A death between the take-over and the end leaves a book that the next
   `_sweep` gives back in the same way, but only when it holds no filed file; one that the capture filed before the death is left for
   the retry to adopt, as the crawl's own orphans are today.
4. A book of the owner's that holds a filed file in any version is never written to by the crawl, and a row of the crawl's own that is
   not requested is still refused as `already held` on an owner's empty book.
5. The specs and the docstrings say what is built.

## Increments

### Increment A — Look past an empty book in the request step

**Outcome:** completion criterion 1 holds in tests, and no request ends with a book that holds no filed file. Until Increment B, such
a row is still refused by the fetch, and its request ends as "the fetch failed".
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlworks.py`, `engine/tests/test_crawlworks.py`.
**Steps:**
1. Write the tests first and see them fail. An open request whose book is an owner's active book with no filed file (its fetch
   `failed`, or no version) is queued with the source `request` and linked, not ended, for each kind: by address, by arXiv id, by DOI
   and by title. A book whose current version failed but whose older version is filed still ends the request with it. A request with a
   row already on the empty book (`rejected`, `already held`) has that row queued again and linked. A linked row whose book holds no
   filed file ends its request as "the fetch failed", not with the book. A row on the empty book in another status (the crawl's own
   `failed` row, which waits on its back-off) is not queued again.
2. Add a helper that says whether a book holds a filed file, reading every version and its payload folder. `_Lookup.book_of`,
   `book_at_arxiv_page` and `_titles` skip a book that holds none. `_of_book` answers "the fetch failed" for an active book that holds
   none, whatever its caller.
3. In `_Lookup.held`, a row at the asked address or key that is `rejected` as `already held`, whose book holds no filed file, and
   that may take a book over (Assumptions: the row at the address of a request by address, or the `arxiv:` row of a request by arXiv
   id) is queued again. Any other row on an empty book (an OpenAlex copy of a DOI or title request, the `/abs/` page row of an
   arXiv request) is passed over as if no row were there, so the request goes on to queue its own row or copies. In `_Lookup.queue`,
   a copy whose enqueue answers `duplicate` with such a row is skipped as a blocked address is, not linked, and the next copy is tried;
   with no other copy the request ends as "no open copy". A test covers a DOI request whose only OpenAlex copy is such a row, and one
   with a second copy. The row is set back to `queued` (its reason cleared, its tries kept) and linked, with an update guarded as `_reject_queued` is:
   `WHERE id = ? AND status = 'rejected' AND reason = 'already held'`, so a change since the read is not overwritten. When another open
   request already links the row, this one is linked to it as well. A request does this once: if the fetch rejects the row again, the
   next request step ends the request from the row, as any linked row's end does. The number of requests is bounded by
   `requests_per_day` and `requests_open`.
**Verification:** `KB_CONFIG_DIR=<an empty config folder> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_crawlworks engine.tests.test_agentworks`, run from the repository root.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-serve-a-request-from-a-book-whose-fetch-failed#A`.

### Increment B — Take over an empty book of the owner's for a requested row, and give it back if it is not filled

**Outcome:** completion criteria 2 to 5 hold in tests.
**Dependencies:** A.
**Affected areas:** `engine/kb/crawlfetch.py`, `engine/kb/crawlworks.py` (`fetch_rows`), `engine/kb/store.py`, `engine/kb/crawlbooks.py` (docstring),
`engine/tests/test_crawlfetch.py`, `engine/tests/test_store.py`, `docs/specs/fetchers.md`, `docs/specs/population.md`.
**Steps:**
1. Write the tests first and see them fail, with the identity entries a real failed capture leaves (the url entry, and the arXiv key
   for a paper):
   - a requested row by address at an owner's empty web page, through the general fetcher and through the Liquipedia fetcher, and a
     requested row of an arXiv paper on an owner's empty book: the book passes the gates, is taken over just before the capture, one capture is called, the row
     is kept, the book has `crawl_took_empty`, then `filed` and `crawl_found`, and no other book is made;
   - a requested repository root on an owner's empty book, found by the held key, is taken over and filled; a DOI request for an arXiv
     paper is taken as a request by arXiv id;
   - a `held` or `duplicate` answer that names another book: only the taken book is given back, and the other is untouched;
   - the same row when the capture fails, answers `duplicate` (a repository fetch on a book that is a web page) or raises a refusal: the
     book is given back with `crawl_gave_back`, and is active, not `auto_filed` and not weeded;
   - the same row when the fetch step ends it before any capture (no fetcher, an unusable address, a fetcher's own rejection such as
     Liquipedia's missing contact, repositories off, a held key that cannot be made, a held key that names another owner's book): the
     book is never taken over, and it has no new event;
   - a row of a DOI request's OpenAlex copy at an address where an owner's empty book sits: not taken over, refused as `already held`;
   - a death after the take-over with no file filed: `_sweep` gives the book back and does not weed it; a death after the capture filed
     the file and before `crawl_found`: `_sweep` leaves the book the crawl's, and the retry adopts it;
   - an owner's book whose current stage is `failed` but whose version has an `original` payload folder: not taken over;
   - an owner's book that holds a filed file in an older version, one whose current stage is `pending`, and one with `crawl_found`: not
     taken over, and the row is refused as `already held`, as today;
   - the same empty book with a row that is not requested: refused as `already held`, the book untouched;
   - in `test_store`: the take-over sets `auto_filed` on a book with no filed file and refuses a book that holds one in any version;
     the give-back sets it back.
2. In `store`, add the two methods.
3. In `crawlworks.fetch_rows`, return the set of rows of open requests by arXiv id (Assumptions) beside `by_address`. In
   `crawlfetch._Run.one`, for a row that may take a book over only: when the book at the row's canonical address, or the book at the
   fetcher's held key, is one the crawl may take over, neither the `owners` gate nor the held-key gate (`adoptable`) refuses it for that
   reason. Every other check of the step runs as today. Just before the capture is called, the book is checked again in full and taken
   over if it still qualifies: `crawl_took_empty` (the run and the row), then the mark. When the address and the held key name two
   different books, of anyone, or the held key names a book that may not be taken over, nothing is taken: the row goes on as today,
   refused as `already held` by the gate that names an owner's book, or captured as the crawl's own when only books of the crawl's
   are named. The id of the taken book is kept for the row. The capture then fills the taken book
   as it resumes the crawl's own unfinished books, since `adopt` takes an active `auto_filed` book with no `crawl_found`.
4. Give the book back on every end of the capture other than kept: in `drop` (in place of weeding it), in `_filed` when `adopt` answers
   `None` or the answer is `duplicate`, and when the capture raises a refusal. Any other error the capture raises ends the step and
   leaves the row `fetching`; the next fetch step's `_sweep` gives the book back, and a test covers it. The book given back is the one kept for the row, never
   the book a result names: a `held` or `duplicate` answer can name another book, which is left as it is. In `_sweep`, a book with `crawl_took_empty`, no
   `crawl_found` and no filed file is given back, not weeded; one with a filed file is left as today. The give-back writes
   `crawl_gave_back`, then the flag, and changes nothing else.
5. Correct the docstrings of `crawlbooks.py` and `crawlfetch.py` that say the owner's books are never touched, and write the spec lines:
   in `fetchers.md` "Requests by address", what a book with no filed file says to the request step, the take-over and the give-back; in
   `population.md`, the same beside the line on a request by address and the `already held` rule of the capture.
**Verification:** `KB_CONFIG_DIR=<an empty config folder> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_crawlworks engine.tests.test_crawlfetch engine.tests.test_store engine.tests.test_agentworks engine.tests.test_capture_url engine.tests.test_fetchers`, run from the repository root, and `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-serve-a-request-from-a-book-whose-fetch-failed#B`.

### Increment C — See a request fill an empty book of the owner's in a live run

**Outcome:** a live request by address for one of the owner's empty books ends with that book, carded, in the runs that take it, and
the book's records show the take-over and one filed version.
**Dependencies:** A and B, copied to main, and the owner's `crawl-approve` in a terminal.
**Affected areas:** this plan's Result only.
**Steps:**
1. On the owner's word, and with the address the owner picks from their empty books, add one request with
   `kb crawl-work add --address <address> --project <project> --reason <reason>`.
2. Follow it through the runs with `kb crawl-work list` and the crawl log, and read the book's root, events and stages.
3. Record in the Result what was seen, without the address if the owner prefers it left out.
**Verification:** the request's state in `kb crawl-work list`, the book's root file (`auto_filed`, state), its events (`found`,
`crawl_took_empty`, `filed`, `crawl_found`) and its stages, read after the card is made.
**Evidence:** the one local commit of this plan's Result, with the trailer `Plan: 2026-12-25-serve-a-request-from-a-book-whose-fetch-failed#C`.

## Verification for the plan as a whole

A's recorded run stands unless B changes its files; B reruns `test_crawlworks` in its own line, so A's module is checked again after
B. C changes no code. Nothing wider is run: the change is confined to the request step, the fetch step's gates and ends for a requested
row, and two new store methods, and the modules named in B cover each.

## Risks and sensitive actions

- **The crawl writes into a book the owner made.** Only into one that holds no filed file in any version and whose fetch failed, only
  at the address or key an open request asks for, and only for that request's row. Once filled, the book belongs to the crawl and can be
  weeded by its judgement or moved by its placement, as any requested work. An event records that it was the owner's. If it is not
  filled, its mark is given back; its state, stages, failure reason and identity entries stay as the failed capture left them.
- **An owner's capture of the same address running at the same moment.** A book whose current fetch is still `pending` is not taken,
  but an owner's retry of a failed book keeps the stage `failed` until it files, and the store's root file has no lock. In that window
  both could write into the same version. `file_payload` never overwrites, so one of them fails part-way and leaves no mixed file. This
  is left as a residual risk: it needs the owner's own capture and a crawl run on the same address within seconds.
- **An agent picks the address.** What an agent can reach is an owner's empty book at an address it names. It cannot reach a book that
  holds a file. The crawl's policy applies to the fetch: the blacklist, the per-site limits and the private-address checks. What a
  failed take-over leaves is the capture's doing and is not undone. When the page that comes back is already held by a book of the
  crawl's, by its final address or its bytes, the general fetcher's sighting and the Liquipedia fetcher's `duplicate` answer both turn
  the owner's empty book into a `duplicate`, with the asked address moved to the crawl's book, so the owner's own later `kb capture`
  of that address finds the crawl's book. An agent's request can thus change the state of an owner's empty book. This is accepted: the
  book held nothing, and the other book holds the page.
- **The live trial in C sends one request to the site the owner picks.** It runs only on the owner's word.
- Engine edits void the crawl's approval until the owner runs `crawl-approve`.

## Review record

- **Reviewer:** the project's `reviewer` agent (read only), on 2026-12-25: three rounds out of the cap of 3, each ending with blocking
  findings and a revision, then a fourth round on the owner's word to extend by one, which ended with no blocking finding.
- **Round 1, applied (9):** the fetch's gates refuse an owner's book before any capture, so the take-over moved ahead of them; a row
  already on the empty book stopped the request, so it is queued again; arXiv rows were not covered; the second capture would have sent
  a second request and could take a book at a redirect target; a failed take-over left the book weeded and the crawl's; the
  filed-file test read only the current version; an owner's capture running at the same time (accepted as a residual risk); the title
  path; the invariant in the docstrings and the order of event and flag.
- **Round 2, applied (7):** the sweep would give back a book the crawl had just filled; a filed payload under a failed stage; the step's
  ends before any capture left the book taken; the give-back could not restore the book as it was, so only the mark is restored; the
  take-over was open to the OpenAlex copies of DOI and title requests; the re-queue was wider than its tests and its bound was misstated;
  a book with no version is left alone on purpose.
- **Round 3, applied (6):** the held-key gate also refused the owner's book, so arXiv, repository and Liquipedia rows could not be
  filled; the fetch step had no set of arXiv-request rows; the re-queue could end DOI, title and arXiv requests early on rows that
  cannot take the book; the give-back must name the taken book, not the result's; two places in the text contradicted the criteria; an
  agent's request can turn an owner's empty book into a `duplicate` (accepted, named in the Risks).
- **Round 4, applied (4, none blocking):** a passed-over row was linked again through the enqueue's `duplicate` for DOI and title
  requests, so such a copy is skipped; the general fetcher's sighting can also make the owner's empty book a `duplicate`, so the Risks
  name it and nothing is taken when the address and the held key name two different books; a capture error other than a refusal is
  given back by the next sweep, with a test; the wording of the scope, one test and this record.
- **Rejected:** none.
- **Left for the owner:** the approval. The round-4 edits have had no further look.

## Deferred work

None yet.

## Result

### Increment A

- **What was done:** in `engine/kb/crawlworks.py`:
  - `holds_file` reads every version for an `original` payload folder or a `fetched` stage that is `done` or `skipped`. It takes a book
    that cannot be read as holding one.
  - `is_empty` is an active book that holds none. The rule is kept to active books, so the crawl's own weeded failed captures still say
    what they said before.
  - `_Lookup.book_of` and `book_at_arxiv_page` pass over an empty book, and `_titles` takes no book that holds no file. `_of_book`
    answers "the fetch failed" for an active book that holds no file.
  - `_Lookup.held` takes a `takes` test. For a request by address every row it finds may take the book over; for a request by arXiv id
    only the `arxiv:` row may. A row on an empty book that may take it over and was rejected as `already held` is queued again by one
    guarded update and linked. Any other row on an empty book is passed over, and `_Lookup.queue` skips a `duplicate` copy on such a row.
- **Tests:** in `engine/tests/test_crawlworks.py`:
  - `Case.book` gives an active book a version whose fetch is done. A weeded one, which stands for a failed capture, gets none.
  - The new class `EmptyBooks` holds 18 tests. The first 13 were run against the old `crawlworks.py` before the change: 10 failed, and
    the 3 that passed check behaviour that does not change.
- **Verification as run:** `KB_CONFIG_DIR=<an empty config folder> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_crawlworks engine.tests.test_agentworks`,
  from the root of the worktree at `68ae513` plus this change: "Ran 268 tests in 2.702s / OK".
- **Not done:** a test of a second open request linked to the same re-queued row. The add refuses a second open request for one work,
  across projects and across the arXiv-id and arXiv-DOI forms, so the case does not arise. The code links each request on its own.
- **Review:** the project's `reviewer` agent, one round out of 3, no blocking finding. Applied:
  - `holds_file` now reads the root file first, so a book that cannot be read is not taken as empty (a test was added);
  - the empty-book rule is kept to active books, so a rejected copy on a weeded failed capture still ends a request as "rejected earlier"
    (a test was added);
  - the fixture now leaves weeded books without a filed version;
  - the row in another status now has its request's ending checked;
  - tests were added for the re-queued `arxiv:` row, the arXiv DOI form, and a kept row on a book that holds no file.

  Noted, no change: the re-queue does not apply the queue's limits or the block check. The fetch checks the blacklist and the lists on
  every hop, and the plan bounds it by the request limits.

### Increment B

- **What was done:**
  - `engine/kb/store.py`: `holds_filed_file`, `take_empty` and `give_back`. Each of the last two changes only the root file's
    `auto_filed`. `take_empty` refuses a book that holds a filed file in any version, and a book that is the crawl's already.
    `give_back` refuses a book that no `crawl_took_empty` event marks as taken.
  - `engine/kb/crawlworks.py`: `holds_file` reads through `Store.holds_filed_file`. `arxiv_paper` names the paper of a request by
    arXiv id or by a DOI of arXiv's. `fetch_rows` returns a fourth set, `papers`, from the same single read of the store of requests.
  - `engine/kb/crawlfetch.py`:
    - `takeable` says which books may be taken over;
    - `_Run.takers` holds `by_address` with `papers`;
    - for a taker row, the url gate and the held-key gate let a takeable book through;
    - just before the capture, the book is checked again and taken: the event, then the mark. When two books are named and one is the
      owner's, the row is refused as `already held`;
    - `give_back` returns the taken book, and only that book, on a refusal and on every end of `_filed` other than kept;
    - `_sweep` gives back every book in the new `Scan.taken` (`engine/kb/crawlbooks.py`), in any state, unless it is active and filled
      (`_filled`: an `original` payload or a `done` stage, not `skipped`). It never weeds one.
  - The docstrings of `crawlbooks.py`, `crawlfetch.py` and `_sweep` were brought up to date.
  - Spec lines were written in `docs/specs/fetchers.md` ("Requests by address": the owner's decision, the book with no file in it, and
    the take-over) and in `docs/specs/population.md`.
- **Tests:**
  - `engine/tests/test_crawlfetch.py`: the classes `TakeOver`, `TakeOverBeforeTheCapture`, `TakeOverPapers` and
    `TakeOverRepositories`. Their inherited base tests are set to `None`, so each runs once, in its base.
  - `engine/tests/test_store.py`: `TakingAnEmptyBook`.
  - `engine/tests/test_crawlworks.py`: the two unpackings of `fetch_rows` now take four values. This file is not in B's list of affected
    areas.
  - The first 21 new tests were run against A's code: 16 failed, and the 5 that passed check behaviour that does not change. The three
    tests added after the review were run against B's code from before the review fix: the two sweep tests failed, and the repository
    duplicate test passed, since that path already worked.
- **Verification as run:** `KB_CONFIG_DIR=<an empty config folder> engine/.venv/bin/python -B -W error::ResourceWarning -m unittest engine.tests.test_crawlworks engine.tests.test_crawlfetch engine.tests.test_store engine.tests.test_agentworks engine.tests.test_capture_url engine.tests.test_fetchers`,
  from the root of the worktree at `5d7f258` plus this change, after the last edit (the `_sweep` docstring): "Ran 726 tests in 18.580s / OK". `wb run code-work check`: "check found
  no problems".
- **Not run:** `engine.tests.test_crawlbooks`, although `crawlbooks.py` changed (`Scan.taken`). What could break there is a reader of
  `scan_crawl_books`. The reviewer read every caller: each reads only `entries`, `orphans` or `unreadable`, and which books are orphans
  is unchanged.
- **Where the plan's text and the code differ:**
  - Step 4 places the give-back in `drop`. It is in `_filed`, before `drop` is called, so `drop` no longer weeds the book. The effect is
    the same.
  - These tests that step 1 names were not written: an unusable address, Liquipedia's missing contact, repositories off, and a held key
    that cannot be made. The take-over comes after every one of those ends, so they cannot take a book. The tests that were written
    cover the end with no fetcher and a held key that names another book of the owner's.
  - The Liquipedia and arXiv fills use fake captures. The real ones were read, not run; C's live run shows them.
- **Checked live, counting only:** the crawl's canonical form and the owner's capture form are the same for all five of the owner's
  empty books.
- **Review:** the project's `reviewer` agent, two rounds out of 3.
  - Round 1 had one blocking finding. A stop between the two writes of a give-back left the book weeded and marked as the crawl's.
    Fixed with `Scan.taken` and the new `_sweep`.
  - Also applied in round 1:
    - a taken book that a capture made a `duplicate` is now given back;
    - the spec's two-books rule now says what the code does;
    - a test was added for the repository duplicate.
  - Round 2 had no blocking finding. Applied: the `_sweep` docstring.
  - Left open, as a question for C: whether a real address is filed under a different form from the one the step looks it up by.

### Increment C

- **First address, picked by the owner on the agent's recommendation:** the NRCS PDF of the owner's empty book ending `NR9ST7`.
  One request by address was added on 2026-12-26 at 00:46 UTC, under the project `knowledge-base`.
- **What the run `20261226T005005Z-b05d6f` did:**
  - the request step queued a row for it (source `request`), so the step looked past the empty book and found the address in
    the form the book is filed under;
  - the fetch step took the book over (`crawl_took_empty`). The site answered HTTP 403, and the step gave the book back one
    second later (`crawl_gave_back`);
  - the book is active, `auto_filed` false, and still has only `v1`. No book of the crawl's was made: the row names no book;
  - the row is queued again for a retry after 24 hours, and the request waits on the site.
- **Not shown by this address:** a fill. The site refuses the fetch, as it most likely did the owner's own capture, and the crawl
  does not try to get around a refusal.
- **Second address, on the owner's word:** the MIT OpenCourseWare lecture-notes page of the owner's empty book ending `XDNT21`.
  One request by address was added on 2026-12-26 at 01:55 UTC, under the project `knowledge-base`.
- **What the run `20261226T015944Z-8973d6` did:**
  - the request step queued a row for it (candidate 7053, source `request`);
  - the book's events, in order: `found` (the owner's, 2026-11-15), `crawl_took_empty` at 02:00:12, `filed` and `crawl_found` at
    02:00:56, then `crawl_rejected` at 02:01:01;
  - the page was filed into the owner's book, in its one version `v1`, with `fetched`, `scanned` and `converted` done. No second
    book was made: the row names the owner's book;
  - the crawl's judgement then rejected the page as "the page is a menu or a list of links", and weeded the book. The book is now
    `auto_filed` true and `weeded`, as the plan's risks say a filled book may be;
  - the request ended at 02:05:25 UTC as "the file could not be used".
- **Not reached:** the outcome's card. The take-over, the fill into the same book and the crawl's ownership afterwards were seen
  live. A card was not, because the page this address points at is an index of links that the judgement rejects.
- **Closed on the owner's word** with the card not reached. C changed no code, so A's and B's recorded verification stands.

### The plan as a whole

A and B were copied to main as `0f34e4b` and `a326a8a`, and the owner ran `crawl-approve` after them. Every way a request can
take an empty book of the owner's was seen in tests, and in two live runs: a refused fetch handed the book back, and a filled
one passed to the crawl. Not seen live: a card from such a book, a Liquipedia or arXiv fill, and the sweep after a stop.
