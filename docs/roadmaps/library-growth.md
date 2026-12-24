# Library growth

Status: Active
Updated: 2026-12-24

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

### serve-requests-first: Serve agent topics first, from a small queue, within a backlog of a few days

- ID: serve-requests-first
- Outcome: a topic an agent adds is searched at the next refill and fetched before the seed topics, which keep a small guaranteed
  share. It counts as loaded when the library answers it, and adds are refused past a backlog of `backlog_days`. The queue is small
  and refilled as needed, and every limit is a key of the crawl plan. The design is `docs/specs/crawl-topics.md`.
- Dependencies: agent-topics.
- Boundary: in, the queue bounds, the refill, the fetch order, loaded and unserved, the bound, status and the skill. Out, measuring
  the closeness, the books held by the scans, and new kinds of source.
- Trigger: the owner asks for a plan.

### keep-agent-topic-books: Keep the books of an agent topic by their topic, and make shelves for them

- ID: keep-agent-topic-books
- Outcome: a book that an agent topic brought in is kept when it is close enough to its topic, even when no shelf fits it, is held
  on the `holding` shelf, and gets a shelf made for it by the system, without the owner's approval, when 3 close books wait, when
  its topic ends, or after 30 days. The decision is
  `docs/decisions/2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically.md`.
- Dependencies: serve-requests-first.
- Boundary: in, the topic test of the judge for agent rows, the `holding` shelf, the shelves the system makes and their file, the
  measure of the cut-offs and the judgement again of old rejections. Out, shelf states, shelf visibility, an undo of a shelf, and the
  topic test for seed topics.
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

### find-repositories: Discovery looks for GitHub repositories and Markdown files for a topic

- ID: find-repositories
- Outcome: the crawl finds GitHub repositories and Markdown files for its topics, so the kinds that `more-source-kinds` takes
  reach the queue. A new discovery source sends a topic's queries to GitHub's repository search and queues the repositories
  above a floor; the web-search source also runs queries aimed at Markdown files. Both stay within the caps and pacing of
  discovery, and a found repository or file is taken, scanned and judged as any other candidate.
- Dependencies: more-source-kinds (the taking of text, Markdown and repositories, done).
- Boundary: in, the GitHub repository search as a source, its floor (description, stars, not archived, not a fork), web-search
  queries aimed at Markdown, and their counts in the report. Out, following links from fetched pages, GitHub code search or any
  source that needs a key, hosts other than GitHub, and repositories at a branch, tag or commit.
- Trigger: the owner asks for a plan.

### fetcher-registry: Choose how to fetch an address from one list of fetchers

- ID: fetcher-registry
- Outcome: the routes the engine takes today (an arXiv paper, a GitHub repository, a web page, PDF or text) are fetchers in one ordered
  list in the engine, which the owner's commands and the crawl both ask (`docs/specs/fetchers.md`). A host that a fetcher holds
  exclusively is refused to every other fetcher, on every redirect hop. Nothing the owner or a project sees changes.
- Dependencies: none.
- Boundary: in, the fetcher contract, the registry and its order, the exclusive-host check, and the crawl's fetch step asking the
  registry. Out, new fetchers, new commands and requests by address.
- Trigger: the owner asks for a plan.

### capture-by-address: One owner command captures any address through the fetchers

- ID: capture-by-address
- Outcome: the owner runs one capture command with an address, and the fetcher that claims it takes the source and is named in the
  result. The existing capture commands stay, so other projects that run them do not break.
- Dependencies: fetcher-registry.
- Boundary: in, the command, its output and its documentation, and the fetcher's name in the source of each version a fetcher files.
  Out, changes to what any fetcher fetches or how.
- Trigger: the owner asks for a plan.

### requests-by-address: Let an agent ask for a source by its address

- ID: requests-by-address
- Outcome: an agent in a project session asks for a web page, a PDF, a Markdown file or a GitHub repository by its address, within the
  bounds of requests in the crawl plan, and the source arrives as a book without the owner at the keyboard (the decision
  `2026-12-24-agents-may-ask-for-a-source-by-its-address`). A trial like the one for requests for a work shows it.
- Dependencies: fetcher-registry.
- Boundary: in, the address kind of request, its checks when added and when fetched, its serving through the registry and its news.
  Out, following links from what is fetched, and new bounds.
- Trigger: the owner asks for a plan.

### site-fetcher-liquipedia: Take Liquipedia's wikis through their API

- ID: site-fetcher-liquipedia
- Outcome: the first site fetcher. Liquipedia's pages are taken through the API its terms require, with its pacing and gzip, and
  `liquipedia.net` is held exclusively so that no other route requests its pages. It shows that a new site needs one module and a
  line in the registry.
- Dependencies: fetcher-registry. The owner's decision on sending a contact to Liquipedia, and the contact file the owner writes.
- Boundary: in, the fetcher, its owner setting and its tests, and the crawl plan key that turns it on. Out, other wikis and getting past
  any block.
- Trigger: the owner asks for a plan.

## Deferred work

None yet.

## Decisions

- `2026-12-04-agents-add-crawl-topics-within-a-bound`
- `2026-12-24-agents-may-ask-for-a-source-by-its-address`
- `2026-11-04-knowledge-base-is-a-standalone-package`
