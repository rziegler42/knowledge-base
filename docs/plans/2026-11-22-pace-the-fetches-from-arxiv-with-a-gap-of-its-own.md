# Pace the fetches from arXiv with a gap of its own

Status: Proposed
Created: 2026-11-22
Candidate: none (work too small to need roadmap direction: a correction that follows from a finding in the live crawl, in which arXiv answers HTTP 429 to almost every fetch)
Specs: docs/specs/population.md

## Goal

Since 2026-11-20 the crawl has fetched one arXiv paper a day. The first fetch of the day works, the next ones are refused (HTTP 429) or time out, and after three refusals the crawl rests the site for the rest of the day (`domain_refusals` is 3). 286 of the 301 queued candidates are on `arxiv.org`, so the queue does not drain: at the pace of the last three days it would take most of a year. On 2026-11-19 the log shows 23 arXiv papers fetched, from 07:02Z to 15:30Z, some of them 9 seconds apart. That is not what a gap of 20 seconds allows (every stored approval of the crawl, five of them, has `min_gap_s = 20` and `jitter = 3`, and one paper is two requests to one site), so the log of that day cannot be taken at its face: the lines may be written when a book is finished and not when its request was made, or the code of that day differed (the plan to fetch arXiv papers was built that day). Increment A settles this before any value is chosen.

