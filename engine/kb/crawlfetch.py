"""The policy of a fetch of the unattended crawl (`docs/specs/population.md`, "Pacing, the type gate and the shared client"; the plan `2026-11-16-run-the-steps-of-the-unattended-crawl`, Increment F).

`build(plan, matcher, suffixes, index_root, ...)` makes the **one** `webclient.Policy` under which every candidate is fetched, and the limits that go with it (`FetchPolicy`). `classify(error)` says what a failed
fetch was, in a fixed text that holds nothing the server said. The capture of a page (`capture_url.capture`, with `policy=`, `types=` and `auto_filed=True`) is made by a later step with the value `build` gives.

Which of the spec's rules the policy has already, and which this module gives it:

- Already in the shared client (`webclient`, built and tested in the plan before this one), and only used here: the public-address check at connect (a private, loopback, link-local or metadata address is refused
  at the first hop and at every redirect hop, and the address that was checked is the one dialled), ports 80 and 443 only, no credential in an address, no encoded response, a bound on size and time, a response with
  no `Content-Type` or one that disagrees with a sniff of its first bytes refused, one request at a time to a registrable domain and to an address, and an irregular gap.
- Given here: the plan's user agent (`browser`: a common browser's string, or `generic`: the client's honest one), the plan's `min_gap_s` and `jitter` (and `min_gap_arxiv_s` for arXiv, with the same `jitter`: `Policy.site_gaps`), the plan's `fetch_timeout_s` as the whole time of one
  hop, the page types (`text/html`, `application/xhtml+xml`), with the text types (`capture_url.TEXT_TYPES`) when the plan's `text_max_kb` is above 0 and `application/pdf` when a PDF limit is given, at most 5 redirects, the stored Public Suffix List (a run says loudly when it has none), and the **address hook** of the `lists` step
  (`crawllists.address_hook`) at every hop: the stop file first, then the matcher (the owner's blacklist, the public lists, the URL lists, the pinned hosts and the allow file, under the separate rules of
  `weblists`). The stop file between the hops of one fetch is the hook. (The plan of 2026-12-07 on text, Markdown and repositories changed `webclient._sniff` for their types.)
- Said in `classify`: a block by the policy (`blocked`), the stop file (`stopped`), a refusal by a site (HTTP 401, 403, 429 or 451: `refused`, which a caller counts for the circuit breaker and does not count
  as a failure), a candidate to reject for what it is (a PDF: `pdf not safe to convert`, a page or a text over its size limit, a body that is not a web page, a text that is not readable text: `not text`; all `rejected`, never tried again) and a failure (`failed`).
  An abuse signal in a body, and the `Retry-After` and rate-limit headers, are not read here: only the status says (a recorded narrowing of the plan's "an abuse signal"). The tests of the text are of the start
  of the client's fixed messages, never of a part a server can fill (a content type, an encoding), so that a server cannot choose its own class.

The **`fetch` step** (`make_step`, `step`; Increment G) takes candidates from the queue and captures each as a book, within every bound. For one candidate, in this order: the stop file and the disk floors (looked at
before a row is taken, so a refusal reserves no unit and leaves no row `fetching`), `crawlstate.reserve` (a row and its units of the ceilings, in one transaction), the address (a PDF by its source or its name is rejected
with no request), the capture (`capture_url.capture` under the policy, `auto_filed`), the `crawl_found` event of the book, and last the row (`kept`, `rejected`, or a failed try). A death between two of these is finished
by the next run from what is written: a book filed with no `crawl_found` (an orphan) is adopted when its address is captured again (it is `held` then, so nothing is fetched twice), and a book that has its event for
this candidate finishes the row. A failed capture leaves no active book: capture makes a book before it knows the fetch worked, and the step sets it `weeded` with a `capture_failed` event, **not** a `crawl_rejected` one
and not a `crawl_found` one, because a retry of the same address reuses that book (the identity index has no removal) and a terminal event would end the retry, and because dead addresses must not use the ceiling on books
filed. A retry that succeeds makes the book `active` again and gives it its `crawl_found`. **A book of the owner's is never fetched
into**, with one exception (plan `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`): a row that may take a book over (`takers`:
a row of a request by address at its address, or the `arxiv:` row of a request for an arXiv paper) takes over an owner's book that
holds no filed file and whose fetch failed (`takeable`), at the row's address or at the fetcher's held key, just before the capture:
`crawl_took_empty`, then `Store.take_empty`. The capture then fills it as it resumes the crawl's own unfinished books. If the capture does
not end with that book filed and adopted, it is given back (`crawl_gave_back`, then `Store.give_back`) and not weeded; the next `_sweep`
gives back one that a death left taken, in any state, unless it is active and its file was filed (the retry adopts it), and never weeds it. The step reads no link of a page (the spec leaves that out of the first version). It looks at the stop file before each row, the
disk floors, the ceilings and the batch; a ceiling or a floor ends the step, not the run. Each fetch that made a request is given to the breaker (`crawlguard.record_fetch`): a page filed or a duplicate is a success, a failed
fetch is a failure, and a block, a stop, a rejection, a PDF refused without a request and a refusal of a site are none (a refusal counts for its site: `domain_refusals`). A trip is `ctx.trip`, then the run ends.

The module itself makes no request, reads no file and no environment variable; the capture (the shared client) and the library do."""
import copy
import math
import os
import re
from collections import namedtuple
from urllib.parse import urlsplit

from . import (KbError, agenttopics, agentworks, capture_arxiv, capture_repo, capture_url, convert_run, crawlbooks, crawlguard, crawllists, crawlplan, crawlrun, crawlstate, crawltitles, crawltopics,
               identity, srcopenalex, stages, webaddr, webclient)
from . import store as library_store
from . import fetchers
from .fetchers import github_repo, liquipedia
from .fetchers.arxiv import MAX_ARXIV_ID, arxiv_id as _arxiv_id   # where they are kept now; the old names stay for their readers (`crawlrefetch`)

