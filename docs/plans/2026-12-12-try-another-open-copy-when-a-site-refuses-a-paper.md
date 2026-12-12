# Try another open copy when a site refuses a paper

Status: Completed
Created: 2026-12-12
Candidate: none (builds a rule that `docs/specs/shelf.md` already agrees and `docs/specs/population.md` lists as designed and built later)
Specs: population, shelf

## Goal

When a site refuses a paper that OpenAlex gave, the crawl looks for another openly available copy of the same work and fetches that instead, as the spec of the shelf agrees: "On a refusal ... it backs off, records the refusal, and looks for another openly available copy of the same work". Papers already failed for that cause are looked up too.

Measured on 2026-12-12, engine at commit `5ac1b54`, on the queue read only with `sqlite3`: 612 rows were failed, 235 of them refused with HTTP 403 and 81 because a redirect led to a site stopped for the day; 263 failed OpenAlex rows were refused with 403 or 429, or stopped. One request to `api.openalex.org/works` with 50 of their work ids, drawn at random with a script, no key: by the order of copies below, 9 had an open copy on PubMed Central, 12 a PDF in another repository, and 29 neither (none had one on arXiv). At that rate about 110 of the 263 would have a copy to try. Whether the copies can be fetched is not measured, but for PubMed Central, where the queue shows 26 rows kept and no failed row at such an address.

## Scope

- A lookup, by work id, of the locations of an OpenAlex work whose row was refused or put off for a stopped site.
- One new `queued` row for the best copy.
- The rows already failed for those causes, a bounded number in each run, with no command of their own.
- What says it: the two specs, the README, the daily report.

## Non-goals

- Anything that gets past a refusal: no changed user agent, proxy or pace, and no address picked to reach the refusing site another way. Only a copy that OpenAlex lists as open, on arXiv, PubMed Central or a repository.
- A repository's record page, which holds an abstract and not the work.
- A second copy when the first one fails.
- Rows of the web search, of Wikipedia or of arXiv, and causes other than those below (a redirect refused, a timeout, a page gone, our own limit of a site for the day).
- A copy found by title or author, or from any source but OpenAlex.
- A new key of the crawl plan, or a change to the schema of the queue.

## Assumptions and constraints

- **Which works.** A row of source `openalex` with the source id of an OpenAlex work, whose reason says that the site refused (HTTP 401, 403, 429 or 451) or that the site it leads to is stopped for the day, queued for another try or failed.
- **Asked once.** A counter that never resets, one for each work id, records that the work was looked up, as discovery records a walked work. It is not kept in the reason of a row, which the next try writes over. A work that OpenAlex's answer does not hold counts as looked up with no copy. A work whose copy a cap of the queue turns away, or whose only copies are PDFs while PDFs are off, is marked for the day only and looked up again another day.
- **Which copy,** from the locations marked open, in this order: an arXiv address, taken as the arXiv paper, as discovery does; the article page on PubMed Central; the PDF address of a location whose source is a repository. The arXiv and repository copies are PDFs and are taken only while `crawlfetch.pdf_limit` gives a limit. An address on `doi.org` or `hdl.handle.net` is not a copy.
- **Never a site that refused.** A copy is not taken on the registrable domain of the refused row's address, nor on any domain that was charged a refusal (the counter `refusal:<site>`) on the plan's day of the row's last refusal or on the day of the lookup. The queue does not keep on the row which site answered after a redirect, but it charges that site's counter on the day it refuses, so this covers it, and the stopped site of a put-off row with it. It also turns away a site that refused only something else that day. A work whose copies are all turned away this way counts as looked up with no copy.
- **A repository copy must arrive as a PDF.** The fetch step takes for such a row (`found_from` of a copy, an address that is not a PubMed Central article page; an arXiv copy is fetched as a paper) only a response that is `application/pdf`; any other is rejected as not a PDF, and no book is kept of a record page that stood behind a PDF address.
- **The checks of a discovered address:** the queue is given the same canonicaliser that takes keys out (`_without_keys`) and the same function of the blocklists (`is_blocked`) as discovery. A blocked or unusable copy is passed over for the next in the order.
- **The new row** takes the source id, topic, weight and depth of the old one, with `found_from` naming the work it is a copy of (`copy:openalex:W...`), under the queue's caps and duplicate rule.
- **Which source a copy came from is in the book's manifest,** as the spec of the shelf agrees: the capture already keeps the address it fetched among the book's identity keys (the arXiv id for an arXiv paper), and the event `crawl_found` keeps `source` and `found_from`. So the manifest shows the site the copy came from and that it is a copy of which work, with no new field.
- **The old row.** One still queued for another try ends `failed` with no further try, when a new row was queued for its copy or the queue already holds that copy as queued, fetching or kept. Its reason is left as it is. One already failed is not changed at all. With no copy, nothing changes. Only `crawlstate` changes a row or a counter. A run that stops between the new row and the old one asks again, finds the copy held and ends the old row.
- **Cost and requests.** At most one request a run, for at most 20 works, the oldest rows first, through the client, key and pacing (`gap_openalex_s`) that discovery uses for OpenAlex. It honours and records `source_off:openalex`, and none is made when the plan has `openalex` off. It sends work ids only. It runs before the measure of loaded and unserved topics, so that a topic is not marked unserved while a copy is about to be queued.
- A copy is fetched by the ordinary fetch step, under the blocklists, the limits of a site, the daily ceilings and the judgement of the book. So copies take places in the daily 200.
- The change is in `engine/kb`, which voids the approval of the crawl. It is built and tested in a worktree and copied to the main checkout in one step.
- **Builder's choices, for the owner to accept with the approval of the plan:** the first refusal is enough to look (not the third); which causes count; the order of the copies; no record pages; one copy only; 20 works a run; no key to turn it off apart from `openalex`.

