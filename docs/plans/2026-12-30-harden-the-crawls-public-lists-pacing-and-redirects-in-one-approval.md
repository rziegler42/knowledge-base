# Harden the crawl's public lists, pacing and redirects in one approval

Status: Completed
Created: 2026-12-30
Candidate: none (small corrections at the crawl's fetch boundary that follow from findings of earlier reviews, checked against the code on 2026-12-30, with the owner's decisions of the same day)
Specs: population.md, fetchers.md

## Goal

The faults that earlier reviews of the fetch, the public lists and the arXiv pacing recorded and left are corrected in one change,
so that the owner runs `crawl-approve` once for all of them. When the plan is done:

1. A public list whose address changed is judged by the floors alone (size, valid entries, share of lines that are hostnames), not by
   how much it differs from the copy of the old address, so the old copy cannot refuse the new one for good.
2. A list download that fails or is refused is not asked again within the hour, at an unchanged address and at a changed one alike;
   while it waits, the list's result carries the reason of its last attempt, so a required list with no copy stops the run with that
   reason. The hour holds for a failure whatever `refresh_hours` is: a list whose last download succeeded is asked again after
   `refresh_hours`, and one whose last download failed or was refused after one hour, even when `refresh_hours` is longer.
3. `weblists.list_hosts` gives the hosts of the list addresses in the form the matcher compares, so an IPv6 literal that carries an
   IPv4 address is exempted as that address, and the approval preview warns when a list address is on a host that serves the files
   of many owners.
4. The owner can reset one stored list with a command run in a terminal, and a list whose download failed or was refused at three
   refreshes in a row is shown as an alert in `crawl-status` and the day's report.
5. The host that an accepted list download finally came from, after its redirects, is recorded with the copy and let through the
   public host lists for that list's own downloads from the same address only, so a hostile list naming that host cannot freeze the
   refresh; `crawl-status` shows the recorded hosts and the approval preview says that they are let through.
6. With URLhaus recent mode on, the kept URLhaus entries are in the matcher before the lists refresh, so a list download that
   redirects to a kept URL is refused and the last good copy stays in use.
7. Each request waits until the later of two times: the turn that earlier requests on its keys left, as now, and the end of the
   last request on its keys plus its own gap. So a request with a short gap never lets the next request with a long gap go early, and
   no request goes earlier than it does today.
8. arXiv's own gap applies to its fixed hosts by name, in the crawl's fetch and in the owner's `kb capture`, not to whatever site the
   Public Suffix List makes of them; the three hosts keep one shared turn with discovery's requests to them.
9. Discovery's redirects and the list step's redirects pass the same check as a fetch's: a hop to a host that a fetcher holds
   exclusively (such as `liquipedia.net`) is refused for them.
10. A text whose declared length is over the plan's `text_max_kb` is refused before its body is read, and one with no declared length
    is refused once its body passes that limit, not the page cap; the row ends with the same reason and outcome as a text refused
    after its body today. A cut text is never filed.
11. `capture_url.is_public` refuses the IPv4-translated range and the platform service address itself, for every caller: the owner's
    captures and the admission of a request by address too.
12. An unexpected exception from a model entry's probe in the run's checks is read as an entry that did not answer, not a traceback
    that ends the run.

## Scope

- `engine/kb/weblists.py` (`_refresh`, `_accept`, `update`, `list_hosts`, a small record of each list's last attempt, the final host
  of an accepted copy, a reset of one list), `engine/kb/crawllists.py` (`_run`: the exemptions by list, the URLhaus load, the hop
  check), `engine/kb/crawlapprove.py` (the list hosts in the preview), `engine/kb/crawlstatus.py` and `engine/kb/crawlreport.py` (the
  alert and the recorded final hosts), `engine/kb/__main__.py` (the new owner command), `engine/kb/webclient.py` (`Pacer`, a gap by
  fixed host, a cap by type of answer), `engine/kb/fetchers/__init__.py` (a way to name the general fetcher), `engine/kb/crawlfetch.py`
  (the arXiv gap, the text cap), `engine/kb/capture_any.py` (the arXiv gap, the text cap),
  `engine/kb/crawlrefill.py` (the discovery policy's check
  and its arXiv key),
  `engine/kb/capture_url.py` (`is_public`), `engine/kb/crawlrun.py` (`_entries`).
- Their tests and the tests of their callers, named in each increment's verification.
- Where a document states a behaviour changed here, the sentence is corrected in place: at least the public lists sentences of
  `docs/specs/population.md` (around lines 194-199), its pacing and shared client sentences (around line 328), the hop check of `docs/specs/fetchers.md` (around line 127), and the new owner command in the root `README.md` beside
  `crawl-clear`, in its section on running the crawl unattended.

## Non-goals

- Any change to the crawl's page cap, or a memory limit on HTML conversion (the owner's decision below).
- A bound on the name lookups left running after their deadline. A refused lookup would fail at once where it now waits, use up the
  try of a row that made no request and count toward the circuit breaker; what such a refusal should be needs its own design.
- Logging, in the fetch step, a guard file that could not be read: the run already logs it at its start (`crawlrun.py` lines 213-215)
  and writes it again before the steps (line 272).
- `read`'s citation addresses: they are a display of stored addresses, not the fetch boundary.
- A change to how `fetchers.apply_limits` applies a fetcher's gap, or to the new gap by fixed host there. The policy it raises is the
  copy of one capture by a fetcher whose contacts are its own hosts, so neither reaches another host.
- A check of held hosts by IP address, or of a fetcher's key or contact file: `docs/specs/fetchers.md` (lines 195-197) already
  records them as not built.
- Downloading anything to find whether a list address redirects: the final host is learnt from the next accepted download.
- A change to how a refusal or a bot check met after a redirect is charged. Today the site that answered is charged, on purpose:
  it is how a publisher behind a DOI, a handle or any other redirecting link is paused when it refuses (`test_crawldays` lines
  277-299, `test_crawlsteps` lines 1034-1043, `docs/specs/population.md` line 265). A hostile redirect can therefore pause a third
  site for a day; that is availability only, and the visits stay bounded by `charge_hop`. The owner chose on 2026-12-30, after the
  review, to keep this rule.
