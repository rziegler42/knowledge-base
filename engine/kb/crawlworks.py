"""The requests for one specific work, served by a crawl run (`docs/specs/population.md`, "Requests for a work"; the plan
`2026-12-17-let-an-agent-ask-for-one-specific-paper`, increment C).

`run` is called at the refill point of every run, before the search for other copies and before the refill. It does two things to the open
requests of `agentworks`:

- **Ends what has finished.** A request that has a row in the queue ends with its book once the book is active and has its card, or with a
  reason of `agentworks.ENDED` once the row or the book has ended.
- **Looks up what has no row yet**, oldest first and within the plan's `request_lookups_per_day`. An arXiv id names its paper; a DOI or a
  title is asked of OpenAlex. The work is compared with the books and the queue by what is known of it (its arXiv id, its DOI, its OpenAlex
  id, every open address the answer lists; a title first with the titles of the active books) and, if neither holds it, the best copy is
  queued. The row, new or found, is linked to the request by its id (`crawlstate.link_work`).

`rows` says which queued rows are taken first and which are taken for no other reason; the fetch gives both to `crawlstate.reserve`. What
is linked is a request's row whatever the row says, and nothing else is: a row's topic, query or address is text that others can choose.

Before a pass of `run`, the refill calls `end_removed`, which ends as rejected (`REMOVED_ROW`) each queued row made for a request the owner
removed that no open request links to, each in one guarded statement (`_reject_queued`), all in one transaction.

This module writes to the store of requests through `agentworks`, to the queue through `crawlqueue` and `crawlstate` (and the guarded
statements of its own that end a queued row as rejected: `_reject_queued` and `_set_apart_beside`), and reads the books.
The only requests it makes are those of `srcopenalex` through the `get` it is given."""
import datetime
from urllib.parse import quote, urlsplit

from . import KbError, agentworks, card, crawlbooks, crawlcopies, crawlfetch, crawlplan, crawlqueue, crawlstate, fetchers, identity, srcopenalex, stages, webaddr

ARXIV_DOI = "10.48550/arxiv."
_STAMP = "%Y-%m-%dT%H:%M:%SZ"
_WAIT = object()         # nothing to record for the request at this run
_FETCH_REASONS = {**{r.reason: r.agent for r in fetchers.reasons()}, crawlfetch.TOO_LARGE: "the file is too large", crawlfetch.NO_PAPER: "no such work at the source", crawlfetch.PDF_REASON: "PDF files are not taken",
                  crawlfetch.OWNER_BLOCK: "the address is blocked", crawlfetch.LIST_BLOCK: "the address is blocked", crawlfetch.UNUSABLE: "the address is blocked",
                  crawlfetch.NOT_ALLOWED: "the address is blocked",
                  crawlfetch.RESOLVE: "the fetch failed", crawlfetch.NOT_A_PDF: "the file could not be used", crawlfetch.NOT_A_PAGE: "the file could not be used", crawlfetch.NOT_TEXT: "the file could not be used"}


REMOVED_ROW = "the request for this work was removed"   # the reason a queued row made for a removed request ends with
BESIDE_ROW = "another copy of the work serves its request"   # the reason a queued landing page of a requested work ends with


def request_rows(conn, index_root):
    """`(requested, held, unknown)`: the candidate ids that serve an open request, those that were queued for a request that is open no
    more, and, when the store of requests cannot be read, every row linked to a request (whether its request is open is not known then,
    so a step that would undo what a request asked for leaves it for the next run). When the store cannot be read, no row is requested and
    every row made for a request is held."""
    links = crawlstate.work_links(conn)
    try:
        open_ids, readable = {r["id"] for r in agentworks.open_requests(index_root)}, True
        skipped = set(agentworks.skipped(index_root))
    except (KbError, OSError):
        open_ids, readable, skipped = set(), False, set()
    requested = frozenset(row for request, (row, _made) in links.items() if request in open_ids)
    held = frozenset(row for request, (row, made) in links.items() if (made and request not in open_ids) or request in skipped) - requested     # a row linked to a skipped request (`agentworks.skipped`) is set apart, made for it or not
    unknown = frozenset() if readable else frozenset(row for row, _made in links.values())
    return requested, held, unknown


def rows(conn, index_root):
    """`(requested, held)` of `request_rows`."""
    requested, held, _unknown = request_rows(conn, index_root)
    return requested, held


def arxiv_paper(request):
    """The arXiv id a request asks for: a request by arXiv id, or by a DOI of arXiv's (`10.48550/arxiv.`); None for any other, and for an
    id that does not check."""
    kind, asked = request.get("by"), request.get("asked")
    if not isinstance(asked, str):
        return None
    paper = asked if kind == "arxiv" else asked[len(ARXIV_DOI):] if kind == "doi" and asked.startswith(ARXIV_DOI) else None
    if paper is None:
        return None
    try:
        return agentworks.check("arxiv", paper)[0]
    except KbError:
        return None


