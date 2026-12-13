"""Replace the crawl's arXiv abstract-page books with the papers (the plan `2026-12-12-replace-arxiv-abstract-page-books-with-the-papers`).

Before the crawl could take PDF files it kept the abstract page of an arXiv paper as a book. `abstract-refetch` **lists** those books (active, filed by the crawl, of kind `web page`, at an `/abs/` address of arXiv)
in two groups, and writes nothing: the ones to **queue** again (the paper is not held, and the book's queue row is `kept` with this book and names the paper, so that the ordinary run fetches it), and the ones to
**put away** (the paper is held and kept: the owner's, or the crawl's, judged yes and finished; a kept open copy of the same work counts). Every other one is in `skipped`, with the reason. With the digest of the
list it does both, in the owner's terminal and only while no crawl run holds the run lock. It calls no model and makes no request. It is run once to queue and again, after the crawl has fetched, to put away."""
import hashlib
import re
from contextlib import closing
from urllib.parse import urlsplit

from . import KbError, crawlbooks, crawlfetch, crawlguard, crawlqueue, crawlstate, identity, textutil, webaddr

TITLE = 120
HOSTS = frozenset({"arxiv.org", "www.arxiv.org", "export.arxiv.org"})
_DIGEST = re.compile(r"[0-9a-f]{32}")
REJECTED = "the book has a rejection in force"
UNFINISHED = "the crawl has not finished with the book"
PAPER_UNFINISHED = "the paper is held and the crawl has not finished with it: run this again later"
NOT_TAKEN = "a book holds the paper's key that the fetch would not take over (judged out, held or removed)"
PAPER_HELD = "the paper was fetched and the scan holds it (release-held)"
NO_ROW = "its queue row is missing"
OTHER_BOOK = "its queue row holds another book"
OTHER_ADDRESS = "the address of its queue row is not the paper's"
ROW_SAYS = {"queued": "its row is queued: the paper is not fetched yet", "fetching": "its row is being fetched", "failed": "the paper could not be had: its row failed",
            "rejected": "the paper could not be had: its row was rejected", "blocked": "the paper could not be had: its row is blocked"}


def _abstract_of(root):
    """The id of the paper whose abstract page this book is, or `None`."""
    keys = root.get("identity_keys")
    url = keys.get("url") if isinstance(keys, dict) else None
    if root.get("kind") != "web page" or not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
        abstract = parts.hostname in HOSTS and parts.path.startswith("/abs/")
    except ValueError:
        return None
    return crawlfetch._arxiv_id(url) if abstract else None


def _state_of_paper(entry):
    """`(kept, finished)` of a crawl book that holds a paper."""
    events = crawlbooks.live(entry["events"])
    names = crawlbooks._names(events)
    newest = next((e for e in reversed(events) if isinstance(e, dict) and e.get("event") == "crawl_judged"), None)
    kept = newest is not None and newest.get("ok") is True and "crawl_rejected" not in names
    return kept, "reshelved" in names or "crawl_unplaced" in names


def _copies(conn, row):
    """The books of the kept rows that fetched another copy of the row's work."""
    if row is None or not row["source_id"]:
        return []
    return [book for (book,) in conn.execute("SELECT book_id FROM candidates WHERE found_from = ? AND status = 'kept' AND book_id IS NOT NULL ORDER BY id", (f"copy:{row['source_id']}",))]


def _row(conn, ident):
    if type(ident) is not int:
        return None
    cur = conn.execute("SELECT * FROM candidates WHERE id = ?", (ident,))
    found = cur.fetchone()
    return None if found is None else dict(zip([d[0] for d in cur.description], found))


def _paper(store, ident, crawl, holders, conn, book, paper, row):
    """`(replaced_by, why)`: the book that is the paper, held and kept, or `None`; `why` says why a held one does not count yet."""
    owner = ident.lookup("arxiv", paper)
    if owner and crawlfetch.owners(store, owner) and store.read_book(owner).get("state") == "active":
        return owner, None
    why = None
    for other in dict.fromkeys([*([owner] if owner else []), *holders.get(paper, []), *_copies(conn, row)]):
        entry = crawl.get(other)
        if other == book or entry is None:
            continue
        if entry["state"] != "active":
            if "crawl_held" in crawlbooks._names(entry["events"]):
                why = why or PAPER_HELD
            continue
        kept, finished = _state_of_paper(entry)
        if kept and finished:
            return other, None
        why = PAPER_UNFINISHED
    return None, why


