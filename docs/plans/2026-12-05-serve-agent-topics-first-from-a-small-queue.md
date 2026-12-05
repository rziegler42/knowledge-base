# Serve agent topics first from a small queue, within a backlog of a few days

Status: Completed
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
`engine/kb/agenttopics.py` (when each outstanding topic last became outstanding, which only the store can tell, so that a renewal
before a finish keeps a topic's tries), their tests.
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
read back; with no query model, the topic's own text is its one question. When a call to the query model fails, the topic waits for
its questions, neither measured nor decided, while topics that have theirs go on; no other topic is asked at that run, and each run
starts asking at a different place in the list (the owner's decisions of 2026-12-05, after E's review rounds 4 and 5). At
each run with an outstanding agent topic (after the refill point, whether or not a refill searched; the owner's decision of
2026-12-05), each outstanding topic's questions are embedded with the model that made the card vectors (another model is refused and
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
Two corrections from the security review after E (the owner's decision of 2026-12-05):
- **a daily cap on new-topic searches:** the searches of topics new since their last search (forced outside `queue_high`) are
  counted for the UTC day in the queue's database, not in the cursor file, and capped at `max_outstanding`; past the cap a new topic
  waits for the refill when the queue runs low, and the log says so once a run;
- **cheap renewals:** a renewal of an outstanding topic within a day of its last renewal or add only moves its expiry and records no
  event, and the store's read of when each topic last became outstanding is one pass over its finishes in order, not one a renewal.
The specs say both, and `crawl-topics.md` says that the seed topics share the seed side with finished agent topics and have no
floor of their own there, as the plan's summary also says.
**Dependencies:** E.
**Affected areas:** `engine/kb/crawlstatus.py`, `engine/kb/crawlplan.py`, `engine/kb/discover.py`, `engine/kb/crawlapprove.py` (its
summary reads the retired keys) and `engine/tests/test_crawlapprove.py`, `package/kb/helper/kb`,
`package/kb/harness/neutral/skills/suggest-topics/SKILL.md`, `package/kb/module.json` if its description changes,
`engine/tests/test_discover.py`, `engine/tests/test_crawlsoak.py`, `engine/tests/fixtures/crawl/plan-discovery-only.txt`,
`engine/README.md`, `README.md`, `docs/specs/population.md`, `docs/specs/crawl-topics.md`, `engine/kb/agenttopics.py` and
`engine/tests/test_agenttopics.py` (renewals), `engine/tests/test_crawlrefill.py` (the cap), tests.
**Steps:**
1. Write the tests first: the status fields, the helper's list fields, the refusal of each retired key, the daily cap (a topic
   renewed after it loads is not searched new past the cap, and a cursor file deleted before each run gives no more), and the
   renewals (a second renewal within a day records no event; the read's time with many renewals and finishes).
2. Change status, helper and skill; move the remaining uses of the retired keys in tests and fixtures to their successors; add the
   refusal.
3. Edit the texts and the specs' statements.
**Verification:** `engine.tests.test_crawlstatus`, `engine.tests.test_crawlplan`, `engine.tests.test_discover`,
`engine.tests.test_agenttopics`, `engine.tests.test_crawlrefill`, `engine.tests.test_crawlsoak`, `engine.tests.test_package` (with `KB_WORKBENCH_CHECKOUT` set), `engine.tests.test_crawlschedule` (it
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

### Increment A (built in the worktree `small-queue`, 2026-12-05; committed at G)

- **Done:**
  - the keys `queue_high` (30), `max_pages` (5) and `seed_share` (0.2) are in discovery's table; the `[agents]` keys `backlog_days`,
    `start_rate`, `rate_window_days`, `max_outstanding`, `max_per_project`, `max_live`, `test_questions`, `loaded_closeness` and
    `unserved_after` are in the crawl plan's;
  - `queue_low`'s default is now 10;
  - the crawl plan reader refuses `queue_low` over `queue_high` and `max_live` under `max_outstanding`, naming the numbers and not a
    line's text;
  - a "Requests:" line in the approval summary;
  - a `queue_high` in the test plans that set a larger `queue_low`: the fixture, `test_crawlapprove`, `test_crawlsoak` and one plan of
    `test_discover`.
- **Diff:** sha256 `f4b5355b4471cc4b16f06ce2080402d901904ca1da2c810145ecd7fba45703e1`, kept outside the repository.
- **Verification as run** (from the worktree, with the main checkout's venv):
  - the new tests failed before the code;
  - `test_crawlplan`, `test_crawlapprove` and `test_discover`: 313 tests, OK, after the review's fix;
  - `test_crawlsoak`: all pass but `TheLongSpan`, which fails the same way on `main` at `789cfd2` (its allowed crawl files lack
    `topic-decay.json`, from the plan of 2026-12-04). This is not caused by A, and is on the owner's todo list.
- **Not run:** other suites that read the plan (`test_crawlchain`, `test_crawldays`, `test_crawlrun`, `test_crawlstatus`,
  `test_crawlsteps`, `test_crawlstate`). The reviewer read them and found no use of the old default of 100. `test_crawlrefill` and
  `test_crawlstatus` run in B.
- **Review:** the `reviewer` agent, 2 rounds of a cap of 3.
  - Round 1 had one blocking finding, applied: `seed_share` was in `[sources]`, and the spec puts it in `[agents]`.
  - Not blocking, kept: the summary describes behaviour that is built only by F. The owner approves only at G.
  - Not blocking, not applied: the two checks are only in the full plan reader. The spec places them there.
  - Not blocking, for the owner: F's affected areas lack `engine/kb/crawlapprove.py`, whose summary reads the keys F retires. Changing
    the plan needs the owner's approval.
  - Round 2 had no blocking findings.
- **Owner's decision:** F's affected areas now name `crawlapprove.py` and its test. The owner approved the corrected plan on
  2026-12-05.

### Increment B (built in the worktree `small-queue`, 2026-12-05; committed at G)

- **The owner's decision before B:** the spec gave no rate for a quiet stretch, where few topics finish because few were asked for.
  The owner chose `start_rate` as the rate's floor, and `crawl-topics.md` ("The bound") now says so.
- **Done** (`engine/kb/agenttopics.py`):
  - **The store:** format 2 adds two tables, `finishes` (loaded or unserved, and when) and `questions` (the test questions of a
    topic). The state is worked out from the events and the finishes, not stored apart from them. This departs from the plan's step 2
    wording ("columns"): a stored state could disagree with the rows a store written by other means holds, and the read side already
    works lives out from the events.
  - **The bound:**
    - `add`, and a renewal of a finished topic, are refused past `max_outstanding`, past `max_per_project` (projects compared without
      case or spacing), or past `backlog_days`, each refusal giving the backlog in days;
    - the rate is the finishes of the last `rate_window_days` over the whole window, never under `start_rate` and never over
      `max_outstanding` / `backlog_days`;
    - a live topic may be renewed at any time, except in the same second as one of its finishes;
    - a removed or expired topic is not outstanding.
  - **The crawl's write path:** `finish` and `set_questions`, through the command's path. The command's path now refuses a store that
    another user owns or that others can write, and a link.
  - **The format-1 store:** whichever writes first converts it, under the lock; a failed conversion leaves it as it was. `for_refill`
    converts it. `listing` converts it only when called with its default; the command's `list`, `crawl-status` and `discover-check`
    read the old format as it is and write nothing.
  - **`for_refill` replaces `for_day`:**
    - a topic counts from the first refill after its add or removal;
    - the outstanding topics are kept oldest added first, within the backstop in all and per project;
    - then the finished topics, the most recently finished first, up to `max_live`;
    - the test questions are read back checked;
    - the reads take one snapshot.
  - **Callers:**
    - `crawlplan.agent_bound` returns the new bound;
    - the refill logs topics left out as one line per reason, with the count and at most 20 ids;
    - `crawl-status` shows each agent topic's state, and its `backlog` in place of the period `limit`.
- **Diff:** sha256 `983ae36e1a7c41f3f2d62225ec927e166cdcffb67df5743236cc8ec26a79b9a0`, kept outside the repository. It is B on top of A.
- **Verification as run** (from the worktree, with the main checkout's venv):
  - the store's new tests failed before the module changed (67 errors, 5 failures);
  - the callers' changed tests were written after the code, so they were not seen failing first;
  - the review round's new tests failed against the module as it was before that round;
  - after the review: `test_agenttopics`, `test_crawltopics`, `test_crawlrefill`, `test_discover`, `test_crawlstatus` and
    `test_package` (with `KB_WORKBENCH_CHECKOUT`), with `test_crawlplan` and `test_crawlapprove`: 1,120 tests, OK.
- **Wider than B names:** `test_crawlplan` and `test_crawlapprove` each held a test of the period limit. They were rewritten for the
  backstop and run, with the owner's leave.
- **Tests rewritten, not dropped:**
  - the tests of the next-day rule now test eligibility at the next refill;
  - the tests of the period limit now test the backlog and the backstop;
  - the test of renewal once a period now tests renewal at any time;
  - the test that a removal frees no slot now tests that a removed topic is not outstanding.

  The spec retires each of those rules.
- **Not changed:** `engine/kb/discover.py`, which the plan names among B's areas. `discover.check` uses only what `for_refill` still
  returns.
- **Left for later increments:**
  - C: clear a renewed topic's tries in the cursor;
  - E: cap the questions read back at the plan's `test_questions`;
  - F: the helper's "from the next day" text, `state_at` and the questions in `crawl-status`, the mentions of `for_day` in
    `engine/README.md` and the spec, and the spec's clause that the rate is `start_rate` until topics have finished over a day, which
    the floor now covers.
- **Not tested:**
  - the snapshot of a read (a race between processes);
  - the cost of reading a large planted store;
  - 60 or more finished topics planted by other means (the order does not depend on the count, and is tested with 8 against a
    `max_live` of 6).
- **For the security review after E:** a hostile writer of the store can fill the outstanding places with old add times and project
  names of its choosing; the per-project bound cannot stop that. The spec accepts the store outside the digest.
- **Review:** the `reviewer` agent, 2 rounds of a cap of 3.
  - **Round 1:** nine findings, none blocking.
    - Applied: the rate over the whole window; `list` writes nothing; no renewal in the second of a finish; one snapshot for a read;
      reads by topic; questions only for a live topic, cleared on a new add; no rounding loss at the capped rate; the missing tests.
    - Not applied: the read side's cap on questions (left to E); 60 or more planted finished topics (count-independent); the plan
      naming `discover.py` (recorded above).
  - **Round 2:** no blocking findings. One wording note for F, the spec's first-day clause, is recorded above.

### Increment C (built in the worktree `small-queue`, 2026-12-05; committed at G)

- **The owner's decision during C:** C had to change `engine/kb/agenttopics.py`: only the store can tell when a topic last became
  outstanding, and without it a renewal before a finish would clear a topic's tries. The owner had the path added to C's affected
  areas and approved the plan again on 2026-12-05.
- **Done:**
  - **The cursor** (`engine/kb/topiccursor.py`, new): `crawl/topic-cursor.sqlite`, mode 600, one row per topic holding its key (or a
    hash of a text with no letter or digit) and five range-checked whole numbers.
    - A file that is a link, not the owner's, writable by others, damaged, or not exactly this table, is put aside and a new one made.
    - A row out of range is reset, and a read or write that fails puts the file aside and goes on in memory, each with a note that
      names no topic.
    - The cursor goes round the queries actually made for a topic, then to the next page, and starts again after `max_pages`.
  - **The refill** (`discover.fill`):
    - **new requests:** at every run each outstanding agent topic never searched gets one search, whatever the queue holds, before any
      seed topic;
    - **the queue:** a refill runs when fewer than `queue_low` rows were queued and stops at `queue_high`; the stalled refill (once a
      crawl day, as built) adds at most `queue_high`;
    - **searches:** at most `ceil(rows / 10)` a refill. The seed's turn is decided search by search from the day's counters
      `topic_searches` and `seed_searches`, so the seed keeps `seed_share` of the UTC day's searches. The other searches go to the
      outstanding agent topics. The seed side (seed topics and finished agent topics) goes by fewest searches for its decayed weight,
      and exploring takes its part from the seed side;
    - **pages:** OpenAlex, arXiv and Wikipedia are asked a later page; the web engines only a first page;
    - **counting:** a search counts when a source answered and the queue did not reach `queued_total`. A search cut by the
      `queue_high` stop counts; otherwise a refill of one search would never move a cursor (criterion 12).
  - **The store** (`agenttopics.for_refill`) gives `since`, when each outstanding topic last became outstanding; a changed `since`
    starts the topic's cursor again.
  - **The runner** (`crawlrefill`) opens the cursor file, passes it with the outstanding topics, and logs the cursor's notes.
  - **`discover-check`** shows a run from an empty queue with fresh cursors.
- **Builder readings, for the owner:**
  - **The order of outstanding topics:** least searched first, ties to the oldest added, so that a burst is served in turn. The
    spec's words, "oldest added first, and among those … searched least", read literally, give every search to the oldest topic.
  - **`queue_low` 0** still allows the new-topic search, as the spec says "whatever the queue holds".
  - **When the cursor file cannot be used** for a run, no new-topic search is made, so that every topic does not look new at every
    run. A new topic then waits until the queue runs low (review round 2, N1).
  - **Searches are counted from all the rows wanted:** 40 rows make 4 searches where the old split made 3.
- **Not changed:**
  - `engine/kb/crawltopics.py`, which the plan names: the order is in `discover`. `quota` and `day_quota` are no longer read, and
    their cleanup is on the owner's todo list.
  - `crawlapprove`'s summary still reads `discover_target`; that is F's.
- **The pages, checked against each source's documentation (retrieved 2026-12-05):**
  - OpenAlex `page` with `per_page`, page times per_page at most 10,000:
    https://docs.openalex.org/how-to-use-the-api/get-lists-of-entities/paging, sha256
    `dcf8cef25ef9afc6e40fe02c5f87c903a8159c80db8f555700117c3705f9db79`;
  - arXiv `start`, from 0, with `max_results` limited to 30,000 taken in slices (the engine bounds `start` there):
    https://info.arxiv.org/help/api/user-manual.html, sha256 `a60b302031cfeabe4538d804a6487b9f6ef71f1fcc7aeed38412ee182feff3a7`;
  - MediaWiki `sroffset`, 0 or more (the engine bounds it at 10,000): https://www.mediawiki.org/wiki/API:Search, sha256
    `ee2ed391da725c6c42c33511ff55c14cfafd96ce49faf506d9708a91c5470bff`.
  - At most 100 pages of 10 results stay within all three.
- **The measured refill** (step 3; Python 3.15.0, `789cfd2` with A, B and C uncommitted):
  - setup: one refill wanting 25 rows (5 queued, `queue_high` 30), 20 seed topics and 2 outstanding agent topics already searched
    once, the default gaps, a real clock and sleep, and fake sources making one paced call a search;
  - at 10 rows a source: 24 rows in 1 search, about 0 s;
  - at 2 rows a source: 18 rows in 3 searches (one seed topic, then the two agent topics), 6.0 s;
  - the 25th row is the one reserved for exploring, which finds no kept work here;
  - a first run whose fakes made no paced call measured nothing and was discarded.
- **Diff:** sha256 `53b0508b7f03e2867e77fd9d04c433e2fa0cb7aac1d86c9a60142eff0ffc6c69`, kept outside the repository. It is C on top of A
  and B.
- **Verification as run** (from the worktree, with the main checkout's venv):
  - the new tests failed before the code (the store's `since`, the cursor module, the pages, the refill, the runner's cursor file),
    and so did the review round's;
  - the older tests of the day's quota were rewritten for the cursor. Tests that ran refills one after another now empty the queue
    between them, because a later refill has room only under `queue_high`;
  - after the review: `test_discover` 218, `test_crawlrefill` 114, `test_crawltopics` 46, `test_crawlqueue` 68, `test_crawlstate` 80,
    `test_crawlqueries` 50, `test_srcopenalex` 86, `test_srcarxiv` 53, `test_srcwikipedia` 33, `test_topiccursor` 24 and
    `test_agenttopics` 105, all OK;
  - `test_crawlsoak`: 15 run. Its list of allowed crawl files gained `topic-cursor.sqlite`. Only `TheLongSpan` fails, the same way as
    on `main` at `789cfd2` (`topic-decay.json`), and that is after its check that the topics' turns follow their weights, which passes
    with the cursor.
- **Wider than C names, with the owner's leave:**
  - `test_crawlfetch` 166 and `test_package` 200, OK;
  - `test_crawlchain` 55 run: its list of the run's counters gained `seed_searches` and `topic_searches`. One failure remains, the
    same as on `main` at `789cfd2` (the `topic_decay_*` counters), and is on the owner's todo list.
- **For the security review after E:**
  - whoever can write the index root can reset or rewrite the cursor file, forcing up to `max_outstanding` new-topic searches or
    holding chosen topics back (review round 1, F3);
  - a file put aside in the middle of a run makes every outstanding topic look new once (round 2, N2);
  - the store side of an out-of-range `since` (round 1, F4).
- **Review:** the `reviewer` agent, 2 rounds of a cap of 3.
  - **Round 1:** two blocking findings, both applied.
    - F1: a topic with fewer queries than the plan's number asked the same query and page again; the cursor now goes round the
      queries made.
    - F2: a cursor file with the right columns but another table passed the check and then failed every run. The check now compares
      the whole table and the file's integrity, and a failed read or write puts the file aside.
  - **Round 1, not blocking:**
    - applied: F4, an out-of-range `since` is taken as none rather than stopping the refill; F5, the leftover `_picks` is removed; the
      non-hostile part of F3, no new-topic search from cursors that last one run;
    - for the security review: F3's hostile cases;
    - for the owner: F6, the order's reading, above;
    - for F: F7;
    - recorded here: F8 (`crawltopics.py`) and F9 (this record).
  - **Round 2:** no blocking findings. N1 is above; N2 goes to the security review; N3 (aside files left during a lasting fault, and
    the preview's count above three queries) is on the owner's todo list.

### Increment D (built in the worktree `small-queue`, 2026-12-05; committed at G)

- **Done:**
  - **The order** (`crawlstate.reserve`, new argument `outstanding`): a row of an outstanding agent topic is taken before any other,
    among themselves in the order as built, within every cap as before.
  - **The seed's share:** the seed side takes the turn while its fetches of the plan's day are under `seed_share` of the day's fetches
    with the next one, as the refill counts searches. So the day's first fetch is the seed's, and wherever a day ends the seed has had
    at least its share when it had rows to take.
    - The day's counter `fetch_agent` counts the agent fetches; the seed's are the rest.
    - The seed side is every other row: wandered rows (no topic) and rows of agent topics no longer outstanding included.
    - With no outstanding topic, `seed_share` is not read and the order is as built.
  - **The caller** (`crawlfetch`): the step reads the outstanding topics once, with `agenttopics.for_refill` as the refill reads it,
    writing nothing (`upgrade=False`).
    - With no store it reads nothing, not even the topics file.
    - A topics file, a store or plan settings that cannot be used gives no agent topic and a log line that names no path and no topic.
- **Outside D's affected areas:** `engine/tests/test_crawlchain.py`. The spy on `reserve` in `TheFiledCount` took five arguments; it
  now passes on any more. Both of its tests failed with a TypeError before the change.
- **Diff:** sha256 `d7e01c6d7422fcc55902b564ae08ed0c629975491e97003a16cb514f80cf100e`, kept outside the repository. It is D on top of
  A, B and C.
- **Verification as run** (from the worktree, with the main checkout's venv, Python 3.15.0):
  - the new tests failed before the code: those of `reserve` (an unknown argument), the step's agent-first and note tests, and each
    review round's;
  - after the last round: `test_crawlstate` 90, `test_crawlfetch` 172, `test_crawlrun` 128 and `test_crawlchain.TheFiledCount` 2, all OK;
  - a search of the tests found no other patch of `reserve`;
  - not run for D: the whole of `test_crawlchain`, `test_crawlsoak` and `test_crawlbooks`. None makes an agent store; `test_crawlbooks`
    calls `reserve` with the same arguments. Whether to run `test_crawlchain` before G is the owner's.
- **For the security review after E:** whoever can write the agent store now also chooses which queued rows are fetched first, for up
  to one less `seed_share` of the day's fetches, for example by making a finished topic look outstanding. It is bounded by the day's,
  the sites' and the disk's caps, and every fetched book still passes the lists, scans and judge (review round 2, F5). Each fetch step
  also reads the whole store once.
- **Review:** the `reviewer` agent, 3 rounds of a cap of 3.
  - **Round 1:** one blocking finding, applied. F1: the spy in `test_crawlchain` broke on the new argument; my reason for not running
    that suite was wrong. Not blocking: F2, a topics file that cannot be read turned agent-first off without a note, applied; F3, the
    seed one fetch under its share at a day's end, taken up in round 2.
  - **Round 2:** one blocking finding, applied. F1: the rule counted only the fetches made, so a day could end with the seed under its
    share, which the spec does not allow for fetches. The rule now counts the next fetch. Not blocking: F2, the file outside D's areas,
    recorded above; F3, the repeat test could not fail, now uses the seed topic's own text; F4, an OSError from a store gone between
    look and read, now caught, and the refill's same gap is on the owner's todo list; F5, for the security review, above.
  - **Round 3:** no blocking findings.
- **The owner's decisions after D (2026-12-05):**
  - the order of outstanding agent topics stays as built, least searched first with ties to the oldest added, and the spec's wording
    is changed to say so in F (C's review round 1, F6);
  - while the cursor file cannot be used, a new topic waits until the queue runs low (C's review round 2, N1): accepted;
  - the whole of `test_crawlchain` is run after D, before E. Run: 55 tests, one failure, the same as on `main` at `789cfd2` (the
    `topic_decay_*` counters, on the owner's todo list).

### Increment E (built in the worktree `small-queue`, 2026-12-05; committed at G; review at its cap, see below)

- **The owner's decisions during E (2026-12-05):**
  - the topics are looked at **at each run with an outstanding agent topic**, after the refill point, whether or not a refill
    searched, and not only after a refill that searched: while the old queue drains, refills are rare, and a loaded topic would keep
    its fetch priority and its place in the backlog. E's outcome was amended to say so and the plan approved again. The spec's
    words ("after each refill") change in F;
  - a row rejected at the fetch because the library already holds the book counts as taken and not kept: such a book is available,
    so the topic is usually loaded first, which is looked at before unserved.
- **Done:**
  - **Test questions** (`crawlqueries.make_questions`, `QUESTION_VERSION` `crawl-question-1`):
    - made by the query model at the first run after a topic's first search, up to `test_questions`;
    - a question mark at the end is taken off, and each question passes the checks of a query;
    - cached under their own version, stored with `agenttopics.set_questions`, and read back with the checks and capped at
      `test_questions` (`checked_questions`);
    - with no query model, or a reply with no readable line, the topic's own text is its one question, and nothing is stored or
      cached;
    - with a query model, a topic not yet searched waits for its questions.
  - **The measure** (`engine/kb/topicloaded.py`, new):
    - a book is available when its record is active (a held book is weeded), the vector is of its current version, the catalog has
      its card, and the vector's text hash matches the card's text;
    - only `neutral_problem` and `neutral_provides` count, and the higher of the two is taken;
    - the questions are embedded in one call as queries, and the reply must be from the model that made the card vectors;
    - loaded: every question at `loaded_closeness` or more, or novelty at or under `decay_floor` with `decay_window` measured books
      (a record that gives novelty with fewer is not believed);
    - unserved: the cursor's streak at `unserved_after`, or the rows of this life all taken and none kept. Only rows that were queued
      count (taken, `tries` above 0, or still to take); a row blocked or rejected for its type when found was never taken.
  - **The store** (`agenttopics`): a `best` column on `questions` (format 2 exists only in this worktree, so its shape was changed in
    place) and `set_closeness`, which keeps each question's best so far. The listing gives `closeness`; the helper's
    `crawl-topic list` does not show it.
  - **The weight** (`topicdecay.weight(..., unserved=True)`): an unserved agent topic is at the floor in the refill's quota.
  - **A model that is down** (the plan's assumption):
    - an embedding model that fails, or card vectors or a reply of another or unknown model: no topic is marked loaded or unserved
      at that run, and the log says so;
    - a failed call to the query model holds only the topics waiting for their questions (the owner's decisions after rounds 4 and
      5): that topic waits; no later topic is asked at that run, but one whose questions are cached has them; topics with their
      questions go on; and the asking starts at a place chosen by a hash of the run's time (`_rotated`). A refill that fails still
      runs the measure; when every topic waits, the library is not read;
    - a reply with no readable line is not a model that is down;
    - card vectors, a catalog or numpy that cannot be had measure no closeness, but the novelty backstop and unserved still apply,
      as they need none of them;
    - any other error of the measure is a log line and never costs the refill.
- **Not changed:** `engine/kb/discover.py`, which E names; nothing there needed it.
- **Diff:** sha256 `af9965fb7149f235b57671937c7b8a2a64035ed0203f18d04d5e95576d77ab59` (after round 5's fixes), kept outside the repository. It is E on top of A
  to D.
- **Measured time** (step 2; Python 3.15.0, numpy 2.5.4, `789cfd2` with A to E uncommitted, the real library read-only, before the
  review rounds, which did not change `available`):
  - the available books: 1,628 `neutral_problem` and 1,714 `neutral_provides` vectors of 2,560 numbers;
  - `available`: 0.87 s cold, then 0.26 s and 0.23 s;
  - the closeness of 150 random questions (30 topics of 5): 0.08 s cold, then 0.03 s and 0.02 s;
  - the embedding call to `ned` was not timed.
- **Verification as run** (from the worktree, with the main checkout's venv):
  - the new tests failed before the code, and so did each review round's. Three refill tests of round 2 first failed with a wrong
    setup (their source found new rows); with the corrected setup they were not run against the old code;
  - after round 5's fixes: `test_topicloaded` 20, `test_agenttopics` 112, `test_crawlrefill` 142, `test_crawlqueries` 56,
    `test_topicdecay` 28 and `test_discover` 218, all OK. Round 5's cache test was first written with a question the cache read
    refuses; corrected, it was run against the old rule (a temporary probe, removed) and failed on its main assertion. Among the tests, only `test_crawlrefill` reads the line "the refill of the
    queue failed", whose place round 4 moved;
  - not run: `test_crawlchain` and `test_crawlsoak`, which make no agent store, and `test_crawlstatus`.
- **For F:**
  - `crawl-status` gives an unserved topic its novelty weight, not the floor (round 3, F3);
  - the spec's words: "after each refill" becomes each run; a record of topic weights written by other means can now finish topics,
    not only move a weight; "best closeness so far"; a topic whose question call failed waits, where the spec gives it its own text
    (round 5, F4).
- **For the security review after E:**
  - a planted record of topic weights (`novelty` at the floor with `books` at the window) marks every outstanding topic loaded at the
    next run, which raises the measured rate and loosens the add bound;
  - a planted cursor streak marks topics unserved (already handed over by C);
  - the query model's questions are untrusted output (checked as queries), and a hostile fetched page whose card sits close to a
    topic's questions can load it early;
  - agent topics whose text makes the query call fail every time delay later topics with no questions: with the rotation, about one
    run in m (m the topics still to ask) asks a given topic first, so the wait has an expected bound of about m runs but no hard one
    (round 6, F1 and F3). An agent chooses the texts and how many, not the order.
- **Review:** the `reviewer` agent, 3 rounds of a cap of 3, then rounds 4 and 5, each on the owner's word.
  - **Round 1:** one blocking finding, applied: rows never queued (blocked, or rejected for their type, when found) made a topic
    unserved after one search. Not blocking, applied: a model that is down changed states, against the plan's assumption; one bad stored
    question kept the closeness from being stored; the latest closeness was kept, not the best; novelty was believed without a full
    window. To the owner: the every-run question (decided above) and rows already held (decided above).
  - **Round 2:** one blocking finding, applied: a reply with no readable line counted as a query model that is down, and, as nothing
    is cached then, one such topic would have held every topic at every run. Not blocking, applied: the questions read back capped at
    `test_questions` (left by B); vectors, catalog or numpy that cannot be had no longer hold unserved and novelty. Recorded: the timing,
    the decay record for the security review, and a queued row blocked later left to the streak (in the docstring).
  - **Round 3:** one blocking finding, applied: card vectors of another or unknown model let states change, which the spec forbids.
    Not blocking, applied: two hold tests could not fail on the hold; a topic not yet searched was measured with its own text while a
    query model was set. For F: the unserved weight in `crawl-status`. For the security review: the planted record.
  - **Round 4** (the owner: "Run one more round"; round 3's fixes and the every-run change): one blocking finding: a query call that
    fails for a reason tied to the reply held every topic, at every run. The owner chose a per-topic hold ("Go with your
    recommendation"). Not blocking, applied: no more asking after a failure; the library not read when every topic waits; the log
    wording; a failed refill still runs the measure. To the todo list: an unreadable reply is not cached (F3). Recorded: a vectors
    file of the wrong shape counts as unreadable (F6); a new topic waits for its first search (F7).
  - **Round 5** (the owner's word after round 4): one blocking finding, open: the topics wait in a fixed order, oldest first, so a
    topic whose call always fails keeps every later topic with no questions waiting, at every run, until it expires. Not blocking,
    open: E's outcome and the spec give a topic whose model is down its own text, where the code makes it wait (F4); a topic whose
    questions are cached still waits after a failure (F5). The owner agreed to the rotation, the cached questions after a failure,
    and the outcome amended and approved again (F4); the spec's line changes in F.
  - **Round 6** (the owner's word after round 5; the rotation and the cache read): no blocking finding. Open for the owner: the
    outcome says each run starts at a different place, where the hash makes it likely, not certain (F1); the owner accepted "a place
    chosen by the run's time" as meeting the outcome's words (2026-12-05). Recorded: the security
    item above (F3); this record brought up to date (F2). Checked and found sound: the chat used after a failure leaves no trace
    in the cache or the notes, and topics with stored questions are decided as before.

### The security review after E (2026-12-05, one round, as the owner decided)

- **Run:** the `security-reviewer` agent, on its own copies of both `engine` trees (the worktree's at A to E, and `main`'s at
  `789cfd2`), with the system Python 3.15.0 without numpy (the measure stubbed), fake models and sources, and no network request. It
  reports both trees unchanged by hash at its start and end.
- **No Critical or High finding.**
- **Medium:** the bounds limit how many topics are outstanding at once, not how many new requests are searched a day. A topic the
  library already answers is loaded at its next run; renewed a second later (renewal at any time, per the spec), it is new again, so
  each run of 15 minutes can carry up to `max_outstanding` (30) forced new-topic searches outside `queue_high`: about 2,880 a day
  across the sources, the queue growing by hundreds of rows a run, and the OpenAlex daily budget spent for the seed too. Tested
  (stubbed measure, runs 900 s apart); the reviewer read the renewal path and the code confirms it. A rewritten or deleted cursor
  file, or a changed `since`, gives the same at every run (position: a writer under the index root). The rate cap, the backstop,
  `max_live`, `fetches_per_day` and the seed's fetch share held. Smallest correction proposed: a daily count of new-topic searches,
  kept in the queue, capped at `max_outstanding`.
- **Low:**
  - renewals of an outstanding topic are unbounded (main allowed one a period), and reading the store grows with renewals times
    finishes: 1.25 s at 20,000 renewals and 2,000 finishes, 26.8 s at 300,000 and 3,000; `list` shows every renewal;
  - the owner's seed topics have no floor against finished agent topics on the seed side (13 of 50 seed searches with 15 finished
    topics, 5 of 50 with 45); per the spec, but the summary's "the seed topics keep at least `seed_share`" overstates it;
  - a topic whose question call always fails waits and never finishes until it expires; the others' longest wait measured on the
    rotation's logic was 13 runs with 1 such topic of 30, 58 with 10;
  - `fill` asks the query model for each new topic's queries with no stop after a failure (read only), up to 615 s a call.
- **The items handed over:** old add times filling the places, Low (tested); the fetch order chosen by a hostile store, Low (the 0.8
  cap and `fetches_per_day` held, tested); the cursor file, under the Medium finding (tested); a file put aside, the same (read only);
  an out-of-range `since`, sound (tested); a planted decay record, Low (all 15 topics loaded; the rate cap held, tested); the model's
  questions checked as queries, sound; a hostile page's card loading a topic early, **not checked** (needs numpy and real cards);
  failing texts delaying others, Low.
- **Sound:** files of a loose mode refused (tested); source parameters kept apart for every source, later pages included, and no
  text that `check_topic` accepts makes a source fail (tested, a fuzz over every code point to 0x2FFFF); the question reader
  (tested); the lock and the safe opens, the cursor file's checks, `models.call` raising only `KbError` (read only).
- **Not checked:** the closeness measure with numpy, real models and sources (pacing included), races between processes, the
  command's renewal rate from the shell.
- **Waiting for the owner:** which corrections are made, and where.

### Increment F (built in the worktree `small-queue`, 2026-12-05; committed at G; review converged in round 3 of 3)

- **Done:**
  - **The corrections the owner added to F after the security review:**
    - a daily cap of `max_outstanding` new-topic searches, counted in the queue (`new_topic_searches`), passed by the refill as
      `new_topic_cap`; past it a new topic waits for the refill when the queue runs low, with a log line;
    - renewals of an outstanding topic: a renewal whose topic's last event is a renewal less than a day old moves that renewal to now
      instead of recording another, except when it is the renewal that made the topic outstanding again, or when now lies past the
      life the earlier events give (`_life_end`); a renewal of a finished topic is always recorded;
    - `_since` looks the finishes up by bisection (20,000 renewals and 2,000 finishes read in under 0.5 s, against 0.97 s before);
    - the seed side's floor is stated as the seed side's, with no floor of its own for the seed topics, in the approval summary, the
      specs and the READMEs.
  - **The retired keys** (`agent_topics_per_period`, `agent_topics_period_days`, `agent_topics_share`, `discover_target`) are gone
    from both plan readers and refused in any section with their successor named; no code or test reads them but the refusal tables.
  - **`crawl-status`:** each agent topic shows `state_at`, its `place` in the line the refill serves (outstanding only), its
    `searches` (from the cursor file, opened read-only; none when it cannot be used) and its test questions with their best closeness;
    an unserved topic's weight is the floor; the backlog shows `at_start_rate` and `by_project`, grouped as the bound groups projects.
  - **Agents:** the engine's `list` gives each topic's `state` and no closeness (the helper's reader refuses a number with a
    fraction, which made the whole list unreadable); the helper shows `state`, and its text no longer says "from the next day"; the
    `suggest-topics` skill explains the states, the renewal rules, the backlog refusal and the daily cap.
  - **The texts:** `docs/specs/crawl-topics.md`, `docs/specs/population.md`, `engine/README.md` and `README.md` describe what is built.
- **Verification as run** (engine venv Python, `-B -m unittest`, from the worktree root):
  - after round 3: `test_agenttopics` 121, `test_crawlstatus` 354, `test_crawlrefill` 144, `test_discover` 218, `test_package` 200
    (with `KB_WORKBENCH_CHECKOUT`): OK;
  - after round 1's fixes: `test_crawlplan` 67, `test_crawlapprove` 81, `test_topiccursor` 24: OK (round 3 touched neither their code
    nor their inputs);
  - before the review: `test_crawlschedule` 60, `test_topicloaded` 20, `test_crawlqueries` 56, `test_topicdecay` 28: OK;
  - `test_crawlsoak` (with `-W error::ResourceWarning`), before the review: 15 run, only `TheLongSpan` fails, at its list of allowed
    crawl files (`topic-decay.json`), as on `main` at `789cfd2`. Run once more with `topic-decay.json` allowed for that run only:
    OK in 201 s, so its later checks, the queue bound F changed included, hold; the test file was restored byte for byte.
  - **Not run:** `test_crawlchain`, `test_crawldays`, `test_crawlrun`, `test_crawlbooks`; the soak was not rerun after the review's fixes.
- **Review** (the `reviewer` agent, 3 rounds of 3):
  - **Round 1, blocking:** F1, a renewal not recorded left the crawl, which works expiry out from events, ending a topic the store
    kept live, and a later renewal could hide it from the crawl for good while it held a place in the bound; F2, `crawl-status` lacked
    `state_at`. Applied, with tests. Not blocking, applied: the helper's text (F3), the renewal wording (F4), the cursor file opened
    read-only for `crawl-status` (F6), text drift and the `by_project` grouping (F8). F7 (the soak's later checks unreached) answered
    by the run above. F5 (a new-topic search that no source answered does not count against the cap) deferred to the owner's todo list.
  - **Round 2, blocking:** a moved renewal past the end of the earlier life still ended the topic for the crawl; moving the renewal
    that made a topic outstanding again moved `since`, which restarts its cursor (a way for any project to hold the daily cap).
    Applied, as the reviewer suggested, with two tests that failed before the change.
  - **Round 3:** no blocking finding; the events of an outstanding topic stay at about one a day (read, not measured).
  - **Left for the owner:** `state_at` of an outstanding topic is its last add or renewal, not the time it last became outstanding
    (`since`); which one "since when" means is the owner's call. It has been so since B.

### Increment G (2026-12-05)

- **The owner's plan file** (`crawl-plan.txt` in the owner's config folder), on the owner's word: `queue_low = 300` became
  `queue_low = 10`, and `discover_target = 800` (refused by the new reader) became `queue_high = 30`. The new reader accepts the file.
- **The crawl stopped** with the stop file, on the owner's word: the run of 20:13Z ended at 20:52:17Z, "stopped by the stop file at idle".
- **The copy:** `main` had no commit since `789cfd2`, and its uncommitted lines of `docs/specs/crawl-topics.md` were all in the
  worktree's copy. The six diffs, applied in order to `789cfd2` in a scratch index, gave exactly the worktree's 41 files. Each was
  applied to `main` and committed through the helper: A `40c1830`, B `4c1a0e3`, C `d50a5d2`, D `da3202b`, E `3efe037`, F `500cb00`
  (F's spec file copied from the worktree, as its diff assumed the spec at `789cfd2`). After F, all 41 files on `main` matched the worktree.
- **The tests of A to F on `main`** (engine venv Python, `-B -m unittest`): `test_crawlplan` 67, `test_discover` 218,
  `test_crawlapprove` 81, `test_agenttopics` 121, `test_crawlrefill` 144, `test_crawlstatus` 354, `test_package` 200 (with
  `KB_WORKBENCH_CHECKOUT`), `test_srcarxiv` 53, `test_srcopenalex` 86, `test_srcwikipedia` 33, `test_topiccursor` 24,
  `test_crawlfetch` 172, `test_crawlstate` 90, `test_crawlqueries` 56, `test_topicdecay` 28, `test_topicloaded` 20,
  `test_crawlschedule` 60, `test_crawlrun` 128: OK. `test_crawlchain` 55: one failure, the `topic_decay_*` counters, as on `main` at
  `789cfd2`. `test_crawlsoak` (with `-W error::ResourceWarning`) 15: one failure, `TheLongSpan` at `topic-decay.json`, as at `789cfd2`.
  Both are on the owner's todo list.
- **The approval summary** printed by `crawl-approve` (no digest given, nothing changed): fingerprint `1ef2866e0b4a`, digest
  `165881d378e9505dc116a74676d7beac`; shown to the owner.
- **The approval:** the owner approved at a terminal with that digest; `crawl/approved/current` reads it. A dry run started as the
  owner's Terminal loop starts it was refused only by the stop file. The stop file was removed on the owner's word at 21:03:24Z.
- **The first run on the new engine** (`20261205T210420Z-937c7e`, the owner's Terminal loop, its first line `plan 165881d378e9`):
  - earlier work first: the cards of the two books judged at the end of the run before the stop took until 21:50:51Z and both
    failed ("the card could not be made", after a reply of `gemma4:12b` on `ned` was cut); the card step is not changed by this plan;
  - **the refill** (21:50:52Z), the refill for new topics, run although the old queue still held over a thousand rows (1,300 queued
    after the refill and the fetch, in `crawl-status`): five topic searches, each of OpenAlex, arXiv,
    Wikipedia and web search, "added 164, skipped 10, rejected 0, blocked 0";
  - **`crawl-status` after it:** the five agent topics of 2026-12-04 (project `cribbage`) are each `outstanding`, `in_crawl_today`,
    with `searches` 1, places 1 to 5 and 5 test questions each; the backlog is 5 outstanding, rate 5.0 (the start rate), 1.0 day of
    a bound of 3;
  - **the fetch:** the batch of 6 was all rows of agent topics (candidates 4470, 4471, 4507, 4537, 4575, 4602), ahead of the old
    queue's seed rows: 4 kept and judged onto shelves, 2 rejected by the judge.
- **Outcome:** A to F are on `main`, the owner's plan file holds the new keys and none of the retired ones, the crawl runs on the new
  approval, and the five agent topics were searched at the first refill and their rows fetched first.
- **Left for the owner:** the meaning of `state_at` for an outstanding topic (F's record); whether the two card failures after a cut
  reply need a look (outside this plan).