def fetch_rows(conn, index_root):
    """`(requested, held, by_address, papers)` for the fetch step, from one read of the store of requests: `requested` and `held` as `rows` gives
    them, and `by_address`, the requested rows linked to an open request by address (the plan
    `2026-12-24-let-an-agent-ask-for-a-source-by-its-address`). The address names the very source wanted, so the fetch takes such a row as
    what it is and not as a PDF only, whatever its source, but only while the row is at the address asked for: a link that the search for
    other copies moved to another row (`crawlcopies`) leaves that row a copy of a work, taken as a PDF only. An open request by address
    that is a variant of a removed one (`agentworks.loose`) counts as removed here, so a row made for it is held and not taken, even when
    the request step has not ended it yet. `papers` are the rows linked to an open request for an arXiv paper whose key is that paper's
    (`arxiv:<id>`, `arxiv_paper`): with `by_address`, the rows that may take over a book of the owner's that holds no filed file (plan
    `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`). When the store cannot be read, no row is requested and none is by
    address or of a paper."""
    links = crawlstate.work_links(conn)
    try:
        opened = agentworks.open_requests(index_root)
        vetoed = agentworks.removed_loose(index_root)
        opened = [r for r in opened if not (r.get("by") == "address" and agentworks.loose(r["asked"]) in vetoed)]
        skipped = set(agentworks.skipped(index_root))
    except (KbError, OSError):
        opened, skipped = None, set()
    open_ids = {r["id"] for r in opened or ()}
    keys = {}
    for r in opened or ():
        if r.get("by") == "address":
            try:
                keys[r["id"]] = {agentworks.check("address", r["asked"])[1], r["asked"]}
            except KbError:
                continue
    requested = frozenset(row for request, (row, _made) in links.items() if request in open_ids)
    held = frozenset(row for request, (row, made) in links.items() if (made and request not in open_ids) or request in skipped) - requested
    paper_keys = {r["id"]: f"arxiv:{paper}" for r in opened or () for paper in [arxiv_paper(r)] if paper is not None}
    by_address, papers = set(), set()
    for request, (row, _made) in links.items():
        if request in keys:
            found = conn.execute("SELECT identity_key, address FROM candidates WHERE id = ?", (row,)).fetchone()
            if found is not None and (found[0] in keys[request] or found[1] in keys[request]):
                by_address.add(row)
        if request in paper_keys:
            found = conn.execute("SELECT identity_key FROM candidates WHERE id = ?", (row,)).fetchone()
            if found is not None and found[0] == paper_keys[request]:
                papers.add(row)
    return requested, held, frozenset(by_address), frozenset(papers)


def end_removed(conn, index_root, now):
    """End, as rejected with `REMOVED_ROW`, each queued row that was made for a request the owner removed and that no open request links
    to, so that it no longer waits in the queue. The rows are found by the removed requests the store names; when the store cannot be read,
    no row is ended. Returns how many were ended."""
    try:
        removed = agentworks.removed_ids(index_root)
        open_ids = {r["id"] for r in agentworks.open_requests(index_root)}
    except (KbError, OSError):
        return 0
    links = crawlstate.work_links(conn)
    kept = {row for request, (row, _made) in links.items() if request in open_ids}
    rows = [row for request, (row, made) in links.items() if request in removed and made and row not in kept]
    if not rows:
        return 0                            # nothing to end: no write and no lock of the queue
    ended = 0
    conn.execute("BEGIN IMMEDIATE")         # one transaction: a failure part way leaves every row queued, and a later pass ends and counts them all
    try:
        for row in rows:
            if _reject_queued(conn, row, now):
                ended += 1
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise
    return ended


def _reject_queued(conn, row, now):
    """`queued` to `rejected` with `REMOVED_ROW`, in one statement (inside the transaction of `end_removed` when it calls it): a row in any other
    state, one a run has taken meanwhile included, is left as it is. True when the row was ended."""
    stamp = now.astimezone(datetime.timezone.utc).strftime(_STAMP)
    moved = conn.execute("UPDATE candidates SET status = 'rejected', reason = ?, next_try = NULL, updated = ? WHERE id = ? AND status = 'queued'",
                         (REMOVED_ROW, stamp, row))
    return moved.rowcount == 1


