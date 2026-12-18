"""Reopen the bot checks that were rejected as papers (plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment D).

Before the judge knew a bot check (`crawljudge.BOT_CHECK`), it scored the wall's text against the shelves and rejected the row on a shelf's reason, so the work was never looked for at another site. `python3 -m kb
rewall-rejected` **lists** the rows to reopen and **writes nothing**; `--digest D` with the digest of that list reopens exactly those rows, in the owner's terminal.

A row is **reopened** when all of these hold: it is `rejected`; its book is a crawl book (it has the event `crawl_found` that names the row) and is `weeded` by a rejection of any stage (the wall's text is too short to convert, or has no sentence for a card, as often as it was judged); and the converted text of the book is a
bot check by the rule of the judge (`crawljudge.is_document`, the reason `BOT_CHECK`). It becomes `failed` with `crawlstate.BOT_CHECK_ROW` (`crawlstate.reopen_rejected`), which `crawlcopies` reads as a refusal, so that the next
lookup asks OpenAlex for another open copy. **The book is not changed** (it stays weeded, with the reason it was rejected for), and **no refusal is counted for the site**: the day of the wall is long past, and what the lookup
may not use is read from the stored wall by `crawlcopies` (`wall_site`). A book whose text cannot be read is named and skipped.

A **kept** book that is a bot check (a wall that scored over the shelf threshold) is only **named**, with its id, for `withdraw-kept`: it stands in the library as a book and this command never changes a book or a kept row.

The command takes the crawl's run lock for the change and **refuses while a crawl run holds it**. The digest is of the rows and books listed; a list that changed since the preview is refused and nothing is written. The listing opens
the queue read only; no model is called and no request is made."""
import hashlib
import re
from contextlib import closing

from . import KbError, crawlbooks, crawlguard, crawljudge, crawlplan, crawlqueue, crawlstate, crawlstatus, textutil

MAX_BOOKS = 20000                 # the most crawl books looked at in one run
TITLE = 120
_DIGEST = re.compile(r"[0-9a-f]{32}")
UNREADABLE = "its converted text cannot be read"


def _row(conn, ident):
    if type(ident) is not int:
        return None
    cur = conn.execute("SELECT * FROM candidates WHERE id = ?", (ident,))
    found = cur.fetchone()
    return None if found is None else dict(zip([d[0] for d in cur.description], found))


def _is_wall(store, plan, book):
    """`True` or `False` for the converted text of a book, `None` when it cannot be read."""
    try:
        version = store.read_book(book).get("current_version")
        _, text = crawljudge.converted_text(store, book, version)
        ok, reason = crawljudge.is_document(text, plan)
    except (KbError, OSError, ValueError, UnicodeError):
        return None
    return reason == crawljudge.BOT_CHECK and not ok


def _gather(store, conn, plan):
    """`(reopen, kept, skipped, truncated)`, read only: the rows to reopen (`{"row", "book", "title"}`), the kept books that are bot checks (`{"book", "row", "title"}`) and the books whose text cannot be read."""
    reopen, kept, skipped, truncated = [], [], [], False
    looked = 0
    for entry in crawlbooks.scan_crawl_books(store).entries:
        row = _row(conn, entry["found"].get("candidate"))
        if row is None or row["book_id"] != entry["id"]:
            continue
        rejected = crawljudge._newest(crawlbooks.live(entry["events"]), "crawl_rejected")
        if row["status"] == "rejected":
            if entry["state"] != "weeded" or rejected is None or rejected.get("reason") == crawljudge.BOT_CHECK:
                continue
        elif not (row["status"] == "kept" and entry["state"] == "active" and rejected is None):
            continue
        if looked >= MAX_BOOKS:
            truncated = True
            break
        looked += 1
        wall = _is_wall(store, plan, entry["id"])
        if wall is None:
            skipped.append({"book": entry["id"], "why": UNREADABLE})
        elif wall:
            try:
                title = textutil.clean(str(store.read_book(entry["id"]).get("title") or ""), TITLE)
            except (KbError, OSError, ValueError):
                title = ""
            (reopen if row["status"] == "rejected" else kept).append({"row": row["id"], "book": entry["id"], "title": title})
    return reopen, kept, skipped, truncated


def _digest(reopen):
    return hashlib.sha256(("rewall\n" + "\n".join(sorted(f"{i['row']} {i['book']}" for i in reopen))).encode("utf-8")).hexdigest()[:32]


def _listed(reopen, kept, skipped, truncated):
    return {"reopen": [{"row": i["row"], "book": i["book"], "title": i["title"]} for i in reopen], "kept_walls": [{"book": i["book"], "title": i["title"]} for i in kept],
            "skipped": skipped, "counts": {"reopen": len(reopen), "kept_walls": len(kept), "skipped": len(skipped)},
            "notes": [f"only the first {MAX_BOOKS} books were looked at"] if truncated else [], "digest": _digest(reopen)}


def listing(store, index_root, plan=None):
    """What the command would do, with the digest of it. Reads the queue read only and the library; writes nothing, calls no model and makes no request. `KbError` for a queue that is missing or cannot be read."""
    plan = plan or crawlplan.defaults()
    opened = crawlstatus.open_queue(index_root)
    if opened.status != "ok":
        raise KbError(f"the queue cannot be read ({opened.status}{': ' + opened.reason if opened.reason else ''})")
    try:
        return _listed(*_gather(store, opened.conn, plan))
    finally:
        opened.conn.close()


def apply(store, digest, now, plan=None):
    """Reopen the rows of the list whose digest is `digest`. `KbError`, with nothing written, when the digest is not 32 hexadecimal characters, when a crawl run holds the run lock, when nothing is listed or when the list is not
    the one that was previewed. Returns `{"reopened": [rows], "kept_walls": [books]}`. A second run finds nothing to reopen and is refused."""
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise KbError("--digest is the 32 characters that the listing printed")
    plan = plan or crawlplan.defaults()
    index_root = store.cfg["index_root"]
    lock = crawlguard.acquire_run_lock(index_root)
    if lock is None:
        raise KbError("a crawl run holds the run lock: stop it (the stop file) and wait for it to end, then run this again")
    with lock, closing(crawlqueue.connect(index_root)) as conn:
        reopen, kept, _, _ = _gather(store, conn, plan)
        if not reopen:
            raise KbError("no row is listed to reopen")
        if _digest(reopen) != digest:
            raise KbError("the list is not the one that was previewed: run the listing again and read it")
        done = []
        for item in reopen:
            crawlstate.reopen_rejected(conn, item["row"], crawlstate.BOT_CHECK_ROW, now)
            done.append(item["row"])
        return {"reopened": done, "kept_walls": [i["book"] for i in kept]}


def command(store, now, digest, is_tty, plan=None):
    """What `python3 -m kb rewall-rejected [--digest D]` runs: the listing, or with a digest the change, which **needs the owner's terminal**."""
    if digest is not None:
        if not is_tty():
            raise KbError("changing the queue needs your own terminal")
        return apply(store, digest, now, plan)
    return listing(store, store.cfg["index_root"], plan)
