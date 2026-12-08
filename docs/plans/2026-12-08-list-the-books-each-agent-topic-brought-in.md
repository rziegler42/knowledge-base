# List the books each agent topic brought in

Status: Completed
Created: 2026-12-08
Candidate: none (a read-only report of what an existing feature already brought in, too small to need roadmap direction)
Specs: docs/specs/crawl-topics.md

## Goal

An agent in a project session that asked for a crawl topic can see which books that topic brought into the library, and which it
did not keep, without hunting for them by search. On 2026-12-08 the cribbage project's researcher found the day's new books for its
topics only through word and meaning searches, and could not open one of them that way. When the plan is done, the agent runs
`wb run kb crawl-topic books --topic <text>` and reads, for that topic, each book it brought in (newest first) and the counts of what
is still waiting, failed, or was already in the library.

## Scope

- An engine action `crawl-topic books --topic TEXT [--since YYYY-MM-DD] [--limit N]` that reads, and changes nothing:
  - the crawl queue's rows whose topic is the given agent topic, in any spelling of it, and
  - for each row whose book the crawl made for that row, that book's root file.
- The `kb` helper's `crawl-topic books`, with the same arguments checked, a fixed set of fields passed through and nothing else.
- The package skill `suggest-topics`: read what a topic brought in before adding another or renewing it.
- `docs/specs/crawl-topics.md`, `engine/README.md`, and the helper's usage text and module docstring, saying what the action shows and
  hides.

## Non-goals

- Books on the topic that another topic or the owner brought in. "Loaded" already counts every book in the library, whoever fetched it
  (`crawl-topics.md`, "Serving a request"); finding those is what `search` and `problem-search` are for. A row the crawl rejected as
  `already held` names such a book, so it is counted and never listed (see below).
- Any address. The queue keeps the address that was asked, before any redirect, and that address can hold a token; `card --agent`
  withholds it for that reason (`engine/README.md`, `card-show`). The agent reads a book's source through `card`.
- Rows reached by following citation links (`depth` above 0): they carry no topic, so they are not attributed to one.
- Seed topics. They are the owner's, not an agent's request. A seed topic's text is refused because it is not an agent topic in the store.
- Any number with a fraction, such as a score or a closeness: the helper's reader refuses one, and `crawl-status` shows them to the owner.
- Telling the agent when a new topic is first searched. That is a separate item on the owner's list.
- Any change to what the crawl fetches, keeps or places.

## Assumptions and constraints

- A queue row stores the text of the topic that found it and, once the crawl has made a book for it, that book's `book_id`; this was read
  from `candidates.sqlite` on 2026-12-08: the topic on distributional reinforcement learning had 12 rows kept, 2 rejected and 24 queued,
  each kept row with its book. A `rejected` row may instead carry the id of a book that was already in the library (`crawlstate.finish`;
  `crawlfetch.py`, the reason `already held`, in five places), which may be the owner's.
- When an expired topic is added again in another spelling, the store takes the new spelling (`agenttopics.add`), and discovery stores
  the current spelling on new rows. So rows are matched by the topic's key (`key_of`), not by its exact text, and `--topic` is looked up
  by its key, as `renew` and `remove` do.
- The helper's `crawl-topic list` never shows a topic's project or reason, so that one project does not read another's (the owner's
  choice of 2026-12-04). `books` keeps that: it takes a topic's text, which `list` already shows to every project, and shows no project,
  reason or test question. A removed topic is refused, as `list` shows none of its text. `books` does not read the approved plan, so it
  needs no approval, as `list` does not.
- `read` and `card --agent` refuse a book that is not active. `books` keeps the same line: for a book whose state is not `active`
  (`weeded`, `removed` or `duplicate`, the four states of `store.py`), it shows the state, the row's outcome and its reason, and no title,
  kind or shelf. A weeded book's title came from a page the crawl turned away, sometimes for what its scan found.
- A title, and any reason, are cleaned by the engine (one line, no control or invisible character, a title cut to 300 characters and a
  reason to 200) as `list` does, and the helper prints every reply between its marker lines with the untrusted-data notice.
- The agent reads the helper's reply whole. `problem-search` keeps a reply under 61,000 characters, measured as it will be printed; `books`
  does the same, and cuts the list (keeping the newest) with `left_out`, the number of books not shown, rather than failing.
