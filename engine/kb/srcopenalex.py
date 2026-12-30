"""OpenAlex as a source of candidates for the unattended crawl (`docs/specs/population.md`, "Discovery").

Two things come out of it: `search` turns a query into candidates, and `wander` takes the works a kept work cites and the works that cite
it. Both ask the API of OpenAlex (`https://api.openalex.org`, documentation read on 2026-11-16: `help.openalex.org`, the pages and their
hashes are in the plan's Result) through a `get(url, headers=None, timeout=None) -> (status, headers, body)` function that the caller
gives: the shared web client once it exists, a fake in a test.

What was read and what follows from it:

- Basic queries need no key and no contact address; a free key gives ten times the daily budget and is needed only for paging past the
  first page, which nothing here does. So no key and no address is sent, and the agent is honest and generic. Without a key the day's
  budget is $0.10: a search costs $0.001, a filter-only list $0.0001, so about 100 searches a day. Over it the API answers 429, and it also answers
  429 for a pace or a load limit (read on 2026-11-18 from `help.openalex.org/api/errors/`). The client keeps no body for a status other than 200,
  so a 429 is told by the header `X-RateLimit-Remaining`: a plain number above zero is a refusal for this refill only (`for_day` is False), and
  zero, no header or anything else is a refusal for the day.
- The answers are data. The size is capped, the JSON is read strictly (no repeated key, no NaN, nothing deeper than the parser takes), and
  every address in it is checked before it is used. An answer that is not what was expected is a refusal of the source for the day
  (`SourceRefused`), with the reason and not a word of what the server sent; a refusal of the citation walk for an HTTP status other than
  401, 403 and 429 ends only the walk for the day (the caller's rule, `discover.fill`), and carries that `status` so the caller can tell.

How a work becomes a candidate (the spec's rules):

1. A work that is not open access is skipped.
2. A work with an arXiv location (the landing page or the PDF address of one of its open locations) is the arXiv paper: identity key
   `arxiv:<id without version>`, address `https://arxiv.org/abs/<id>`.
3. Otherwise the first open location with a landing page that looks like a web page (not a PDF, and not the same address as its PDF) is the
   candidate, at that address. This is a judgement from the address alone; the page itself is fetched, and judged, by the runner.
4. Otherwise, a work whose only full text is a PDF is a `rejected` row with the reason `type`, so that the report counts what was missed.
5. A work with no usable address, or whose id is not an OpenAlex work id, is skipped.

Wandering ranks the works found by how much they are cited (most first), then by the number of the OpenAlex id (lowest first), and takes
`per_work` of them in all from one kept work: half, the odd place included, from the works it cites, the rest from the works that cite
it, and a place that one side cannot fill goes to the other.

What this module does not do, and the client that fetches an address must: it cannot limit how much of an answer is read (the size is
checked after the whole body has come, so the client must stop the read at a limit), and it cannot say where a host name leads (it
turns away `localhost` and a host written as a number that is private, loopback, link-local, reserved or multicast, or that is written
in a form of a number that the standard library does not read, but a name may point at such an address, so the client checks the
address it connects to)."""

import ipaddress
import json
import re
import unicodedata
from collections.abc import Mapping
from urllib.parse import quote, urlsplit

from . import KbError, capture_arxiv, textutil

