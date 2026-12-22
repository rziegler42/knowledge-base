# Fix the crawl faults the traces found, in one approval

Status: Completed
Created: 2026-12-22
Candidate: none (corrections that follow from the traces, reviews and security reviews of 2026-12-22, each small, gathered so the crawl is approved once)
Specs: population.md, crawl-topics.md

## Goal

The traces of 2026-12-22 found that the crawl sends arXiv words that lose a query's subject, files every paper from OpenAlex search
with no title, fails a project's whole request news when one topic's books cannot be counted, and still points to the old address of
the phishing list. The security review of the GitHub key found that a hard-linked key file is accepted, and the review of the documents
plan found that a card can cite an address that `card-show --agent` withholds. Every edit of `engine/kb` voids the crawl approval, so
these are built in one worktree and approved once. When the plan is done, the crawl does each of the things under Scope, and the owner
has run `crawl-approve` once, after the last increment.

## Scope

**arXiv words** (Increments A and B):

1. A measurement first, with no change of code: the 39 queries the query model wrote for the 13 agent topics of the cribbage project
   (the crawl's query cache), sent to arXiv under three rules of which words to keep: R0, the first three content words (today); R1,
   the first two and the last content word; R2, two requests, the first three and the last three content words. For each rule, the
   share of the returned papers whose abstract is at least 0.5 close to the query's topic or one of its test questions, by the
   `card-embed` model the judge uses, and how many queries return nothing. Each request asks for the crawl's number of results. A
   paper is counted once per query, by its arXiv identifier without version, so a paper both R2 requests return counts once; a paper
   with no abstract in arXiv's answer is counted as not close and stays in the denominator. For each rule and query the result
   records the papers returned, those counted close and whether it was empty, and the share per rule is the close papers over the
   papers returned, over all queries. The owner chooses the rule from the result.
2. `srcarxiv` keeps the words by the rule the owner chose, with its tests, and `population.md` says the rule and cites the
   measurement. R0 and R1 change only the words of one request. R2, two requests a page, changes what a page and its cursor mean and
   where requests are counted, so choosing R2, like choosing any other rule, needs a new approval of the plan first.

**A title for a paper from OpenAlex search** (Increment C):

3. The queue keeps the title a source gave (`candidates.title`, the queue's format 2). OpenAlex asks for each work's `display_name`
   (`srcopenalex.SELECT` gains the field, for search and wander) and a row carries it cleaned and cut as a book title is
   (`textutil.title`, 300 characters), or no title when that leaves it empty; other sources carry none. The 72 untitled active papers
   all came from OpenAlex search and wander rows (their `found_from` is a topic or an OpenAlex work, none a `copy:` row). The rows
   that `crawlcopies` and `crawlworks` make carry no title in this plan (see "Deferred work").
4. The title is used for a paper only. When the capture files a book of kind `paper` from a row with a title, and the book has none,
   it sets the row's title (`store.set_metadata`), on the first try and on a retry that reuses the book a failed try made. A web page
   or a text gets no title from the row, so its conversion's title is taken as today (`convert._take_title`, which never replaces a
   title the book has). A row with no title files the book as today.
5. Format 2 and the readers: the crawl's writer (`crawlqueue.connect`) migrates a format-1 file to format 2 in one transaction, with
   `ALTER TABLE candidates ADD COLUMN title TEXT`, and the stored table text then equals the format-2 schema text that `_check_shape`
   compares. The read-only readers (`crawlstatus.open_queue`, and through it `crawl-status`, `crawl-topic books`, request news and the
   walled-site and requested-work reads) accept format 1 and format 2, so they keep working between the copy and the first run after
   `crawl-approve`. An engine from before this plan refuses a format-2 file, and so cannot run on the queue once it is migrated.

**Request news** (Increment D):

6. When one topic's books cannot be counted because the crawl queue cannot be read, or the topic was removed during the read, that
   topic's `books` count is the string `unavailable`, and the rest of the reply is kept (`requestnews._count_books`, and the default
   count of `requestnews.py` keeps its keys); only a busy queue sets `busy`, as today. The count's keys do not change, so a helper
   from before this plan still accepts every reply that has no unavailable count, and refuses one that has, as it refuses the whole
   reply today. The helper accepts `unavailable` as a value of `books` (`_counts_ok`), the package's version rises, and the owner's
   `wb upgrade` in each project that uses the helper brings it there.

**The key files** (Increment E):

