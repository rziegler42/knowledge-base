# Fix small faults of the crawl in one approval

Status: Completed
Created: 2026-12-22
Candidate: none (corrections that follow from reviews and findings of earlier crawl plans, each small; and the GitHub key the owner asked on 2026-12-22 to be used when present, which those plans left for the owner)
Specs: population.md, crawl-topics.md

## Goal

Reviews and findings of the crawl plans of November and December left small faults in the crawl's engine: work done twice, a
fault that stops more than it should, a count that is wrong, a row that never ends, a comment that says what is no longer true.
Each is too small for a plan of its own, and every edit of `engine/kb` voids the crawl approval, so they are gathered here and
approved once. The owner also asked, on 2026-12-22, that the crawl use a GitHub key when the owner has saved one: optional in the
design, used if available.

When this plan is done, the crawl does each of the things listed under Scope, and the owner has approved the crawl once, after the
last increment.

## Scope

**Refill and discovery** (Increment A):

1. A search counts against the day's cap of new-topic searches by the definition of `crawl-topics.md` ("a query that was asked of
   at least one source"), also when no source answered it; a query asked of no source (every source off, or the GitHub day cap
   reached) still does not count (`discover.py`, where the counter is bumped only when the number of answered searches grew).
2. A cursor file that cannot be read is still put aside, as `crawl-topics.md` says, but a topic keeps at most one aside file, the
   newest, so no aside file piles up per run (`topiccursor.py`). The check preview gives `advance` the queries it made, as `fill`
   does, so the order it previews is the one a refill takes (`discover._check_order`).
3. When the store of agent topics goes away between the refill's look at it and its read, the refill goes on with no agent topics
   and says so in its log line, instead of failing (`agenttopics.for_refill`, `crawlrefill.py`).
4. The unused `quota` and `day_quota` of `crawltopics.py`, unused since the refill orders topics by cursor, are removed with their
   tests, and `crawl-topics.md` stops citing them.
5. After the query model's first failure in a refill, the refill asks it for no further search queries in that refill and uses what
   it has without them, as `_settle` already does after a failure (`discover.fill`, `crawlqueries.py`).
6. A test-question reply with no readable line is remembered for the topic until the end of the day, so the topic costs one call of
   the query model a day, not one a run (`crawlqueries.make_questions`). This replaces the rule that nothing is cached so that a
   later refill asks again; `crawl-topics.md` ("Serving a request") is reworded to say a later day asks again. The owner gave the
   word for this change of direction on 2026-12-22.

**The shelf step** (Increment B):

7. The books on the holding shelf are embedded once per run: the second pass reuses the vectors of the first for each book whose
   current version and embedding entry are unchanged, and still embeds a book that is new to the second pass
   (`shelfmake.holding_books` and its callers).
8. (Left out: a pass whose only news is books waiting for their cards keeps its log line, which `crawl-topics.md` names and
   `shelves_today` counts; see "Deferred work".)

**Capture** (Increment C):

9. A text or a PDF captured on a retry, after an earlier fetch failed and made the book a web page, gets the kind of what came
   (`capture_url.py`).
10. The lookup of an earlier GitHub repository book also tries the lower-case key with a trailing slash (`capture_repo.py`).
11. The GitHub owner pattern accepts an older owner name that ends in a hyphen or holds two hyphens in a row, in the search and
    the archive hook alike (`capture_repo.py`, used by `srcgithub.search`).
12. A repository's conversion is marked truncated when documentation past the caps was left out by the scan (the repository
    extractor and what the scan passes it). Deferred, by the owner's word of 2026-12-22: both files are pinned tools, whose change
    stops the scan of every format until the owner approves them again; it is under "Deferred work".

**Paper requests** (Increment D):

13. The waiting reason of a paper request counts the books the crawl filed for it, not the distinct books of its candidates
    (`agentworks._whereabouts`).
14. When the store of paper requests cannot be read, the judge does not weed a book on the grounds that no request holds it: it
    leaves the book for the next run (`crawlworks.rows`, `crawljudge.py`). The other callers of `crawlworks.rows`
    (`crawlcards.py`, `crawlfetch.py`) keep their behaviour, checked by their tests.
15. A queue row made for a paper request that was removed, and that no open request links to, is ended as rejected with a fixed
    reason that says the request was removed, so it no longer counts against the queue's caps. The rows to end are found by the
    removed requests the store names (`removed_ids`); when the store cannot be read, no row is ended (`crawlworks.py`).
16. A request by arXiv id also finds a book filed under the paper's `/html/` address or a versioned address (`webaddr.py`,
    `crawlworks.book_of`).
17. A new request for a DOI that holds an email address, `@`, or `://` is refused when it is added, with a reason. The rule is in
    the check of a new request only, not in the check of stored rows, so a stored row that holds such a DOI does not make the
    store unreadable (`agentworks.py`, the add path; `_valid` is unchanged).

**Status, report, words and tests** (Increment E):

18. `crawl-status` compares the fingerprint of the code with the one the approval stored, as `crawlapprove.load_approved` does, and
    says the approval no longer covers the code when they differ (`crawlstatus.py`).
