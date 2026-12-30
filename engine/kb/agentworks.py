"""The requests of agents for one specific work, within a bound (`docs/specs/crawl-topics.md`, "Requests for a work"; the decision
`2026-12-17-agents-ask-for-a-specific-work-within-a-bound`; the plan `2026-12-17-let-an-agent-ask-for-one-specific-paper`).

An agent names a work by its arXiv id, its DOI or its title, or names a source by its address (the decision
`2026-12-24-agents-may-ask-for-a-source-by-its-address`; the plan `2026-12-24-let-an-agent-ask-for-a-source-by-its-address`): an address
is checked when it is added by `admit`, which `command` builds from the approved crawl plan and which makes no request, and an arXiv or
`doi.org` address is stored as a request by arXiv id or by DOI. One SQLite file in the index root holds the requests, outside what the crawl
approval's digest covers, so that asking does not stop the crawl:

    crawl/agent-works.sqlite
      requests   one row per request ever made: its id (random, so that no id is used twice, also not after the file is moved aside),
                 what it names a work by and the value as it is stored, its key (what two requests are compared by), the project and the
                 reason, when it was added, when the owner removed it (or null), and, once the crawl has ended it (or the owner
                 has linked a book to it, `link`), when, with the book that holds the work or one reason of `ENDED`

**States.** A request is open from its add until the crawl ends it or the owner removes it. The crawl ends it once: with the id of an
available book, or with a reason from a fixed list, so that no text a server chose is kept here or shown to an agent. The owner may link a
book to a request that is open or that ended with a reason (`link`; the plan
`2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request`): it is then available with that book from the time of the link, and
the earlier reason and its time are not kept.

**The bound.** An add is refused when `requests_open` requests are open, when the same work is already asked for under the same kind of
name, and when the owner removed that request.

What an agent writes is checked when it is stored (`check`) and again when the store is read, since a title or a DOI is later sent to
OpenAlex. Every write is one transaction (`BEGIN IMMEDIATE`) on a file that is not a link and that no one but its owner can write, so two
adds at once cannot both take the last place. Times are whole seconds since the epoch, in UTC."""

import datetime
import os
import re
import secrets
import sqlite3
import unicodedata
import urllib.parse
from contextlib import closing

from . import KbError, agenttopics, capture_arxiv, textutil

FILE = os.path.join("crawl", "agent-works.sqlite")
FORMAT = 1
KINDS = ("arxiv", "doi", "title", "address")
MAX_ADDRESS = 1000       # an address as stored, in its canonical form (the decision's limit)
DOI_HOSTS = ("doi.org", "dx.doi.org", "www.doi.org")
MAX_ARXIV_ID = 40        # as `fetchers.arxiv.MAX_ARXIV_ID`: a legacy id has no length of its own
MAX_DOI = 200
MAX_SEARCH = 1500        # a title as it stands in a search address, percent-encoded: with the rest of the address and the owner's key it stays under `webaddr.MAX_ADDRESS`
MAX_TIME = 253402300800  # the first second of the year 10000, which no stamp can show
MAX_ROWS = 100_000      # requests ever made: far past use, and keeps a read bounded
# Why a request will not come. The whole list: an agent is shown these words and no others.
ENDED = ("no open copy", "no single work has this title", "no such work at the source", "the site refused", "the address is blocked",
         "the fetch failed", "PDF files are not taken", "the file is too large", "the file could not be used", "held for the owner",
         "could not be given a card", "rejected earlier")
# What an open request waits for. The whole list, likewise.
WAITING = ("its turn", "the day's lookups", "the day's request fetches", "the site", "room in the queue or in the library",
           "a source that is off today", "its card")
TURN = WAITING[0]

# A DOI is a prefix of `10.` and digits, a slash and a suffix. Printable ASCII only: it is sent out in an address.
_DOI = re.compile(r"10\.[0-9]{4,9}/[!-~]+")
_DOI_REFUSED = re.compile(r"@|://")      # an email address or an address in a new request for a DOI: refused when it is added (`add`)
_ID = re.compile(r"[0-9a-f]{16}")
_BOOK = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,119}")

_SCHEMA = (
    "CREATE TABLE requests (seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE, kind TEXT NOT NULL, asked TEXT NOT NULL, key TEXT NOT NULL, "
    "project TEXT NOT NULL, reason TEXT NOT NULL, added INTEGER NOT NULL, removed INTEGER, ended_at INTEGER, ended TEXT, book TEXT)",
)
_COLUMNS = ["seq", "id", "kind", "asked", "key", "project", "reason", "added", "removed", "ended_at", "ended", "book"]
_OTHER_SHAPE = "the store of requests for works is not one this engine writes: move it aside and ask again"


def path_of(index_root):
    return os.path.join(os.fspath(index_root), FILE)


def _stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seconds(now):
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("the time is a datetime with a time zone")
    return int(now.timestamp())