def _set_apart_beside(conn, index_root, row, now):
    """End a queued landing page of a work whose copy now serves a request, as rejected with `BESIDE_ROW`, in one guarded statement: only a
    row still queued and linked to no open or skipped request is changed (a request by address that links the page asked for the page itself). When
    the store of requests cannot be read, nothing is changed. True when the row was ended (the plan
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment E)."""
    try:     # a skipped request (`agentworks.skipped`) keeps its row too, as `request_rows` holds it
        keys = sorted({f"work:{r['id']}" for r in agentworks.open_requests(index_root)} | {f"work:{i}" for i in agentworks.skipped(index_root)})
    except (KbError, OSError):
        return False
    stamp = now.astimezone(datetime.timezone.utc).strftime(_STAMP)
    linked = f" AND NOT EXISTS (SELECT 1 FROM counters WHERE day = ? AND n = candidates.id AND key IN ({', '.join('?' * len(keys))}))" if keys else ""
    moved = conn.execute("UPDATE candidates SET status = 'rejected', reason = ?, next_try = NULL, updated = ? WHERE id = ? AND status = 'queued'" + linked,
                         (BESIDE_ROW, stamp, row) + ((crawlstate.LINK_DAY, *keys) if keys else ()))
    return moved.rowcount == 1


def _ended_by_crawl(store, book):
    """Whether the crawl rejected or held the book: it is not active and a `crawl_rejected` or `crawl_held` event is in force
    (`crawlbooks.live`: one the owner's rejudge or release put aside is not)."""
    try:
        if store.read_book(book).get("state") == "active":
            return False
        events = crawlbooks.live(store.read_events(book))
    except KbError:
        return False
    return any(isinstance(e, dict) and e.get("event") in ("crawl_rejected", "crawl_held") for e in events)


def _version(store, book):
    return store.read_book(book).get("current_version")


def holds_file(store, book):
    """Whether a book holds a filed file: one of its versions has a `fetched` stage that is `done` or `skipped`, or an `original` payload
    folder whatever its stage says (a stop between the filing and the mark leaves a filed payload under a `failed` stage). Every version is
    read, not only the current one. A book with no version holds none. A book that cannot be read is taken as holding one, so that what
    is said of it is what was said before (plan `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`): an owner's capture that
    failed leaves an active book with nothing in it, which answers no request."""
    try:
        return store.holds_filed_file(book)
    except (KbError, OSError, KeyError, TypeError, ValueError):
        return True


def is_empty(store, book):
    """Whether a book is active and holds no filed file (`holds_file`): what an owner's capture that failed leaves. A book in another
    state, the crawl's own weeded failed captures included, and one that cannot be read, are not empty: what they say of a request is
    what they said before."""
    try:
        if store.read_book(book).get("state") != "active":
            return False
    except KbError:
        return False
    return not holds_file(store, book)


def _of_book(store, book, rejected):
    """What a book says of a request for its work: `("book", id)` when it is active and holds a filed file, "the fetch failed" when it is
    active and holds none (`holds_file`), a reason when it has ended, and `rejected` as the reason of a book that ended in a way no other
    line names."""
    try:
        root = store.read_book(book)
        events = store.read_events(book)
    except KbError:
        return rejected
    if root.get("state") == "active":
        return ("book", book) if holds_file(store, book) else "the fetch failed"
    for event in reversed(events):
        name = event.get("event") if isinstance(event, dict) else None
        if name == "crawl_held":
            return "held for the owner"
        if name == "crawl_rejected":
            return "could not be given a card" if rejected != "rejected earlier" and event.get("stage") == "card" else rejected
    return rejected


def _row(conn, ident):
    cur = conn.execute("SELECT * FROM candidates WHERE id = ?", (ident,))
    found = cur.fetchone()
    return dict(zip([d[0] for d in cur.description], found)) if found else None


def _refused(conn, plan, row, by_address=False, pdfs=True, today=None):
    """What a row that a site refused (or whose page was a bot check) says of a request for its work: `_WAIT` while another open copy is still to be looked for (`crawlcopies` takes only that source's rows), and the link
    moves to the copy; else `the site refused`. While PDF files are off (`pdfs` False), a work whose copy search of `today` left only PDF copies ends as
    `PDF files are not taken` (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D)."""
    number = srcopenalex.work_number(row["source_id"])
    if by_address:
        return "the site refused"           # an address names the one source wanted: no other copy is looked for
    if number is not None and row["source"] == "openalex" and plan["openalex"] and not crawlstate.copy_looked_up(conn, number, "permanent"):
        if not pdfs and today is not None and crawlstate.pdf_only(conn, number, today):
            return "PDF files are not taken"
        return _WAIT
    return "the site refused"


def _outcome(conn, plan, store, now, row, by_address=False, pdfs=True):
    """What has become of a linked row: `_WAIT`, `("book", id)` or a reason. For a request by address a refusal ends it (`_refused`)."""
    if row is None:
        return "the fetch failed"
    status, reason, book = row["status"], row["reason"] or "", row["book_id"]
    if status in ("queued", "fetching"):
        return _WAIT
    if status == "blocked":
        return "the address is blocked"
    if status == "kept":
        said = _of_book(store, book, "the file could not be used")
        if isinstance(said, tuple):
            version = _version(store, book)
            return said if version and card.generations(store, book, version) else _WAIT
        return said
    if crawlcopies.REFUSED.fullmatch(reason):          # (before the book: a row of a bot check has its book, a row of an HTTP refusal has none)
        return _refused(conn, plan, row, by_address, pdfs, crawlplan.day_of(now, plan["timezone"]))
    if book:
        return _of_book(store, book, "the file could not be used")
    if status == "rejected":
        if by_address and reason in (crawlfetch.NOT_ALLOWED, crawlfetch.RESOLVE, crawlfetch.ENDING_ANSWER):
            return "the fetch failed"               # a private answer and a name that does not resolve end alike: the ending tells no internal name
        return _FETCH_REASONS.get(reason, "the file could not be used")
    return "the fetch failed"


