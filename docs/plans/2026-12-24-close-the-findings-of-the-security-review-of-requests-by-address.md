# Close the findings of the security review of requests by address

Status: Completed
Created: 2026-12-24
Candidate: none (corrections that follow from the findings of a security review the owner asked for)
Specs: docs/specs/fetchers.md, docs/specs/crawl-topics.md, docs/specs/population.md

## Goal

The plan `2026-12-24-let-an-agent-ask-for-a-source-by-its-address` let an agent ask for a source by its address. The owner asked for a
security review once its first two increments were in main (`437eef0`, `ac89c09`). The review found no Critical or High problem, and
one Medium and three Low ones. That plan's Result records them. This plan closes them:

1. **Medium:** the owner's removal of a request holds for one exact address only. A variant of it (another scheme, a query, a trailing
   slash, `www.`, another case in the path) is taken as a new request and can be served.
2. **Low:** an address whose host is an IPv6 literal is admitted, but the queue never takes it, so it holds a place in `requests_open`,
   which every project shares, until the owner removes it.
3. **Low:** a requested address that redirects to a GitHub repository root is filed as a page, and so is a root with a query when
   repositories are off. A later request for that root then ends with the page.
4. **Low:** a name that resolves only on a private network ends its request as "the address is blocked", and a name that does not
   resolve waits and is tried again before it ends as "the fetch failed", so one listing tells an agent whether an internal name exists.

When it is done:
- a variant of a removed address is refused when it is added, and ended when it is served, whether or not the crawl had already queued
  a row for it;
- an IPv6 literal is refused when it is added;
- a request by address never files a GitHub root as a page, whether it was asked for directly or reached by a redirect;
- a request by address whose host resolves privately and one whose host does not resolve both end in the run that tries them, with
  the same ending.

## Scope

- The checks when a request by address is added (`engine/kb/agentworks.py`).
- The serving and fetching of such a request in the crawl (`engine/kb/crawlworks.py`, `engine/kb/crawlfetch.py`).
- Their tests, and the spec lines that say what is built.

## Non-goals

- The checks of requests by arXiv id, DOI or title, and the crawl's own rows: none of the findings touches them.
- **A veto on a page, rather than on an address.** The removal vetoes a name. Another route to the same content stays open: a redirector
  on another host that points at the removed address, or another path that serves the same page (`/post/index.html`, `/amp/post`). The
  owner's blacklist is the veto on a site, and is unchanged.
- The duplicate check ("a request for this work is already open"). It stays exact. Two open requests for variants of one address cost
  one more place in `requests_open` and one more fetch, which the bounds already limit.
- **A new ending.** Every ending this plan gives is already in `agentworks.ENDED`, so the copy of that list in the agents' helper
  (`package/kb/helper/kb`, `WORK_ENDED`, which `test_package` pins equal to it) does not change, and the helper and skill in `package/`
  stay out of scope. The parent plan's Increment D builds them.
- More name endings refused at add (such as `.lan` or `.home.arpa`). The fourth finding is closed at fetch instead, where every private
  answer is caught, whatever the name.
- **Rows already in the store.** An IPv6-literal request or a GitHub root with a query that was added before this plan stays as it was
  stored. The owner can remove one with `kb crawl-work remove`. When this plan was written, the store held neither: its only requests by
  address were the parent plan's four trial requests.

## Assumptions and constraints

- Main is at `ac89c09` or later, with the parent plan's A and B in it. The parent plan's Increment C, a trial of four live requests, is
  running. None of its four addresses is a variant of another, an IPv6 literal, a redirect to a GitHub root or a private name, so these
  changes do not alter what it measures.
- Engine edits void the crawl's approval. The work is built in a worktree and copied to main in one sitting while no crawl run is in
  progress, and the owner then runs `crawl-approve` once in a terminal.
- **The loose form** of an address, used only to compare with an address the owner removed, is its canonical form with:
  - the scheme dropped;
  - the host lower-cased, with a leading `www.` dropped;
  - the path lower-cased (as text: a percent escape is not decoded first), runs of `/` made one, and a trailing `/` dropped;
  - the query dropped. (`webaddr.canon_address` already drops the fragment.)

  It is a comparison only: what is stored, queued and fetched stays the canonical address.