## Completion criteria

1. With a fake OpenAlex and a test queue: a refused row gets one new queued row for the copy of the order above, and the old row ends as described; a work is asked about once, also after its row is tried and refused again; a record page, an address on the refused row's domain, an address on a site charged a refusal on the row's day (the case of a redirect), a `doi.org` address, a location not marked open and a blocked address are not taken; an address that holds the OpenAlex key is not stored with it; with PDFs off no PDF copy is taken; a capped copy is asked about again another day and not the same day; a row of another source or cause is not asked about. A copy that the fetch step keeps makes a book whose manifest holds the copy's address and whose `crawl_found` names the work it is a copy of.
2. A refusal of OpenAlex, or an answer that is not what was expected, changes no row and no mark of a work, turns the source off as a refusal of discovery does, and does not fail the run.
3. At most one request a run and 20 ids in it, and nothing but the ids is sent beyond what discovery sends.
4. On a copy of the real queue, with real requests to OpenAlex **without the owner's key**, five passes; the Result records how many works got a copy of each kind, none, or a cap. The real queue is not changed by the trial.
5. The daily report counts the copies queued on its day, from the `found_from` of the rows.
6. The fetch step rejects a repository copy whose address answers with a web page and keeps no book of it, keeps one that answers with a PDF, and takes a PubMed Central article page and every other row as before.

## Increments

### Increment A — Queue another open copy of a refused paper

**Outcome:** a run of the crawl looks up copies for refused OpenAlex rows and queues them, old ones included.
**Dependencies:** none.
**Affected areas:** `engine/kb/srcopenalex.py` (the lookup and the choice of a copy), a new `engine/kb/crawlcopies.py` (which works, what happens to the rows), `engine/kb/crawlstate.py` (the mark and the end of an old row), `engine/kb/crawlrefill.py` (the call), `engine/kb/crawlfetch.py` (a repository copy is taken as a PDF only), `engine/kb/crawlreport.py`, their tests, `docs/specs/population.md`, `docs/specs/shelf.md`, `engine/README.md`.
**Steps:**
1. In a worktree, write the tests of criteria 1 to 3 first, then the change. The lookup runs in the refill step of every run, whether or not the queue needs a refill. Check that nothing reads `found_from` as a query or a work to walk.
2. Say it in the specs: in `population.md` move alternate copies out of "designed, built later" in the table of the first version, change the line that says no alternate copy is searched for, and state the rules above; in `shelf.md` say what of its rule is built (OpenAlex works only, one copy, no search by title).
3. Run criterion 4 on a copy of the queue in a temporary folder and record the counts.
4. Copy the change to the main checkout.
**Verification:** `engine/tests/test_srcopenalex.py`, `test_crawlstate.py`, `test_crawlrefill.py`, `test_crawlreport.py`, `test_crawlfetch.py` and the new `test_crawlcopies.py`; `wb run code-work check`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-12-try-another-open-copy-when-a-site-refuses-a-paper#A`.