# a common browser's string; the plan's `user_agent = browser` sends it. It names no project, tool or contact (the owner chose a browser's, as `shelf.md` agreed).
BROWSER_AGENT = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15"
PAGE_MAX_BYTES = capture_url.MAX_BYTES               # the plan has no key for the size of a page; this is the capture's own limit
SITE_REFUSALS = (401, 403, 429, 451)
PDF_REASON = fetchers.PDF_OFF                         # "pdf not safe to convert"
NOT_A_PDF = "not a PDF"
NO_PAPER = "no such paper at arXiv"                     # arXiv answered that it has no paper of the id (`capture_arxiv.parse_atom`): final, as no later try will find one
NOT_TEXT = "not text"                                  # a response of a text type that is not readable text (`capture_url.is_text`)
PDFS_OFF = "PDF files are off for this run: the memory of a tool cannot be read here, so a limit of memory could not be enforced"
REPOS_OFF = "repositories are off for this run: the memory of a tool cannot be read here, so their addresses are fetched as pages"
REPO_HOP = "a request by address does not follow a redirect to a repository"      # (classified as NOT_ALLOWED: its words name no owner, list or unusable address)
REQUEST_REPOS_OFF = "repositories are off for this run: a repository asked for by its address waits for a later try"
NO_COMMIT, NOT_ARCHIVE = github_repo.NO_COMMIT, github_repo.NOT_ARCHIVE      # the reasons of the fetcher `github-repo` (`capture_repo.NOT_PINNED`, `capture_repo.NOT_ARCHIVE`)
RESOLVE = "the host name could not be resolved"                       # the causes of a failed fetch that `classify` names: each from the fixed start of the client's message, never from the host or the text a server put in it
CONNECT = "the connection was refused or did not answer"
CERTIFICATE = "the server's certificate was not accepted"
BROKEN = "the connection broke while the page was read"
BAD_RESPONSE = "the server sent a response that could not be used"
ENDING_ANSWER = "the host name gave no address that is fetched"         # stored for the first ending answer of a request by address; not in `REASONS`, which the helper copies (plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment C)
TIMED_OUT = "timed out"                                                  # the fixed reasons that `classify` gives besides the causes above, one name each so that `REASONS` is built from the same names
FETCH_FAILED = "the fetch failed"
REDIRECT_REFUSED = "a redirect was refused"
ADDRESS_CHECK = "the address check failed"
NOT_A_PAGE = "not a web page"
TOO_LARGE = "over the size limit"
OWNER_BLOCK = "blocked by the owner's blacklist"
LIST_BLOCK = "blocked by a public list"
UNUSABLE = "the address is not usable"
NOT_ALLOWED = "the address is not allowed"
MIB = 1024 * 1024

Outcome = namedtuple("Outcome", "kind reason retry ending lookup", defaults=(False, False))     # marks of a failed name lookup, never stored (`classify`)


class FetchPolicy:
    """What a fetch is made under: `policy` (a `webclient.Policy`), `max_bytes`, `timeout` (one network operation) and `total_timeout` (one hop). Plain attributes."""

    def __init__(self, policy, max_bytes, timeout, total_timeout, pdf_bytes=None, text_bytes=None, repo_bytes=None):
        self.policy, self.max_bytes, self.timeout, self.total_timeout = policy, max_bytes, timeout, total_timeout
        self.repo_bytes = repo_bytes                          # the largest archive of a repository, in bytes, the cap of its own request; None takes none (a repository's address is then a page's)
        self.pdf_bytes = pdf_bytes                            # the largest PDF this fetch takes, in bytes; None takes none (`max_bytes` is then the page cap)
        self.text_bytes = text_bytes                          # the largest plain text or Markdown file, in bytes (never above the page cap); None takes none


def pdf_limit(ctx, reader=None):
    """The largest PDF, in bytes, that this run takes, or None: the plan's `pdf_max_mb` when it is above 0 **and the memory of a tool can be read here** (the sandbox would not run a tool that has a limit of
    memory otherwise, so a PDF could not be converted safely); where it cannot, PDFs are off for the run and one line of the log says so. Decided once for a context (`ctx.pdf_bytes`); with `pdf_max_mb` at 0 the memory
    is not looked at and nothing is logged. `reader` is `convert_run.read_group_rss` unless a test gives another."""
    if hasattr(ctx, "pdf_bytes"):
        return ctx.pdf_bytes
    mb = ctx.plan.get("pdf_max_mb", 0)
    ctx.pdf_bytes = None
    if type(mb) is not int or mb <= 0:
        return None
    if not _tool_memory(ctx, reader):
        ctx.log.write("fetch", "skipped", reason=PDFS_OFF, now=ctx.clock())
        return None
    ctx.pdf_bytes = mb * MIB
    return ctx.pdf_bytes


def repo_limit(ctx, reader=None):
    """The largest archive of a repository, in bytes, that this run takes, or None: the plan's `repo_max_mb` when it is above 0 and the memory of a tool can be read here (the archive is scanned and converted under a
    limit of memory, as a PDF is); where it cannot, repositories are off for the run, their addresses are fetched as pages, and one line of the log says so. Decided once for a context (`ctx.repo_bytes`), with the
    memory read once for the PDFs and the repositories."""
    if hasattr(ctx, "repo_bytes"):
        return ctx.repo_bytes
    mb = ctx.plan.get("repo_max_mb", 0)
    ctx.repo_bytes = None
    if type(mb) is not int or mb <= 0:
        return None
    if not _tool_memory(ctx, reader):
        ctx.log.write("fetch", "skipped", reason=REPOS_OFF, now=ctx.clock())
        return None
    ctx.repo_bytes = mb * MIB
    return ctx.repo_bytes


def _tool_memory(ctx, reader):
    """Whether the memory of a tool's process group can be read here, read once for a context (`ctx.tool_memory`)."""
    if not hasattr(ctx, "tool_memory"):
        try:
            (reader or convert_run.read_group_rss)(os.getpgrp())
            ctx.tool_memory = True
        except Exception:
            ctx.tool_memory = False
    return ctx.tool_memory


def _refuse(message):
    return KbError(f"the policy of a fetch: {message}")


def _number(plan, key):
    value = plan.get(key)
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise _refuse(f"{key} is a number of seconds, not below zero")
    return value


