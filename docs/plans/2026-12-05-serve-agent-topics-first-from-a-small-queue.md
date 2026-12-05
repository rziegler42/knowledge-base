# Serve agent topics first from a small queue, within a backlog of a few days

Status: Proposed
Created: 2026-12-05
Candidate: library-growth#serve-requests-first
Specs: docs/specs/crawl-topics.md, docs/specs/population.md

## Goal

Build what `docs/specs/crawl-topics.md` ("The bound: a backlog of a few days", "Serving a request") and `docs/specs/population.md`
("The order of work") now say, as the decision `docs/decisions/2026-12-05-serve-agent-topics-first-within-a-backlog-of-days.md`
decides. When the plan is done:
- the queue is kept between `queue_low` and `queue_high` and refilled at any run that needs it;
- an agent topic is searched at the first refill after it is added, even when the queue holds many rows, and its rows are fetched
  before seed rows;
- every topic keeps a cursor, so refills during a day ask new queries and pages;
- the seed topics keep `seed_share` of each day's searches and fetches;
- an agent topic is loaded when the library answers its test questions, or unserved after its searches find nothing, and in either
  case stops being outstanding;
- an add is refused when the backlog of outstanding agent topics would pass `backlog_days`, or the backstop;
- the crawl bounds every live agent topic it reads from the store, outstanding or finished;
- every limit is a key of the crawl plan, under its approval;
- `crawl-status` and the helper's `crawl-topic list` show the new states.

## Scope

- **The crawl plan's keys:** `queue_high` and the `[agents]` keys of the spec's table, their ranges and defaults, the check that
  `queue_low` is not over `queue_high`, the approval summary's words, and, last, a refusal of the retired keys that names their
  successors.
- **The store of agent topics:** the states outstanding, loaded and unserved with their times, the test questions; the backlog bound
  with its rate cap in `add` and `renew`; renewal at any time; the read side's bounds (`max_outstanding`, `max_per_project`,
  `max_live`); the crawl's write path; the upgrade of a store of the old shape by whichever opens it first; eligibility from the next
  refill.
- **The refill:** the triggers on queued rows, the stalled refill kept once a crawl day, the refill for a never-searched agent topic
  (one search each), the cursor of every topic in a file of its own (`crawl/topic-cursor.sqlite`), with pages for the sources that take
  one, the stalled refill's budget, the order of searches, the seed's floor over the UTC day,
  exploring taken from the seed side, what counts as a search, the stop at `queue_high`.
- **The fetch order:** outstanding agent rows first, the seed's share of the plan's day of fetches.
- **Loaded and unserved:** the test questions from the query model on `ned` with the query checks, their embedding with the cards'
  model, the comparison with the cards of available books, the novelty backstop, unserved after searches that found nothing, an
  unserved topic's weight at the floor.
- **Shown and written down:** `crawl-status`, the helper's `crawl-topic list`, the skill `suggest-topics`, `engine/README.md`, the
  top-level README, and the statements of `population.md` and `crawl-topics.md` that become true or false once this is built.

## Non-goals

- Measuring `loaded_closeness` (the owner: a guess now, measured later). The plan shows each question's best closeness so that the
  measure can be made later.
- Releasing the 512 held books, or changing the scans that hold them.
- Deleting or trimming the 1,189 rows already queued. They stay and are fetched in turn after agent rows.
- New kinds of source, shelves and scouts, and changes to the seed topics.

## Assumptions and constraints

- **The crawl runs unattended from `main`, and the approval hashes every file of `engine/kb` on disk.** As in the plan of
  2026-12-04, increments A to F are built in a second checkout (`git worktree add` from `main`), each verified and reviewed there, its
  diff saved under `~/.local/share/knowledge-base/plans/` and recorded here by sha256 only. The commit helper works in the main
  checkout, so each increment becomes its own commit, with its own trailer, at the copy (G).
- **The retired keys stay readable until their last reader is replaced.** A to E add and use the new keys beside the old ones;
  F removes the old keys' readers' last uses and adds the refusal, so every increment's tests pass as one commit.
- **The decision `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days` was accepted on 2026-12-05.**
- **Card vectors are built in the idle window**, so loaded is seen some time after a topic's books arrive.
- **The query model and the embedding model are on `ned`.** When either is down, loaded and unserved are not changed at that refill,
  and the log says so; nothing else stops.
- **The store of agent topics is outside the digest**, and the crawl now writes to it as well as reading it.
- **Rates measured on 2026-12-05** (8 days of logs): about 150 fetches a day, a median of 4 books a run, and two full refills of about
  50 minutes each.