def _carded(store, book):
    version = _version(store, book)
    return bool(version) and bool(card.generations(store, book, version))


def _end(index_root, request, outcome, now):
    if outcome is _WAIT:
        return False
    if isinstance(outcome, tuple):
        agentworks.finish(index_root, request=request, book=outcome[1], now=now)
    else:
        agentworks.finish(index_root, request=request, reason=outcome, now=now)
    return True


def _already(conn, plan, row, store):
    """What a row the queue already held says of a new request for its work: `_WAIT` when it can serve the request. A row that ended as a bot check is a refusal (`_refused`), whatever its book says."""
    if row["status"] in ("queued", "fetching"):
        return _WAIT
    if row["status"] == "blocked":
        return "the address is blocked"
    if row["status"] == "failed" and crawlcopies.REFUSED.fullmatch(row["reason"] or "") and row["book_id"]:
        return _refused(conn, plan, row)
    if row["book_id"]:
        said = _of_book(store, row["book_id"], "rejected earlier")
        return _WAIT if isinstance(said, tuple) and row["status"] == "kept" else said
    return "rejected earlier"


def _titled_as_a_work(conn, events):
    """Whether a book's title may be taken for the title of the work: a book the crawl did not find, or one it found at arXiv or through
    OpenAlex. The title of a web page is whatever its author wrote."""
    found = next((e for e in events if isinstance(e, dict) and e.get("event") == "crawl_found"), None)
    if found is None or found.get("source") in ("arxiv", "openalex"):
        return True
    ident = found.get("candidate")
    row = _row(conn, ident) if type(ident) is int else None
    return row is not None and srcopenalex.work_number(row["source_id"]) is not None


def _titles(conn, store):
    """`{title key: [ids of the active books of that title]}`, of the books whose title may be taken for a work's."""
    found = {}
    for book in store.list_books():
        try:
            root = store.read_book(book)
            title = root.get("title")
            if root.get("state") != "active" or not isinstance(title, str) or not _titled_as_a_work(conn, store.read_events(book)) or not holds_file(store, book):
                continue
        except KbError:
            continue
        found.setdefault(agentworks.title_key(title), []).append(book)
    return found