def build(plan, matcher, suffixes, index_root, *, pacer=None, log=None, warn=None, now=None, pdf_bytes=None, repo_bytes=None):
    """The `FetchPolicy` for the approved `plan` (a dictionary of the crawl plan's keys), the `matcher` and the Public Suffix List (a set of rules; none is said loudly: `warn(text)` is called and `log` gets a
    `list_update` line `failed`, and the policy then finds a registrable domain by the last two labels). `pacer` replaces the shared one (tests). **`pdf_bytes`**, a whole number of bytes (see `pdf_limit`), makes the policy take
    `application/pdf` as well and raises the cap of a request to the larger of the page cap and `pdf_bytes`; with none, a PDF is not taken. **`repo_bytes`** (see `repo_limit`) is the cap of a repository's archive, which
    has its own request and types (`capture_repo`): the shared policy never takes an archive type."""
    if pdf_bytes is not None and (type(pdf_bytes) is not int or pdf_bytes < 1):
        raise _refuse("a PDF limit is a whole number of bytes, at least 1")
    if repo_bytes is not None and (type(repo_bytes) is not int or repo_bytes < 1):
        raise _refuse("a repository limit is a whole number of bytes, at least 1")
    if matcher is None:
        raise _refuse("it needs the matcher of the lists step")
    agent = {"browser": BROWSER_AGENT, "generic": webclient.GENERIC_USER_AGENT}.get(plan.get("user_agent")) if isinstance(plan.get("user_agent"), str) else None
    if agent is None:
        raise _refuse("user_agent is browser or generic")
    gap, jitter = _number(plan, "min_gap_s"), _number(plan, "jitter")
    arxiv_gap = _number(plan, "min_gap_arxiv_s") if "min_gap_arxiv_s" in plan else gap     # a plan made by hand without the key paces arXiv as every site
    total = plan.get("fetch_timeout_s")
    if type(total) is not int or total < 1:
        raise _refuse("fetch_timeout_s is a whole number of seconds, at least 1")
    if not suffixes:
        text = "the Public Suffix List is not in use: the registrable domain of a site is taken as its last two labels, so the pacing and the per-domain limits are less exact"
        if warn is not None:
            warn(text)
        if log is not None:
            log.write("list_update", "failed", reason=log.safe(text), now=now)
        suffixes = None
    policy = webclient.Policy(user_agent=agent, gap=gap, jitter=jitter, max_redirects=capture_url.MAX_REDIRECTS, follow_redirects=True, types=capture_url.PAGE_TYPES,
                              check=crawllists.address_hook(index_root, matcher), allow_private=False, suffixes=suffixes, pacer=pacer,
                              site_gaps={"arxiv.org": (arxiv_gap, jitter)},                 # arXiv's API host and its PDF host are one site (`arxiv.org`) to the pacer
                              host_gaps=webclient.arxiv_host_gaps(arxiv_gap, jitter))       # and its three hosts are, by name, whatever the suffix list says
    text_kb = plan.get("text_max_kb", 0)
    highest = crawlplan.PLAN["text_max_kb"][4]
    if type(text_kb) is not int or not 0 <= text_kb <= highest:
        raise _refuse(f"text_max_kb is a whole number of kilobytes, from 0 to {highest}")
    text_bytes = min(text_kb * 1024, PAGE_MAX_BYTES) or None             # never above the cap of a page's request (the plan's bound keeps it under; this holds when the cap is lowered)
    if text_bytes:
        policy.types = policy.types + capture_url.TEXT_TYPES
        policy.type_caps = {t: text_bytes for t in capture_url.TEXT_TYPES}   # a text is refused at its own cap by the client, on its declared length or once decoded
    if pdf_bytes:
        policy.types = policy.types + ("application/pdf",)
    return FetchPolicy(policy, max(PAGE_MAX_BYTES, pdf_bytes) if pdf_bytes else PAGE_MAX_BYTES, min(capture_url.TIMEOUT, total), total, pdf_bytes, text_bytes, repo_bytes)


DEFERRED = {"the site is stopped for the day": "the site it leads to is stopped for the day", "the site is at its limit for the day": "the site it leads to is at its limit for the day"}


def _blocked(text):
    for said, reason in DEFERRED.items():
        if text == "refused: " + said:
            return Outcome("deferred", reason, True)
    if "the stop file" in text:
        return Outcome("stopped", STOPPED, True)
    if "owner" in text:
        return Outcome("blocked", OWNER_BLOCK, False)
    if "list:" in text:
        return Outcome("blocked", LIST_BLOCK, False)
    if "unusable" in text:
        return Outcome("blocked", UNUSABLE, False)
    return Outcome("blocked", NOT_ALLOWED, False)