USER_AGENT = "knowledge-base-discovery/0.1"  # honest and generic: no contact address, and no pretence of being a browser
TIMEOUT = 30
MAX_BODY = 2_000_000
BASE = "https://api.openalex.org"
SELECT = "id,type,cited_by_count,open_access,best_oa_location,locations,display_name"  # the name is the title a row carries (`_title`)
TITLE_CHARS = 300  # a row's title, under the 500 a book keeps (`store.TITLE_CHARS`), as the judge embeds a title (`crawljudge.MAX_TITLE`)
MAX_REFERENCES = 300  # the references of one kept work that are looked at
BATCH = 100  # the OR limit of one filter and the largest page
INCOMING_MARGIN = 10  # works asked for beyond `per_work` when asking who cites a work, so that works already seen do not use up the places
_WORK_ID = re.compile(r"https://openalex\.org/(W[0-9]{1,12})")
_SOURCE_ID = re.compile(r"openalex:(W[0-9]{1,12})")
RESOLVERS = ("doi.org", "dx.doi.org", "hdl.handle.net")  # an address of one of these says where to ask, and is no copy
_CONTROL = ("Cc",)
_PLAIN_NUMBER = re.compile(r"[0-9]{1,15}(?:\.[0-9]{1,15})?")  # ASCII digits and at most one point: no sign, no exponent, no `NaN`
# A host written as numbers in a form that a browser or a resolver may read as an address (`2130706433`, `127.1`, `0x7f.1`): no real host
# name is all numbers, since the last label of a name is never one.
_NUMBER_HOST = re.compile(r"(?:0x[0-9a-f]+|[0-9]+)(?:\.(?:0x[0-9a-f]+|[0-9]+))*", re.IGNORECASE)


class NetworkFailed(KbError):
    """What the refill's `get` raises when the client sent a request and the name, the connection or the time failed before any answer
    came (`webclient.TRANSPORT`). Its text is fixed, and it holds no cause and no server's words."""


class SourceRefused(KbError):
    """OpenAlex refused, answered something that is not what was expected, or could not be asked. The source is off for the rest of the
    day (the caller records it), unless `for_day` is False: then it is off for the rest of this refill only (a 429 that shows budget left, or a network failure).
    A refusal of the citation walk whose `status` is an HTTP status other than 401, 403 and 429 ends only the walk for the day (`discover.fill`).
    `reason` is a short cleaned text and never the server's words; `status` is the HTTP status it was raised for, or `None` when it was not
    raised for a status; `partial` holds what was found before the refusal, in the form `search` and `wander` return, for the caller to keep."""

    def __init__(self, reason, partial=None, for_day=True, status=None, network=False):
        self.network = network               # the request was sent and the network failed before any answer (`NetworkFailed`)
        self.reason = textutil.clean(reason, 200)
        self.partial = partial if partial is not None else {"candidates": [], "rejected": []}
        self.for_day = for_day
        self.status = status if type(status) is int else None
        super().__init__(f"OpenAlex: {self.reason}")


def _refuse(message):
    return KbError(f"the OpenAlex source: {message}")


def _int(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise _refuse(f"{name} must be a whole number from {low} to {high}")
    return value


def _get(get):
    if not callable(get):
        raise _refuse("get is a function of the address")
    return get


def _query(text):
    if not isinstance(text, str) or len(text) > 1000 or any(unicodedata.category(c) in _CONTROL for c in text):
        raise _refuse("a query is a text of 1 to 300 characters with no control character")
    cleaned = textutil.clean(text, 1000)
    if not 1 <= len(cleaned) <= 300:
        raise _refuse("a query is a text of 1 to 300 characters with no control character")
    return cleaned


def _url(path, params):
    """The address of a request. Each value is percent-encoded, so a query cannot add a parameter; only the marks that the documented
    forms use (`:`, `,` and `|` in a filter, `,` in a list of fields) are left as they are."""
    return BASE + path + "?" + "&".join(f"{key}={quote(value, safe=safe)}" for key, value, safe in params)


def _plain_number(headers, name):
    """The plain number (at most 20 characters) that the header `name` holds, as written, or None: the header is absent, is given more than once
    (the client joins two values with a comma), or holds anything else. The header is read in any case; nothing else of it is ever used."""
    if not isinstance(headers, Mapping):
        return None
    found = [value for key, value in headers.items() if isinstance(key, str) and key.lower() == name and isinstance(value, str)]
    if len(found) != 1:
        return None
    value = found[0].strip()
    return value if len(value) <= 20 and _PLAIN_NUMBER.fullmatch(value) else None


def _fetch(get, url):
    """The JSON object that the answer to `url` holds, or a `SourceRefused`."""
    try:
        status, headers, body = get(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}, timeout=TIMEOUT)
    except SourceRefused:
        raise
    except NetworkFailed:
        # off for the rest of this run only, as a 429 with budget left: the next run asks again (plan
        # `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D)
        raise SourceRefused("the request was refused or failed", for_day=False, network=True) from None
    except KbError:
        raise SourceRefused("the request was refused or failed") from None
    if type(status) is not int:
        raise SourceRefused("the status is not a number")
    if status == 429:
        # The client keeps no body for a status other than 200, so the headers decide, and only as plain numbers: budget left (`X-RateLimit-Remaining`
        # above zero) means a pace or a load answer, which ends this refill only; zero, absent or anything odd ends the day, as a refusal of a search does.
        remaining, retry = _plain_number(headers, "x-ratelimit-remaining"), _plain_number(headers, "retry-after")
        raise SourceRefused(f"status 429 (remaining {remaining or 'none'}, retry-after {retry or 'none'})",
                            for_day=not (remaining is not None and float(remaining) > 0), status=status)
    if status != 200:
        raise SourceRefused(f"status {status}", status=status)
    if not isinstance(body, bytes):
        raise SourceRefused("the answer is not bytes")
    if len(body) > MAX_BODY:
        raise SourceRefused(f"the answer is over {MAX_BODY} bytes")

    def no_repeat(pairs):
        made = {}
        for key, value in pairs:
            if key in made:
                raise ValueError("a key is repeated")
            made[key] = value
        return made

    def no_constant(name):
        raise ValueError(name)

    try:
        data = json.loads(body.decode("utf-8"), object_pairs_hook=no_repeat, parse_constant=no_constant)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise SourceRefused("the answer is not JSON of the expected kind") from None
    if not isinstance(data, dict):
        raise SourceRefused("the answer is not a JSON object")
    return data