7. `urlhaus.read_key` refuses a key file with more than one link (`st_nlink`), or in a folder not owned by the user who runs the
   crawl, with a fixed reason. It reads every key the crawl reads: the URLhaus, OpenAlex, LangSearch and GitHub keys. Each caller
   handles the refusal as it handles a refused key today; for GitHub that turns the source off for the day. A key file that is
   missing is handled as today. (`config.load` already refuses a config folder that the group or others can write, before any key is
   read, so the mode is not checked again.)

**A card's citation and two docstrings** (Increment F):

8. When a version records a final address that the card does not keep (it holds a user name or is not a web address), the card keeps
   no address asked either, so its citation says "no source address recorded", as `card-show --agent` already withholds the address
   asked (`kb/__main__.py`, the agent's view). No stored card is in that case (counted on 2026-12-22: none of the 3,897 versions with
   a final address has one the card drops); cards made later follow the rule.
9. The docstring of `catalog.citation_of` says that a card cites an arXiv paper by its identifier and has no fallback to
   `origin.url`, and the docstrings of `agenttopics` for renewing a topic and for listing topics name `fulfilled` among the finished
   states, as `engine/README.md` says.

**The phishing list** (Increment G):

10. The default address of the phishing list is `https://phish.co.za/latest/phishing-domains-ACTIVE.txt`, in place of the
    `raw.githubusercontent.com` address that has answered 404 since 2026-12-22 (`weblists.DEFAULTS`). `population.md`'s plan example
    shows it, and its provenance comment is replaced by the new one. If the owner's crawl plan file sets `phishing_domains_url` itself,
    the owner changes that line before `crawl-approve`; the agent does not read the file.

## Non-goals

