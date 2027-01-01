# Search outstanding agent topics again in every stalled refill

Status: Completed
Created: 2027-01-01
Candidate: none (a correction that follows from a finding: agent topics are not served first while the queue is long)
Specs: crawl-topics.md, population.md

## Goal

The decision `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days` says agent topics come first at each refill, and the
seed topics keep a small guaranteed share. While the queue is long and most of it cannot be taken, agent topics come last. Evidence,
read on 2027-01-01 from the crawl's log, its queue and the topic cursor file:

- 389 of the 464 queued rows are at `wikipedia.org`, which has answered nearly every page with HTTP 429 since 2026-11-26 and gives at
  most one or two pages a day. So the queue never falls under `queue_low` (10), and the only refills are those of a stalled queue
  (3 to 9 a day from 2026-12-28 to 2026-12-31).
- A stalled refill after the day's first searches the seed side only. The day's first gives its first search to the seed side,
  because `_seed_turn` in `kb/discover.py` owes the seed its share of a day with no search yet, and that one search fills the refill's
  `queue_high` (30) rows and ends it.
- The queue's counters show 1 or 2 counted topic searches a day from 2026-12-28 to 2027-01-01, one of them the seed's. Every one of
  the 152 cursors has 1 or 2 searches. An outstanding agent topic is in practice searched only by the rule for a topic never searched.
- 47 of the 49 queued rows of one project's outstanding topics are at `wikipedia.org`: rows of an outstanding topic are not held back
  at a stuck site, so its searches keep queuing rows there that are not fetched.

When the plan is done, every refill that searches for the queue, the stalled refills after the day's first included, makes at
least one search for an outstanding agent topic, unless the seed side is owed each of its searches, and the seed side keeps its
share by today's rule, unchanged. A search for an outstanding topic queues no row at a site that is stuck, as a seed search already
does, without that moving the topic towards unserved.

## Scope

- Stalled refills after the day's first serve outstanding agent topics as the first does, and their searches count in the day's
  split between the seed side and the agents.
- In a refill that searches for the queue (low or stalled), the seed side's turn is decided as today (`_seed_turn`, the floor
  reserved before the agents' searches, counted over the UTC day). The refill's rows (`queue_high`) do not end it while it has made no
  search for an outstanding agent topic, the searches for new topics made in the same refill included, unless the next search is the
  seed side's. It still ends at its slots (`_slots`), `queued_total`, a stop and when no source is on. So it can make one search past
  its rows, for an agent topic. With no outstanding agent topic, or at a `seed_share` that gives the seed side every search (1) while the seed side has a topic,
  it works as today; a refill with no seed-side topic searches the outstanding topics whatever the share, as today.
- A search for an outstanding agent topic queues no row at a site that is stopped for the day or that holds `site_backlog` (40)
  queued rows or more, by the same rule as a seed search (`held_back` in `kb/discover.py`).
- A search that queued no row and held at least one new row leaves the topic's streak towards unserved as it was.
- How many rows a citation walk may add changes for later stalled refills only: they work out the walk's part as the day's first
  does, from the seed searches the refill is forecast to make with the agents in it (`_seed_owed` given the outstanding topics), so a
  later refill whose searches are forecast to be all the agents' walks none, as the day's first already does.
- The approval summary, `crawl-topics.md`, `population.md`, the engine README, docstrings, comments and tests say the new rules.

## Non-goals

- Any change to how Wikipedia is asked (user agent, endpoint, pace, the rule that three refusals stop a site for the day): still a
  decision for the owner.
- Removing or re-ordering rows already queued, the 47 rows of outstanding topics at `wikipedia.org` included.
- Any change to `queue_low`, `queue_high`, `stalled_refill_gap_min`, `stalled_refills_per_day`, `seed_share`, `site_backlog`,
  `unserved_after`, the fetch order and its seed floor, or the owner's plan file.