19. The crawl report says when PDF files are off (`crawlreport.py`).
20. Four comments that no longer hold are reworded: the top comment of `weave.py` (the three walked weaves of other fields are
    repaired before alike), `problem.py` line 9 (setting aside the books of the problem's field depends on what was asked),
    the first lines of `crawlstate.py` (discovery and the refill write the counters table too) and `agenttopics.finish` (the refill
    stamps a finish at the write; the check stays for a topic fulfilled during a refill).
21. `population.md` names the event a failed capture writes as `capture_failed`, which the code writes, not `crawl_rejected`.
22. The crawl tests that read a file without closing it (`test_crawlguard.py`, `test_crawllists.py`, `test_crawlstatus.py`) close it.

**A GitHub key, used if the owner has one** (Increment F):

23. When the file `github.key` is in the owner's config folder, beside `openalex.key`, the GitHub repository search sends it as
    `Authorization: Bearer <key>`, only to `api.github.com`, through the client's credential header and credential host, with no
    redirect followed, as the LangSearch key is sent. It goes through a wrapper of its own in `crawlrefill.py` that, like the
    LangSearch one, gives the key to the log's secrets, adds it to the keys an address may not hold and refuses an answer that
    repeats it. `srcgithub.py` never sees the key. Every repository search asks for public repositories only (`is:public` among
    `srcgithub.py`'s own qualifiers), so that a token that can read private repositories brings none of their names into the queue
    or the status (the security review of this increment, L1; GitHub's search returns the private repositories a token can read).
24. The file is checked as the other key files are: a regular file of the owner, mode 600, one printable line. Only a file that is
    absent (the name does not exist) means keyless, as today; a link, a dangling link or a file that fails the check turns the GitHub
    source off for the day with a reason, as a refused OpenAlex or LangSearch key does, and the run goes on. A `401` from GitHub turns
    the source off for the day with a reason that names the key; it does not fall back to keyless searches.
25. Saving or removing the key file needs no new approval: the owner's act of saving it is the choice (the owner's word of
    2026-12-22). So the approval states the rule instead: the preview says, whenever GitHub search is on, that it uses `github.key`
    from the owner's config folder when the file is there. `crawl-status` says whether a key file is present, by whether the name
    exists, never reading it, and the run's log line says when a GitHub search was made with a key. The gap between GitHub searches
    stays the plan's `gap_github_s`. The approval and status modules still read no secret file.

## Non-goals

- GitHub code search, which needs a key but is a source of its own, and any other use of the key than the repository search.
- Anything that needs the owner's decision first: holding pages with a meta refresh, a fallback user agent for PDFs, a second
  project following a paper request, reopening a work rejected earlier, retrying requests the same day after an outage, a page cap
  for long PDFs, books past the 500 limit of the holding step.
- A change to any value of the crawl plan file, or to what the crawl fetches, from where or how often, beyond the key of Increment F.
- Faults that the review of this plan could not confirm in the code, or whose fix reaches further than one small change; see
  "Deferred work".

## Assumptions and constraints

- The faults were read in the code on 2026-12-22 by the triage of the todo list and the review of this plan. Each fix of a fault
  starts with a test that shows it. A fault that the test cannot show any more is left alone and recorded in the Result.
- Every edit of `engine/kb` voids the crawl approval. The increments are built in one git worktree, in order, each committed there
  after its own verification and review. The main tree is not touched until all six are done. Then, in one sitting:
  1. check with `git diff --stat <worktree base> main -- <the plan's paths>` that main has not changed any of those paths since the
     worktree was made; if it has, stop and tell the owner;
  2. wait until `crawl-status` shows no run in progress (the lock not held), so that no run imports old and new modules together;
  3. for each increment in order, write each of its files into the main tree as it stands in that increment's worktree commit
     (`git show <commit>:<path>`), and commit them through the commit helper in the main tree with the increment's `Plan:` trailer.
     These main-tree commits are the increments' evidence. The commit helper refuses to act in a worktree.
  From the first file written until the owner runs `crawl-approve`, the crawl's runs refuse. Nothing here makes or removes the stop
  file or restarts the loop. The owner is told before the sitting.
- The tests are run from the root of the tree being tested, the worktree or the main tree, with the main tree's pinned environment,
  as `engine/README.md` documents: `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -W error::ResourceWarning -m
  unittest engine.tests.<module> ...`. Below, that interpreter and its options are written `PY`.
- Two changes of a spec's direction have the owner's word, given on 2026-12-22 before this plan's approval: the GitHub key used when
  its file is there (items 23 to 25, `population.md`), and the test-question reply remembered for the day (item 6,
  `crawl-topics.md`). Item 4 only stops citing removed code, and item 21 corrects `population.md` to what the code does.

## Completion criteria

1. Each scope item that changes behaviour (all but 4, 8, 20, 21 and 22) has a test that failed before its change and passes after, or
   the Result says why it was left. Items 4, 20, 21 and 22 are checked by reading the diff and by the tests still passing.
2. The tests of every module touched pass, and the crawl tests pass under `-W error::ResourceWarning`.
3. The six increments are committed in the main tree, and the owner has run `crawl-approve` once after them.
4. With `github.key` present, the GitHub search carries it to `api.github.com` alone; with it absent the search is keyless; tests
   show both, and show the key in no other request, address, log line or output.

## Increments

### Increment A — Refill and discovery

**Outcome:** scope items 1 to 6.
**Dependencies:** none.
**Affected areas:** `engine/kb/discover.py`, `topiccursor.py`, `crawlrefill.py`, `agenttopics.py`, `crawltopics.py`,
`crawlqueries.py`; `docs/specs/crawl-topics.md`; their tests.
**Steps:**
1. For each of items 1, 2, 3, 5 and 6, write the test that shows the fault, with fake sources, a fake model and a fake clock, and see
   it fail. Make the least change that passes it.
2. Remove `quota`, `day_quota` and their tests after checking nothing calls them (item 4).
3. Reword `crawl-topics.md` where it cites `quota` and where it says nothing is cached.
**Verification:** from the root of the worktree, `PY engine.tests.test_discover engine.tests.test_topiccursor
engine.tests.test_crawlrefill engine.tests.test_crawltopics engine.tests.test_crawlqueries engine.tests.test_agenttopics`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-small-faults-of-the-crawl-in-one-approval#A`.

### Increment B — The shelf step

**Outcome:** scope item 7.
**Dependencies:** none.
**Affected areas:** `engine/kb/shelfmake.py`, `crawlshelves.py`; their tests.
**Steps:**
1. A test with a counting fake embedder that two passes of one run embed each unchanged holding book once and a book new to the
   second pass once. See it fail.
2. Keep the first pass's vectors for the second, keyed by book, current version and embedding entry.
**Verification:** from the root of the worktree, `PY engine.tests.test_shelfmake engine.tests.test_shelfmake_inputs
engine.tests.test_crawlshelves engine.tests.test_crawlsteps`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-small-faults-of-the-crawl-in-one-approval#B`.

### Increment C — Capture

**Outcome:** scope items 9 to 11 (item 12 is deferred).
**Dependencies:** none.
**Affected areas:** `engine/kb/capture_url.py`, `capture_repo.py`, `store.py` (`set_metadata` takes the kind); their tests and
`test_srcgithub.py`.
**Steps:**
1. For each item, a test with a fake server or a fake archive that shows the fault; see it fail. The owner-name test uses names
   GitHub kept from before its current rule.
2. The least change that passes it.
**Verification:** from the root of the worktree, `PY engine.tests.test_capture_url engine.tests.test_capture_repo
engine.tests.test_srcgithub engine.tests.test_crawlfetch engine.tests.test_convert`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-small-faults-of-the-crawl-in-one-approval#C`.

### Increment D — Paper requests

**Outcome:** scope items 13 to 17.
**Dependencies:** none.
**Affected areas:** `engine/kb/agentworks.py`, `crawlworks.py`, `crawljudge.py`, `webaddr.py`; their tests, and the tests of the
other callers of `crawlworks.rows`.
**Steps:**
1. For each item, a test that shows the fault; see it fail. Item 14 has a test that an unreadable store weeds nothing; item 15 has
   tests that a live request's row is not ended and that an unreadable store ends nothing; item 17 has a test that ordinary DOIs,
   including ones with `<`, `;` or `()`, are still taken, and that a stored row holding `@` leaves the store readable.
2. The least change that passes it. The reason of item 15 is a fixed sentence, added beside the other reasons a request row can end
   with.
**Verification:** from the root of the worktree, `PY engine.tests.test_agentworks engine.tests.test_crawlworks
engine.tests.test_crawljudge engine.tests.test_webaddr engine.tests.test_crawlcards engine.tests.test_crawlfetch`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-small-faults-of-the-crawl-in-one-approval#D`.

### Increment E — Status, report, words and tests

**Outcome:** scope items 18 to 22.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlstatus.py`, `crawlreport.py`, `weave.py`, `problem.py`, `crawlstate.py`, `agenttopics.py`;
`docs/specs/population.md`; `engine/tests/test_crawlguard.py`, `test_crawllists.py`, `test_crawlstatus.py`, `test_crawlreport.py`.
**Steps:**
1. Tests that the status says the approval no longer covers the code when the fingerprint differs, and that the report says PDFs are
   off; see them fail. Make them pass.
2. Reword the four comments and the spec line; close the files the tests leave open.
**Verification:** from the root of the worktree, `PY engine.tests.test_crawlstatus engine.tests.test_crawlreport
engine.tests.test_crawlguard engine.tests.test_crawllists engine.tests.test_crawlstate engine.tests.test_agenttopics`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-small-faults-of-the-crawl-in-one-approval#E`.

### Increment F — A GitHub key, used if the owner has one

**Outcome:** scope items 23 to 25.
**Dependencies:** E, which also changes `crawlstatus.py`.
**Affected areas:** `engine/kb/crawlrefill.py` (reading the key file, the GitHub wrapper and policy), `crawlapprove.py` (the preview's
sentence on the key), `crawlstatus.py` (whether a key file is present), `srcgithub.py` (the `is:public` qualifier), `discover.py` only
if the source's day-off reason needs a new text; `engine/README.md` and `docs/specs/population.md`, whose plan example (the
comments of `github` and `gap_github_s`) and "Discovery" passage say GitHub search uses no key and give the keyless rate; their tests,
and the refill steps of `test_crawlchain.py`, which pass a key path in the test's own folder.
**Steps:**
1. Tests first, with a fake client that records every request and a made-up key: with a key file, each search request to
   `api.github.com` carries the header and no other request does (a page of `github.com`, an archive of `codeload.github.com`, a
   redirect); with no file, no request carries it; a link, a dangling link, a file of the wrong mode or of two lines turns the
   source off for the day with a reason; a `401` turns it off for the day with a reason that names the key; the key appears in no
   log line, status, preview or refusal; an answer that repeats it is not used; the status reports presence without opening the file;
   the log line of a keyed search says so. See them fail.
2. Read the key as the LangSearch key is read; give the GitHub source its own wrapper and policy with the credential header and host.
3. Add the preview's sentence, the status's presence and the log line's mark; update the README and the spec's three places, so
   that each says the search is keyless unless the key file is there, and that the rate given is GitHub's limit without a key.
   A search of the spec and the README for "no key" and "without a key" near GitHub finds no claim left that holds only keyless.
**Verification:** from the root of the worktree, `PY engine.tests.test_crawlrefill engine.tests.test_discover
engine.tests.test_webclient engine.tests.test_crawlstatus engine.tests.test_crawlapprove engine.tests.test_srcgithub`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-small-faults-of-the-crawl-in-one-approval#F`.

## Verification for the plan as a whole

Each increment's verification stands for its own modules. After the last main-tree commit, the whole engine suite runs once from
the repository root (`PY` with `discover -s engine/tests -t .`), because the increments together touch `discover.py`,
`crawlrefill.py`, `crawlstatus.py` and `agenttopics.py` from more than one side, and a test of one increment could miss what
another changed in the same module. Then `wb run code-work check`, and `git diff --stat` of the six main-tree commits, which must
show only the paths the increments name.

## Risks and sensitive actions

- The crawl approval is void from the first file written to the main tree until the owner runs `crawl-approve`; the crawl's runs
  refuse in between. The files are written in one sitting, when no run is in progress, and the owner is told before it.
- Items 14 and 15 change what the judge weeds and which queue rows end. A wrong change there could weed a requested book or end a
  live row; each has tests of the cases it must leave alone.
- Increment F sends a credential of the owner's over the network, and with it GitHub's searches carry the owner's account where
  they carried none. It is the one place in the plan where a mistake leaks a secret. The key file is never read by an agent,
  printed or copied; the tests use a made-up key.
- Untrusted input reaches items 9 to 12 (fetched answers and archives) and 16 and 17 (an agent's request).
- **The security review was asked about before the build, once per surface**, and the owner said yes on 2026-12-22: the credential
  path of Increment F, and the untrusted-input changes of Increments C and D, are reviewed with the installed `security-review`
  module (its skill and its `security-reviewer` agent), each after the increment it covers is built and before the copy to the main
  tree. Its findings are judged as a review's are and recorded in the Result.

## Review record

Before approval, at the owner's request: the `reviewer` agent, then codex through the review engine.

- **Reviewer agent (model not reported), round 1 of 3, 1 exchange of 6: blocking findings, all addressed in this revision.**
  - Applied, blocking: the test commands now run from the tree's root with the main tree's interpreter (F1); the owner chose
    that a change of the GitHub key file needs no new approval, and the preview states the rule, the status shows presence and the
    log marks a keyed search (F2); the DOI rule is in the check of a new
    request only (F3); `crawl-topics.md` is named and its three passages are handled: the cursor file stays put aside with one aside
    file kept, `quota` is no longer cited, the caching rule is reworded (F4).
  - Applied, not blocking: the key's handling is spelled out (absent versus bad file, off for the day, its own wrapper, a `401`)
    (F6); the callers of `crawlworks.rows` and the removed-request rule (F8); the copy is made from each increment's commit, after a
    check that main has not moved, when no run is in progress, and the preview is not relied on for a file list (F9); the item on the
    search cap uses the spec's definition, and the preview item names the real difference (F10); test modules added (F11);
    completion criterion 1 exempts the items that remove or reword (F12).
  - Taken out of scope, to "Deferred work": the named reason of a failed arXiv capture, which needs new fixed reasons and the helper's
    copy of them (F5); refusing a text by its declared length, which needs a cap per type in the shared client (F7); the pacer's
    turn and the count of linked rows, which the review could not find as described (F10).

- **Codex (gpt-5.6-terra) through the review engine, round 1 of 3: changes needed, three findings.**
  - Applied: Increment F names every passage of `population.md` that says GitHub search is keyless (R1-F1); the security review is
    asked about before the build, once per surface (R1-F3).
  - Rejected: making the whole-suite run a checkpoint of its own (R1-F2). The plan names that run and its specific risk, so the
    owner's approval of the plan covers it; the project rule asks for a word only before a run wider than the plan names.
- **Codex, round 2 of 3: changes needed, one finding (R2-F1)**, that two spec changes are changes of direction and need the owner's
  word before approval: the GitHub key (given by the owner on 2026-12-22) and the remembered test-question reply (item 6). Applied:
  the owner gave the word for item 6 on 2026-12-22, and the plan's assumptions record both words.
- **Codex (gpt-6.1-sol), round 3 of 3: changes needed, one finding (R3-F1)**, that item 8 drops a log line that `crawl-topics.md`
  names. Applied by taking item 8 out of scope, to "Deferred work", since changing that rule is a change of direction and no round
  was left to check a spec edit. The review is at its bound; nothing is pending.

## Deferred work

- Drop the shelf log line of a pass whose only news is books waiting for their cards: a change of `crawl-topics.md` ("the log has
  one line, step `shelf`, for each pass that ... has something to say") and of what `shelves_today` counts, which needs the
  owner's word.
- Name the cause of a failed arXiv capture in the topic's book list: new fixed reasons in `crawlfetch.classify` and its reasons, and
  the helper's copy of that list with its test.
- Refuse a text before its body by its declared length: a cap per type of answer in `webclient.py`.
- The pacer's turn for an arXiv host after a request of discovery, and the count of rows a paper request linked: neither was found
  as first described; each needs its path found before a fix.
- Scope item 12, the mark of a repository's conversion truncated by the scan's caps: a change of the pinned tools `kb-scan` and
  `kb-repo-docs` (`scan_tool.py`, `extract_repo.py`), with the owner's approval of them again in `approved_tools`, in a plan of its
  own.

## Result

Approved on 2026-12-22 at the `ask` level (region dc9249dd0df7e6eb46b1c04e14711a3d0683081c7902a492a9295a9756d4fd4b). Built in the
worktree of the branch `crawl-fixes`, made from 5f95c1f.

### Increment A — built and reviewed in the worktree, not yet in the main tree

- Item 1: a new-topic search counts when it was asked of at least one source, answered or not, and not when the queue's
  `queued_total` ended it (`discover.fill`). Tests: a source that refuses for the refill only, a source off for the day, a search
  ended by the total.
- Item 2: only the newest cursor file put aside is kept; an older one is removed, a link itself, a folder never; a listing that fails
  leaves the older ones and fails nothing (`topiccursor._drop_older_asides`). The check preview goes round the queries made
  (`discover._check_order` takes `made`).
- Item 3: a store of agent topics that goes away while it is read is a reason, and the seed refills (`agenttopics._open_read`).
- Item 4: `quota`, `day_quota`, `_share` and their constants and imports are removed with their 17 tests; `crawl-topics.md` no longer
  cites them.
- Item 5: the query model is not asked again in a refill after a call that failed (`discover._once_down`).
- Item 6: a test-question reply with no readable line is remembered for the UTC day under a key of its own
  (`crawlqueries.make_questions`, `day=`; `crawlrefill._settle` passes it); a model that is down is not remembered.
- `crawl-topics.md`: the cursor bullet, the test-questions bullet and the two `quota` citations.
- Verification, from the worktree root: `PY engine.tests.test_discover engine.tests.test_topiccursor engine.tests.test_crawlrefill
  engine.tests.test_crawltopics engine.tests.test_crawlqueries engine.tests.test_agenttopics`: 707 tests, OK, after the review's
  fixes. Each new test was seen to fail before its change. Some "Exception ignored ... unclosed database" lines print to stderr;
  their count per module is the same on the unchanged main tree (3, 0, 1, 2, 0, 4).
- Review: the `reviewer` agent, round 1 of 3, 1 exchange of 6, blocking findings.
  - Applied: a search ended by `queued_total` no longer counts against the cap (F1, blocking), with a test that failed before; a
    listing that fails after the rename no longer turns a put-aside into a failure (F4), with a test; the two older aside tests check
    again that the file was put aside at that subtest (F5).
  - Noted: the hand-off named two spec bullets as changed that were not (F2); the code matched the spec, and the bullets needed no
    change once F1 was applied.
  - Rejected: that item 6 is tested only inside `make_questions` (F3); `test_a_reply_with_no_readable_line_is_asked_once_a_day` in
    `test_crawlrefill.py` goes through the refill and fails without the change in `_settle`.
  - Left as is: the measure of the topics is given the model unwrapped, so after a failure in discovery it may ask once more (F6);
    item 5 is scoped to the refill, and `_settle` stops after its own first failure.
  - Deferred, before this work: the upgrade path of `agenttopics._open_read` can meet a store that vanished, or make one (F7).
  - Security, named by the review and the plan's choice: a writer of the index root can have the crawl remove the older file put
    aside by planting another bad one; it adds no reach that writer lacks.
- Committed in the worktree as 3f38978.

### Increment B — built and reviewed in the worktree, not yet in the main tree

- Item 7: `shelfmake.holding_books` takes `known`, a dictionary the run's context keeps (`crawlshelves.gather`, `ctx.holding_vectors`),
  keyed by the book, its current version and the embedding entry's name and settings (`_vector_key`); a book found there is not read
  or embedded again, a book new to the later pass is, and a vector goes in only after its batch was embedded and checked.
- Verification, from the worktree root: `PY engine.tests.test_shelfmake engine.tests.test_shelfmake_inputs
  engine.tests.test_crawlshelves engine.tests.test_crawlsteps`: 234 tests, OK, no unclosed-database line. The new tests failed before
  the change (the parameter did not exist).
- Review: the `reviewer` agent, round 1 of 3, 1 exchange of 6, no blocking findings.
  - Applied: the docstring gives the shape of `known` (F2); the stale-key test seeds values of the real shape, adds a changed entry
    setting under the same name, and checks the row is not the seeded one (F3).
  - Left as is, and said in the docstring: a reused row does not read the text again, so a title or conversion changed within one
    run under the same version is seen at the next run (F1); nothing in the crawl makes such a change, as the review traced.
  - The review named no security exposure.
- Committed in the worktree as 513e1de.

### Increment C — built and reviewed in the worktree, not yet in the main tree

- Item 9: a capture that files a PDF or a text into a book a failed fetch left as a `web page` sets the book's kind to `paper` or
  `text` once the file is filed (`capture_url.py`); a book of any other kind is not changed. `store.set_metadata` now takes `kind`
  (`engine/kb/store.py`, a path the increment's affected areas did not name: the capture has no other way to set the kind).
- Item 10: a book at the lower-case root of a repository with a trailing slash is found before a request is made (`capture_repo.py`).
- Item 11: an owner name with a hyphen at the end or two in a row is a root, in the hop checks and in the GitHub search alike
  (`capture_repo._OWNER`); a hyphen first is still refused.
- Item 12 was not built. The plan names its files, the repository extractor and the scan, but not the approval they need: both are
  pinned tools (`kb-repo-docs` pins `extract_repo.py` and `scan_tool.py`; `kb-scan` pins `scan_tool.py` for every format), so a
  change stops the scan of every format until the owner approves the tools again. Whether to build it with that approval, or drop
  it, is the owner's decision.
- Verification, from the worktree root: `PY engine.tests.test_capture_url engine.tests.test_capture_repo engine.tests.test_srcgithub
  engine.tests.test_crawlfetch engine.tests.test_convert`: 543 tests, OK. One `Exception ignored on calling weakref callback` line is
  printed, as it is on the main tree. `test_convert` needs `engine/.venv`, so the worktree holds an untracked link to the main
  tree's, which no commit names.
- Review: the `reviewer` agent, round 1 of 3, 1 exchange of 6, no blocking findings.
  - Applied: a test of the text half of item 9 (F3); tests of the older owner names through the hop checks and the search (F4); the
    kind is set after the file is filed, with a test that a failed filing leaves it a `web page` (F5).
  - Recorded here: the reason item 12 was left (F1) and the path `store.py` (F2).
  - Left as is: the spec's sentence on the root's spellings covers the trailing slash loosely, and the fetch's pre-check reads only
    the key without the slash; the capture then finds the book and makes no request (F6).
  - The review named no security exposure; the owner's security review of C is still to run.
- Committed in the worktree as 518c5c7.

### Increment D — built and reviewed in the worktree, not yet in the main tree

- Item 13: the waiting reason counts the books the crawl filed with `crawlbooks.filed_count`, once a listing, and only with a library;
  with none, or one that cannot be read, that reason is not given (`agentworks._whereabouts`).
- Item 14: `crawlworks.request_rows` also gives the rows linked to a request when the store of requests cannot be read; the judge
  leaves such a book for the next run with the outcome `later`, records nothing and charges no try. `crawlworks.rows` keeps its
  result for `crawlcards.py` and `crawlfetch.py`.
- Item 15: `crawlworks.end_removed`, at the start of each pass, ends as rejected with `REMOVED_ROW` each queued row made for a removed
  request that no open request links to, in one guarded statement in `crawlworks.py` (the increment does not name `crawlstate.py`);
  an unreadable store ends nothing.
- Item 16: `webaddr.arxiv_paper` reads the paper of an `/abs/`, `/pdf/` or `/html/` page with any version, and `book_of` finds an
  active book filed under any of them, by a range read of the identity index. `identity_key` is unchanged, so the fetch still takes
  an `/html/` row as a page.
- Item 17: a new DOI that holds `@` or `://` is refused in `add`; `check` and `_valid` are unchanged.
- Verification, from the worktree root: `PY engine.tests.test_agentworks engine.tests.test_crawlworks engine.tests.test_crawljudge
  engine.tests.test_webaddr engine.tests.test_crawlcards engine.tests.test_crawlfetch`: 696 tests, OK, with the one weakref line the
  main tree prints too. Each new test was seen to fail without its change.
- Review: the `reviewer` agent, round 1 of 3, 1 exchange of 6, no blocking findings.
  - Applied: only an active book under a page address answers a request, with a test that a weeded one leaves the paper to be
    queued (F1); the module docstring names `end_removed` and its statement (F2); the judge's docstring names `later` (F4); the unused
    `plan` argument of `end_removed` is gone (F3).
  - Left: the rows `end_removed` ends get no log line of their own (F3), and the specs do not yet name the DOI rule, the page
    addresses or the ending of a removed request's row (F5); neither is untrue, and D names no spec. The library scan of item 13 and
    the identity read of item 16 cost a read of the library or the index once a listing or a lookup (F6, F7). `crawlrefill.py` and
    `crawlsteps.py` call the changed code and are unchanged; by reading they handle it (F8).
  - The `crawlstate` docstring's claim that it alone changes a row's state is now untrue; Increment E rewords its first lines and
    says so.
  - The review named no security exposure.
- Committed in the worktree as f6d059a.

### Increment E — built and reviewed in the worktree, not yet in the main tree

- Item 18: `crawl-status` reads the approval as a run reads it (`crawlapprove.load_approved`, with the settings the store was opened
  with) and gives `plan.code`, `{"covered", "reason"}`; when the code or the model settings changed, a note says the approval no
  longer covers them. It writes nothing; it reads and hashes `engine/kb` as a run does.
- Item 19: the report says when the approved plan's `pdf_max_mb` is 0 (`crawlreport.PDFS_OFF`).
- Item 20: the four comments reworded. The first lines of `crawlstate.py` also say that `crawlworks.end_removed` (Increment D)
  ends a queued row in a statement of its own, and name the counters it writes.
- Item 21: `population.md` names `capture_failed` as the event of a failed capture.
- Item 22: `test_crawlguard.py`, `test_crawllists.py` and `test_crawlstatus.py` close what they read and write.
- Verification, from the worktree root, with `KB_CONFIG_DIR` set to an empty folder: `PY engine.tests.test_crawlstatus
  engine.tests.test_crawlreport engine.tests.test_crawlguard engine.tests.test_crawllists engine.tests.test_crawlstate
  engine.tests.test_agenttopics`: 954 tests, OK (951 on the main tree). The unclosed-file notes went from 28 on the main tree to 4,
  all of them SQLite connections to `candidates.sqlite` and `agent-topics.sqlite`, which item 22 (files read) does not cover. The
  new tests did not pass before the change.
- Review: the `reviewer` agent, rounds 2 of 3, 2 exchanges of 6.
  - Round 1, blocking and applied: item 22 was only partly done in `test_crawlguard.py` (F1).
  - Applied: the `crawlstate.py` wording (F7).
  - Left as is: an approval that cannot be trusted gives `covered` none and no note, its reason in `plan.code` (F3); the PDF note
    speaks only of the approved plan, not of PDFs turned off for one run by a tool's memory (F6); the spec's status section does not
    name the two new notes (F9), and E names `population.md` for item 21 only.
  - Round 2: no findings.
  - The review named no security exposure: `plan.code` holds only fixed reasons.
- Committed in the worktree as 673fbab.

### Increment F — built and reviewed in the worktree, not yet in the main tree

- Items 23 and 24: `crawlrefill._github_key` reads `github.key` from the config folder by the key checks (`urlhaus.read_key`); only
  a name that does not exist means keyless. With the key, GitHub's search has a policy with the credential header and host
  `api.github.com`, no redirect, and a `get` of its own that sends only to `https://api.github.com/search/repositories`, gives the key
  to the log's secrets and to the keys an address may not hold, refuses an answer that repeats it, and turns a 401 into a refusal
  naming the key with no keyless search after it. A file that cannot be used turns the source off for the day with a fixed reason.
- Item 25: the preview states the rule whenever GitHub search is on; `crawl-status` gives `github_key`, from `lstat` of the name and
  never the text; the log counts the requests sent with the key. The README and the spec's three places say the search is keyless
  unless the file is there, and that the gap is GitHub's limit without a key.
- Tests: every refill step that can turn GitHub on passes a key path in the test's own folder (`test_crawlrefill.Case.step`, and the
  three refill steps of `test_crawlchain.py`, a test file the increment does not name), and `test_crawlapprove.Case`, which the
  status's wiring tests use, sets `KB_CONFIG_DIR` to a folder of its own, so no test reaches the owner's config folder.
- Verification, from the worktree root, with `KB_CONFIG_DIR` set to an empty folder: `PY engine.tests.test_crawlrefill
  engine.tests.test_discover engine.tests.test_webclient engine.tests.test_crawlstatus engine.tests.test_crawlapprove
  engine.tests.test_srcgithub`: 1039 tests, OK (1018 on the main tree), 13 unclosed-file notes against 15, none new. Also, because
  its file changed, `PY engine.tests.test_crawlchain`: 60 tests, OK. And `test_crawlstatus` and `test_crawlapprove` with
  `KB_CONFIG_DIR` unset and `HOME` an empty folder: 459 tests, OK, the folder left empty. The keyed tests errored with the change
  to `crawlrefill.py` set aside.
- Review: the `reviewer` agent, round 1 of 3, 1 exchange of 6, no blocking findings.
  - Applied: the status's wiring tests no longer `lstat` the owner's folder (F1); the check that the status holds no key runs in
    the folder that holds the made-up one (F2); the log counts every request sent with the key, with a reworded line (F3); the
    spec's bullet on the form of a stored key names the GitHub key (F4); the status's words say the search is turned off only when
    it is on (F6); and the key's `get` takes the repository search path only, as the review noted it took any path of the host.
  - Left: no test fetches an archive with a key file present; archive fetches use `crawlfetch`'s own policy, which never holds the
    key (F5).
  - Security: the key goes to `api.github.com`'s repository search with each search, which the design accepts.

### Security review of Increments C and D (the owner's word of 2026-12-22)

- The `security-reviewer` agent, on a copy of f6d059a, with probes and fakes and no network: no Critical, High or Medium finding.
- Tested and sound: the owner's own book is never re-kinded by a crawl capture, by its address or a redirect onto it; the identity
  range query binds every value and each hit is checked again by `webaddr.arxiv_paper`, so no prefix, wildcard or quote reaches
  another paper; the wider owner pattern keeps every hop on the same owner and repository and runs in linear time; `end_removed`
  ends only a queued row of a removed request that no open request links, and nothing when the store cannot be read; 4,000 random
  requests never made the store unreadable, so an agent cannot keep books unjudged.
- Low, left for the owner: the DOI rule refuses `@` and `://` only, so a DOI can still carry other short text, which OpenAlex alone
  receives, fully encoded (1); `store.set_metadata` takes any text as a kind, though its one caller passes fixed values (2); a failed
  `/html/` capture left active by a stop could answer a request until the sweep weeds it, as the exact address lookups already
  could (3).

### Security review of Increment F (the owner's word of 2026-12-22)

- The `security-reviewer` agent, on a copy of cd7233b, with fakes, a made-up key, sockets disabled and no read of the config folder:
  no Critical, High or Medium finding.
- Tested and sound: every form of the key file the checks should refuse is refused with a fixed reason; the key goes only to
  `https://api.github.com/search/repositories`, and the client refuses look-alike hosts, other ports, user info and redirects; a 401,
  a 403 or a redirect turns the source off with no keyless request after it; the key reaches no log line, queued address, status,
  preview or prompt; with `HOME` faked and `KB_CONFIG_DIR` unset, no test reached a key path outside its own temporary folder.
- Low, for the owner before the copy: with a token that can read private repositories, GitHub's search may return them, and their
  names would then be queued and shown in the status; the qualifier `is:public` in `srcgithub`'s query would keep them out, a file
  this plan does not name (L1).
- Low, left for the owner: the key checks accept a hard link, so another user who can write the config folder could have another
  key of the owner's sent to GitHub; a check of the folder's owner and mode, and of the link count, would close it (L2).
- The fix of L1, by the owner's word of 2026-12-22 and the plan approved again with it: every repository search asks for
  `is:public` (`srcgithub._address`), named in the module's docstring, the preview, the README and the spec. GitHub's documentation
  ("Searching for repositories", docs.github.com, read 2026-12-22) says an authenticated search returns the private repositories the
  caller can access and that `is:public` keeps to public ones. Verification as for F: 1040 tests, OK, 13 notes as before;
  `test_crawlchain` 60, OK; `test_srcgithub` failed before the change (7 tests) and passes after. Review: the `reviewer` agent,
  round 2 of 3, exchange 2 of 6, no blocking findings: a model's query cannot remove or override the qualifier, as `words_of` keeps
  only letters and digits and drops `is`; the preview now says public (R2-1); `discover-check` shows the words only, as before
  (R2-2).
- Item 12 is deferred by the owner's word of 2026-12-22, and is under "Deferred work".

### The copy into the main tree (2026-12-22)

- `git diff --stat 5f95c1f main` over the 45 paths of the six worktree commits: empty, so main had changed none of them.
  `crawl-status` showed a run in progress; the copy waited until it showed `"running": false` (10:01).
- Each increment's files were written from its worktree commit, F's from 00a23c8 (with the fix of L1), and committed through the
  commit helper with the increment's trailer: A 78c4db0, B 3fa7780, C df1b55e, D 9f16127, E d4b0c95, F 3466143. No file was added or
  deleted. After F, `git diff 00a23c8 HEAD` is empty, and `git diff --stat 5f95c1f HEAD` shows 45 files, the plan's paths only.
- The whole suite, from the root of the main tree, `PY` with `discover -s engine/tests -t .` and `KB_CONFIG_DIR` an empty folder:
  Ran 8943 tests, OK (skipped=181). Its 107 notes of an ignored exception are unclosed resources reported at garbage collection,
  in places outside the plan (`test_urlhaus.py`, `textutil.py`, `test_crawllog.py`, the regular expression parser); the count on
  main before the plan was not measured. `wb run code-work check`: no problems.
- Left: the owner runs `crawl-approve` once (completion criterion 3); until then the crawl's runs refuse.
- The owner ran `crawl-approve` on 2026-12-22 and it succeeded; `crawl-status` then said the approval covers the code
  (`"covered": true`). Every completion criterion is met; the plan is completed.
- The first search with the key (2026-12-22, run `20261222T191326Z-91e55b`, after two agent topics of the knowledge-base project
  were added so that the run searched at once): the log says "github: requests sent with the key in github.key: 2"; GitHub gave
  3 and 8 rows and 2 below the size bound; no line refuses the key or turns the source off; the day's `github_queries` went from 12
  to 14. No string shaped as a GitHub token is in the day's log, the reports or `crawl-status`.
