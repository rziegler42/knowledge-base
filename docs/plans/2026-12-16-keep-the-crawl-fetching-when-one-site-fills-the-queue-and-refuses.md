# Keep the crawl fetching when one site fills the queue and refuses

Status: Completed
Created: 2026-12-16
Candidate: none (a correction that follows from a finding in the live crawl of 2026-12-16; the owner asked for this plan)
Specs: population.md, crawl-topics.md

## Goal

On 2026-12-16 the crawl ran all day and made two fetches in the five hours after 15:00 UTC, with 32 of its 200 daily fetches unused and
373 rows queued:

- 348 of the queued rows were at `wikipedia.org`, which answered HTTP 429 three times at 05:02 to 05:04 UTC and was stopped for the day.
  It was stopped by three 429s on every day from 2026-12-09 to 2026-12-16 except 2026-12-15, whose log has no line naming it, after 2 to
  27 pages fetched. Rows there have waited since 2026-11-22.
- The other 25 rows waited for a retry time later that night or the next day.
- Discovery answered `the queue holds enough` at every run, because it counts queued rows against `queue_low` (10). The refill for a queue
  whose rows cannot be taken (plan `2026-11-22-keep-the-crawl-moving-refill-for-takeable-rows-and-set-aside-books-that-overflow`) is made
  once a crawl day, and that day's had been used.
- Rows were still queued at the stopped site (6 at 13:11 UTC, eight hours after it was stopped; which kind of search made them was not
  established).

Evidence: `candidates.sqlite` read with `mode=ro` and the crawl's log files of 2026-12-09 to 2026-12-16, Python 3.15.0, at commit `e467bc0`.

When this plan is done, a queue that is full of rows nobody can fetch is refilled again during the day, at a bounded rate, from the seed
side (the seed topics and the agent topics that are not outstanding), and searches for the seed side add no rows at the site that is stuck.

## Scope

- When a refill for too few takeable rows may run: the day's first as today, and further ones after a gap, up to a daily cap. The further
  ones search the seed side only.
- What a search for the seed side queues: no new rows at a site that is stopped for the day or already holds many queued rows. This
  includes citation wandering.
- The approval summary, the two specs, the engine README, the docstrings that say "once a day" and the tests.

## Non-goals

- Any change to how Wikipedia is asked: the user agent, the endpoint, the pace or the rule that three refusals stop a site for the day. See
  Deferred work; that is a decision for the owner.
- Removing or re-ordering rows already queued, the 348 included.
- Rows that `crawlcopies` queues for another open copy of a refused paper: they are not held back.
- Which sources a refill asks. Wikipedia's search is still asked while its pages are refused; its seed-side results at that site are not
  queued.
- Any change to the daily fetch ceiling, `queue_low`, `queue_high`, `queued_per_domain` or the owner's plan file.

## Assumptions and constraints

- The once-a-day rule of 2026-11-22 was chosen because every refill of a day asked the same queries. Since
  `2026-12-05-serve-agent-topics-first-from-a-small-queue` each topic has a cursor and a refill asks its next query or page, so that reason
  no longer holds. What still needs a bound is the number of requests to outside sources: runs start about every five minutes.
- The plan of 2026-11-22 left a stopped site's candidates in discovery, as good candidates for the next day. That holds for a site that
  clears its rows the next day. It does not hold for one that gives a few pages a day against hundreds queued, which is why new rows are
  held back by the size of the site's backlog as well as by the stop.
- An outstanding agent topic is searched first and is unserved after `unserved_after` searches that queue nothing new. So its rows are
  never held back, and it gets no additional searches from this plan: if it did, its rows could fill each new refill at the stuck site and
  its tries could run out within hours.
- A plan file without the new keys reads their defaults, so the owner's file needs no edit. The owner sees the values in the approval
  summary.
- Editing `engine/kb` voids the crawl approval. Both increments are built and reviewed in a worktree and copied to `main` in one step, so
  the owner approves once.

## Completion criteria

1. With `queue_low` or more rows queued and fewer than `queue_low` takeable, a refill runs again in the same crawl day once the gap has
   passed, and not before it, and not past the daily cap. Every such refill after the day's first searches the seed side only.
