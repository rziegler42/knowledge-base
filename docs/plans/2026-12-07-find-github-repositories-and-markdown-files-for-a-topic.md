# Find GitHub repositories and Markdown files for a topic

Status: Proposed
Created: 2026-12-07
Candidate: library-growth#find-repositories
Specs: docs/specs/population.md

## Goal

The crawl takes text, Markdown and GitHub repositories since plan `2026-12-07-take-text-markdown-and-git-repositories-from-the-web`,
but its discovery almost never finds them: on 2026-12-07 none of the 1,108 queued candidates was a repository or a Markdown or text
file, and earlier 3 of 4,695 candidates were repository pages. When this plan is done, discovery has a GitHub repository search
as a source that turns a topic's queries into repository candidates above a floor, and the web-search source also asks for Markdown
files on chosen domains for a share of its searches, with defaults that Increment A measures. Both are off until the owner turns them
on in the crawl plan.

## Scope

- A measurement, before any code, of what each half would yield (Increment A), which sets the defaults of both.
- The GitHub root parser hardened before the search feeds it addresses at volume.
- `srcgithub.py`: GitHub's repository search (`GET https://api.github.com/search/repositories`) as a discovery source, with no key.
- Its wiring into discovery, the queue, the plan, the check, the crawl approval's preview, the status and the report.
- Web-search queries restricted to chosen domains (LangSearch's `includeDomains`) for a share of searches, counted in the report.

## Non-goals

- Following links from fetched pages (designed in `population.md`, built later).
- GitHub code search, or any GitHub request with a token: code search needs one, and no credential is added.
- Hosts other than GitHub; a repository at a branch, tag or commit; new versions of a repository.
- Cards or themes made from code; part-level cards.
- Taking again the repository and Markdown pages already filed as web pages.
- DuckDuckGo: the Markdown half is for LangSearch only, the engine the owner's plan uses.
- Pinning any GitHub host against the public lists: `api.github.com` is not added to the pinned source hosts (`weblists.py`), so a
  listing of it turns the source off rather than being ignored, and `github.com` stays subject to URLhaus's exact entries.
- Any change to the `[agreed]` lines of `population.md`: GitHub joins the sources "as ordinary sources among the others" (line 45
  allows it), and `includeDomains` narrows what a search asks for, not what may be fetched, so "No site is whitelisted" holds.

## Assumptions and constraints

- **GitHub's search API** (`https://docs.github.com/en/rest/search/search?apiVersion=2022-11-28`, retrieved 2026-12-07, sha256
  `0fea7af2b6dbed36c027094abeeb0e1fdfe4f2a394b6549f0f56f5b9228abea0`): without authentication, up to 10 search requests a minute;
  `per_page` at most 100; at most 1,000 results for each search. Increment A confirms from GitHub's documentation, with source,
  date and hash: the repository fields read (`full_name`, `fork`, `archived`, `stargazers_count`, `size` in KB, `description`), the
  query syntax (whether `AND`, `OR`, `NOT` and parentheses are operators, the longest query, how forks are treated by default) and
  the User-Agent rule.
- **The User-Agent stays the crawl's generic one** (`webclient.GENERIC_USER_AGENT`). GitHub asks for a user name or an application
  name; nothing of the owner may be sent (`population.md`, Assumptions), so no name is given. A refusal for it is a refusal of the
  source, never worked round.
- **LangSearch's web search API** (`https://docs.langsearch.com/api/web-search-api.md`, retrieved 2026-12-07, sha256
  `c5b00013bac55bf7add1b86d0b3d80c8354cd3b12c779f5d48e1100b635aadd7`) takes `includeDomains` and `excludeDomains` lists. The source
  sends plain words only today and stays so: a domain list comes from the plan, never from a model or a page.
- Queries are the ones discovery already makes from a topic with the chat model; no new model call. The text of fetched pages is
  never used to make queries (`population.md`, Discovery).
- **Addresses.** A repository's address is built as `https://github.com/` followed by `full_name`, and kept only if
  `webaddr.canon_address` leaves it unchanged and `capture_repo.root` returns the same owner and name. `html_url` and every field
  but the six named are never read; the `description` is checked for presence only and its text never read or kept.
- **Floor rejects are counts, never rows.** Forks, archived repositories, those under the star floor, those with no description and
  those over the size bound are counted in the source's result by reason and never returned as candidates or as `rejected` rows
  (`discover.fill` queues `rejected` rows as candidates when `pdf_max_mb` is above 0, and as permanent seen rows otherwise).