def title_key(text):
    """A title without case, spacing or punctuation, compatibility forms folded: what two titles are compared by, here and against what
    OpenAlex answers and what the books are called. Accents stay, and so do `+` and `#`, which tell `C++` and `C#` from `C`."""
    text = unicodedata.normalize("NFC", unicodedata.normalize("NFKC", str(text)).casefold())
    return "".join(c for c in text if c.isalnum() or c in "+#" or unicodedata.category(c).startswith("M"))


def _settled(read, raw):
    """`read(raw)`, read again until it no longer changes: a check normalises and then removes hidden characters, which can leave a
    letter and its accent next to each other for the next reading to compose, and what is stored must pass its own check."""
    text = read(raw)
    for _ in range(4):
        again = read(text)
        if again == text:
            return text
        text = again
    raise KbError("the text does not settle into one form: write it plainly")


def check(kind, raw):
    """`(asked, key)`: the value as it is stored and what two requests are compared by, or a refusal that says why without repeating
    the value."""
    if kind == "arxiv":
        refusal = "not an arXiv id: give one like 2101.00001 or cs/0112017, and no address"
        if not isinstance(raw, str) or len(raw) > MAX_ARXIV_ID + 16:
            raise KbError(refusal)
        try:
            paper = capture_arxiv.parse_id(raw)[0]      # without its version: the crawl takes the latest
        except KbError:
            raise KbError(refusal) from None
        if len(paper) > MAX_ARXIV_ID:
            raise KbError(refusal)
        return paper, paper
    if kind == "doi":
        if not isinstance(raw, str) or len(raw) > MAX_DOI or not _DOI.fullmatch(raw):
            raise KbError(f"not a DOI: give one like 10.1234/abc.56, of at most {MAX_DOI} characters, with no address or prefix before it")
        doi = raw.lower()                               # a DOI is the same in any case
        return doi, doi
    if kind == "title":
        try:
            title = _settled(agenttopics.check_topic, raw)   # the text checks of a topic, and its length
        except KbError as e:
            raise KbError(str(e).replace("a topic", "a title").replace("the topic", "the title").replace(": name a field in general words", "")) from None
        key = title_key(title)
        if not key:
            raise KbError("a title holds at least one letter or digit")
        return title, key
    if kind == "address":
        return _address(raw)
    raise KbError("a work is asked for by its arXiv id, its DOI or its title, or a source by its address")


def _address(raw):
    """`(asked, key)` of an address: its canonical form (`webaddr.canon_address`, which gives a stored value back unchanged), of at most
    `MAX_ADDRESS` characters; the key is that form, except for a GitHub repository root, whose key is the one its book is filed under (in
    lower case). It reads no file and makes no request, and a refusal never repeats the address."""
    from . import capture_repo, webaddr
    if not isinstance(raw, str):
        raise KbError("an address is text")
    asked = webaddr.canon_address(raw)
    if len(asked) > MAX_ADDRESS:
        raise KbError(f"the address is over {MAX_ADDRESS:,} characters once canonical")
    repo = capture_repo.root(asked)
    return asked, capture_repo.repository_key(*repo) if repo else asked


def _compared_path(path):
    """A canonical path as it is compared, never stored or fetched (the plan
    `2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address`, increment C): each escape of a character that
    `webaddr` keeps safe in a path (`.` and `/` among them) decoded, the dot segments removed again as RFC 3986 reads them, then each run
    of `/` made one, so that a spelling with `%2E`, `%2F` or `//` is the path it spells."""
    import re
    from . import webaddr

    def decoded(match):
        char = chr(int(match.group(1), 16))
        return char if char in webaddr._PATH_SAFE else match.group(0)

    return re.sub(r"/+", "/", webaddr._dot_segments(re.sub(r"%([0-9A-Fa-f]{2})", decoded, path)))


def _utf8_decoded(path):
    """`path` with each escaped character that is valid UTF-8 decoded, wherever it stands in a run of escapes; a byte that is not part of
    valid UTF-8 is kept escaped, in upper case, so an invalid byte in front cannot keep a valid letter after it escaped."""
    import re

    def decoded(match):
        raw = bytes(int(h, 16) for h in re.findall(r"%([0-9A-Fa-f]{2})", match.group(0)))
        text = raw.decode("utf-8", errors="surrogateescape")
        return "".join(f"%{ord(c) - 0xDC00:02X}" if 0xDC80 <= ord(c) <= 0xDCFF else c for c in text)

    return re.sub(r"(?:%[0-9A-Fa-f]{2})+", decoded, path)


