# Harden the public lists and carry titles on two more paths

Status: Proposed
Created: 2026-12-23
Candidate: none (corrections that follow from the security review of the crawl faults plan and from the runs of 2026-12-23)
Specs: population.md

## Goal

The public lists cannot be made to freeze their own downloads or block the sources, are downloaded over https only, and
trust a "not modified" answer only from the address they were stored from. A paper queued as another open copy of a work,
and a paper whose capture is resumed after a stop, are filed with the title OpenAlex gave, as a paper from a search already
is. Every change is to `engine/kb`, so the work is bundled to need one new crawl approval.

## Scope

- `kb/crawllists.py`: the list step's own check refuses a hop that is not https (security review of the crawl faults plan,
  G3) and exempts the list hosts from the public host lists for the list downloads only (G2).
- `kb/weblists.py`: stored validators are sent, and a 304 believed, only for the address the copy was stored from (G1); a
  list whose address changed is due at once; a fixed set of source hosts is never blocked by a public **host** list (G2).
- `kb/crawlapprove.py`: the approval preview names the fixed hosts and the list hosts.
- `kb/srcopenalex.py` and `kb/crawlcopies.py`: the open-copy lookup asks for each work's `display_name`, and the row it queues
  carries a title.
- `kb/capture_url.py`: a capture that adopts a PDF filed before a stop sets the discovery title, as a first try does.
- `docs/specs/population.md`: the lines these change.

## Non-goals

- Re-basing a list's size and change checks when its address changes; that is a separate item, and it weakens a check, so
  it needs its own look.
- Titles on the rows of a requested work (`kb/crawlworks.py`), and the kind of a book resumed after a stop.
- Code search on GitHub, the origin of an OpenAlex title, and every other item from the same reviews.
- Any change to the owner's crawl plan file or to `pinned_hosts` as the plan sets it.

## Assumptions and constraints

- The web client calls the policy's `check` on every hop before the host is resolved (`webclient._ask`, called in the
  redirect loop, read at `12f8e39`), so a check that refuses a non-https address refuses a step down to http before anything
  is sent there. From `webclient.get` a 304 comes back as a `Result` with `.final`, the address that answered; the `get`
  that `Matcher.update` takes may also be a plain `(status, headers, body)` tuple, as the tests' fakes are.
- `weblists._accept` records the address a copy came from as `source` in the copy's record (read at `12f8e39`).
- `Matcher.blocked` checks, in order, the owner's blacklist, the plan's `pinned_hosts` (a host and every host below it), the
  allow file, the public host lists and the public URL lists. The new fixed hosts are let through **only by the public host
  lists**, and matched **exactly**: the owner's blacklist and the URL lists (URLhaus, which matches one exact URL and has
  held an entry on `github.com`) still block them, and a host-list entry for a host below a fixed host is still blocked.
  A fixed host that the plan's `pinned_hosts` also cover (by default the OpenAlex, arXiv, Wikipedia and LangSearch hosts) is
  let through the URL lists too, as it is today: that existing bypass is not changed by this plan.
- The fixed hosts are the hosts the sources contact, read from the sources at `12f8e39`: `api.openalex.org`,
  `export.arxiv.org`, `arxiv.org`, `en.wikipedia.org`, `api.langsearch.com`, `doi.org`, `api.github.com`, `github.com`,
  `codeload.github.com` and `html.duckduckgo.com`. The first five are named although the default `pinned_hosts` cover them,
  because the owner's plan may replace that default.
- The list hosts (the hosts of `phishing_domains_url` and `public_suffix_url` in the checked plan, and URLhaus's
  `urlhaus-api.abuse.ch`) are exempted only in the list step's own check, so a crawl candidate on a list host is checked as
  before. A list download that is redirected to another host is checked on that host without the exemption; that limit is
  said in the spec.
- The version record holds the primary file of its original (`store.file_payload`, `primary`), which `_resume` can read
  after it adopts a payload.