2. A search for a seed topic or an agent topic that is not outstanding, and a citation walk, queue no row at a site that is stopped for
   the day or that already holds `site_backlog` queued rows or more; rows at other sites from the same search are queued as before.
3. A search for an outstanding agent topic queues what it queues today.
4. The approval summary and both specs state the two rules and their numbers.

## Increments

### Increment A — Do not queue more seed-side rows at a site that is stuck

**Outcome:** criteria 2 and 3.
**Dependencies:** none.
**Affected areas:** `engine/kb/discover.py`, `engine/kb/crawlqueue.py`, `engine/kb/crawlrefill.py`, `engine/kb/crawlplan.py`,
`engine/kb/crawlapprove.py`, their tests, `docs/specs/population.md`, `docs/specs/crawl-topics.md` (the keys table), `engine/README.md`.
**Steps:**
1. Read how a search's candidates and a citation walk's reach `crawlqueue`, and who counts "queued nothing new". If an outstanding agent
   topic cannot be told apart at that point, stop and report.
2. Tests first, seen failing: a seed search with results at a stopped site and at another queues only the second; a site with
   `site_backlog` queued rows gets no new seed rows and a site with one fewer does; a finished agent topic is treated as seed; an
   outstanding one is not held back; a held-back row is logged with a fixed reason and is not recorded as rejected; a cited work with a
   held-back row is not marked walked; a queue at `queued_total` still ends the refill's asking.
3. Add the key `site_backlog` under `[limits]`, default 40.
4. Give `fill` the rule as a function made in `crawlrefill`, as `stalled` is: `fill` has neither `domain_refusals` nor the plan's timezone,
   and the stop is read by the crawl day with `crawlguard`. A row's site is found as `crawlqueue` finds it. The check comes after the
   check against `queued_total` and is not a key of `enqueue`'s `limits`.
5. Say it in the approval summary, the specs and the engine README.

**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_discover engine.tests.test_crawlqueue engine.tests.test_crawlrefill engine.tests.test_crawlplan engine.tests.test_crawlapprove engine.tests.test_crawltopics engine.tests.test_crawlsoak`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-keep-the-crawl-fetching-when-one-site-fills-the-queue-and-refuses#A`.

### Increment B — Refill again while too little can be fetched

**Outcome:** criteria 1 and 4.
**Dependencies:** A, so that the added refills do not feed the stuck site.
**Affected areas:** `engine/kb/crawlstate.py`, `engine/kb/crawlrefill.py`, `engine/kb/crawlplan.py`, `engine/kb/discover.py`,
`engine/kb/crawlapprove.py`, `engine/kb/crawlstatus.py`, their tests, `docs/specs/population.md` (the plan-file block, the `queue_low`
comment, the stalled refill and the sentence that it is not tried again that day), `docs/specs/crawl-topics.md` ("When a refill runs" and
the keys table), `engine/README.md`.
**Steps:**
1. Tests first, seen failing: a second claim is refused inside the gap and allowed after it; the cap holds; both reset at the crawl day
   of the plan's timezone and not at UTC midnight; a stored time later than now does not hold refills off; enough takeable rows means no
   refill and no claim; two runs claiming at once get one claim; the day's first stalled refill searches outstanding agent topics as
   today and a later one searches none of them; with outstanding topics and no seed side, a later one asks nothing.
2. Add the keys `stalled_refill_gap_min` (default 60) and `stalled_refills_per_day` (default 12) under `[limits]`.
3. Make the claim check both in one transaction: the day's count against the cap, and the time of the last claim against the gap. The
   time is kept in the day's counters, and `crawl-status` does not list it as a count. The claim says whether it is the day's first.
4. Replace "once a day" in the approval summary, the specs and the docstrings of `crawlrefill`, `discover` and `crawlstate`, and say the
   rule in the engine README.

**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_crawlstate engine.tests.test_discover engine.tests.test_crawlrefill engine.tests.test_crawlplan engine.tests.test_crawlapprove engine.tests.test_crawlstatus engine.tests.test_crawlsoak`
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-16-keep-the-crawl-fetching-when-one-site-fills-the-queue-and-refuses#B`.

## Verification for the plan as a whole

