# A held book goes to a shelf by its own closeness, and a topic keeps one shelf

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-07

Supersedes point 4 ("No duplicates") of `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`, and nothing else of it.

## Context

Point 4 of the decision of 2026-12-06 says that before it makes a shelf, the system looks for a shelf "that is near the books" and sends them there. As built, a group of books on `holding` went to a shelf when the mean of their vectors was near it.

On the first live pass (2026-12-07), three books of one calibration topic were on `holding`, because the judge had found no shelf near any of them:
- each scored from 0.412 to 0.449 against its nearest shelf, under the threshold of 0.45;
- the mean of their vectors scored 0.483 against `financial-distress-and-bankruptcy-prediction`.

Two of them were moved to that shelf, which none of them is about. The mean of vectors that agree with one another can be nearer a shelf than any of them is, so "near the books" read as "near their mean" sends books to a shelf that the judge has just said is not theirs.

The same point also left open where later books of a topic go once the system has made a shelf for it. A made shelf's vector is the embedding of its name and scope, not of its books, so its own topic's books can score under the threshold against it. They would then make a second shelf for the topic, which point 4 means to prevent.

## Decision

The owner's choices of 2026-12-07:

1. **A held book goes to an existing shelf only when the book itself is near it.** That shelf is either a home shelf of the schema or a shelf the system made for another topic. The mean of a group never sends books to a shelf.
2. **Once the system has made a shelf for an agent topic, every later book of that topic goes to it, however far it is.** If the topic somehow has two, the nearer one takes the book. A book with no topic never matches a made shelf.
3. **A topic makes at most one shelf in a pass.** Groups of one topic that become due together make one shelf.

The rest of the decision of 2026-12-06 stands: the holding shelf, the three triggers and the automatic making of shelves.

## Alternatives considered

- **Keep the mean, with a floor on each book** (for example, every book of the group at least 0.40 from the shelf). Rejected: the three calibration books, at 0.41 to 0.45, would still have gone to the bankruptcy shelf.
- **Keep the mean as built.** Rejected: it is the rule that misplaced the books.
- **Send a later book of a topic to its made shelf only when near it.** Rejected: books of the topic that score under the threshold against the made shelf would make a second shelf for the same topic.

## Consequences

- A book reaches a shelf of the schema only by its own score. That is the score the judge used to decide it belonged to no shelf, so most held books will get a shelf of their own topic.
- **Cost, accepted:** books that together match a dormant shelf of the schema, though none alone does, get a custom shelf of their own instead of activating the dormant one. Their shelf and the dormant one may overlap.
- A topic's shelf takes every later book of the topic, so a topic whose books drift still keeps one shelf.
- Two topics whose keys agree in their first 200 characters share a shelf. This is accepted as rare.
- The near number (0.45) and the group closeness (0.6) remain unmeasured.

## Evidence

- **The misplacement.** The crawl log of run `20261207T150027Z` has a `shelf` line reading `made 0, moved 2, recorded 0, assigned 2, waiting 1`. The two books' event logs each end in a `reshelved` move with basis `near-shelf` to `financial-distress-and-bankruptcy-prediction`.
- **The cause.** A dry run of the planner on 2026-12-07, at commit `23e9d93`, embedded the five books then on `holding` with the `place-embed` entry. Each calibration book alone was under 0.45 against every home shelf, and under 0.38 against every subfield, field and domain shelf. Their mean was 0.483 against the bankruptcy shelf. The conclusion is that the mean caused the misplacement.
- **The rule as built.** The plan `2026-12-07-assign-a-held-book-to-an-existing-shelf-only-when-the-book-itself-is-near-it` built this decision (commits `23e9d93` and `15f9a90`). Its Result records the tests that were run and the correction of the two books.