def _results(data, most):
    results = data.get("results")
    if not isinstance(results, list) or not all(isinstance(item, dict) for item in results):
        raise SourceRefused("the answer has no list of works")
    if len(results) > most:
        raise SourceRefused("the answer has more works than were asked for")
    return results


def _web(url):
    """`url` if it is a plain http or https address of at most 2,048 characters with a host, no user name and nothing hidden, else None."""
    if not isinstance(url, str) or not url or len(url) > 2048 or textutil.clean(url, len(url)) != url or any(c.isspace() for c in url):
        return None
    try:
        parts = urlsplit(url)
        parts.port  # a port that is not a number is an error here
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or not parts.hostname or "@" in parts.netloc:
        return None
    host = parts.hostname.rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return None
    try:
        number = ipaddress.ip_address(host)
        if not number.is_global or number.is_multicast:  # a private, loopback, link-local, reserved or multicast address as a number
            return None
    except ValueError:
        if _NUMBER_HOST.fullmatch(host):  # numbers in a form that is not a plain address (`127.1`, `2130706433`): not read here, so not taken
            return None
        # a name: whether it leads to such an address is for the client that fetches it to check, as it connects
    return url


def _pdf_like(url):
    return urlsplit(url).path.lower().endswith(".pdf")


def _arxiv_id(url):
    """The id (with no version) of the arXiv paper that `url` is the abstract page or the PDF of, or None. Only `arxiv.org` itself, no
    user name, port, query or fragment, and an id that `capture_arxiv.parse_id` takes."""
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
    except ValueError:
        return None
    if parts.scheme not in ("http", "https") or parts.netloc.lower() not in ("arxiv.org", "www.arxiv.org") or parts.query or parts.fragment:
        return None
    for prefix in ("/abs/", "/pdf/"):
        if parts.path.startswith(prefix):
            rest = parts.path[len(prefix):]
            if prefix == "/pdf/" and rest.endswith(".pdf"):
                rest = rest[:-4]
            try:
                return capture_arxiv.parse_id(rest)[0]
            except KbError:
                return None
    return None


def _source_id(work):
    found = _WORK_ID.fullmatch(work.get("id")) if isinstance(work.get("id"), str) else None
    return f"openalex:{found.group(1)}" if found else None


