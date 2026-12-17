# Agents ask for a specific work, within a bound

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-17

## Context

An agent in a project session can point the unattended crawl at a subject, by adding a crawl topic
(`2026-12-04-agents-add-crawl-topics-within-a-bound`). It cannot ask for one work that it can already name. A topic is a search, and a
search for the subject of a paper may bring many papers and not that one. On the game bot project an agent recorded a paper by author,
title and venue as missing from the library, known only from a citation in a page the crawl had kept.

What constrains the choice:
- what an agent names is sent outside, to arXiv or OpenAlex;
- a fetched work enters a library that other projects' agents read;
- the owner wants no approval for each request;
- a failure of fetches in a row stops the whole crawl until the owner clears it.

## Decision

The plan is `2026-12-17-let-an-agent-ask-for-one-specific-paper`.

1. **An agent in a project session may ask for a work to be fetched and kept, without the owner's approval of that request.** It names
   the work by arXiv id, DOI or title. It never gives an address: where the work is fetched from comes from arXiv's or OpenAlex's answer,
   and only an open copy of the work itself is taken.
2. **The bound is in the crawl plan, approved once with it:** 10 request fetches a day, 30 requests looked up a day and 30 requests open
   at once. Request fetches are on top of the plan's daily fetches. They share its per-site limits, its batch size and its total of books.
3. **A requested work is kept without the judgement of its nearness to a shelf or to a topic.** Every other check stays: the blocklists,
   the scan, the size limits, a failed conversion, too little text, an error, login or menu page, and an empty card.
4. **A request is served ahead of the crawl's own work,** in the order of fetches and of cards.
5. **A failed request does not count towards the circuit breaker.** A site's refusal of one is still charged to the site.
6. **An agent is told the id of an active book that is already the work it asked for, whoever brought that book in,** the owner included.
7. **Only the owner removes a request.** An agent lists the requests of its own project. The project is the agent's own claim, so this is
   not access control.

## Alternatives considered

- **The owner approves each request.** Rejected: the owner would be the bottleneck again, as with topics.
- **An agent gives the address of the work.** It would reach papers that exist only on a conference's or an author's site. Rejected:
  it lets text an agent writes, or was steered into writing, choose what the crawler connects to.
- **A requested work passes the same nearness judgement as any book.** Rejected: the judgement guards against what a search drags in, and
  would weed a paper that was asked for by name because no shelf happens to be near it.
- **Requests share the daily fetches.** Rejected: the crawl uses all of them, so a request would usually wait a day.
- **Keep using crawl topics, with the title as the topic.** It works for a well known text and no new grant is needed. Rejected: it cannot
  ask for one paper among many on its subject, and cannot say why the paper did not come.

## Consequences

- An agent can put a work of its choosing into the library, up to 10 fetches a day, including a work of no use to anyone else and a work
  with text written to steer whoever reads it. It enters as any crawled book does, scanned and marked as untrusted text.
- A title or DOI an agent writes goes to OpenAlex with the owner's key. It could carry words from a private project. The checks and the
  30 lookups a day limit this and do not prevent it.
- An agent can learn that the library holds a particular work by asking for it. It can already learn that by searching.
- Request fetches use per-site allowance that topics would otherwise have, at arXiv most of all.
- Keeping failures out of the breaker means a fault that hits only requests does not stop the crawl; it shows in `crawl-status` instead.
- A work with no open copy at arXiv or in OpenAlex's records does not come, even if a person could find it in a minute.

## Evidence

- No measurement yet. Increment E of the plan tries five works before the grant is given to any project.
- Facts read at commit `e619f05`, 2026-12-17: the breaker trips on consecutive failed fetches (`kb/crawlguard.py`, `record_fetch`); the
  rules that choose an open copy exist (`kb/srcopenalex.py`, `_copies`); a search row's `found_from` is its query text
  (`kb/srcopenalex.py`, `search`), which is why a request cannot be recognised by it.