def classify(error):
    """What a failed fetch was: `Outcome(kind, reason, retry)`. `kind` is `blocked`, `stopped`, `deferred` (a redirect led to a site that is stopped or at its limit for the day: a try for later, not a failure), `refused`, `rejected` or `failed`; `reason` is a fixed text; `retry` says whether the same candidate may be tried
    again (a failure and a stop, yes; the others, no). An error that is not a fetch error is raised again."""
    if not isinstance(error, capture_url.FetchError):
        raise error
    text = str(error)
    if isinstance(error, webclient.PrivateAnswer):
        return Outcome("blocked", NOT_ALLOWED, False, ending=True, lookup=True)       # a refusal as before; for a request by address an ending answer (`_Run.lookup_failed`)
    if isinstance(error, webclient.Refused):
        for said in fetchers.reasons():                        # the fixed refusals of the fetchers and of the registry (a hop off a repository's shapes, a held host), before `_blocked` reads substrings
            if text in ("refused: " + said.text, said.text):
                return Outcome(said.kind, said.reason, False)
        # every test below is of the start of one of the client's own fixed messages, or the whole of it: a text a server can put into a message (a content type, an encoding) is never searched
        if text.startswith("refused: "):
            return _blocked(text)
        if text == "the response says it is a PDF but does not start like one":
            return Outcome("rejected", NOT_A_PDF, False)
        if text == "not an expected type: its content type is application/pdf":
            return Outcome("rejected", PDF_REASON, False)
        if any(text.startswith(f"the response says it is {t} but ") for t in capture_url.TEXT_TYPES):    # the type is one the policy took, so a fixed text
            return Outcome("rejected", NOT_TEXT, False)
        if text.startswith("not an expected type: ") or text == "the response has no Content-Type" or text.startswith("the response says it is "):
            return Outcome("rejected", NOT_A_PAGE, False)
        if text.startswith("too many redirects") or text == "a redirect with no usable Location was refused":
            return Outcome("failed", REDIRECT_REFUSED, True)
        if text == "the address check failed, so the request was not made":
            return Outcome("failed", ADDRESS_CHECK, True)
        return Outcome("blocked", NOT_ALLOWED, False)
    if text.startswith("HTTP "):
        digits = text[5:]
        if digits.isdigit() and len(digits) == 3:
            status = int(digits)
            if status in SITE_REFUSALS:
                return Outcome("refused", f"the site refused (HTTP {status})", False)
            return Outcome("failed", f"HTTP {status}", True)
    if text == "paper not found at arXiv (the metadata answer has no entry)":
        return Outcome("rejected", NO_PAPER, False)
    if text == "the response says it is a PDF but does not begin with %PDF-":
        return Outcome("rejected", NOT_A_PDF, False)
    if text.startswith("the response is larger than ") or text.startswith("the page is larger than ") or text.startswith("the text is larger than "):
        return Outcome("rejected", TOO_LARGE, False)
    if text == capture_url.NOT_TEXT:
        return Outcome("rejected", NOT_TEXT, False)
    if text == capture_url.TEXT_AS_PAGE:
        return Outcome("rejected", NOT_A_PAGE, False)
    if text == "the response looks like binary or compressed data, not a web page":
        return Outcome("rejected", NOT_A_PAGE, False)
    if text == capture_url.LOOKUP_TIMED_OUT:
        return Outcome("failed", TIMED_OUT, True, lookup=True)          # stored as any timeout is; the mark tells the lookup's
    if text.startswith(TIMED_OUT):
        return Outcome("failed", TIMED_OUT, True)
    if text.startswith(capture_url.NO_SUCH_NAME + ": "):
        return Outcome("failed", RESOLVE, True, ending=True, lookup=True)     # stored as any failed lookup is
    if text.startswith("cannot resolve "):
        return Outcome("failed", RESOLVE, True, lookup=True)
    if text.startswith("cannot connect"):                                                  # "cannot connect to <host>: <why>" and "cannot connect: <why>"
        return Outcome("failed", CONNECT, True)
    if text == "the server's certificate was not accepted":
        return Outcome("failed", CERTIFICATE, True)
    if text.startswith("network error") or text.startswith("the page ended early: ") or text.startswith("the response ended early: "):
        return Outcome("failed", BROKEN, True)
    if (text in ("the server sent conflicting Content-Length headers", "the server sent a Content-Length that is not a number")
            or (text.startswith("the server sent the page encoded (") and text.endswith(" although none was asked for"))):
        return Outcome("failed", BAD_RESPONSE, True)
    if text.startswith("a redirect ") and text.endswith(" was refused"):                    # the start and the end are fixed and the middle is not read (it can hold a scheme a server chose): a redirect to an address of another kind, one with a login or percent escapes, or none usable
        return Outcome("failed", REDIRECT_REFUSED, True)
    return Outcome("failed", FETCH_FAILED, True)


# ---- the `fetch` step

STOPPED = "the stop file is present"
WHY_ENDED = {"fetches_per_day": "fetches_per_day reached: no new candidates today", "filed_total": "filed_total reached: no new books", "batch": "the batch of this run is taken",
             "nothing_queued": "nothing is queued that can be taken now"}
ALREADY_HELD = "already held"
HTTP_REASON = re.compile(r"HTTP [0-9]{3}")
REFUSED_REASON = re.compile(r"the site refused \(HTTP [0-9]{3}\)")
# Every fixed text that `classify` gives as a reason, except the two with a status (`HTTP_REASON`, `REFUSED_REASON`): the closed set. The list of an agent topic's fetches (`agenttopics.listed_reason`) shows only these
REASONS = frozenset({
    RESOLVE, CONNECT, CERTIFICATE, BROKEN, BAD_RESPONSE, TIMED_OUT, FETCH_FAILED, REDIRECT_REFUSED, ADDRESS_CHECK, NOT_A_PAGE, TOO_LARGE, NOT_A_PDF, NO_PAPER, NOT_TEXT, PDF_REASON,
    NO_COMMIT, NOT_ARCHIVE, STOPPED, *DEFERRED.values(), OWNER_BLOCK, LIST_BLOCK, UNUSABLE, NOT_ALLOWED, *(r.reason for r in fetchers.listed_reasons())})
# what the fetchers are told of the crawl's limits (`fetchers.Fetcher.prepare`)
CrawlLimits = fetchers.CallerLimits                    # the caller's limits a fetcher's `prepare` reads (moved to `fetchers`, which the owner's `kb capture` uses too)


CONTROL_HOST = "arxiv.org"        # a known public name the crawl reaches anyway: its lookup tells a resolver outage from a definite answer


def _control_lookup(timeout):
    """Whether a lookup of `CONTROL_HOST` succeeds now, through the resolver and under the deadline a fetch's lookup has."""
    try:
        capture_url._with_deadline(lambda: capture_url.resolve_checked(CONTROL_HOST, 443, False), timeout, message=capture_url.LOOKUP_TIMED_OUT)
        return True
    except capture_url.FetchError:
        return False


control_lookup = _control_lookup      # looked up when it is called (a test gives its own)


def _path_is_pdf(address):
    try:
        return urlsplit(address).path.lower().endswith(".pdf")
    except ValueError:
        return False


def _crawl_found(events):
    return next((e for e in events if isinstance(e, dict) and e.get("event") == "crawl_found"), None)


def adoptable(library, book, candidate):
    """True if a book that holds the key of a paper may go to the capture: it is the crawl's own (`auto_filed`) and `adopt` would take it: it has no `crawl_found` and is active, or is weeded after a failed capture of the crawl's, or it is the active book that this candidate was already counted for (a death after the event and before the row was finished: the capture says `held` and the row is kept); or it cannot be read (a stale entry of the index, which the capture handles)."""
    try:
        root = library.read_book(book)
        if root.get("auto_filed") is not True:
            return False
        events = library.read_events(book)
    except KbError:
        return True
    found = _crawl_found(events)
    if found is not None:
        return found.get("candidate") == candidate and root.get("state") == "active"
    return root.get("state") == "active" or (root.get("state") == "weeded" and any(e.get("event") == "capture_failed" for e in events))