## Completion criteria

1. The spec's acceptance criteria 1 to 12 (`crawl-topics.md`) hold, each shown by a test.
2. A plan with the retired keys, or with `queue_low` over `queue_high`, is refused; the plan approved on 2026-12-04 is not read as if
   the retired keys held.
3. On `main`, after the owner approves the crawl again, the first run with an outstanding agent topic never searched makes a refill
   that searches it, and the log says so.
4. `crawl-status` shows the backlog, the rate, and for each agent topic its state, its place in line and its test questions' best
   closeness.
5. No statement of `population.md` or `crawl-topics.md` says something is not built that is, or describes the retired keys as current.

## Increments

### Increment A — The crawl plan's new keys

**Outcome:** the plan reader knows `queue_high`, `seed_share`, `backlog_days`, `start_rate`, `rate_window_days`, `max_outstanding`,
`max_per_project`, `max_live`, `test_questions`, `loaded_closeness`, `unserved_after` and `max_pages`, with the spec's defaults and
ranges; `queue_low`'s default becomes 10; a plan whose `queue_low` is over its `queue_high`, or whose `max_live` is under its
`max_outstanding`, is refused. The approval summary states the
new keys in plain words. The old keys are still read as before, and nothing reads the new keys yet.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawlplan.py`, `engine/kb/discover.py` (its table of keys), `engine/kb/crawlapprove.py` (the summary),
their tests, and the test plans that set a `queue_low` over 30 without a `queue_high`: the fixture
`engine/tests/fixtures/crawl/plan-discovery-only.txt`, `engine/tests/test_crawlapprove.py` and `engine/tests/test_crawlsoak.py`, which
gain a `queue_high` at least as large.
**Steps:**
1. Write the tests of the new keys, their ranges, the check of `queue_low` against `queue_high`, and the summary first, and see them
   fail.
2. Add the keys and the check; change `queue_low`'s default and the summary's words; give the test plans above their `queue_high`.
**Verification:** `engine.tests.test_crawlplan`, `engine.tests.test_discover`, `engine.tests.test_crawlapprove`,
`engine.tests.test_crawlsoak`.
**Evidence:** the diff's sha256 recorded here; the commit is made at G with the trailer
`Plan: 2026-12-05-serve-agent-topics-first-from-a-small-queue#A`.

### Increment B — The states of an agent topic, the backlog bound and the read side's bounds

**Outcome:** the store records, for each agent topic, its state (outstanding, loaded, unserved) and the time it was reached, and its
test questions. `add` and `renew` refuse when the backlog or the backstop would be passed, with the backlog in days; the rate is capped
at `max_outstanding` over `backlog_days`; a live topic may be renewed at any time. Removal and expiry end a topic's outstanding state
at once. The crawl reads the topics live at the refill, keeps at most `max_outstanding` outstanding (`max_per_project` from one
project, the oldest added first), then finished topics up to `max_live` live in all, the most recently finished first, so that a new
outstanding topic is never dropped for a finished one, and drops the rest with a log note. The crawl can write states and test questions by the
command's checked path (lock, link, owner, mode). Whichever opens a store of the 2026-12-04 shape first upgrades it, its live topics
outstanding.
**Dependencies:** A.
**Affected areas:** `engine/kb/agenttopics.py` (the store, its shape check, the upgrade, the write path, `add`, `renew`, `listing`,
`for_day` becoming the topics of a refill), its callers `engine/kb/crawlrefill.py`, `engine/kb/discover.py` (`check`),
`engine/kb/__main__.py` (`discover-check`) and `engine/kb/crawlstatus.py`, their tests.
**Steps:**
1. Write the tests first: the rate from finished topics over `rate_window_days`, its cap, the start rate before any, the backlog with
   the new topic, the backstop in all and per project, a renewal of a loaded topic and of an outstanding one, eligibility at the
   next refill, a store of the old shape opened first by the crawl and first by the command, a store written by other means with too
   many outstanding and too many finished topics, a new outstanding topic kept while 60 or more finished ones are live, and the
   write path's refusals.
2. Add the columns and table with the exact-shape check and the upgrade under the lock.
3. Replace the count per period with the backlog bound; add the read side's bounds; rename `for_day` and change its callers.
**Verification:** `engine.tests.test_agenttopics`, `engine.tests.test_crawltopics`, `engine.tests.test_crawlrefill`,
`engine.tests.test_discover`, `engine.tests.test_crawlstatus`, `engine.tests.test_package` (with `KB_WORKBENCH_CHECKOUT` set; it calls
`agenttopics.for_day`).
**Evidence:** the diff's sha256; trailer `#B` at G.