- Restarting or stopping the owner's crawl loop, and making or removing the stop file.

## Assumptions and constraints

- **The owner's decisions of 2026-12-30**, on the recommendation in this session:
  - A refusal met on a redirect hop was first to be counted only for a site reached by its own candidate. The review showed that
    this undoes a deliberate, tested rule (Non-goals), and the narrower forms tried either broke those tests or reopened the hole;
    the owner then chose to keep today's rule, and the change is out of this plan.
  - The pacer keeps the later of two turns instead of overwriting. The review showed that the turn is never lowered today; what
    lets a long gap be cut short is that a request records its own gap for the next. Goal 7 is the form that does what the owner
    decided: no short-gap request lets a long-gap one go early.
  - The host an accepted list download came from is recorded and exempted for list downloads only; nothing is fetched to learn it now.
  - With URLhaus recent mode on, its kept entries are loaded before the lists refresh; a list address that URLhaus names is then
    refused, and the last good copy stays in use.
  - The 20 MB page cap stays as it is in this plan; the entry probe's exception goes into Increment F.
- **The agent's calls, made on the review's findings (the owner may change them at approval):** the alert counts a failed download
  as well as a refused one; a recorded final host is let through only for its own list and its own address; the lookup bound and the
  fetch step's guard file line are left out (Non-goals).
- **Read on 2026-12-30 at `a0b5b64`:**
  - `weblists.Matcher._refresh` (line 519) treats a copy from another address as due at once and sends no validators, but
    `_accept` (lines 578-607) still compares the new entries with the previous copy (`list_min_share`, `list_max_change`) whatever
    its source. A failed or refused download (lines 537-569) writes nothing, so `checked` stays old and the list is asked again at
    every run; at a changed address, in full. `update` (lines 505-507) stops the run for a required list with no copy, with the
    reason of its result or its status. `check_plan` holds `refresh_hours` to at least 1 (line 259).
  - `weblists.list_hosts` (line 280) takes `urlsplit(...).hostname` as it is; `_fold` (line 95) is what the matcher compares by.
  - `crawllists._run` (lines 84-110) builds one `exempt` set from `list_hosts` and URLhaus's host for every list download (line 88 has
    no `hop_check`), runs `matcher.update`, then reads the URLhaus key (`_remember_key`, line 103), and only then lets
    `urlhaus.Source.update` give the matcher the kept URLs. `Source.__init__` and `load_into` read no key (`urlhaus.py` lines
    179-243, 300-310). `Matcher.blocked` (lines 454-475) checks the owner's blacklist before any exemption and the URL lists after it.
    The approval preview names the exempt hosts (`crawlapprove.py` lines 200-203, 303).
  - There is no command to reset a stored list; `crawl-clear` (`__main__.py` line 259) is the pattern of an owner command that
    changes nothing without `--yes` and a terminal. It is documented in the root `README.md`, whose section is checked by
    `test_crawlschedule` (lines 456-489).
  - `webclient.Pacer.slot` (lines 176-198) waits until the latest turn of its keys, runs the request, then `_record` (line 165) sets
    each key's turn to `now + its own gap`: a gap-0 request after a gap-90 one leaves the next gap-90 request free to go at once.
    `_hops` (from line 568; the gap at line 616) takes the gap from `policy.site_gaps` by the site `webaddr.site_info` gives, under the
    key `site:<site>`; `crawlfetch` (lines 166-179) and `capture_any` (line 75) give `site_gaps={"arxiv.org": ...}`; discovery's policy
    has gap 0 (`crawlrefill.py` line 461). `capture_arxiv` asks `export.arxiv.org` and `arxiv.org`; `webaddr._ARXIV_HOSTS` (line 44) is
    `arxiv.org`, `www.arxiv.org`, `export.arxiv.org`, and `xxx.lanl.gov` and other hosts below `arxiv.org` are mirrors that `webaddr`
    routes to the paper and the crawl does not ask.
  - `fetchers.apply_limits` (lines 228-230) raises `policy.gap` and every site gap to the fetcher's gap, on the copy of the policy
    for one capture. The only fetcher with a gap, `liquipedia-api`, holds its host exclusively and contacts only it
    (`fetchers/liquipedia.py` lines 229, 797); the web fetcher has no contact list (`fetchers/web.py` line 33).
  - `crawlfetch` (lines 486-491) charges a refusal to the site that answered it when a redirect led there (`note_refusal`), and
    `crawljudge._reject_row` (lines 275-290) charges a bot check to `wall_site`, the site of the `address_final` of the book's
    `filed` event (lines 265-272). `test_crawldays` (lines 277-299) holds that a refusal after any redirecting host's redirect is
    charged to the site that answered, and `test_crawlsteps` (lines 1034-1043) that a bot check is charged to the site of the wall.
  - The discovery policy (`crawlrefill.py` line 461) checks each hop with `crawllists.address_hook` only, and its keyed policies take
    the same check (lines 512, 530, 572, 578); `fetchers.hop_check` (line 181) is what captures use.
  - `webclient._read_response` (lines 408-433) refuses a declared length over `max_bytes`, and a body that passes it (gzip: the
    decompressed body, `_Gunzip`), where `max_bytes` for a crawl fetch is the page cap; the text limit is applied by the capture after
    the body is read (`capture_url.py` lines 545-546), from `text_max_bytes`, which `fetchers/web.py` (line 25) passes. `classify`
    (`crawlfetch.py` line 249) makes "the response is larger than" and "the text is larger than" the same `TOO_LARGE` rejection.
  - `capture_url.is_public` (line 107) lets the IPv4-translated range (`::ffff:0:0:0/96`) and the platform service address through;
    only the crawl's client refuses them (`webclient._acceptable`, line 255). `agentworks` admits a request host through
    `is_public` (line 529).
  - `crawlrun._entries` (line 253) calls the entry probe with no `except`.