def takeable(library, book):
    """True if a book of the owner's may be taken over for a requested row (plan `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`):
    it is active, not `auto_filed`, has no `crawl_found`, holds no filed file in any version (`Store.holds_filed_file`), and the `fetched`
    stage of its current version is `failed`. A stage still `pending` may be an owner's capture that is running, and a book with no version
    is what one looks like before its version is made: neither is taken. A book that cannot be read is not taken."""
    try:
        root = library.read_book(book)
        version = root.get("current_version")
        if root.get("state") != "active" or root.get("auto_filed") is True or not version:
            return False
        if _crawl_found(library.read_events(book)) is not None or library.holds_filed_file(book):
            return False
        return stages.read(library, book, version)["stages"]["fetched"]["status"] == "failed"
    except KbError:
        return False


def _filled(library, book):
    """Whether a capture filed the book's file: a version with an `original` payload folder, or a `fetched` stage that is `done`. A stage
    `skipped` is a capture that found the page in another book (a duplicate), which no retry adopts."""
    for version in library.version_ids(book):
        if library.payload_dir(book, version, "original") is not None:
            return True
        if stages.read(library, book, version)["stages"]["fetched"]["status"] == "done":
            return True
    return False


def _taken(events):
    """Whether the last of a book's take-over events is `crawl_took_empty`: it is taken and not yet given back."""
    last = next((e.get("event") for e in reversed(events) if isinstance(e, dict) and e.get("event") in ("crawl_took_empty", "crawl_gave_back")), None)
    return last == "crawl_took_empty"


def owners(library, book):
    """True if the address names a book that exists and is not the crawl's (a book of the owner's: nothing here fetches into it)."""
    try:
        return library.read_book(book).get("auto_filed") is not True
    except KbError:
        return False


