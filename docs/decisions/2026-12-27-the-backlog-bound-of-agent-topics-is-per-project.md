# The backlog bound of agent topics is per project, under a ceiling over all projects

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-27

Supersedes `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days` in its point 5 (one backlog of a few days, counted over the
agent topics of every project) and in the size of the hard backstop of topics in all, which that record accepted as the builder's.
Its other points stand.

## Context

The decision of 2026-12-05 bounds agent topics by the time to catch up: an add is refused when the estimated backlog of agent topics
would pass `backlog_days` (3). The backlog is counted over every project's outstanding topics. A hard backstop holds whatever the rate
says: `max_outstanding` (30) outstanding topics in all, and `max_per_project` (15) from one project.

On 2026-12-27 the sc2bot project could add no topic. Fifteen agent topics were outstanding: 7 from cribbage, 4 from home and 4 from
sc2bot. Few topics are counted as finished, since a topic is loaded only when the library answers each of its test questions, so the
rate sat at its floor, `start_rate` (5 a day). 15 topics at 5 a day is 3 days, the horizon. So one global place of 15 topics was
shared by every project, and the topics of one project held the others back. The backstop of 30 was not reached.

The owner's view, on 2026-12-27: the bound should be per project rather than global, with the ceiling over all projects kept as an
item the crawl plan sets.

## Decision

Decided by the owner on 2026-12-27.

1. **The backlog is counted per project.** An add, or a renewal that makes a topic outstanding again, is refused when the backlog of
   that project's own outstanding topics, with it, would pass `backlog_days`. Other projects' topics do not count against it.
2. **A ceiling over all projects stays, as a key of the crawl plan** (`max_outstanding`), under the plan's approval. Its default
   rises from 30 to 60.

The agent proposed these parts, and the owner accepts them with this record:
- the rate in the backlog stays the crawl's rate over all projects: the topics finished a day, with the same floor, `start_rate`,
  and the same cap, `max_outstanding` over `backlog_days`. It measures how fast the crawl serves, which every project shares;
- `max_per_project` stays as a key of the crawl plan, with its default of 15, as a backstop for one project that holds whatever the
  rate says;
- the default of `max_live`, the live agent topics the crawl reads, rises from 60 to 120, so that it stays above the ceiling and
  finished topics keep room.

## Alternatives considered

- **Raise `backlog_days` or `start_rate` in the crawl plan, and keep one backlog.** Needs no code. Rejected by the owner: the bound
  stays shared, so one busy project can still fill it and shut the others out.
- **Count each project's rate from its own finished topics.** Rejected: a project's few finished topics make a noisy rate, and the
  crawl's speed is shared by every project, so the rate over all projects is the better estimate of how fast any topic is served.
- **No ceiling over all projects.** Rejected: with many projects, the topics outstanding could grow without limit, and the guard
  against a crawl that takes months to catch up would be gone.

## Consequences

- One project's topics no longer hold another's back. At the floor rate, each project may have 15 topics outstanding, and the
  ceiling of 60 is reached by four busy projects.
- The wait for a new topic now grows with the number of busy projects: 45 topics outstanding at 5 a day is about 9 days, over the
  horizon of 3 that the record of 2026-12-05 set for the crawl as a whole. The horizon now bounds a project's own wait behind its own
  topics, not the crawl's total backlog; the ceiling bounds the total.
- The limits that follow `max_outstanding` follow its new default: the cap on the rate (20 a day at the defaults), the topics marked
  fulfilled in any 24 hours, and the new-topic searches a day outside the refill (60). The last of these doubles the searches a busy
  day may send out at the defaults.
- A crawl plan file that sets `max_outstanding` or `max_live` itself keeps its own values; the owner changes them there.
- `kb/agenttopics.py` (the bound and the backlog it reports), `kb/crawlplan.py` (the defaults), `kb/crawlapprove.py` (the text the
  owner approves) and `kb/crawlstatus.py` change, and the owner approves the crawl again.

## Evidence

Read on 2026-12-27 at commit `9479bce`, with the engine's own read-only commands:
- `kb crawl-topic list`: 15 live outstanding agent topics, 7 from cribbage, 4 from home and 4 from sc2bot, and 4 live fulfilled ones;
- `kb crawl-status`, its `topics.backlog`: outstanding 15, rate 5.0, days 3.0, `backlog_days` 3, `max_outstanding` 30,
  `max_per_project` 15, `at_start_rate` true;
- `kb/agenttopics.py` at that commit, `_check_room`: the backlog is the count of all outstanding topics, with the new one, over the
  rate, and it is compared with `backlog_days`.

Conclusion: the add was refused by the shared backlog at 15 topics, not by the backstop of 30.