- Engine edits void the crawl approval, because its fingerprint covers `engine/kb/`. Every increment is built in one git worktree and
  committed there in order. Each increment is reviewed by the reviewer agent before its worktree commit, as the `run-increment`
  skill requires, within the caps that `wb settings` prints; the findings and what was done with them are recorded under the plan's
  Review record and Result. When all six are committed, and only when `pgrep -f 'python.*-m kb crawl-run'` finds no run, they are
  copied to main one increment at a time, in order. **Before each copy**, main's HEAD must be the commit expected (the plan's commit,
  then each earlier increment's commit in main) and `git status --porcelain` must list none of that increment's paths; otherwise
  nothing is copied and the owner is told. Each copy then takes the crawl's run lock with the main tree's own
  `crawlguard.acquire_run_lock` (stopping without copying if it is held), replaces each file of that increment atomically as that
  increment's worktree commit holds it (`git show <commit>:<path>`), and releases the lock. After each copy, main's diff against its
  HEAD for those paths must equal the worktree diff of that commit; the increment's verification is rerun in main, and the increment
  is committed through the commit helper with exactly its paths. A run that meets the lock ends at its first check as when two runs
  meet; a run after the first copy refuses at its fingerprint check until the owner's `crawl-approve`.
- The stored lists are read by the new code as they are: the record of a list keeps its fields, and the new attempt record is a file
  of its own that the old code does not read. No stored list is changed by the copy. Records stored today have no final host, so goal
  5 protects a list only from its next accepted download; until then the reset command is the remedy.
- The tests are run from the root of the tree being tested with the main tree's pinned environment and `KB_CONFIG_DIR` set to an
  empty folder: `/Users/rziegler/projects/knowledge-base/engine/.venv/bin/python -W error::ResourceWarning -m unittest
  engine.tests.<module> ...`. Below, that interpreter and its options are written `PY`.
- No test makes a real network request or a model call; model calls from a git worktree are refused anyway.

## Completion criteria

1. Each goal above has a test that failed before its change and passes after it.
2. The tests named in each increment pass, in the worktree and again in main.
3. The specs and the READMEs say what the code now does on each changed behaviour.
4. After the copy, `crawl-status` says the code is not covered by the approval, and the owner is told to run `crawl-approve`.

## Increments

### Increment A — The refresh of a public list

**Outcome:** goals 1, 2 and 3.
**Dependencies:** none.
**Affected areas:** `engine/kb/weblists.py`, `engine/kb/crawlapprove.py`, their tests and their callers' (named below), the public
lists sentences of `docs/specs/population.md`.
**Steps:**
1. Write a test that a list whose plan address changed is accepted from the new address although it differs from the old copy by
   more than `list_max_change` and is smaller than `list_min_share` of it, and is still refused by the floors (no valid entry, fewer
   than `MIN_ENTRIES`, most lines not hostnames). See it fail. Compare with the previous copy only when its record's `source` is the
   address asked.
2. Write tests that a download that fails, is refused or answers a status other than 200 or 304 is not asked again within an hour, at
   an unchanged address and at a changed one, and is asked once the hour has passed; that while it waits its result carries the
   reason of the last attempt, so a required list with no copy stops the run with that reason; and, through `crawllists`, that a run
   inside the hour makes no request. See them fail. Keep a small record of the last attempt of each list (its address, its time, its
   outcome, its reason and how many failed or refused attempts in a row), written as the list's record is (a plain file of the
   owner's in the private folder, replaced atomically), read with the same care. A
   damaged attempt record is read as none. The record is kept by the list's name: its time and its reason hold across a change of
   address (so a failure at the old address is waited out before the new one is asked), and the count of failures in a row
   restarts at the first attempt at a new address. Test a failure at the old address followed, within the hour, by a refresh with
   the new address in the plan, which makes no request; and a list with `refresh_hours` above one whose last download failed, which
   is asked again after one hour.
3. Write a test that `list_hosts` gives an IPv6 literal that carries an IPv4 address as that IPv4 address, as `_fold` does. See it
   fail, and fold.
4. Write a test that the approval preview warns when a list address is on a host that serves the files of many owners
   (raw.githubusercontent.com, gist.githubusercontent.com, a `github.io` or `gitlab.io` site, storage of a cloud provider), naming the
   host, and does not for the default addresses. See it fail, and add the warning with the hosts in one constant of `weblists`.
5. Correct the public lists sentences of the spec. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_weblists engine.tests.test_crawllists engine.tests.test_crawlapprove engine.tests.test_crawlsoak
engine.tests.test_crawlchain` from the worktree root: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval#A`.

### Increment B — A reset of one stored list, and an alert on a list that keeps failing

**Outcome:** goal 4.
**Dependencies:** A (the attempt record counts the attempts that failed or were refused in a row).
**Affected areas:** `engine/kb/weblists.py` (a reset of one list), `engine/kb/__main__.py` (the command), `engine/kb/crawlstatus.py`,
`engine/kb/crawlreport.py`, their tests and their callers' (named below), the root `README.md` beside `crawl-clear`.
**Steps:**
1. Write a test that the reset of one named list (`phishing_domains` or `public_suffix`) removes its record, its data file and its
   attempt record, and nothing else in the folder, under the crawl's run lock, refusing when a run holds the lock, a name that is not a
   list, and a folder that is not the private one. See it fail, and write it in `weblists`.
2. Write a test of a command run by the owner, `crawl-list-reset <name>`, that changes nothing without `--yes` and without a terminal,
   as `crawl-clear` does, and says what it removed. See it fail, and add it.
3. Write tests that `crawl-status` shows a list whose download failed or was refused at three refreshes in a row as an alert, with its
   last reason, and that the day's report says the same; and that a list that then succeeds shows none. See them fail, and add the
   alert.
4. Correct the root `README.md`. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_weblists engine.tests.test_crawlstatus engine.tests.test_crawlreport engine.tests.test_crawlguard
engine.tests.test_crawlschedule` from the worktree root: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval#B`.

### Increment C — The final host of a list download, and URLhaus before the lists