class _Run:
    """One run of the step: the context, the library, the policy and the counts."""

    def __init__(self, ctx, fp, library, ident, capture, scan, capture_paper=None, capture_repository=None, registry=None):
        self.ctx, self.fp, self.library, self.ident, self.capture = ctx, fp, library, ident, capture
        self.registry = registry                                     # the fetchers (`fetchers.registry()` when None; a test gives its own)
        web = None if capture is capture_url.capture else capture   # `make_step` gives the module's own when none was passed: that is no override, so the web fetcher names itself
        self.fetcher_name = None
        self.overrides = {"web": web, "arxiv": capture_paper, "github-repo": capture_repository}     # the captures a test gives; None is the module's own, looked up when it is called
        self.filed = crawlbooks.filed_count(library, scan)
        self.orphans = set(scan.orphans)
        self.state, _restarted = crawlguard.load_state(ctx.index_root)
        self.counts = {}
        self.hop = None
        self.pdf_only = False      # set for each row: a repository copy, which must arrive as a PDF
        self.requested = frozenset()   # the rows that serve an open request for one work (`crawlworks.rows`), and those taken for no other reason
        self.held = frozenset()
        self.asked_for = False     # set for each row: it is one of `requested`
        self.for_address = False      # whether the row taken serves a request by address
        self.by_address = frozenset()  # the rows linked to an open request by address (`crawlworks.fetch_rows`): taken as what they are, not as a PDF only
        self.takers = frozenset()      # the rows that may take over an owner's book that holds no filed file: `by_address` and `crawlworks.paper_rows`
        self.taken = None              # set for each row: the book of the owner's it took over, if any
        self.control = None            # the answer of the control lookup, made at most once a batch (`lookup_failed`)

    def now(self):
        return self.ctx.clock()

    def say(self, outcome, row, reason=None, book=None, step="fetch"):
        log = self.ctx.log
        self.ctx.log.write(step, outcome, candidate=row["id"], host=log.safe(row["domain"], "host"), book=book, reason=log.safe(reason),
                           fetcher=self.fetcher_name if step == "fetch" else None, now=self.now())
        if step == "fetch":
            self.counts[outcome] = self.counts.get(outcome, 0) + 1

    def finish(self, row, status, reason, book=None, refusal=False, count=True, count_try=True, **wait):
        crawlstate.finish(self.ctx.conn, self.ctx.plan, row["id"], status, reason, book, self.now(), refusal=refusal, run=self.ctx.run, count=count, count_try=count_try, **wait)

    def _put_off(self):
        """The fetchers' reasons of kind `stopped`: a put-off that is no fault of the row, so its try is given back."""
        return {r.reason for r in fetchers.reasons(self.registry) if r.kind == "stopped"}

    def note(self, ok):
        """Give one fetch that made a request to the breaker; a trip is the run's end. A requested row's fetch is not given: an agent names those works, and works that are not there must not stop the crawl."""
        if self.asked_for:
            return
        tripped = crawlguard.record_fetch(self.state, ok, self.ctx.plan)
        crawlguard.save_state(self.ctx.index_root, self.state)
        if tripped is not None:
            self.ctx.trip(*tripped)
            raise crawlrun.BreakerTripped()

    def adopt(self, row, book):
        """Give a book that was filed or found held its `crawl_found` for this candidate: `"new"` (a book the crawl has not counted), `"counted"` (an orphan or a book of this candidate), or `None` (not ours)."""
        root = self.library.read_book(book)
        events = self.library.read_events(book)
        found = _crawl_found(events)
        if root.get("auto_filed") is not True:
            return None
        if found is not None:
            return "counted" if found.get("candidate") == row["id"] and root.get("state") == "active" else None
        weeded = root.get("state") == "weeded"
        if root.get("state") != "active" and not (weeded and any(e.get("event") == "capture_failed" for e in events)):
            return None
        if weeded:
            self.library.set_state(book, "active")               # a retry of a failed capture that worked: the book is the one the failed try made
        crawlbooks.record_found(self.library, book, candidate=row["id"], source=row["source"], found_from=row["found_from"], topic=row["topic"], run=self.ctx.run, plan_digest=self.ctx.plan_digest)
        return "counted" if book in self.orphans else "new"

    def take(self, row, book):
        """Take over an owner's book for the row: the event first, then the mark, as `crawlbooks.weed` orders its two writes."""
        self.library.append_event(book, "crawl_took_empty", candidate=row["id"], run=self.ctx.run)
        self.library.take_empty(book)
        self.taken = book

    def give_back(self, row):
        """Give the book this row took over back to the owner, if it has one that is still taken: the event first, then the mark. Its state,
        stages, versions and identity entries stay as the capture left them."""
        book, self.taken = self.taken, None
        if book is not None and _taken(self.library.read_events(book)):
            self.library.append_event(book, "crawl_gave_back", candidate=row["id"], run=self.ctx.run)
            self.library.give_back(book)

    def drop(self, book, reason):
        """A capture that failed: the book it made (if it made one) is not active and not the crawl's."""
        root = self.library.read_book(book)
        if root.get("auto_filed") is True and root.get("state") == "active" and _crawl_found(self.library.read_events(book)) is None:
            self.library.append_event(book, "capture_failed", reason=reason, run=self.ctx.run)      # the event first, as `crawlbooks.weed` does: a death between the two leaves an active orphan that the next sweep finishes
            self.library.set_state(book, "weeded")

    def outcome(self, row, out, book=None, sent=False):
        """The end of a try that failed, was refused or was rejected, from `classify`: the row and the log. (A stop leaves the next turn of the loop to end the batch: it looks at the stop file first.)"""
        if self.pdf_only and out.reason == NOT_A_PAGE:
            out = Outcome("rejected", NOT_A_PDF, False)      # what came back was not the PDF that was listed
        if self.for_address and out.lookup:
            out = self.lookup_failed(row, out)
            if out is None:
                return
        if out.kind in ("blocked", "rejected"):
            self.finish(row, "rejected", out.reason, book)
            self.say(out.kind, row, out.reason, book)
        elif out.kind == "deferred":
            self.finish(row, "failed", out.reason, refusal=True, count=False)         # a hop put off for a site that is stopped or at its limit: its try is counted, it waits a day (the site's day will have ended) and no site is charged
            self.say("skipped", row, out.reason)
        elif out.kind == "stopped":
            put_off = out.reason in self._put_off() and not sent      # a put-off after a request went out counts its try and keeps the units
            wait = {"put_off_minutes": liquipedia.PUT_OFF_MINUTES.get(out.reason, crawlstate.PUT_OFF_MINUTES), "give_back": row.get("units")} if put_off else {}
            self.finish(row, "failed", out.reason, count_try=not put_off, **wait)      # a fetcher's put-off (its pacing busy or unusable) gives the try back and waits
            self.say("skipped", row, out.reason)
        elif out.kind == "refused":
            answered_by_another = self.hop is not None and self.hop["last"] != self.hop["first"]
            self.finish(row, "failed", out.reason, refusal=True, count=not answered_by_another)         # the row still waits a day; its own site is charged only when it was its own site that refused
            self.say("refused", row, out.reason)
            if answered_by_another:
                crawlstate.note_refusal(self.ctx.conn, self.ctx.plan, self.now(), self.hop["last"])      # the site that answered the refusal is charged, and not the one that led to it
        else:
            self.finish(row, "failed", out.reason)
            self.say("failed", row, out.reason)
            self.note(False)

    def lookup_failed(self, row, out):
        """A failed name lookup of a request by address (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`,
        increment C): only a definite answer ends it. With the control lookup failing, the failure is an outage and the try is given back.
        An ending answer (`out.ending`: a name that does not exist, or one that resolves only to addresses that are not fetched, alike) with
        the control succeeding is a try given back the first time and the row's end the second time in a row (its stored reason says so).
        Any other lookup failure with the control succeeding counts as a try. Returns the outcome to finish with, or None when it is done."""
        if self.control is None:
            self.control = control_lookup(self.fp.total_timeout)
        if not self.control:
            reason = RESOLVE if out.ending else out.reason       # a private name and a missing one are stored alike
            self.finish(row, "failed", reason, count_try=False, usual_wait=True)
            self.say("skipped", row, reason)
            return None
        if not out.ending:
            return out
        if row.get("reason") == ENDING_ANSWER:
            return Outcome("rejected", ENDING_ANSWER, False)
        self.finish(row, "failed", ENDING_ANSWER, count_try=False, usual_wait=True)
        self.say("failed", row, ENDING_ANSWER)
        return None

    def one(self, row):
        """Take one candidate through the capture. A copy from a repository (`found_from` of a copy, an address that is not an article page of PubMed Central or a paper of arXiv) is taken as a PDF only:
        the page that may stand behind a PDF address holds an abstract and not the work. So is the row of a requested work, whatever found it, except a row of a request by address,
        which is taken as what it is; and a GitHub repository root asked for by its address is never taken as a page (with repositories off for the run it waits for a later try)."""
        self.asked_for = row["id"] in self.requested
        by_address = self.for_address = row["id"] in self.by_address
        takes = row["id"] in self.takers
        self.taken = None
        self.fetcher_name = None                                     # the fetch line names the fetcher once one is chosen
        self.pdf_only = ((self.asked_for or str(row["found_from"]).startswith("copy:")) and not by_address and not srcopenalex.is_pmc_article(row["address"]) and _arxiv_id(row["address"]) is None)
        if self.fp.pdf_bytes is None and (row["source"] == "arxiv" or self.pdf_only or _path_is_pdf(row["address"])):
            return self.outcome(row, Outcome("rejected", PDF_REASON, False))
        try:
            address = webaddr.canon_address(row["address"])
        except KbError:
            return self.outcome(row, Outcome("rejected", "the address is not usable", False))
        owner = self.ident.lookup("url", address)
        if owner and owners(self.library, owner) and not (takes and takeable(self.library, owner)):     # an owner's empty book a requested row may take over is checked again before the capture
            self.finish(row, "rejected", ALREADY_HELD, owner)
            self.say("rejected", row, ALREADY_HELD, owner)
            return
        limits = CrawlLimits(self.fp.max_bytes, self.fp.timeout, self.fp.total_timeout, self.fp.pdf_bytes, self.fp.text_bytes, self.fp.repo_bytes, PAGE_MAX_BYTES)
        fetcher, claim, prepared = fetchers.choose(address, fetchers.gated(lambda f, c: f.prepare(limits, row, self.pdf_only), self.ctx.plan.get("fetchers")), self.registry)
        self.fetcher_name = fetcher.name if fetcher is not None else None
        if fetcher is None:
            return self.outcome(row, Outcome("rejected", prepared.reason if prepared is not None else UNUSABLE, False))
        if fetcher.general and row["source"] == "arxiv":
            return self.outcome(row, Outcome("rejected", UNUSABLE, False))          # a row of arXiv's that names no paper (a repository root keeps its precedence: it is not taken by the general fetcher)
        if isinstance(prepared, fetchers.Rejected):
            return self.outcome(row, Outcome("rejected", prepared.reason, False))
        if by_address and fetcher.general and github_repo.FETCHER.claim(address) is not None:
            self.finish(row, "failed", REQUEST_REPOS_OFF)         # repositories are off for this run: an asked-for root is not taken as a page, it waits for a later try
            self.say("skipped", row, REQUEST_REPOS_OFF)
            return
        try:
            key = fetcher.held_key(claim)
        except webclient.Refused as e:
            return self.outcome(row, classify(e))                 # a claim that makes no key (a title no address claims back): a refusal of the row, not of the run
        keyed = None
        if key is not None:
            keyed = self.ident.lookup(*key)
            if keyed and not adoptable(self.library, keyed, row["id"]) and not (takes and takeable(self.library, keyed)):      # a book that `adopt` would refuse (the owner's, one the crawl has counted, one weeded by someone else): no request is made for it, since the capture would write a newer version into it
                self.finish(row, "rejected", ALREADY_HELD, keyed)
                self.say("rejected", row, ALREADY_HELD, keyed)
                return
        secrets = fetcher.log_secrets()
        if secrets:
            self.ctx.log.add_secrets(list(secrets))       # a contact the fetcher sends is named to the log before its first request
        policy = self._policy(fetcher, by_address)
        kwargs = fetchers.apply_limits(fetcher, policy, dict(prepared))
        if takes:
            books = {b for b in (owner, keyed) if b}
            theirs = sorted(b for b in books if owners(self.library, b))
            if theirs:
                if len(books) != 1 or not takeable(self.library, theirs[0]):      # two books, or one no longer takeable: nothing is taken
                    self.finish(row, "rejected", ALREADY_HELD, theirs[0])
                    self.say("rejected", row, ALREADY_HELD, theirs[0])
                    return
                self.take(row, theirs[0])
        try:
            result = fetcher.capture(self.library, self.ident, address, claim, override=self.overrides.get(fetcher.name), policy=policy, auto_filed=True, **kwargs)
        except webclient.Refused as e:
            self.give_back(row)
            return self.outcome(row, classify(e), sent=getattr(e, "sent", False) is True)
        self._filed(row, result, requested=fetcher.duplicate_requested or result["status"] != "duplicate")      # a repository's duplicate is found before any request: nothing for the breaker

    def _filed(self, row, result, requested=True):
        """The end of a capture that answered: a duplicate, a failure, or a book filed or held that the crawl adopts. `requested` says whether a duplicate made a request (a page's did; a repository's did not)."""
        status, book = result["status"], result["book_id"]
        if self.taken is not None and (status in ("duplicate", "failed") or book != self.taken):
            self.give_back(row)                     # the taken book was not filed for this row: it goes back to the owner, and is not weeded
        if status == "duplicate":
            self.finish(row, "rejected", ALREADY_HELD, book)
            self.say("rejected", row, ALREADY_HELD, book)
            if requested:
                self.note(True)
        elif status == "failed":
            out = classify(capture_url.FetchError(result.get("reason") or ""))
            self.drop(book, out.reason)
            self.outcome(row, out)
        else:
            adopted = self.adopt(row, book)
            if adopted is None and self.taken is not None:
                self.give_back(row)
            if adopted is None:
                self.finish(row, "rejected", ALREADY_HELD, book)
                self.say("rejected", row, ALREADY_HELD, book)
                return
            self.finish(row, "kept", None, book)
            if adopted == "new":
                self.filed += 1
            if status == "filed":
                self.say("ok", row, None, book, step="capture")
            self.say("ok", row, None if status == "filed" else "the book of an earlier try", book)
            if status == "filed":
                self.note(True)

    def _policy(self, fetcher, by_address=False):
        """The policy of this candidate for its fetcher: the shared one, with a hook that also takes a unit of the day of each site a redirect leads to (the first site's units were taken by `reserve`) and refuses a site that is stopped
        or at its limit, so that redirectors cannot aim requests at one site past its limits. **A site is counted once for a candidate, however many requests it makes to it** (a DOI address goes to a publisher
        and on inside it: one paper, one visit): the sites already counted are kept in `self.hop`, which also says the first and the latest site, for the charge of a refusal."""
        own = copy.copy(self.fp.policy)
        base, suffixes = self.fp.policy.check, self.fp.policy.suffixes
        hop = self.hop = {"first": None, "last": None, "counted": set()}

        def check(address):
            why = base(address)
            if why:
                return why
            if by_address and fetcher.general and agentworks.github_root(address) is not None:
                return REPO_HOP                                               # a request by address never files a repository's root as a page
            site = webaddr.site_of(urlsplit(address).hostname or "", suffixes)
            hop["last"] = site
            if hop["first"] is None:
                hop["first"] = site
                return None
            if site != hop["first"] and site not in hop["counted"]:
                try:
                    why = crawlstate.charge_hop(self.ctx.conn, self.ctx.plan, self.now(), site)
                except KbError:
                    return "the site of that address is unusable"          # a literal address or a name the counters cannot hold: a block, not a failure
                if why:
                    return why
                hop["counted"].add(site)                                      # (a refused hop is not counted, and ends the fetch)
            return None

        own.check = fetchers.hop_check(fetcher, check, self.registry)        # a host another fetcher holds, or one this fetcher may not reach, is refused before a unit of its site is taken
        return own