- A found repository or file is a candidate like any other: it is taken within `fetches_per_day`, `per_domain_per_day` (github.com
  and codeload.github.com are one site) and `queued_per_domain`, scanned, converted, judged and kept or rejected as any book is.
- **Pacing.** `gap_github_s` holds between requests within one refill, as the other sources' gaps do (`discover._Gap` is made per
  refill); across refills the bound is `github_per_day` and the spacing of runs.
- The new source and the Markdown queries are off by default; turning either on is an edit of the crawl plan, so a new crawl
  approval. `github = on` with `repo_max_mb = 0` is refused when the plan is read, since every repository would then be fetched
  as a page.
- Work is done in a worktree; `main` moves by fast-forward on the owner's word, with the crawl stopped, after the last increment.

## Completion criteria

1. With `github = on`, a refill sends a topic's query to GitHub's repository search, at most once in `gap_github_s` within the refill
   and at most `github_per_day` times a UTC day, and queues only repositories that are not forks, not archived, have a description,
   are at or above `github_min_stars` and within `github_size_factor` times `repo_max_mb`, each as `https://github.com/<owner>/<repo>`
   with source `github`.
2. A 403 or 429, or an answer that is not what was expected, turns the source off for the day with a fixed reason; a 422 (a query
   GitHub cannot read) skips that query only and is counted. Nothing is retried.
3. No operator, qualifier or field written by a model reaches GitHub's query: the words `AND`, `OR` and `NOT` go in lower case,
   every other mark is dropped, the query is cut to the longest GitHub takes, and the only qualifiers are the source's own.
4. A chain test takes a repository from a GitHub search answer through queue, fetch, scan, convert, judge and card to a kept book.
5. `crawl-status`, the report and `discover-check` show the source and its counts; the crawl approval's preview names the source
   and says its terms are the owner's to read; `github = on` with `repo_max_mb = 0` is refused.
6. `capture_repo.root` refuses names made only of dots, an address that `webaddr.canon_address` would change, and the reserved first
   path parts `advisories` and `copilot` (and any others Increment A finds), and still accepts one trailing slash.
7. With `web_search_markdown_share` above 0, that share of web searches is a Markdown search: its words are the topic's query
   followed by the plan's `web_search_markdown_words`, its request carries `includeDomains` with the plan's
   `web_search_markdown_domains`, and of its results only addresses whose path ends in `.md`, `.markdown` or `.txt` are queued
   (the rest are counted and dropped). The preview shows the share, words and domains, and the report counts these searches, the
   addresses they queued and those they dropped.
8. `population.md` and `engine/README.md` describe what was built.

## Increments

### Increment A — Measure what each half would find

**Outcome:** the defaults of both halves rest on numbers recorded in the Result.
**Dependencies:** none.
**Affected areas:** this plan's Result only; a probe script in the session's scratch directory, never tracked.
**Steps:**
1. Read GitHub's documentation for the repository search, its query syntax and the repository object, and record the facts named
   in Assumptions with their source, date and hash, and any reserved first path parts its documentation lists.
2. With the owner's go-ahead for the requests, for 10 of the crawl's current topics, run the queries discovery made for them through
   GitHub's repository search, through the engine's guarded client (`webclient` with the crawl's policy and generic User-Agent; no
   key, one request in 10 seconds or slower, 30 requests at most), and count per query: results, forks, archived, no description,
   stars by band (0, 1 to 9, 10 to 99, 100 and over), and `size` against `repo_max_mb`.
3. For at most 5 of those repositories, compare `size` with the archive's `Content-Length` from a HEAD request to its codeload
   address through the same client; if no length is given, record that and fetch nothing.
4. With the owner's go-ahead, run 10 LangSearch queries with `includeDomains` set to `raw.githubusercontent.com`, 10 with words
   added (`markdown`, `README`), and 10 with both, through the crawl's LangSearch source, and count the addresses that would be
   taken as text or Markdown by suffix; for at most 10 of those on the included domain, a HEAD request through the guarded client
   gives the `Content-Type`. No address from the group without `includeDomains` is requested.