### Increment C — The refill: small, as needed, agent topics first, with a cursor for every topic

**Outcome:** a refill runs at a run that finds fewer than `queue_low` rows queued and stops at `queue_high` queued; the stalled refill
(fewer than `queue_low` takeable) stays at most once a crawl day and adds at most `queue_high` rows. A run that finds an outstanding agent topic never searched makes one
search for each such topic and nothing else. Searches go to outstanding agent topics first (oldest, then least searched), then to the
seed and the finished agent topics with at least what the UTC day still owes the seed under `seed_share`, by their decayed weights,
fewest searches for weight first; exploring takes its part from the seed side. Every topic has a cursor (its searches, its next
query, its next page) in its own file, `crawl/topic-cursor.sqlite`, created when missing and checked strictly, so that
`candidates.sqlite` keeps its shape; a cursor file that cannot be read is put aside and started again. Each search asks the next query,
or the next page from OpenAlex, arXiv and Wikipedia; the web search engines are asked only on a topic's first page, as built; after
`max_pages` the cursor starts again. The cursor file holds only a topic's key and numbers, each range-checked when read, a row out of
range reset; it keeps the streak towards unserved, and the day's seed searches are a counter of the day in the queue. Only a query asked of at least one source counts as a search. `discover_target`'s reader is replaced by `queue_high`.
**Dependencies:** B.
**Affected areas:** `engine/kb/discover.py` (`fill`, `_parts`, `_picks`, the source searches' page), `engine/kb/crawltopics.py` (the
order of picks), a new module for the cursor file, `engine/kb/crawlrefill.py`, the search functions of `engine/kb/srcopenalex.py`,
`engine/kb/srcarxiv.py` and `engine/kb/srcwikipedia.py` (a page, by each source's documented offset, checked in this increment),
their tests.
**Steps:**
1. Write the tests first: the triggers on queued rows, the stalled refill once a day with rows at capped sites, the refill for a new
   topic when the queue holds many rows (one search each), the order of searches, the seed's floor over a UTC day (a refill for a new
   topic searching agents only, and the next refill making up the seed's share), every search to the seed without agents, the stop at
   the high, the stalled refill's budget with 30 or more rows queued, the cursor moving through queries and pages across refills of
   one day and starting again after `max_pages`, a source with no page, a cursor file missing or unreadable, a cursor row out of range,
   what counts as a search.
2. Add the cursor file; change the refill and the picks; keep the day's decay measure once a UTC day.
3. Measure one refill of 25 rows with fake sources and the real pacing, to check it searches only a few topics, and record it.
**Verification:** `engine.tests.test_discover`, `engine.tests.test_crawlrefill`, `engine.tests.test_crawltopics`,
`engine.tests.test_crawlqueue`, `engine.tests.test_crawlstate`, `engine.tests.test_crawlqueries`, `engine.tests.test_crawlsoak`,
`engine.tests.test_srcopenalex`, `engine.tests.test_srcarxiv`, `engine.tests.test_srcwikipedia`, and the new module's tests.
**Evidence:** the diff's sha256 and the measured refill; trailer `#C` at G.

### Increment D — The fetch order: outstanding agent rows first

**Outcome:** the next row is from an outstanding agent topic when there is one to take, except that the seed rows keep `seed_share`
of the plan's day of fetches when there are any; wandered rows and rows of finished agent topics count as seed rows; among other rows
the order is as built.
**Dependencies:** B.
**Affected areas:** `engine/kb/crawlstate.py` (the order of the next row, `reserve`), `engine/kb/crawlfetch.py` (passing the outstanding
topics to it), their tests.
**Steps:**
1. Write the tests first: agent rows first, the seed's share over the plan's day, wandered rows as seed rows, a site at its cap passed
   over as today.
2. Change the order and its caller.
**Verification:** `engine.tests.test_crawlstate`, `engine.tests.test_crawlfetch`, `engine.tests.test_crawlrun`.
**Evidence:** the diff's sha256; trailer `#D` at G.

### Increment E — Loaded and unserved

**Outcome:** at a topic's first search the query model writes its test questions (cached), checked as queries are when made and when
read back; with no query model, or one that is down, the topic's own text is its one question until a later refill makes them. After
each refill, each outstanding topic's questions are embedded with the model that made the card vectors (another model is refused and
nothing changes) and compared with the `neutral_problem` and `neutral_provides` vectors of available books (active, current, indexed,
carded, not held); a topic whose questions are all answered at `loaded_closeness`, or whose novelty is at or under `decay_floor`, is
loaded. A topic with `unserved_after` searches in a row that queued nothing new, or whose rows were all taken with none kept, is
unserved, and its weight is at the floor from then. Each question's best closeness is kept. A model that is down changes nothing and is
logged.
**Dependencies:** C.
**Affected areas:** `engine/kb/crawlqueries.py` (the test questions' prompt and checks), a new module for the measure,
`engine/kb/crawlrefill.py` (calling it), `engine/kb/agenttopics.py` (writing the states), `engine/kb/discover.py` and
`engine/kb/topicdecay.py` (an unserved topic's weight at the floor), tests.
**Steps:**
1. Write the tests first, with a fake model and fake vectors: all answered, one unanswered, a held book, the novelty backstop with and
   without a full window, unserved by searches and by rejections, an unserved topic's weight, a question that fails the checks when
   made and when read back, no query model, a model down, a different embedding model.
2. Build the measure; time it on the real library read-only, and record the time.
**Verification:** the new module's tests, `engine.tests.test_agenttopics`, `engine.tests.test_crawlrefill`,
`engine.tests.test_crawlqueries`, `engine.tests.test_topicdecay`, `engine.tests.test_discover`; C's refill tests rerun, because E changes
`crawlrefill.py`.
**Evidence:** the diff's sha256 and the measured time; trailer `#E` at G.

### Increment F — Shown to the owner and to agents; the retired keys refused; the specs made current

**Outcome:** `crawl-status` shows the backlog, the rate, the outstanding topics by project, and for each agent topic its state, place
in line, searches and test questions with their best closeness. The helper's `crawl-topic list` shows the state and no more than
before. The skill `suggest-topics` says to look at the states and that an add may be refused with a wait. The plan reader refuses
`agent_topics_per_period`, `agent_topics_period_days`, `agent_topics_share` and `discover_target` with their successors' names, and no
code or test reads them. `engine/README.md`, the top-level README, `population.md` (the example plan's `[limits]` and `[agents]` blocks with every new key, the fixed share,
the refill once a day, "Not built yet", the files of the index root) and `crawl-topics.md` ("Until it is built", and "the day's quota
stays reproducible" in "Weights fall as a field fills", which the cursor replaces) say what is true once this is built.
**Dependencies:** E.
**Affected areas:** `engine/kb/crawlstatus.py`, `engine/kb/crawlplan.py`, `engine/kb/discover.py`, `package/kb/helper/kb`,
`package/kb/harness/neutral/skills/suggest-topics/SKILL.md`, `package/kb/module.json` if its description changes,
`engine/tests/test_discover.py`, `engine/tests/test_crawlsoak.py`, `engine/tests/fixtures/crawl/plan-discovery-only.txt`,
`engine/README.md`, `README.md`, `docs/specs/population.md`, `docs/specs/crawl-topics.md`, tests.
**Steps:**
1. Write the tests first: the status fields, the helper's list fields, the refusal of each retired key.
2. Change status, helper and skill; move the remaining uses of the retired keys in tests and fixtures to their successors; add the
   refusal.
3. Edit the texts and the specs' statements.
**Verification:** `engine.tests.test_crawlstatus`, `engine.tests.test_crawlplan`, `engine.tests.test_discover`,
`engine.tests.test_crawlsoak`, `engine.tests.test_package` (with `KB_WORKBENCH_CHECKOUT` set), `engine.tests.test_crawlschedule` (it
reads the README).
**Evidence:** the diff's sha256; trailer `#F` at G.

### Increment G — Copy to `main`, the owner's plan file, and the owner approves the crawl again

**Outcome:** A to F are committed on `main`, each as its own commit; the owner's plan file holds the new keys and none of the retired
ones; the crawl runs on the new approval, and the five agent topics of 2026-12-04 are searched at the first refill.
**Dependencies:** F, reviewed; the security review after E done.
**Affected areas:** `main`; the owner's crawl plan file; the crawl's stop file; the approval.
**Steps:**
1. Tell the owner that the copy voids the approval and that the plan file must change: the retired keys refused, `queue_low = 300`
   to become at most `queue_high`. Show the owner the lines to change; the owner edits the file or tells the agent to.
2. Stop the crawl with the stop file on the owner's word.
3. Check `main` for changes to the same files since the worktree was made; a conflict stops the copy.
4. Apply the six diffs in order, each committed through the helper with its trailer; run the tests of A to F once on `main`.
5. Show the owner the new approval summary; the owner approves at a terminal; remove the stop file on the owner's word.
6. Read the first refill's log lines and `crawl-status`, and record them here.
**Verification:** the tests of A to F on `main`; the first refill's log lines.
**Evidence:** six commits on `main`, and the result recorded here with the trailer `#G`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. E changes `crawlrefill.py`, so C's refill
tests are rerun after E; F changes `discover.py` and `crawlplan.py`, so A's and C's tests of them run again in F's verification. At G
the tests of A to F are run once on `main`. No wider run is named: the crawl's other steps (lists, scans, judge, cards, idle window)
are not changed, and their tests do not read these files.

## Risks and sensitive actions

- **The approval is voided at the copy**, and the crawl stops until the owner approves again (increment G). The owner's plan file must
  change first, or the new reader refuses it.
- **Agent-written text steers most of the crawl when agents are busy.** It passes the same checks before it is stored, and every
  fetched book passes the same lists, scans and judge. Text derived from it (the test questions) goes to the query and embedding
  models on `ned`. The second trigger of the refill lets an add cause searches at the next run, where before agent text reached the
  sources only when the queue ran low. **The owner's decision (2026-12-05): one security review, of one round, after increment E and
  before G**, of the path from an agent topic (through the command, and written into the store by other means) to the sources and to
  the models on `ned`, and of the cursor file written by other means: that the backlog bound, the rate cap, the backstop, `max_live` and the sources' pacing and daily limits hold
  against a hostile store.
- **The crawl now writes to the store.** It uses the command's checked path; a failed write changes nothing and is logged.
- **The store's shape changes.** The upgrade of a store of the old shape runs once, under the lock; a failed upgrade leaves the store
  as it was and the crawl reads the seed topics only, as it does for any store fault.
- **More frequent refills** send more requests to the sources over a day, each refill smaller; the sources' pacing and daily limits
  are unchanged.

## Review record

The owner asked for a review of the plan by a reviewer agent and by Codex on 2026-12-05.

**Codex, through the review engine** (rounds 1 and 2 by `gpt-5.6-terra`, round 3 by `gpt-6.1-sol`; 3 rounds of a bound of 3;
converged at rounds 2 and 3 with no meaningful findings).
- Applied: R1-F1, the seed share conflicted with the refill for a new topic. The share is now counted over each UTC day.
- Rejected: R1-F2, that commits made at G break one commit per increment. Each increment still becomes one commit with its own
  trailer. The commit helper works in the main checkout, and engine edits on `main` void the crawl approval. The owner accepted this
  approach in the plan of 2026-12-04.

**The `reviewer` agent** (read-only; 3 exchanges of a cap of 6; the third found no blocking finding). Every finding was applied:
- **First exchange:**
  - F1: A no longer retires keys still read; the refusal moved to F.
  - F2: a cursor for every topic, so refills ask new queries and pages.
  - F3: the trigger and the stop both count queued rows, and the stalled refill is kept.
  - F4: the owner's plan file is changed at G, and A checks `queue_low` against `queue_high`.
  - F5: the read side bounds finished topics too (`max_live`), and the rate is capped.
  - F6: the crawl's write path, and the upgrade by either opener.
  - F7: an unserved topic's weight, exploring on the seed side, and renewal at any time.
  - F8: the specs are made current in F.
  - F9: `crawlfetch.py`, the plan's day, and wandered rows as seed rows.
  - F10: test questions are checked as queries are, with a fallback when there is no model.
  - Questions Q1 to Q5 were answered in the spec.
- **Second exchange:**
  - N1: outstanding topics are kept before finished ones under `max_live`.
  - N2: the cursor has its own file, so `candidates.sqlite` keeps its shape.
  - N3: `queue_low`'s default is 10, and the test plans are updated in A.
  - N4: pages are asked only of the sources that take one, and `max_pages` is added.
  - N5: the stalled refill's budget.
  - N6: the acceptance criteria are consistent.
- **Third exchange:** non-blocking.
  - R1: the cursor file holds only a key and range-checked numbers, and is in the security review's scope.
  - R2: `max_live` must be at least `max_outstanding`.
  - R3: the web search engines are not asked for a later page.
  - R4: the example plan's `[limits]` block is listed in F.

**What changed after the last rounds:** R1 to R4 were applied after Codex's round 3 and the reviewer's third exchange, and were not
reviewed again. They are clarifications within what both had read. **Left for the owner:** none.

## Deferred work

- Measuring `loaded_closeness` on the library, with samples the owner judges.
- The 512 books held by the crawl's scans, which are not available until the owner releases them.

## Result

Empty until work starts.
