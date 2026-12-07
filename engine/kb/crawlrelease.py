"""Release the crawl books that the scan held only for embedded content or a meta refresh (the plan `2026-12-07-release-the-books-held-for-embedded-content-or-a-meta-refresh`, Increment B).

The crawl's scan holds a book for the findings its plan names (`crawlsteps`): the book is filed, weeded and kept on disk, and never converted, indexed, carded or moved. Most books held for `embedded_content` embedded
only an analytics frame, and the converter loads nothing that a frame points to, so the owner may put them back to work. `python3 -m kb release-held` **lists** the books that may be released and **writes nothing**;
`--digest D` with the digest of that list releases exactly those books, and nothing else, in the owner's terminal.

A book is listed only when all of these hold: the crawl filed it and its state is `weeded`; its `crawl_found` carries the digest of an approved plan (only those are the crawl's work); it has a `crawl_held` in force whose
kinds are a non-empty set of `crawlbooks.RELEASABLE` (`embedded_content`, `meta_refresh`) and nothing else; it has no other terminal event in force; and it was never released before (a book is released once). **The
listing reads no stored page**: what it prints comes from the book's events and root file only (its address, its crawl topic, its kinds and its title), each cleaned of control and escape characters and cut, because a
page chose it. The digest is of the books and their kinds.

**A release is all or nothing at its check.** With the crawl's run lock (refused while a crawl run holds it) and the catalog lock held, the whole list is made again from the library and its digest compared with `D`
before any book is changed; a list that differs by one book is refused and nothing is written. Then, for each book, **the state goes back to `active` first** and then `crawl_released` (`crawlbooks.record_released`) is
written: a stop between the two leaves an active book with its hold in force, which the next run's `finish_weeds` weeds again, and which this command then lists again; a stop after the event leaves a book that the next
run takes through its steps (convert, index, judge, card, proposal, move), as it does any book. The release supersedes the hold for every reader of `crawlbooks.live`, and `crawlsteps` holds the book again only for a kind
it was not released from. The command calls no model and makes no request."""
import hashlib
import re

from . import KbError, catalog, crawlbooks, crawlguard, textutil

MAX_BOOKS = 2000                           # the most books one listing gives
TITLE = 120
ADDRESS = 300
TOPIC = 120
_DIGEST = re.compile(r"[0-9a-f]{32}")


def _eligible(entry, approved):
    """The kinds of the hold in force of a book that may be released, sorted, or None."""
    if entry["state"] != "weeded" or not crawlbooks._approved(entry["found"], approved):
        return None
    events = entry["events"]
    if crawlbooks.RELEASED in [e.get("event") for e in events if isinstance(e, dict)]:
        return None
    if any(name in crawlbooks.TERMINAL and name != "crawl_held" for name in crawlbooks._names(events)):
        return None
    held = [e for e in crawlbooks.live(events) if isinstance(e, dict) and e.get("event") == "crawl_held"]
    kinds = held[0].get("kinds") if len(held) == 1 else None                 # exactly one hold in force, as `crawlbooks.record_released` asks
    if not isinstance(kinds, list) or not kinds or not all(isinstance(k, str) for k in kinds) or not set(kinds) <= crawlbooks.RELEASABLE or len(set(kinds)) != len(kinds):
        return None
    return sorted(kinds)


def _address(events):
    filed = next((e for e in events if isinstance(e, dict) and e.get("event") == "filed"), {})
    address = filed.get("address_final") or filed.get("address_asked")
    return textutil.clean(address, ADDRESS) if isinstance(address, str) else None


def gather(store, approved):
    """`(rows, truncated)`: the books that may be released, in the order found, to `MAX_BOOKS`, each `{"book", "kinds", "address", "topic", "title"}`. Reads the events and root files; no stored page."""
    rows, truncated = [], False
    for entry in crawlbooks.scan_crawl_books(store).entries:
        kinds = _eligible(entry, approved)
        if kinds is None:
            continue
        if len(rows) >= MAX_BOOKS:
            truncated = True
            break
        try:
            title = store.read_book(entry["id"]).get("title")
        except KbError:
            title = None
        topic = entry["found"].get("topic")
        rows.append({"book": entry["id"], "kinds": kinds, "address": _address(entry["events"]), "topic": textutil.clean(topic, TOPIC) if isinstance(topic, str) else None,
                     "title": textutil.clean(title, TITLE) if isinstance(title, str) else None})
    return rows, truncated


def _digest(rows):
    return hashlib.sha256("\n".join(sorted(f"{r['book']} {','.join(r['kinds'])}" for r in rows)).encode("utf-8")).hexdigest()[:32]


def listing(store, approved):
    """What the command would release, with the digest of it: `{"ready", "count", "notes", "digest"}`. Writes nothing."""
    rows, truncated = gather(store, approved)
    return {"ready": rows, "count": len(rows), "notes": [f"only the first {MAX_BOOKS} books are listed; release them and run this again for the rest"] if truncated else [], "digest": _digest(rows)}


def release(store, approved, digest):
    """Release the books of the list whose digest is `digest`. `KbError`, with nothing written, when the digest is not 32 hexadecimal characters, when a crawl run holds the run lock, when nothing is listed or when the list is
    not the one that was previewed. Returns `{"released"}`, the ids. A failure part way through raises: the books before it are released, the one it stopped at is finished by the next run's `finish_weeds`."""
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise KbError("--digest is the 32 characters that the listing printed")
    index_root = store.cfg["index_root"]
    lock = crawlguard.acquire_run_lock(index_root)
    if lock is None:
        raise KbError("a crawl run holds the run lock: stop it (the stop file) and wait for it to end, then run this again")
    with lock, catalog.lock(index_root):
        rows, _ = gather(store, approved)
        if not rows:
            raise KbError("no book is listed to release")
        if _digest(rows) != digest:
            raise KbError("the list is not the one that was previewed: run the listing again and read it")
        released = []
        for row in rows:
            store.set_state(row["book"], "active")
            if not crawlbooks.record_released(store, row["book"], row["kinds"]):
                store.set_state(row["book"], "weeded")
                raise KbError(f"the book {row['book']} changed under the lock; {len(released)} books were released before it: run the listing again")
            released.append(row["book"])
        return {"released": released}


def command(store, digest, is_tty):
    """What `python3 -m kb release-held [--digest D]` runs: the listing, or with a digest the release, which **needs the owner's terminal** (`is_tty()`). The approved digests are read from the index."""
    if digest is not None and not is_tty():
        raise KbError("releasing the books needs your own terminal")
    approved = crawlbooks.approved_digests(store.cfg["index_root"])
    return listing(store, approved) if digest is None else release(store, approved, digest)
