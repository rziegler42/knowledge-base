# Serve agent topics first, from a small queue, within a backlog of a few days

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-05

Supersedes `2026-12-04-agents-add-crawl-topics-within-a-bound` in its second point (one global limit on topics added per period)
and in the fixed share of the topic queries that it lets agent topics take. Its other points stand.

## Context

The decision of 2026-12-04 let an agent in a project session add a crawl topic within one global limit per period (5 in any 7 days),
and gave agent topics a fixed share (0.2) of each refill's topic queries. It was built and approved on 2026-12-04.

On 2026-12-04 and 5 the cribbage project added five topics, and the limit was used up for a week. On 2026-12-05 none of them had a
single queue row. Discovery searches only when fewer than `queue_low` (300) rows are queued, and one refill adds up to
`discover_target` (800) rows. The queue held about 1,190 rows found from the seed topics. The crawl fetches about 150 books a day, so
the queue would not fall below 300 until about 2026-12-11. The topics' text had not been sent anywhere.

The owner's view, in the brainstorm of 2026-12-05:
- the queue is too large;
- a new topic should not wait a week;
- a researcher's request is a sign of need that matters more than the seed topics, filling shelves or exploring;
- an agent may have many ideas during a project's design phase and few later, so a small count of topics per week is too limited;
- the danger to guard against is an agent adding so much that the crawl would take months to catch up.

## Decision

Decided by the owner in the brainstorm of 2026-12-05. The design is `docs/specs/crawl-topics.md` and `docs/specs/population.md`.

1. **The queue is small and refilled as needed**, between a low and a high that the crawl plan sets.
2. **Agent topics come first** at each refill and in the fetch order, ahead of the seed topics and exploring. **The seed topics keep
   a small guaranteed share.**
3. **An agent topic is loaded when its books are available to a researcher**, anywhere in the library, whoever fetched them.
   "Loaded" is measured, not a fixed number of books: the topic is tested with questions, and it is loaded when the library answers
   each of them closely enough. The closeness starts as a guess and is set later from measurements.
4. **A topic the crawl cannot serve is kept, and its priority decays.**
5. **The bound on agents is the time to catch up, not a count per period:** an add is refused when the estimated backlog of agent
   topics would pass a few days (3).
6. **Every limit is a key of the crawl plan, and all of them stay under the plan's approval.**

The agent proposed these parts. The spec marks them as the builder's, and the owner accepts them with this record:
- a refill searches only enough topics to reach the high;
- topics become eligible at the next refill instead of the next day;
- the test questions come from the query model;
- a topic is unserved after a set number of searches that found nothing usable;
- the backlog is estimated from the measured rate at which agent topics are finished;
- a hard backstop of topics in all and per project.

## Alternatives considered

- **Keep the large queue and lower `queue_low`.** Rejected: a refill would still add hundreds of rows that new topics wait behind.
- **Keep a count of adds per period, and raise it.** Rejected by the owner: an agent's ideas come in bursts during a design phase, so
  any count small enough to stop a runaway is too small for a burst.
- **A count of topics outstanding, freed when a topic is loaded.** Considered first in the brainstorm. Rejected for the time bound,
  because the owner's worry is the wait, and a count does not follow how fast the crawl serves.
- **Loaded after a fixed number of books.** Rejected by the owner: a narrow topic needs one or two books and a broad one many.
- **Free a topic's slot only when it is loaded.** Rejected: a topic the sources cannot serve would hold its slot for good.
- **Agent topics keep a fixed share, as decided on 2026-12-04.** Rejected by the owner: a request shows a need, and the seed does not.
- **Some limits outside the approval, so they can be tuned without approving again.** Rejected by the owner: every limit stays under
  the approval.

## Consequences

- A new agent topic is searched at the next refill, within hours, and its books are fetched before seed books.
- The seed topics get fewer searches while agents have topics outstanding, never fewer than the guaranteed share.
- The rate at which the crawl searches rises: refills come every few hours instead of once a week, each smaller. The sources' pacing
  and daily limits are unchanged.
- Agent-written text now steers most of the crawl when agents are busy. It passes the same checks before it is stored, and every
  fetched book passes the same lists, scans and judge.
- New text derived from an agent topic, its test questions, is made by the query model on `ned` and embedded by the embedding model
  there.
- "Loaded" depends on card vectors, which are built in the idle window, so a topic is seen as loaded some time after its books arrive.
- Whether 0.70 is the right closeness is unknown until it is measured.
- `kb/crawltopics.py` (the day's quota), `kb/discover.py` (the refill), `kb/crawlstate.py` (the fetch order), `kb/agenttopics.py` (the
  bound) and `kb/crawlstatus.py` change, and the owner approves the crawl again.

## Evidence

Read on 2026-12-05 at commit `124f515`, with read-only scripts over the crawl's log, queue and indexes:
- discovery logged "the queue holds enough" at each of its 18 tries since 00:00 UTC, and added no row;
- the queue held 1,189 queued rows, and no row named an agent topic;
- in the logs of the last 8 days, a run that fetched took a median of 4 books (at most 6), and about 150 were fetched a day;
- the two refills of 2026-12-02 took about 50 minutes each, from the start of the run to its first fetch, and added 709 and 166 rows;
- the approved plan sets `queue_low = 300` and `discover_target = 800`.