- The store is read with `upgrade=False`, as `list` reads it, so an old store is not rewritten. The queue is opened with
  `crawlstatus.open_queue`, which reads while the crawl runs and never creates the queue (`crawlqueue.connect` would); it is reused as is.
  A queue that is missing gives no books and zero counts; one that is unreadable or busy is a refusal with a fixed text.
- A `book_id` from the queue is not trusted: a book that cannot be read gives an entry with the state `unreadable` and nothing else, never
  an error text (one could name the bad id or a path of the library).

## Completion criteria

1. `python3 -m kb crawl-topic books --topic TEXT` prints, as JSON, the topic's text and state, and for each row of the topic whose book
   the crawl made for that row: the book id, the outcome (`kept` or `rejected`), the rejection reason, the book's state, the date the
   book was added, and, for an `active` book only, its title, kind and shelf; then whole-number counts of the topic's rows `queued`,
   `fetching`, `failed`, `blocked` and `already_held`, and `left_out`.
2. The list is newest first by the book's `added` date, `--since` keeps books added on or after that UTC date, `--limit` (1 to 200,
   default 50) bounds it, and a reply over 61,000 characters as printed is cut with `left_out`.
3. A text that is not an agent topic in the store, or a removed one, is refused with no rows shown.
4. No address, project, reason of the topic or test question is in the reply, and no title, kind or shelf of a book that is not active.
5. `wb run kb crawl-topic books --topic <text> [--since <date>] [--limit <n>]` passes only the listed fields, takes the counts and
   `left_out` only as whole numbers (a fraction or a true/false value fails the reply), and fails on anything else the engine prints.
6. The skill `suggest-topics` says to read what a topic brought in before adding or renewing one, and that a listed book that has no card
   yet is not ready to read.
7. The spec, the README, and the helper's usage text and docstring say what the action shows and hides.

## Increments

### Increment A — The engine's `crawl-topic books`

**Outcome:** the engine lists the books one agent topic brought in, read-only, within a size bound.
**Dependencies:** none.
**Affected areas:** `engine/kb/agenttopics.py` (the action), `engine/kb/__main__.py` (its options), `engine/tests/test_agenttopics.py`,
`docs/specs/crawl-topics.md` (a bullet under "Who adds a topic, and how"), `engine/README.md` (the store and its commands).
`engine/kb/crawlstatus.py` is reused, not changed.
**Steps:**
1. Write tests first, each seen failing:
   - the rows of one topic with their books, newest first by the book's `added`;
   - rows under an earlier spelling of the topic are found;
   - a kept book that is active shows its title, kind and shelf; a book the crawl rejected and weeded shows only its state, outcome and
     reason; a `removed` and a `duplicate` book the same;
   - an `already held` row naming an active book of the owner is only counted, and that book's title does not appear;
   - a row with no book is only counted; `--since` and `--limit`, and a bad date or limit refused before any read;
   - a topic not in the store and a removed one refused; a seed topic's text refused;
   - a title with a control or invisible character cleaned, and a long title and reason cut;
   - a book id that names no readable book gives `unreadable` and no error text;
   - no float, no address, and no project, reason or question anywhere in the reply;
   - a reply over the bound cut, with `left_out`;
   - a missing queue gives zero counts; a busy one is refused with the fixed text;
   - an old-shape store is not upgraded, and the queue and store database files are unchanged after the call.
2. Add `books(index_root, cfg, topic, since, limit)` beside `listing`: find the topic in the store by its key, read with
   `upgrade=False`; open the queue with `crawlstatus.open_queue`; take the rows whose topic text has the same key; read each listed
   book's root file through the library's reader; build the reply and measure it as printed.
3. Wire `books` into `command` and the `crawl-topic` parser (`--topic`, `--since`, `--limit`).
4. Write the spec bullet and the README paragraph.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_agenttopics engine.tests.test_crawltopics`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-08-list-the-books-each-agent-topic-brought-in#A`.

### Increment B — The helper's `crawl-topic books` and the skill

