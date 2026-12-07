"""Judge the weeded books of agent topics again, by their topic (the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; the plan of the same date, Increment E).

Before the topic test, the judge weeded every book of an agent topic that no shelf was close enough to (`crawl_rejected`, stage `judge`, a score and the reason `crawljudge.below_threshold` writes; the files kept). `python3 -m kb
rejudge-rejected --closeness N` **lists** the ones that the topic test would keep now, at the closeness `N` (a number from 0 to 1, the plan's `topic_keep_closeness`), and **writes nothing**; `--digest D` with the digest of that
list moves exactly those books, and nothing else, in the owner's terminal. It calls the entry of `place-embed` on the owner's network (server `ned`) once for each book and once for each topic, the same calls the judge makes.

A book is listed only when all of these hold: the crawl filed it and its state is `weeded`; the topic on its `crawl_found` event is an agent topic of the store (`topickeep.Keeper.key`); the rejection in force is of the
stage `judge`, with a score and a reason in the words the judge writes for a shelf that was too far (any other weeding, such as a text too short, a failed conversion or parked tries, is left alone); it has no other terminal
event, no verdict (`crawl_judged`), no rejudging already (a book is rescued once) and no `crawl_held_by_topic` (it was on `holding` once); its converted text can be read; and its closeness to its topic reaches `N`. A book whose text cannot be read is **skipped with a reason**.

A move is, for each book and in this order: the state back to `active`; the event `crawl_rejudged` (`crawlbooks.record_rejudged`, which supersedes the rejection for every reader, `crawlbooks.live`); the shelf `holding`
with the event `crawl_held_by_topic` (`crawlholding.set_on_holding`, under the catalog lock); and the verdict `crawl_judged` with `via` topic. **The state goes first** so that a stop before the event leaves an active book
with a rejection in force, which the recovery of the crawl weeds again, and the book is listed again; a stop after the event leaves an active book with no rejection and no verdict, which the judge judges again at its next
run (it keeps it by its topic when the cut-off is set in the plan, and weeds it again when not). The queue row of the book stays `rejected`: nothing reads that row for a book that was filed. A weeded book left the search
index and its `indexed` stage was put back to pending (`index.forget_inactive`), so the conversion step of the next run indexes it again.

The command takes the crawl's run lock for the whole move and **refuses while a crawl run holds it**. The digest is of the books listed and `N`, not of the figures, which can change in the last place between two calls of the model;
a list that changed since the preview is refused and nothing is written."""
import hashlib
import re

from . import KbError, catalog, crawlbooks, crawlguard, crawlholding, crawljudge, placement, textutil, topickeep, topicsample

MAX_BOOKS = 500                            # the most weeded books looked at in one run of the command
EXTRACT = 300
TITLE = 120
_DIGEST = re.compile(r"[0-9a-f]{32}")
_REASON = re.compile(r"the best shelf is ([A-Za-z0-9._-]{1,120}) at (-?[0-9]\.[0-9]{3}), under the threshold [0-9.e+-]{1,16}")       # what `crawljudge.below_threshold` writes
UNREADABLE = "its converted text cannot be read"
NOT_MOVED = "the book changed since the list was made"
NO_SHELF = "the book could not be put on the holding shelf"


def _eligible(entry, keeper):
    """`(key, shelf, score)` for a weeded book of an agent topic whose rejection in force is a shelf-fit rejection of the judge and that has nothing else written, or None."""
    if entry["state"] != "weeded":
        return None
    key = keeper.key(entry["found"].get("topic"))
    if key is None:
        return None
    names = crawlbooks._names(entry["events"])
    if "crawl_rejected" not in names or "crawl_judged" in names or crawlbooks.REJUDGED in names or crawlbooks.HELD_BY_TOPIC in names:          # (a book that was put on `holding` once keeps its event, which `set_on_holding` would not write again)
        return None
    if any(name in crawlbooks.TERMINAL and name != "crawl_rejected" for name in names):
        return None
    rejected = crawljudge._newest(crawlbooks.live(entry["events"]), "crawl_rejected")
    reason, score = rejected.get("reason"), crawljudge._number(rejected.get("score"))
    found = _REASON.fullmatch(reason) if isinstance(reason, str) else None
    if rejected.get("stage") != "judge" or score is None or found is None:
        return None
    return key, found.group(1), score


def gather(store, keeper):
    """`(rows, skipped, truncated)`: the weeded books that may be judged again, oldest first, to `MAX_BOOKS`, each `{"id", "key", "shelf", "score", "title", "text"}`, and the books whose text cannot be read."""
    rows, skipped, truncated = [], [], False
    for entry in crawlbooks.scan_crawl_books(store).entries:
        got = _eligible(entry, keeper)
        if got is None:
            continue
        if len(rows) + len(skipped) >= MAX_BOOKS:
            truncated = True
            break
        try:
            version = store.read_book(entry["id"]).get("current_version")
            title, text = crawljudge.converted_text(store, entry["id"], version)
            usable = crawljudge.embedded_text(title, text[:topicsample.CUT_TEXT]).strip()
        except (KbError, OSError, ValueError, UnicodeError):
            usable = ""
        if not usable:
            skipped.append({"book": entry["id"], "why": UNREADABLE})
            continue
        rows.append({"id": entry["id"], "key": got[0], "shelf": got[1], "score": got[2], "title": title, "text": text[:topicsample.CUT_TEXT]})
    return rows, skipped, truncated