- The words sent to GitHub's search, which follow the same first-three rule (`github_query_words`); see "Deferred work".
- The test questions of an agent topic and the topic floor (the owner's decision first), the shelf threshold, and any value of the
  crawl plan file other than the phishing address.
- A title from a PDF itself or from a lookup after capture (the owner chose the title from discovery on 2026-12-22), a title for the
  83 books already filed with none, and a title on the rows of `crawlcopies` and `crawlworks`.
- The three Low findings of the security review of Increments C and D of the crawl fixes plan (the owner's decision first).

## Assumptions and constraints

- Each fault was read in the code at commit 64b0414 on 2026-12-22: `srcarxiv.search` (`MAX_TERMS`), `capture_url.py` (every book
  created with an empty title), `crawlqueue.py` (`FORMAT = 1`, a strict check of the tables), `requestnews._count_books`,
  `urlhaus.read_key`, `card.py` (the source addresses kept), `weblists.DEFAULTS`. The new phishing address answered a HEAD request
  with 200, `text/plain`, 11,049,364 bytes on 2026-12-22. Increment G first confirms, from the list project's own pages, that it is
  the list's published address, and records the source URL, the retrieval date and the content hash; if it cannot, G stops for the
  owner.
- The edits of `population.md` and `crawl-topics.md` record what the built code does (the queue's format and columns, the arXiv rule,
  the unavailable count, the list address); none changes the direction those specs set. The owner's approval of this plan is the
  owner's word on them.
- A's measurement sends at most 160 requests to arXiv (39 queries, four requests each), paced as the crawl paces them (3 seconds
  apart), with the crawl's generic client name, and the papers' abstracts to the `card-embed` model on `ned`, on the owner's network
  over plain HTTP. `wb run ask-ollama check` runs first.
- As in the plan `2026-12-22-fix-small-faults-of-the-crawl-in-one-approval`, the increments B to G are built in one git worktree, in
  order, each committed there after its verification and review, and each then has one main-tree commit, which is its evidence. The
  main tree is not touched until all are done. Then, in one sitting: check with `git diff --stat <worktree base> main -- <the plan's
  paths>` that main has not changed them; wait until `crawl-status` shows no run in progress; write each increment's files from its
  worktree commit and commit them through the commit helper with its trailer. From the first file written until the owner runs
  `crawl-approve`, the crawl's runs refuse. The owner is told before the sitting.
- A's measurement is evidence in `population.md`, its one commit; it changes no engine file, so it is committed in the main tree
  before the worktree is made.
- Tests run from the root of the tree being tested with the pinned environment and `KB_CONFIG_DIR` set to an empty folder:
  `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -W error::ResourceWarning -m unittest engine.tests.<module> ...`,
  written `PY` below.

## Completion criteria

1. A's measurement is recorded with its provenance, and the owner chose a rule.
2. Each scope item that changes behaviour has a test that failed before its change and passes after, or the Result says why not.
3. The tests of every module touched pass under `-W error::ResourceWarning`, and the whole suite passes once after the copy.
4. The increments are committed in the main tree, and the owner has run `crawl-approve` once after them.

## Increments

### Increment A — Measure which words to send arXiv

**Outcome:** scope item 1.
**Dependencies:** none.
**Affected areas:** `docs/specs/population.md` (an evidence note); a script in the session's scratch folder, not tracked.
**Steps:**
1. Run `wb run ask-ollama check`.
2. Read the cribbage topics' queries from the query cache and their test questions from the topic store, read only.
3. For each rule, send the queries to arXiv as `srcarxiv` would, paced, and embed each returned abstract and the topic and its
   questions with the `card-embed` model; count per rule the share at 0.5 or more and the empty answers.
4. Write the result into `population.md` as evidence with its provenance line, and stop for the owner to choose the rule.
**Verification:** the counts read back from the script's output; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#A`.

### Increment B — The arXiv words by the chosen rule

**Outcome:** scope item 2.
**Dependencies:** A, and the owner's choice of R0 or R1 (any other choice stops for a new approval).
**Affected areas:** `engine/kb/srcarxiv.py`, `engine/tests/test_srcarxiv.py`; `docs/specs/population.md`.
**Steps:**
1. For R1, tests first, on the queries of A: the words sent; see them fail. For R0, no code changes, and the Result says so.
2. Change the word choice.
**Verification:** from the root of the worktree, `PY engine.tests.test_srcarxiv engine.tests.test_discover engine.tests.test_crawlrefill`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#B`.

### Increment C — A title from OpenAlex search

**Outcome:** scope items 3, 4 and 5.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlqueue.py` (format 2, the migration, readers of both formats, `enqueue`), `srcopenalex.py`
(`SELECT`, the row's title), `crawlfetch.py` and `capture_url.py` (the title passed to the capture and set on a paper),
`crawlstatus.py` (`open_queue`); their tests and fixtures; `docs/specs/population.md` (the queue's format, columns and shape, the
OpenAlex fields asked for), `docs/specs/crawl-topics.md` (the queue's shape).
**Steps:**
1. Tests first: a format-1 file is migrated once by the writer, keeps every row, and then has the same table text as a new format-2
   file; a read-only reader opens a format-1 file and a format-2 file; an OpenAlex row keeps a cleaned, cut title and leaves out an
   empty one; a PDF captured from such a row is filed with it, on the first try and on a retry; a web page from such a row takes its
   conversion's title; a row with no title files as today. See them fail.
2. The least change that passes them.
**Verification:** from the root of the worktree, `PY engine.tests.test_crawlqueue engine.tests.test_srcopenalex
engine.tests.test_crawlfetch engine.tests.test_capture_url engine.tests.test_crawlstatus engine.tests.test_agenttopics
engine.tests.test_agentworks engine.tests.test_crawlcopies engine.tests.test_crawlworks engine.tests.test_discover
engine.tests.test_crawlchain`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#C`.

### Increment D — Request news keeps the rest of the reply

**Outcome:** scope item 6.
**Dependencies:** none.
**Affected areas:** `engine/kb/requestnews.py`; `package/kb/helper/kb` (`_counts_ok`), `package/kb/module.json` (the version);
their tests; `engine/README.md` and `docs/specs/crawl-topics.md` (request news).
**Steps:**
1. Tests first: an unreadable queue, and a topic removed during the read, each give that topic `books` `unavailable` and keep the
   others; a busy queue still gives `busy`; the helper accepts `unavailable` as `books` and refuses any other string. See them fail.
2. The least change that passes them; raise the package's version.
**Verification:** from the root of the worktree, `PY engine.tests.test_requestnews engine.tests.test_agenttopics engine.tests.test_package`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#D`.

### Increment E — The key files' links and folder

**Outcome:** scope item 7.
**Dependencies:** none.
**Affected areas:** `engine/kb/urlhaus.py`, and `crawlrefill.py` and `crawllists.py` only if a caller must name the new reason; their
tests; `docs/specs/population.md` (the key file's checks).
**Steps:**
1. Tests first, with made-up keys in a temporary folder: a hard-linked key file is refused; a folder of another owner is refused,
   shown with a stand-in for the folder's owner, since a test cannot make such a folder; a good file is still read; for GitHub the
   refusal turns the source off for the day. See them fail.
2. The least change that passes them.
**Verification:** from the root of the worktree, `PY engine.tests.test_urlhaus engine.tests.test_crawllists engine.tests.test_crawlrefill
engine.tests.test_crawlstatus engine.tests.test_crawlapprove`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#E`.

### Increment F — A card's citation and two docstrings

**Outcome:** scope items 8 and 9.
**Dependencies:** none.
**Affected areas:** `engine/kb/card.py`, `catalog.py` (docstring), `agenttopics.py` (docstrings); their tests.
**Steps:**
1. Test first: a version whose final address has a user name and whose address asked is clean makes a card with neither address, and
   its citation says "no source address recorded". See it fail.
2. The change, and the two docstrings.
**Verification:** from the root of the worktree, `PY engine.tests.test_card engine.tests.test_cardmake engine.tests.test_catalog
engine.tests.test_agenttopics`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#F`.

### Increment G — The phishing list's address

**Outcome:** scope item 10.
**Dependencies:** none.
**Affected areas:** `engine/kb/weblists.py` (`DEFAULTS`); `engine/tests/test_weblists.py`, `engine/tests/test_crawlplan.py` (which
asserts the default); `docs/specs/population.md` (the plan example and its provenance).
**Steps:**
1. Confirm the address from the list project's own pages and record its source URL, retrieval date and content hash; stop if it
   cannot be confirmed.
2. Test first: the default address is the new one and passes the list's address check. See it fail.
3. Change the default, the test of the plan's defaults, the example and its provenance; tell the owner to change the plan file's line
   if it sets one.
**Verification:** from the root of the worktree, `PY engine.tests.test_weblists engine.tests.test_crawlplan engine.tests.test_crawllists
engine.tests.test_crawlstatus`.
**Evidence:** the main-tree commit, with the trailer `Plan: 2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#G`.

## Verification for the plan as a whole

Each increment's verification stands for its modules. After the last main-tree commit the whole engine suite runs once from the
root (`PY` with `discover -s engine/tests -t .`), because B, C and E touch discovery and the refill from more than one side. Then
`wb run code-work check`, and `git diff --stat` of the main-tree commits, which must show only the paths the increments name. After
`crawl-approve`, the first run's log shows the phishing list updated and no refusal, and `crawl-status` reads the migrated queue.

## Risks and sensitive actions

- The crawl approval is void from the first file written to the main tree until the owner runs `crawl-approve`; the files are
  written in one sitting, when no run is in progress, and the owner is told before it.
- C changes the queue's format. A wrong migration could lose rows; the test keeps every row and the migration is one transaction.
  Once the first run after `crawl-approve` migrates the file, an engine from before this plan refuses the queue and stops every run,
  so reverting C needs a migration back; the plan makes none.
- C puts text chosen by a third party (a work's `display_name` in OpenAlex) into a book's title, from where it reaches the card, the
  citation and the replies the helper gives other projects' agents. `textutil.title` and `crawlqueue._clean` drop hidden characters
  and imitations of the untrusted-text markers, not instructions in plain words; web pages' own titles already take the same path.
  E changes how the owner's key files are checked: a key file of the owner's with more than one link, or a config folder the owner
  does not own, is refused at the first run after approval, so the owner checks them before `crawl-approve`. **A security review of
  C and E**, each after it is built and before the copy, is the owner's decision; the agent recommends both.
- D changes the package's helper: other projects get it only when the owner runs `wb upgrade` there; until then a reply with an
  unavailable count is refused there, as such a reply is today.
- G's host answered 503 on 2026-11-16; an old copy of the list never stops the crawl, only a required list with no copy does.
- A sends queries to arXiv and abstracts to `ned`; nothing of the owner's goes out.

## Review record

**Round 1, the `reviewer` agent (read only), before approval.** Fourteen findings, five blocking; each was checked in the code
before it was applied.

- Applied:
  - F1 (blocking): the conversion's title cannot win once the capture sets one, since `convert._take_title` never replaces a title.
    The row's title is now used for a paper only.
  - F2 (blocking): `crawlcopies` and `crawlworks` also make OpenAlex rows. The queue shows the 72 untitled papers all came from
    search and wander rows, so those two are now a non-goal and deferred.
  - F3 (blocking): the read-only readers refuse a format they do not know, and only the writer can migrate. The readers now accept
    both formats, and reverting C is now named as a risk.
  - F4: `srcopenalex.SELECT` gains `display_name`.
  - F5: an empty title is left out; the retry, the table text after migration, and five more test modules are now in C.
  - F6 (blocking): a new count key would make an older helper refuse every news reply. `unavailable` is now a value of `books`.
  - F7: `crawl-topics.md` is added to D.
  - F8: the URLhaus key and `test_crawllists` are added to E, and the owner checks the key files before approval.
  - F9: `config.load` checks the folder's mode, not its owner. E now checks the owner in `read_key`, for every key.
  - F10 (blocking): `test_crawlplan` asserts the old default. It is added to G, with the provenance comment and the 503 risk.
  - F11: choosing R2 now needs a new approval.
  - F12: the cap is now 160 requests, for the 39 queries.
  - F13: the plan now says its spec edits record what is built, and that approval is the owner's word on them.
- Not changed: F14. Each increment has a worktree commit and a main-tree commit, the process the completed crawl fixes plan used;
  the evidence lines name the main-tree commit.

**Codex, through the review engine (`ask-codex`, model `gpt-5.6-terra`), 2 of 3 rounds, converged.**

- Round 1, one major finding, applied: the measurement did not say how a paper both R2 requests return, or a paper with no
  abstract, is counted. Scope item 1 now counts a paper once per query by its identifier, counts one with no abstract as not close,
  and records the per-query numbers.
- Round 2: no meaningful findings.

Left for the owner: whether to run the security reviews of C and E.

## Deferred work

- The words sent to GitHub's search follow the same first-three rule; measure it as A measures arXiv, once B is in.
- A title for the 83 books already filed with none.
- A title on the rows that `crawlcopies` and `crawlworks` make, which would come from the row they copy or from the requested work.

## Result

**Increment A — done.** The plan was approved on 2026-12-22 (region `2335fb71`, digest `10ba9ded3c5eb5ee6c4052a3120658b0`).

- What was run: `wb run ask-ollama check` (ned reachable, `qwen3-embedding:4b` listed), then a measurement script outside the
  project. It made 156 requests to arXiv for the three rules, plus 2 for `cribbage` alone after the review: 158 of the 160 allowed.
- Result, recorded as an evidence bullet in `population.md` (Discovery):
  - R0: 0.795 of the papers close, 3 queries empty.
  - R1: 0.707 close, 2 empty.
  - R2: 0.800 close, 1 empty, for twice the requests and one refused request.
  - arXiv holds no paper with the word `cribbage`.
- Deviation: the plan names `card-embed`, but the measurement used the judge's own embedding entry (`shelfvectors.entry_for`,
  `place-embed`). The plan's intent is the model the judge uses, and `models.md` says that `card-embed` does not stand in for
  `place-embed`.
- Verification: the totals were read back from the script's output and summed again by the reviewer from the per-query table.
  `wb run code-work check` reported no problems.
- Review: the `reviewer` agent, 1 round of 3. Eight findings, one blocking.
  - Applied:
    - F1 (blocking): the cribbage sentence did not match the table. It now says that every request keeping `cribbage` found
      nothing, and a request for the word alone confirmed it.
    - F2: the conclusion now states its limits.
    - F3: the cost of a refused request is now stated.
    - F5 and F6: the passage now says what the script did not do as the crawl does, and that it embedded the title and abstract.
    - F7: the evidence is now a bullet of its own.
    - F4: the deviation is recorded above.
    - F8: the hashes of the script and of the table are cited.
  - F8, the rest: the per-query table is not kept in the project, which cites it by hash only; the table is shown to the owner
    before the choice.
- The owner chose R0 on 2026-12-22.

**Increment B — done, with no change.** The owner chose R0, the rule `srcarxiv` already keeps. As step 1 says for R0, no code
changes: the adapter and its tests stay as they are, so there is no failing test to write and no main-tree commit. `population.md`
already states the rule, and the evidence bullet of A cites the measurement. B's verification was not run, because nothing it
covers changed.

**Increment C — built and reviewed in the worktree** (`crawl-faults`, worktree commit `8a93ac4` on base `67373e8`; not yet in
the main tree).

- What changed:
  - Queue format 2 (`crawlqueue`): the column `title`. The writer migrates the exact format-1 table in one transaction, and
    `_check_shape` takes `formats`. `crawlstatus.open_queue` reads both formats.
  - `srcopenalex` asks for `display_name` and carries it as a row's `title` (`_title`, 300 characters).
  - `crawlfetch` passes the row's title when PDFs are on, and `capture_url.capture(title=)` sets it on a paper that has none.
  - The specs: `population.md` (the table, the version, format 2, the OpenAlex title, the cursors' sentence) and
    `crawl-topics.md` (the shape sentence).
- Existing tests changed, not only added to:
  - In `test_crawlqueue`, the guard that bans `ALTER` now allows exactly the one migration statement, and the STRICT and
    WITHOUT ROWID variants anchor on the new last column.
  - In `test_crawlstatus`, the bad version is 3, plus a case of version 1 on the format-2 table.
- Verification: the new tests were seen to fail first. Then C's verification line, as written, ran 1,532 tests, OK; after the
  review fixes, `test_crawlqueue` ran 76, OK.
- Review: the `reviewer` agent, 1 round, no blocking findings.
  - Applied:
    - F3: the `connect` docstring now names the migration.
    - F6: the spec now says that the first writer to open the queue migrates it, which can be one of the owner's commands as
      well as a run.
  - Not changed:
    - F1: a capture stopped between filing the payload and setting the title is resumed as `held` with no title, the same gap
      the kind already has. Rare; deferred.
    - F2: the fetch-step test shows only that a web page does not take the row's title. The conversion's title is shown by
      `convert._take_title`'s own rule, not by a test of this increment.
    - F4: the table texts are equal once white space is ignored, which is how `_check_shape` compares them.
    - F5 (security): a paper's OpenAlex title now also feeds the judge's embedding (`crawljudge.embedded_text`), so a misleading
      name can move a PDF's score. This is for the security review of C.

**Increment D — built and reviewed in the worktree** (worktree commit `d0855c3`).

- What changed:
  - `requestnews._count_books` gives `books` the mark `unavailable` for the two refusals of `agenttopics.books` that are about
    one topic ("the crawl queue cannot be read", "there is no agent topic of that name"). Busy still sets `busy`; any other
    refusal fails the reply.
  - The helper's `_counts_ok` accepts that one text as `books`, and the package's version is 0.1.13.
  - The README and `crawl-topics.md` say it.
- Verification: the new tests were seen to fail first. Then D's verification line ran 526 tests, OK.
  - `test_package` was run with `KB_WORKBENCH_CHECKOUT` set to the workbench checkout. Without it the helper's 182 tests skip,
    and the run says OK all the same.
- Review: the `reviewer` agent, 1 round, no blocking findings.
  - Applied:
    - F3: the README now says a topic removed *before* the reply is read is never listed.
    - F4: the spec sentence is wrapped.
  - Not changed:
    - F1: a locked read of the queue's rows, as opposed to its shape check, also becomes `unavailable` rather than `busy`.
      This falls under "cannot be read", which is the plan's wording.
    - F2: the two engine tests mock `agenttopics.books` with its exact refusal texts, so a change of wording there would not be
      seen. Recorded as a gap.
    - F5: the helper accepts `unavailable` beside `busy`, `at_least` or `not_read` set to true, a combination the engine never
      gives. The old check had no rule across fields either.
    - F7: the skills do not tell an agent that `books` can be `unavailable`; they name neither `busy` nor `not_read`.
      Outside D's paths.

**Increment E — built and reviewed in the worktree** (worktree commit `fb017cc`).

- What changed:
  - `urlhaus.read_key` refuses a key file whose link count is not 1 ("the key file has more than one link"), and one whose folder
    is not owned by the current user. Both checks come after the mode check and before the file is read.
  - The callers needed no change: the URLhaus, OpenAlex, LangSearch and GitHub keys all refuse through `UrlhausError` as before.
  - `population.md` names the checks in the GitHub bullet and in test item 14.
- Verification: the two `read_key` tests were seen to fail first. Then E's verification line ran 758 tests, OK.
  - Deviation: the GitHub test was written after the change, so it was not seen to fail.
- Review: the `reviewer` agent, 1 round, no blocking findings.
  - Applied:
    - F8: test item 14 of `population.md` now names the new checks.
  - Not changed:
    - F1: the folder is checked by path after the file is opened, so the two lookups could name different folders. This needs
      someone who can write a folder above the key's; a race-free form, opening the folder and the file through it, is for the
      security review of E.
    - F2: a configured folder path holding `..` after a link would have its folder checked by its text, not by where the link
      points. Only the owner sets that path.
    - F3, F4, F5 and F7 found no defect. F8's other line is a `[proposed]` bullet and is left as it was.

**Increment F — built and reviewed in the worktree** (worktree commit `b6d9a9b`).

- What changed:
  - `card.mechanical`: when the version records a final address the card does not keep, the card drops the address asked too, so
    its citation says "no source address recorded".
  - The docstrings of `catalog.citation_of` and of `agenttopics.renew` and `for_refill` now say what the code does. `citation_of`
    covers the arXiv identifier and label, no `origin.url` fallback, and the dropped address. The two `agenttopics` docstrings
    name `fulfilled`.
- Existing tests changed:
  - `test_catalog`: the odd-cases test now expects "no source address recorded" where it expected the address asked.
  - `test_cardmake`: the owner's `card-show` of such a card now shows no `address_asked` either. This follows from scope item 8,
    since the card no longer holds it; the plan does not say so in words.
- Verification: the new card tests were seen to fail first. Then F's verification line ran 598 tests, OK; after the review fix,
  `test_catalog` ran 103, OK.
- Review: the `reviewer` agent, 1 round, no blocking findings.
  - Applied:
    - F3: the `citation_of` docstring now says what a read adds for an arXiv paper, and names the label.
  - Not changed:
    - F1: an empty final address would drop the address asked from a card, while a read would cite the address asked. No writer
      records an empty final address.
    - F2: the README's citation passage (`engine/README.md`, "The citation line") does not name the new difference. Nothing it
      says is false, and the README is outside F's paths.
    - F4 is recorded above.

**Increment G — built and reviewed in the worktree** (worktree commit `516c76c`).

- Step 1, the confirmation:
  - The list project's README (`https://raw.githubusercontent.com/Phishing-Database/Phishing.Database/master/README.md`, retrieved
    2026-12-22, sha256 `d062ea6cc0d20b1fcf40fd1abda6c985653a062e57047ba7346f57c0f2b440d6`) gives
    `https://phish.co.za/latest/phishing-domains-ACTIVE.txt` as the download of the active domains.
  - A HEAD request that day answered 200, `text/plain`, 11,049,366 bytes. The 11,049,364 in the plan's text is an earlier request
    the same day; the list changes. The old address answered 404.
- What changed: `weblists.DEFAULTS`, the two tests of the default, and `population.md`'s example, with its provenance replaced.
- Deviation: a test in `test_crawllists`, which is in G's verification line but not among its affected areas, put the old
  default's host on the owner's blacklist. It now takes the host from the default address, so it follows any later change too
  (review F3).
- Verification: the two default tests were seen to fail first. Then G's verification line ran 590 tests, OK, both before and after
  the review fix.
- Review: the `reviewer` agent, 1 round, no blocking findings.
  - Applied:
    - F1: the byte counts are explained above.
    - F3: the test change described above.
  - Not changed:
    - F2: the kept copy is stored by list name, so the first copy from the new host is compared with the copy taken from the old
      one. If the active list has changed by more than `list_max_change` since then, every refresh is refused and the crawl goes on
      with the old copy. The first run's log after `crawl-approve`, which the plan's check reads, would show it. This was so before
      G as well.
- For the owner: if the crawl plan file sets `phishing_domains_url`, change that line before `crawl-approve`.

**Security reviews of C and E** (the owner said yes on 2026-12-22; the `security-reviewer` agent, on copies of the worktree at
`516c76c`, with an empty config folder, no keys and no network). Neither found anything Critical, High or Medium.

- C:
  - Tested:
    - every code point through the title cleaning and the queue check (no mismatch);
    - hostile names from a fake OpenAlex reply through enqueue, capture and the stored title;
    - crafted format-1 files: triggers, views, indexes, version games, column games, a link, altered table text, a WAL leftover.
      All were refused by the writer and the reader, and the file was left unchanged.
  - Read only: the card, citation, catalog and helper sinks, which clean again; and that a title cannot choose a file or a command.
  - Low 1: a queue row whose title is a BLOB makes the fetch step raise, so the run fails, up to three times per row. Needs a
    writer of the queue file.
  - Low 2: a title from OpenAlex can answer an agent's request by title through `crawlworks._titles`, and its origin is not
    recorded.
  - Informational:
    - a reader racing the migration once reads the queue as bad;
    - look-alike letters still spell the fixed marker words, a known limit of every title;
    - long runs of combining marks survive into stored titles.
  - Not measured: how far a title moves the judge's score.
- E:
  - Tested:
    - a normal setup, including a linked config folder, reads;
    - a second hard link is refused;
    - no refusal holds key text;
    - the `..` and rename cases can point the folder check at another folder. With mocks only, and the file's own checks still
      bind.
  - Low:
    - a hard link made by another user who can pass through the config folder now turns a key's source off. The default folder
      is 700, so this needs a folder opened to others.
    - the folder is checked by path after the open; the race-free form with `dir_fd` works on this system.
    - `read_key` does not check the folder's mode; `config.load` does, at the start of a run.
- The owner's decision (2026-12-22): fix C's Low 1 now, inside C, and list the other findings for later.
- The fix (worktree commit `0076399`, trailer `#C`): `crawlfetch` passes a row's title to the capture only when it is text.
  - A test with a BLOB title was seen to fail first ("the title from discovery must be a text"). Then `test_crawlfetch`,
    `test_capture_url` and `test_crawlqueue` ran 375 tests, OK.
  - A second look (the `reviewer` agent) found no blocking findings. It found that other columns of a row the queue's own
    writer did not make can still fail the step: a BLOB domain on every run, and a BLOB `found_from`, topic, source or address.
    These come from before this plan and are listed for later.

**The copy and the plan as a whole.**

- The copy:
  - A run ended at 21:07:54 UTC, and the copy was made after it, with the lock free.
  - The main tree's paths were unchanged since the base `67373e8`.
  - Six main-tree commits, one per worktree commit and in the same order: `b60841f` (#C), `c210aa2` (#C, the security fix),
    `da87c16` (#D), `c06e9bd` (#E), `328fe66` (#F) and `8f4bf33` (#G).
  - After them, every one of the 31 changed paths was byte-identical to the worktree's, and `git diff --stat 67373e8` outside
    the plans showed only those paths.
- `wb run code-work check`: 152 plans, no problems.
- The whole suite (`PY` with `discover -s engine/tests -t .`, `-B`, `KB_WORKBENCH_CHECKOUT` set) ran 8,975 tests with 1 failure.
  - The failure: `test_crawlrun`'s contract test still expected queue version 1. It is not in C's verification line, which is why
    C's run did not catch it.
  - It now expects 2, and `test_crawlrun` ran 128 tests, OK. The change is to a test only, outside `engine/kb`, so the approval
    stands. The rest of the suite was not run again.
- The owner ran `crawl-approve` (digest `69c57383faf07adf30c10a1a861281f9`). The first run under it, `20261222T212356Z-317bf4`,
  ended `ok`:
  - `list_update` reads "phishing_domains: updated" with 392,789 entries, from the new address, and no step was refused.
  - The queue file reads `user_version` 2 with the `title` column, and all 6,494 rows are kept. `crawl-status` reads it as `ok`.
  - No row has a title yet: the day's fetch limit was reached, and no OpenAlex search has run since the migration.
- Not yet seen: a paper filed under its OpenAlex title. The next day's runs will show it.

**Security review of D, F and G** (the owner asked on 2026-12-22; the `security-reviewer` agent, on a copy of the main tree at
`15f107a`, with an empty config folder, no keys and no network). Nothing Critical, High or Medium; four Low findings, all listed
for later and none fixed here.

- D:
  - Tested: the helper passes only the exact text `unavailable`, a count or null. Every look-alike, other type and appended text
    fails the whole reply.
  - Tested: only the two exact messages become `unavailable`, and a topic removed during the read shows nothing but the asking
    project's own topic.
- F:
  - Tested: new cards and `card-show --agent`.
  - Low F1: a card made before F, with its final address dropped, still puts the address asked into the citations that
    `problem-search` and `theme-walk` give agents. Scope item 8 counted no such stored card on 2026-12-22.
  - `card-search`, which only the owner runs, shows the address asked even when the final address is kept.
- G:
  - Tested: hostile list bodies are refused (empty, too small, garbage, not UTF-8, too many lines, too much change), and the
    pinned hosts stay unblocked.
  - Low G1: after the address change the old copy's validators were sent to the new host, and its 304 was taken as unchanged.
  - Low G2: an accepted list can block its own host and the suffix list's host, which freezes both lists. It can also block
    hosts the sources use (`doi.org`, the GitHub hosts, DuckDuckGo). That is a denial, never an unblock.
  - Low G3, read only: list downloads follow a redirect from https to http.
- Process: the reviewer was refused `git` and then ran read-only `git show` and `git status` from its own scripts before
  stopping. It reports the tree unchanged, by hashes of every file against its copy.
