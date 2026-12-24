# Agents may ask for a source by its address

Status: Accepted by Robert Ziegler <25854477+rziegler42@users.noreply.github.com> on 2026-12-24

## Context

Under `2026-12-17-agents-ask-for-a-specific-work-within-a-bound`, an agent in a project session may ask for one work by its arXiv ID, its
DOI or its title, and "never gives an address". Where the work is fetched from comes from arXiv's or OpenAlex's answer. That decision
rejected the alternative of an agent giving the address, because "it lets text an agent writes, or was steered into writing, choose what
the crawler connects to".

Since then, sources that agents need have turned up that no arXiv ID, DOI or title reaches:
- a blog post on early rushes in StarCraft II, which the owner loaded by hand on 2026-12-24;
- strategy pages on Liquipedia;
- GitHub repositories and Markdown files.

The trial of 2026-12-17 brought in no work from a site other than arXiv (`docs/specs/population.md`, "Requests for a work").

On 2026-12-24 the owner asked for two things:
- an agent can ask for a source by its address, and what comes back may be a web page, a PDF, a Markdown file, a GitHub repository or
  another kind;
- sites that need a special route get a fetcher made for them.

The owner approved the design, `docs/specs/fetchers.md`, the same day.

What constrains the choice:
- the owner wants no approval for each request, as for topics and works;
- an address is sent to the site it names;
- a fetched source enters a library that other projects' agents read;
- a failure of fetches in a row stops the whole crawl until the owner clears it.

## Decision

1. **An agent in a project session may ask for a source by its http or https address,** without the owner's approval of that request.
   This supersedes the words "It never gives an address" and the rest of that sentence in point 1 of
   `2026-12-17-agents-ask-for-a-specific-work-within-a-bound`. Naming a work by its arXiv ID, its DOI or its title stays as that decision
   says.
2. **A request by address is one more kind of the same requests,** under the same bounds approved once in the crawl plan (`requests_open`,
   `requests_per_day`). Points 2 to 7 of the 2026-12-17 decision apply to it as written:
   - served ahead of the crawl's own work;
   - kept without the judgement of nearness, with every other check;
   - not counted by the circuit breaker, with a site's refusal still charged to the site;
   - told of a book already held;
   - removed only by the owner.
3. **The address is checked when it is added and again when it is fetched.** The checks:
   - the canonical form, at most 1,000 characters, and no user name or password;
   - the owner's blacklist and the public lists;
   - no private network;
   - a fetcher must take it.

   An arXiv or `doi.org` address is stored as a request by arXiv ID or by DOI.
4. **The source is taken by the fetcher that claims the address,** with that fetcher's rules for the site (`docs/specs/fetchers.md`). It is
   not limited to a PDF: the address names the very source wanted.

## Alternatives considered

- **Keep requests to arXiv IDs, DOIs and titles.** Rejected: it cannot reach a page, a repository or a site with no scholarly record.
  Those are the sources the projects now ask for.
- **The owner approves each request by address.** Rejected for the reason the 2026-12-17 decision gave: the owner would be the bottleneck
  again.
- **Only addresses on sites the owner has listed.** Rejected: the owner agreed that no site is whitelisted (`population.md`, "Assumptions
  and constraints"), and each new site would wait for the owner.
- **Refuse an address with a query string,** to narrow what an address can carry out. Rejected: ordinary pages are addressed that way,
  such as the blog post the owner loaded on 2026-12-24 (`?p=20025`). The length limit and the daily bound are kept instead.

## Consequences

- **An agent, or text that steered one, chooses what the crawler connects to,** up to `requests_per_day` (10) a day. The blacklist, the
  public lists, the private-network refusal and the size caps limit what it can reach. Nothing limits it to sites the owner knows. This is
  the risk the 2026-12-17 decision named and avoided, and it is now accepted.
- **An address can carry data out.** An agent steered by a page could put words from a private project into the path or the query of an
  address it asks for, and that site would see them. The 1,000-character limit and the daily bound limit this; they do not prevent it.
- An agent can put a source of its choosing into the library, including one of no use to anyone else and one with text written to steer
  whoever reads it. It enters as any crawled book does, scanned and marked as untrusted text, and without the nearness judgement that
  would weed it.
- Pages, Markdown files and repositories that a project needs can arrive without the owner at the keyboard.
- Request fetches use per-site allowance that topics would otherwise have.

## Evidence

- Facts read at commit `8eef4f2`, 2026-12-24:
  - the requests are kept in `crawl/agent-works.sqlite` with the kinds `arxiv`, `doi` and `title` (`kb/agentworks.py`, `KINDS`);
  - addresses are put in a canonical form of at most 2,048 characters (`kb/webaddr.py`, `canon_address`);
  - the crawl's fetch step chooses between a repository, an arXiv paper and a page in `kb/crawlfetch.py`, `_Run.one`.
- No measurement yet. A trial like that of 2026-12-17 is part of the plan that builds requests by address.
