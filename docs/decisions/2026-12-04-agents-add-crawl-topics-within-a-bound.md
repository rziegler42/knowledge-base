# Agents add crawl topics within a bound, and topic weights fall as a field fills

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-04

## Context

The unattended crawl finds books only from topics (`docs/specs/population.md`, "The crawl plan"). They are the owner's 118 topics,
approved on 2026-11-16, kept in a private file, and covered byte for byte by the digest of the crawl approval. A change to the file
stops every run until the owner approves again at a terminal.

On 2026-12-04 the cribbage project searched the library twice. The library still held 1,971 books, as it had since 2 December. The
need it could not meet was a way to infer an opponent's hidden hand from their plays, and no topic pointed the crawl at it. The
owner said the topics were only meant as a seed to get the project moving. Whoever meets a gap like that, an agent in a project
session, has no way to point the crawl at it without the owner.

What constrains the choice:
- the approval must stay meaningful;
- topic text is sent outside, to the query model on `ned` and to OpenAlex, arXiv, Wikipedia and LangSearch;
- the owner wants no approval for each topic.

## Decision

Decided by the owner in the brainstorm of 2026-12-04. The design is `docs/specs/crawl-topics.md`.

1. **An agent in a project session may add a crawl topic without the owner's approval of that topic**, through a `kb` command, within
   a bound. The owner's topics file is a seed, and agent topics coexist with it.
2. **The bound is one global limit on topics added per period**, for the whole library and not per project. Often only one project
   uses the library. The limit and the other bounds are keys of the crawl plan, so the owner approves the bound once, with the plan.
3. **An agent never retires a topic and never sets a weight.** Only the owner removes a topic.
4. **Every topic's weight, seed or agent, falls by itself as its field fills, down to a floor**, so no topic reaches zero.

The agent proposed the following, and the owner approved them with the design:
- agent topics are kept outside the approval's digest;
- they share a fixed part of the topic queries;
- they expire unless renewed;
- the fall in weight is measured by novelty.

The spec marks these as the builder's.

## Alternatives considered

- **The owner approves each topic an agent proposes.** Rejected by the owner: it keeps the owner as the bottleneck that the seed was
  meant to remove.
- **Agents write their topics into the owner's topics file.** Rejected: each write would change the bytes the approval covers, and the
  crawl would stop until the owner approved again. A command that rewrites a hand-edited file can also lose the owner's edits.
- **A limit for each project.** Rejected by the owner: with one project using the library, it is the same as a global limit and adds
  nothing.
- **A rate limit alone.** Rejected: it bounds how fast topics arrive, not how many build up or how much of the crawl they take. The
  fixed share is what keeps the seed from being crowded out.
- **Agents lower a weight, or retire a topic, when a field is full.** Rejected by the owner: an agent sees only its own project's
  need. A measure of the library itself treats every topic the same way, with no session having to remember to do it.

## Consequences

- The crawl can follow the needs of project sessions within days, without the owner at the keyboard.
- What the crawl fetches is no longer fully listed in what the owner approved. The approval covers the bound, not each topic. The
  owner sees the agent topics in `crawl-status` and can remove any of them.
- Text written by an agent goes out as search words and to the query model. It is checked before it is stored, and the skill tells
  agents to name a field in general words, never a project, a person or anything private. A topic could still carry text that steers
  the query model. The queries it can produce are bounded, and every fetched book passes the same lists, scans and judge as any other.
- A seed topic's share falls as its field fills, so the owner's own interests get fewer queries over time, never fewer than the floor.
- `docs/specs/population.md` must change where it says the topics are only the owner's and approved with the plan. The weighting in
  `kb/crawltopics.py` changes from a weight per topic to a fixed share per part.

## Evidence

- No measurement yet. The cost and the thresholds of the novelty measure are to be measured on the library's kept books, by topic,
  as the first step of the plan.
- Facts read at commit `696afd1`, 2026-12-04:
  - the approval digest covers the plan, topics and allow files (`kb/crawlapprove.py`, `digest_of`; `docs/specs/population.md`);
  - each topic takes its section's weight (`kb/crawltopics.py`, `shares` and `quota`);
  - a queue row found from a topic carries it (`kb/discover.py`);
  - the library held 1,971 books, as reported by the cribbage session on 2026-12-04.