**Outcome:** goals 5 and 6.
**Dependencies:** B.
**Affected areas:** `engine/kb/weblists.py`, `engine/kb/crawllists.py`, `engine/kb/crawlstatus.py`, `engine/kb/crawlapprove.py`, their
tests and their callers' (named below), the public lists sentences of the spec.
**Steps:**
1. Write a test that an accepted download whose answer came from another address records the final host, folded and canonical, with
   the copy, and that a refused, failed or 304 answer records none. See it fail, and record it. Only the final host is recorded: a
   host passed through on the way is not, and stays under the public host lists.
2. Write tests that the list step lets a list's recorded final host through the public host lists for that list's own downloads, and
   only while the record's `source` is the address asked; that the other list's downloads and every other step's policy do not get
   it; that `crawl-status` shows the recorded hosts; and that the approval preview says, beside the hosts it names, that the host each
   list's last accepted download came from is let through too and is shown in `crawl-status`. See them fail. Give `list_get` the
   exemptions of the list it downloads; the URLhaus request keeps the exemption of its own host, as now. A recorded host is never
   let past the owner's blacklist or the URL lists.
3. Write a test that, with URLhaus recent mode on, a list download that redirects to a URL URLhaus keeps is refused and the last good
   copy stays in use. See it fail. Load the kept entries into the matcher with `urlhaus.Source(...).load_into` before `matcher.update`;
   the key is still read only after the lists, where `_remember_key` reads it now.
4. Correct the spec. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_weblists engine.tests.test_crawllists engine.tests.test_urlhaus engine.tests.test_crawlstatus
engine.tests.test_crawlapprove engine.tests.test_crawlchain` from the worktree root: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval#C`.

### Increment D — The pacer's gaps, and arXiv's gap by its hosts

**Outcome:** goals 7 and 8.
**Dependencies:** C (the same worktree).
**Affected areas:** `engine/kb/webclient.py` (`Pacer`, a gap by fixed host), `engine/kb/crawlfetch.py`, `engine/kb/capture_any.py`
and `engine/kb/crawlrefill.py` (the arXiv gap and its key), their tests and their callers' (named below), the pacing sentences of the spec.
**Steps:**
1. Write tests with a sleeper that moves the clock: a gap-90 request, then a gap-0 request on the same key, then a gap-90 request;
   the gap-0 request still waits out the first one's 90 seconds, as now, and the third waits 90 seconds from the end of the second.
   See the third fail. Keep for each key the end of its last request beside its turn, and have each request wait until the later of
   its keys' latest turn and their latest end plus its own gap and jitter. An end is pruned only once it is older than
   `MAX_PACER_WAIT_S`, 7,200 seconds (the most gap plus jitter a crawl plan allows, `crawlplan.py` lines 43-45), and a request whose
   gap plus jitter is above it is refused when it is made (in `_hops`, for the gap actually used, by host, by site or the default),
   since a policy's gaps can be changed after it is made (`fetchers.apply_limits`, `fetchers/liquipedia.py` line 229).
2. Write a test that arXiv's gap applies to `arxiv.org`, `www.arxiv.org` and `export.arxiv.org` by name under the one key
   `site:arxiv.org`, also when the suffix list given splits them into other sites, so that discovery's requests to them still share
   the turn; and that `xxx.lanl.gov`, another host below `arxiv.org` and an unrelated host get the default gap. See it fail. Give the
   policy a gap by fixed host, asked before the gap by site, and have `crawlfetch` and `capture_any` give those three hosts with
   arXiv's gap, and discovery's policies (`crawlrefill`, line 461, and each of the keyed
   policies at lines 512, 530, 572 and 578, which are made apart from it) give them with discovery's own gap of 0, so that all of them use the one key. Test the shared turn through the
   discovery policy and the fetch policy with a suffix list that splits the hosts: a discovery request to `export.arxiv.org` waits
   out the turn a fetch from `arxiv.org` left.
3. Correct the spec. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_webclient engine.tests.test_crawlfetch engine.tests.test_capture_any engine.tests.test_capture_arxiv
engine.tests.test_capture_repo engine.tests.test_capture_policy engine.tests.test_fetchers engine.tests.test_fetcher_liquipedia
engine.tests.test_crawllists engine.tests.test_urlhaus engine.tests.test_crawlrefill engine.tests.test_crawlchain engine.tests.test_crawldays
engine.tests.test_crawlsoak` from the worktree root: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval#D`.

### Increment E — The hop check of discovery and the lists

**Outcome:** goal 9.
**Dependencies:** D.
**Affected areas:** `engine/kb/crawlrefill.py` (the discovery policy), `engine/kb/crawllists.py` (the list step's check),
`engine/kb/fetchers/__init__.py` (the general fetcher), their tests and their callers' (named below), the hop check sentences of
`docs/specs/fetchers.md`.
**Steps:**
1. Write tests that a discovery request, and a list download, whose redirect leads to `liquipedia.net`, or any host a fetcher holds
   exclusively, is refused before the hop is made, with the fixed reason of `fetchers.hop_check`, while a hop to an ordinary host
   passes as before. See them fail. Wrap the discovery policy's check and the list step's hook in `hop_check` for the registry's
   general fetcher.
2. Correct the spec. Run the verification and commit in the worktree.
**Verification:** `PY engine.tests.test_crawlrefill engine.tests.test_crawllists engine.tests.test_fetchers engine.tests.test_crawlsoak
engine.tests.test_crawlchain` from the worktree root: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval#E`.

### Increment F — The text cap, the public address check, the entry probe; the copy to main

**Outcome:** goals 10, 11 and 12, and completion criterion 4.
**Dependencies:** E.
**Affected areas:** `engine/kb/webclient.py` (a cap by type of answer), `engine/kb/crawlfetch.py` and `engine/kb/capture_any.py` (the
text cap), `engine/kb/capture_url.py` (`is_public`), `engine/kb/crawlrun.py` (`_entries`), their tests and their callers' (named
below), the shared client sentences of the spec.
**Steps:**
1. Write tests that a text type whose declared length is over `text_max_kb` is refused before its body is read, and that one with no
   declared length, or a gzip one whose declared length is the compressed size, is refused once its decompressed body passes that
   limit, while a page keeps the page cap; and, through `crawlfetch`, that the row ends with the same reason and outcome (`TOO_LARGE`,
   rejected) as a text refused after its body today. See them fail. Give the policy a cap by type of answer, and have
   `crawlfetch.build` and `capture_any`'s policy set it from the text limit they give.