**Outcome:** a project agent can run `wb run kb crawl-topic books`, and the skill tells it when to.
**Dependencies:** A.
**Affected areas:** `package/kb/helper/kb` (the action, its shape function, the usage text and the module docstring),
`engine/tests/test_package.py`, `package/kb/harness/neutral/skills/suggest-topics/SKILL.md`, `engine/README.md` (the helper paragraph).
**Steps:**
1. Write tests first, each seen failing, with the fake engine the package tests use:
   - the arguments passed as one argument each (`--topic=TEXT`), a topic text checked as `renew` checks it, and a bad `--since` or
     `--limit` refused before the engine starts;
   - the reply reduced to the listed fields;
   - a float, a true/false value, an extra field or a field of the wrong type in the engine's reply failing the whole reply;
   - no address, project, reason or question passed through even when the engine prints one.
2. Add `books` to `crawl_topic` with a shape function beside `listed` that takes strings, `None` and whole numbers that are not
   true/false values for the named count fields; add it to the usage text and the module docstring.
3. Add a step to `suggest-topics`: before adding a topic or renewing one, read what the agent's existing topics brought in with
   `crawl-topic books`, read a listed book's card before relying on it, and treat a book whose card is missing as not ready yet.
4. Say in the README that the package must be installed again before `wb run kb crawl-topic books` exists.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_package engine.tests.test_agenttopics`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-08-list-the-books-each-agent-topic-brought-in#B`.

## Verification for the plan as a whole

A's verification stands unless B changes `agenttopics.py`; if it does, `test_agenttopics` is rerun, as B's line already does.
Nothing wider is run unless a review names a reason.

## Risks and sensitive actions

- The helper is the boundary between a project agent and the owner's library: an agent's text reaches the engine as arguments, and
  text from fetched pages (titles, reasons) reaches the agent. B is a place for a security review; it runs only if the owner asks for one.
- Installing the package again in the workbench, so that `wb run kb crawl-topic books` exists, is the owner's act.
- The engine change voids the crawl's approval when copied to `main`: build it in a worktree, stop the crawl before moving `main`,
  and approve the crawl again after.

## Review record

### The plan

- **Round 1, the `reviewer` agent:** two blocking findings and seven others, all applied:
  - an `already held` row names a book another topic or the owner brought in: now counted, never listed;
  - the queue's address is the one asked before a redirect and can hold a token: no address is shown;
  - rows under an earlier spelling of a re-added topic: matched by the topic's key;
  - the seed refusal: by the store alone, with no read of the approved plan;
  - read-only details: `upgrade=False`, `crawlstatus.open_queue` reused, a missing or busy queue, an unreadable book;
  - the four book states;
  - the helper's shape for whole-number counts and `left_out`, and the size measured as printed;
  - a book that is not active shows no title, kind or shelf, as `read` and `card` refuse one;
  - the date and order are the book's `added`, and the module docstring is named.
- **Round 2, Codex (`gpt-5.6-terra`) through the review engine, 1 round of 3, on the revised plan:** no findings; converged.

### Increment A

The `reviewer` agent, 2 rounds of 3.
- **Round 1:** one blocking finding, applied: the reply carried the topic's `status` and a sixth count, `rejected_without_book`,
  neither in criterion 1, which B's helper would refuse; both were removed, so a row rejected before any book was made is neither
  listed nor counted. Applied too: a rejection reason that holds a number with a fraction (the judge's score, threshold and best
  shelf) is shown as a fixed text; a book that cannot be read is listed whatever `--since` says. Not changed, named in the spec as a
  limit: a seed topic later given the key of an agent topic would have its rows listed under it, since a queue row does not say which
  kind of topic found it.
- **Round 2:** no blocking finding; the round-1 fixes confirmed. Applied: a readable book with no usable date is listed whatever
  `--since` says. Not changed: the fraction rule is broad (any digit, a dot and a digit), the safer default for showing no score,
  at the cost of mislabelling a future reason that holds a version number. Left as a question: a book that `rejudge-rejected` makes
  active again while its row stays `rejected` would show a title with the fixed reason; it exposes nothing that `card` does not.

### Increment B

