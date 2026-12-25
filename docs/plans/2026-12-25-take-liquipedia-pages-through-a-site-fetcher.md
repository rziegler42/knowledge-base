# Take Liquipedia pages through a site fetcher

Status: In Progress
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
  reason is `rejected`, never retried. HTTP 403, 406 and 429 from the API become the fetcher's own reason, "Liquipedia refused the request",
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
7. After the owner has approved the crawl, one live `kb capture https://liquipedia.net/starcraft2/Walling` files a book that `kb process`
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

### Increment E — One live capture

**Outcome:** completion criterion 7 holds.
**Dependencies:** D, copied to main, and the owner's `crawl-approve`.
**Affected areas:** this plan's Result.
**Steps:**
1. Run `kb capture https://liquipedia.net/starcraft2/Walling`, then `kb process` for the book it names.
2. Check that the book's files, its events and the two outputs hold neither git value, with a scratch script that reads the values itself
   and prints only a count for each file, so no value enters the conversation or the Result.
3. Record in the Result what each command printed, the counts, the fetcher's name, the revision and the converters used. If it is refused,
   record the fixed reason and stop: no retry in another form.

**Verification:** the commands, recorded as run. No test run: no code changes.
**Evidence:** the one local commit, with the trailer `Plan: 2026-12-25-take-liquipedia-pages-through-a-site-fetcher#E`.

## Verification for the plan as a whole

Each increment's recorded verification stands unless a later increment changed its inputs. After A to D are copied to main, the union of
their test modules is run once in main, with `KB_CONFIG_DIR` set to an empty folder. A security review of A to D is asked of the owner once,
before the copy: they parse untrusted gzip and JSON, run git, and send the owner's contact. E is recorded as run.

## Risks and sensitive actions

- **A request that carries the owner's git name and email** goes to `liquipedia.net` over https for each query and parse, from the owner's
  command, and from the crawl once the owner names the fetcher in the crawl plan.
- **An agent's address, with the owner's identity.** Once the key names the fetcher, an agent's request by address puts a title the agent
  chose into the request, beside the owner's contact. Text an agent was steered into writing could then reach Liquipedia under the owner's
  name, which `fetchers.md` accepts for unnamed requests and is here named. The approval line of the key says so.
- **Decoding gzip, parsing JSON and running git** are new handling of untrusted input and a new subprocess. The bounded decode, the field
  checks, the fixed argument list and their tests are the guard.
- **A page that holds the owner's name** is refused, never filed, so a namesake's page cannot be taken.
- **The echo check has limits.** A contact that a page splits by a zero-width character, or spells in a form the checks do not decode,
  would pass into the book's text.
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

## Deferred work

- A new version of a held Liquipedia page, to take a later revision.
- Other MediaWiki sites with a published API, if a project needs one.
- An entry for Liquipedia in `docs/specs/walled-sites.md`, recording the terms.

## Result

Empty until work starts.
