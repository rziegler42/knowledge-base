# Library growth

Status: Active
Updated: 2026-12-04

## Purpose

Grow the library toward what its users need. The roadmap covers what comes into the library:
- which sources the crawl and the loading of files take;
- which kinds of file they take;
- who points the crawl, and how.

It does not cover cards (`cards.md`), themes and the links between them (`theme-weave.md`), shelves, or how a book is searched.

The finish line has two parts:
- an agent in a project session can point the crawl at a gap it meets, and books for that gap arrive without the owner at the
  keyboard;
- the owner can load the kinds of source they use (office files, plain text, Markdown, git repositories) as books.

The owner can then call the roadmap finished, or pause it, without that deciding anything about cards, themes or shelves.

## Current state

The unattended crawl (`docs/specs/population.md`) finds candidates from the owner's 118 approved topics, through OpenAlex and its
citation links, arXiv, Wikipedia and a web search engine. It fetches web pages and PDFs, at up to 200 a day since 2026-12-04, and the
library held 1,971 books with cards that day. Only the owner changes the topics, and a change needs a new approval at a terminal. The
engine also loads PDF files from disk. Office files, plain text, Markdown and git repositories are not taken, and plain text is listed
in `population.md` as designed and built later.

## Candidates

### agent-topics: Let a project agent add crawl topics within a bound, with weights that fall as a field fills

- ID: agent-topics
- Outcome: an agent in a project session adds a crawl topic with a command and no approval from the owner for that topic, within one
  global limit per period that the owner approves once in the crawl plan. Agent topics take a fixed share of the topic queries and
  expire unless renewed. Every topic's weight, seed or agent, falls as the library fills its field, down to a floor. The owner sees
  every topic in `crawl-status` and removes any of them. The design is `docs/specs/crawl-topics.md`.
- Dependencies: none.
- Boundary: in, the command and its checks, the store of agent topics, the bound and its keys in the crawl plan, the fixed share, the
  expiry, the decay and its measurement, `crawl-status`, removal, the skill that tells an agent how to add a topic, and the change to
  `population.md`. Out, retiring a topic or setting a weight by an agent, shelves and scouts, and new kinds of source.
- Trigger: the owner asks for a plan.

### more-source-kinds: Take office files, plain text, Markdown and git repositories as books

- ID: more-source-kinds
- Outcome: the owner can load office files, plain text, Markdown and git repositories as books, and the crawl can take those it meets
  where it is safe to. Each gets a card and themes like any other book. A repository, script or document is data and is never built
  or run (`docs/specs/knowledge-base.md`).
- Dependencies: none. It may be split by kind when it is planned, since a git repository is far larger and mostly code.
- Boundary: in, capture, scanning, conversion and filing of these kinds, and whether the card and theme models make useful cards
  from code. Out, running anything a source holds, and new search methods.
- Trigger: the owner asks for a plan. The owner put it after `agent-topics`.

## Deferred work

None yet.

## Decisions

- `2026-12-04-agents-add-crawl-topics-within-a-bound`
- `2026-11-04-knowledge-base-is-a-standalone-package`