5. Write the numbers, the proposed defaults (`github_min_stars`, `github_size_factor`, `github_per_day`, set against
   `queued_per_domain` and the owner's `per_domain_per_day`, since every repository counts against the one site github.com), and
   `web_search_markdown_words` and `web_search_markdown_domains` (the form of the two that queued most text addresses in step 4)
   with a recommended `web_search_markdown_share` for the owner's plan (the default stays 0, off), into the Result, and report the
   numbers to the owner.
**Verification:** the numbers are recorded with a provenance line (what ran, when, against which hosts, at which commit); no engine
file changes.
**Evidence:** one local commit of the plan's Result, with the trailer `Plan: 2026-12-07-find-github-repositories-and-markdown-files-for-a-topic#A`.

### Increment B — Harden the GitHub root parser

**Outcome:** every address the search will build is checked by a parser that refuses what is not a repository's root, and a root
with one trailing slash is still taken as an archive.
**Dependencies:** A (the reserved names it finds).
**Affected areas:** `engine/kb/capture_repo.py` (`root`, `RESERVED`); `engine/tests/test_capture_repo.py`,
`engine/tests/test_crawlfetch.py`; `docs/specs/population.md` (Safeguards, the repository line).
**Steps:**
1. Tests first: a repository name of only dots (`...`); on raw input, surrounding white space, an empty query or fragment (`?`, `#`)
   and a mixed-case host, each refused because `webaddr.canon_address` would change the address; `advisories`, `copilot` and the
   names A found, refused; `https://github.com/owner/repo/` still accepted, and a crawl row with it still fetched as an archive.
2. Make `root` refuse dot-only names and an address that differs from `webaddr.canon_address` of it, and extend `RESERVED`; update
   the Safeguards line of the spec.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_capture_repo engine.tests.test_crawlfetch`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-07-find-github-repositories-and-markdown-files-for-a-topic#B`.

### Increment C — The GitHub repository search as a source

**Outcome:** `srcgithub.search(query, get, limit, page=1, floor=...)` turns a query into repository candidates and counts of floor
rejects, or refuses the source.
**Dependencies:** B.
**Affected areas:** `engine/kb/srcgithub.py` (new); `engine/tests/test_srcgithub.py` (new).
**Steps:**
1. Tests first, modelled on `test_srcwikipedia`:
   - the query cut to plain words (`[^\W_]+`, at most 12), `AND`, `OR` and `NOT` written in lower case, every other mark dropped
     (so `user:x`, `language:y`, `-word`, quotation marks and parentheses become plain words or nothing), cut to the longest query A
     recorded, with only the source's own qualifiers appended (`archived:false`, `stars:>=N`, and a fork qualifier only if A shows
     forks are not left out by default);
   - `per_page` 1 to 100 and `page` bounded so that no request reaches past result 1,000;
   - the strict JSON reading of `srcopenalex._fetch` (no repeated key, size cap); `items` a list of at most `per_page` objects;
   - each item read only for `full_name`, `fork`, `archived`, `stargazers_count`, `size` and the presence of `description`;
   - the address built from `full_name` and kept only under the rule of Assumptions; a repeated repository kept once;
   - forks, archived, no description, under the star floor and over the size bound counted by reason in the result and returned
     neither as candidates nor as `rejected` rows;
   - a 403 or a 429, or an answer of another shape, a `SourceRefused` with a fixed reason; a 422 a `QuerySkipped` the caller counts;
   - the source sets no header of its own: the policy that `crawlrefill` gives it holds them (Increment D).
2. Write `srcgithub.py` to pass them, with a docstring that cites the documentation as `srcwikipedia` does.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_srcgithub engine.tests.test_capture_repo`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-07-find-github-repositories-and-markdown-files-for-a-topic#C`.

### Increment D — Wire the source into discovery and take a repository through a run

**Outcome:** with `github = on` the crawl finds repositories for its topics, and the owner can see what the source did before and
after approving it.
**Dependencies:** C.
**Affected areas:**
- `engine/kb/discover.py`: `SOURCES` (`github` after `wikipedia`, before `web_search`), `PAGED` (joins it), `PLAN` (the keys below,
  in `[sources]`), the registry, the hard-coded gap names and the `paced` getters in `fill`, the call in `ask` that passes the floor,
  the per-day count beside `web_search_queries`, the 422 count, and `check`'s cut of a day's requests;
- `engine/kb/crawlplan.py`: the refusal of `github = on` with `repo_max_mb = 0`;
- `engine/kb/crawlqueue.py` (`SOURCES`); `engine/kb/crawlrefill.py` (the policy GitHub's requests use: JSON only, no redirect, the
  generic User-Agent and the `Accept` header A recorded);