- **The `reviewer` agent, 1 round of 3:** no blocking finding. Applied: the skill said to read the card of any listed book, and now
  says only an active book can be read and names `unreadable` and `left_out` (F1); the new paragraph moved after the renew advice it had
  split (F2); the `crawl_topic` docstring names `books` (F4); a test that an engine refusal reaches the agent with nothing of what it
  printed (F5; it passed at once, the behaviour being `query_engine`'s). F3, the docstrings promising more than the shape check did, was
  closed by the security fix below.
- **Security review, on the owner's word, the `security-reviewer` agent:** no Critical, High or Medium finding; 26 hostile replies,
  forged marker lines, odd arguments and the largest reply tested. Applied: Low 1, `booklist` checked fields and types but not content,
  and now refuses an outcome or state the engine never gives, a book id of the wrong form, a title, kind or shelf on a book that is not
  active, and a reason with a fraction; Low 2, `books` told a removed topic from an unknown one, and now refuses both with one message.
  Low 3, older (the index root can show in standard error on a fault), went to the owner's list. Low 4 is closed by Low 1. The reviewer
  ran leftover probe scripts of an earlier review before writing its own; they read only, on an old scratch copy, and the tree was
  unchanged.
- **Second look at those fixes, the `security-reviewer` agent:** no material finding; the fixes hold against other spellings and
  scripts, and the real engine's output passes. Applied: Low B, the engine's fraction check now also runs on the cleaned text, so a
  hidden character between digits cannot carry a score past it; Low C, the helper also checks the date's form, the topic's state and
  that a kept book has no reason. Not changed, to the owner's list: Low A, `renew` (and `add`) still answer differently for a removed
  topic, so the guess that `books` no longer answers can still be tested there; changing them is outside this plan. It too ran stale
  probes first, reading only.

## Deferred work

- Saying in `crawl-topic add`'s reply when the topic is first searched (on the owner's list).
- A listing for seed topics, if the owner wants one.

## Result

### Increment A — done

- `python3 -m kb crawl-topic books --topic TEXT [--since YYYY-MM-DD] [--limit N]` (`agenttopics.books`) lists, read-only, the books an
  agent topic brought in, with exactly the fields of criterion 1; the spec and the README say what it shows and hides.
- **Departures:** a rejected row with no book is neither listed nor counted (step 1 said such a row is "only counted", but criterion 1
  has no count for it); a judge's reason is shown as a fixed text; a book with no usable date is listed whatever `--since` says.
- **Verification as run** (Python 3.15.0, `main`'s engine environment, at `6497bb8` plus the change):
  `engine.tests.test_agenttopics engine.tests.test_crawltopics`: "Ran 181 tests", OK. The new tests were seen failing first; three test
  slips (a helper that replaced a `None` topic, and two limit counts) were corrected in the tests. A read-only run on the owner's library
  for the distributional reinforcement learning topic printed 3 books and `left_out` 11, against 12 kept and 2 rejected rows in its
  queue, with no address, project or fraction and no title for its weeded book; repeated with the final code and `--limit 2`: the reply's fields were exactly `topic`, `state`, `books`, `counts`, `left_out`, with 2 books and `left_out` 12.

### Increment B — done

- `wb run kb crawl-topic books --topic TEXT [--since YYYY-MM-DD] [--limit 1-200]` checks its options before the engine starts and passes
  only the fields of criterion 1, refusing the whole reply on any other field, type or content the engine never gives. The skill
  `suggest-topics` tells an agent to read what a topic brought in before adding or renewing one, and to read only an active book's card.
- **Departures:** two lines of `engine/kb/agenttopics.py` (Increment A's) changed in B, from the security review: a removed topic is
  refused as an unknown one, and the fraction check also runs on the cleaned reason; the spec says so. The helper checks the content of
  the reply as well as its fields, beyond criterion 5.
- **Verification as run** (Python 3.15.0, `main`'s engine environment, at `bf37b6e` plus the change):
  `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench engine/.venv/bin/python -m unittest engine.tests.test_package
  engine.tests.test_agenttopics`: "Ran 341 tests", OK, none skipped (without the variable the helper tests are skipped, not run). The new
  tests were seen failing first, except the refusal test (F5), which passed at once. A live reply of the engine for the distributional
  reinforcement learning topic (14 books, active and weeded) passed the helper's `booklist` whole.
- **Not done:** the package is not installed again in the workbench; until the owner does, `wb run kb crawl-topic books` does not exist
  for project agents.

### The plan as a whole

B's line reran `test_agenttopics` after B changed `agenttopics.py`, as this plan's whole-plan check names; A's other test,
`test_crawltopics`, reads nothing B changed. Left to the owner: installing the package again, moving these commits to `main` with the
crawl stopped, and approving the crawl again.