- **A GitHub root** is an address on `github.com` or `www.github.com`, with the scheme `http` or `https`, whose path is exactly
  `/<owner>/<repo>`, whatever its query. Today `capture_repo.root` takes only the `https` form on `github.com` with no query, and
  `agentworks._routed` rewrites only the `http` and `www.` forms. This plan adds one test of the wider form and uses it in both places.
- **The endings used:**
  - a variant of a removed address that is served ends as "held for the owner", the ending a withdrawn request already gives;
  - a request by address whose host resolves privately, whose host does not resolve, or whose redirect to a GitHub root is refused, ends
    as "the fetch failed".
- **How the fetch reports them today:**
  - a hop check's refusal reaches the crawl as `refused: <why>`, and `crawlfetch._blocked` classifies it as blocked with `NOT_ALLOWED`
    unless its text names the owner, a list or an unusable address;
  - a private answer is refused the same way, so it is also `NOT_ALLOWED`;
  - a failed resolution is classified as failed with `RESOLVE` and tried again. A row that fails for good stores
    `failed N times: <the last try's cause>`, so only the last try's cause is kept.

  Increment B's tests confirm each of these before the code relies on them.

## Completion criteria

1. Adding an address whose loose form equals the loose form of a removed request's address is refused with the words of the removal. That
   holds whether the removed request was by address or was routed to one from an arXiv or DOI address. A different path on the same host
   is admitted.
2. When the crawl serves an open request by address whose loose form equals that of a removed request, it ends the request as "held for
   the owner". That holds whether or not a row is linked to it yet: a linked row it made that is still queued is rejected as removed, and
   no new row is queued for it.
3. Adding an address whose host is an IPv6 literal is refused with a fixed reason that names no part of the address.
4. Adding a GitHub root with a query stores the `https` root with none, and the rule on repositories applies to it.
5. For a row that serves a request by address, a redirect hop to a GitHub root, in the wider form above, is refused, no book is filed,
   and the request ends as "the fetch failed".
6. A request by address whose host resolves to a private address, and one whose host does not resolve, both end as "the fetch failed"
   in the run that tries them. A request whose host is on the owner's blacklist or a public list still ends as "the address is blocked".
7. `agentworks.ENDED` is unchanged. No existing assertion changes except those that name the ending of a private answer or a failed
   resolution for a request by address.
8. A variant spelled with percent escapes that `webaddr.canon_address` keeps (an escaped dot, an escaped character of a path, an escaped
   `/`, or `//`) has the loose form of the address it spells, and `github_root` takes a root so spelled. What is stored, queued and
   fetched is unchanged.

## Increments

### Increment A — Refuse variants of a removed address, IPv6 literals and GitHub roots with a query when a request is added

**Outcome:** completion criteria 1, 3 and 4 hold.
**Dependencies:** none.
**Affected areas:** `engine/kb/agentworks.py` (a new loose form and GitHub root test, `_routed`, `add`, `admitter`),
`engine/tests/test_agentworks.py`, `docs/specs/fetchers.md` ("Requests by address"), `docs/specs/crawl-topics.md` ("Requests for a work").
**Steps:**
1. Write the tests first, in `test_agentworks`, and see them fail:
   - after the owner removes a request for `https://blog.example.org/post`, each of `http://blog.example.org/post`,
     `https://www.blog.example.org/post`, `https://blog.example.org/post/`, `https://blog.example.org/Post`,
     `https://blog.example.org//post` and `https://blog.example.org/post?x=1` is refused with the removal's words, and
     `https://blog.example.org/other` is admitted;
   - after the owner removes a request made by arXiv id, an address routed to that paper is refused (this already holds; the test pins it);
   - `http://[2606:4700:4700::1111]/a` is refused;
   - `https://github.com/Someone/Some-Tool?tab=readme` and `http://www.github.com/Someone/Some-Tool?tab=readme` are stored as
     `https://github.com/Someone/Some-Tool`, and with `repo_max_mb` 0 they are refused as repositories are;
   - none of these refusals repeats the address, as given or canonical.
2. Add `loose(address)`, the loose form of a canonical address, and `github_root(address)`, which gives the `https` root for an address
   in the wider form above and None for any other.
