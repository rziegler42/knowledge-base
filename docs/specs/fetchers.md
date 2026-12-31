# Fetchers

Status: Draft

This is the design for two changes the owner asked for on 2026-12-24. The first is a way to add a fetcher made for one site, or one kind
of site, without adding special cases through the shared code. The second is a way for an agent to ask for a source by its address. It
was written without questions, at the owner's word. Each call the assistant made is marked **[proposed]**. **The owner approved this
design on 2026-12-24**, the calls marked [proposed] included, as the working position.

- **[owner]** The owner said it on 2026-12-24.
- **[proposed]** The assistant's call. The owner has not decided it.
- **[idea]** Exploratory, and not a requirement.
- **[builder]** What is built, as the plan that built it records.

It needs a new decision record, because it reverses part of the accepted decision
`2026-12-17-agents-ask-for-a-specific-work-within-a-bound` (see "What this changes").

## Scope

- **[owner]** **Fetchers.** A fetcher takes a source from one site, or one kind of site, the way that site needs. A new site that needs
  something special gets a new fetcher. It does not get a special case in the web client, the page capture and the crawl.
- **[owner]** **Requests by address.** An agent can ask for a source by its address. What comes back may be a web page, a PDF, a
  Markdown file, a GitHub repository or another kind a fetcher takes.
- **[proposed]** The same set of fetchers serves three callers:
  - the owner's capture command;
  - the crawl's fetch step;
  - agent requests.

  A site is then fetched the same way whoever asks for it.

## Non-goals

- **[proposed]** Getting past a block or a bot check. A fetcher uses only what a site itself publishes for programs, such as an API, an
  export or an archive address. It never presents itself as a browser, solves a challenge, uses a proxy or tries an address the site
  does not publish (the non-goals of `walled-sites.md`).
- **[proposed]** Logging in, or sending cookies or the owner's accounts. A fetcher may use a key or a contact that the owner wrote into a
  file of their own config (see "Owner settings of a fetcher"), and nothing else.
- **[proposed]** Loading a fetcher from outside the engine. Fetchers are code in `engine/kb/`, so adding or changing one is an engine
  change: it is reviewed and committed, and it needs a new crawl approval, as every engine change does. Nothing in a project, a library or
  a config file can add a fetcher.
- **[proposed]** Following the links of a fetched page. A request by address takes that one source. It starts no search, as a request for
  a work starts none.
- **[proposed]** A new converter. A fetcher stores what it fetched as the original files of a book. Turning them into text stays the work
  of the conversion stage (`book.md`, "Conversion and structure"). A fetcher that brings a format with no converter waits for one.
- **[proposed]** The browser capture of the page open in Firefox. It is a separate idea, though it could use a fetcher once one exists.

## What exists today

The engine already has fetchers in all but name. Read at commit `8eef4f2` on 2026-12-24:

- `capture_url` takes a web page, a PDF, plain text or Markdown with one guarded GET.
- `capture_arxiv` takes an arXiv paper from its API and its PDF.
- `capture_repo` takes a GitHub repository root as the archive of its default branch, pinned to a commit, with every redirect hop checked
  against two shapes.
- `capture_file` takes a PDF from the owner's disk. It makes no request, and it is not a fetcher in this design.
- The crawl chooses among the first three with an if-chain in `crawlfetch._Run.one`: a repository root, then an arXiv id, then the page
  capture.
- The owner's commands are `capture-url`, `capture-arxiv` and the repository route of the crawl. Each knows its own route.
- What needs a site's own route is added by hand where it is met. The Liquipedia plan of 2026-12-24 shows how far such a special case
  spreads: one site's rule had to go into the web client, the page capture and the crawl's reasons.

## Behavior

### What a fetcher is