def make_step(capture=None, open_store=None, statvfs=None, rss_reader=None, capture_paper=None, capture_repository=None, registry=None):
    """The function for the `fetch` point. `capture`, `open_store`, `statvfs`, `rss_reader` (the reader of the memory of a process group, for `pdf_limit`), `capture_paper` (the capture of an arXiv paper),
    `capture_repository` (of a repository) and `registry` (the fetchers, `fetchers.registry()` when None) replace the real ones (tests)."""

    def step(ctx):
        if not isinstance(getattr(ctx, "plan_digest", None), str):
            raise crawlrun.StepRefused("the fetch needs the digest of the approved plan")
        try:
            fp = build(ctx.plan, ctx.matcher, ctx.suffixes, ctx.index_root, log=ctx.log, now=ctx.clock(), pdf_bytes=pdf_limit(ctx, rss_reader), repo_bytes=repo_limit(ctx, rss_reader))
        except KbError as e:
            raise crawlrun.StepRefused(str(e)) from None
        library = (open_store or library_store.Store.open)()
        _sweep(ctx, library)
        _titles(ctx, library)
        outstanding = _outstanding(ctx)
        run = _Run(ctx, fp, library, identity.Identity(ctx.index_root), capture or capture_url.capture, crawlbooks.scan_crawl_books(library), capture_paper, capture_repository, registry)
        from . import crawlworks                  # here, as `crawlworks` reads this module's reasons
        run.requested, run.held, run.by_address, papers = crawlworks.fetch_rows(ctx.conn, ctx.index_root)
        run.takers = run.by_address | papers
        ended = "the step failed"
        try:
            ended = _loop(ctx, run, statvfs or os.statvfs, outstanding)
        except crawlrun.BreakerTripped:
            ended = "the circuit breaker was tripped"
            raise
        finally:
            ctx.fetch_report = dict(run.counts, filed=run.filed, ended=ended)
            ctx.log.write("fetch", "skipped", reason=ctx.log.safe(ended), n=sum(run.counts.values()), now=ctx.clock())

    return step