class _Lookup:
    """One run's lookups: what they compare with and queue through."""

    def __init__(self, conn, plan, index_root, now, store, get, pdfs, canon_address, is_blocked, site_of, sleep, clock):
        self.conn, self.plan, self.index_root, self.now, self.store, self.get = conn, plan, index_root, now, store, get
        self.pdfs, self.canon, self.is_blocked, self.site_of, self.sleep, self.clock = pdfs, canon_address, is_blocked, site_of, sleep, clock
        self.ident = identity.Identity(index_root)
        self.titles = None
        self.source_down = False
        self.beside = None                 # the queued landing page `held` passed over for the request being served
        self.utc_day = now.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d")
        removed = agentworks.removed_ids(index_root)
        self.withdrawn = frozenset(row for request, (row, _made) in crawlstate.work_links(conn).items() if request in removed)
        rows = [_row(conn, ident) for ident in self.withdrawn]
        self.withdrawn_works = frozenset(n for n in (srcopenalex.work_number(r["source_id"]) for r in rows if r) if n is not None)

    def link(self, request, ident, made):
        """Link the row to the request, unless a request the owner removed was served by it: the removal holds, whatever name the work
        is asked for by."""
        if ident in self.withdrawn:
            _end(self.index_root, request, "held for the owner", self.clock())
        else:
            crawlstate.link_work(self.conn, request, ident, made=made)

    def canonical(self, address):
        try:
            return self.canon(address)
        except (KbError, ValueError):
            return None

    def book_of(self, papers, addresses):
        """The book held under a paper's arXiv id or one of the addresses, passing over an active book that holds no filed file
        (`is_empty`): an owner's capture that failed leaves one, and it answers no request."""
        for paper in papers:
            book = self.ident.lookup("arxiv", paper)
            if book and not is_empty(self.store, book):
                return book
        for address in addresses:
            canonical = self.canonical(address)
            book = self.ident.lookup("url", canonical) if canonical else None
            if book and not is_empty(self.store, book):
                return book
        for paper in papers:
            book = self.book_at_arxiv_page(paper)
            if book:
                return book
        return None

    def book_at_arxiv_page(self, paper):
        """A book filed under an address of the paper's own page on arXiv (`/abs/`, `/pdf/` or `/html/`, with any version or none;
        `webaddr.arxiv_paper`), as a capture of that page files it, and only an active one: a page that was weeded, or that a failed capture
        left behind, says nothing of the paper itself, so it neither answers nor ends the request.

        The addresses looked at are those that begin with a page of the paper on arXiv's own hosts, in canonical form (ranges over
        `webaddr._ARXIV_HOSTS`), in order of value, then every other
        address whose lower-case value holds `arxiv.org` or `lanl.gov`, or holds a character outside ASCII (a host kept in letters that
        `webaddr` folds to ASCII), in order of value: so a book filed from a mirror host's page (the plan
        `2026-12-31-finish-a-resumed-capture-after-a-stop-and-find-a-paper-filed-from-an-arxiv-mirror-page`, Increment B) is found, and
        the book returned when two match is fixed. A host is never percent-encoded, so a search by host finds a page whose path is. No
        address or id reaches the query text, and the two searches by host bind only fixed texts; a value counts only when
        `webaddr.arxiv_paper` reads it as `paper`."""
        prefixes = [f"{scheme}://{host}/{page}/{paper}" for scheme in ("https", "http") for host in webaddr._ARXIV_HOSTS for page in ("abs", "pdf", "html")]
        ranges = " OR ".join("(value >= ? AND value < ?)" for _ in prefixes)
        found = self.ident._run(f"SELECT value, book_id FROM identity WHERE kind = 'url' AND ({ranges}) ORDER BY value",
                                [bound for prefix in prefixes for bound in (prefix, prefix + "\x7f")], fetch=True)
        seen = {value for value, _book in found}
        rest = self.ident._run("SELECT value, book_id FROM identity WHERE kind = 'url' AND (instr(lower(value), ?) > 0 OR instr(lower(value), ?) > 0)",
                               ["arxiv.org", "lanl.gov"], fetch=True)
        others = self.ident._run("SELECT value, book_id FROM identity WHERE kind = 'url' AND value GLOB ?",
                                 ["*[^\x01-\x7f]*"], fetch=True)
        # the rest in order of value, each once
        found = list(found) + sorted({(v, b) for v, b in list(rest) + list(others) if v not in seen})
        for value, book in found:
            if webaddr.arxiv_paper(value) != paper:
                continue
            try:
                if self.store.read_book(book).get("state") == "active" and holds_file(self.store, book):
                    return book
            except KbError:
                continue
        return None

    def row_of(self, papers, addresses, number):
        keys = [f"arxiv:{p}" for p in papers] + [c for c in map(self.canonical, addresses) if c]
        for key in keys:
            found = self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (key,)).fetchone()
            if found:
                return _row(self.conn, found[0])
        for root in dict.fromkeys(r for r in map(agentworks.github_root, addresses) if r):
            # a GitHub repository root is one repository in any case: a row discovery queued in the case a page wrote it is the same one
            # (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment E)
            found = self.conn.execute("SELECT id FROM candidates WHERE identity_key = ? COLLATE NOCASE ORDER BY status IN ('queued', 'fetching') DESC, status = 'kept' DESC, id",
                                      (root,)).fetchone()
            if found:
                return _row(self.conn, found[0])
        if number:
            found = self.conn.execute("SELECT id FROM candidates WHERE source_id = ? ORDER BY status IN ('queued', 'fetching') DESC, status = 'kept' DESC, id", (f"openalex:{number}",)).fetchone()
            if found:
                return _row(self.conn, found[0])
        return None

    def book_available(self, request, book):
        """An active book of the work answers the request, unless the crawl is still working on it: then its row is linked and the
        request waits for the card."""
        if not _carded(self.store, book):
            found = self.conn.execute("SELECT id FROM candidates WHERE book_id = ? AND status = 'kept' ORDER BY id", (book,)).fetchone()
            if found:
                self.link(request, found[0], made=False)
                return True
        return _end(self.index_root, request, ("book", book), self.clock())

    def serves(self, row, copies):
        """Whether a row of the work can bring the work itself: it is one of the copies that would be queued, or itself a PDF, a paper of
        arXiv or an article of PubMed Central. A landing page is not."""
        address = row["address"]
        if str(row["identity_key"]).startswith("arxiv:") or srcopenalex.is_pmc_article(address) or urlsplit(address).path.lower().endswith(".pdf"):
            return True
        keys = {key or self.canonical(address) for _kind, address, key in copies}
        return row["identity_key"] in keys or self.canonical(row["address"]) in keys

    def requeue(self, request, row):
        """Queue again a row that the fetch rejected as already held on a book that holds no filed file, and link it to the request, in one
        guarded statement (the queue's connection commits each statement), so a row changed since it was read is left as it is. Its tries are
        kept. True when the row was queued again."""
        stamp = self.now.astimezone(datetime.timezone.utc).strftime(_STAMP)
        moved = self.conn.execute("UPDATE candidates SET status = 'queued', reason = NULL, updated = ? WHERE id = ? AND status = 'rejected' AND reason = ?",
                                  (stamp, row["id"], crawlfetch.ALREADY_HELD))
        if moved.rowcount != 1:
            return False
        self.link(request, row["id"], made=False)
        return True

    def empty(self, row):
        """Whether a row is on an active book that holds no filed file (`is_empty`)."""
        return row is not None and bool(row["book_id"]) and is_empty(self.store, row["book_id"])

    def held(self, request, papers, addresses, number=None, copies=None, takes=None):
        """True if the books or the queue hold the work: the request is then ended or linked. A row on an active book that holds no filed
        file (`is_empty`: an owner's capture that failed left it) is queued again for the request when `takes` says the row may take that book over and the
        fetch rejected it as already held, and is otherwise passed over as if it were not there (plan
        `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`)."""
        book = self.book_of(papers, addresses)
        said = None
        if book:
            said = _of_book(self.store, book, "rejected earlier")
            if isinstance(said, tuple) and _carded(self.store, book):
                return _end(self.index_root, request, said, self.clock())
        row = self.row_of(papers, addresses, number)
        if number in self.withdrawn_works or (row is not None and row["id"] in self.withdrawn):
            _end(self.index_root, request, "held for the owner", self.clock())
            return True
        if self.empty(row):
            if takes is None or not takes(row):
                row = None                          # a copy the request did not name: it says nothing of the work
            elif self.requeue(request, row):
                return True
        if row is not None and copies is not None and row["status"] in ("queued", "fetching") and not self.serves(row, copies):
            self.beside = row["id"]                 # a landing page: set apart once a copy serves the request (`_set_apart_beside`)
            row = None
            if book and _ended_by_crawl(self.store, book):
                return _end(self.index_root, request, said, self.clock())     # the crawl rejected or held the work: not queued again through its page
            if not isinstance(said, tuple):
                return False                        # a book a failed try at that page left behind says nothing of the work's copies
        if row is not None:
            said = _already(self.conn, self.plan, row, self.store)
            if said is _WAIT:
                self.link(request, row["id"], made=False)
            else:
                _end(self.index_root, request, said, self.clock())
            return True
        if book:
            return self.book_available(request, book) if isinstance(said, tuple) else _end(self.index_root, request, said, self.clock())
        return False

    def queue(self, request, copies, source_id, takes=None, title=None):
        """Queue the first usable of `copies` for the request and link it. The row carries `title` when there is one: the work's, cleaned as
        `crawlcopies` cleans it (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment F)."""
        usable = [c for c in copies if self.pdfs or c[0] == "pmc"]
        if not usable:
            return _end(self.index_root, request, "PDF files are not taken" if copies else "no open copy", self.clock())
        blocked = 0
        limits = {"queued_total": self.plan["queued_total"], "queued_per_domain": self.plan["queued_per_domain"]}
        for kind, address, key in usable:
            canonical = self.canonical(address)
            if canonical is None:
                continue
            if self.is_blocked(canonical):
                blocked += 1
                continue
            candidate = {"address": address, "source": "arxiv" if kind == "arxiv" else "openalex"}
            if source_id:
                candidate["source_id"] = source_id
            if key:
                candidate["identity_key"] = key
            if title:
                candidate["title"] = title
            said = crawlqueue.enqueue(self.conn, candidate, canon_address=self.canon, site_of=self.site_of, limits=limits,
                                      now=self.now.astimezone(datetime.timezone.utc).strftime(_STAMP))
            if said == "capped":
                crawlstate.hold_work(self.conn, self.plan, self.now, request, room=True)
                return False                       # no room now: the request waits until another day
            if said in ("queued", "duplicate"):
                found = self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (key or canonical,)).fetchone()
                if found and said == "duplicate" and self.empty(_row(self.conn, found[0])) and not (takes and takes(_row(self.conn, found[0]))):
                    continue                        # a row on a book that holds no filed file, which this request may not take over: the next copy is tried
                if found:
                    self.link(request, found[0], made=said == "queued")
                    return True
        return _end(self.index_root, request, "the address is blocked" if blocked else "no open copy", self.clock())

    def address(self, request, asked):
        """A request by address: ended with a book held at the address, linked to a row the queue holds there (of any source), or else
        queued with the source `request` after one of the day's lookups is spent, as an arXiv id's is (nothing is asked of OpenAlex). The
        key is the stored one (`agentworks.check`): a GitHub repository root in lower case, as its book is filed."""
        key = agentworks.check("address", asked)[1]
        addresses = [asked] + ([key] if key != asked else [])
        if self.held(request, [], addresses, takes=lambda row: True):      # every row found here is at the address asked
            return True
        if not crawlstate.reserve_lookup(self.conn, self.plan, self.now):
            return False
        canonical = self.canonical(asked)
        if canonical is None or self.is_blocked(canonical):
            return _end(self.index_root, request, "the address is blocked", self.clock())
        limits = {"queued_total": self.plan["queued_total"], "queued_per_domain": self.plan["queued_per_domain"]}
        said = crawlqueue.enqueue(self.conn, {"address": asked, "source": "request", "identity_key": key}, canon_address=self.canon, site_of=self.site_of,
                                  limits=limits, now=self.now.astimezone(datetime.timezone.utc).strftime(_STAMP))
        if said == "capped":
            crawlstate.hold_work(self.conn, self.plan, self.now, request, room=True)
            return True                    # no room now: the request waits until another day
        if said in ("queued", "duplicate"):
            found = self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (key,)).fetchone()
            if found:
                self.link(request, found[0], made=said == "queued")
                return True
        return _end(self.index_root, request, "the address is blocked", self.clock())

    def ask(self, request, find):
        """What OpenAlex answers, or `_WAIT` when it refuses. **A request never turns the source off for the day**, whatever the answer: an
        agent wrote what was asked, and the day's switch stops the owner's discovery. A refusal of the key or of the pace (401, 403, 429)
        ends the asking for this run; any refusal holds the request until another day, except a 429 that shows budget left."""
        answered = []

        def get(url, headers=None, timeout=None):
            said = self.get(url, headers=headers, timeout=timeout)
            answered.append(said[0])
            return said

        try:
            return find(get)
        except srcopenalex.SourceRefused as refused:
            if not answered:                        # nothing came back: the request may be one that cannot be sent (an address over the client's limit), or the network is down
                if not refused.network:             # a network failure is asked again at the next run (plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D)
                    crawlstate.hold_work(self.conn, self.plan, self.now, request)
                self.source_down = True
                return _WAIT
            if answered[-1] not in (401, 403, 429):
                crawlstate.hold_work(self.conn, self.plan, self.now, request)
                return _WAIT
            if refused.for_day is not False:
                crawlstate.hold_work(self.conn, self.plan, self.now, request)
            self.source_down = True
            return _WAIT
        finally:
            self.sleep(self.plan["gap_openalex_s"])

    def one(self, request):
        """Serve one open request that has no row. False when the day's lookups are used up."""
        ident, kind, asked = request["id"], request["by"], request["asked"]
        if crawlstate.work_held(self.conn, self.plan, self.now, ident):
            return True
        if kind == "address":
            return self.address(ident, asked)
        if kind == "title":
            if self.titles is None:
                self.titles = _titles(self.conn, self.store)
            books = self.titles.get(agentworks.title_key(asked), [])
            if len(books) == 1:
                self.book_available(ident, books[0])
                return True
            if books:
                _end(self.index_root, ident, "no single work has this title", self.clock())
                return True
        paper = asked if kind == "arxiv" else asked[len(ARXIV_DOI):] if kind == "doi" and asked.startswith(ARXIV_DOI) else None
        if paper is not None:
            paper = arxiv_paper(request)
            if paper is None:
                _end(self.index_root, ident, "no such work at the source", self.clock())
                return True
            address = f"https://arxiv.org/abs/{paper}"
            takes = lambda row: row["identity_key"] == f"arxiv:{paper}"      # the paper's own row, not a row of its page
            if self.held(ident, [paper], [address], takes=takes):
                return True
            if not crawlstate.reserve_lookup(self.conn, self.plan, self.now):
                return False
            self.queue(ident, [("arxiv", address, f"arxiv:{paper}")], None, takes=takes)     # (a queue with no room holds this request for the day; the next is still looked up)
            return True
        doi_address = [f"https://doi.org/{quote(asked, safe='/')}"] if kind == "doi" else []
        if doi_address:
            book = self.book_of([], doi_address)
            said = _of_book(self.store, book, "rejected earlier") if book else None
            if isinstance(said, tuple):
                self.book_available(ident, book)
                return True
        if not self.plan["openalex"] or self.source_down or crawlstate.source_off(self.conn, self.utc_day, crawlcopies.SOURCE_OFF):
            return True
        if crawlqueue.counts(self.conn)["queued"] >= self.plan["queued_total"]:
            return True                             # no room for a row: no lookup is spent
        if not crawlstate.reserve_lookup(self.conn, self.plan, self.now):
            return False
        if kind == "doi":
            work = self.ask(ident, lambda get: srcopenalex.work_by_doi(asked, get))
            if work is _WAIT:
                return True
            if work is None:
                _end(self.index_root, ident, "no such work at the source", self.clock())
                return True
        else:
            found = self.ask(ident, lambda get: srcopenalex.works_by_title(asked, get))
            if found is _WAIT:
                return True
            key = agentworks.title_key(asked)
            same = [w for w in found if w["title"] is not None and agentworks.title_key(w["title"]) == key]
            if len(same) != 1:
                _end(self.index_root, ident, "no single work has this title", self.clock())
                return True
            work = same[0]
        addresses = work["addresses"] + doi_address + ([f"https://doi.org/{work['doi']}"] if work["doi"] and not doi_address else [])
        self.beside = None
        if not self.held(ident, work["arxiv"], addresses, work["number"], work["copies"]):
            self.queue(ident, work["copies"], f"openalex:{work['number']}", title=srcopenalex.title_of(work["title"]))
            linked = crawlstate.work_links(self.conn).get(ident, (None, False))[0]
            copy = _row(self.conn, linked) if linked not in (None, self.beside) else None
            if self.beside is not None and copy is not None and copy["status"] in ("queued", "fetching", "kept"):
                _set_apart_beside(self.conn, self.index_root, self.beside, self.now)    # a copy, queued or held already, now serves the request; one that ended serves nothing
        return True