- **[proposed]** A fetcher is one module under `engine/kb/fetchers/`. Each module declares:
  - **a name**, which is stored in the source record of every book it files and shown in the logs;
  - **what it claims**: a pure test of an address, with no request, that says whether the fetcher takes the address and gives back the
    address in the fetcher's own canonical form. A site fetcher claims by host; a type fetcher claims by shape (an arXiv id, a repository
    root, a MediaWiki page);
  - **the hosts it contacts**: every host a request or a redirect hop may reach. The guarded client refuses any other host for that
    fetch;
  - **the hosts it holds exclusively**: hosts that no other fetcher may contact, not even the general web fetcher and not even through a
    redirect. This is how a site's rule that pages must go through its API (Liquipedia's) is written once, in the site's own fetcher;
  - **its limits**: the least gap between its requests, its cap on bytes, the content types it accepts, and its timeouts. They can be
    tighter than the crawl plan's and never looser;
  - **the kinds of book it files** (`book.md`, "Kinds and their profiles") and the identity keys it registers;
  - **what it needs from the owner**, if anything: a key or a contact file (see "Owner settings of a fetcher"). A fetcher that needs one is
    off until the file is there;
  - **its fixed reasons**: the texts of its refusals and failures. No text a server chose reaches a log, an agent or a card's source
    record.
- **[proposed]** A fetcher makes its requests only through `webclient`, under the policy of its caller with its own limits applied on top.
  The rules every fetch already follows still apply: no private network, the owner's blacklist, the public lists, the size caps, the
  deadline, the per-site limits of the crawl and the pacer.
- **[proposed]** A fetcher returns the result of today's captures: `filed`, `duplicate`, `failed` with a fixed reason, or a refusal. The
  callers then do what they do today: register identity, record events and stages, weed, and count towards the breaker or a site.

### Choosing a fetcher

