"""GitHub's repository search as a source of candidates for the unattended crawl (`docs/specs/population.md`, "Discovery"; plan
`2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`, increment C).

`search` turns a query into candidate repositories through GitHub's REST search (`GET https://api.github.com/search/repositories`), through a
`get(url, headers=None, timeout=None) -> (status, headers, body)` function that the caller gives. GitHub's documentation (read on 2026-12-08; the
pages and their hashes are in the plan's Result) says:

- Without a key, **10 search requests a minute**; at most 100 results a page and 1,000 for a search. The pause between requests is the caller's
  (`discover.fill`, with the plan's `gap_github_s`).
- A query is at most 256 characters, not counting operators or qualifiers, with at most five `AND`, `OR` or `NOT`; anything else is a 422
  ("Validation failed"). **Every word must match**, so a long query finds nothing (the plan measured 0 results for every topic's full query).
- Forks are left out unless the query asks for them; `archived:false`, `stars:>=N` and `is:public` are qualifiers; `size` is in KB. An
  authenticated search also returns the private repositories the key can read, which `is:public` leaves out.
- Every request must carry a valid `User-Agent`. The crawl's is the generic one of every source (no name of the owner leaves the machine); the policy
  the caller gives sets it, and the `Accept` header, so this module sets no header of its own.

What it does:

- **Only plain content words go into the search.** The query is cut into its letters and digits, a fixed list of stop words is dropped in any case
  (it holds `and`, `or` and `not`, so no operator can remain), and the first `words` words are kept; the only qualifiers are this source's own
  (`archived:false`, `stars:>=N`, `is:public`). A model's `user:`, `repo:`, `language:`, `-word`, quotation marks or parentheses are plain words or nothing.
  A query with no content word costs no request.
- **Only six fields of each repository are read**: `full_name`, `fork`, `archived`, `stargazers_count`, `size`, and whether `description` is a
  non-empty text (its text is never read or kept). The address is `https://github.com/` and the `full_name`, kept only if `webaddr.canon_address`
  leaves it unchanged and `capture_repo.root` gives back the same owner and name. `html_url` and every other field are never read.
- **A repository below the floor is counted, never returned**: a fork, an archived one, one with no description, fewer stars than the floor, or a
  `size` over the size bound is counted by reason in `skipped` and appears neither among the candidates nor among the rejected rows (discovery
  queues rejected rows when PDFs are on, and keeps them as permanent seen rows otherwise).
- **A refusal is never worked round and nothing is retried.** A 403 or a 429, an answer that is not what was expected, or an error of the caller's
  function is a `SourceRefused`, which turns the source off for the day. A 422 is a `QuerySkipped`: that query only is skipped, and counted.

The answer is read as `srcopenalex` reads one: strict JSON, at most 2,000,000 bytes, a refusal that holds a fixed reason and none of the
server's words."""

import re
import unicodedata
from urllib.parse import quote

from . import KbError, capture_repo, srcopenalex, webaddr

SOURCE = "github"
API = "https://api.github.com/search/repositories"
MAX_LIMIT = 100        # `per_page`
MAX_DEPTH = 1_000      # the results a search reaches
MIN_WORDS, MAX_WORDS = 2, 6
MAX_STARS = 1_000_000
MAX_SIZE_KB = 10 ** 9
MAX_QUERY = 256        # GitHub's own limit on a query's text, without the qualifiers
_WORDS = re.compile(r"[^\W_]+")
# words that carry no subject, and GitHub's three operators, in lower case; a word is compared in its NFKC form, case folded, so a fullwidth
# or bold OR is dropped too
STOP = frozenset({"a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "in", "including", "into", "is", "its", "not", "of", "on",
                  "or", "such", "that", "the", "their", "this", "to", "using", "via", "vs", "what", "with"})


class SourceRefused(srcopenalex.SourceRefused):
    """GitHub refused, answered something that is not what was expected, or could not be asked: the same refusal as every source raises
    (a caller catches `srcopenalex.SourceRefused`), named for this source."""

    def __init__(self, reason, partial=None):
        super().__init__(reason, partial)
        self.args = (f"GitHub: {self.reason}",)


class QuerySkipped(KbError):
    """GitHub could not read this query (a 422): the query is skipped and counted, and the source stays on."""


def _refuse(message):
    return KbError(f"the GitHub source: {message}")


def words_of(query, words):
    """The content words of `query` that go into the search: letters and digits only, stop words dropped in any case and any form of their
    letters, the first `words`."""
    if not isinstance(query, str) or len(query) > 1000:
        raise _refuse("a query is a text of at most 1000 characters")
    return [w for w in _WORDS.findall(query) if unicodedata.normalize("NFKC", w).casefold() not in STOP][:words]


def _address(kept, min_stars, limit, page):
    text = " ".join(kept + ["archived:false", f"stars:>={min_stars}", "is:public"])   # public only: with the owner's key GitHub would also search the private repositories it can read
    return API + "?" + "&".join(f"{key}={quote(value, safe='')}" for key, value in
                                [("q", text), ("per_page", str(limit))] + ([("page", str(page))] if page > 1 else []))


