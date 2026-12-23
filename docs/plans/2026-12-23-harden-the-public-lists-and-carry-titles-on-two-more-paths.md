# Harden the public lists and carry titles on two more paths

Status: Completed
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

Built in a git worktree (branch `lists-titles`, base `fb21258`) in the order A, B, D, E, C, because C changes the module that
B's review was reading. Every test run used the engine's virtual environment, `-B -W error::ResourceWarning` and an empty
`KB_CONFIG_DIR`. Each increment was reviewed by the project's read-only `reviewer` agent; no round found anything blocking.

**Increment A — https hops only.** `crawllists.list_hook(index_root, matcher, exempt)` refuses an address that is not https,
then looks at the stop file, then asks the matcher. It is given to the list policy and to the URLhaus source; `address_hook`
is unchanged.
- Tests: class `ListHook` in `test_crawllists`. Before the code, 5 of its 6 tests failed; the sixth checks the unchanged
  `address_hook`.
- Verification: `test_crawllists`, `test_urlhaus` and `test_webclient` ran 255 tests, OK.
- Review, 1 round: nothing blocking. Two notes:
  - the docstring named the `exempt` argument before C used it; C made that true;
  - the end-to-end test fakes the redirect hop and relies on `webclient._ask` being called on each hop.

**Increment B — validators and a 304 for the stored address only.**
- In `_refresh`, a copy is not due only when its `source` is the address asked, and only then are validators sent.
- A 304 whose `.final` is another address is not believed.
- The validators of a 200 from another address are not kept.
- Tests: class `AddressOfTheCopy` in `test_weblists`. Before the code, 4 of its 6 tests failed; the other two check behaviour
  that stays.
- One contract test (the module makes no request) failed once, because a new comment named the web client; the comment was
  reworded.
- Verification: `test_weblists` and `test_crawllists` ran 156 tests, OK.
- Review, 1 round: nothing blocking.
  - A comment said "host" for "address"; corrected.
  - The validator rule sits in `_refresh` (it hands `_accept` empty headers), not in `_accept` as step 2 worded it; the
    effect is the same.
  - A list whose new address keeps failing is downloaded in full at every run. This is noted, not changed: a refused list
    on an unchanged address is already asked again at every run.

**Increment D — a title on the rows of another open copy.**
- `srcopenalex.copies` asks for `id,display_name,locations` and returns `{"copies", "title"}` for each work.
- `crawlcopies._place` gives the copy the old row's title, cleaned by the new `srcopenalex.title_of`, else the work's title.
- Tests: `CopiesTitleTest` and class `Titles`. Before the code, 4 of the 5 new tests failed.
- Two existing tests pinned the old request and were updated to the new one: in `test_crawlcopies`, and in `test_crawlrefill`,
  which is not in D's affected areas or its verification line. `test_crawlrefill` was run because it pins this request.
- Verification:
  - first `test_srcopenalex`, `test_crawlcopies` and `test_crawlqueue`, 203 tests, OK, and `test_crawlrefill`, 171 OK;
  - after the review fix, the four together ran 375 tests, OK.
- Review, round 1: nothing blocking, but a stored title reached the queue unchecked. A value the queue refuses would have
  ended the lookup on every run. Fixed by cleaning it; the new test failed against the old code with the queue's refusal of
  the title.
  - Also applied: a test of a stored value that is not text, and the module docstring.
- Review, round 2: nothing blocking. The `_place` docstring and the spec now say the stored title is cleaned.

**Increment E — the title of a capture resumed after a stop.**
- `_resume` takes the title at both of its calls, and sets it on an adopted payload whose primary file is `paper.pdf`.
- `_set_title` holds the rule the first try already used.
- Tests: 4 new tests in `test_capture_url`. The two that expect a title failed before the code with `'' != 'A Paper'`.
- Verification: `test_capture_url` and `test_crawlfetch` ran 303 tests, OK.
- Review, 1 round: nothing blocking. Two notes are left as they are:
  - On resume, the title is set after the stage is marked done. A second stop in those few writes leaves the book untitled,
    the same window the address records already have.
  - A resumed PDF whose book a failed try made keeps the kind `web page` and now gets the title. The kind is deferred by this
    plan.

**Increment C — hosts a public host list never blocks.**
- `weblists.FIXED_HOSTS` holds the ten source hosts.
- `Matcher.blocked(address, exempt=...)` lets an exact fixed or exempt host through the public host lists only.
- `weblists.list_hosts` gives the hosts of the two list addresses. The list step passes them, with URLhaus's host when it is
  on, as `exempt` to its own check.
- `crawlapprove` names both sets in the preview, worked out as the step works them out.
- Spec: the `pinned_hosts` line, the allow-file line, "How an entry matches", the approval summary and acceptance
  criterion 12.