2. Write tests that `capture_url.is_public` refuses an address in `::ffff:0:0:0/96` that carries a private IPv4 address, and the
   platform service address however it is written; that the crawl's client still refuses them; and that `agentworks` no longer admits
   a request by address whose host is such an address. See them fail, and move the checks.
3. Write a test that an entry probe that raises is logged as an entry that did not answer and the run goes on. See it fail, and catch it.
4. Correct the spec. Run the verification and commit in the worktree.
5. Copy A to F to main as the constraints say, one increment at a time and each under the run lock, checking each diff, rerunning each
   increment's verification in main and committing each through the helper with exactly its paths. If a file of a later increment
   would need to change in main before its own copy, stop and tell the owner.
6. Run `python3 -m kb crawl-status` (read only, from `engine/` in main) and record in the Result whether it says the code is covered by
   the approval; it should say it is not. Tell the owner to run `crawl-approve`.
**Verification:** `PY engine.tests.test_webclient engine.tests.test_crawlfetch engine.tests.test_capture_url engine.tests.test_capture_any
engine.tests.test_capture_policy engine.tests.test_capture_repo engine.tests.test_agentworks engine.tests.test_crawlrun
engine.tests.test_crawlcopies engine.tests.test_crawlrefetch engine.tests.test_crawlchain engine.tests.test_fetcher_liquipedia
engine.tests.test_crawllists engine.tests.test_urlhaus engine.tests.test_crawlrefill engine.tests.test_capture_arxiv
engine.tests.test_crawlsoak engine.tests.test_crawldays` from the worktree root, and again in main after the copy: OK, the new tests seen failing first.
**Evidence:** the worktree commit, and in main the one commit through the helper with the trailer
`Plan: 2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval#F`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. Modules named in more than one increment
(`test_weblists`, `test_crawllists`, `test_crawlapprove`, `test_crawlstatus`, `test_crawlchain`, `test_crawlsoak`, `test_webclient`,
`test_crawlfetch`, `test_capture_any`, `test_capture_policy`, `test_capture_repo`, `test_fetchers`, `test_crawlrefill`,
`test_crawlcopies`, `test_crawlrefetch`, `test_crawldays`, `test_crawllists`, `test_urlhaus`, `test_capture_arxiv`,
`test_fetcher_liquipedia`) count at their last run for the earlier increments too; each increment's tests are run again
in main before its commit there. Nothing wider is run: each increment names the tests of the modules it changes and of their callers.

## Risks and sensitive actions

- The copy to main voids the crawl approval until the owner runs `crawl-approve`; the crawl's runs refuse until then. Each copy is
  made only when no run is under way, while it holds the crawl's run lock, for a few seconds.
- Increment A lets a list from a changed address in without the change limits. The address is the owner's, in the approved plan, and
  the floors still apply; a hostile copy at a new address can still replace the old one at once, as a first copy can today.
- Increment A makes a failed list wait an hour. A required list with no usable copy then stops the crawl for that hour, as it stops it
  now, with one download an hour instead of one a run. The wait holds across a change of the list's address too, so an owner who
  changes a failing address waits out the old failure's hour, or runs the reset of Increment B, which removes the attempt record.
- Increment B adds an owner command that deletes the stored copy of one list. It needs `--yes` and a terminal, takes the run lock,
  and touches only that list's own files; the next refresh downloads the list again.
- Increment C widens a list's own downloads by the final host of its last accepted download, learnt at run time and outside the
  approval digest. It applies only to that list and its recorded address, never past the owner's blacklist or the URL lists; a host
  is recorded only from a download that passed every check, and the downloads are text only.
- Increment D makes some requests wait longer than now (a long-gap request after a short-gap one on the same key) and none shorter:
  the turn that earlier requests left is still waited out. A policy with a gap plus jitter above two hours is refused; none in the
  engine sets one.
- Increment E refuses more redirects for discovery and the list downloads: only hops to a host that a fetcher holds exclusively,
  which today is `liquipedia.net` alone.
- Increment F refuses more addresses in `capture_url.is_public`, for the owner's captures and the admission of requests by address
  too; an owner capture with private addresses allowed is not affected.
- No secret, new network destination or model call is added. The change is at a network boundary; whether a security review runs is
  the owner's decision.

## Review record

**Plan review, 2026-12-30.** Two reviewers, on the owner's word: the review engine's model (Codex; `gpt-6.1-terra` in rounds 1 and
2, `gpt-6.2-sol` in round 3), 3 rounds of 3, and the `reviewer` agent, 2 exchanges of 6.