def loose(address):
    """The loose form of a canonical address, used only to compare it with an address the owner removed (the plans
    `2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address` and
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment A): no scheme, the host in lower case with no leading
    `www.`, and the path with each escaped character that is valid UTF-8 decoded (`_utf8_decoded`), in its NFKC form, case-folded and with each `\\` read
    as `/`, then as it is compared (`_compared_path`: each escape of a character kept safe in a path decoded, dot segments removed, runs
    of `/` made one), with no trailing `/`, and no query (a canonical address has no fragment). It is never stored or fetched, so it may
    take as one more spellings than a server would: that can only hold more requests for the owner."""
    import unicodedata
    from urllib.parse import urlsplit
    parts = urlsplit(address)
    host = (parts.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", _utf8_decoded(parts.path)).casefold()).replace("\\", "/")   # again after the fold, as `title_key` does
    path = _compared_path(path).lower().rstrip("/")
    return host + path


def github_root(address):
    """The `https` root of an address on `github.com` or `www.github.com`, by `http` or `https`, whose path is exactly
    `/<owner>/<repo>` (a trailing `/` aside), whatever its query, the path read as it is compared (`_compared_path`); None for any other. The root is the one the repository fetcher claims,
    with no trailing `/`. The address is put in its canonical form first, so a redirect hop as a server wrote it is judged as the crawl
    would fetch it; one with no canonical form is None."""
    from urllib.parse import urlsplit
    from . import capture_repo, webaddr
    try:
        parts = urlsplit(webaddr.canon_address(address))
        host = (parts.hostname or "").lower()
    except (KbError, ValueError):
        return None
    if parts.scheme not in ("http", "https") or host not in ("github.com", "www.github.com"):
        return None
    https = "https://github.com" + _compared_path(parts.path).rstrip("/")
    return https if capture_repo.root(https) else None


def _routed(address):
    """`(kind, value)`: an address the arXiv fetcher claims names the paper, and a `doi.org` address names its DOI; any other stays an
    address. A `doi.org` address that holds no DOI is refused. A GitHub repository root written with `http` or the host `www.github.com`
    is the `https` root, which the repository fetcher claims and its book is filed under, and so is a root with a query (`github_root`).
    The arXiv fetcher is asked about the address with its path as it is compared (`_compared_path`), so that an escaped spelling of a
    paper's address names the paper; the DOI is read from the whole path decoded, nothing collapsed, and a path that decoded holds a `.`
    or `..` segment holds no DOI (a server would read those away) (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`,
    increment A)."""
    from urllib.parse import unquote, urlsplit, urlunsplit
    from .fetchers import arxiv
    parts = urlsplit(address)
    paper = arxiv.arxiv_id(urlunsplit(parts._replace(path=_compared_path(parts.path))))
    if paper is not None:
        return "arxiv", paper
    root = github_root(address)
    if root is not None:
        return "address", root
    if parts.hostname in DOI_HOSTS:
        doi = unquote(parts.path[1:])
        if (parts.query or parts.fragment or not _DOI.fullmatch(doi)
                or any(segment in (".", "..") for segment in doi.split("/"))):      # an escaped dot segment: a server would read it away
            raise KbError("a doi.org address that holds no DOI: give the DOI itself, or the address of the work's own page")
        return "doi", doi
    return "address", address


def _work_of(kind, key):
    """What two requests are of the same work by: the kind of name and its key, except that the DOI arXiv gives a paper, with or
    without a version, is that paper's id."""
    if kind == "doi" and key.startswith("10.48550/arxiv."):
        try:
            return "arxiv", capture_arxiv.parse_id(key[len("10.48550/arxiv."):])[0]
        except KbError:
            pass
    return kind, key.lower() if kind == "arxiv" else key


def _check_bound(bound):
    keys = ("requests_per_day", "request_lookups_per_day", "requests_open")
    if not isinstance(bound, dict) or set(bound) != set(keys) or not all(type(v) is int and v >= 1 for v in bound.values()):
        raise KbError("the bound is " + ", ".join(keys) + ", each a whole number from 1")
    return bound


def _field(raw, name, limit):
    return _settled(lambda text: agenttopics._check_field(text, name, limit), raw)


def _connect(index_root, create):
    path = path_of(index_root)
    if os.path.islink(path):
        raise KbError("the store of requests for works is a link, which is not followed")
    made = False
    if not os.path.lexists(path):
        if not create:
            return None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        except FileExistsError:        # another writer made it first: it is checked as any file that exists
            pass
        else:
            os.close(fd)
            made = True
    if os.path.islink(path) or not os.path.isfile(path):
        raise KbError("the store of requests for works is not a plain file")
    if made:
        os.chmod(path, 0o600, follow_symlinks=False)
    else:
        st = os.stat(path, follow_symlinks=False)
        if st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise KbError("the store of requests for works belongs to someone else or can be written by someone other than its owner, so it is not used")
        if create and st.st_mode & 0o077:
            os.chmod(path, st.st_mode & 0o700, follow_symlinks=False)     # no one else reads it either
    try:
        if create:
            return sqlite3.connect(path, timeout=30, isolation_level=None)
        return sqlite3.connect("file:" + urllib.parse.quote(path) + "?mode=ro", uri=True, timeout=30, isolation_level=None)
    except sqlite3.Error as e:
        raise KbError(f"the store of requests for works cannot be opened ({e})") from None


def _shape(conn):
    """'empty' for a new file, 'ok' for one of this shape; anything else is a refusal."""
    objects = conn.execute("SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if not objects and version == 0:
        return "empty"
    if version != FORMAT or objects != [("table", "requests")]:
        raise KbError(_OTHER_SHAPE)
    info = conn.execute("PRAGMA table_info(requests)").fetchall()
    if [r[1] for r in info] != _COLUMNS or not (info[0][2].upper() == "INTEGER" and info[0][5] == 1):
        raise KbError(_OTHER_SHAPE)        # the first column is the table's key, so no two rows share one
    return "ok"


def _judged(row):
    """`"ok"` for a row this engine would write, `"drifted"` for one that passes every check but that `check` now gives another
    `(asked, key)` than the one stored, or that a request by address would now route to another kind (as after a change of the canonical
    form or of the routing, or a value changed by hand), and `"bad"` for any other (the plan
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment B). The store cannot prove that a drifted row was ever valid, so
    one is never served."""
    _seq, ident, kind, asked, key, project, reason, added, removed, ended_at, ended, book = row
    if not isinstance(ident, str) or not _ID.fullmatch(ident) or type(added) is not int or not 0 <= added < MAX_TIME:
        return "bad"
    for t in (removed, ended_at):
        if t is not None and (type(t) is not int or not 0 <= t < MAX_TIME):
            return "bad"
    if ended_at is None:
        if ended is not None or book is not None:
            return "bad"
    elif (ended is None) == (book is None):
        return "bad"
    if ended is not None and ended not in ENDED:
        return "bad"
    if book is not None and (not isinstance(book, str) or not _BOOK.fullmatch(book)):
        return "bad"
    if not isinstance(kind, str) or not isinstance(asked, str) or not isinstance(key, str):
        return "bad"
    try:
        if _field(project, "project", agenttopics.MAX_PROJECT) != project or _field(reason, "reason", agenttopics.MAX_REASON) != reason:
            return "bad"
        now = check(kind, asked)
    except KbError:
        return "bad"
    if now != (asked, key):
        return "drifted"
    if kind == "address":
        try:
            if _routed(asked) != ("address", asked):
                return "drifted"            # an address that a request by address would now store as a paper, a DOI or another root
        except KbError:
            return "drifted"
    return "ok"


def _valid(row):
    return _judged(row) == "ok"


def _rows(conn, drifted=False):
    """Every row, oldest first, each checked: a store that holds one this engine would not have written is not used. A drifted row
    (`_judged`) that the owner removed is kept, since its veto must stand (`removed_loose` and `add` read it by both forms); any other drifted
    row is left out, so it is never served, listed for an agent or counted, unless `drifted` (the owner's removal, which finds it by id)."""
    rows = conn.execute("SELECT " + ", ".join(_COLUMNS) + " FROM requests ORDER BY seq LIMIT ?", (MAX_ROWS + 1,)).fetchall()
    if len(rows) > MAX_ROWS:
        raise KbError(_OTHER_SHAPE)
    judged = [(r, _judged(r)) for r in rows]
    if any(j == "bad" for _r, j in judged):
        raise KbError(_OTHER_SHAPE)
    return [r for r, j in judged if j == "ok" or drifted or r[8] is not None]


def _forms(row):
    """The `(kind, key)` and the asked value a row is compared by: its stored ones, and for a drifted row also the ones `check` and the
    routing now give, so that a drifted removed row vetoes by both."""
    kinds = {(row[2], row[4], row[3])}
    if _judged(row) == "drifted":
        try:
            asked, key = check(row[2], row[3])
            kinds.add((row[2], key, asked))
        except KbError:
            return kinds
        if row[2] == "address":
            for value in {row[3], asked}:             # the stored address and the one `check` reads it to now, each routed
                try:
                    kind, routed = _routed(value)
                    again, again_key = check(kind, routed)
                except KbError:
                    continue
                kinds.add((kind, again_key, again))
                kinds.add(("address", value, value))
    return kinds


def skipped(index_root):
    """The ids of the drifted rows left out of every read (`_rows`), oldest first; a removed one is not among them."""
    try:
        conn = _connect(index_root, create=False)
        if conn is None:
            return []
        with closing(conn):
            conn.execute("BEGIN")
            try:
                if _shape(conn) == "empty":
                    return []
                return [r[1] for r in _rows(conn, drifted=True) if r[8] is None and _judged(r) == "drifted"]
            finally:
                conn.execute("ROLLBACK")
    except sqlite3.Error as e:
        raise KbError(f"the store of requests for works cannot be read ({e})") from None


def _write(index_root, act, drifted=False):
    """Run `act(conn, rows)` in one immediate transaction, the file made if it is new. A failure leaves the store as it was. `drifted`
    gives `act` the drifted rows too (`_rows`)."""
    conn = _connect(index_root, create=True)
    with closing(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            if _shape(conn) == "empty":
                for statement in _SCHEMA:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
            result = act(conn, _rows(conn, drifted))
            conn.execute("COMMIT")
            return result
        except sqlite3.Error as e:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise KbError(f"the store of requests for works cannot be used ({e})") from None
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise


def _read(index_root):
    """Every row of the store, read only; a missing store has none and is not made."""
    try:
        conn = _connect(index_root, create=False)
        if conn is None:
            return []
        with closing(conn):
            conn.execute("BEGIN")                    # one snapshot: the shape check and the read see the same file
            try:
                return [] if _shape(conn) == "empty" else _rows(conn)
            finally:
                conn.execute("ROLLBACK")
    except sqlite3.Error as e:
        raise KbError(f"the store of requests for works cannot be read ({e})") from None


def _is_open(row):
    return row[8] is None and row[9] is None


def add(index_root, *, kind, value, reason, project, bound, now, admit=None):
    """Ask for one work, open from now. Returns the request's id, what it asks for and when it was made. A request by address is checked by
    `admit` (of `admitter`) before it is routed, and without one it is refused."""
    given = None                                  # the canonical address an address request was given as, before it is routed
    if kind == "address":
        if admit is None:
            raise KbError("a request by address is checked against the approved crawl plan, and none was given")
        address = check("address", value)[0]
        admit(address)
        given = address
        kind, value = _routed(address)
    asked, key = check(kind, value)
    if kind == "doi" and _DOI_REFUSED.search(asked):                                  # (here and not in `check`: a row stored before the rule is still read)
        raise KbError("not a DOI: a DOI holds no email address, no @ and no address with ://")
    if kind == "title" and len(urllib.parse.quote(asked, safe="")) > MAX_SEARCH:       # (here and not in `check`, which also judges what is already stored)
        raise KbError("the title is too long to search for: give the start of it, or the work's DOI or arXiv id")
    reason = _field(reason, "reason", agenttopics.MAX_REASON)
    project = _field(project, "project", agenttopics.MAX_PROJECT)
    bound = _check_bound(bound)
    t = _seconds(now)

    def act(conn, rows):
        work = _work_of(kind, key)
        same = [r for r in rows if any(_work_of(k, v) == work for k, v, _a in _forms(r))]     # a drifted removed row vetoes by both forms
        if given is not None:                     # a variant of a removed address is the owner's removal too, whatever the address is routed to
            near = {loose(given), loose(asked)} if kind == "address" else {loose(given)}
            same += [r for r in rows if r[8] is not None and any(k == "address" and loose(a) in near for k, _v, a in _forms(r))]
        if any(r[8] is not None for r in same):
            raise KbError("the owner removed a request for this work: only the owner can ask for it again")
        if any(_is_open(r) for r in same):
            raise KbError("a request for this work is already open")
        opened = sum(1 for r in rows if _is_open(r))
        if opened >= bound["requests_open"]:
            raise KbError(f"at most {bound['requests_open']} requests for works are open at once and {opened} are open: try again when one has ended")
        if len(rows) >= MAX_ROWS:
            raise KbError("the store of requests for works is full: the owner can move it aside")
        ident = secrets.token_hex(8)
        conn.execute("INSERT INTO requests (id, kind, asked, key, project, reason, added) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (ident, kind, asked, key, project, reason, t))
        return {"id": ident, "by": kind, "asked": asked, "added": _stamp(t)}

    return _write(index_root, act)


LOCAL_SUFFIXES = (".localhost", ".local", ".internal")      # names that are never public, as the helper's (`package/kb/helper/kb`)
BLOCKED = "the address is blocked by the owner's blacklist or a public list"
PRIVATE = "the address is on a private network, or its host is a name that is never public"
IPV6 = "the crawl takes no IPv6 address as a host: give the address by its name"


def admitter(plan, index_root, *, registry=None, now=None):
    """The check of a new request by address under a crawl plan, as `add` takes it: the owner's blacklist, the stored public lists and the
    kept URLhaus URLs (`capture_any.load_matcher`, the crawl's own matcher, with no request); a host given as an IP address that is not
    public, any IPv6 address (the queue takes a site only by a name or an IPv4 address), and a name that is never public (the name is not
    resolved here: the crawl's policy refuses a private answer at fetch time); and
    a fetcher of the registry that takes it under the plan's limits (`capture_any.limits`, with none of the crawl's probes of memory) and,
    for one that waits to be named, is named in the plan's `fetchers` key, so a held host, an arXiv address with PDFs off and a repository
    root with repositories off are refused. It makes no request, and a refusal
    never repeats the address."""
    import ipaddress
    from urllib.parse import urlsplit
    from . import capture_any, capture_url, fetchers
    from .fetchers import github_repo
    matcher = capture_any.load_matcher(plan, index_root, now)
    limits = capture_any.limits(pdf_mb=plan["pdf_max_mb"], text_kb=plan["text_max_kb"], repo_mb=plan["repo_max_mb"])

    def admit(address):
        target = github_root(address) or address        # a root written with http, www, a query or escapes is judged as the https root it is stored as
        if matcher.blocked(address) or (target != address and matcher.blocked(target)):
            raise KbError(BLOCKED)
        host = urlsplit(address).hostname or ""
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        if ip is not None and not capture_url.is_public(ip):
            raise KbError(PRIVATE)
        if ip is not None and ip.version == 6:           # the queue takes a site only by a name or an IPv4 address: it would hold a place in `requests_open` for ever
            raise KbError(IPV6)
        if ip is None and ("." not in host or host == "localhost" or host.endswith(LOCAL_SUFFIXES)):
            raise KbError(PRIVATE)
        fetcher, _claim, prepared = fetchers.choose(target, fetchers.gated(lambda f, c: f.prepare(limits, {}, False), plan.get("fetchers")), registry)
        if fetcher is None or isinstance(prepared, fetchers.Rejected):
            raise KbError("no fetcher takes this address under the approved crawl plan" + (f": {prepared.reason}" if prepared is not None else ""))
        if fetcher.general and github_repo.FETCHER.claim(target) is not None:
            raise KbError("repositories are not taken under the approved crawl plan, and a repository's root would be taken as a page")
    return admit


def _named(rows, request):
    row = next((r for r in rows if r[1] == request), None)
    if row is None:
        raise KbError("there is no request of that id")
    return row


def remove(index_root, *, request, now):
    """The owner's: the crawl does nothing more for the request. Its record stays, and an agent cannot ask for the work again by the
    same name."""
    t = _seconds(now)

    def act(conn, rows):
        row = _named(rows, request)
        if row[8] is not None:
            raise KbError("the request was removed already")
        conn.execute("UPDATE requests SET removed = ? WHERE seq = ?", (t, row[0]))
        return {"id": row[1], "removed": _stamp(t)}

    return _write(index_root, act, drifted=True)      # the owner can remove a drifted request by its id


def finish(index_root, *, request, now, reason=None, book=None):
    """The crawl's: the request has ended, with the id of the book that holds the work or with one reason of `ENDED`."""
    if (reason is None) == (book is None):
        raise KbError("a request ends with a book or with a reason")
    if reason is not None and reason not in ENDED:
        raise KbError("the reason a request ended is one of the fixed list")
    if book is not None and (not isinstance(book, str) or not _BOOK.fullmatch(book)):
        raise KbError("a book is named by its id")
    t = _seconds(now)

    def act(conn, rows):
        row = _named(rows, request)
        if not _is_open(row):
            raise KbError("only an open request is ended")
        conn.execute("UPDATE requests SET ended_at = ?, ended = ?, book = ? WHERE seq = ?", (t, reason, book, row[0]))

    _write(index_root, act)


LINK_REFUSALS = {
    "none": "there is no request of that id",
    "removed": "the owner removed this request",
    "available": "the request is available already",
    "serving": "the crawl is serving this request: wait for it to end",
    "queue": "the crawl's queue cannot be read, so whether the crawl is serving this request is not known: try again",
    "form": "a book is named by its id",
    "unread": "there is no such book in the library, or it cannot be read",
    "inactive": "the book is not active",
    "empty": "the book holds no filed file",
    "card": "the book has no card yet: wait for its card",
}
SERVING = ("queued", "fetching", "kept")      # the states of a row the crawl is still serving (`_whereabouts`)


def _linkable_book(store, book):
    """The title of a book the owner may link to a request: one the crawl itself would end a request with, active, holding a filed file and
    with a card. Every error reading it is a refusal, and a book that cannot be read is never taken as holding a file."""
    from . import crawlworks
    if not isinstance(book, str) or not _BOOK.fullmatch(book):
        raise KbError(LINK_REFUSALS["form"])
    try:
        root = store.read_book(book)
        active = root.get("state") == "active"
        filed = active and store.holds_filed_file(book)
        carded = filed and crawlworks._carded(store, book)
    except (KbError, OSError, KeyError, TypeError, ValueError, AttributeError):
        raise KbError(LINK_REFUSALS["unread"]) from None
    if not active:
        raise KbError(LINK_REFUSALS["inactive"])
    if not filed:
        raise KbError(LINK_REFUSALS["empty"])
    if not carded:
        raise KbError(LINK_REFUSALS["card"])
    return root.get("title")


def _served(index_root, request):
    """Whether the crawl's queue holds a row linked to `request` that it is still serving. A missing queue holds none; a queue that cannot be
    read is a refusal."""
    from . import crawlstate, crawlstatus
    opened = crawlstatus.open_queue(index_root)
    if opened.status == "missing":
        return False
    if opened.status != "ok":
        raise KbError(LINK_REFUSALS["queue"])
    with closing(opened.conn) as conn:
        try:
            link = crawlstate.work_links(conn).get(request)
            if link is None:
                return False
            found = conn.execute("SELECT status FROM candidates WHERE id = ?", (link[0],)).fetchone()
        except (sqlite3.Error, KbError):
            raise KbError(LINK_REFUSALS["queue"]) from None
    return found is not None and found[0] in SERVING


def link(index_root, *, request, book, now, store):
    """The owner's: end `request` as available with `book`, a book of the library `store` (read only) that the owner filed by hand. The
    request may be open, when the crawl is not serving it, or ended with a reason; one the owner removed, or one available already, is
    refused. Every refusal is one of `LINK_REFUSALS` and changes nothing. Returns the request, what it asked, the book, its title and the
    time of the link. The queue is read before the store's write and outside it, so a crawl run that takes a row for an open request in
    between is not seen: the owner links an open request while no crawl run is in progress (an ended one is not served, and has no race)."""
    if not isinstance(request, str) or not _ID.fullmatch(request):
        raise KbError(LINK_REFUSALS["none"])

    def state_of(rows):
        row = next((r for r in rows if r[1] == request), None)
        if row is None:
            raise KbError(LINK_REFUSALS["none"])
        if row[8] is not None:
            raise KbError(LINK_REFUSALS["removed"])
        if row[11] is not None:
            raise KbError(LINK_REFUSALS["available"])
        return row

    row = state_of(_read(index_root))
    title = _linkable_book(store, book)
    if _is_open(row) and _served(index_root, request):
        raise KbError(LINK_REFUSALS["serving"])
    t = _seconds(now)

    def act(conn, rows):
        found = state_of(rows)
        if _is_open(found) != _is_open(row):
            raise KbError(LINK_REFUSALS["serving"])         # the crawl ended it meanwhile: look again
        conn.execute("UPDATE requests SET ended_at = ?, ended = NULL, book = ? WHERE seq = ?", (t, book, found[0]))
        return {"id": found[1], "by": found[2], "asked": found[3], "book": book, "title": title, "available": _stamp(t)}

    return _write(index_root, act)


def open_requests(index_root):
    """The crawl's: the open requests, oldest first, each as `{"id", "by", "asked"}`. The project and the reason are left out, as
    nothing of them goes out."""
    return [{"id": r[1], "by": r[2], "asked": r[3]} for r in _read(index_root) if _is_open(r)]


def removed_ids(index_root):
    """The crawl's: the ids of the requests the owner removed."""
    return frozenset(r[1] for r in _read(index_root) if r[8] is not None)


def removed_loose(index_root):
    """The crawl's: the loose forms (`loose`) of the addresses of the requests by address the owner removed."""
    return frozenset(loose(a) for r in _read(index_root) if r[8] is not None for k, _v, a in _forms(r) if k == "address")


def _whereabouts(index_root, plan, now, store):
    """A function of an open request's id and kind that says where it is, as `(state, why)`: from the row the crawl linked to it, the
    day's counters and the book, all read only. Of a row only its status and whether it is due are read, so nothing a server or a host
    chose can come out. A queue or a book that cannot be read says less and fails nothing."""
    from . import crawlguard, crawlplan, crawlstate, crawlstatus
    links, rows, counted, refusals = {}, {}, {}, None
    queued = 0
    day = utc = None
    if now is not None:
        utc = now.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d")
        if plan is not None:
            day = crawlplan.day_of(now, plan["timezone"])
    opened = crawlstatus.open_queue(index_root)
    if opened.status == "ok":
        with closing(opened.conn) as conn:
            try:
                links = crawlstate.work_links(conn)
                for ident, _made in links.values():
                    found = conn.execute("SELECT status, book_id, next_try, domain FROM candidates WHERE id = ?", (ident,)).fetchone()
                    if found:
                        rows[ident] = found
                counted = {(d, k): n for d, k, n in conn.execute("SELECT day, key, n FROM counters WHERE day IN (?, ?)", (day, utc)) if type(n) is int}
                queued = conn.execute("SELECT COUNT(*) FROM candidates WHERE status = 'queued'").fetchone()[0]
                if day is not None and type(plan.get("domain_refusals")) is int:
                    refusals = crawlguard.refusals_today(conn, plan, now)
            except (sqlite3.Error, KbError):
                links, rows, counted, refusals, queued = {}, {}, {}, None, 0

    def at_ceiling(key, ceiling):
        return day is not None and type(plan.get(ceiling)) is int and counted.get((day, key), 0) >= plan[ceiling]

    def full(n, ceiling):
        return plan is not None and type(plan.get(ceiling)) is int and n >= plan[ceiling]

    def site_waits(domain):
        if not isinstance(domain, str):
            return False
        return at_ceiling(f"fetch:{domain}", "per_domain_per_day") or (refusals is not None and crawlguard.site_stopped(refusals, domain, plan))

    filed = []

    def library_full():
        """Whether the books the crawl filed reach `filed_total`, counted as the fetch counts them (`crawlbooks.filed_count`), once; with no
        library, or one that cannot be read, the reason is not given."""
        if plan is None or type(plan.get("filed_total")) is not int or store is None:
            return False
        if not filed:
            from . import crawlbooks
            try:
                filed.append(crawlbooks.filed_count(store))
            except (KbError, OSError):
                filed.append(None)
        return filed[0] is not None and filed[0] >= plan["filed_total"]

    def judged(book):
        if store is None:
            return False
        try:
            events = store.read_events(book)
        except (KbError, OSError):
            return False
        return any(isinstance(e, dict) and e.get("event") == "crawl_judged" and e.get("ok") is True for e in events)

    def of(ident, kind, asked):
        link = links.get(ident)
        row = rows.get(link[0]) if link else None
        if link is None:
            if at_ceiling("work_lookup", "request_lookups_per_day"):
                return "waiting", "the day's lookups"
            if counted.get((day, f"work_wait:{ident}")) == 2 or full(queued, "queued_total"):
                return "waiting", "room in the queue or in the library"
            of_openalex = kind == "title" or (kind == "doi" and not asked.startswith("10.48550/arxiv."))
            if of_openalex and (counted.get((utc, "source_off:openalex"), 0) > 0 or (plan is not None and plan.get("openalex") is False)):
                return "waiting", "a source that is off today"
            return "waiting", TURN
        if row is None:
            return "waiting", TURN
        status, book, next_try, domain = row
        if status == "fetching":
            return "fetching", None
        if status == "kept":
            return ("waiting", "its card") if book and judged(book) else ("being read in", None)
        if status == "queued":
            if isinstance(next_try, str) and now is not None and next_try > _stamp(int(now.timestamp())):
                return "waiting", "the site"
            if library_full():
                return "waiting", "room in the queue or in the library"
            if at_ceiling("fetch_request", "requests_per_day"):
                return "waiting", "the day's request fetches"
            if site_waits(domain):
                return "waiting", "the site"
        return "waiting", TURN                  # (a row that has ended: the crawl's next run ends the request with its reason)

    return of


def listing(index_root, *, project=None, plan=None, now=None, store=None):
    """Every request ever made, oldest first, or with `project` that project's only (compared as the topic bound groups projects).
    An open request's state and what it waits for are worked out (`_whereabouts`): `plan` gives the day and its ceilings, `now` the time
    and `store` the library, and without one of them the reasons that need it are not given."""
    mine = None
    if project is not None:
        mine = agenttopics.key_of(_field(project, "project", agenttopics.MAX_PROJECT))
        if not mine:
            raise KbError("the project holds at least one letter or digit")
    out = []
    found = _read(index_root)
    where = _whereabouts(index_root, plan, now, store) if any(_is_open(r) for r in found) else None
    for row in found:
        _seq, ident, kind, asked, _key, owner, reason, added, removed, ended_at, ended, book = row
        if mine is not None and agenttopics.key_of(owner) != mine:
            continue
        if _judged(row) == "drifted":
            asked = check(kind, asked)[0]          # a removed drifted row (the only kind read here) is shown as `check` reads it, never as stored
        if removed is not None:
            state, why, book = "removed", None, None
        elif book is not None:
            state, why = "available", None
        elif ended is not None:
            state, why = "ended", ended
        else:
            state, why = where(ident, kind, asked)
        out.append({"id": ident, "by": kind, "asked": asked, "project": owner, "reason": reason, "added": _stamp(added),
                    "removed": None if removed is None else _stamp(removed), "state": state, "why": why, "book": book,
                    "ended_at": None if ended_at is None or removed is not None else _stamp(ended_at)})
    return out


def command(index_root, cfg, action, *, kind=None, value=None, reason=None, project=None, request=None, book=None, now, kb_root=None):
    """The `crawl-work` command. `add` takes its bound from the approved crawl plan, and with no approved plan (or one the engine's code
    or model settings no longer match) it is refused. `remove`, `link` (the owner's) and `list` need no approval."""
    if action == "add":
        from . import crawlapprove, crawlplan
        try:
            approved = crawlapprove.load_approved(index_root, cfg, kb_root)
        except crawlapprove.NotApproved as e:
            raise KbError(f"agents ask for a work only within an approved crawl plan: {e}") from None
        return add(index_root, kind=kind, value=value, reason=reason, project=project, bound=crawlplan.work_bound(approved["plan"]), now=now,
                   admit=admitter(approved["plan"], index_root, now=now) if kind == "address" else None)
    if action == "remove":
        return remove(index_root, request=request, now=now)
    if action == "link":
        from . import store as library_store
        try:
            library = library_store.Store(cfg, write=False)
        except (KbError, OSError, KeyError):
            raise KbError(LINK_REFUSALS["unread"]) from None
        return link(index_root, request=request, book=book, now=now, store=library)
    if action == "list":
        from . import crawlapprove
        from . import store as library_store
        try:
            plan = crawlapprove.load_approved(index_root, cfg, kb_root)["plan"]
        except (KbError, OSError):
            plan = None                     # no approved plan: the states that need its day and ceilings are not told apart
        try:
            library = library_store.Store(cfg, write=False)
        except (KbError, OSError, KeyError):
            library = None
        return {"requests": listing(index_root, project=project, plan=plan, now=now, store=library)}
    raise KbError("the action is add, list, remove or link")