def _fit(kept, min_stars, limit, page):
    """The words cut, last word first, until their text is within GitHub's 256 characters and the address within the client's 2,048: a query
    in a script with no spaces is one long word, and an address the client refuses would end the source for the day, not skip one query."""
    kept = list(kept)
    while kept and (len(" ".join(kept)) > MAX_QUERY or len(_address(kept, min_stars, limit, page)) > webaddr.MAX_ADDRESS):
        if len(kept) > 1:
            kept.pop()
        else:
            kept[0] = kept[0][:-1]
            if not kept[0]:
                kept = []
    return kept


def _described(value):
    """Whether a description holds a visible character: white space, controls, invisible format characters such as U+200B, combining marks
    alone and the blank fillers (the Hangul fillers, the braille blank) do not count."""
    return isinstance(value, str) and any(unicodedata.category(c)[0] not in "CZM" and c not in _BLANK for c in value)


_BLANK = frozenset("ᅟᅠ⠀ㅤﾠ")


def _whole(value, low, high):
    return type(value) is int and low <= value <= high


def search(query, get, limit, page=1, *, min_stars, max_size_kb, words=3):
    """Candidate repositories for a search of GitHub, at most `limit` (1 to 100) in one request, from page `page` of the results.

    Returns `{"candidates": [...], "rejected": [], "skipped": {reason: n}}`, each candidate a row for `crawlqueue.enqueue` with `source`
    `github` and the repository's root address. A query with no content word returns the same, empty, with no request. A refusal of the
    source is a `SourceRefused`; a query GitHub cannot read is a `QuerySkipped`; a wrong argument is a `KbError` and costs no request."""
    if not _whole(limit, 1, MAX_LIMIT):
        raise _refuse(f"limit must be a whole number from 1 to {MAX_LIMIT}")
    if not _whole(page, 1, MAX_DEPTH) or page * limit > MAX_DEPTH:
        raise _refuse(f"page must be a whole number from 1 that reaches no further than result {MAX_DEPTH}")
    if not _whole(words, MIN_WORDS, MAX_WORDS):
        raise _refuse(f"words must be a whole number from {MIN_WORDS} to {MAX_WORDS}")
    if not _whole(min_stars, 0, MAX_STARS):
        raise _refuse("min_stars must be a whole number from 0")
    if not _whole(max_size_kb, 1, MAX_SIZE_KB):
        raise _refuse("max_size_kb must be a whole number from 1")
    if not callable(get):
        raise _refuse("get is a function of the address")
    kept = _fit(words_of(query, words), min_stars, limit, page)
    empty = {"candidates": [], "rejected": [], "skipped": {}}
    if not kept:
        return empty
    url = _address(kept, min_stars, limit, page)
    try:
        answer = get(url, timeout=srcopenalex.TIMEOUT)
    except srcopenalex.SourceRefused as refused:
        raise SourceRefused(refused.reason) from None
    except KbError:
        raise SourceRefused("the request was refused or failed") from None
    if not (isinstance(answer, tuple) and len(answer) == 3):
        raise SourceRefused("the answer is not a status, headers and a body")
    status = answer[0]
    if type(status) is int and status == 422:
        raise QuerySkipped("GitHub could not read the query")
    if type(status) is int and status in (403, 429):
        raise SourceRefused(f"status {status}")
    try:
        data = srcopenalex._fetch(lambda _url, headers=None, timeout=None: answer, url)   # the strict reading of `srcopenalex`
    except srcopenalex.SourceRefused as refused:
        raise SourceRefused(refused.reason) from None
    items = data.get("items")
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise SourceRefused("the answer has no list of repositories")
    if len(items) > limit:
        raise SourceRefused("the answer has more repositories than were asked for")
    candidates, seen, skipped = [], set(), {}

    def skip(reason):
        skipped[reason] = skipped.get(reason, 0) + 1

    for item in items:
        name, fork, archived, stars, size = (item.get(k) for k in ("full_name", "fork", "archived", "stargazers_count", "size"))
        if not isinstance(name, str) or type(fork) is not bool or type(archived) is not bool or not _whole(stars, 0, 10 ** 9) or not _whole(size, 0, 10 ** 12):
            skip("unreadable")
            continue
        address = "https://github.com/" + name
        found = capture_repo.root(address)     # which also requires the canonical form (`webaddr.canon_address` leaves it unchanged)
        if found is None or "/".join(found) != name:
            skip("not a repository root")
            continue
        description = item.get("description")
        if fork:
            skip("fork")
        elif archived:
            skip("archived")
        elif not _described(description):
            skip("no description")
        elif stars < min_stars:
            skip("under the star floor")
        elif size > max_size_kb:
            skip("over the size bound")
        elif name.lower() in seen:
            skip("repeated")
        else:
            seen.add(name.lower())
            candidates.append({"address": address, "source": SOURCE, "found_from": " ".join(kept), "depth": 0})
    return {"candidates": candidates, "rejected": [], "skipped": skipped}
