# Keep the books of an agent topic by their topic, hold them, and make a shelf for them automatically

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-06

Supersedes, for a book that an agent topic brought in, the sentences "every fetched book passes the same lists, scans and judge" of
`2026-12-04-agents-add-crawl-topics-within-a-bound` and `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days`, and the
owner's approval of a shelf revision and of a shelf activation in point 4 of
`2026-11-14-the-shelf-schema-is-our-own-list-from-openalex-and-lcc`. Their other points stand.

## Context

The judge keeps a crawled book only when its best match among the home shelves of the schema reaches the threshold (0.45), and the
topics of the plan are not part of the test (`docs/specs/population.md`, "The judgement"). That suits a seed topic, which the owner chose
to match shelves. An agent topic is different: an agent asks for it because the library lacks that subject, so the subject often has
no shelf near it.

The first run on the new engine showed the effect. Of 82 rows of agent topics that were tried, 64 were kept and 18 rejected. Ten of the
18 were rejected only because no shelf reached 0.45, and from their addresses about half look on topic: two pages on the Brier score
(best shelves "financial distress and bankruptcy prediction", at 0.432 and 0.412), a paper on distributional reinforcement learning
(best shelf "spam and phishing detection", at 0.419) and a page on e-values (best shelf "statistical methods and Bayesian inference",
at 0.423). Eight of the ten scored between 0.41 and 0.449. A test of the cribbage project's session the same day found the calibration
subject still missing from the library. The books that were kept also went to shelves at scores near 0.5, among them unrelated ones.

The loss grows with each agent topic, because the shelf set is fixed and agents work at its edge. The shelf schema already holds every
OpenAlex topic as a dormant shelf, and `docs/specs/shelf.md` says a book that fits no shelf goes to a holding shelf, which is a candidate for
any shelf created later. The 2026-11-14 decision recorded the owner's view that there should be "too many shelves rather than not
enough", and made a shelf revision, and the activation of a shelf, the owner's approval.

The owner's instructions in the design conversation of 2026-12-06 were: put a book on the holding shelf when it fits no shelf; the system,
and not the owner, makes a shelf once a threshold is met; no duplicate shelves; no bound on the number of shelves, since the number of
books is the worst case; and a book must not wait on the holding shelf for ever.

## Decision

1. **A book of an agent topic passes the judge in either of two ways.** Its best match among the home shelves reaches the threshold, as
   now, or it is close enough to its own topic: the same embedding of its title and the first 1,500 characters, compared with the topic's
   text and its test questions. This applies only to a row that an agent topic brought in. A seed topic and any other row are judged as
   before. The lists, the scans, the length, size and "already held" checks apply to every book as before.
2. **A book that passes only by its topic goes to the holding shelf.** It is not put on its nearest shelf. A book that passes by a shelf
   goes to that shelf as now. A book that was rejected for shelf fit before this rule is judged again under it, since its files are kept.
3. **The system makes a shelf for the books on the holding shelf, without the owner's approval, when the first of three things
   happens:** a group of books of one topic that are close to one another and near no shelf reaches 3 books; the topic ends (loaded,
   unserved or expired) with books waiting; or a book has waited 30 days. A lone book then gets a shelf of its own.
4. **No duplicates.** Before it makes a shelf, the system looks for a shelf of any state, active or dormant, that is near the books. If one is
   near, the books go there, and a dormant shelf is activated. A new custom shelf is made only when none is near. The books then move
   from the holding shelf to the shelf.
5. **No bound on the number of shelves is set.** The books in the library are the worst case. A shelf is never deleted, as before.
6. **What is measured, and not guessed.** The closeness to a topic that lets a book pass comes from samples the owner judges, together with
   the measure of `loaded_closeness`; until then the rule of point 1 is not turned on. The numbers 3 and 30 days are the starting
   values and are tuned from use. How a new shelf is named and described is left to the builder (the starting choice is the chat model).

## Alternatives considered

- **Leave the judge as it is.** Rejected: the loss is small now, about 5 to 7% of rows, but it grows with every agent topic and falls on the
  subjects the library most lacks, and the books that are kept still sit on poor shelves.
- **A lower threshold for the rows of an agent topic.** Rejected: it lets in weak books, which then land on unrelated shelves, and it does
  not answer a subject that has no shelf.
- **Put a book that passes by its topic on its nearest shelf.** First chosen by the owner, then replaced by the holding shelf when the cost was
  shown: the first books wait on shelves that do not suit them, feed the cards and weaves from there, and a topic that brings fewer
  books than the group never moves them.
- **The owner approves each new shelf.** Rejected by the owner for this case: the approval is a step that the system should not need, and
  the shelf follows from the books.
- **A shelf only after a fixed number of books, with no other limit.** Rejected: a topic that brings few books, or a lone book, would sit on
  the holding shelf for ever.
- **Add the shelves to the schema first, by hand, and keep the judge.** Rejected as the only route: shelf activation is a large piece of work,
  and agents will always ask for subjects that run ahead of it.

## Consequences

- Relevant pages on a subject that has no shelf are kept, and the subject gets a shelf, so the library grows at its edge as the agents ask.
- The rule needs parts that are not built: the holding shelf, the counts per shelf, and a way for the system to make or activate a shelf and move
  books. Point 1 and the re-judge wait for the holding shelf at least. The plan splits the work: the topic test and the holding shelf first,
  the automatic shelves after.
- It reverses two accepted rules. The shelf revision and the activation that the 2026-11-14 decision made the owner's approval become
  automatic for a book that an agent topic brought in. A shelf that the owner, a seed topic or the schema supplies is not affected.
- A page written to sound like a topic could pass by closeness alone, and found a shelf. The lists and scans still apply, and the todo about a
  hostile page loading a topic early is the same family of risk. The plan must test it.
- A lone book may have a shelf of its own with a generated name. Unwanted shelves are not bounded: the owner can see them and retire a
  shelf that has no active books, but no approval stands in front of them.
- The measure of closeness to a topic is unknown until it is measured. Until then the rule is off.
- `docs/specs/population.md` ("The judgement") and `docs/specs/shelf.md` change where they say the topics are not part of the test and that a
  new shelf is a revision the owner approves.

## Evidence

- A count of the rows of the five agent topics of the first run on the new engine, taken on 2026-12-06 from the crawl's queue database
  with `sqlite3` read only, at commit `147365f`: 82 rows tried, 64 kept, 18 rejected, of which 10 for shelf fit (best shelf under 0.45, with
  scores from 0.382 to 0.449), 3 already held, 2 too short, 2 with a card of no sentence, 1 over the size limit. The conclusion about which of
  the ten look on topic is read from their addresses only, not from the pages.
- The cribbage session's test of the same day, reported by the owner: three of five subjects had books, and the calibration subject had
  none found, though the crawl had kept ten books for it and rejected two Brier score pages for shelf fit.
- `docs/specs/shelf.md`, on the holding shelf and on the pass over the holding shelf when the schema gains a shelf, and
  `docs/specs/population.md`, "The judgement", at commit `147365f`.