def _sweep(ctx, library):
    """Finish what a death left: an active `auto_filed` book with no `crawl_found` whose fetch never worked (it has no version, or its `fetched` stage is not done) is weeded as a failed capture, so that it is not
    counted for ever and no later step meets a book with no payload. An orphan whose payload was filed but whose stage was not marked done before the death is weeded too: the retry of its row (`crawlstate.requeue_stale`
    queues a row that has tries left) finds the book by its address, makes it active again (`adopt`, for a book weeded with `capture_failed`) and adopts the payload; a row out of tries is
    made `failed`, and its book stays weeded with its payload (the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment C). First, a book taken from the
    owner for a request (`Scan.taken`), in any state, is given back unless it is active and filled (`_filled`), which the retry adopts; such a book is never weeded."""
    scan = crawlbooks.scan_crawl_books(library)
    for book in scan.taken:                          # a book taken from the owner for a request, still marked the crawl's: given back unless it is active and filled, which the retry adopts
        if library.read_book(book).get("state") == "active" and _filled(library, book):
            continue
        if _taken(library.read_events(book)):        # a stop between the event and the mark of an earlier give-back has written the event already
            library.append_event(book, "crawl_gave_back", reason="the capture did not finish", run=ctx.run)
        library.give_back(book)
    for book in scan.orphans:
        if book in scan.taken:
            continue                                 # an owner's book is never weeded
        version = library.read_book(book).get("current_version")
        if version and stages.read(library, book, version)["stages"]["fetched"]["status"] in ("done", "skipped"):
            continue
        library.append_event(book, "capture_failed", reason="the capture did not finish", run=ctx.run)
        library.set_state(book, "weeded")


TITLE_WORKS = 100      # the works whose title a step gives to their books at most (`_titles`)
TITLE_TRIES = 3        # the steps that may fail to give a work's book its title before the work is settled with the book left as it is


def _titles(ctx, library):
    """Give a paper the crawl filed with no title the title that the refill found for its OpenAlex work (`crawltitles`; plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`,
    Increment B). For at most `TITLE_WORKS` works that the refill marked and this step has not settled, the oldest first: each kept row of the work with a title and a book gives that title
    to a book that is active, filed by the crawl, of the kind `paper` and has none (`capture_url._set_title`, which writes only an empty title); nothing else of the book changes and no event is
    written, as the capture writes none for the title it sets. The work is then settled. A book that cannot be read or written counts a try of the work and leaves it for the next step, and a
    work at `TITLE_TRIES` tries is settled with its book left; neither fails the step."""
    for work in crawlstate.titles_due(ctx.conn, TITLE_WORKS):
        rows = ctx.conn.execute("SELECT book_id, title FROM candidates WHERE source = 'openalex' AND status = 'kept' AND source_id = ? AND book_id IS NOT NULL AND book_id != '' "
                                "AND title IS NOT NULL AND title != '' ORDER BY id", (f"openalex:{work}",)).fetchall()
        try:
            for book, title in rows:
                if isinstance(book, str) and isinstance(title, str) and crawltitles.wants_title(library.read_book(book)):
                    capture_url._set_title(library, book, title)
        except (KbError, OSError, ValueError):
            if crawlstate.title_try(ctx.conn, work) < TITLE_TRIES:
                continue
        crawlstate.settle_title(ctx.conn, work)


def _outstanding(ctx):
    """The texts of the outstanding agent topics, whose rows are fetched first (`crawlstate.reserve`): read once a step from the store,
    as the refill reads it (the plan's bound, the seed topics, nothing written). A topics file or a store that cannot be read gives none,
    with a note that names no path and no topic, and the fetch goes on in the order as built. With no store there is no agent topic, and
    the topics file is not read."""
    if not os.path.lexists(agenttopics.path_of(ctx.index_root)):
        return frozenset()
    try:
        seed = [t[0] for t in crawltopics.read_topics(ctx.plan["topics"])]
        got = agenttopics.for_refill(ctx.index_root, now=ctx.clock(), bound=crawlplan.agent_bound(ctx.plan), seed=seed,
                                     weight=ctx.plan["agent_topics_weight"], upgrade=False)
    except (KbError, OSError):          # (an OSError: the store went between the look and the read)
        ctx.log.write("fetch", "skipped", reason="no agent topic is fetched first: the topics file, the store or the plan's agent settings cannot be used", now=ctx.clock())
        return frozenset()
    if got["unusable"] is not None:
        ctx.log.write("fetch", "skipped", reason=ctx.log.safe(f"no agent topic is fetched first: {got['unusable']}"), now=ctx.clock())
    return frozenset(got["outstanding"])


def _loop(ctx, run, statvfs, outstanding=frozenset()):
    while True:
        if crawlguard.stop_requested(ctx.index_root):
            return STOPPED
        if crawlrun.spent(ctx):
            return "the time budget of the run is spent"
        try:
            crawlguard.check_disk(ctx.cfg["bulk_root"], ctx.index_root, ctx.plan, statvfs=statvfs)
        except KbError as e:
            return f"the disk floor refuses a fetch: {e}"
        row, why = crawlstate.reserve(ctx.conn, ctx.plan, ctx.clock(), ctx.run, run.filed, outstanding, run.requested, run.held)
        if row is None:
            return WHY_ENDED.get(why, why)
        run.one(row)


step = make_step()