3. In `_routed`, use `github_root` to store such an address as its root. In `admitter`, choose the fetcher for that root, as it does now
   for the `http` and `www.` forms.
4. In `add`, once the kind after routing is `address`, refuse when a removed row of the address kind has the same loose form of its
   stored `asked`. Keep the exact check for every kind as it is: it already refuses the routed arXiv and DOI cases.
5. In `admitter`, refuse a host that is an IPv6 literal, with a fixed reason saying that the crawl takes no IPv6 address.
6. Update the [builder] lines of `fetchers.md` and the add line of `crawl-topics.md`.

**Verification:** `test_agentworks`, `test_requestnews`, `test_crawlworks`, `test_capture_any` and `test_fetchers`, run from the
repository root with `KB_CONFIG_DIR` set to an empty folder, using `engine/.venv/bin/python -B -W error::ResourceWarning -m unittest`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address#A`.

### Increment B — End a served variant, refuse a redirect to a GitHub root, and end both private-name outcomes alike

**Outcome:** completion criteria 2, 5, 6 and 7 hold.
**Dependencies:** A.
**Affected areas:** `engine/kb/agentworks.py` (a reader of the addresses of removed requests by address), `engine/kb/crawlworks.py`
(`run`, `_Lookup.address`, `_outcome`), `engine/kb/crawlfetch.py` (the policy and the finish of a row in `by_address`),
`engine/tests/test_crawlworks.py`, `engine/tests/test_crawlfetch.py` where a fetch case fits better there, `docs/specs/fetchers.md`,
`docs/specs/population.md`.
**Steps:**
1. Write the tests first and see them fail:
   - two requests for `https://a.test/p` and `https://a.test/p?x=1`; a crawl pass links and queues both; the owner removes the first;
     the next pass ends the second as "held for the owner", rejects its queued row as removed, and fetches neither;
   - the same, with the owner's removal before any pass: the second is ended and no row is queued for it;
   - a request for `http://a.test/go` that redirects to `https://github.com/owner/repo`, and one that redirects to
     `https://github.com/owner/repo?tab=readme-ov-file`, file no book, with repositories on and off, and end as "the fetch failed"; a
     later request for that root is not ended by a page;
   - a request whose host resolves to a private address and one whose host does not resolve both end as "the fetch failed" after one
     pass, and a request on the owner's blacklist still ends as "the address is blocked";
   - the classification each of these relies on (the assumptions above) holds as stated.
2. Add to `agentworks` a reader of the stored addresses of removed requests by address, for the crawl.
3. In `crawlworks.run`, before `_outcome` for a linked request and before `lookup.one` for an unlinked one, end an open request by
   address whose loose form equals that of a removed one as "held for the owner", and reject a queued row made for it with the reason of
   a removed request's row.
4. In the fetch, for a row in `by_address`, add to the hop check a refusal of any hop that `agentworks.github_root` takes, with a fixed
   reason that `_blocked` classifies as `NOT_ALLOWED`.
5. In the fetch, for a row in `by_address`, finish a try that failed with `RESOLVE` as final, not as a try to repeat.
6. In `_outcome`, for a request by address only, end a row blocked with `NOT_ALLOWED`, or rejected with `RESOLVE`, as "the fetch failed".
7. Update the [builder] lines of `fetchers.md` and the request line of `population.md`.

**Verification:** `test_crawlworks`, `test_crawlfetch`, `test_crawlqueue`, `test_crawlbooks`, `test_crawljudge`, `test_crawlapprove`,
`test_agentworks`, `test_requestnews`, `test_crawlrefill`, `test_crawlstatus`, `test_crawlreport` and, for the helper's copy of the
endings, `test_package` with `KB_WORKBENCH_CHECKOUT=/Users/rziegler/projects/project-workbench`, run as in A.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address#B`.

### Increment C — Compare percent-escaped spellings as the addresses they spell