- `engine/kb/crawlapprove.py`: the preview names `github` when it is on and says GitHub's terms are the owner's to read, and the
  agent-topics line counts it among the sources topic text goes to;
- `engine/kb/crawlstatus.py` (the day's GitHub requests and refusals, read in the plan's day as `web_search_queries` is) and
  `engine/kb/crawlreport.py` (counts by source, floor rejects by reason);
- `docs/specs/population.md`: the repository rule of "Pacing, the type gate and the shared client" (a repository's root with
  `repo_max_mb` at 0 is still fetched as a page when it comes from another source, and `github = on` with `repo_max_mb` at 0 is
  refused when the plan is read), Discovery, the plan example in "The crawl plan" and its preview bullet, the source comment of the
  queue's table in "The queue and the seen list", "Status and the report", the sources row of "Built first"; `engine/README.md`;
- tests in `test_discover`, `test_crawlplan`, `test_crawlrefill`, `test_crawlqueue`, `test_crawlapprove`, `test_crawlstatus`,
  `test_crawlreport`, `test_crawlchain`.
**Steps:**
1. Tests first: the plan keys `github` (off by default), `gap_github_s` (default 10, at least 7, a margin over 10 a minute),
   `github_per_day`, `github_min_stars` and `github_size_factor` (defaults from A), each bounded and refused when malformed;
   `github = on` with `repo_max_mb = 0` refused; a refill that asks GitHub at most once in the gap and stops at the day's count; a
   refusal that turns the source off for the day; a 422 that skips one query; rows with source `github` accepted by the queue;
   `discover-check` listing the source and cutting its requests to the day's count; the preview naming it and its terms; the status
   and the report counting it.
2. A chain test: a fake `api.github.com` answer gives a repository whose archive (served as in the chain test of the earlier plan)
   goes through fetch, the real scan, `kb-repo-docs`, judge and card to a kept book.
3. Wire the source in, and update the spec and the README.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_discover engine.tests.test_crawlplan engine.tests.test_crawlrefill engine.tests.test_crawlqueue engine.tests.test_crawlapprove engine.tests.test_crawlstatus engine.tests.test_crawlreport engine.tests.test_crawlchain engine.tests.test_srcgithub`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-07-find-github-repositories-and-markdown-files-for-a-topic#D`.

### Increment E — Web-search queries aimed at Markdown files

**Outcome:** a share of web searches asks LangSearch for results on the plan's chosen domains, so Markdown and text files reach the
queue, with the defaults A measured.
**Dependencies:** A, D.
**Affected areas:** `engine/kb/srclangsearch.py` (an optional domain list in the request, and an optional filter of result
addresses by suffix), `engine/kb/discover.py` (the plan keys `web_search_markdown_share`, `web_search_markdown_words` and
`web_search_markdown_domains`, and which searches are Markdown searches), `engine/kb/crawlapprove.py` (the preview shows the share,
words and domains), `engine/kb/crawlreport.py`; `docs/specs/population.md` (Discovery, the plan example), `engine/README.md`; tests
in `test_srclangsearch`, `test_discover`, `test_crawlapprove`, `test_crawlreport`.
**Steps:**
1. Tests first:
   - the words and the domain list come from the plan only: the words at most 3, plain letters and digits, so that the query with
     them stays within the source's 12 words (the topic's words are cut first); each domain a host name checked as the plan's other
     host lists are, at most 10;
   - a Markdown search adds the words and carries `includeDomains`, and keeps only addresses whose path ends in `.md`, `.markdown`
     or `.txt` (case ignored), counting the others as dropped; other searches are unchanged;
   - the share of Markdown searches follows `web_search_markdown_share` and counts against `web_search_per_day` like any search;
   - by default the share is 0, and the words and domains are those A recorded;
   - the preview shows the share, words and domains; the report counts Markdown searches, queued and dropped addresses.