def _digest(cut, books):
    return hashlib.sha256((repr(float(cut)) + "\n" + "\n".join(sorted(books))).encode("utf-8")).hexdigest()[:32]


def _ready(store, cfg, keeper, embed):
    """`(ready, rows, skipped, truncated)`: the rows that reach the closeness, with it set on each, and what `gather` found. Calls the embedding model."""
    rows, skipped, truncated = gather(store, keeper)
    if rows:
        topicsample.closeness(cfg, keeper, rows, embed)
    return [r for r in rows if r["closeness"] >= keeper.cut], rows, skipped, truncated


def listing(store, cfg, keeper, embed=None):
    """What the command would move, with the digest of it: `{"closeness", "ready", "below", "skipped", "notes", "digest"}`. Reads, and calls the embedding model; writes nothing. `KbError` when the model fails."""
    ready, rows, skipped, truncated = _ready(store, cfg, keeper, embed)
    items = [{"book": r["id"], "topic": textutil.clean(keeper.topics[r["key"]][0], TITLE), "closeness": round(r["closeness"], 4), "shelf": textutil.clean(r["shelf"], 80), "shelf_score": r["score"],
              "title": textutil.clean(r["title"], TITLE), "extract": placement.plain(r["text"], EXTRACT)} for r in ready]
    return {"closeness": keeper.cut, "ready": items, "below": len(rows) - len(ready), "skipped": skipped,
            "notes": [f"only the first {MAX_BOOKS} weeded books were looked at"] if truncated else [], "digest": _digest(keeper.cut, [r["id"] for r in ready])}


def apply(store, cfg, keeper, digest, embed=None):
    """Move the books of the list whose digest is `digest`. `KbError`, with nothing written, when the digest is not 32 hexadecimal characters, when a crawl run holds the run lock, when nothing is listed or when the list is not the
    one that was previewed. Returns `{"moved", "skipped"}`: the ids moved, and the books skipped with a reason: one that changed since the list (left as it was, weeded) and one that could not be put on `holding` (left active with its rejection superseded, so the judge judges it at the next run)."""
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise KbError("--digest is the 32 characters that the listing printed")
    index_root = store.cfg["index_root"]
    lock = crawlguard.acquire_run_lock(index_root)
    if lock is None:
        raise KbError("a crawl run holds the run lock: stop it (the stop file) and wait for it to end, then run this again")
    with lock:
        ready, _, skipped, _ = _ready(store, cfg, keeper, embed)
        if not ready:
            raise KbError("no book is listed to move")
        if _digest(keeper.cut, [r["id"] for r in ready]) != digest:
            raise KbError("the list is not the one that was previewed: run the listing again and read it")
        moved, skipped = [], list(skipped)
        for row in ready:
            book, closeness = row["id"], row["closeness"]
            store.set_state(book, "active")
            if not crawlbooks.record_rejudged(store, book, closeness):
                store.set_state(book, "weeded")
                skipped.append({"book": book, "why": NOT_MOVED})
                continue
            with catalog.lock(index_root):
                crawlholding.set_on_holding(store, book, f"close to its topic, {closeness:.3f}")
                on_holding = store.read_book(book).get("shelf") == crawlholding.HOLDING
            if not on_holding:
                skipped.append({"book": book, "why": NO_SHELF})
                continue
            crawlbooks.record_judged(store, book, row["score"], row["shelf"], True, via="topic", closeness=closeness)
            moved.append(book)
        return {"moved": moved, "skipped": skipped}


def command(store, cfg, now, closeness, digest, is_tty, embed=None):
    """What `python3 -m kb rejudge-rejected --closeness N [--digest D]` runs: the listing, or with a digest the move, which **needs the owner's terminal** (`is_tty()`). The agent topics are read once, read only. `KbError` for a
    closeness that is not a number from 0 to 1, for a store of topics that cannot be read or holds none, and for each refusal of `apply`."""
    if type(closeness) not in (int, float):
        raise KbError("--closeness is a number from 0 to 1")
    if digest is not None and not is_tty():
        raise KbError("moving the books needs your own terminal")
    keeper, why = topickeep.load(store.cfg["index_root"], closeness, now)
    if keeper is None:
        raise KbError(why or "there are no agent topics")
    if not keeper.topics:
        raise KbError("there are no agent topics")
    return listing(store, cfg, keeper, embed) if digest is None else apply(store, cfg, keeper, digest, embed)