**Outcome:** completion criterion 8 holds. It closes what the second look of the security-reviewer agent found still open in findings 1
and 3, which this plan's Result records.
**Dependencies:** B, in main.
**Affected areas:** `engine/kb/agentworks.py` (`loose`, `github_root`), `engine/tests/test_agentworks.py`, `engine/tests/test_crawlworks.py`
(class `AddressServing`), `docs/specs/crawl-topics.md` and `docs/specs/fetchers.md` (the lines on the loose form and on a GitHub root).
**Steps:**
1. Write the tests first and see them fail:
   - after the owner removes `https://a.test/p`, each of `https://a.test/x/%2e%2e/p`, `https://a.test/%2E/p` and `https://a.test/%2Fp`
     is refused at add, as `https://a.test/post%2Ehtml` is after `https://a.test/post.html` is removed and `https://a.test/p%21` after
     `https://a.test/p!`;
   - an open variant so spelled, added before the removal, is ended as "held for the owner" when served, and its row is held from the
     fetch;
   - `github_root` takes `https://github.com/o/r/%2E`, `https://github.com/%2E/o/r`, `https://github.com/o/%2E/r`,
     `https://github.com//o/r` and `https://github.com/o/next%2Ejs`, each as the root it spells; with repositories off each is refused at
     add, and a redirect to each is refused for a request by address;
   - `/tree/HEAD` and `/blob/...` paths are still not roots.
2. Add, in `agentworks`, a comparison form of a canonical path, used only by `loose` and `github_root`. It decodes `%2E` and every escape
   of a character `webaddr` keeps safe in a path, decodes `%2F` to `/`, removes dot segments again (`webaddr._dot_segments`) and makes
   each run of `/` one. It reads no file and makes no request.
3. Use it in `loose` before the path is lower-cased, and in `github_root` before `capture_repo.root` is asked. `github_root` still gives
   the root in the form the repository fetcher claims.
4. Update the spec lines on the loose form and on a GitHub root.

**Verification:** B's set, run as in A: `test_crawlworks`, `test_crawlfetch`, `test_crawlqueue`, `test_crawlbooks`, `test_crawljudge`,
`test_crawlapprove`, `test_agentworks`, `test_requestnews`, `test_crawlrefill`, `test_crawlstatus` and `test_crawlreport`, with
`test_capture_any` and `test_fetchers`. Then a second look by the security-reviewer agent at these spellings only, on a copy.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address#C`.

## Verification for the plan as a whole

After A and B are copied to main, B's set, which holds A's, is run once in main, since B changes `agentworks.py` after A. A second look
by the security-reviewer agent at the four findings only, on a copy, with the same fakes, confirms that each is closed, since each fix is
new surface. Increment C is verified on its own, as it says, after A and B are in main.

## Risks and sensitive actions

- **Engine edits void the crawl's approval:** the owner runs `crawl-approve` after the copy. Until then the crawl refuses to run.
- **The loose form refuses more than the owner removed:**
  - it drops the query, so removing `https://news.example/item?id=1` also refuses every other `item?id=…` on that host, and every
    `watch?v=…` or `index.php?p=…` likewise. Keeping the query would leave the easiest variant (`?x=1`) open, so this plan drops it;
  - a path that differs from a removed one only in case or a trailing slash is refused, which on a case-sensitive server may be another
    page;
  - the cost is not the owner's alone: an open request of another project for such a page is ended as "held for the owner" when the crawl
    serves it.

  A page in that class can never again be asked for by a request, the owner's own included, since every request goes through the
  same check, and a removal cannot be undone. The owner can still file such a page with `kb capture`, which takes no request. The owner
  removes a request rarely, and accepts this cost by approving the plan.
- **A request that fails to resolve ends at once:** a host whose name fails to resolve for a moment is not tried again for a request by
  address, which ends as "the fetch failed". A new request for the same address is admitted, since the first ended and was not
  removed, but the crawl finds the first one's finished row for it and ends it as "rejected earlier". So only a different address
  is tried again.
- **The veto is on names:** see Non-goals; a redirector or another path to the same content is not stopped.
- **Security-sensitive:** each change is to a check on agent-written text, so each gets the second look named above.
- **Decoding refuses more:** with Increment C, a removal also refuses a path that differs only by an escape that the server may read as
  another page (an escaped `/` most of all). Like the rest of the loose form, this falls on what the owner removed, and on other projects'
  requests for such pages.

## Review record