2. Implement, and update the spec (with A's numbers) and the README.
**Verification:** `engine/.venv/bin/python -m unittest engine.tests.test_srclangsearch engine.tests.test_discover engine.tests.test_crawlapprove engine.tests.test_crawlreport`.
**Evidence:** one local commit with the trailer `Plan: 2026-12-07-find-github-repositories-and-markdown-files-for-a-topic#E`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. E changes `discover.py`,
`crawlapprove.py` and `crawlreport.py` after D, so `test_discover`, `test_crawlapprove` and `test_crawlreport` are
rerun after E. Nothing wider is run unless a review names a reason.

## Risks and sensitive actions

- **Requests to outside services in Increment A**, to `api.github.com` and `codeload.github.com` (no key, HEAD only for codeload) and
  to LangSearch (with the owner's key, through the crawl's source), each only on the owner's go-ahead, through the engine's guarded
  client, and within the numbers in its steps. Nothing downloaded is opened.
- **A new network host and an untrusted JSON parser** (`srcgithub.py`), and the root parser that guards the addresses it makes: the
  `security-reviewer` agent reviews C and the parser change of B (the owner said yes on 2026-12-07).
- **Externally visible once on:** the crawl sends search requests to `api.github.com` without authentication and with a generic
  User-Agent, at most `github_per_day` a day, and fetches the repositories it finds from `github.com` and `codeload.github.com`
  within `per_domain_per_day`. GitHub may refuse a generic User-Agent; the source then stays off for the day.
- **Disk:** more repositories reach the queue; each is at most `repo_max_mb` (25 in the owner's plan).
- **Owner actions after the work is on `main`, each in the owner's terminal:** set `github = on` and, if wanted,
  `web_search_markdown_share` in the crawl plan; approve the crawl; remove the stop file.

## Review record

**The owner's answer on the security review**, 2026-12-07: yes, the `security-reviewer` agent reviews C and B's parser change.

**Round 1: the `reviewer` agent.** Two blocking findings and twelve not blocking; all applied:
1. B would have refused a trailing slash that the spec, `root` and its tests accept, and "canonical form" was not defined: B now
   keeps one trailing slash and defines the form as `webaddr.canon_address`'s; the spec's Safeguards line and `test_crawlfetch` are
   named; only `advisories`, `copilot` and dot-only names are new.
2. Floor rejects put in `rejected` would be queued, or kept as permanent seen rows: they are now counts only (Assumptions, C).
3. `github = on` with `repo_max_mb = 0` would fetch repositories as pages: now refused when the plan is read.
4. `crawlstatus.py`, its test and the spec's status section are named in D.
5. The preview in `crawlapprove.py` must name the source and its terms: named in D, and in E for the domain list.
6. The parts of `fill`, `ask` and `check` that name sources, the place in `SOURCES`, `PAGED` and the size key's name are fixed; the
   gap is stated as holding within a refill.
7. Headers: the source sets none; D's policy in `crawlrefill` holds them, with the generic User-Agent (Assumptions).
8. The query rule now names `AND`, `OR`, `NOT`, parentheses, every `name:value` and the length; a 422 skips the query only; the fork
   qualifier waits on A.
9. A's probe uses the guarded client, requests no address from the unrestricted searches and opens nothing it downloads.
10. Pinned hosts: none added (Non-goals).
11. The spec sections D edits are named.
12. The description floor of the roadmap candidate is kept, as presence only.
13. E always ends in a commit (since round 1 of Codex, E is built in every case).
14. A sets `github_per_day` against `queued_per_domain` and the owner's `per_domain_per_day`; the least gap is 7 seconds.
Also stated: no `[agreed]` line changes, and `includeDomains` narrows a search, not what may be fetched.

**Round 1: Codex** (`ask-codex`, gpt-5.6-terra, through the review engine). One major finding, applied: the Markdown half was
optional after A, but the roadmap candidate requires it. E is now required, and A only sets its defaults; the share stays 0, off,
until the owner sets it.

**Round 2: Codex.** Two major findings, both applied:
1. A domain filter alone does not aim a search at Markdown: a Markdown search now also adds the plan's `web_search_markdown_words`
   and queues only addresses ending in `.md`, `.markdown` or `.txt`, counting the rest (criterion 7, E, A step 5).
2. The spec's type-gate rule fetches a repository root as a page when `repo_max_mb` is 0, which reads against the new refusal: D now
   edits that paragraph, keeping the rule for other sources and adding the refusal of `github = on` with `repo_max_mb` at 0.

**Round 3: Codex** (gpt-6.1-sol). No meaningful findings; converged. 3 rounds of 3.

## Deferred work

- A GitHub token for code search and a higher search rate, if the owner ever wants one.
- Repositories found by following the links of kept papers and pages.
- A gap between GitHub requests that holds across refills, if the spacing of runs proves too close.

## Result

Empty until work starts.
