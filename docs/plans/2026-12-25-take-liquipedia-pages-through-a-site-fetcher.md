# Take Liquipedia pages through a site fetcher

Status: Completed
Created: 2026-12-25
Candidate: library-growth#site-fetcher-liquipedia
Specs: docs/specs/fetchers.md, docs/specs/population.md, docs/specs/book.md

## Goal

Liquipedia's wikis are taken through the MediaWiki API that their terms require, by a fetcher of their own, `liquipedia-api`. It holds
`liquipedia.net` exclusively, so no other fetcher requests a Liquipedia page. That is already how the registry treats a held host, at the
first address and at every redirect, for the owner's `kb capture`, the crawl and an agent's request by address.

When it is done:
- `kb capture https://liquipedia.net/<wiki>/<title>` files the page as a `web page` book, through the API, with the owner's contact in
  the User-Agent, and its source records the revision and the licence;
- asking for a held page again sends no request;
- the crawl, and an agent's request by address, use the fetcher only once the crawl plan names it;
- without the owner's contact the fetcher takes nothing, and no other fetcher takes a Liquipedia page either.

This plan adds two general pieces that `fetchers.md` lists as not built: options of the shared client that a fetcher may ask for, and a
crawl plan key that turns a fetcher on. After it, a further site that needs nothing more is one module and one line in the registry.

## Scope

- Two options of the shared client (`kb/webclient.py`), off by default and named by no site: taking a gzip answer, and secret values, which
  are sent only over https to the hosts the policy names, are scrubbed from what the client returns, and refuse an answer that repeats them.
- A general crawl plan key, `fetchers`, that turns on a fetcher marked as taken only when named. The crawl and the add of a request by
  address skip such a fetcher until the key names it; the owner's `kb capture` does not read the key.
- The fetcher module `kb/fetchers/liquipedia.py`, its line in the registry, its tests, and the agents' helper's copy of the fetch reasons.
- The spec lines for what is built, the exception for the contact, and the kind of book.

## Non-goals

- Other MediaWiki sites, Wikipedia included. A general MediaWiki fetcher is an open idea of `fetchers.md`.
- Liquipedia's paid or data API (`https://liquipedia.net/api`), and any `action` but the two named below.
- Getting past a refusal: the fetcher never changes how it presents itself, and sends no browser User-Agent.
- Images, files and templates of a page; the book holds the page's rendered article HTML only.
- A new version of a held page. Asking for it again, by any address that leads to it, is answered from the library, as the terms ask; a
  later plan can add a refresh.
- Turning the fetcher on in the crawl. The key is added empty; naming the fetcher in it is the owner's change to the crawl plan, approved
  with `crawl-approve`.
- Discovery sources that follow a redirect to `liquipedia.net`. Their policies have no `hop_check` today; that predates this plan and is on
  the owner's list.

## Assumptions and constraints

- **Liquipedia's API terms** (`https://liquipedia.net/api-terms-of-use`, retrieved 2026-12-24, sha256
  `43c9cb23b3bded951af1f5610333ba8ee138217cb71c31d7075de7f830a1d8b4`, the reference `fetchers.md` cites) say:
  - every request at most one per 2 seconds, and `action=parse` at most one per 30 seconds;
  - a custom User-Agent that identifies the use and includes contact information; generic ones are likely to be blocked;
  - the client must accept `Content-Encoding: gzip`;
  - results are to be reused as long as possible, with no repeated requests for the same data;
  - content is CC-BY-SA 3.0, with Liquipedia attributed as the source;
  - automated access to the generated HTML pages is never permitted.
- **What was observed.** Provenance: `curl` 8.7.1 on macOS, at commit `8eef4f2`, on 2026-12-24, with the engine's own User-Agent and no
  contact. A page address answered HTTP 403 with and without gzip; the API (`/starcraft2/api.php`, `action=parse` and `action=query`)
  answered 406 without gzip and 200 with it. Conclusion: the API is the way in, and nothing is to get past the 403.
- **What the registry already gives** (`engine/kb/fetchers/__init__.py`, built by the plan
  `2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers`):
  - a fetcher's `exclusive_hosts` are refused to every other fetcher, at the first address (`choose`, `HELD`) and on every hop
    (`hop_check`), for `kb capture`, the crawl, the add of a request by address, and `kb capture-url` and `kb capture-arxiv`;
  - its `contacts` limit the hosts its own fetch may reach (`OFF_CONTACTS`);
  - its `limits` can only tighten a caller's (`apply_limits`);
  - its `prepare` can refuse an address (`Rejected`), and every caller honours that.

  `prepare` is called alike by `kb capture` and the add of a request by address, with sizes and times only, so it cannot tell them apart and
  cannot read the crawl plan. The crawl plan key is therefore read by the callers that run under the plan (Increment B), not by `prepare`.
- **Once a host is held, the registry reads the host of every address** (`fetchers._guards`). The owner's `kb capture-url` and
  `kb capture-arxiv` then refuse a host that `webaddr.canon_host` rejects, such as a label with an underscore, as `UNREADABLE`, as
  `fetchers.md` ("What is built") already allows. That is a change those commands show from Increment D on.
- **The contact is the owner's git identity, and a secret.** The owner chose it on 2026-12-25: the repository's git `user.name` and
  `user.email`. This plan names the two settings and never their values.
  - The fetcher reads them from the engine's own checkout, with `git config --get user.name` and `git config --get user.email` run with a
    fixed argument list, no shell and a short timeout. A missing value, a failed or slow run, or a value that breaks a rule makes `prepare`
    refuse with a fixed reason that holds neither value. No request is made.
  - Each value is printable ASCII (0x20 to 0x7E), with no leading, trailing or doubled space and no `<`, `>`, `(` or `)`. The name is 8 to
    100 characters (so it can be scrubbed without blanking ordinary text), the email 8 to 200 and of the form `local@domain` with a dot in the domain. The User-Agent's contact is
    `<name> <<email>>`, at least 8 characters (`webclient.MIN_CREDENTIAL_VALUE`), so its scrub does not blank ordinary text.
  - The secret values given to the client are the name, the email and the whole contact, each protected alike: scrubbed from what is returned,
    refused when an answer repeats one, and looked for by the echo check. A page that happens to hold the owner's name is refused with the
    echo reason; that is a named limit (Risks), and it keeps the name from ever being stored.
  - It is sent only in the User-Agent of a request to `https://liquipedia.net/<wiki>/api.php`, and the client enforces that (Increment A).
    It is never printed, logged, put in a book's source, file, event or stage state, a test, a tracked file or a message. The crawl names it to
    its log as a secret before the first request, as it names the OpenAlex and LangSearch keys (`population.md`, the keyed sources).
  - An answer is checked for it beyond the client's byte check, because a byte check does not see what an escape spells: every string of the
    parsed JSON, keys included, and `parse.text` with its character references resolved, its percent escapes decoded and its tags removed,
    each case-folded, before any field is used. What is still not seen, such as a contact split by a zero-width character, is a residual risk
    written in the Risks.
  - Tests never run git on the real checkout: the reader takes the command runner as an argument, and the tests give a fake one with a
    made-up identity.
- **The owner's decision on sending the contact.** `population.md` says that nothing may send the owner's name, email or address to any
  outside service, and that sources are asked without a contact. `fetchers.md` says that sending the owner's contact to a site is an
  exception, decided in that fetcher's plan, and that the spec names each site that has it. **The owner's approval of this plan is that
  decision, for `liquipedia.net` only, and is also the `change-direction` word for the one sentence Increment D adds to that line of
  `population.md`.**
