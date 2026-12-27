# Decisions

A decision record states why a choice was made and what was rejected. It is durable
history, and it outranks the current code.

## Naming

One record per decision, named `YYYY-MM-DD-<topic>.md` with the creation date and a
lowercase kebab-case topic, for example `2026-01-15-use-spi-flash.md`. A record is never
renamed. Its file name without the extension is its ID.

## Status

One status line, `Status: <value>`, comes before the first `##` heading. The values are
`Proposed`, `Accepted`, `Rejected` and `Superseded`. A superseded record names its successor
with a line `Superseded by <name>` beside the status line.

Accepting a decision is the owner's act, unless the owner has set the level of `accept-decision`
to let the agent accept (the `draft-decision` skill says how); otherwise an agent writes a
record as `Proposed` and asks. At `block`, and at any other reading, the agent stops at `Proposed` and asks the owner.
At `ask` the agent runs `wb run groundwork preview <record>`, shows the owner what it prints, then runs
`wb run groundwork accept <record> --digest <digest>` with the digest that preview printed, and the owner confirms that command.
At `none` the agent runs `wb run groundwork accept <record>`. `delegated` reads `block`. Once accepted, a record is not
rewritten: a correction or a change of mind is a new record that supersedes it.

A status line that says who accepted a record names that person by their git identity, as
`Status: Accepted by Name <email> on YYYY-MM-DD`. An older record keeps the form it was written in.

## Records

| Record | Status |
|---|---|
| `2026-11-04-knowledge-base-is-a-standalone-package` | Accepted |
| `2026-11-11-the-library-equips-a-research-agent-to-extrapolate` | Accepted |
| `2026-11-13-the-engine-may-use-numpy` | Accepted |
| `2026-11-14-the-shelf-schema-is-our-own-list-from-openalex-and-lcc` | Accepted; the owner's approval of a custom shelf or an activation superseded, for the books of an agent topic, by `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` |
| `2026-12-04-agents-add-crawl-topics-within-a-bound` | Accepted; its bound and fixed share superseded by `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days`; its "same judge" sentence superseded, for the books of an agent topic, by `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` |
| `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days` | Accepted; its "same judge" sentence superseded, for the books of an agent topic, by `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; its point 5 (one backlog over all projects) and the size of its backstop superseded by `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project` |
| `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically` | Accepted; its point 4 ("No duplicates") superseded by `2026-12-07-a-held-book-goes-to-a-shelf-by-its-own-closeness-and-a-topic-keeps-one-shelf`; the sentence of point 1 that lets a shelf alone pass a book superseded by `2026-12-10-an-agent-topic-book-must-also-reach-a-floor-closeness-to-its-topic` |
| `2026-12-07-a-held-book-goes-to-a-shelf-by-its-own-closeness-and-a-topic-keeps-one-shelf` | Accepted |
| `2026-12-10-an-agent-topic-book-must-also-reach-a-floor-closeness-to-its-topic` | Accepted |
| `2026-12-17-agents-ask-for-a-specific-work-within-a-bound` | Accepted; its "never gives an address" in point 1 superseded by `2026-12-24-agents-may-ask-for-a-source-by-its-address` |
| `2026-12-21-the-problem-search-gives-no-gap-signal-for-now` | Accepted |
| `2026-12-24-agents-may-ask-for-a-source-by-its-address` | Accepted |
| `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project` | Accepted |

## Contents

Context, the decision, the alternatives considered and rejected, the consequences, and
evidence. Evidence carries a provenance line: what was run, with which tool versions, at
which commit, and the conclusion.