def _queue_refusal(store, ident, book, paper, row):
    """Why the row of this abstract-page book cannot be put back so that the fetch takes the paper, or `None`."""
    if row is None:
        return NO_ROW
    if row["status"] != "kept":
        return ROW_SAYS.get(row["status"], "its queue row is not kept")
    if row["book_id"] != book:
        return OTHER_BOOK
    try:
        address = webaddr.canon_address(row["address"])          # the fetch step decides paper or page by the row's address, not the book's
    except KbError:
        return OTHER_ADDRESS
    if crawlfetch._arxiv_id(address) != paper:
        return OTHER_ADDRESS
    held = ident.lookup("url", address)
    if held and crawlfetch.owners(store, held):
        return NOT_TAKEN
    held = ident.lookup("arxiv", paper)
    return NOT_TAKEN if held and not crawlfetch.adoptable(store, held, row["id"]) else None


def _gather(store, conn):
    """`(queue, put_away, skipped)`, read only."""
    scan = crawlbooks.scan_crawl_books(store)
    crawl = {e["id"]: e for e in scan.entries}
    roots, holders = {}, {}
    for book in crawl:
        roots[book] = store.read_book(book)
        keys = roots[book].get("identity_keys")
        key = keys.get("arxiv") if isinstance(keys, dict) else None
        if isinstance(key, str):
            holders.setdefault(key, []).append(book)
    ident = identity.Identity(store.cfg["index_root"])
    queue, put_away, skipped = [], [], []
    for book, entry in crawl.items():
        root = roots[book]
        paper = _abstract_of(root)
        if paper is None or entry["state"] != "active":
            continue
        names = crawlbooks._names(entry["events"])          # the live events: a rejection that was overturned does not count
        if "crawl_rejected" in names:
            skipped.append({"book": book, "why": REJECTED})
            continue
        if "reshelved" not in names and "crawl_unplaced" not in names:
            skipped.append({"book": book, "why": UNFINISHED})
            continue
        row = _row(conn, entry["found"].get("candidate"))
        replaced_by, why = _paper(store, ident, crawl, holders, conn, book, paper, row)
        item = {"book": book, "paper": paper, "title": textutil.clean(str(root.get("title") or ""), TITLE)}
        if replaced_by is not None:
            put_away.append(dict(item, replaced_by=replaced_by))
            continue
        why = why or _queue_refusal(store, ident, book, paper, row)
        if why:
            skipped.append({"book": book, "why": why})
        else:
            queue.append(dict(item, row=row["id"]))
    return queue, put_away, skipped


def _digest(queue, put_away):
    lines = sorted([f"q {i['book']} {i['paper']}" for i in queue] + [f"p {i['book']} {i['replaced_by']}" for i in put_away])
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:32]


def _listed(queue, put_away, skipped):
    return {"queue": [{k: v for k, v in i.items() if k != "row"} for i in queue], "put_away": put_away, "skipped": skipped, "digest": _digest(queue, put_away)}


def listing(store, conn):
    """What the command would do, with the digest of it: `{"queue", "put_away", "skipped", "digest"}`. Writes nothing."""
    return _listed(*_gather(store, conn))


def apply(store, digest, now):
    """Do what the list whose digest is `digest` says. `KbError`, with nothing written, when the digest is not 32 hexadecimal characters, when a crawl run holds the run lock or when the list is not the one that was
    shown. Returns `{"queued", "put_away", "skipped"}`. A book to put away gets the event `crawl_replaced` and then the state `removed`; a stop between the two leaves an active book with the event, which the next
    run finishes. No queue row of a put-away book changes."""
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise KbError("--digest is the 32 characters that the listing printed")
    index_root = store.cfg["index_root"]
    lock = crawlguard.acquire_run_lock(index_root)
    if lock is None:
        raise KbError("a crawl run holds the run lock: stop it (the stop file) and wait for it to end, then run this again")
    with lock, closing(crawlqueue.connect(index_root)) as conn:
        queue, put_away, skipped = _gather(store, conn)
        if _digest(queue, put_away) != digest:
            raise KbError("the list is not the one that was shown: run the listing again and read it")
        queued, removed = [], []
        for item in queue:
            crawlstate.requeue_kept(conn, item["row"], item["book"], now)
            queued.append(item["book"])
        for item in put_away:
            crawlbooks.record_replaced(store, item["book"], item["replaced_by"])          # False when a stop left the event written: the state is what is missing
            store.set_state(item["book"], "removed")
            removed.append(item["book"])
        return {"queued": queued, "put_away": removed, "skipped": skipped}


def command(store, now, digest, is_tty):
    """What `python3 -m kb abstract-refetch [--digest D]` runs: the listing, or with a digest the two steps, which **need the owner's terminal**."""
    if digest is not None:
        if not is_tty():
            raise KbError("changing the queue and putting books away needs your own terminal")
        return apply(store, digest, now)
    with closing(crawlqueue.connect(store.cfg["index_root"])) as conn:
        return listing(store, conn)