- **Pacing across processes.** The client's pacer lives in one process, and the owner's command and a crawl run can run at once. The fetcher
  keeps its last times in `capture/liquipedia.json` in the index root, under an exclusive lock. Before a query it waits until 2 seconds have
  passed since the last request of either kind; before a parse it waits until 2 seconds have passed since the last request and 30 seconds since
  the last parse. The lock is held through the wait and the client's own wait, and the time written is the time the request is sent. The wait
  is never more than 30 seconds. A file that is not valid, or holds a time more than 30 seconds ahead, is refused with a fixed reason that says
  to delete it.
- **A filed page is a book of the kind `web page`.** Its original holds `page.html`, primary, and `api.json`, the parse answer as decoded.
  `page.html` is the answer's `parse.text`, byte for byte, between a fixed opening (a doctype, `<html>`, a `<head>` with
  `<meta charset="utf-8">` and the escaped plain title, then `<body>`) and a fixed closing. Its converters are `trafilatura`, then
  `kb-html-std` (`engine/kb/convert.py`, `TOOLS`).
- **One version per page, for now.** A page is filed once, with its version labelled `r<revid>`. The fetcher takes no later revision
  (Non-goals), so the [agreed] rules of `book.md`, "Versions", which say what is done with a change once it is taken (a meaningful change
  of text is a new version, earlier versions kept), are not reached, and nothing here departs from them. Looking for new versions is a
  [proposed] line of that section (steady-mode crawling, or the owner's request). The later plan that adds a refresh follows the agreed
  rules: a new revision whose text is not meaningfully changed is a sighting, not a version.
- **Every refusal and failure of the fetcher is a `webclient.Refused` with a fixed reason**, so nothing is recorded for it: no failed book,
  no event, and no server text. The crawl ends the row by the reason's kind (`crawlfetch.classify` matches `fetchers.reasons()` first). Each
  reason is `rejected`, never retried, except the two of the pacing file (its lock held too long, or the file not usable), which from
  Increment E put the row off with its try given back. HTTP 403, 406 and 429 from the API become the fetcher's own reason, "Liquipedia refused the request",
  and the fetcher then asks nothing more of the site in that process.
- **`auto_filed`, as `capture_url` keeps it.** A capture with `auto_filed` (the crawl's) never files into a book that is not marked so.
- **The failed book** `01MAM7A8P4TET20K1RSZNKWBJ3`, made on 2026-12-24 by `capture-url` for `https://liquipedia.net/starcraft2/Rush_Defense`,
  is filed into by the owner's first `kb capture` of that page, as `capture-url` files into its own failed fetches.
- **Engine edits void the crawl approval.** The work is built in a worktree, copied to main in one sitting while no crawl run is in progress,
  and the owner runs `crawl-approve` once after the copy.

## Completion criteria

1. A policy that asks for gzip takes a gzip answer, decoded within the size cap on the decoded bytes, and refuses one that decodes past it or
   is not valid gzip. A policy with secret values follows no redirect, sends only over https to the hosts it names, scrubs the values from
   returned text, and refuses an answer that repeats one. Every other policy behaves as before. Tests show it.
2. A fetcher marked as taken only when named is skipped by the crawl and refused at the add of a request by address until the crawl plan's
   `fetchers` key names it, and the approval's text says which fetchers the key names. `kb capture` takes it whatever the key says. Tests
   show it with a fake registry.
3. The registry holds `liquipedia-api` before `web`, marked as taken only when named, and holding `liquipedia.net`. For `kb capture`, the
   crawl and the add of a request by address, a page address, another path on the host, a host below it and a redirect to one never reach
   another fetcher. The agents' helper's copy of the fetch reasons matches. Tests show it.
4. Without a valid git user name and email, every Liquipedia address is refused with a fixed reason, and no request is made. Tests show it.
5. With them, `kb capture` of a page, against a fake API server:
   - files a `web page` book with the source keys named in Increment D, labelled by revision;
   - keeps to the pacing across two processes;
   - sends no request for a held page, and files a page whose canonical address is held as an alias of that book, with no parse;
   - files into a failed book of the same address;
   - keeps the contact out of everything it writes and returns, also when the server echoes it in the forms the checks cover.

   Tests show each.
6. The specs name what is built, `liquipedia.net` as the one site sent the owner's contact, and the kind of book.
7. A conversion of a page this fetcher filed is not kept when the text or the title any converter made holds a value the fetcher sends, so
   no split of the contact that a converter joins again is indexed or shown; the stage fails with a fixed reason. The echo check of the API
   answer costs at most a few seconds and well under 1 GB on any answer within the cap. A pacing file replaced while held, one with a missing
   time, or one left with a broken record never gives a clean slate or rejects rows for good, and a busy or unusable pacing file puts a row
   off without using one of its tries, or a unit of the day's fetches when no request was sent for it. Both checks, and the check of the
   title a capture stores, also find a value whose words appear in order as the index's own tokenizer splits them, for the spellings the
   tests name (a space, a dot or a table cell between them, the marks and signs the fourth look found, an accent, a hidden character, a
   fullwidth or mathematical letter), so nothing of the contact is found by a search of the index. A refused conversion ends the book in the
   crawl without a charge to the breaker, and one whose values cannot be read now is put off without a failed try. A times file deleted or
   replaced while a turn holds the lock never lets two turns overlap. Tests show each.
8. After the owner has approved the crawl, one live `kb capture https://liquipedia.net/starcraft2/Walling` files a book that `kb process`
   converts and indexes, and its record is in the Result.

## Increments

### Increment A — Gzip answers and secret values in the shared client

**Outcome:** completion criterion 1 holds.
- **Gzip.** A policy with `accept_gzip` sends `Accept-Encoding: gzip`. It takes an answer that names no encoding, or exactly `gzip`, and
  refuses any other or more than one, `x-gzip` and `deflate` included. A gzip answer is decoded as it streams, in bounded steps, with the
  encoded bytes, any `Content-Length` and the decoded bytes all held to the size cap. An answer that decodes past the cap, is not valid gzip,
  ends early or has data after its end is refused. The type and first-bytes checks run on the decoded body. The result says the body was
  decoded and gives the decoded size beside the kept headers. Every other policy sends `identity` and refuses an encoded answer as before.
- **Secret values.** A policy's `secret_values` (empty by default) and `secret_hosts` go together: a policy with secret values names at least
  one exact host, follows no redirect, and refuses before sending any request that is not https to one of those hosts. Each value is at
  least `MIN_CREDENTIAL_VALUE` long. The values are scrubbed, as credentials are, from every header and message the client returns, and an
  answer whose kept headers or decoded body hold one is refused with a fixed reason that holds none of it.

**Dependencies:** none.
**Affected areas:** `engine/kb/webclient.py` (its module docstring included, which says today that a response must not be encoded),
`engine/tests/test_webclient.py`, `docs/specs/population.md` ("Pacing, the type gate and the shared client").
**Steps:**
1. Write the tests first, with a fake server, and see them fail:
   - a gzip answer decoded, and one with no encoding taken as it is;
   - a decoded size one byte past the cap refused, and a small answer that decodes to many times the cap refused before all of it is decoded;
   - a corrupt, a truncated and a trailing-data stream refused;
   - two encodings, `x-gzip` and `deflate` refused, and a `Content-Length` past the cap refused;
   - a decoded body that starts like a PDF refused for a JSON type;
   - a policy without the options unchanged;
   - a policy with secret values refused when made without hosts, with a short value, or with redirects on; a request over http or to another
     host refused before it is sent;
   - a secret value echoed in a kept header, the Content-Type, an error status and the body: each refused or scrubbed, and the value in
     nothing returned or raised.
2. Add the options, off and empty by default, and the header `accept_gzip` sends.
3. Decode with `zlib` in gzip mode in bounded steps, with a limit on the output of each step.
4. Run the body checks on the decoded bytes, bind the secret values to their hosts, add them to the scrub list, and refuse an answer that
   holds one.
5. Correct the module docstring, and add one line to `population.md` for the options.

**Verification:** `engine.tests.test_webclient`, `engine.tests.test_capture_policy`, `engine.tests.test_crawllists`,
`engine.tests.test_urlhaus`, `engine.tests.test_capture_url` and `engine.tests.test_crawlfetch`, run from the repository root with
`KB_CONFIG_DIR` set to an empty folder, using `engine/.venv/bin/python -B -W error::ResourceWarning -m unittest`.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-take-liquipedia-pages-through-a-site-fetcher#A`.

### Increment B — A crawl plan key that turns a fetcher on

**Outcome:** completion criterion 2 holds.
- A `Fetcher` gains `named_only`, false by default. The fetchers of today keep it false and behave as before.
- The crawl plan gains `fetchers`, a list of fetcher names, empty by default, in a section of its own. A name that is not a fetcher of the
  registry with `named_only` is refused when the plan is read.
- The crawl's fetch step treats a `named_only` fetcher the key does not name as an off source: the row ends with the fixed reason "the crawl
  plan does not turn this fetcher on", `rejected`, not retried. The add of a request by address refuses such an address with the same reason,
  shown to the agent as "the address is blocked". `kb capture` does not read the key.
- The approval's text gains one line: the fetchers the key names, or that it names none.

**Dependencies:** none.
**Affected areas:** `engine/kb/fetchers/__init__.py` (the field, the reason in `OWN_REASONS`), `engine/kb/crawlplan.py`,
`engine/kb/crawlfetch.py` (the fetch step), `engine/kb/agentworks.py` (the add), `engine/kb/crawlapprove.py`, `package/kb/helper/kb` (the
copy of the fetch reasons), their tests, `docs/specs/fetchers.md` ("What is built", "Not built yet", "The callers"), `docs/specs/population.md`
(the plan's keys), `engine/README.md`.
**Steps:**
1. Write the tests first, with a fake registry holding a `named_only` fetcher, and see them fail: the key's default and checks; a crawl row
   ended and a request by address refused while the key does not name it; both served while it does; `kb capture` served either way; the
   approval text in both states; the helper's copy equal to `crawlfetch.REASONS`.
2. Add the field, the key, the two callers' checks, the reason, the approval line and the helper's copy.
3. Update the specs and `engine/README.md`.

**Verification:** `engine.tests.test_fetchers`, `engine.tests.test_crawlplan`, `engine.tests.test_crawlapprove`,
`engine.tests.test_crawlfetch`, `engine.tests.test_crawlworks`, `engine.tests.test_agentworks`, `engine.tests.test_capture_any` and
`engine.tests.test_package` (with `KB_WORKBENCH_CHECKOUT` set to the workbench checkout), run as in Increment A.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-take-liquipedia-pages-through-a-site-fetcher#B`.

### Increment C — The fetcher's API client: what it claims, the contact, the pacing and the two requests

**Outcome:** `kb/fetchers/liquipedia.py` holds the pieces the capture uses. It is not yet in the registry, and nothing is filed.
- **What it claims.** `https://liquipedia.net/<wiki>/<title>`, as a canonical address, with `<wiki>` in `[a-z0-9]+` and not `api`. It
  refuses another host, http, `index.php` or `api.php`, a query or a fragment, an empty title, a percent escape that does not decode to
  UTF-8, and a title that holds a character MediaWiki does not allow in titles (`|`, `#`, `<`, `>`, `[`, `]`, `{`, `}`, or a control
  character), after decoding. Its claim is the wiki and the title (underscores as spaces).
- **The title-to-address rule.** A canonical title from the API becomes its page address: spaces become underscores, the title is
  percent-encoded as MediaWiki's page addresses are (letters, digits and `-_.~:/!$()*,;@` kept), and the result is canonical.
- **The contact reader**, by the rules in "Assumptions and constraints".
- **The policy.** The caller's policy, copied, with the User-Agent `knowledge-base/<version> (personal research library; <contact>)`, the
  email and the contact as secret values bound to `liquipedia.net`, `accept_gzip` on, no redirect followed, and JSON only. The fetcher's
  `Limits` give a cap of 5,000,000 bytes and a gap of 2 seconds.
- **The pacing state file**, by the rules in "Assumptions and constraints".
- **The two requests**, each with `format=json` and `formatversion=2`:
  - `action=query&prop=info|revisions&rvprop=ids&redirects=1&titles=<title>` gives the canonical title, the page id and the latest revision id;
  - `action=parse&oldid=<revid>&prop=text` gives the article HTML.
  - Each answer is checked: JSON within the cap; `title` a text, `pageid` and `revid` integers of at least 1, `text` a text; an `error` object
    turned into a fixed reason by its `code` (`missingtitle` as "no such page", any other as "the API refused"); the contact looked for as
    "Assumptions and constraints" says.
- **The refusals**: every one a `webclient.Refused` with a fixed reason; 403, 406 and 429 as "Liquipedia refused the request", after which
  the module asks nothing more of the site in that process.

**Dependencies:** A.
**Affected areas:** `engine/kb/fetchers/liquipedia.py` (new), `engine/tests/test_fetcher_liquipedia.py` (new).
**Steps:**
1. Write the tests first, with a fake API server and a fake git runner with a made-up identity, and see them fail:
   - every claimed and refused address form above, `%7C` and `api` included;
   - the title-to-address rule on titles with spaces, a colon, an apostrophe, a slash and a letter outside ASCII;
   - every rule of the git values (missing, a failed or slow run, each form refused, a name under 8 characters), with no message holding a
     value;
   - the User-Agent sent to the API only, and the contact absent from everything returned or raised, also when the fake server echoes it in
     a header, the canonical title and `parse.text`, the name alone and the email alone as well as the whole contact, with JSON `\u` escapes, decimal and hex character references, percent escapes, split by a tag,
     and in another case;
   - pacing across two processes: no two requests less than 2 seconds apart and no two parses less than 30 seconds apart, as sent; a bad
     or future state file refused, and the wait capped;
   - each answer check, the `error` codes, and the stop after 403, 406 or 429.
2. Write the module's API client.

**Verification:** `engine.tests.test_fetcher_liquipedia` and `engine.tests.test_webclient`, run as in Increment A.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-take-liquipedia-pages-through-a-site-fetcher#C`.

### Increment D — File a page, and put the fetcher in the registry

**Outcome:** completion criteria 3 to 6 hold.
- **The fetcher** is `Fetcher(name="liquipedia-api", ...)` with `named_only=True`, `exclusive_hosts=("liquipedia.net",)`,
  `contacts=("liquipedia.net",)`, the `Limits` of C, `types` JSON only, `kinds=("web page",)`, `needs` naming the git user name and email,
  `held_key` the `url` key of the page address, and its fixed `reasons`. Its `prepare` reads the git values and refuses with a fixed reason
  when they are missing or bad.
- **Its capture**, for each address:
  - **held before any request**: the address is looked up as a `url` or `url_alias` key; a held page sends no request;
  - **the query**: its canonical title gives the canonical page address; when a book holds that address, the asked address is added to it as
    a `url_alias` and no parse is asked;
  - **the parse**, for the revision the query gave, and the page is filed as a new book, or into a book whose earlier fetch of the asked or
    canonical address failed, under the `auto_filed` rule.
- **The source**, as keys: `address_asked`, `address_final` (the canonical page address), `api_address` and `api_query_address` (with no
  User-Agent), `wiki`, `page_id`, `revision`, `retrieved`, `headers` (the parse answer's kept headers, scrubbed, as received), `decoded_bytes`,
  `sha256` and `bytes` of `api.json`, `licence` `CC-BY-SA 3.0` and `attribution` `Liquipedia`, and the fetcher's name, as every fetcher
  records it.
- **Keys, events and stages** as `capture-url` writes them, the title through the store's title rule, and the version labelled `r<revid>`.
- **The crawl** names the email and the contact to its log as secrets before the first request of the fetcher.
- **The registry line**: `liquipedia-api` between `github-repo` and `web`. With it, `HELD`, `OFF_CONTACTS`, `UNREADABLE` and the fetcher's
  reasons join `crawlfetch.REASONS`, so the helper's copy and the test that today asserts `HELD` is absent from it change with it.

**Dependencies:** B, C.
**Affected areas:** `engine/kb/fetchers/liquipedia.py`, `engine/kb/fetchers/__init__.py` (the one line of the registry), `engine/kb/crawlfetch.py`
(the log's secrets), `package/kb/helper/kb` (the copy of the fetch reasons), `engine/tests/test_fetcher_liquipedia.py`,
`engine/tests/test_fetchers.py` (the order test), `engine/tests/test_crawlfetch.py`, `engine/tests/test_capture_any.py`,
`docs/specs/fetchers.md` ("What is built", "Choosing a fetcher", "Owner settings of a fetcher"), `docs/specs/population.md` (the line on not
sending the owner's details, and the keyed sources), `docs/specs/book.md` ("Kinds and their profiles"), `engine/README.md`.
**Steps:**
1. Write the tests first, with a fake API server, a fake git runner and made-up answers, and see them fail:
   - the registry's order and claims, with the new fetcher before `web`;
   - through `kb capture`, the crawl's fetch step (with the key naming the fetcher) and the add of a request by address: a page, another path
     on the host, a host below it and a redirect to one, never reaching `web`;
   - with no git values, every address refused with no request;
   - held with no request; a redirect title filed under its canonical address with the asked one as a `url_alias`; a second address of a held
     page added as an alias with no parse; the filing into a failed book made by `capture_url.capture`; the crawl not filing into the owner's
     book;
   - the source and the files as named;
   - the contact absent from every file of the book, the events, the stage state, the index, the crawl log and the printed output, also when
     the fake server echoes it;
   - the convert stage takes the built `page.html` with both converters, and the scan runs on it as on any page;
   - the helper's copy equal to `crawlfetch.REASONS`.
2. Write the capture, the `Fetcher`, the registry line, the log's secrets and the helper's copy, and change the test that asserts `HELD` is
   absent from the reasons.
3. Write the specs and `engine/README.md`: what the fetcher takes, the git values it reads, its pacing and the licence. In `fetchers.md`, a
   [builder] line naming `liquipedia.net` as the one site sent the owner's contact. In `population.md`, one sentence on the line that forbids
   sending the owner's details, naming that exception, the fetcher and the crawl plan key that turns it on in the crawl.

**Verification:** `engine.tests.test_fetcher_liquipedia`, `engine.tests.test_fetchers`, `engine.tests.test_capture_any`,
`engine.tests.test_capture_url`, `engine.tests.test_convert_run`, `engine.tests.test_crawlfetch`, `engine.tests.test_crawlworks`,
`engine.tests.test_agentworks` and `engine.tests.test_package` (with `KB_WORKBENCH_CHECKOUT` set), run as in Increment A.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-take-liquipedia-pages-through-a-site-fetcher#D`.

### Increment E — Check the converted text for the contact, and close the gaps the second security look found

**Outcome:** completion criterion 7 holds. The security review of A to D found that an echo of the contact split in the API answer could be
joined again by the library. The fixes folded into D's commit, given a second look, still let a split by an element whose content a converter
drops (`<style>`, `<script>`, a hidden element, `<time>`) or by a `>` inside a comment or a quoted attribute through, and no list of tags
converges. So the check moves to where the joined text exists, and the smaller gaps of that second look are closed:
- **The convert check.** `convert.convert_version`, once the converters have made their outputs and before any is recorded, asks the fetcher
  named in the version's source (`fetchers.by_name`, the registry's own entry, never a name the source holds that the registry does not)
  for its `log_secrets()`. When there are any, the title and the text of every block of every output are joined, cleaned as `textutil.clean`
  cleans, with compatibility forms folded, white space collapsed and case folded, and an output that holds any value fails the stage with
  the fixed reason "the converted text holds a value the fetcher sent, so it is not kept". No conversion is recorded or put in use, no
  title is taken from it, and so nothing is indexed. The outputs stay filed under `derived/`, read by no later stage. A version whose
  fetcher sends nothing is converted as before. A version whose fetcher sends values but cannot give them now (git slow or missing, or the
  values unset) fails the stage closed, with the fixed reason "the values the fetcher sends cannot be read now, so the conversion waits for a
  later run", and the next run tries it again. The folding makes only the compatibility forms that hold an ASCII letter or sign, and reads a
  `_` a fold makes as a space too.
- **The cost of the API answer's check.** `_repeats` tests each form as it is made and stops at the first match, and folds compatibility
  forms per distinct character, as `_unhidden` drops hidden ones, so no answer within the cap makes many full-size copies.
- **The pacing file.** After the lock is taken, the open file is compared (device and inode) with the file now at its name, and opened
  again when they differ, a few times at most, then `PACING_BAD`. A record with a missing time reads that time as now. The record is
  written padded to a fixed width, so it is never cut and no tail of an older record is left. `PACING_BAD`, like `PACING_BUSY`, is the
  crawl's `stopped` outcome, so an unusable file puts rows off and rejects none. A turn that had to open the file again reads its record as
  now, as a missing time is read. The lock is taken on a lock file of its own beside it, `capture/liquipedia.lock`, which no reason tells
  anyone to delete and the fetcher never replaces, so a data file deleted or put in place with an old record while a turn holds the lock
  gives no other turn an earlier start; a lock file that is not a regular file is `PACING_BAD`.
- **The words of a value, as the index reads them.** Both the check of the API answer and the convert check also compare each value as a
  sequence of words, and the words are the index's own: the text and the value are split by SQLite's FTS5 tokenizer with the index's
  `tokenize` setting (`unicode61 remove_diacritics 2`), in a table in memory that is read back and dropped, never by a copy of its rules in
  Python, which the fourth security look found to differ on about 1,600 characters. A test holds the setting equal to the index's. A value
  whose words appear in that order, side by side, is found, in each form of the text: as given, cleaned (hidden characters dropped) and
  folded (compatibility letters). So a space or a line break inside the email, a dot or a table cell between the words of the name, the
  marks and signs the fourth look found, an accent, a hidden character and a fullwidth or mathematical letter are found. Each form is made
  and checked once. A page that holds an ordinary text with the same words in order is refused too; that is an availability cost, never a
  leak.
- **The title a capture stores.** The canonical title of the query answer, which becomes the book's title at capture and which the convert
  check never sees, is checked for the words of each value the same way before anything is filed, and refused with the fetcher's echo reason.
- **The size of an answer's check.** An answer that holds more strings than the two API answers need (a few dozen, keys included) is refused
  with the fixed reason of a bad answer before the echo check runs, so no answer within the cap takes more than a few seconds to check.
- **A refused conversion in the crawl.** `crawlsteps.convert_and_index` ends a book whose conversion fails with "the converted text holds a
  value the fetcher sent" for good, as a book with no converter is ended, with no failed try and no charge to the breaker. One that fails with
  "the values the fetcher sends cannot be read now" is left for a later run with no failed try, so it is never parked for it.
- **A put-off row keeps its try.** `crawlstate.finish` takes `count_try=False`, which gives the try back, and the time the row waits
  (at most a day); the crawl passes them for `PACING_BUSY`, which waits `BUSY_HOLD_S`, and `PACING_BAD`, which waits a day. In the same
  transaction it gives back the units of the day's fetches that `reserve` took for the row, but only when the fetcher sent no request for it:
  a put-off after the query was sent (the parse's turn busy, or the record not written) keeps its units and counts its try.
- **The held key's refusal.** A `page_address` refusal from `held_key` in the crawl's fetch step is classified like any refusal of the
  capture, so it cannot end the run.
- **The specs** say what is built and no longer claim more than the checks do.

**Dependencies:** D.
**Affected areas:** `engine/kb/convert.py`,
`engine/kb/fetchers/liquipedia.py`, `engine/kb/crawlstate.py` (`finish`), `engine/kb/crawlfetch.py` (the put-off and the held key),
`engine/kb/crawlsteps.py` (a refused conversion), `engine/tests/test_convert.py`, `engine/tests/test_fetcher_liquipedia.py`,
`engine/tests/test_crawlstate.py`, `engine/tests/test_crawlfetch.py`, `engine/tests/test_crawlsteps.py`, `docs/specs/fetchers.md` (the Liquipedia lines), `docs/specs/pipeline.md` ("Safety of captured content"),
`docs/specs/population.md` (a put-off row keeps its try).
**Steps:**
1. Write the tests first and see them fail:
   - a page filed by the fetcher whose converted text joins the made-up contact again, for each split of the second look (`<style>`,
     `<script>`, a hidden element, a comment or an attribute holding `>`, a mix with a reference), through the real scan and both extractors:
     the stage fails with the fixed reason, no conversion is in use, the title is not taken and the index holds nothing of it; the same page
     with no contact in it converts as before; a page of another fetcher, or one whose fetcher sends nothing, is not checked;
   - the check of an answer built to be costly near the cap (U+FDFA, distinct raw forms) within a time and a memory bound;
   - a pacing file replaced while a turn holds the lock, a record with a missing time, a record left longer than the new one: no clean slate,
     no `PACING_BAD` for the tail;
   - `PACING_BAD` and `PACING_BUSY` in the crawl: the row is `queued` again with its tries unchanged and waits; no breaker charge;
   - a held key that refuses ends the row as a refusal and the run goes on;
   - the third look's spellings: the email with a space or a line break inside it or around its `@`, split by a `<style>` and a `<br>`, or
     by a table cell; the name joined by a dot or split by a hidden element; an accent, precomposed and combining, on a letter of the
     name and of the email: each refused at the fetch where the answer shows it, and refused at the convert stage through the real
     extractors otherwise;
   - a pacing file put in place with an old record while a turn waits for the lock: the turn waits the full gap;
   - a put-off row's units of the day's fetches given back, so a row put off five times leaves the day's count as it was;
   - in the crawl, a refused conversion ends the book with no failed try and no breaker charge, and values that cannot be read leave it
     for a later run with no failed try, also after more refusals than the breaker allows;
   - the fourth look's spellings, a mark or a sign between the words of the name and of the email (U+0305, U+0903, U+20DD, U+2100,
     U+2122, U+19B0, and a mix with an accent), through the real scan and both extractors and the index: refused, and a search for the
     name finds nothing; a canonical title spelled so is refused at the capture and no book is filed; the words a check reads equal what
     the index's tokenizer gives for every code point between two words;
   - an answer with more strings than the cap of strings refused as a bad answer, and the costly answer of many short strings within the
     time bound;
   - a put-off after the query was sent keeps its try and the day's units; one before any request gives both back;
   - a data file deleted, and one put in place with an old record, while a turn holds the lock: a fresh turn waits for the lock and then the
     full gap.
2. Write the code.
3. Write the specs.
4. Ask the security reviewer for a second look at E, on a copy, after the fixes of that look a third and a fourth, after the
   fixes of the fourth a fifth look at those fixes only, and after the fixes of the fifth a sixth, the last.

**Verification:** `engine.tests.test_fetcher_liquipedia`, `engine.tests.test_convert`, `engine.tests.test_convert_run`,
`engine.tests.test_crawlstate`, `engine.tests.test_crawlfetch`, `engine.tests.test_crawlsteps`, `engine.tests.test_crawlworks`,
`engine.tests.test_fetchers` and `engine.tests.test_capture_any`, run as in Increment A.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-take-liquipedia-pages-through-a-site-fetcher#E`.

### Increment F — One live capture

**Outcome:** completion criterion 8 holds.
**Dependencies:** E, A to E copied to main, and the owner's `crawl-approve`.
**Affected areas:** this plan's Result.
**Steps:**
1. Run `kb capture https://liquipedia.net/starcraft2/Walling`, then `kb process` for the book it names.
2. Check that the book's files, its events and the two outputs hold neither git value, with a scratch script that reads the values itself
   and prints only a count for each file, so no value enters the conversation or the Result.
3. Record in the Result what each command printed, the counts, the fetcher's name, the revision and the converters used. If it is refused,
   record the fixed reason and stop: no retry in another form.

**Verification:** the commands, recorded as run. No test run: no code changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-take-liquipedia-pages-through-a-site-fetcher#F`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. After A to E are copied to main, the union of
their test modules is run once in main, with `KB_CONFIG_DIR` set to an empty folder. A security review of A to D is asked of the owner once,
before the copy: they parse untrusted gzip and JSON, run git, and send the owner's contact. E's fixes get a second look before the copy, and the fixes of each look a further one: the fourth security round, which the owner allowed
past the cap of three on 2026-12-25, a fifth, on the fixes of the fourth only, and a sixth, on the fixes of the fifth only, which the owner
allowed the same day. The owner ended the rounds after the sixth and accepted what it left (Risks); the change that makes each form once is
checked by E's tests and has no look of its own.
F is recorded as run.

## Risks and sensitive actions

- **A request that carries the owner's git name and email** goes to `liquipedia.net` over https for each query and parse, from the owner's
  command, and from the crawl once the owner names the fetcher in the crawl plan.
- **An agent's address, with the owner's identity.** Once the key names the fetcher, an agent's request by address puts a title the agent
  chose into the request, beside the owner's contact. Text an agent was steered into writing could then reach Liquipedia under the owner's
  name, which `fetchers.md` accepts for unnamed requests and is here named. The approval line of the key says so.
- **Decoding gzip, parsing JSON and running git** are new handling of untrusted input and a new subprocess. The bounded decode, the field
  checks, the fixed argument list and their tests are the guard.
- **A page that holds the owner's name** is refused, never filed, so a namesake's page cannot be taken.
- **The echo check has limits.** A contact that a page splits, or spells in a form the checks do not decode, passes the check of the API
  answer and is kept in the book's original `page.html` and in the converters' outputs under `derived/`, which stay on the owner's disk. The
  check of the converted text keeps it out of what is indexed and searched, exactly, since the index holds the block text that check reads.
  What a reader sees is checked for the spellings the tests name, not for every spelling: **accepted by the owner on 2026-12-25**, a page
  made to hide the contact can still show it to a reader, and as the book's title, with a decoration the checks do not undo (a combining
  mark inside a word, a sign SQLite reads as a letter between the words, a look-alike letter of another alphabet), or with a title or a
  heading of a chosen length that a display cuts to end on the name. Each needs someone who already knows the contact and sets out to hide
  it: Liquipedia, which receives it, or a wiki editor who knows it. An echo of the User-Agent as sent is caught. Also accepted the same day:
  a lock file deleted or replaced while a turn holds it lets another turn run at once, which needs a writer inside `capture/`, as the times
  file does; and a refusal before any request is marked as sent when the times file then fails to write, which errs toward charging a unit.
  A change of the git values later means an earlier page is checked for the new values only.
- **The pacing state file** is in the index root, so anything that can write there can change it. A bad or future time is refused and the wait
  is capped, so the worst it can do is stop the fetcher.
- **The terms can change.** A refusal is the fetcher's fixed reason, never a retry in another form.
- **Engine edits void the crawl approval** until the owner runs `crawl-approve`, once after the copy.
- **Licence:** the books are CC-BY-SA 3.0, and the source records the attribution. Publishing them in any form would carry that licence.

## Review record

**Round 1: the project's `reviewer` agent (read only), 2026-12-25.** It recommended "blocking findings": 2 blocking and 12 not blocking.
All were applied in this revision. Its claims about the registry were confirmed against the code.

- **Applied, blocking:**
  - The crawl plan key could not be read by `prepare`, which gets the same inputs from `kb capture` and the add. The key is now a general one,
    read by the crawl's fetch step and the add (new Increment B), and a fetcher declares that it waits for it.
  - The registry line changes the crawl's fetch reasons, which a test and the helper's copy pin. Both are now in B and D.
- **Applied, not blocking:**
  - Every refusal of the fetcher is a refusal with a fixed reason, never a failed record, and 403, 406 and 429 are its own reason.
  - No new version of a held page by any address; the `auto_filed` rule is stated.
  - The contact rules are the plan's own, with a least length.
  - The crawl names the contact to its log as a secret.
  - The client binds secret values to https and their hosts.
  - The echo check covers percent escapes and tags, and its limits are named.
  - The live check never reads the contact into the conversation.
  - The agent's address beside the owner's identity is a named risk.
  - The approval text does not depend on a file.
  - Titles with `|` and the wiki `api` are refused.
  - The pacing time is the time sent, and the two waits are stated.
  - The cap is a `Limits` value, and the decoded size is recorded.
  - The `UNREADABLE` change to `capture-url` is named.
  - Discovery redirects are a non-goal.
  - Each increment names the specs it changes.
  - The edit of `population.md` is named as the `change-direction` word.
**Rounds 1 and 2: Codex through the review engine (`ask-codex`), 2026-12-25, `gpt-5.6-terra`.** Both read "changes needed".
- **Round 1, applied:** the plan said its one version per page did not meet the agreed version rule. That was wrong: the rule governs a change
  once taken, and the fetcher takes none. The text is corrected, and a later refresh is bound to the agreed rules.
- **Round 1, rejected:** that the roadmap candidate names a contact file. The owner chose the git identity in this conversation, and a
  candidate's dependencies are hints; its outcome and boundary are unchanged.
- **Round 2, applied:** the name was not protected as the email was. It is now a secret value too, with its own echo tests.
- **Round 3** (`gpt-6.1-sol`): no meaningful changes. The review converged in 3 of 3 rounds.

- **Owner's change, 2026-12-25:** the contact is the repository's git user name and email, in place of a contact file.

**After approval, 2026-12-25.** The reviews of each increment, and the security reviews, are recorded in the Result. The owner approved four
changes of the plan after they came back:
- Increment E added, to check the converted text for the contact and close the smaller gaps of the second security look (the live capture
  became F);
- E's Assumptions and steps brought to what the third look's fixes do, and a fourth look allowed past the cap of three rounds;
- the fourth look's fixes (the index's own tokenizer, the title, the string cap, the lock file, the sent mark) and a fifth look;
- after the sixth and last look, the claims cut to the tested spellings, and its Medium and one Low, with two Lows of the fifth, accepted
  as residual risks in the Risks.

## Deferred work

- A new version of a held Liquipedia page, to take a later revision.
- Other MediaWiki sites with a published API, if a project needs one.
- An entry for Liquipedia in `docs/specs/walled-sites.md`, recording the terms.
- A page fetched before a change of the git name or email is checked against the new values only; recording which contact a page was
  fetched with, without storing a form of it that can be guessed back, is left for a later plan.

## Result

Built in git worktrees from the plan's commit, then copied to main one increment per commit. Increment F, the one live capture, waits for
the owner's `crawl-approve`. The short commit names below are of the worktree branch, where each increment was amended as it was fixed;
main holds each increment as one commit with its `Plan:` trailer.

**Increment A, the shared client.** Done and reviewed. The project's reviewer agent took two looks and found no blocking findings. Its
small points were applied: the encoding message names only the codings the server sent; a test covers a secret value whose collapsed form
appears in the body; and the docstring of `_secret_hosts` gives every rule. Verification as written: "Ran 643 tests ... OK".

**Increment B, the crawl plan key.** Done and reviewed. The reviewer agent took two looks and found no blocking findings. Applied:
- an assertion that could not fail now indexes the reasons;
- the new test classes moved before each file's `__main__` guard;
- `Fetcher.crawl_note`, shown under the approval summary's line for each named fetcher;
- the `kb capture` test runs with the key naming none and naming the fetcher, and builds its plan from the test's config folder, not the
  home folder;
- the crawl test asserts that the row ends with the fetcher's own refusal.

Verification as written: "Ran 1023 tests ... OK". Differences from the plan:
- the agents' helper copy of the reasons was left unchanged in B, because no fetcher waited to be named yet; D changes it;
- `docs/specs/fetchers.md`, "The callers", keeps its [proposed] sentence. Rewording a direction line is the owner's.

**Increment C, the API client.** Done and reviewed. The reviewer agent took three looks, the round cap. The first found two blocking
findings:
- a client refusal could carry the server's own text, the contact escaped included;
- the tag pattern took time that grew with the square of a crafted answer's length.

Both were fixed, along with these not-blocking points:
- headers, and names spaced by any white space, a no-break space or `_`, are checked for the contact;
- the pacing lock is bounded and every file error is a fixed reason;
- a huge integer and a lone surrogate are refused;
- the git call runs with no `GIT_*` variable;
- the caller's extra headers and credentials are not sent.

The second look found that my first pacing rewrite wrote the send time before the client's own wait. That was fixed by holding the lock
through the request again. The third look found nothing blocking. After it, `policy()` was changed to set the client's own gap to 0, so a
turn under the lock is bounded; D's review read that change. Verification as written: "Ran 163 tests ... OK".

Differences from the plan:
- **Not test-first.** The module was written before its tests.
- **The pacing keeps the end time of each request, with the lock held through the request.** The plan says the time written is the time
  sent. Holding the lock through the request is what makes the spacing of the real sends hold across processes.
- **Pacing limits.** A request is limited to 30 seconds and the lock is waited for at most 150, with a new fixed reason for a lock held too
  long.
- **Read failures.** The client's read failures become the fixed "could not be read".

Not done: a test of two processes asking at the same moment. The two-process test runs them one after the other, and a lock test shows
that a second turn is excluded while a request runs.

**Increment D, filing a page.** Done and reviewed. The reviewer agent took two looks.

The first look found one blocking finding: a repeated JSON key could hide an escaped contact from the check while the raw answer was filed.
An answer with a repeated key or a constant such as `NaN` is now refused. Also applied:
- a title over 255 bytes is not claimed, so one address can no longer end the crawl's fetch step;
- a larger `min_gap_s` is kept by the pacing file, up to 30 seconds;
- the source holds exactly the plan's keys;
- a stopped book of the canonical address is resumed, with the asked address as an alias, and no parse is asked;
- the canonical address is looked up in both spellings;
- a site refusal reads "the site refused" to an agent;
- a stale spec sentence is corrected, and a crawl test was added for other addresses of the host.

The second look found nothing blocking, and its two small points were applied.

Left as they are:
- An alias added without a fetch carries no sha256, since no bytes were fetched.
- The crawl names the name as well as the email and the contact to its log, as the Assumptions protect each alike.
- git is read up to three times per row.
- A crawl redirect to the host is shown only through the shared hop check, in the `kb capture` test.

Verification as written, on the final commit: "Ran 1083 tests ... OK" (the first run, before the review, was "Ran 1078 tests ... OK"). Because D's
registry line touches B's and A's areas, these were rerun too: test_crawlplan, test_crawlapprove, test_webclient, test_capture_policy,
test_crawllists and test_urlhaus, "Ran 481 tests ... OK". That run came after the first review's fixes and before the last two small points,
which change only the capture.

The first run had one failure, a test of `capture_url` that assumed no fetcher holds a host; it now uses a registry with none. Since a host
is held, a host that has no canonical form (an underscore in its name, for one) is refused for every fetcher, as `fetchers.md` says.

Differences from the plan:
- **Not test-first.** The capture was written before its tests.
- **A row that must arrive as a PDF** is passed on by `prepare`, so the address is refused as held.
- **The convert and scan test** runs the real scan tool and both extractors on the built page. It is skipped where `engine/.venv` is
  missing.
- **What the crawl test covers.** It replaces the fetcher's capture, so it shows the choice, the key, `prepare` and the log's secrets, and
  no request.
- **The specs** got [builder] lines. The [proposed] lines of "Owner settings of a fetcher", which still name a config file, were left for
  the owner.

### Security review of A to D

The owner asked for a security review of A to D before the copy to main. The project's security reviewer ran its tests on a copy, with a fake
API, a fake git and a made-up identity. It found no Critical or High finding, one Medium and three Low:
- **M1, Medium.** An echo of the contact split by a hidden character (a soft hyphen, a zero-width space, a word joiner), by a tag (`<br>`,
  table cells) or written in fullwidth letters passed the echo check. The library's own cleaning of a title, or a converter's reading of tags,
  then joined the name or email again in the book.
- **L1, Low.** An emptied or deleted pacing file, or a failed write between cutting the file and writing it, removed the pacing.
- **L2, Low.** A title with a `.` or `..` segment (`%2E%2E` in an address, or such a title from the API) made a key of another page of
  `liquipedia.net`.
- **L3, Low.** A pacing lock held by another process made each row wait 150 seconds, then rejected it for good.

Found sound: the contact goes only over https to `liquipedia.net`, no redirect is followed, the caller's headers and credentials are not
sent, refusals hold fixed text only, the gzip bounds hold, the plain, escaped, reference and percent forms are caught, git runs safely, and
the crawl log treats the contact as a secret. Not covered: TLS (the tests patch it out), the crawl step with a hostile title, the add path
of an agent's request, and the index and search stages.

All four were fixed on the owner's word, each with a test that failed before the fix:
- **M1.** The check also looks at each form with its tags read as a space, as `textutil.clean` leaves it, and with compatibility forms folded.
  A new test passes split pages through the real scan and both extractors, and requires that whatever they join again was refused first.
  A kept header is already cleaned and scrubbed by the shared client, and a test now shows it holds neither value.
- **L1.** The record is written over the old one before the file is cut to it. A new, emptied or deleted file reads as a request just now.
  Each process keeps its own last times as a floor, and a `capture` folder that is a link is refused.
- **L2.** A title with a dot segment is not claimed and makes no address, and a title from the API makes an address only when that address
  claims the same title back.
- **L3.** A busy lock is now the crawl's `stopped` outcome: the row waits for a later try and no breaker is charged. For 10 minutes after,
  that process tries the lock once without waiting.

The fixes were folded into D's commit, since D puts the fetcher in the registry and C alone is not reachable. The new tip's tree is the
one tested. Verification on it, D's line with test_webclient (C's line): "Ran 1230 tests in 77.386s / OK".

Second look at the fixes (the security reviewer, on a copy): L2 holds (a fuzz of 200,000 titles found no wrong key and no wrongly refused
title). M1 is not closed: a split by an element whose content a converter drops (`<style>`, `<script>`, a hidden or `aria-hidden` element,
`<time>` for trafilatura), or by a `>` inside a comment or a quoted attribute, still passes the check, and both converters join the name or
email again in the converted text. The check can also take 32 seconds and 3 GB on a crafted answer near the cap. Smaller gaps remain in
L1 (a file replaced while held, a file of `{}` read as a clean slate, a cut-short write that makes every later turn unusable) and L3 (a
put-off row still counts a try and a unit of the day's fetches). Open: waiting for the owner's decision.

### Increment E

The owner chose the check of the converted text, with the smaller fixes, and approved the plan change that adds E (the live capture is now F).
Built test first in the worktree, as commit `f48832c` on D:
- the convert stage refuses an output whose title or text holds a value the version's fetcher sends;
- the answer's check makes its forms one at a time and folds only the compatibility forms that hold ASCII: the costly answer that took
  154 seconds now takes under 5;
- the pacing file is opened again when replaced while a turn waits, a missing time reads as now, and the record has a fixed width;
- an unusable or busy pacing file puts the row off with its try given back (`crawlstate.finish(count_try=False)`, 10 minutes);
- a held key that refuses ends the row, not the run.
Verification as written: "Ran 889 tests in 146.009s / OK".

Review of E (the reviewer agent, round 1 of 3): no blocking finding, seven others.
- Applied:
  - F1: a fetcher that sends values but cannot give them now fails the stage closed, and the next run tries again;
  - F2: a fullwidth `_` is read as a space in both folds;
  - F3: the convert fold makes only the compatibility forms that hold an ASCII letter or sign, and so does the answer's check;
    U+FDFA's form holds spaces, which counted before;
  - F4: the index refuses a refused conversion (test);
  - F5: the population.md line on the contact names the original and the refused outputs;
  - F6: an unusable pacing file puts a row off for a day, not 10 minutes;
  - F7: the busy wait is the fetcher's hold, by a test.
- Left:
  - the memory bound is measured on a third of the costly answer, since memory grows with it and tracing is slow;
  - a row put off still uses the day's fetch units;
  - the plan's Assumptions still say every reason of the fetcher is `rejected`, which E changes for the two pacing reasons; that line
    needs the owner's approval to change.
- Each new test was seen to fail on the code of `f48832c`.
- Verification as written, after the fixes: "Ran 892 tests in 127.542s / OK".

Third security look at E (`liquipedia-e`, the security-reviewer agent, round 3 of 3): two Medium, three Low.
- Applied, by the owner's word and the plan change approved on 2026-12-25:
  - Medium 1: both checks also compare each value as words in order, the way the index's tokenizer reads them, so a space, a dot, a
    table cell or an accent in or between its words is found (combining marks dropped, a form with no ASCII letter kept as it is);
  - Medium 2, first part: the convert check fails closed when the values cannot be read (already in the review fixes);
  - Low 3: in the crawl, a conversion refused for a sent value ends the book at once with no failed try and no breaker charge, and one
    whose values cannot be read is left for a later run with no failed try;
  - Low 4: a put-off row gives back the units of the day's fetches its reserve took (`reserve` returns them as `units`);
  - Low 5: a pacing file opened again is read as a request and a parse just now.
- Deferred: Medium 2, second part (a page fetched before a change of the git values is checked against the new values only), in the
  plan's Deferred work.
- One test case of mine was wrong and was changed: "Testa Ownerlyn" holds the name, so the spelling check refuses it, as it should.
- Each new test was seen to fail first, for the expected reason.
- Verification as written, with `test_crawlsteps` added: "Ran 1034 tests in 134.188s / OK", none skipped.
- E amended in the worktree as `fd0288a`. A fourth security look (`liquipedia-e4`), allowed past the cap by the owner, is running.

Fourth security look at E (`liquipedia-e4`, allowed past the cap by the owner): one Medium, three Low. All four applied, by the plan change
approved on 2026-12-25:
- Medium 1: the Python word split differed from the index's tokenizer on about 1,600 characters (marks and signs between words). Both checks
  now ask SQLite's FTS5 tokenizer, in a table in memory with the index's setting, for each value as a phrase; a test holds the setting equal
  to the index's. The canonical title is among the strings the fetch check reads, so a title spelled so is refused and nothing is filed.
- Low 1: a put-off raised after the query was sent is marked as sent; the crawl then counts the try and keeps the day's units.
- Low 2: the turn locks `capture/liquipedia.lock` and reads and writes the times file at its name, so a times file deleted or put in place
  while a turn holds the lock still gets that turn's end.
- Low 3: an answer with more than 100 strings, keys included, is refused before the check.
- Each new test was seen to fail first, for the expected reason; four test-code errors of mine were corrected (the route's revision, the
  capture called directly to see the mark, the lock file opened before it existed, a `%` format).
- Verification as written: "Ran 1040 tests in 136.160s / OK", none skipped. E amended as `7f10213`. A fifth look (`liquipedia-e5`), on
  these fixes only, allowed by the owner, is running.

Fifth security look at E (`liquipedia-e5`, allowed by the owner): one High, one Medium, two Low.
- Applied, on the owner's word of 2026-12-25 (within the approved text of Increment E):
  - High: a hidden character inside a word let the name through as the stored title. The word check now also reads the cleaned and
    folded forms of every string, and the capture checks the title as the store will keep it before anything is filed.
  - Medium (a regression of the fourth look's fix): fullwidth and mathematical letters with a separator between the words. The word check
    now also reads the folded forms, at the fetch and in the convert check.
- Accepted by the owner as residual risks, not fixed:
  - a lock file deleted or replaced while a turn holds it lets a second turn run at once; it needs a writer inside `capture/`, as the
    times file already does;
  - a refusal before any request can be marked as sent when the times file then fails to write; it errs toward charging a fetch unit.
- Each new test was seen to fail first. Verification as written: "Ran 1041 tests in 144.372s / OK", none skipped. E amended as
  `c252074`. A sixth look (`liquipedia-e6`), on these two fixes only, allowed by the owner, is running.

Sixth security look at E (`liquipedia-e6`, the last, allowed by the owner): no Critical or High; one Medium, two Low.
- Accepted by the owner on 2026-12-25 and recorded in the plan's Risks (approved the same day), not fixed:
  - Medium: a combining mark inside a word, or a sign SQLite reads as a letter between the words, hides the contact from all three checks;
    it can be shown to a reader and as the book's title, never found by a search (the convert check reads the very block text the index
    holds). It needs someone who knows the contact and hides it on purpose, who has look-alike letters already;
  - Low: a title or heading of a chosen length that a display cuts to end on the name.
- Applied: Low, the cost. Each distinct form of a string is made and checked once, forms that differ only in case or white space as one.
  On a 4.9 MB answer of distinct words, measured with a scratch script: 11.9 s and 849 MB before, 4.8 s and 610 MB after (maximum resident
  size of the process).
- The specs (`fetchers.md`, `pipeline.md`) now claim only the tested spellings, and say what is accepted.
- Verification as written: "Ran 1041 tests in 135.879s / OK", none skipped. E amended as the last commit of the branch. The rounds ended
  here by the owner's word.

### The copy to main

A to E were copied into main on 2026-12-25, after the running crawl had ended on the owner's stop file, as one commit each through the
commit helper: `88d137f` (A), `e8503a5` (B), `3e6e43c` (C), `aace914` (D) and `7a7149d` (E). Main's `engine/`, `docs/specs/` and
`package/` then equal the worktree branch's last commit. The union of the five increments' test modules, run once in main with
`KB_CONFIG_DIR` set to an empty folder and `KB_WORKBENCH_CHECKOUT` set: "Ran 2054 tests in 186.334s / OK", none skipped. Next: the
owner's `crawl-approve`, then Increment F.

### Increment F, the live capture

Run on 2026-12-25 in main at `1546683`, after the owner's `crawl-approve` (digest `7555af92aceebb06ef336ae87d0fb222`).
- The first `python3 -m kb capture https://liquipedia.net/starcraft2/Walling` printed "refused: refused: the stop file is present",
  with no request sent: the owner's capture honours the crawl's stop file. On the owner's word the stop file was removed and the command
  run once more. It printed `{"status": "filed", "book_id": "01MAQ2BVZTHT5EP4Q3YC60V26J", "version_id": "v1", "fetcher": "liquipedia-api"}`.
- The book: title "Walling", kind `web page`, version labelled `r2708088` (wiki `starcraft2`, page id 2180, revision 2708088), retrieved
  2026-12-25T17:00:51Z, licence `CC-BY-SA 3.0`, attribution `Liquipedia`, `api.json` of 40,184 bytes; fetched by `liquipedia-api 0.0.2`.
- `python3 -m kb process --book 01MAQ2BVZTHT5EP4Q3YC60V26J` printed `scanned`, `converted` and `indexed`, each `done`; the conversion
  used `trafilatura 2.3.1-kb1 + kb-html-std 0.0.2`. `kb search 'walling'` finds the book.
- The count, by a scratch script that reads the git name and email itself and prints only counts (after resolving character references,
  NFKC and case folding): 0 of each in all 13 files of the book (`book.json`, `events.jsonl`, the stage state, the version, `page.html`,
  `api.json` and the outputs of `kb-scan`, `trafilatura` and `kb-html-std`), 0 in every text column of `search.sqlite`, `identity.sqlite`
  and `candidates.sqlite`, and 0 rows for a phrase search of either value in the index.

Completion criterion 8 holds. The plan is complete.