- Tests: classes `FixedHosts` and `ListHostsExempt`, and a preview test. Before the code, 14 failures and 4 errors.
- Two existing assertions changed:
  - one expected `github.com`, now a fixed host, to be blocked by the phishing list; it now uses `bad.example`;
  - one checked the whole preview for the absence of `api.github.com` with GitHub off; it now checks only the part before
    "Public lists".
- Verification: `test_weblists`, `test_crawllists`, `test_crawlapprove`, `test_crawlplan`, `test_urlhaus` and
  `test_crawlfetch` ran 621 tests, OK.
- The other test modules that use the matcher were searched for a host-list block of a fixed host, and none was found. They
  were not run.
- Review, round 1: nothing blocking. Applied:
  - F1, the allow-file line;
  - F2, URLhaus's host is exempt only when URLhaus is on, with a new test that errored against the old step;
  - F3, the preview uses the step's own working;
  - F4, the redirect wording;
  - F6, two docstrings.
  The six modules then ran 622 tests, OK. F5 is left as it is: the list hosts are read in a second `try` with the same
  refusal as `update`'s, and the test of a bad lists block cannot tell the two apart.
- Review, round 2: nothing blocking. The plan's assumptions name URLhaus's host without "when it is on", and say only that a
  redirect to another host gets no exemption. As built, URLhaus's host is exempt only while URLhaus is on, and a redirect
  between list hosts keeps the exemption. Both still meet criteria 3 and 4, and the spec says it precisely; the plan text is
  left as approved.

**The copy to main.** On the owner's word, the stop file was written. Run `20261223T134642Z-60ba95` ended at
2026-12-23T13:57:21Z, and the lock was then free. The worktree commits were then copied in order, each committed through the
helper:
- A `b353a04`;
- B `6277d93`;
- D `6934840`;
- E `1e7bec9`;
- the D fix `590a7c3` (trailer `#D`);
- C `7cb7735`.

`git diff 7cb7735 c7d820a -- engine docs/specs` is empty: main and the worktree are byte-identical there.

**Verification of the plan as a whole**, in main at `7cb7735`: the tests of every increment and the crawl contract test, run
once together (`test_crawllists`, `test_urlhaus`, `test_webclient`, `test_weblists`, `test_crawlapprove`, `test_crawlplan`,
`test_crawlfetch`, `test_srcopenalex`, `test_crawlcopies`, `test_crawlqueue`, `test_crawlrefill`, `test_capture_url`,
`test_crawlrun`), ran 1346 tests, OK. The full suite was not run.

**Security review of A and C**, on the owner's word, by the `security-reviewer` agent (run `lists-hardening-ac`).
- How it was run: on a copy of `engine/` at `c16d5d4`. The real redirect loop of `webclient.get` was used, with fake
  resolution and requests. There was no network and the key was made up.
- The tree was unchanged: the hash of `engine/` was the same before and after. The agent did not see the diffs, because
  git was refused to it.
- No Critical or High finding.

Found sound, by test:
- 41 redirect spellings: no http address and no port other than 443 reached a request.
- Odd spellings of the exempt and fixed hosts: lookalikes, hosts below or beside them, IDN forms and IP forms are still
  blocked by a host list.
- 648 combinations of the order of checks (blacklist, pinned, allow, host lists, URL lists) agree with the module's rule.
- After the step, the shared matcher still blocks the list hosts, and the preview's list hosts equal the step's.

Findings:
- **Medium:** the URLhaus entries kept from earlier runs apply to no request of the list step. The matcher is built fresh
  each run, and the kept entries are loaded only after the list refresh, so a list redirected to a URL on that list would be
  requested. Not reachable while `urlhaus_recent` is off, as in the plan in use. The correction would load the kept entries
  before the refresh.
- **Medium, only if a list address redirects:** the exemption covers the hosts of the configured addresses, not the hosts
  they redirect to. A hostile list that names its redirect target would freeze its own refresh, and the owner's allow file
  is the remedy. Whether `phish.co.za` or `publicsuffix.org` redirect was not checked. The correction would record the
  redirect hosts of the last accepted download and exempt them for the list downloads only.
- **Low:** a hostile Public Suffix List rule can split the site of a fixed host (`export.arxiv.org`), so the gap and caps
  for that site no longer apply to it.
- **Low:** an IPv6 list address carrying an IPv4 address is not folded by `list_hosts`, so the exemption fails closed.
- **Low:** a list address on a shared host (`raw.githubusercontent.com`) exempts every path of that host for the list
  downloads.

Each finding is on the todo list. None is fixed in this plan.

**Left for the owner:**
- the decision on the two Medium findings of the security review;
- `crawl-approve` for the changed engine;
- removing the stop file;
- reading the next run's log for each list's status.