## Verification for the plan as a whole

That of the one increment. No whole-suite run.

## Risks and sensitive actions

- The crawl will fetch from more hosts: repositories that OpenAlex names. Discovery already queues addresses that OpenAlex names, and the same checks apply.
- Copies carry their topic's weight and priority, and while they fill the queue above `queue_low` an ordinary refill of topics waits. At 20 works a run that is about 8 rows a run for some 13 runs.
- A repository copy is often an author's manuscript and not the published version.
- A repository PDF may be the wrong file or over the size limit; it is then rejected as any PDF is, and that work is not tried again.
- The old rows add requests to a few repositories, PubMed Central most; the daily limit of a site bounds them.

## Review record

- Reviewer agent, one round: blocking findings. Applied: the mark of a looked-up work is a counter and not the row's reason; arXiv copies are gated on PDFs as repository ones are; the key and blocklist checks and `source_off` are named; a failed row is not rewritten, so the report's counts of a day do not move; a batch of 20 and the effect on refills; our own limit of a site is no longer a cause; 401 and 451 are; `found_from` names the copy; the trial uses no key. A redirected row's refusing site is still not kept on the row.
- Codex through the review engine (`gpt-5.6-terra`), round 1: one finding, that a copy could be taken at the site that refused after a redirect; applied with the refusal counters of the day. Round 2: one finding, that the plan did not say the manifest records the source of a copy; applied by stating where it is already kept, with a check in criterion 1 and no new field. Round 3 (`gpt-6.1-sol`): no findings.
- Increment A, reviewer agent, one round: no blocking finding. Applied: a repository copy must arrive as a PDF (added to the plan and approved again); the two statements of the refusing-site rule say it is of the address queued; the docstrings of `crawlstate`; `www.` resolver addresses are not copies; an answer whose work has no list of locations marks nothing; a failed count of the report is said as unreadable; the Result records the trial.
- Increment A, codex through the review engine (`gpt-5.6-terra`), round 1: one finding, that the mark of a work put off for a day used the UTC date and not the plan's day; applied with a test. Round 2: no findings.

## Deferred work

- Copies for refused web-search and Wikipedia rows, which have no work id to look up.

## Result

Increment A, built 2026-12-12 in a worktree and copied to the main checkout.

- **Verification:** `test_crawlcopies`, `test_srcopenalex`, `test_crawlstate`, `test_crawlrefill`, `test_crawlreport` and `test_crawlfetch`: 708 tests, OK with `-W error::ResourceWarning`, in the main checkout.
  `wb run code-work check`: 129 plans, no problems.
- **Criterion 4** (five passes on a copy of the queue, real OpenAlex, no key; Python 3.15, at head ad2197b with this change): 100 works asked, 18 copies queued (11 PubMed Central, 7 repository PDF, 0 arXiv), 0 capped or
  marked for the day only, 69 with no usable copy, 13 whose copies were all on refusing sites. Whether the copies download was not tried.
- **Against the Goal:** 18 of 100 suggests about 50 of the 263 old rows, not the 110 estimated, which did not allow for the refusing-site rule or for works without an open location of these kinds.
- **Added during the increment:** a repository copy is taken as a PDF only (found by review; approved again by the owner).
- **Not done:** no security review; no run of the crawl itself with the change. The crawl approval must be given again.