- **[proposed]** The registry is a fixed, ordered list in code, the most specific first. The first fetcher that claims an address takes
  it. **The general web fetcher (today's `capture_url`) is last and claims any http or https address** that no other fetcher claimed and
  that no fetcher holds exclusively.
- **[proposed]** An address on a host that a fetcher holds exclusively, and that the fetcher does not claim, is refused with a fixed
  reason. The same check runs on every redirect hop of every fetch. One site's rule is then kept for every caller in one place.
- **[proposed]** When two fetchers could claim the same address, the registry's order settles it, and a test holds that order. Adding a
  fetcher means placing it in the list and adding a test of what it takes from the fetcher after it.
- **[proposed]** The first fetchers, in order:
  1. `arxiv`: an arXiv id, or an arXiv address of an abstract or a PDF on `arxiv.org`, any host under `.arxiv.org` (a mirror such as
     `de.arxiv.org`) or `xxx.lanl.gov` (today's `capture_arxiv`; the paper is fetched from arXiv's own API and PDF hosts by its id).
     Its claim has no version, as the crawl takes the latest; the owner's `kb capture` captures the version an address names (the plan
     `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`);
  2. `github-repo`: a GitHub repository root (today's `capture_repo`);
  3. site and type fetchers as they are added, such as `mediawiki-api` for Liquipedia's wikis, which holds `liquipedia.net` exclusively;
  4. `web`: a page, a PDF, plain text or Markdown (today's `capture_url`).

### What is built

These were built by the plan `2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers`.

- **[builder]** **The contract and the registry** are in `engine/kb/fetchers/__init__.py`.
  - A `Fetcher` declares the parts of "What a fetcher is", with its fixed reasons as `Reason` entries. The identity keys it registers are
    left to its capture module, as before.
  - It also declares `held_key` (what the crawl looks up before a request), `duplicate_requested`, `prepare` (how the crawl's limits
    and a row apply to it) and `general`.
  - `choose` asks a held host's holder only.
  - `hop_check` refuses, before the caller's own check, a host that another fetcher holds (`HELD`) or that is not in the fetcher's
    `contacts` (`OFF_CONTACTS`, exact hosts). A host is compared in the canonical form of `webaddr.canon_host`. While some fetcher holds
    a host, or the fetcher limits its contacts, a host with none is refused (`UNREADABLE`); with nothing guarded the check reads no host.
    The crawl's own requests that go through no fetcher are checked as the general fetcher's (`web`): discovery's policies and the list
    step's check of the list downloads and the URLhaus request wrap their checks in `hop_check(by_name("web"), ...)`, so a redirect to a
    host a fetcher holds (`liquipedia.net`) is refused with `HELD` before the hop (plan
    `2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval`, Increment E).
  - `apply_limits` keeps the tighter of the caller's limits and the fetcher's, and only the content types the fetcher declares.
- **[builder]** **The first three fetchers** are `fetchers/arxiv.py`, `fetchers/github_repo.py` and `fetchers/web.py`, in that order.
  None holds a host or limits its contacts, and none needs anything from the owner.
- **[builder]** **The crawl** (`crawlfetch._Run.one`) chooses through the registry, with no branch on a fetcher's name.
  - The fetchers' reasons are in `crawlfetch.REASONS`, and the registry's own join them once a fetcher holds a host or limits its
    contacts (`fetchers.listed_reasons`). The agents' helper keeps a copy of that list, which must change with it.
  - Their texts for an agent are in `crawlworks`.
- **[builder]** **The owner's commands.** `capture-url` and `capture-arxiv` (`engine/kb/__main__.py`) call the `web` and `arxiv` fetchers
  by name and keep their routes. The check is asked in `capture_url.capture`, `capture_url.make_redirect_handler` and `capture_arxiv.capture`. They pass `hop_check`, so that an address or a base on a host another fetcher holds is refused before any request, and a
  redirect to such a host fails the fetch.
- **[builder]** **The fetcher's name**, from the plan `2026-12-24-one-owner-command-captures-any-address-through-the-fetchers`, is
  given by `Fetcher.capture` to its module's capture, never to an override. The capture writes it as `fetcher` in the source of a version
  it files. The crawl gives none of its own when no capture was passed, so its web captures are named too. The crawl log's `fetch` line
  of a candidate carries it in the eleventh field, `fetcher`, once a fetcher is chosen. The log takes only a name of lower-case
  letters, digits and hyphens, at most 40 long, starting with a letter or digit (`crawllog.FETCHER_NAME`), and a test holds every
  fetcher's name to it.
- **[builder]** **The owner's `kb capture <address>`** (`engine/kb/capture_any.py`) chooses through the registry and captures under one
  shared-client policy:
  - the generic user agent and the crawl plan's pacing;
  - the content types of the kinds that are on;
  - on every hop, the fetcher's `hop_check` around the crawl's `address_hook`: the stop file, the owner's blacklist and the stored copies
    of the public lists. It reads them with no request, and says so when no copy is stored.

  Its sizes map as the crawl's do. The result carries `fetcher`.
- **[builder]** **The crawl plan key that turns a fetcher on**, from the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`
  (Increment B). A fetcher that declares `named_only` is taken by the crawl, and admitted for an agent's request by address, only while the
  plan's `fetchers` key, in `[fetchers]`, names it (`fetchers.gated`). Until then the crawl ends its row as `rejected` with the fixed reason
  "the crawl plan does not turn this fetcher on", never retried, and the add of a request refuses the address with the same reason, shown to
  the agent as "the address is blocked". A held host of a fetcher that is off stays refused to every other fetcher. The owner's
  `kb capture` takes it whatever the plan says. The key holds only names of fetchers that declare `named_only`, each once; a plan that names
  another is refused when it is read. The approval's summary says which fetchers the key names, and under the line gives each named fetcher's own `crawl_note`: what it sends, and to whom. The reason joins the listed reasons once
  some fetcher declares `named_only`; since Increment D `liquipedia-api` does.
- **[builder]** **The first site fetcher, `liquipedia-api`** (`fetchers/liquipedia.py`), from the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`, sits between
  `github-repo` and `web`. It holds `liquipedia.net` exclusively and contacts only it, waits to be named (`named_only`), and claims
  `https://liquipedia.net/<wiki>/<title>` with a wiki of `[a-z0-9]+` other than `api`, a title of at most 255 bytes with no `.` or `..` segment
  between its slashes (which MediaWiki refuses and an address resolves into another page's), no query and no fragment; every other address of the host
  is refused as held, also on a redirect hop. A title the API gives makes a page address only when that address claims the same title back. It takes a page through two API requests: a query that gives the canonical title, page id and
  latest revision, then the parse of that revision, JSON only, gzip taken, no redirect followed. A page held under the asked or the canonical
  address sends no parse; the asked address joins it as an alias.
  - **The contact, which `liquipedia.net` is the one site sent:** the git `user.name` and `user.email` of the engine's checkout, read with
    git's own variables removed, by the owner's decision of 2026-12-25, which replaces the config file of "Owner settings of a fetcher" for this
    fetcher. Both are secrets: in the client's secret values for that host only, scrubbed from errors, and looked for in every string and kept
    header of an answer with character references, percent escapes, tags (removed, and read as a space) and runs of white space undone, and also
    as the library's own cleaning leaves the text (hidden and control characters dropped, with and without the compatibility forms that hold
    ASCII folded, such as fullwidth letters), each form made and tested in turn, and as words in order, split by the index's own FTS5
    tokenizer in a table in memory (each value asked for as a phrase) over each distinct form as given, cleaned and folded, so a space, a
    dot or a table cell between the words, an accent, a hidden character, a fullwidth or mathematical letter, and the marks and signs the
    tests name hide none; the canonical title, which becomes the book's title, is one of the strings checked, and so is that title as the store
    will keep it, before anything is filed. **Not every spelling is caught** (accepted by the owner, plan
    `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`, Risks): a page made by someone who knows the contact can still show it to a
    reader, and as the book's title, with a combining mark inside a word, a sign SQLite reads as a letter between the words, a look-alike
    letter of another alphabet, or a title or heading of a length a display cuts to end on it. A search of the index never finds it (the
    convert check reads the very block text the index holds), and an echo of the User-Agent as sent is caught. An answer that holds
    one is refused, and so is one with more strings than the two answers need (100, keys included), before any form of it is made, and one with a
    repeated key or a constant such as `NaN`, so that what is checked is all of what is filed. That check cannot know what a converter drops
    (the content of a `<style>` or a hidden element, say), so a split it misses can be joined again by a converter: the convert stage then
    refuses the conversion ("Safety of captured content" in `pipeline.md`), and the page stays in the book's original and in the outputs
    under `derived/` on the owner's disk only.
    Without both, `prepare` refuses every address with a fixed reason and no request is made. Its `log_secrets` names them to the crawl log
    before its first request, and its `crawl_note` tells the owner in the approval's summary what is sent.
  - **The pacing of the terms,** one request per 2 seconds and one parse per 30, is kept across processes in `capture/liquipedia.json` in the
    index root (with the crawl plan's `min_gap_s` instead of 2 seconds when it is larger, up to 30 seconds; the plan's `jitter` is not applied), under an exclusive lock on `capture/liquipedia.lock` beside it, which nothing replaces and no reason names, held from the read of the last times through the wait and the request until its end time is written to the file then at the name;
    the wait is at most 30 seconds, each request at most 30, and the lock is waited for at most 150 seconds. A file that is new, emptied or
    deleted, or a record with a time missing, is read as a request and a parse that ended just now; the record is written padded to a fixed
    width over the old one before the file is cut, so a failed write or a stop before the cut leaves a whole record; a file replaced or
    deleted while a turn waits for its lock (the lock file) is opened again, and the record is then read as a request and a parse just now,
    never believed; a times file deleted or put in place while a turn holds the lock still gets that turn's end time;
    each process also keeps its own last times as a floor; and a `capture` folder
    that is a link is refused. A record of zeros written by something else is still read as given: whatever can write the index root can
    change the times. A lock held too long, or a file that is not usable, puts the row off for a later try (the crawl's `stopped` outcome,
    charging no breaker and giving back the try and the units of the day's fetches it took, unless the query was already sent: then the
    try counts and the units are kept), and for the next 10 minutes after a lock held too long that process tries the lock once
    without waiting. After the site answers 403, 406 or 429 nothing more is asked of it in that process.
  - **Every refusal is a fixed reason** of the fetcher's, or the caller's own check of the address passed on; a refusal of an answer by the
    client becomes "could not be read", so no text a server chose reaches a log or an agent.
- **[builder]** `Fetcher.log_secrets()` gives the values a fetcher sends that the crawl names to its log as secrets before the request (none by default).
- **[builder]** **Not built yet:**
  - the reading of a fetcher's `needs`;
  - a check of held hosts by IP address.

### The callers

- **[proposed]** **The owner** runs `kb capture <address>`. It goes through the registry and prints the fetcher it chose with the result.
  `capture-url` and `capture-arxiv` stay, as names for the `web` and `arxiv` fetchers, so nothing the owner or another project runs
  breaks.
- **[proposed]** **The crawl** asks the registry for each queued address in place of the if-chain in `crawlfetch._Run.one`. The checks
  around it stay as they are: the address already held, a PDF-only row, the plan's PDF, text and repository limits. A fetcher the plan has
  not turned on is skipped like an off source. **A new fetcher is off in the crawl until the crawl plan turns it on**, so the owner's
  approval decides when the unattended crawl starts using it.
- **[builder]** **An agent** asks with `crawl-work add --address <address> --reason ... --project ...` (see "Requests by address").

### Requests by address

- **[owner]** An agent may ask for a source by its address.
- **[builder]** A request by address is a fourth kind of request beside `arxiv`, `doi` and `title` (the plan
  `2026-12-24-let-an-agent-ask-for-a-source-by-its-address`). It is kept in the same store (`crawl/agent-works.sqlite`), under the same
  bounds (`requests_open`, `requests_per_day`, and one of `request_lookups_per_day` for each that is not already held, as an arXiv id's), the same rule
  that only the owner removes a request, the same news to the project (`request-news`) and the same fixed list of end reasons.
- **[builder]** **When it is added** (`crawl-topics.md`, "Requests for a work", says it in full), with no request and no name looked up:
  - The address is put in the canonical form (`webaddr.canon_address`): http or https, no user name or password, at most 1,000 characters
    once canonical (1,000 is the assistant's call, of the order of the agent topic text limit).
  - It is checked against the owner's blacklist, the stored public lists and the kept URLhaus URLs. A host that is an IP address that is
    not public, any IPv6 address, or a name that is never public, is refused, and so is an address no fetcher takes under the approved
    plan's sizes. So is a variant of an address the owner removed (its loose form, `crawl-topics.md`).
  - Then an address that the `arxiv` fetcher claims is stored as an `arxiv` request, and a `doi.org` address as a `doi` request. The work
    is then named by what it is, and the existing route serves it. A GitHub root written with `http`, `www.`, a query, escapes or `//` is
    stored as the `https` root the repository fetcher claims, and the blacklist and the lists are asked about that root as well.
- **[builder]** **When it is served:** the crawl's request step searches the library and the queue for the address (a GitHub repository
  root in lower case). A held book ends the request with that book, as for a work, even a page a crawl or an owner command filed at a
  repository root, and a row the queue holds there, of any source, is linked to it. Otherwise the address is queued with the source `request` and linked. The fetch step takes the row ahead of the crawl's
  own work, counted in `fetch_request`, through the registry, with the per-site limits, the batch and `filed_total` of the plan. It is not
  limited to PDFs, as a request for a work is: an address names the very source wanted, so the page, the text or the repository is the
  source. The address is checked again on every hop, by the crawl's policy, and one that resolves to a private network is refused there.
- **[owner]** On 2026-12-25 the owner decided that the crawl may fetch into a book of the owner's that holds no filed file, when a request
  asks for it.
- **[builder]** **A book with no file in it** (the plan `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`). An owner's capture
  that fails leaves an active book that holds no filed file: none of its versions has a `fetched` stage `done` or `skipped`, or an
  `original` payload folder. Such a book answers no request, whatever it asks by: the request step looks past it, as if no book were there.
  A row linked to a request whose book holds no file ends the request as "the fetch failed", never with that book. A row the fetch
  rejected as `already held` on such a book is queued again for a request by address at that address, or for a request for an arXiv
  paper (by id, or by a DOI of arXiv's) when it is the paper's `arxiv:` row; any other row on it, such as an OpenAlex copy of a DOI or a
  title request, is passed over. The crawl's own weeded failed captures are not such books, and say what they said before.
- **[builder]** **The take-over.** The fetch of those two kinds of row, and of no other, takes over an owner's book at the row's address or
  at the fetcher's held key when the book is active, holds no filed file, has no `crawl_found`, and its current fetch is `failed` (one
  still `pending` may be the owner's capture running, and a book with no version is left alone). The other checks of the step run as
  for any row; just before the capture the book is checked again, then `crawl_took_empty` is written and the book is marked
  `auto_filed`, and the capture fills it as it fills the crawl's own unfinished books. When the address and the held key name two different
  books and one of them is the owner's, nothing is taken and the row is refused as `already held`; when both are the crawl's, nothing is
  taken and the row is captured as the crawl's own. If the capture does not end with that book filed for the row (it fails,
  is refused, answers a duplicate, or names another book), only the mark is given back (`crawl_gave_back`, then `auto_filed` false), and the
  book is not weeded; its state, stages and identity entries stay as the capture left them, so a duplicate answer can leave it a
  `duplicate` whose address now names the crawl's book. A death that leaves a book taken, in any state, is given back by the next fetch
  step's sweep and never weeded, even when the death fell between the two writes of a give-back; only one that is active and whose file
  was filed before the death is left for the retry to adopt.
- **[builder]** **The owner's removal holds when it is served** (the plan
  `2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address`): an open request by address whose loose form
  (`crawl-topics.md`) is that of a removed request's address is ended as "held for the owner", whether or not a row is linked to it yet,
  and a queued row made for it that no other open request links is ended as a removed request's row is. It is the request step's first
  pass, before any lookup, and the fetch step counts such a request as removed too, so a row made for it is not taken even when the
  owner removed the other request after the request step. A row the crawl holds for its own work at that address is the crawl's, and
  is fetched as the crawl's.
- **[builder]** **A private name tells nothing:** a request by address whose host resolves to an address that is not fetched, and one
  whose host does not exist, are both an **ending answer**, and follow the same steps with the same stored reasons (the plan
  `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment C). An ending answer is definite only when a **control
  lookup** of a known public name (`arxiv.org`), made at most once a fetch batch and only when a request by address meets a lookup
  failure, succeeds: the first such answer gives its try back, and the second in a row rejects the row, and the next request step ends
  the request as "the fetch failed". Any other result between them starts the count again. While the control fails, any lookup failure
  of a request by address (an ending answer, a resolver that fails, a lookup that times out) is an outage: its try is given back and
  nothing counts toward an ending, so a resolver outage that is under way when a fetch step makes its control lookup ends no request,
  however long it lasts (the control is made once a step, so an outage that begins after it within the same step is not seen until the
  next). The stored reasons of a row of the crawl's own are those of before: a name that does not exist is stored as one that could
  not be resolved, and a lookup that timed out as a timeout, since the agents' helper lists only the reasons it knows. A resolver that fails, or a lookup that does not
  answer in time, while the control succeeds is a failed try that counts, and the row ends when its tries reach `retries`; a timeout of
  the connection or of the answer always counts. A request whose host is on the owner's blacklist or a public list, or a host a fetcher holds, still ends as "the address is
  blocked".
- **[builder]** **A repository root is never taken as a page for a request.** A redirect hop of a page fetch to a GitHub root (on
  `github.com` or `www.github.com`, by `http` or `https`, with or without a query, its path read as it is compared: each escape of a
  character kept safe in a path decoded, dot segments removed, then each run of `/` made one, so `/o/r/%2E` and `//o/r` are the root
  `/o/r`) is refused, and the request ends as "the fetch failed".
  When a run has repositories off (`crawlfetch.repo_limit`),
  a row linked to a request by address at a root fails with a reason of its own and is tried again on a later run, under the queue's
  retries (`retries` of the plan), while the request waits. Each try is counted as a request fetch, and after the last the request ends as
  "the fetch failed".
- **[builder]** **A refusal ends it.** A site's refusal is tried again under the queue's retries, as for any row, and once the row is
  refused for good the request ends as "the site refused": no other copy of a work is waited for. If the search for other copies moves
  the link of a row the request shares with a work to another copy, that copy is taken as a copy of a work is (a PDF only), not as the
  address asked for.
- **[builder]** **Keeping it:** as a requested work is kept. Every check stays (the scan, the size limits, a failed conversion, too little
  text, a login, error or bot-check page, an empty card), but the judgement of nearness to a shelf or a topic does not apply.
- **[builder]** A failed request by address is not counted by the circuit breaker, and a refusal is charged to its site, as for a work.
- **[builder]** An address the crawl rejected earlier, also for its nearness, ends the request as "rejected earlier", as for a work.

### Owner settings of a fetcher

- **[proposed]** A fetcher that a site requires to carry a key or a contact reads it from a file of the owner's own config, with the key
  file rules of the engine (a regular file, not a link, mode 600, owned by the owner, one printable line). Only the owner writes it. The
  value is a secret: it is never logged, stored in a book, shown to an agent or put in a test, and an answer that echoes it is refused.
- **[proposed]** **Sending the owner's contact to a site is an exception** to `population.md`, which says that nothing may send the owner's
  name, email or address to any outside service. Each fetcher that needs it is the owner's decision, made in that fetcher's plan, and the
  spec names each site that has it.

## What this changes

- **[proposed]** In the decision `2026-12-17-agents-ask-for-a-specific-work-within-a-bound`, point 1 says an agent "never gives an
  address". The alternative it rejected, an agent giving the address of the work, was rejected because "it lets text an agent writes, or
  was steered into writing, choose what the crawler connects to". A new decision record supersedes that point. It keeps the bounds and
  the rest of the 2026-12-17 decision. The new record has to state these consequences honestly:
  - **An agent, or text that steered one, chooses what the crawler connects to**, up to `requests_per_day` a day. The blacklist, the
    public lists, the private-network refusal and the size caps limit what it can reach; nothing limits it to sites the owner knows.
  - **An address can carry data out.** An agent steered by a page could put words from a private project into the path or query of an
    address it asks for, and the site would see them. The 1,000-character limit and the daily bound limit this; they do not prevent it.
  - **The library takes what the agent asked for**, of use to no one else or written to steer whoever reads it, as it already does for a
    requested work. It enters scanned and marked as untrusted text.
- **[owner]** The owner accepted the decision `2026-12-24-agents-may-ask-for-a-source-by-its-address` on 2026-12-24. `crawl-topics.md`,
  "Requests for a work", says so. `population.md` says how requests are served once requests by address are built.
- **[proposed]** The Liquipedia plan of 2026-12-24 (`2026-12-24-capture-liquipedia-pages-through-its-api`) is closed unbuilt. Its API
  work becomes the first site fetcher, and the findings of its two reviews (the contact as a secret, the echo check, gzip, pacing) carry
  over to that fetcher's plan.

## Order of the work

**[proposed]** The work falls into four plans, each useful by itself. The first two change no behavior that anyone sees.

1. **The contract and the registry.** Wrap `capture_arxiv`, `capture_repo` and `capture_url` as the first three fetchers, add the
   exclusive-host check on every hop, and make the crawl's fetch step choose through the registry. The tests of today's routes must pass
   unchanged.
2. **The owner's `kb capture <address>`.**
3. **Requests by address,** after the owner accepts the new decision.
4. **The first site fetcher, for Liquipedia's wikis through their API.** It holds `liquipedia.net` exclusively. It needs the owner's
   decision on sending a contact, and the contact file.

These belong to the roadmap `library-growth`, whose purpose covers "which sources the crawl and the loading of files take" and "who points
the crawl, and how". **[owner]** The owner added them on 2026-12-24 as `library-growth#fetcher-registry`,
`#capture-by-address`, `#requests-by-address` and `#site-fetcher-liquipedia`.

## Acceptance criteria

- Every route the engine takes today goes through the registry, and the existing tests of `capture_url`, `capture_arxiv`, `capture_repo`
  and `crawlfetch` pass unchanged.
- A test holds the order of the registry and what each fetcher claims.
- An address, or a redirect hop, on a host that a fetcher holds exclusively is refused for every other fetcher. Tests cover the owner's
  command, the crawl and a request.
- A new fetcher can be added by writing one module and one line in the registry, with no change to `webclient`, `capture_url` or
  `crawlfetch`. The first site fetcher shows it.
- An agent's request by address for a page, a PDF, a Markdown file and a GitHub repository each ends as an available book, in a trial like
  the 2026-12-17 one.
- No log, book, card or agent reply holds a key or a contact of the owner's, or a text a server chose.

## Open questions

- **[idea]** Whether the general MediaWiki fetcher can serve other wikis that publish an API, and whether `walled-sites.md` should say,
  for each walled site, whether a fetcher could take it by what it publishes.

## Governing decisions and references

- Decisions: `docs/decisions/2026-12-17-agents-ask-for-a-specific-work-within-a-bound.md` (to be superseded in part);
  `docs/decisions/2026-12-04-agents-add-crawl-topics-within-a-bound.md`.
- Specs: `population.md`, `crawl-topics.md`, `book.md`, `walled-sites.md`.
- References: Liquipedia API terms of use, `https://liquipedia.net/api-terms-of-use`, retrieved 2026-12-24, sha256
  `43c9cb23b3bded951af1f5610333ba8ee138217cb71c31d7075de7f830a1d8b4`.