def _resolve(work):
    """`("candidate" | "rejected", fields)` for a work, or None if it is skipped; see the rules in the module's text."""
    source_id = _source_id(work)
    oa = work.get("open_access")
    if source_id is None or not isinstance(oa, dict) or oa.get("is_oa") is not True:
        return None
    where = [work.get("best_oa_location")]
    if isinstance(work.get("locations"), list):
        where += work["locations"]
    where = [w for w in where if isinstance(w, dict) and w.get("is_oa") is True]
    base = {"source": "openalex", "source_id": source_id, **_title(work)}
    for place in where:
        for url in (place.get("landing_page_url"), place.get("pdf_url")):
            ident = _arxiv_id(url)
            if ident:
                return "candidate", dict(base, address=f"https://arxiv.org/abs/{ident}", identity_key=f"arxiv:{ident}")
    refused = None
    for place in where:
        landing, pdf = _web(place.get("landing_page_url")), _web(place.get("pdf_url"))
        if landing and not _pdf_like(landing) and landing != pdf:
            return "candidate", dict(base, address=landing)
        if refused is None and (landing or pdf):
            refused = dict(base, address=pdf or landing)
    return ("rejected", refused) if refused else None


def title_of(value):
    """A text cleaned and cut as a book title is, or None when it is not a text or nothing usable is left."""
    title = textutil.title(value, TITLE_CHARS) if isinstance(value, str) else ""
    return title if title.strip() else None


def _title(work):
    """`{"title": ...}` for a work's `display_name` cleaned and cut as a book title is, or `{}` when it is not a text or nothing usable is
    left. The capture gives it to a paper that has no title; a web page keeps the title of its own conversion."""
    title = title_of(work.get("display_name"))
    return {"title": title} if title else {}


def _count(work):
    count = work.get("cited_by_count")
    return count if type(count) is int and count >= 0 else 0


def _key(fields):
    return fields.get("identity_key") or fields["address"]


def _resolved(works, excluded, allowed=None):
    """`(kind, fields, work)` for each work of `works` that resolves, leaving out a work whose source id or key is in `excluded`, a
    repeat of one already in the list, and, when `allowed` (source ids) is given, a work that is not one of those asked for."""
    made, local = [], set()
    for work in works:
        resolved = _resolve(work)
        if resolved is None:
            continue
        kind, fields = resolved
        if allowed is not None and fields["source_id"] not in allowed:
            continue
        if {fields["source_id"], _key(fields)} & (excluded | local):
            continue
        local |= {fields["source_id"], _key(fields)}
        made.append((kind, fields, work))
    return made


def _keep(chosen, found, taken, found_from, depth):
    for kind, fields, _ in chosen:
        found["candidates" if kind == "candidate" else "rejected"].append(dict(fields, found_from=found_from, depth=depth))
        taken |= {fields["source_id"], _key(fields)}


MAX_DEPTH = 10_000  # the results basic paging reaches: page times per_page at most 10,000 (OpenAlex's documentation, read 2026-12-05)