- Which refills walk citations: the condition stays as it is today, with a later stalled refill read where the code reads `extra`.
- The rows of an open-copy lookup and of a requested work stay exempt from the hold.
- The search words of a topic, and the quality of what a search finds.

## Assumptions and constraints

- The owner chose on 2027-01-01, from options put to them: the repeat searches come from every stalled refill, not a daily budget of
  their own or the day's first refill only; and a search that queued no row and held a new row leaves the streak as it was. Two later versions of
  the order were reviewed and dropped (a seed share rounded down, which breaks the decision's "never fewer than the guaranteed share",
  and the seed side making up its owed searches after the agent's, which needed exceptions that did not close); on the recommendation
  that followed, the owner chose to keep the seed's rule as it is and let the refill's rows not end it before an agent search.
- The plan of 2026-12-16 (`2026-12-16-keep-the-crawl-fetching-when-one-site-fills-the-queue-and-refuses`) made later stalled refills
  seed-only and left an outstanding topic's rows unheld, because such rows could fill each added refill at the stuck site and its tries
  towards unserved could run out within hours. Increment A closes the stuck-site part of that: the rows are held, and a search that
  queued no row and held a new row does not move the streak. It does not close the rest: a topic whose searches find only rows already seen still
  raises its streak at each search, and with one outstanding topic a refill may give it all of its agent searches, so such a topic can
  go unserved within one refill instead of over days. That is the stated rule of `unserved_after`, reached sooner.
- No refill is added: the refills of a stalled queue keep their gap (60 minutes) and their daily cap (12), and each refill keeps its
  `_slots` (3 at `queue_high` 30), so the most topic searches a day from stalled refills stays 36. What changes is who has them, and
  that a refill whose rows are held, or whose seed search reached its rows, makes more of its slots' searches.
- The seed side's guarantee is the one the decision, `crawl-topics.md` and the current tests state, unchanged: its searches of the day
  are never under `seed_share` of them with the next one, wherever the day ends. An agent search past the rows is made only when the
  seed side is not owed that search.
- The order of searches is not changed, and neither are the specs' words for it: outstanding agent topics first, within the seed
  side's floor reserved before their searches (`crawl-topics.md`, At each refill), which is how the specs have read the decision's
  "agent topics come first" with its guaranteed share since 2026-12-05. So no decision is superseded. The search for a new topic
  (the backstop, and `crawl-topics.md` acceptance item 1) is unchanged: it runs ahead of every seed search, outside the refill's order.
- At today's defaults (`seed_share` 0.2), the day's first such refill searches a seed topic and then an agent topic, and most later
  refills an agent topic only; so about 9 or 10 of 12 stalled refills give an agent search, against almost none today.
- A held row is not recorded, so a later search can find it again; the topic's cursor moves on, so such a row comes back only when
  the cursor has gone round its queries and pages.
- Editing `engine/kb` voids the crawl approval. Both increments are built, verified and reviewed in a worktree and copied to `main` in
  one step, so the owner approves once.

## Completion criteria

1. A stalled refill after the day's first serves outstanding agent topics by the rule of criterion 2, as the day's first does, and
   every search it makes that counts (a query asked of at least one source) goes into the day's `topic_searches` and, for the seed
   side's, `seed_searches`.
2. A refill that searches for the queue, with an outstanding agent topic, makes at least one search for an outstanding agent topic
   (new-topic searches in the same refill included; a search here is one that counts, a query asked of at least one source, as
   `crawl-topics.md` "What counts as a search" says) unless each of its searches is owed to the seed side, going one search past its
   rows if need be, within its slots, `queued_total`, a stop and the sources on. The seed side's turn and its guarantee are as today.
3. A search for an outstanding agent topic queues no row at a site that is stopped for the day or holds `site_backlog` queued rows or
   more; rows at other sites from the same search are queued as before.
4. A search that queued no row and held at least one new row counts as a search and leaves the streak unchanged, whatever else it
   found (rows already seen, rows over a cap); one that queued a row clears it; one that found nothing new, held or queued, raises it.
   A held row is always a new one, because the hold is asked after the checks for a row already seen.
5. The approval summary and both specs state the rules.

## Increments

### Increment A — Hold back an outstanding topic's rows at a stuck site, without moving it towards unserved

**Outcome:** a search for an outstanding agent topic queues no row at a site that is stopped for the day or holds `site_backlog`
queued rows or more, and a search that queued no row and held at least one new row leaves the topic's streak as it was.
**Dependencies:** none.
**Affected areas:**
- `engine/kb/discover.py`: the `hold=` argument in `put`, the count of held rows in one search, the call of `cursor.advance`, the
  `site_backlog` comment of the plan keys and the docstring of `fill` that says an outstanding topic's rows are not held back.
- `engine/kb/topiccursor.py`: `advance`.
- `engine/kb/crawlapprove.py`: the summary sentence on what is held at a stuck site, and the one on unserved.
- Docstrings of the unserved rule in `engine/kb/topicloaded.py` and `engine/kb/crawlrefill.py`.
- `engine/tests/test_discover.py`: `test_an_outstanding_agent_topic_is_not_held_back` is changed to the new rule; new tests.
- `engine/tests/test_topiccursor.py`, and `engine/tests/test_crawlapprove.py` where it checks the changed sentences.
- `docs/specs/population.md`: the paragraph "A site that is stuck gets no more rows from the seed side" and the plan-block comment on
  `site_backlog`.
- `docs/specs/crawl-topics.md`: the keys table row of `site_backlog`, "What counts as a search", the unserved rule and acceptance
  item 5.
- `engine/README.md`: Serving a request.
**Steps:**
1. Write the tests first and see them fail: an outstanding topic's row at a stopped site and at a site with `site_backlog` rows is not
   queued and is counted as held, while its row at another site is queued; a search with only held finds leaves the streak at its value
   and adds one search; a search with one held row and one row already seen, and none queued, leaves it too; a search with one queued
   row clears the streak; a search with no new row and none held raises it; an open-copy
   row at a stuck site is still queued; `advance` refuses a `new_rows` that is not one of its three values.
2. Pass `held_back` as the hold for every row of a topic search, and keep open-copy and requested-work rows unheld.
3. Count the rows held during one search. `advance` takes `new_rows` as `True` (clear the streak), `False` (raise it) or the string
   `"held"` (leave it), and refuses any other value, a non-boolean truthy one included. `fill` passes `"held"` for a search that queued
   no row and held at least one.
4. Update the spec paragraphs, the approval summary, the README, the comments and the docstrings.
**Verification:** from the worktree root, `KB_CONFIG_DIR=<empty config> <venv python> -W error::ResourceWarning -m unittest
engine.tests.test_discover engine.tests.test_topiccursor engine.tests.test_crawlrefill engine.tests.test_crawlapprove`.
**Evidence:** the one local commit, with the trailer `Plan: 2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill#A`.

### Increment B — An agent search in every refill, with the seed's rule unchanged

**Outcome:** every refill that searches for the queue, the stalled refills after the day's first included, makes at least one search
for an outstanding agent topic unless each of its searches is owed to the seed side, going one search past its rows if need be, and
counts all of its searches in the day's split; the seed side's turn and guarantee are as today.
**Dependencies:** Increment A.
**Affected areas:**
- `engine/kb/discover.py`: `served`, the `extra` state and its three uses (the count is dropped; the citation walk keeps its
  condition, reading a later stalled refill), the loop of the refill and its `stop`, docstrings; and `_check_order` and `check`, the
  crawl-check preview, where it forecasts the picks of a refill. `_seed_turn` and `_seed_owed` are not changed.
- `engine/kb/crawlapprove.py`: the summary sentences on later stalled refills and on a refill's rows.
- `engine/tests/test_discover.py`: the tests of the later stalled refill's seed-only rule are changed to the new rule, each named in
  the Result with what changed: `test_a_later_stalled_refill_searches_the_seed_side_only`,
  `test_a_later_stalled_refill_with_no_seed_side_asks_nothing`,
  `test_a_later_stalled_refill_does_not_count_in_the_days_split_between_seed_and_agent_searches`; a test of the seed's share or of
  the preview that asserts a refill ended at its rows before any agent search is changed the same way and named; the others stay as
  they are; new tests.
- `engine/tests/test_crawlrefill.py`, `engine/tests/test_crawlapprove.py`.
- `docs/specs/crawl-topics.md`: When a refill runs ("after the day's first for the seed side only", and "a stalled refill adds at most
  `queue_high` rows"), and At each refill (step 3, the refill stops when `queue_high` rows are queued).
- `docs/specs/population.md`: A small queue, refilled as needed (the later stalled refills, and the refill that stops at
  `queue_high`).
- `engine/README.md`: Serving a request.
**Steps:**
1. Write the tests first and see them fail: a later stalled refill with an outstanding topic, whose next search is not owed to the
   seed side, searches it and bumps `topic_searches`;
   a seed search with more finds than the refill's rows stores rows only up to them; a day's first refill whose seed search reached
   its rows goes on to one agent search, which adds at most `queue_high` rows, and then ends; a refill whose agent search
   reached its rows ends there; a refill whose next search is owed to the seed side ends at its rows as today; at `seed_share` 1 every
   search is the seed side's and no agent topic is searched for the queue while the seed side has a topic, and with no seed-side topic
   the outstanding topic is searched, as today; a refill that made a new-topic search makes no further agent
   search past its rows; an agent pick that asks no source leaves the condition unmet, and the next slot is tried; the extra search stays within the slots, `queued_total` (a refill at the cap ends) and a stop; over a day of
   refills the seed side's share holds as the current tests state it; a refill with no outstanding topic searches the seed side as
   today; a later stalled refill with no seed side searches the outstanding topic and walks no citations, as today; a later stalled
   refill with seed topics, outstanding topics and citations to walk gives the walk the part `_seed_owed` forecasts with the agents in
   it, the same as a day's first refill in the same state.
2. Let a stalled refill after the day's first serve the outstanding topics, and drop the `extra` count, so that its searches count.
   Keep the citation walk's condition, reading a later stalled refill where it read `extra`.
3. Keep the two uses of the row target apart. Within a search, rows stop being stored when the refill's rows are reached, as
   today, for a seed search and an agent search alike. Before the next search, the loop ends when the rows are reached, except that
   it starts one search for an outstanding topic when none that counts was made in the refill (new-topic searches included) and the
   next search is not the seed side's; a pick that asks no source (a query skipped, or a later page that no source that is on takes)
   does not meet the condition, and the refill may use its next slot for another outstanding topic; that search stores rows until the refill's rows plus `queue_high` are reached, so it adds at most
   `queue_high` rows, and no search starts after it. Bring `_check_order` and `check` to the same rule.
4. Update the approval summary, the spec paragraphs, the README and the docstrings.
**Verification:** from the worktree root, `KB_CONFIG_DIR=<empty config> <venv python> -W error::ResourceWarning -m unittest
engine.tests.test_discover engine.tests.test_crawlrefill engine.tests.test_crawlapprove engine.tests.test_topiccursor`.
**Evidence:** the one local commit, with the trailer `Plan: 2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill#B`.

## Verification for the plan as a whole

Increment A's verification is rerun after Increment B, because B changes the code around the same calls in `kb/discover.py`; B's
line holds A's modules. After the copy to `main`, the same four modules are run once in `main`, and `python3 -m kb crawl-status` is
read from `engine/`. After the owner's new approval, the log of the next stalled refills is read for searches of outstanding agent
topics and their held rows. No wider run: `discover.fill` is called only by `kb/crawlrefill.py`, whose tests are in the list.

## Risks and sensitive actions

- **More rows a refill**: a refill whose seed search reached its rows makes one agent search more, at most `queue_high` rows past
  its target (about 25 to 30 in the log), within `queued_total`.
- **More of the refill's slots are used**: a refill whose rows are held makes up to 3 searches where today one search usually fills
  it, and each source keeps its own pace, daily caps and refusal rules. The most a day from stalled refills stays 36.
- **A topic whose finds are all at a stuck site never goes unserved by its streak**: it stays outstanding until it loads, is
  fulfilled or expires (30 days). It takes agent searches all that time, keeps its place under `max_outstanding`, `max_per_project`
  and its project's backlog, and lowers the measured finish rate, which tightens that project's adds. Each of its searches still asks
  Wikipedia's search API, at the host whose pages are refused, for rows that are held. The owner may remove such a topic.
- **A topic whose searches find only rows already seen can go unserved within one refill**, as the rule says, instead of over days.
- **Held candidates are lost for a while**, until the topic's cursor goes round its queries and pages.
- **The crawl is off** from the copy to `main` until the owner approves it again.

## Review record

### Plan review

- `reviewer` agent, 1 exchange of the cap of 6, on the first draft. One blocking finding, applied: (F1) the share rounded down gave
  the seed side the first search of every fifth refill, against the plan's own criteria; put to the owner, who chose the seed's owed
  search in the same refill, after the agent's, with the share kept. Also applied: (F2) the existing tests of the old rules are named;
  (F3, F4) the summary sentences, spec places, comments and docstrings that state the two rules, and the crawl-check preview, are
  added to the affected areas; (F5) the citation walk keeps today's condition; (F6) the comparison of searches a day is corrected;
  (F7) a topic can now go unserved within one refill; (F8) the guarantee is stated after a refill that searches for the queue, with new
  topics' searches made up at the next; (F9) the verification lines name `test_crawlrefill` and `test_crawlapprove`; (F10) the third
  value of `new_rows` is named and others are refused; and the security note, the effect on the bound and the requests to
  Wikipedia's search, is in the risks. None rejected.
- Codex (`peer-review`, model reported as gpt-6.1-terra), round 1 of a bound of 3: two major findings, both applied. (R1-F1) a deficit
  larger than the refill's slots could not be made up: the seed side's owed searches now run past the slots until none is owed,
  within `MAX_PICKS`, `queued_total`, a stop, the sources on and a seed side with a topic, and a refill cut short leaves the rest to
  the next, with tests for both. (R1-F2) the order gave the seed side the first search of a refill that began with a deficit: the
  refill's first search is now always an agent topic's when one is outstanding, and the seed's owed searches follow.
- Codex, round 2 of 3: one major finding, applied. (R2-F1) at `seed_share` 1, which the plan keys accept, no number of seed searches
  makes up for an agent's: the agent has the refill's first search only when the seed searches it would then owe can all be made
  within `MAX_PICKS` less one, so at `seed_share` 1 every search is the seed's, as today, with tests at 1 and near it.
- Codex, round 3 of 3: four major findings on the make-up rule: the check on the first search only, a share of 1 after a new-topic
  search, the first-search promise no longer unconditional, and the rows past `queue_high` left implicit. The review was at its bound;
  reported to the owner. On the recommendation that followed, the owner chose a simpler order, which removes the make-up rule and the
  first three: the seed side's turn is as today, and the refill's rows do not end it before one agent search unless the seed side is
  owed the next. The fourth is applied: the rows past `queue_high` are stated in the scope, the risks and the two specs' places.
- The owner allowed one more round (bound 4, ceiling 5). Codex, round 4 of 4: three major findings and one minor, all applied.
  (R4-F1) the row target's two uses are kept apart: rows stop being stored at the target within a search, and the one extra agent
  search stores at most `queue_high` rows more, with no search after it. (R4-F2) criterion 1 now follows criterion 2's rule, with every
  search it makes counted. (R4-F3) the order and its spec words are unchanged, the floor reserved before the agents as the specs have
  read the decision since 2026-12-05, so no decision is superseded, and the new-topic search is unchanged. (R4-F4) a search that held a
  new row and queued none leaves the streak whatever else it found, with a test of the mixed case.
- The owner allowed the last round (bound 5, the ceiling). Codex, round 5 of 5: three major findings and one minor, all applied as
  precision, with no change of design. (R5-F1) the share of 1 gives the seed every search only while it has a topic, and with none the
  outstanding topic is searched, as today. (R5-F2) later stalled refills work out the walk's part as the day's first does, with a
  test. (R5-F3) the agent search that meets the condition is one that counts, a query asked of a source, and a pick that asks none
  leaves it unmet. (R5-F4) the streak rule is worded as criterion 4 throughout. The review did not converge and has no round left.

## Deferred work

- Getting more pages from Wikipedia: the owner's decision, as the plan of 2026-12-16 recorded.

## Result

### Increment A

Built in the worktree `agentrefill`:
- `discover.fill` passes the stuck-site hold for every row of a topic search, so an outstanding agent topic's rows are held back as a
  seed search's are.
- Each search counts the rows it held. A search that queued no row and held at least one passes `topiccursor.HELD` to
  `advance`, which leaves the streak.
- `advance` takes only `True`, `False` or `"held"` and refuses anything else before it changes the cursor.
- Wording updated to the new rule: the approval summary's hold and unserved sentences, the docstrings in `discover`, `topicloaded`
  and `crawlrefill`, the comments of `site_backlog` and `unserved_after` (`crawlplan`, the plan block of `population.md`), the two
  specs' paragraphs and acceptance item 5, and the README.

Tests:
- `test_an_outstanding_agent_topic_is_not_held_back` was replaced by six tests in `SiteBacklogTest`:
  - held at a stopped site and at a backlog, each with the held line;
  - the streak after a search with only held rows, after one with a held row and a row already seen, after one that queued a row,
    and after one with nothing new.
- Two tests in `test_topiccursor`: the held value counts a search and leaves the streak, and other values are refused.
- Two assertions in `test_crawlapprove`.
- Against the committed `discover.py`, the four new tests of the hold and the streak failed; the two cursor tests failed against the
  old `advance`.

Verification, from the worktree root:
- `KB_CONFIG_DIR=<empty config> <venv python> -W error::ResourceWarning -m unittest engine.tests.test_discover
  engine.tests.test_topiccursor engine.tests.test_crawlrefill engine.tests.test_crawlapprove`: 593 tests, OK, before and after the
  review's fixes.
- `engine.tests.test_crawlplan` was also run, because a comment in `crawlplan.py` changed: 80 tests, OK.

Review: `reviewer` agent, 1 exchange, no blocking finding.
- Applied:
  - (F2) acceptance item 5 now says a held search neither counts nor breaks the run, as the code does;
  - (F4) the test class's docstring states the new rule;
  - (F5) the backlog test asserts the held line;
  - (F6) `discover` uses `topiccursor.HELD`, and the key comments of `unserved_after` name the exception.
- Not done, with reasons:
  - (F1) no test that an open-copy row at a stuck site is still queued. Open-copy rows and requested-work rows never pass through
    `discover.fill`: `crawlcopies` and `crawlworks` call `crawlqueue.enqueue` with no hold, and this increment does not touch them. A
    test would sit in their modules, outside this increment's verification line.
  - (F3) a side effect the plan does not state, left for the owner: an outstanding topic whose rows at other sites were all taken and
    none kept, and whose other finds are held at a stuck site, now goes unserved by the rows-of-life rule. Before, its rows waiting at
    the stuck site kept it outstanding.

### Increment B

Built in the worktree `agentrefill`, on Increment A:
- `discover.fill`: every refill serves the outstanding topics (`served = out`), a later stalled refill too.
- The `extra` state is gone, so a later stalled refill's searches count in `topic_searches` and `seed_searches`. A local `later`
  takes its place in the citation walk's condition, which is otherwise unchanged. A later refill's walk part is computed with the
  outstanding topics, as the first refill's is.
- Each refill counts its counted searches of outstanding topics, new-topic searches included. The loop checks the rows after it
  knows whose turn the next search is. When the rows are reached with no such search made, the next turn not the seed side's, and
  some topic rows in the refill, it makes one agent search. That search stores at most `queue_high` rows past the rows. A pick that
  asks no source leaves the condition for the next slot.
- `_seed_turn`, `_seed_owed`, `_slots` and `_rows_wanted` are unchanged.
- `_check_order` and `check`: no code change, a docstring note only. The preview takes every slot and from fresh cursors every
  outstanding topic is new and searched first, so the rule never fires there. Its `rows` still shows `queue_high` and not the up to
  `queue_high` more.
- Wording: the approval summary (the Refill sentence and the Requests sentence), the `queue_high` key comments (`discover`, the plan
  block of `population.md`), the `fill` docstring, `crawl-topics.md` (When a refill runs; At each refill, step 3),
  `population.md` (A small queue, refilled as needed), and the README (Serving a request).

Tests (`SmallQueueTest`):
- Changed to the new rule:
  - `test_a_later_stalled_refill_searches_the_seed_side_only` became `test_a_later_stalled_refill_searches_an_outstanding_topic`:
    the topic is searched again.
  - `test_a_later_stalled_refill_with_no_seed_side_asks_nothing` became
    `test_a_later_stalled_refill_with_no_seed_side_searches_the_outstanding_topic`.
  - `test_a_later_stalled_refill_does_not_count_in_the_days_split_between_seed_and_agent_searches` became
    `test_a_later_stalled_refill_counts_in_the_days_split_between_seed_and_agent_searches`: the day's counts go to (2, 1).
- No share or preview test asserted a refill that ended at its rows before an agent search; none was changed.
- New tests:
  - one agent search after a seed search that reached the rows, then the end;
  - at most `queue_high` rows past the rows;
  - an agent search that reaches the rows ends the refill;
  - a next search owed to the seed ends at the rows;
  - `seed_share` 1, with and without a seed topic;
  - a new-topic search leaves no agent search past the rows;
  - an agent pick that asks no source (a skipped query) leaves the next slots to try;
  - within the slots;
  - within `queued_total`;
  - a later refill walks as a first one does.
- Against Increment A's `discover.py` (commit 101a68d), 8 of the new tests failed. The walk test at first passed on the old code
  (one kept work). It was given four kept works, and then failed on the old code and passed on the new.

Verification, from the worktree root:
- `KB_CONFIG_DIR=<empty config> <venv python> -W error::ResourceWarning -m unittest engine.tests.test_discover
  engine.tests.test_crawlrefill engine.tests.test_crawlapprove engine.tests.test_topiccursor`: 615 tests, OK, before and after the
  review's fixes.

Review: `reviewer` agent, 1 exchange, no blocking finding.
- Applied:
  - (F3) a refill whose rows all go to the citation walk makes no agent search past them, as before;
  - (F4) the Requests sentence and the `queue_high` key comments name the one search past the rows;
  - (F5) this Result.
- Recorded, not changed:
  - (F1) the loop's condition counts a search a source answered, where the spec's definition of a search is one asked of a source.
    The reviewer traced the cases (every source refusing, a GitHub skip, a refused new-topic search) and found no path where a
    second asking search starts after the extra one.
  - (F2) the preview, as above.
  - (F6) no test of the other kind of pick that asks no source (a later page that no source that is on takes); the share over a day
    is held by the existing tests of low refills.
