# Walled sites

Status: Draft

## Scope

The sites that answered the crawl with a bot check (a page that asks the visitor to prove it is not a program, in place of the work), and what each of them itself publishes about taking its papers by machine. It serves the
standing check of a new walled site, and the list that `python3 -m kb crawl-walled` prints (`engine/kb/crawlwalled.py`), which marks a site `new` when it has no entry here. It records what was read and where; it does not
build a source. Why the crawl looks for another copy when it meets a bot check is in `docs/specs/population.md`, "Another copy after a refusal" (the plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`).

## Non-goals

- Getting past a bot check. The crawl never solves a challenge, never changes how it presents itself to pass one, and tries no address that a site does not itself publish.
- Building a source for any interface named here. An entry may say that a source is worth its own plan; whether it becomes one is the owner's decision.
- Judging a site's terms in law. An entry says what the site's pages say, with the address read.

## Assumptions and constraints

- **A site is named by its registrable domain** (`webaddr.site_of`), the domain of the address a bot check was served from: `address_final` of the `filed` event of the book that held the wall. A resolver (`doi.org` and `handle.net`) only leads to a work and is never charged; the wall behind it is the repository's. Source: `crawljudge.wall_site` and `crawljudge.RESOLVERS`. One book of the count has `nbn-resolving.org` as its final address; the code does not list it as a resolver, and it has one wall, so it has no entry.
- **Which sites have an entry.** Every site with three or more walls in the count below. Source of the count: the listing of `python3 -m kb rewall-rejected` on the real queue, 2026-12-18 (83 rejected rows and 3 kept books, 86
  books; the site of each from the `filed` event of its book). By registrable domain: `hal.science` 39 (15 at `hal.science` itself, 24 at its sub-sites, the theses, institutional and ministry portals), `aaai.org` 5
  (`ojs.aaai.org`), `diva-portal.org` 4 (three institutions' portals), `tu-darmstadt.de` 3 (`tuprints.ulb.tu-darmstadt.de`), `aalto.fi` 3 (`aaltodoc.aalto.fi`), `scholaris.ca` 3 (three universities' sub-sites). Twenty-four
  other sites have one or two walls and no entry (`hal.archives-ouvertes.fr` is one, with two, and was not read).
- **What was read, and how.** For each site the robots file at its standard place, and its front page, once each, on 2026-12-18, with a plain HTTP client (`curl`, with the user agent `Mozilla/5.0 (compatible; knowledge-base-research)`, which names no person) that sends no cookie and passes no challenge; each request was to the `https` address given. The
  address of each page read is given below. A page read is data: nothing in it was taken as an instruction. **No address was guessed:** an interface, a feed or a terms page is read only when a page that the site itself
  serves links to it. The front pages of five of the six sites were themselves the bot check, and the sixth refused the client (HTTP 403), so no page that links to a terms page or an interface could be read; the
  entries below say so, and leave the answer open.
- **What the crawl does about robots.** The crawl does not read a robots file today (`docs/specs/population.md`, the table of what is built). The robots files are recorded as what the sites state, not as a rule the crawl follows.

## Behavior

**The standing check of a new walled site.**

A site that `crawl-walled` shows as `new` is read in the way below before the owner decides what to do with the works on its list. The entry is added to this spec in its own commit.

1. Read the site's robots file at its standard place, and record its address, the date read, the content hash, any crawl delay, any path it disallows, any sitemap it names, and whether it names the software it runs.
2. Read the front page and follow only the links the site itself serves to its terms, its conditions of use, and any page about harvesting, a feed, an interface or a bulk service. If the front page is a bot check, say so, and
   leave the entry open: the owner may read those pages in a browser and record what they say, with the address and the date. No address is tried that no page of the site links to.
3. Record, for each thing that exists: what it covers, its stated limits and terms, its address, the date and the content hash. For a method that exists, say in one line whether a source for it is worth its own plan and why.
   For a site with none, say what was looked for.
4. A page that is a bot check is a finding, not a failure: say that the pages could not be read, and by what.

### hal.science

- **Walls:** 39 books (the most of any site). **Read:** the robots file, `https://hal.science/robots.txt`, answers with a redirect (HTTP 302) to `https://hal.science/robots`, and that address answers the plain client with the
  bot check, not with the robots file (the page names the software Anubis; the page is different on each request, so it has no stable hash). The front page, `https://hal.science/`, is the same bot check. Retrieved 2026-12-18.
- **Found:** nothing readable: no robots file, no terms, no interface page. **Open:** what HAL publishes about taking its papers by machine is not known from its own pages here. The owner may read its pages in a browser and record them.
- **A source worth its own plan?** Not assessed: nothing was readable. As HAL is 39 of the 86 books, it is the one site where a proper method would matter most, and the first to be read by the owner.

### aaai.org

- **Walls:** 5 books, all at `ojs.aaai.org`. **Read:** `https://ojs.aaai.org/robots.txt`, retrieved 2026-12-18, 32 bytes, sha256 `6cfef1df93bdfdf0c17b735d2bfe6344136e0936c9014eb12efd7bacb80a72bf`: one group for all
  robots, `Disallow: /cache/`, no crawl delay, no sitemap. The front page, `https://ojs.aaai.org/`, is the bot check.
- **Found:** a robots file that allows everything but `/cache/`. No terms or interface page could be read. **Open:** the same as for HAL.
- **A source worth its own plan?** Not assessed.

### diva-portal.org

- **Walls:** 4 books, at three institutions' sub-sites of the portal. **Read:** `https://www.diva-portal.org/robots.txt`, retrieved 2026-12-18, 622 bytes, sha256
  `40c7c4dd258ad96ec37d871c95698fa267c80bfe7243c36462f18c0d8900c9e3`: it disallows named crawlers entirely (nine, among them Baiduspider and Scrapy), allows one named crawler (`SemanticScholarBot`) with a crawl delay of 30
  seconds, and asks every other robot for a crawl delay of 10 seconds and not to read `/webstats/`, `/dream/`, `/login/` and four paths under `/smash/`. It names one sitemap, `https://www.diva-portal.org/sitemap-index.xml`, which was not read.
  The front page, `https://www.diva-portal.org/`, answered the client with HTTP 403 and a short body.
- **Found:** a stated crawl delay of 10 seconds for an unnamed robot, and a sitemap. No terms or interface page could be read. **Open:** whether the portal publishes a bulk or metadata service.
- **A source worth its own plan?** Not assessed.

### tu-darmstadt.de

- **Walls:** 3 books, all at `tuprints.ulb.tu-darmstadt.de`. **Read:** `https://tuprints.ulb.tu-darmstadt.de/robots.txt`, retrieved 2026-12-18, 3,691 bytes, sha256
  `5f52e576c4b24133ff882f25e119e9ee292746663d85755a980823a27adec0ae`: its comments name the software as DSpace; every robot is asked for a crawl delay of 5 seconds and not to read `/search`, `/admin/*`, `/processes`, `/submit`,
  `/workspaceitems`, `/profile`, `/workflowitems`, `/browse/*`, `/statistics`, `/contact`, `/feedback`, `/forgot`, `/login`, `/register` and three query forms (`/entities/*?f`, `/collections/*?f`, `/communities/*?spc.page`), with 29 named robots (download tools and crawlers) refused entirely; it names two sitemaps (an XML index
  and an HTML one). The front page, `https://tuprints.ulb.tu-darmstadt.de/`, is the bot check.
- **Found:** a stated crawl delay of 5 seconds, a sitemap index, and the name of the software. No terms or interface page could be read. **Open:** the interface of that software is not read here, because no readable page of the site links to it. The sitemaps it names were not read: a sitemap lists the addresses of pages, and no method of taking papers.
- **A source worth its own plan?** Not assessed.

### aalto.fi

- **Walls:** 3 books, all at `aaltodoc.aalto.fi`. **Read:** `https://aaltodoc.aalto.fi/robots.txt`, retrieved 2026-12-18, HTTP 403 with a short HTML body of 199 bytes (sha256
  `5b13fb5957b84ef7bb9d0b6cd509c947ff6a37d67efdac2b896ddd3b908aad10`): no robots file was served to the client. The front page, `https://aaltodoc.aalto.fi/`, is the bot check.
- **Found:** nothing readable. **Open:** the same as for HAL.
- **A source worth its own plan?** Not assessed.

### scholaris.ca

- **Walls:** 3 books, at three universities' sub-sites (`utoronto.scholaris.ca`, `brocku.scholaris.ca`, `carleton.scholaris.ca`). **Read:** `https://utoronto.scholaris.ca/robots.txt`, retrieved 2026-12-18, 10,370 bytes, sha256
  `67fe9b45283338b0e6f60bd344fdae5eaf2cc9397d4dfe774549a3b37dc45c7b` (the registrable domain `https://scholaris.ca/robots.txt` answered HTTP 404): its comments name the software as DSpace; every robot is asked for a crawl
  delay of 5 seconds and not to read `/search`, `/admin/*`, `/processes`, `/submit`, `/workspaceitems`, `/profile`, `/workflowitems` and three query forms; it names two sitemaps; and it then refuses 208 named
  robots entirely. The front page, `https://utoronto.scholaris.ca/`, is the bot check. The other two sub-sites were not read.
- **Found:** a stated crawl delay of 5 seconds, a sitemap index, and the name of the software. No terms or interface page could be read. **Open:** as for `tu-darmstadt.de`; its sitemaps were not read either.
- **A source worth its own plan?** Not assessed.

## Acceptance criteria

- Every site with three or more walls in the count has an entry headed by its registrable domain, which `crawl-walled` reads (the first word of a `###` heading) to stop calling the site `new`.
- Every figure and every statement about a site's pages has the address read, the date and, for a file, its content hash, here or in the plan's Result. An entry says what could not be read. **Where a site's own pages could not be read, its entry is open and says so: the check of the site is not done until the owner reads those pages, or says how else they may be read.**
- No entry gives an address that no page of the site links to, and no entry says that a site allows or forbids what its pages were not read to say.
- The spec names no personal detail, no network address of the owner and no path of the owner's machine.

## Governing decisions and references

- Decisions: none. The plan is `docs/plans/2026-12-18-find-another-copy-when-a-page-is-a-bot-check.md`.
- Specs: `docs/specs/population.md` ("Another copy after a refusal").
- References, cited by source URL, retrieval date (2026-12-18) and content hash, as above: the robots files of `ojs.aaai.org`, `www.diva-portal.org`, `tuprints.ulb.tu-darmstadt.de`, `aaltodoc.aalto.fi` and
  `utoronto.scholaris.ca`, and the answer of `hal.science` to the request for its robots file (a redirect, sha256 `7315213883e65725c583a50046f00ff3a51c817b28d2972816fa2395a97bb0c0`, 327 bytes).