**R1, the reviewer agent:** 4 blocking and 7 other findings, all applied.
- **Blocking:**
  - a variant already linked to a queued row was not ended, so the removal could still be got around. Step 3 of B now ends linked
    and unlinked requests alike;
  - a new ending would have broken the helper's copy of the endings, which `test_package` pins. The plan now uses only existing endings
    and runs `test_package`;
  - the hop refusal used the repository fetcher's narrow test of a root, so a redirect to a root with a query stayed a page. It now uses
    the wider test;
  - the cost of dropping the query from the loose form was not stated. Risks now states it, including the open requests of other projects.
- **Other:**
  - the endings and the classification of a hop refusal are now named;
  - finding 4 could still be read from one listing, since a failed resolution waits. A failed resolution is now final for a request by
    address;
  - the stored form of a final failure is named;
  - the places in the steps were corrected (the kind after routing, a reader for removed addresses, the condition in `_routed`);
  - the fragment cases were dropped, since the canonical form has no fragment;
  - the veto on names rather than pages is stated in the non-goals;
  - rows already stored are stated in the non-goals.

**R2, Codex (gpt-5.6-terra), round 1 of the review engine:** 1 major and 1 minor finding, both applied.
- **Major:** the risk named a way back from the loose veto that does not exist, since every request goes through the same check. Risks
  now says the class cannot be asked for again by any request, and names `kb capture` as the owner's way to file such a page.
- **Minor:** the retry after a failed resolution was described wrongly. Risks now says that a new request is admitted and then ended as
  "rejected earlier".

**R3, Codex (gpt-5.6-terra), round 2:** no meaningful findings; converged. Two of three rounds used.

## Deferred work

None yet.

## Result

**Increments A and B are done.** They were built in two worktrees, so that each review read a tree that did not change, and copied to
main after a crawl run had ended and before another began. They are two local commits: A `b02cc5b`, and B, which also holds this
record. The owner's `crawl-approve` and the second look of the security-reviewer agent are still to come.

**Verification as run.** Each run was from the repository root, with `KB_CONFIG_DIR` set to an empty folder, using
`python -B -W error::ResourceWarning -m unittest`.
- **A.**
  - The new tests failed first: 8 failures in subtests and 1 error. The test that pins an arXiv removal passed already, as the plan says.
  - After the code, A's verification passed 332 tests, and after its review fixes, 334.
  - In main, at A's own state, it passed 334 tests.
- **B.**
  - The new tests failed first: 9 failures in `AddressServing`. The test of the private answer's classification passed already, which
    confirms the plan's assumption.
  - After the code, B's verification passed 1628 tests, then 1630 after the rebase onto A's fixes, and 1633 after B's own fixes.
  - `test_package`, with `KB_WORKBENCH_CHECKOUT` set, passed 311 tests.
  - Some runs printed `TypeError: a bytes-like object is required, not 'bool'`, naming no test, with the result OK. It was seen once
    before this plan. Its source is not found; it is on the owner's list.