- Round 1 (engine): three major findings, all applied. A bot check reached through a redirect still charged the site that served
  it (first put in Increment E, then taken out with the rest of that change on the owner's word after exchange 3); each increment's own review before its commit (now in the constraints); a check of main's HEAD and of
  the paths before each copy (now in the constraints).
- Exchange 1 (agent): two blocking findings and fifteen others, all applied or answered by a change of scope.
  - The pacer fix as first written changed nothing, since a turn is never lowered; goal 7 now has each request wait its own gap
    from the last end as well as the turn left before it.
  - The bound on stuck name lookups would make a refused lookup fail at once, cost a try and feed the breaker; it is left out and
    deferred.
  - Applied: the root README and `test_crawlschedule` for the new command; `capture_any`'s arXiv gap; no `refresh_hours` clause
    that cannot apply; the reason a waiting list carries; the alert on failures as well as refusals; the final host per list and
    per address; no change to `urlhaus.py`; the log line of the refusing site; "refused", not "cut"; `agentworks` named for
    `is_public` only; the fetch step's guard file line left out; the held-host check by IP left to the spec, which records it;
    the hop check on the list step too; wider verification lines.
- Round 2 (engine): no finding.
- Exchange 2 (agent): two blocking findings and five others, all applied.
  - Waiting only its own gap would let a gap-0 request go straight after a long-gap one; goal 7 now waits the later of the two.
  - Increment E as written broke `test_crawldays` and `test_crawlsteps`, which hold the spec's rule that the publisher behind a
    resolver is charged; a redirect from a resolver now counts as the row's own site.
  - Applied: the row's site worked out as the wall's is; the URLhaus request keeps its own exemption; a named bound for pruning
    the pacer's ends; the tests of `crawldays`, `crawlsteps`, `crawlwithdraw` and the other callers in the verification lines.
- Round 3 (engine): two major findings and one minor, all applied. The attempt record now holds across a change of address, with
  only its count restarting; discovery's policies use the one arXiv key; a failure is retried after an hour whatever `refresh_hours`
  is, and a success after `refresh_hours`.
- Exchange 3 (agent): two blocking findings and five others. The two blocking ones showed that `test_crawldays` and
  `test_crawlsteps` hold today's rule for any redirecting host, not only a resolver, so the resolver exception would still break
  them and would let a hostile DOI's page pause a third site. Asked, the owner chose to keep today's rule, and the change of how a
  refusal or a wall after a redirect is charged is out of the plan (Non-goals); the questions of where `crawlfetch` reads the
  resolvers and how the row's site is found go with it. Applied: the pacer's bound checked when a request is made; the host gaps
  given to each of discovery's keyed policies; the reset named as the way out of the hour's wait after an address change.
- No finding was rejected. The review is at its bound of rounds for the engine; the agent has used 3 exchanges of 6.
- Left for the owner: the agent's calls listed under the constraints, and whether a security review runs.

## Deferred work

- The crawl's page cap and a memory limit on HTML conversion, once a measurement says where they should be.
- A bound on the name lookups left running after their deadline, with a design for what a lookup refused by it is.
- `read`'s citation addresses.

## Result

### Increment A

Built in the worktree `hardening` from dc47462.

- `weblists`: a copy is compared with the previous one (`list_min_share`, `list_max_change`) only when the record's `source` is the address
  asked; a copy from a changed address is held to the floors alone. A download that failed or was refused writes `<list>.attempt.json`
  (address, time, outcome, reason, `in_row`), written and read as the record is; within `RETRY_AFTER_FAILURE` (one hour) of it the list
  is `not-due` with the reason "waiting an hour after a download that failed: ...", at any address, whatever `refresh_hours` is. A usable
  download removes the record, and so does a fresh copy of an address other than the record's; a damaged record reads as none and goes
  at the next usable download. A request the run did not make (`weblists.NotAsked`, raised by the list step when the hook refused a hop
  and the stop file is present) and a copy or record that could not be stored on disk start no wait. The sweep covers the attempt
  record's temporary files. `list_hosts` folds with `_fold`. `SHARED_HOSTS` (one constant; a leading dot names the hosts below) and
  `shared_list_hosts`.
- `crawlapprove`: the preview says a failed or refused list is asked again after an hour, and warns of a list address on a shared host,
  naming it.
- `crawllists`: the stop-file refusal is passed on as `NotAsked`.
- Spec: the public lists bullet of `docs/specs/population.md`.
- Tests: new classes `ChangedAddressAndFailedDownloads` (test_weblists) and `SharedListHosts` (test_crawlapprove), two new tests in
  test_crawllists. Older tests that failed a list and asked it again at once now start each case from an empty folder or move the clock
  past the hour (test_weblists `Updates` and `SecurityFixes`, one test_crawllists test, one test_crawlchain `Refusals` test); their
  assertions are unchanged.

Verification as run: the new tests failed first (16 in test_weblists, 2 in test_crawlapprove). The plan's line,
`PY engine.tests.test_weblists engine.tests.test_crawllists engine.tests.test_crawlapprove engine.tests.test_crawlsoak engine.tests.test_crawlchain`
from the worktree root: first 360 tests with 1 failure (the test_crawlchain retry, fitted as above); after the review fixes, 365 tests, OK.
Not run: other test modules (the reviewer read the other callers of `Matcher.update` and found each stocks the lists once).

Review: the reviewer agent, one exchange of 6, no blocking finding. Applied: a stop-file refusal and a local storage failure start no
wait (F1); every usable outcome removes the record, and a record of an address no longer asked goes (F2); the unused public `attempt()`
was dropped, so Increment B adds its reader with the folder check (F3); the shared hosts are one constant, with regional S3, bucket
Google storage, CloudFront, DigitalOcean Spaces and gitlab.com added (F4); tests of a failure at a changed address and of a downloader
error (F5).

### Increment B

Built in the worktree `hardening` on A.

- `weblists.reset_stored(lists_dir, name)`: removes `<name>.meta.json`, `<name>.attempt.json` and every `<name>.<16 hex>.<extension>`, nothing
  else, from a folder opened without following a link that must be ours and private (mode with nothing for group or others); a name not in
  `LISTS` is refused; each file is removed by name in the folder, so a link is removed as a link.
- `crawlguard.reset_list` (beside `crawl-clear`, in a module the plan did not name; its tests are in `test_crawlguard`, on B's line): needs
  `--yes` and a terminal, refuses an index root that is not ours or loose and refuses while a run holds the run lock; it takes the lock, logs
  a `list_update` line ("reset by the owner") first, as `crawl-clear` logs first, then removes. The command `crawl-list-reset <name> [--yes]`
  prints what it removed.
- `crawlstatus.failing_lists` (`LIST_ALERT_IN_ROW` = 3) reads the attempt records through the checked lists folder; `public_lists` gives each
  list's `failing`, and `status` adds a note per failing list with its last reason. The report has `lists_alert` and an Alert line under the
  lists that could not be refreshed, as the lists folder says when the report is made (so a report of an earlier day shows today's); a list
  the plan has off is not read. The alert does not compare the record's address with the plan's: after an address change the old alert stays
  until the new address is tried, at most an hour.
- The root README (step 5 of the crawl section) and the spec (a bullet after the report's) describe both.

Verification as run: the new tests failed first, except the command-line test of `ListReset`, written after the command. The plan's line,
`PY engine.tests.test_weblists engine.tests.test_crawlstatus engine.tests.test_crawlreport engine.tests.test_crawlguard engine.tests.test_crawlschedule`
from the worktree root: 853 tests OK; after the review fixes, 854 tests, OK.

Review: the reviewer agent, one exchange, no blocking finding. Applied: the log is written before the files are removed, with a test
that a log that cannot be written removes nothing (F2); the spec bullet (F3); the report's Alert line says it is as of the report's making
(F4). Recorded here and not changed: the reset's lock and interlocks are in `crawlguard` (F1), and the alert's address (F5).

### Increment C

Built in the worktree `hardening` on B.

- `weblists`: an accepted download whose answer came from another address records `final_host` (the folded, canonical host of the final
  address only) in the record; a refused, failed or 304 answer writes no record, so it records none. `Matcher.final_hosts(cfg)` gives each
  list's recorded host only while the record's `source` is the plan's address now, and only in canonical form.
- `crawllists`: the step lets the recorded final host of the list it is downloading through the public host lists for that call only (an
  `extra` of `list_hook`, set and cleared inside `list_get`'s `try`); lists that share one address share it. The static set (the hosts of
  the two list addresses, and URLhaus's when it is on) is kept for every list download and the URLhaus request, as before; the plan's "the
  URLhaus request keeps the exemption of its own host, as now" was read as leaving that set unchanged. The owner's blacklist and the URL lists
  still apply to a recorded host. With URLhaus on, its kept URLs are loaded into the matcher before the lists (`Source.load_into`, which reads
  no key); a failure there is logged by its type only and the lists are refreshed without them. The key is still read after the lists.
- `crawlstatus`: each list shows `final_host` and `final_host_in_use` (false when the plan now names another address). The approval
  preview says the host is let through for each list's own downloads while its address is unchanged, and shown in `crawl-status`.
- Spec: the public lists bullet of `docs/specs/population.md`; the module text of `crawllists`.
- The tests' `Fetch` fake follows one redirect (`redirects`), asking the policy's check before the hop; test_crawlrefill, test_crawlrun and
  test_crawlsoak import it and are run in D's and F's lines.

Verification as run: the new tests failed first (10 errors, 3 failures); two crawllists tests (an address change, the owner's blacklist)
passed before the code too, as guards; the main exemption test, which first failed on its own data, failed again with
`Matcher.final_hosts` patched to give nothing. The plan's line,
`PY engine.tests.test_weblists engine.tests.test_crawllists engine.tests.test_urlhaus engine.tests.test_crawlstatus engine.tests.test_crawlapprove engine.tests.test_crawlchain`
from the worktree root: 817 tests OK; after the review fixes, with D's started files set aside, 818 tests, OK.

Review: the reviewer agent, one exchange, no blocking finding. Applied: the module text (F2); `final_host_in_use` (F3); the kept-URL load
failure is logged (F5); the exemption is set inside the `try` (F6). Recorded and not changed: the static exemption set (F1, above); lists
sharing an address share the host (F4); one redirect in the fake, the intermediate hop shown by the code reading only the final address (F7).
Security: the exposure the plan's Risks accept (a host learnt at run time from a download that passed every check); a writer of the record
in the private folder gains nothing it lacks.

### Increment D

Built in the worktree `hardening` on C.

- `webclient.Pacer` keeps each key's last end beside its turn. A request waits its keys' latest turn, as before; when that turn is shorter
  than its own gap from their latest end, it waits its own gap and jitter from that end instead. So a short gap never shortens a long one's
  wait, a long gap after a short one waits its own gap, and two requests of one gap wait as before (their jitters do not add up; the first
  form of the rule, the later of the two always, made every jittered request wait a little longer, and was changed after the review).
  Ends are pruned, when the table is over `MAX_PACER_ENTRIES`, once older than `MAX_PACER_WAIT_S` (7,200, the plan's highest gap plus
  jitter; a test pins that).
- `_hops` refuses a request whose gap plus jitter, for the gap this hop uses (by host, by site or the default), is not a number from 0 to
  7,200, before the name is looked up.
- `Policy.host_gaps` maps a host to `(gap, jitter, site)`, asked before `site_gaps`; `webclient.arxiv_host_gaps` gives the three arXiv
  hosts under `site:arxiv.org`. `crawlfetch.build` and `capture_any._policy` give it with arXiv's gap, and discovery's five policies with 0
  (`crawlrefill.ARXIV_TURN`). `fetchers.apply_limits` raises `host_gaps` as it raises `site_gaps` (a file the plan names only for E; without
  it a fetcher's larger gap would not reach arXiv's hosts).
- Spec: the pacing bullet of `docs/specs/population.md`.

Verification as run: the new tests in test_webclient, test_crawlfetch, test_capture_any and test_fetchers failed first (4 failures, 9
errors); the `host_gaps` assertions in five test_crawlrefill tests were added after the code and not seen failing; one test was rewritten
for its own clock sequence; the jitter test uses a seed under which the first rule would fail. The plan's line, `PY engine.tests.test_webclient
engine.tests.test_crawlfetch engine.tests.test_capture_any engine.tests.test_capture_arxiv engine.tests.test_capture_repo engine.tests.test_capture_policy
engine.tests.test_fetchers engine.tests.test_fetcher_liquipedia engine.tests.test_crawllists engine.tests.test_urlhaus engine.tests.test_crawlrefill
engine.tests.test_crawlchain engine.tests.test_crawldays engine.tests.test_crawlsoak` from the worktree root: 1125 tests OK (4 skipped); after the
review fixes, 1126 tests, OK (4 skipped).

Review: the reviewer agent, one exchange, no blocking finding. Applied: the jitters no longer add up (F1); the gap is checked before the
lookup (F4). Recorded and not changed: the shared turn is tested with two policies made in the test like the real ones, and the real ones by
their fields (F2); `fetchers/__init__.py` (F3, above). Noted: the list and URLhaus policies give no `host_gaps` (they do not reach arXiv
unless the owner names an arXiv list address), and `webaddr` keeps its own list of arXiv hosts beside `webclient.ARXIV_HOSTS`.

### Increment E

Built in the worktree `hardening` on D.

- `crawlrefill._run`: the discovery policy's check is `fetchers.hop_check(fetchers.by_name("web"), crawllists.address_hook(...))`; the keyed,
  LangSearch and GitHub policies take it by `policy.check`. `crawllists._run`: the list policy's hook, which also checks the URLhaus request,
  is wrapped the same way. A hop to a host another fetcher holds (`liquipedia.net`) is refused with `fetchers.HELD` before the caller's
  check; for any other host the check runs as before.
- The general fetcher is named by `fetchers.by_name("web")`, as `__main__` names it, and not by a new helper in `fetchers/__init__.py`
  (which the plan names as a place for one): the file is unchanged. Both modules import `fetchers` at the top; it loads its fetchers lazily,
  so no import cycle (checked by importing `crawllists`, `crawlrefill`, `capture_any` and `__main__` alone).
- Spec: a sentence after the `hop_check` bullet of `docs/specs/fetchers.md`; the module docstring of `crawllists`.

Verification as run: both new tests failed first (the discovery check returned None where `HELD` was expected; the list's redirect was
not refused). The plan's line, `PY engine.tests.test_crawlrefill engine.tests.test_crawllists engine.tests.test_fetchers engine.tests.test_crawlsoak
engine.tests.test_crawlchain` from the worktree root: 365 tests, OK. After the review fixes, `test_crawllists` and `test_crawlrefill` again: OK.

Review: the reviewer agent, one exchange, no blocking finding. Applied: the wrapped check got a name of its own, apart from the keys in use
(F2); an assertion that could not fail was removed, since the fake records only the starting address and the other checks show the
refusal (F3); the docstring (F5). Recorded: F1 (above); F4, the discovery test asks the policy's check directly, not through a redirect,
which is what the client asks before every hop, the first included. Noted by the reviewer: an owner's list address on a held host would
now be refused before the list exemptions, as goal 9 intends.

### Increment F

Steps 1 to 4, built in the worktree `hardening` on E.

- `webclient.Policy(type_caps=...)`: a content type to its own cap in bytes. `_read_response` lowers the call's cap to it, never raises it,
  after the type check and before the encoding and length checks, so a text over its cap is refused on its declared `Content-Length` before
  its body is read, and a gzip text once its decoded bytes pass the cap. `crawlfetch.build` and `capture_any._policy` set it for
  `capture_url.TEXT_TYPES` from the text limit. The message is the client's size message, which `crawlfetch` already maps to `TOO_LARGE`,
  rejected.
- `capture_url.is_public` judges an IPv4-translated address (`::ffff:0:0:0/96`) by the IPv4 address it carries, and never takes the
  platform service address (`168.63.129.16`) in any form, so `agentworks` refuses them. The client's own second check (`_acceptable`) is
  kept, with its docstring corrected.
- `crawlrun._entries`: an entry probe that raises is an entry that did not answer; what it raised is not kept.
- Spec: three sentences of `docs/specs/population.md`.

Verification as run: the new tests failed first (5 failures, 8 errors, among 595 tests of the modules concerned). The crawlfetch test of a
declared length failed first only on an assertion that no book was made; that assertion was dropped, because a rejected text leaves a
`web page` book with and without the cap (`capture_url` files a book for a failed fetch whatever its type; corrected on 2026-12-31: the
book is `weeded`, as the spec requires of a failed capture, so it is no defect); as it now stands it would pass without the change, and the failing-first evidence of goal 10 is the client's
`TypeCaps` tests and the policy test. The plan's line, `PY engine.tests.test_webclient engine.tests.test_crawlfetch engine.tests.test_capture_url
engine.tests.test_capture_any engine.tests.test_capture_policy engine.tests.test_capture_repo engine.tests.test_agentworks engine.tests.test_crawlrun
engine.tests.test_crawlcopies engine.tests.test_crawlrefetch engine.tests.test_crawlchain engine.tests.test_fetcher_liquipedia engine.tests.test_crawllists
engine.tests.test_urlhaus engine.tests.test_crawlrefill engine.tests.test_capture_arxiv engine.tests.test_crawlsoak engine.tests.test_crawldays` from the
worktree root: 1531 tests, OK (4 skipped). After the review fixes (a docstring, and a lookup that takes a `type_caps` of None),
`test_webclient` again: OK. One earlier partial run printed `AttributeError`s from `pathlib` with every test passing; they did not recur.

Review: the reviewer agent, one exchange, no blocking finding. Applied: the `_acceptable` docstring (F3); the lookup (F7). Recorded: the
probe catch counts a programming error in a probe as no answer and keeps no type (F6, as goal 12 and the spec say); `agentworks` takes a
host written as a non-canonical IPv4 spelling for a name, which the fetch's own resolution check still refuses (F5, before this plan).

### The copy to main (Increment F, steps 5 and 6)

Each increment was copied from its worktree commit into main under the crawl run lock: the files replaced from the commit, main's HEAD
and the increment's paths checked first, and main's diff over those paths compared with the worktree commit's diff (the same each time).
Each increment's verification line was run again in main, from the repository root, before its commit through the helper:

- A: 365 tests, OK; committed `fbcc671`.
- B: 854 tests, OK; committed `3226f60`.
- C: 818 tests, OK; committed `4f3f701`.
- D: 1126 tests, OK; committed `5e9488e`.
- E: 365 tests, OK; committed `9291d48`.
- F: 1531 tests, OK; committed with this Result.

Changes in main to `.workbench/` and `AGENTS.md` that were not this plan's were left out of every commit.

`python3 -m kb crawl-status`, from `engine/` in main after F's copy: the plan approved, its code not covered ("the engine's code or its
model settings have changed since the plan was approved: approve again"), the crawl idle and no stop file. The owner runs `crawl-approve`.