Each increment's recorded verification stands. B changes files A tested, so A's modules that B does not already run (`test_crawlqueue`,
`test_crawltopics`) are rerun once after B. After the owner re-approves the crawl, read `crawl-status` and the day's log once, to confirm
runs are not refused; whether fetches per day go up shows over the following days and is not a condition of completion. When the plan is
completed, drop the todo item `keep-the-crawl-fetching-when-one-site-fills-the-queue-and-re`, which it implements.

## Risks and sensitive actions

- **More requests to outside sources.** A stuck queue can now cause up to 12 refills a day where it caused one, each sending seed topic
  words to the sources (OpenAlex with the owner's key). GitHub and LangSearch have daily caps of their own; OpenAlex, arXiv and Wikipedia's
  search do not, and for them the bound is the 12 refills, the request gaps and the source turning itself off when it refuses. A healthy
  queue causes no extra refills.
- **More rows from other sites means more books**, up to the existing daily fetch, card and filing ceilings, so `filed_total` (4,500) may
  be reached sooner.
- **A held-back candidate may not come back soon**, because the topic's cursor moves on to its next query or page. For a site that is
  stopped for one bad day this loses some good rows for a while.
- **If only agent topics could fill the gap, nothing changes**: they get the same one stalled refill a day as today.
- **The crawl is off** from the copy to `main` until the owner approves it again.

## Review record

- `reviewer` agent, 1 exchange, on the first draft: one blocking finding, applied. (1, blocking) exempt agent-topic rows could fill each
  added refill at the stuck site: the added refills now search the seed side only. Also applied: (2) the stop is read through a function
  made in `crawlrefill`; (3) citation walks are held back without being marked walked, and `crawlcopies` is named as not held back; (4)
  where the check sits against `queued_total` and `limits`; (5) where the claim's time is kept, `crawl-status`, and a clock set back; (6)
  the unserved tries, closed by (1); (7) which sources have daily caps; (8) the spec places and docstrings. None rejected.
- Codex (`peer-review`, model reported as gpt-5.6-terra), round 1 of a bound of 3, on the revised plan: converged, no findings.

## Deferred work

- **Getting more out of Wikipedia: needs the owner's decision.** Its pages are fetched with the browser user agent the owner chose, and are
  refused with 429 after a few pages. Its search API, asked with the engine's generic agent 15 seconds apart, has no refusal in the same
  eight days of logs. That does not show the agent is the cause. Options differ in what they commit to: honour `Retry-After` or rest a
  refusing site for hours instead of the day (inside the current rules); fetch articles through Wikimedia's API with the generic agent
  (changes how a site that refused is asked, which `shelf.md` and the Wikipedia source currently rule out as a workaround, and Wikimedia
  asks for contact details, which the owner does not send); or load articles from Wikimedia's published dumps.

## Result

### Increment A

Built: `site_backlog` (40) and the hold in `crawlqueue.enqueue`, given by discovery for seed-side searches and citation walks, with the
day's stopped sites passed in from `crawlrefill`. Held-back rows are one log line per refill with a count.

Verification: the seven modules the increment names, 696 tests, OK. The new tests failed before the code. The soak's plan sets
`site_backlog = 400`, its own `queued_per_domain`: with the default its bound on log size failed.

Review: `reviewer` agent, one exchange. One blocking finding, applied: the held-back log line was of a kind the run log caps. Also applied:
the hold is asked before the per-site cap, and the approval summary names citation walks. Left as is: a kept work with a citation at a
site that stays stuck is walked again at each refill and can hold up the works behind it; and a queue under `queue_low` whose results are
mostly at a stopped site is refilled at every run, as a low queue already is when its results are duplicates.

### Increment B

Built: `stalled_refill_gap_min` (60) and `stalled_refills_per_day` (12), the claim that checks both and says whether it is the day's first,
and seed-side-only searching for the later ones. `crawl-status` leaves out the stored time of the last claim.

Verification: the modules the increment names, with `test_crawlqueue` and `test_crawltopics` rerun for the plan as a whole, 1,166 tests, OK.
The new tests failed before the code. Not run against the live crawl.

Review: `reviewer` agent, one exchange, no blocking finding, all three applied: the added searches do not count in the day's split between
seed and agent searches, an added refill with no seed side walks no citations, and a README sentence.