def search(query, get, limit, page=1):
    """Candidates for a search of OpenAlex works, open access only, at most `limit` works (1 to 100) in one request, from page `page`
    of the results (basic paging, `page` with `per_page`: the first page asks as before, with no `page`). Returns
    `{"candidates": [...], "rejected": [...]}`: the first are rows for `crawlqueue.enqueue`, the second for `insert_rejected` with the
    reason `type`. A refusal of the source is a `SourceRefused`."""
    text = _query(query)
    _int("limit", limit, 1, BATCH)
    _int("page", page, 1, MAX_DEPTH // limit)
    get = _get(get)
    url = _url("/works", [("search", text, ""), ("filter", "open_access.is_oa:true", ":,|"), ("per_page", str(limit), ""),
                          ("select", SELECT, ",")] + ([("page", str(page), "")] if page > 1 else []))
    found = {"candidates": [], "rejected": []}
    _keep(_resolved(_results(_fetch(get, url), limit), set()), found, set(), text, 0)
    return found


def work_number(source_id):
    """`W123` of a source id `openalex:W123`, or None."""
    found = _SOURCE_ID.fullmatch(source_id) if isinstance(source_id, str) else None
    return found.group(1) if found else None


def is_pmc_article(url):
    """Whether `url` is the article page of a paper on PubMed Central, in either of its two forms."""
    parts = urlsplit(url)
    host = (parts.hostname or "").rstrip(".")
    return not _pdf_like(url) and not parts.path.rstrip("/").endswith("/pdf") and (
        (host == "pmc.ncbi.nlm.nih.gov" and parts.path.startswith("/articles/")) or (host == "www.ncbi.nlm.nih.gov" and parts.path.startswith("/pmc/articles/")))


def _copies(work):
    """`(kind, address, identity_key or None)` for the open copies of a work, in the order they are wanted: an arXiv paper, the article page on PubMed Central, then the PDF of a repository (never a
    repository's record page, which holds an abstract and not the work, and never a resolver's address)."""
    listed = work.get("locations")
    open_ones = [w for w in listed if isinstance(w, dict) and w.get("is_oa") is True] if isinstance(listed, list) else []
    arxiv, pmc, pdfs = [], [], []
    for place in open_ones:
        landing, pdf = _web(place.get("landing_page_url")), _web(place.get("pdf_url"))
        for url in (landing, pdf):
            ident = _arxiv_id(url)
            if ident:
                arxiv.append(("arxiv", f"https://arxiv.org/abs/{ident}", f"arxiv:{ident}"))
            elif url and is_pmc_article(url):
                pmc.append(("pmc", url, None))
        source = place.get("source")
        if pdf and not _arxiv_id(pdf) and isinstance(source, dict) and source.get("type") == "repository" and (urlsplit(pdf).hostname or "").rstrip(".").removeprefix("www.") not in RESOLVERS:
            pdfs.append(("pdf", pdf, None))
    return list(dict.fromkeys(arxiv + pmc + pdfs))


def copies(numbers, get):
    """The open copies of the works `numbers` (`W123`, at most 100) and their titles, as `{number: {"copies": [(kind, address, identity_key or None), ...], "title": text or None}}`, from one
    request that sends the numbers and nothing else of ours. The title is the work's `display_name`, cleaned as the search cleans it (`_title`). A work that the answer does not hold (merged or
    gone) is not a key. A refusal of the source is a `SourceRefused`."""
    if not isinstance(numbers, list) or not 1 <= len(numbers) <= BATCH or not all(work_number(f"openalex:{n}") for n in numbers):
        raise _refuse(f"copies takes 1 to {BATCH} work numbers")
    url = _url("/works", [("filter", "openalex:" + "|".join(numbers), ":,|"), ("per_page", str(len(numbers)), ""), ("select", "id,display_name,locations", ",")])
    found = {}
    for work in _results(_fetch(_get(get), url), len(numbers)):
        source_id = _source_id(work)
        if source_id is not None and source_id[len("openalex:"):] in numbers:
            if not isinstance(work.get("locations"), list):
                raise SourceRefused("the locations of a work are not a list")  # not "no copy": nothing is marked
            found[source_id[len("openalex:"):]] = {"copies": _copies(work), "title": _title(work).get("title")}
    return found


TITLES_BATCH = 20  # the works of one request for titles (`crawltitles`)


def titles(numbers, get):
    """The titles of the works `numbers` (`W123`, 1 to `TITLES_BATCH`), as `{number: text or None}`, from one request that sends the numbers and nothing else of ours and asks for each work's
    id and `display_name` only; the title is cleaned as the search cleans it (`title_of`). A work that the answer does not hold (merged or gone) is not a key. For a paper the crawl filed with no title
    (plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`). A refusal of the source is a `SourceRefused`."""
    if not isinstance(numbers, list) or not 1 <= len(numbers) <= TITLES_BATCH or not all(work_number(f"openalex:{n}") for n in numbers):
        raise _refuse(f"titles takes 1 to {TITLES_BATCH} work numbers")
    url = _url("/works", [("filter", "openalex:" + "|".join(numbers), ":,|"), ("per_page", str(len(numbers)), ""), ("select", "id,display_name", ",")])
    found = {}
    for work in _results(_fetch(_get(get), url), len(numbers)):
        source_id = _source_id(work)
        if source_id is not None and source_id[len("openalex:"):] in numbers:
            found[source_id[len("openalex:"):]] = title_of(work.get("display_name"))
    return found


# One named work, for a request of an agent (`crawlworks`). What the agent wrote goes into the address fully encoded, in the path or in the value of `search`, and never into a `filter`, where `,`, `|` and `:` have a meaning.
WORK_SELECT = "id,doi,display_name,locations"
TITLE_RESULTS = 25


def _described(work):
    """`{"number", "doi", "title", "copies", "addresses", "arxiv"}` of one work of an answer, or None if it has no work id: its DOI in lower case without the resolver, its title, the copies that may be taken as the work
    itself (an arXiv paper, the article page on PubMed Central, then the PDF of any open location that is not a resolver's address), every address of an open location, and the arXiv ids among them."""
    source_id = _source_id(work)
    if source_id is None:
        return None
    listed = work.get("locations")
    open_ones = [w for w in listed if isinstance(w, dict) and w.get("is_oa") is True] if isinstance(listed, list) else []
    arxiv, pmc, pdfs, addresses = [], [], [], []
    for place in open_ones:
        landing, pdf = _web(place.get("landing_page_url")), _web(place.get("pdf_url"))
        for url in (landing, pdf):
            if not url:
                continue
            addresses.append(url)
            ident = _arxiv_id(url)
            if ident:
                arxiv.append(("arxiv", f"https://arxiv.org/abs/{ident}", f"arxiv:{ident}"))
            elif is_pmc_article(url):
                pmc.append(("pmc", url, None))
        if pdf and not _arxiv_id(pdf) and (urlsplit(pdf).hostname or "").rstrip(".").removeprefix("www.") not in RESOLVERS:
            pdfs.append(("pdf", pdf, None))
    doi = work.get("doi")
    doi = doi.lower().removeprefix("https://doi.org/") if isinstance(doi, str) and doi.lower().startswith("https://doi.org/") else None
    title = work.get("display_name")
    return {"number": source_id[len("openalex:"):], "doi": doi, "title": title if isinstance(title, str) else None,
            "copies": list(dict.fromkeys(arxiv + pmc + pdfs)), "addresses": list(dict.fromkeys(addresses)),
            "arxiv": list(dict.fromkeys(c[2][len("arxiv:"):] for c in arxiv))}


def work_by_doi(doi, get):
    """The work whose DOI is `doi` (in lower case), as `_described` gives it, or None when OpenAlex has none or answers with a work of another DOI. A refusal of the source is a `SourceRefused`."""
    if not isinstance(doi, str) or not 1 <= len(doi) <= 300:
        raise _refuse("a DOI is a text of 1 to 300 characters")
    get = _get(get)
    absent = []

    def asked(url, headers=None, timeout=None):
        status, answered, body = get(url, headers=headers, timeout=timeout)
        if status == 404:           # this address says so of a DOI it does not know: an answer, and no refusal of the source
            absent.append(True)
            return 200, answered, b"{}"
        return status, answered, body

    data = _fetch(asked, _url(f"/works/doi:{quote(doi, safe='')}", [("select", WORK_SELECT, ",")]))
    if absent:
        return None
    found = _described(data)
    if found is None:
        raise SourceRefused("the answer is not a work")
    return found if found["doi"] == doi else None


def works_by_title(title, get):
    """The works that a search for `title` finds, as `_described` gives them (at most `TITLE_RESULTS`), open or not: the caller decides which titles are equal. A refusal of the source is a `SourceRefused`."""
    text = _query(title)
    url = _url("/works", [("search", text, ""), ("per_page", str(TITLE_RESULTS), ""), ("select", WORK_SELECT, ",")])
    found = [_described(work) for work in _results(_fetch(_get(get), url), TITLE_RESULTS)]
    return [work for work in found if work is not None]


def _references(get, number):
    data = _fetch(get, _url(f"/works/{number}", [("select", "id,referenced_works", ",")]))
    if data.get("id") != f"https://openalex.org/{number}":
        raise SourceRefused("the answer is about another work")
    refs = data.get("referenced_works", [])
    if not isinstance(refs, list):
        raise SourceRefused("the references are not a list")
    ids = []
    for ref in refs[: 10 * MAX_REFERENCES]:
        found = _WORK_ID.fullmatch(ref) if isinstance(ref, str) else None
        if found and found.group(1) not in ids:
            ids.append(found.group(1))
    return ids


def _ranked(items):
    """`items` in the ranking of the module's text, none of them the same work (or paper) as an earlier one."""
    chosen, keys = [], set()
    for item in sorted(items, key=lambda i: (-_count(i[2]), int(i[1]["source_id"][len("openalex:W"):]))):
        if {item[1]["source_id"], _key(item[1])} & keys:
            continue
        keys |= _names(item)
        chosen.append(item)
    return chosen


def _names(item):
    return {item[1]["source_id"], _key(item[1])}


def wander(kept, get, per_work, max_depth, seen=()):
    """The works that kept works cite and the works that cite them. `kept` is `[(source_id, depth), ...]` (what
    `crawlqueue.kept_sources` gives); a work at `max_depth` or deeper is not walked from, a source id that is not an OpenAlex work id is
    skipped, and a work is never taken that is one of the kept works or in `seen` (source ids) or already found.

    From each kept work at most `per_work` works are taken in all (the spec's `wander_per_work`, "works taken from one kept work"): the
    most cited first, one level deeper, with `found_from` the kept work, up to half of them (the odd place included) from the works it
    cites and the rest from the works that cite it, and a place that one side cannot fill passes to the other. A work whose only full
    text is a PDF takes a place and is returned as `rejected`. Two to five requests are made for a kept work (the work itself, none to
    three batches of its references, one for each 100 of the first 300 in the order OpenAlex lists them, and last who cites it, most
    cited first), and the strongest are chosen among the works looked at. A refusal is a `SourceRefused` whose `partial` holds what was found before it."""
    if not isinstance(kept, (list, tuple)) or not all(isinstance(k, (list, tuple)) and len(k) == 2 and type(k[1]) is int and k[1] >= 0
                                                       for k in kept):
        raise _refuse("kept is a list of (source_id, depth)")
    _int("per_work", per_work, 1, 20)
    _int("max_depth", max_depth, 0, 10)
    if not isinstance(seen, (set, frozenset, list, tuple)) or not all(isinstance(s, str) for s in seen):
        raise _refuse("seen is a set of source ids")
    get = _get(get)
    known = set(seen) | {k[0] for k in kept if isinstance(k[0], str) and _SOURCE_ID.fullmatch(k[0])}
    found, taken, done = {"candidates": [], "rejected": []}, set(), set()
    try:
        for source_id, depth in kept:
            matched = _SOURCE_ID.fullmatch(source_id) if isinstance(source_id, str) else None
            if not matched or depth >= max_depth or matched.group(1) in done:
                continue
            number = matched.group(1)
            done.add(number)
            origin = f"openalex:{number}"
            refs = [r for r in _references(get, number)[:MAX_REFERENCES] if f"openalex:{r}" not in known]
            cited = []
            for start in range(0, len(refs), BATCH):
                asked_for = refs[start:start + BATCH]
                url = _url("/works", [("filter", "openalex:" + "|".join(asked_for) + ",open_access.is_oa:true", ":,|"),
                                      ("per_page", str(BATCH), ""), ("select", SELECT, ",")])
                cited += _resolved(_results(_fetch(get, url), BATCH), known | taken, {f"openalex:{r}" for r in asked_for})
            cited = _ranked(cited)
            first = cited[: (per_work + 1) // 2]
            _keep(first, found, taken, origin, depth + 1)  # kept at once, so that a refusal on the next request still carries them
            asked = min(BATCH, per_work + INCOMING_MARGIN)
            url = _url("/works", [("filter", f"cites:{number},open_access.is_oa:true", ":,|"), ("sort", "cited_by_count:desc", ":"),
                                  ("per_page", str(asked), ""), ("select", SELECT, ",")])
            second = _ranked(_resolved(_results(_fetch(get, url), asked), known | taken))[: per_work - len(first)]
            _keep(second, found, taken, origin, depth + 1)
            more = [i for i in cited[len(first):] if not _names(i) & taken][: per_work - len(first) - len(second)]
            _keep(more, found, taken, origin, depth + 1)
    except SourceRefused as refused:
        refused.partial = found
        raise
    return found