- **The union of A and B, in main:** 1687 tests passed (B's set with `test_capture_any` and `test_fetchers`), and `test_package` 311.

**Review.** The reviewer agent reviewed each increment once, with no blocking finding in either.
- **A, applied:**
  - `github_root` gives the root with no trailing slash;
  - it puts its input in the canonical form first, so B can use it on a redirect hop as a server wrote it, and a bad port gives None;
  - the docstring of `admitter` names the IPv6 refusal;
  - a test pins the removed DOI case.
- **B, applied:**
  - the veto is the request step's first pass, before any lookup, and reads the links as they stand. Before, an exception raised by an
    earlier request in the pass, or a removal between the request step and the fetch, could let a variant's row be fetched once. And a
    stale view of the links could reject a row that a request of another kind had just linked;
  - `fetch_rows` counts a vetoed variant as removed, so its made row is held and not taken;
  - a name that does not resolve ends a request of any kind as "the fetch failed", not "the file could not be used";
  - the spec lines say that the request ends at the next request step, that a timed-out lookup is still tried again, that an outage of
    the resolver ends every request by address the fetch takes, and that a crawl row at a vetoed address is the crawl's;
  - the test of the hop refusal checks its classification.
- **B, recorded and not changed:**
  - **A lookup that times out is still retried**, so a name whose server does not answer waits while a private answer ends. This is a
    smaller form of finding 4, outside criterion 6's words; it is on the owner's list.
  - **A resolver outage ends every request by address the fetch takes**, as "the fetch failed", and a new request for the same address
    then ends as "rejected earlier". The plan accepts this for a moment's failure; an outage is wider.
  - **A row shared with a request of another kind loses its retries** when its name does not resolve. Its request now ends as "the fetch
    failed", as before.

**The second look of the security-reviewer agent**, run on a copy of the working tree at `f746453`, with the repository's fake resolver and
server and no outside connection. The owner ran `crawl-approve` after the copy (digest `b06562db7ecba`). Its results:
- **Findings 2 and 4 are closed.**
  - Every IPv6 spelling tried is refused at add.
  - A private answer and a failed resolution end alike, at the first hop and behind a redirector, and nothing an agent reads shows the
    difference.
- **The veto holds** in its tested orders: a removal between the pass and the lookup, an exception in the pass, and a link to the
  crawl's own row.
- **Two Lows are only partly closed**, both by percent escapes that `webaddr.canon_address` keeps:
  - **Finding 1:** a variant spelled with `%2E`, another escaped path character or `%2F` (such as `/x/%2e%2e/p`, `/post%2Ehtml` or
    `/p%21`) gets past the loose form. It is admitted and served when the server treats both spellings as one page.
  - **Finding 3:** a redirect to a root spelled with `%2E` or `//` (such as `https://github.com/o/r/%2E`) is filed as a page, and such
    an address is admitted with repositories off. A later request for the root is still served as a repository.
  - The reviewer's correction, for comparison only, is to decode `%2E` and escaped path characters, remove dot segments again and
    collapse `//`, in both `loose` and `github_root`. That changes the plan's definition of the loose form, so it needs the owner's word.
- **The limits of its evidence:** the fake server cannot show how real servers or GitHub treat escaped spellings. The probes ran on
  system Python 3.15, not the virtual environment.

**Differences from the plan's text.**
- `crawlfetch.py` imports `agentworks` for `github_root`.
- The first pass of the veto in `crawlworks.run`, and the holding of a vetoed variant's row in `fetch_rows`, go further than step 3. They
  close what the review found in it.

**Increment C is done**, added to the plan with the owner's new approval after the second look, and built in its own worktree.
- **Verification as run:**
  - the new tests failed first, with 17 failures in subtests;
  - one expectation was corrected before the code: `https://github.com/o/r/%2E%2E/x` spells `/o/x`, which is itself a root;
  - after the code, the set the increment names passed 1692 tests, and after the review fixes 1694, in the worktree and again in main.
- **The reviewer agent** gave one blocking finding, applied. The code made runs of `/` one before it removed dot segments, against the
  order the plan and the spec give, so `/a//%2E%2E/p` got past a removal of `/a/p`. It now removes them first, as RFC 3986 reads a
  path. A server that merges slashes first would read that spelling as `/p`; that reading is not compared. Also applied:
  - tests of every root spelling the plan names, with repositories off and as a redirect;
  - the redirect test checks that the row was refused at the hop;
  - the docstrings and specs say what is decoded.
- **Criterion 8 against the steps:** criterion 8 says what is stored is unchanged, but steps 1 and 3 store an escaped GitHub root as the
  root it spells. The code follows the steps, and the specs now say so.
- **The security-reviewer agent's look**, on a copy of the worktree, with system Python 3.15:
  - **Closed:** no escaped spelling of `.` or `/` it tried got past the loose form or `github_root`, at add, at serve or at fetch,
    across a sweep and 120,000 fuzzed inputs. Nothing but a `KbError` was raised.
  - **One Low from C, applied:** the add asked the lists only about the spelling as given, so an escaped spelling of a listed GitHub root
    was admitted (the fetch still refused it). The add now also asks about the root it stores.
  - **Two older Lows, outside the plan, on the owner's list:**
    - non-ASCII spellings of a removed address (another case, NFD, Latin-1, fullwidth or overlong forms) pass. This matters only on
      servers that fold or normalise them;
    - an escaped arXiv address passes a removed arXiv request and is taken as a page.
- **Difference from the plan's text:** the add's second question to the lists goes past C's steps. It closes what the security look
  found in C.

**The plan is complete.** Its items left undone (the timed-out lookup, a resolver outage, the two older Lows and the stray test line)
are on the owner's list. The owner runs `crawl-approve` after this commit.
