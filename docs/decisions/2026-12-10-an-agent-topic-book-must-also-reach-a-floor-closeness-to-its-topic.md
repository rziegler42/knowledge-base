# A book of an agent topic must also reach a floor closeness to its own topic

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-10

Supersedes, for a book that an agent topic brought in, the first sentence of point 1 of
`2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`
("A book of an agent topic passes the judge in either of two ways"), so far as it lets a book pass by its shelf alone. The other points of that record stand, and so does its rule that a book passes by its topic.

## Context

The decision of 2026-12-06 lets a book of an agent topic pass the judge by a shelf of the library or by closeness to its topic. A book that passes by a shelf is not measured against its topic at all. The words of an agent topic, such as "teacher-student" or "explaining", then bring in pages that a shelf accepts for another reason: classroom and teacher-education pages, a monetary-policy article, a gamer personality study.

A sample of 200 of 228 books of 12 agent topics (`topic-sample`, 2026-12-10) found 9 kept books under a closeness of 0.45 to their topic, all of them off topic by the owner's reading, and 6 more between 0.45 and 0.50 that were mostly off topic. Above 0.50 the books were nearly all on topic or near it.

## Decision

1. **A book of an agent topic must reach a floor** of closeness to its own topic or one of its test questions, measured as the decision of 2026-12-06 measures it, whichever way a shelf would keep it. A book under the floor is weeded, with a reason that names its closeness and the floor. A book at or over the floor passes as before.
2. **The floor is a number in the crawl plan** (`topic_floor_closeness`, empty meaning off), part of what the owner approves. The owner sets it to **0.45**.
3. **The floor only weeds.** It never keeps a book, and it applies only to a row an agent topic brought in. A seed topic and any other row are judged as before.
4. **The rule is applied to books judged from now on.** Books already kept stay where they are; the owner decides separately what to do with them.

## Alternatives considered

- **Raise `topic_keep_closeness` or the shelf threshold.** Rejected: the first keeps more books, not fewer, and the second would cut seed topics' books too.
- **A floor of 0.50.** Rejected for now: it would also weed the one worth-keeping book in the 0.45 to 0.50 band of the sample, and the band 0.50 to 0.55 mixes good and bad books, so no line above 0.50 separates them.
- **No floor, and a fix per topic.** Rejected: the junk comes from the wording of many topics, and a per-topic fix does not reach the next topic an agent adds.

## Consequences

- Fewer off-topic books enter the library through agent topics; a book that is useful for another reason but far from its topic's wording, such as a book on an adjacent subject, is lost when it falls under 0.45.
- With the floor set, the judge embeds the topic's texts for a book a shelf keeps too, once a run for each topic, and a failed embedding defers the book like any other failed embedding of the judge.
- When the store of agent topics cannot be read, the floor is off for that run. `rejudge-rejected` does not apply the floor.
- The engine changes, so the crawl's approval is void until the owner approves the plan again with the floor set.

## Evidence

- Ran `engine/.venv/bin/python -m kb topic-sample --limit 200` on the owner's library on 2026-12-10 (12 agent topics, 228 books of which 200 were taken; embedding `qwen3-embedding:4b`) at `main` `5a30079`. Under 0.45: 18 books, 9 kept and 9 rejected, every kept one off topic. From 0.45 to 0.50: 8 books, 6 kept, mostly off topic. From 0.50 to 0.55: 12 kept, mixed. From 0.55 up: 162 books, 160 kept, nearly all on topic. The figures are the owner's, from a library that is not in the repository.
- The owner chose 0.45 after reading the sample, on 2026-12-10.