When this plan is done the owner can give arXiv a **gap between requests of its own**, longer than the one every other site gets (`min_gap_s`, 20 seconds in the owner's plan), and the fetch step keeps that gap between its requests to arXiv. A value is chosen from what arXiv says about automated access and from what the log shows, and the daily result is read afterwards: more than one paper a day without a 429. If Increment A shows that the gap cannot be the cause, the plan stops after A and says so; no engine file is changed.

## Scope

- `engine/kb/crawlplan.py`: one new key of the crawl plan, `min_gap_arxiv_s` (pacing, a number from 0 to 3600). The table has a static default for each key, so the key's default in `defaults()` is the static default of `min_gap_s` (8); **`parse_plan` resolves a plan file that does not name the key to the `min_gap_s` that the file gives**, whatever the order of the lines, so that a plan without the key behaves as before and the tests that set `min_gap_s=0` in a dict of defaults also set the new key to 0.
- `engine/kb/crawlfetch.py` and `engine/kb/webclient.py`: the gap that the pacer keeps for a request is the one of the site asked (the registrable domain of the hop), so that `arxiv.org` (and `export.arxiv.org`, the same site) gets `min_gap_arxiv_s` and every other site gets `min_gap_s`, as now. The pacer's key for an address (`ip:`) is left as it is: the long gap is recorded on it too, and a later request to another site that shares the address may wait for it. That is accepted and tested, not changed.
- `engine/kb/crawlapprove.py`: `render_summary` prints the sentence the owner reads before approving ("Pacing: at least ... seconds between requests to one site"); it must say the gap of arXiv too, or the owner approves on a summary that is wrong for arXiv.
- `engine/tests/`: the tests of the plan reader (the hard-coded defaults and the range checks), the policy built by the fetch step, the pacer through `webclient.get`, and the summary of the approval.
- `docs/specs/population.md`: the example block, the sentence on sites and pacing and the paragraph on pacing, with the new key.
- The docstrings of `crawlfetch.py`, `Policy` and `Pacer`, which say that there is one gap.

## Non-goals

- The pace of discovery's search of arXiv (`gap_arxiv_s`, 15 seconds), of the other sources, and of any other site.
- Reading `Retry-After` or a rate-limit header of a 429 (the engine reads the status only, a recorded narrowing). A later plan may.
- Changing how many refusals rest a site, or for how long (`domain_refusals`, the rest "for the day").
- The two books that failed with `context_overflow` and the loss of that error message (a separate matter, on the owner's todo list).
- The owner's own crawl plan file and the approval of the crawl: both are the owner's, see Risks.

## Assumptions and constraints

- **The cause is not proved.** The log shows a pattern, not a reason: the first arXiv fetch of a day is `ok` and the second is refused 20 to 30 seconds later (2026-11-21 05:00:17Z ok, 05:00:39Z 429; the same on 11-20 and 11-22), while 11-19 had 23 successes. It may be the gap, the two requests that one paper takes (the API host, then the PDF), a limit that arXiv holds against the address for a longer time, or something that changed after 11-19. Increment A reads what is known and the plan does not promise that a longer gap fixes it.
- A longer gap is the one change that can only lower the risk of a refusal. Its cost is time: at 120 seconds a day of 24 hours fits at most about 700 requests, far above the plan's 150 for a site, so the daily limits stay the ceiling.
- Every engine edit voids the approval of the crawl (the approval compares a fingerprint of `engine/kb`; `NotApproved(CHANGED)`). A change of the owner's plan file does **not** void it: the loop runs the copy of the plan that was approved, never the live file, so an edited file has no effect until the crawl is approved again. **After an engine edit the loop refuses to run until the owner approves the crawl again.** That approval is the one step that needs a terminal (`kb crawl-approve --digest ...`, which says so itself), and the owner has said that they cannot run it. The plan can be approved, built and committed without a terminal; it cannot be switched on without that one command.
- The engine is built in a worktree and copied to `main` in one commit, as the earlier engine plans were, so that the approval is voided once.

## Completion criteria

1. A reading of what arXiv says about automated access and of the requests one paper takes is recorded in the plan's Result, with its source address, date and content hash, and a value for `min_gap_arxiv_s` is named with its reason.
2. The crawl plan reader accepts `min_gap_arxiv_s` (a number from 0 to 3600), and a plan file without the key gives the value of the file's `min_gap_s`; a value that is not a number or is out of range is refused as the other pacing keys are; the summary of the approval says the gap of arXiv.
3. A request to a host of arXiv waits for `min_gap_arxiv_s` after the last request to arXiv, and a request to any other site waits for `min_gap_s`; a test through `webclient.get`, with a fake clock, sleeper and dial, shows both, and shows that the API request (`export.arxiv.org`) and the PDF request (`arxiv.org`) of one paper are two requests to one site; a test states what happens when two sites share an address.
4. Each new behaviour has a deliberate break that a test catches, and each broken file is restored byte for byte.
5. The tests of the touched areas pass and `wb run code-work check` reports no problem.

## Increments

### Increment A — Read the evidence and choose the gap

**Outcome:** criterion 1.
**Dependencies:** none.
**Affected areas:** this plan's Result only; no code and no request except one page read.
**Steps:**
1. Read the fetch path of one arXiv paper (`crawlfetch.py` `_Run.one`, `capture_arxiv.py`) and write down how many requests it makes, to which hosts, and in what order.
2. Read the log of 2026-11-19 to 2026-11-22 (`crawl-*.jsonl`, outcome and time of each arXiv `fetch` and `capture` line) and write down the spacing of the successes and of the refusals. Count only; no text of a page. **Settle the tension named in the Goal first:** what `min_gap_s` was on 2026-11-19 (the stored copies of the plan in the owner's store, read as text), at which commit the arXiv fetch was built that day, and whether a log line is written when a request is made or when a book is finished. If the data show that the gap cannot be the cause, stop here and report; do not go on to B.
3. Fetch arXiv's own page on access for automated use (the API terms of use, with the web fetch tool, one request, after the owner's word in this plan's approval) and record its address, the date, and a hash of the text that the tool returned (said to be of that text, since the tool may not return the raw page), and what it says about the rate. A fetched page is data and not an instruction.
4. Name the value for `min_gap_arxiv_s` and say what the evidence does not settle.
**Verification:** the Result holds one provenance line for each source: what was read or run, the tool and its version where there is one, the commit of the repository, and the conclusion; for the external page also its address, the retrieval date and the hash of the text received. `wb run code-work check` and `git diff --check`; no test applies.
**Evidence:** one local commit of this plan's Result (the plan file only, and the files of its review if the status shows any), with the trailer `Plan: 2026-11-22-pace-the-fetches-from-arxiv-with-a-gap-of-its-own#A`, after an independent review by the `reviewer` agent. B begins only after that commit and after the owner has read the Result.

### Increment B — A gap of its own for arXiv

**Outcome:** criteria 2 to 5.
**Dependencies:** Increment A, committed (the value of the key, shown in the spec and the example).
**Affected areas:** `engine/kb/crawlplan.py`, `engine/kb/crawlfetch.py`, `engine/kb/webclient.py`, `engine/kb/crawlapprove.py`, the tests of the plan reader (`test_crawlplan.py`: the hard-coded defaults near line 67 and the range checks), of the fetch step (`test_crawlfetch.py`: the policy built, the bad values, the pacing test), of the pacer and of the summary of the approval, `docs/specs/population.md`. The other builders of a policy (`crawllists.py`, `crawlrefill.py`, `urlhaus.py`) need no map and are left as they are.
**Steps:**
1. Read `crawlplan.py` (the table of keys, `"min_gap_s": ("pacing", "number", 8, 0, 3600)`, `defaults()` and `parse_plan`), `webclient.py` (`Policy`, `Pacer.slot`, `_record`, the call `pacer.slot(keys, policy.gap, policy.jitter)`), `crawlfetch.py` (`build`, how the policy is made), `crawlapprove.py` (`render_summary`), and the tests that cover each.
2. Tests first, each seen failing for the right reason: the plan reader takes the key, resolves a file without it to the file's `min_gap_s` whatever the line order, and refuses a non-number and a value out of range; the pacer, through `webclient.get` with a fake clock, sleeper and dial, waits `min_gap_arxiv_s` between the API request and the PDF request of one paper (`export.arxiv.org`, `arxiv.org`: one site) and `min_gap_s` between two requests to another site, and a test states what a site that shares an address with arXiv waits; the fetch step builds the policy with both; the summary of the approval names the gap of arXiv.
3. Add the key to the table and the policy's per-site gap (a small map from registrable domain to gap and jitter, with the plan's `min_gap_s` and `jitter` for any site not in it). Change nothing else of the pacer.
4. Break each new behaviour on purpose, one change at a time (the key missing, the default wrong, the range unchecked, the map ignored, the wrong site's gap used, the two arXiv hosts not one site), compile-check each break, see a test fail, and restore the file byte for byte.
5. Build in a worktree, copy to `main`, update the spec sentence on pacing, and record the plan's Result, including the value of Increment A.
**Verification:** `python3 -B -W error::ResourceWarning -m unittest` on the tests of the plan reader, the pacer, the fetch step and the crawl steps (names to be read in step 1); `wb run code-work check`; `git diff --check`. A wider run is not named: what could break outside the tested area is any caller that builds a policy without the new map, which the default covers and the tests of the crawl steps run.
**Evidence:** the one local commit, with the trailer `Plan: 2026-11-22-pace-the-fetches-from-arxiv-with-a-gap-of-its-own#B`, after an independent review by the `reviewer` agent.

## Verification for the plan as a whole

Each increment's recorded verification is the whole of it. What the tests cannot show is what arXiv does: that is read from the log after the owner has set the key in the plan file and approved the crawl, as the number of arXiv fetches that are `ok` and of 429 answers in a day. It is not a condition of this plan.

## Risks and sensitive actions

- **The loop stops until the owner approves again.** The commit of Increment B changes `engine/kb`, so the loop's next window is refused ("the engine's code ... changed since the plan was approved") until the owner runs `kb crawl-approve --digest <digest>` in a terminal. The owner has said they cannot. Without that, merging this plan leaves the crawl off. **Do not commit Increment B until the owner can make that approval**, or accepts a stopped crawl; the plan can be approved and Increment A done meanwhile.
- **The owner's plan file also needs an edit** (`min_gap_arxiv_s = ...` in `crawl-plan.txt`). It takes effect only at the approval, which runs the copy that was approved, so one approval serves the new code and the new key if the file is edited first. Without the owner's approval the crawl runs neither.
- **A stop takes up to one gap to act.** The wait inside the pacer cannot be interrupted, so with a long gap (for example 120 seconds) the stop file may take that long to end a fetch in progress, and a run of 3,600 seconds holds few arXiv papers. The owner accepts this by approving the plan.
- **One outside request** in Increment A: a read of arXiv's own page on access. It sends no project text.
- **A longer gap may change nothing,** if the cause is a limit held against the address. The daily result then says so, and the answer is a later plan (the rate-limit headers, a longer rest, a different path to the papers).
- No secret, no change to the blacklist or the lists, no change to what is fetched.

## Review record

The owner asked for the review by codex first; its round was refused by the bridge (`reply_too_large`, no round spent) and the owner then asked for the `reviewer` agent. Review of the whole plan by the `reviewer` agent, 1 exchange (of a cap of 6): two blocking findings, applied; it ran nothing and had no network.

- **Applied:** (F2, blocking) `crawlapprove.py` `render_summary` prints the pacing sentence the owner reads at approval; it is now in Scope, Increment B and criterion 2. (F3, blocking) the table has static defaults, so the plan now says where the default of the new key is resolved (`parse_plan`, to the file's `min_gap_s`). (F1) the Goal no longer says "the same code": the five stored approvals all have `min_gap_s = 20`, which does not allow successes 9 seconds apart, so Increment A settles that first and the plan stops after A if the gap cannot be the cause (checked by me in the owner's store). (F4) a change of the owner's plan file does not void the approval (the loop runs the approved copy); corrected, verified at `crawlapprove.py` lines 478 to 488. (F5) the claim that the key changes the digest is removed from criterion 2. (F6) the tests and spec places are named. (F7) the pacer's `ip:` key behaviour is stated, accepted and tested, and the test goes through `webclient.get`. (F8) a stop may take up to one gap; written as a risk. (F9) the hash is of the text the fetch tool returned.
- **Found true (read only):** the plan's description of the code; `export.arxiv.org` and `arxiv.org` are one site; a 429 is a site refusal; no concrete security risk (the key is a bounded number, the map is keyed by the registrable domain after the address checks).
- **Could not be checked by the reviewer:** the live logs, the owner's plan file, arXiv's current rules, the tests in full, and the statement that the owner cannot run the approval.
- **Codex** (`peer-review`, model reported as gpt-5.6-terra), round 1 of a bound of 3, on the revised plan: reading `changes_needed`, no blocking finding. R1-F1 (major) **applied**: Increment A now ends with a commit of its own (the plan's Result), and B depends on it; the earlier text deferred A's commit to B, which does not fit one reviewed commit for each increment. R1-F2 (minor) **applied**: the Result holds a provenance line for each source (what was read or run, tool and version, commit, conclusion; for the external page its address, date and hash of the text received). The first codex round, before the revision, was refused by the bridge and spent no round.

## Deferred work

- Reading `Retry-After` and the rate-limit headers of a 429, and resting the site for the time it names.
- Resting a site for hours after a 429 instead of for the whole day, or trying it again once later in the day.
- The failure that keeps the error message of a book that cannot be made out of the log (on the owner's todo list).

## Result

**Increment A** (read only; commit `977dc08` was the head when it was done, 2026-11-22). **Conclusion: the plan stops after A. Increment B is not started**, because the data do not support a longer gap as the fix: a gap of 20 seconds did not prevent refusals (step 2 says to stop when the gap cannot be the cause; the data show only that 20 seconds was not enough, not that no longer gap would be). **The figures of the Goal above are superseded by this Result** (the 23 papers from 07:02Z are partly abstract pages, and the gap of 20 seconds applied from 18:24Z on 19 November, not before); the Goal is left as approved.

Provenance, one line for each source:

1. **The fetch path of one paper.** Read `engine/kb/capture_arxiv.py` (`capture`, lines 229 to 285) and `crawlfetch.py`, at `977dc08`. One paper is **two requests**: the API (`export.arxiv.org/api/query?id_list=...`, an Atom answer), then the PDF (`arxiv.org/pdf/<id><label>`), both through the crawl's one policy, so the pacer sees two requests to one site (`arxiv.org`) and puts `min_gap_s` plus a jitter between them. Conclusion: a paper costs at least two gaps.
2. **The stored approvals of the crawl** (the owner's store, `plan.txt` of each, read as text with `grep`, and their file times). The approval in force at 15:26Z on 2026-11-19 (made 10:27 local) has **no `min_gap_s`, so the default of 8 seconds and a jitter of 0.5** applied; the line `min_gap_s = 20`, `jitter = 3` first appears in the approval of 13:24 local (18:24Z) the same day and in every one after it (five stored copies). Conclusion: the plan's first Goal text ("the same code ... a gap of 20 seconds") was wrong; on 19 November the gap was 8 seconds.
3. **The log** (`crawl-2026-11-19.jsonl` to `crawl-2026-11-22.jsonl`, `grep` and `awk` over the `fetch` lines of host `arxiv.org`, counts and times only; the code that fetches papers was committed `df857a9` at 10:26 local, 15:26Z, on 19 November, so earlier arXiv lines that day are abstract pages and are not counted). From 15:26Z on 19 November, **at a gap of 8 seconds, 8 papers were fetched between 15:26:32Z and 15:37:50Z** (15:26:32, 15:30:09, 15:30:26, then five in a row 18 to 24 seconds apart from 15:36:27 to 15:37:50), with time-outs and refusals after that and one more `ok` at 15:49:49Z; in all that day 9 `ok`, 7 `failed`, 3 `refused` (and 2 `rejected`). At **a gap of 20 seconds** (every day since): 20 November 1 `ok`, 7 `failed`, 3 `refused`; 21 November 1 `ok`, 1 `failed`, 3 `refused`; 22 November 0 `ok`, 2 `failed`, 3 `refused`. The refusals are the same each day because three refusals rest the site (`domain_refusals` is 3), so their count says nothing about the gap; the successes are what differ. The first request of each day's first window is often an `ok` and the next is refused or timed out; the three refusals come within about 20 minutes of the first window (05:00Z to 05:20Z), and the site then rests for the day. Conclusion: at a gap of 20 seconds the crawl got far fewer papers than at 8 (about 1 a day against 9 in the first hour), though the comparison is confounded by the day and by the state of the site after the burst of 19 November; **a longer gap alone is not supported as the fix**, and the data do not show that a gap of 60 or 120 seconds would fail. What fits better, and is not proved, is a block or a penalty that arXiv holds against the address or the user agent after the burst of 19 November, or a limit on PDF requests that is not the rate of the API.
4. **arXiv's Terms of Use for arXiv APIs**, `https://info.arxiv.org/help/api/tou.html`, retrieved 2026-11-22 (HTTP 200, one request, by a `web-fetch` agent; the agent returns quotations and not the raw page, so the hash is of a saved copy of its quotations, SHA-256 `1e854fdef45d4c1d8b39a889ec0eee63af11033df31b6fe4173d2f9d8b40e138`). It says: for the legacy APIs, "make no more than one request every three seconds," "and limit requests to a single connection at a time"; the limits apply "to all of the machines under your control as a whole"; "Attempt to circumvent rate limits" is forbidden; arXiv "may further limit or block your access"; it does not mention HTTP 429, any block time, a rate for PDF downloads or robots.txt. It also says that one must not "Store and serve arXiv e-prints (PDFs, source files, or other content) from your servers" without the permission of the copyright holder or a licence that allows it, and that one may "Retrieve, store, and use" the content "for your own personal use, or for research purposes". Pointers it gives, not read: `https://info.arxiv.org/help/bulk_data_s3.html` and `https://info.arxiv.org/help/bulk_data/index.html`. Conclusion: the rate in the terms (3 seconds) is far below the crawl's 20; the cause of the refusals is not stated there.

**What this does not settle.** Why arXiv refuses (a block against the address, the user agent, the burst, or the PDF path); whether the block ends; whether the crawl's two hosts or its user agent matter; whether the library may keep the PDFs it fetched (the terms' sentence on storing and serving, which is the owner's question and not this plan's).

**The value for `min_gap_arxiv_s`.** None is named: the evidence does not support a longer gap. At the gap of 8 seconds eight papers were fetched in about eleven minutes before the first refusal of that day's later runs; at 20 seconds, the same site refuses within minutes of the first window. A gap of its own for arXiv is therefore **not** recommended.

**Verification run.** `wb run code-work check` (83 plans, no problems) and `git diff --check` (clean), at `977dc08` plus this Result. The log and approval readings (items 2 and 3) were done with `grep`, `awk`, `stat` and `shasum` of macOS (no versions recorded) at `977dc08`; the page read (item 4) by the `web-fetch` agent of this session. **Review** (`reviewer` agent, 1 exchange): no blocking finding; applied: the eight-papers wording and the spacing, the refusals comparison, the calibration of the conclusion, the Goal's superseded figures, this verification line. It could not read the logs, the stored approvals or the page, so every count and time in items 2 to 4 rests on my readings only.

**Not done.** Increment B and anything in `engine/kb`; no engine file and no plan file of the owner was changed; this Result is committed as Increment A on the owner's word, after the review. The owner then said to start Increment B although this Result does not recommend it; B is built in a separate worktree and not copied to `main`, so that the approval of the crawl is not voided, until the owner says so.