def run(conn, plan, index_root, now, *, open_store, get, pdfs, canon_address, is_blocked, site_of, sleep, clock=None):
    """One pass over the open requests. `open_store` opens the library, read only, and is called only when there is an open request; the
    rest are what the refill queues and asks with. Returns None when no request is open, else `{"open", "ended", "rows_vetoed"}`, the number that
    were open, how many of them ended, and how many queued rows were ended for requests by a variant of a removed address (`_end_vetoed`). `clock` gives the time an end is stamped with, read at each end (the time the pass began, `now`, when it is
    not given), so that an end written late in a long pass is not stamped with its start (plan
    `2026-12-21-tell-a-project-what-became-of-its-requests`, increment A). The queued rows of removed requests are not ended here: the
    refill ends them first with `end_removed` and says how many (plan `2026-12-29-fix-five-small-crawl-faults-in-one-approval`)."""
    clock = clock or (lambda: now)
    open_now = agentworks.open_requests(index_root)
    if not open_now:
        return None
    store = open_store()
    counted = open_now
    by_address = {r["id"] for r in open_now if r["by"] == "address"}
    vetoed = agentworks.removed_loose(index_root) if by_address else frozenset()
    rows_vetoed = 0
    for request in [r for r in open_now if r["id"] in by_address and agentworks.loose(r["asked"]) in vetoed]:     # first, before any lookup or link of this pass
        rows_vetoed += _end_vetoed(conn, index_root, request["id"], now, clock())
    open_now = [r for r in open_now if _still_open(index_root, r["id"])] if vetoed else open_now
    links = crawlstate.work_links(conn)
    lookup = _Lookup(conn, plan, index_root, now, store, get, pdfs, canon_address, is_blocked, site_of, sleep, clock)
    lookups_left = True
    for request in open_now:
        linked = links.get(request["id"])
        if linked is not None:
            _end_quietly(index_root, request["id"], _outcome(conn, plan, store, now, _row(conn, linked[0]), request["id"] in by_address, pdfs), clock())
        elif lookups_left:
            try:
                lookups_left = lookup.one(request)
            except KbError:
                if _still_open(index_root, request["id"]):
                    raise
    for request, (row, _made) in crawlstate.work_links(conn).items():        # a row found in this pass may already have finished
        if request not in links and _still_open(index_root, request):
            _end_quietly(index_root, request, _outcome(conn, plan, store, now, _row(conn, row), request in by_address, pdfs), clock())
    left = {r["id"] for r in agentworks.open_requests(index_root)}
    return {"open": len(counted), "ended": sum(1 for r in counted if r["id"] not in left), "rows_vetoed": rows_vetoed}


def _end_vetoed(conn, index_root, request, now, stamp):
    """End a request by address whose loose form is that of an address the owner removed (the plan
    `2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address`) as held for the owner, and end a queued row made for it
    that no other open request links to, as a removed request's row is ended. The links and the open requests are read as they stand. True
    when a row was ended (counted in what `run` returns, `rows_vetoed`)."""
    links = crawlstate.work_links(conn)
    linked = links.get(request)
    ended = False
    if linked is not None and linked[1]:
        open_ids = {r["id"] for r in agentworks.open_requests(index_root)}
        others = {row for other, (row, _made) in links.items() if other != request and other in open_ids}
        if linked[0] not in others:
            ended = _reject_queued(conn, linked[0], now)
    _end_quietly(index_root, request, "held for the owner", stamp)
    return ended


def _still_open(index_root, request):
    return any(r["id"] == request for r in agentworks.open_requests(index_root))


def _end_quietly(index_root, request, outcome, now):
    """End a request, unless the owner removed it since the pass began."""
    try:
        _end(index_root, request, outcome, now)
    except KbError:
        if _still_open(index_root, request):
            raise