- Engine edits void the crawl approval. The work is built in a git worktree, copied to main in one sitting while no run is
  in progress, and committed there through the helper; the owner then runs `crawl-approve` once.
- Tests run with an empty `KB_CONFIG_DIR` and read no file of the owner's config.

## Completion criteria

1. A list download, or the URLhaus request, to an address that is not https is refused by the list step's check, and the
   last good copy stays.
2. A list whose address changed is due at once and asked for without validators; validators are kept only from an answer
   that came from the address asked; a 304 is believed only when validators were sent and the answer came from the address asked.
3. No public host list blocks the fixed hosts; the owner's blacklist still does, and so do the URL lists for a fixed host
   that `pinned_hosts` do not cover (the pinned hosts' bypass of the URL lists is unchanged); a host-list entry below a
   fixed host is still blocked; the list downloads are not blocked by a host list naming their own hosts, and a crawl
   candidate on a list host is.
4. The approval preview names the fixed hosts and the list hosts.
5. A copy row queued by `crawlcopies` carries the old row's title, or the work's `display_name` when the old row has none.
6. A capture that adopts a filed PDF, on either path that resumes, sets the discovery title on a book with none.
7. `population.md` says each of these, and each increment is one reviewed local commit.

## Increments

### Increment A — The list step's own check: https hops only

**Outcome:** the list downloads and the URLhaus request refuse an address that is not https.
**Dependencies:** none.
**Affected areas:** `engine/kb/crawllists.py`, `engine/tests/test_crawllists.py`, `docs/specs/population.md` ("Public lists").
**Steps:**
1. Write tests first: the new list check refuses an `http://` address with a reason, refuses any address while the stop
   file is present, and otherwise gives what the matcher says; a list whose fake fetch asks the check for an `http://` hop
   logs a failed list and keeps the stored copy; `address_hook` itself, used by the other steps, is unchanged.
2. Add `list_hook(index_root, matcher, exempt=frozenset())` in `crawllists`: it refuses an address whose scheme is not https,
   then looks at the stop file as `address_hook` does, then asks the matcher (C passes `exempt` to it). Give it to the list
   policy and to the URLhaus source in place of the plain hook. The hop-by-hop call is `webclient._ask`'s, covered by
   `test_webclient`.
3. Say in `population.md` that a list is downloaded over https on every hop.
**Verification:** `engine.tests.test_crawllists`, `engine.tests.test_urlhaus` and `engine.tests.test_webclient`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-23-harden-the-public-lists-and-carry-titles-on-two-more-paths#A`.

### Increment B — Validators and a 304 only for the address stored

**Outcome:** a list whose address changed is due at once and asked for without validators, and a 304 is believed only from
the address asked.
**Dependencies:** none.
**Affected areas:** `engine/kb/weblists.py`, `engine/tests/test_weblists.py`, `docs/specs/population.md` ("Public lists").
**Steps:**
1. Write tests first: with a copy stored from address X, checked an hour ago, and the plan naming Y, the list is asked for
   at once, with no validator, and a 304 from Y is `failed` with the copy unchanged; with the same address and a copy that
   is due, the validators are sent as now; a 304 whose `.final` is another address is `failed`; a reply with no `.final`
   (the fakes of the tests) is read as before; a 200 whose `.final` is another address (the list was redirected) is stored
   with no validator, so a later 304 for it is not believed.
2. In `Matcher._refresh`, read a copy as not due only when its `source` is the address asked, send validators only then,
   and refuse a 304 whose `.final` is set and differs from the address asked. In `_accept`, keep the validators of a 200
   only when its `.final` is unset or the address asked: validators that another host gave are never sent back.
3. Say it in `population.md`.
**Verification:** `engine.tests.test_weblists` and `engine.tests.test_crawllists`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-23-harden-the-public-lists-and-carry-titles-on-two-more-paths#B`.

### Increment C — Hosts a public host list never blocks

**Outcome:** the fixed hosts are never blocked by a public host list, matched exactly, and the list hosts are not blocked by
one for the list downloads.
**Dependencies:** A (the list check) and B (the same module; done after it to keep the commits apart).
**Affected areas:** `engine/kb/weblists.py`, `engine/kb/crawllists.py`, `engine/kb/crawlapprove.py`,
`engine/tests/test_weblists.py`, `engine/tests/test_crawllists.py`, `engine/tests/test_crawlapprove.py`,
`docs/specs/population.md` (the `pinned_hosts` line, "Public lists", "How an entry matches", the approval preview, and
acceptance criterion 12, "Off limits", which says the scholarly and search hosts are never blocked by a public list).
**Steps:**
1. Write tests first:
   - a public host list holding every fixed host blocks none of them, and still blocks `evil.github.com` and `x.doi.org`;
   - the owner's blacklist still blocks `doi.org`, and a URL list entry on `github.com` still blocks that URL;
   - a plan `pinned_hosts` that leaves them out does not unpin them;
   - the list step refreshes a list whose own host is on the stored copy, while the shared matcher still blocks a crawl
     candidate on that host;
   - the approval preview names the fixed hosts and the list hosts.
   The test at `test_weblists.py:266`, which expects `github.com` to be blocked by the phishing list as not pinned, is changed
   to a host that is not fixed.
2. Add the fixed set to `weblists` as a constant. In `blocked`, let an exact fixed host through the public host lists only,
   and take an optional set of exempt hosts that are let through the host lists in the same way. In `crawllists`, take the
   list hosts from `weblists.check_plan` of the lists plan inside the `try` that already turns a `KbError` of the lists into
   `StepRefused`, add URLhaus's fixed host (`urlhaus.HOST`), and give them to `list_hook` as `exempt`; with a test that a bad
   `[lists]` block is still a refused step, and one that the URLhaus request is asked through the list check with its host
   on a public host list and is not blocked, while the owner's blacklist still blocks it.
3. Add the two sets to the preview in `crawlapprove`.
4. Say in `population.md` which hosts are never blocked by a host list, that the match is exact, that the blacklist and the
   URL lists still apply, that the plan cannot remove them, and that a list download redirected off its host gets no exemption;
   and revise acceptance criterion 12 to match: a public host list never blocks the fixed hosts, and a URL list still can
   unless the host is one of the plan's pinned hosts, which no public list blocks, as today. A test covers a default-pinned
   fixed host (`api.openalex.org`) on a URL list, to pin that unchanged behaviour.
**Verification:** `engine.tests.test_weblists`, `engine.tests.test_crawllists`, `engine.tests.test_crawlapprove`,
`engine.tests.test_crawlplan`, `engine.tests.test_urlhaus` and `engine.tests.test_crawlfetch`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-23-harden-the-public-lists-and-carry-titles-on-two-more-paths#C`.

### Increment D — A title on the rows of another open copy

**Outcome:** a row queued by the open-copy lookup carries the old row's title, or the work's `display_name`.
**Dependencies:** none.
**Affected areas:** `engine/kb/srcopenalex.py`, `engine/kb/crawlcopies.py`, `engine/tests/test_srcopenalex.py`,
`engine/tests/test_crawlcopies.py`, `docs/specs/population.md` (the OpenAlex line and "Another copy after a refusal").
**Steps:**
1. Write tests first: `copies` asks for `id,display_name,locations` and gives each work's title, cleaned as the search
   cleans it (`_title`), or none; `crawlcopies` queues the copy with the old row's title when it is text, else the work's,
   else none.
2. Change `srcopenalex.copies` to return the title beside the copies of each work, and its one caller `crawlcopies` to put
   it on the candidate.
3. In `population.md`, say that the rows of an open-copy lookup carry a title; the rows of a requested work still carry none.
**Verification:** `engine.tests.test_srcopenalex`, `engine.tests.test_crawlcopies` and `engine.tests.test_crawlqueue`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-23-harden-the-public-lists-and-carry-titles-on-two-more-paths#D`.

### Increment E — The title of a capture resumed after a stop

**Outcome:** a capture that adopts a PDF an earlier try filed before a stop sets the discovery title on a book with none,
on both paths that resume.
**Dependencies:** none.
**Affected areas:** `engine/kb/capture_url.py`, `engine/tests/test_capture_url.py`, `docs/specs/population.md` (the OpenAlex line).
**Steps:**
1. Write tests first: a capture stopped after its PDF payload was filed, then called again for the same address with a
   title, ends `held` with the title set; the same for an unfinished book found by its final address; a book that has a
   title keeps it; a resumed web page gets none.
2. Pass the title to `_resume` at both of its calls and, when it adopts a payload whose primary file is the PDF, set the
   title as the first try does.
3. Say in `population.md` that a resumed capture sets it too.
**Verification:** `engine.tests.test_capture_url` and `engine.tests.test_crawlfetch`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-23-harden-the-public-lists-and-carry-titles-on-two-more-paths#E`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later one changed its inputs: B and C change the same module and A
and C the same step, so `test_weblists` and `test_crawllists` are rerun after C. After the copy to main, the tests of every
increment are run once there, with `engine.tests.test_crawlrun`, the crawl's contract with the steps, because A and C change
what the list step does. After the owner's `crawl-approve`, the next run's log is read for each list's status.

## Risks and sensitive actions

- The engine edits void the crawl approval until the owner runs `crawl-approve`; the copy to main is made while no run is in progress.
- C makes the fixed hosts unblockable by a public host list. The match is exact, and the owner's blacklist and the URL lists
  still apply, so a phishing subdomain of those hosts and a listed malware URL on the hosts that are not pinned are still
  blocked; a phishing entry naming one of the hosts themselves is not. The pinned hosts' bypass of the URL lists stays as today.
- A touches the network boundary of the list download, and C a block rule; the owner is asked about a security review of
  each when it is built.

## Review record

**Agent review** (the project's read-only `reviewer` agent), 2 rounds of 3, 2 exchanges of 6.

- Round 1: one blocking finding and eight not blocking, all applied.
  - F1 (blocking): the exemption would have skipped the URL lists. It is now for the public host lists only, with
    `test_crawlfetch` in C's verification.
  - F2: the list hosts are exempt only in the list step's own check, not in the shared matcher.
  - F3: URLhaus's host is added.
  - F4: the approval preview names the new hosts.
  - F5: a 304 from another address is not believed.
  - F6: a list whose address changed is due at once.
  - F7: the redirect-off-host limit is stated.
  - F8: A tests the check directly.
  - F9: E covers both callers of `_resume`.
- Round 2: no blocking finding. Three notes were applied:
  - `list_hook` keeps the stop-file check, and `address_hook` is unchanged.
  - The list hosts are read inside the `try` that refuses the step.
  - The wording on what `get` returns is corrected.

**Codex review** (`wb run review-engine`, bridge `ask-codex`; models `gpt-5.6-terra` for rounds 1-2, `gpt-6.1-sol` for
round 3), 3 rounds of 3, the bound. Every finding was applied.

- R1-F1: validators are now kept only from a 200 that came from the address asked.
- R1-F2: acceptance criterion 12 of the spec is named and revised.
- R2-F1: URLhaus's host is added to the exempt set from the `urlhaus` module.
- R3-F1: the plan now says that the pinned hosts keep their existing bypass of the URL lists, and narrows criterion 3, the
  risks and the spec wording to match, with a test that pins it.

Round 3 reached the bound with one finding, applied. On the owner's word the bound was extended by one round (to 4 of a
ceiling of 5), and round 4 (`gpt-6.1-sol`) converged with no finding: `no_meaningful_changes`.

## Deferred work

- Re-base a list's size and change checks when its address changes.
- Titles on the rows of a requested work, and the kind of a book resumed after a stop.

## Result

Empty until work starts.
