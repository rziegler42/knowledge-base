"""Put away kept books of agent topics that the owner names (the plan `2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names`, Increment A: the listing).

The floor on closeness to the topic (`topic_floor_closeness`) weeds the books judged from now on. This command is for the books that were kept before it. `withdraw-kept --book ID [--book ID ...] --below N` **lists**, and writes
nothing, the named books that it could put away, and the named books that it could not, each with a reason. **The owner names the books**: the command never picks a book by its own measure, and it lists a named book only when
its closeness to its topic or to one of the topic's test questions (the number the floor measures, `topicsample.closeness`) is under `N`, so that a wrong id above the bound is refused. It calls the entry of `place-embed` on
the owner's network (server `ned`) once for each book and once for each topic.

A book is listed only when all of these hold: the crawl filed it; its state is `active`; the topic on its `crawl_found` event is an agent topic of the store (`topickeep.Keeper.key`); the newest verdict it has is a yes
(`crawl_judged` with `ok` true); it has a terminal event, `reshelved` (every kept book that has its card and its shelf has it, and no crawl step acts on a book that has one, `crawlbooks.crawl_books`), so that nothing
processes it between the writes of a move; no rejection is in force; it has no `crawl_withdrawn` event, or has one and is still `active` (a book **to finish**: a stop left it half done, and the listing says so with
`finish`); its converted text can be read; and its closeness is under `N`. A named book that fails one is in `skipped`, with the reason.

The digest is of the sorted ids that are listed and `N`, not of the figures, which can change in the last place between two runs."""
import hashlib

from . import KbError, crawlbooks, crawlholding, crawljudge, ids, placement, textutil, topickeep, topicsample

MAX_NAMED = 50                              # the most books named in one run of the command
EXTRACT = 300
TITLE = 120
WITHDRAWN = "crawl_withdrawn"
NOT_CRAWL = "the crawl did not file this book"
NOT_ACTIVE = "the book is not active"
NOT_AGENT = "the book is not one that an agent topic brought in"
NOT_KEPT = "the book has no kept verdict"
NOT_SHELVED = "the book is not shelved yet: the crawl has not finished with it"
ON_HOLDING = "the book is on the holding shelf, waiting for a shelf"
REJECTED = "the book has a rejection in force"
WITHDRAWN_ALREADY = "the book is withdrawn already"
UNREADABLE = "its converted text cannot be read"


def _skip(book, why):
    return {"book": book, "why": why}


def _verdict(events):
    newest = crawljudge._newest(events, "crawl_judged")
    return newest is not None and newest.get("ok") is True


def _eligible(entry, keeper):
    """`(key, finish)` for a kept book that may be put away, or the reason that it may not."""
    names = crawlbooks._names(entry["events"])
    withdrawn = WITHDRAWN in [e.get("event") for e in entry["events"] if isinstance(e, dict)]
    if entry["state"] != "active":
        return WITHDRAWN_ALREADY if withdrawn else NOT_ACTIVE
    key = keeper.key(entry["found"].get("topic"))
    if key is None:
        return NOT_AGENT
    if "crawl_rejected" in names:
        return REJECTED
    if not _verdict(crawlbooks.live(entry["events"])):
        return NOT_KEPT
    if "reshelved" not in names:
        return NOT_SHELVED
    return key, withdrawn


def gather(store, keeper, books):
    """`(rows, skipped)`: the named books that may be put away and whose text can be read, each `{"id", "key", "finish", "title", "text", "shelf"}`, and the named books that may not, with the reason."""
    wanted = list(dict.fromkeys(books))
    scan = {e["id"]: e for e in crawlbooks.scan_crawl_books(store).entries}
    rows, skipped = [], []
    for book in wanted:
        entry = scan.get(book)
        if entry is None:
            skipped.append(_skip(book, NOT_CRAWL))
            continue
        got = _eligible(entry, keeper)
        if (got == NOT_SHELVED or not isinstance(got, str)) and store.read_book(book).get("shelf") == crawlholding.HOLDING:
            got = ON_HOLDING                                # a book on `holding` is left alone, whether or not it has `reshelved`
        if isinstance(got, str):
            skipped.append(_skip(book, got))
            continue
        try:
            root = store.read_book(book)
            title, text = crawljudge.converted_text(store, book, root.get("current_version"))
            usable = crawljudge.embedded_text(title, text[:topicsample.CUT_TEXT]).strip()
        except (KbError, OSError, ValueError, UnicodeError):
            usable = ""
        if not usable:
            skipped.append(_skip(book, UNREADABLE))
            continue
        rows.append({"id": book, "key": got[0], "finish": got[1], "title": title, "text": text[:topicsample.CUT_TEXT], "shelf": root.get("shelf")})
    return rows, skipped


def _digest(below, books):
    return hashlib.sha256((repr(float(below)) + "\n" + "\n".join(sorted(books))).encode("utf-8")).hexdigest()[:32]


def _ready(store, cfg, keeper, books, embed):
    """`(ready, rows, skipped)`: the rows under the bound, with the closeness set on each, and what `gather` found. Calls the embedding model."""
    rows, skipped = gather(store, keeper, books)
    if rows:
        topicsample.closeness(cfg, keeper, rows, embed)
    ready = [r for r in rows if r["closeness"] < keeper.cut]
    for row in rows:
        if row["closeness"] >= keeper.cut:
            skipped.append(_skip(row["id"], f"its closeness to its topic, {row['closeness']:.3f}, is not under {keeper.cut:.3f}"))
    return ready, rows, skipped


def listing(store, cfg, keeper, books, embed=None):
    """What the command would put away, with the digest of it: `{"below", "ready", "skipped", "digest"}`. Reads, and calls the embedding model; writes nothing. `KbError` when the model fails."""
    ready, _, skipped = _ready(store, cfg, keeper, books, embed)
    items = [{"book": r["id"], "topic": textutil.clean(keeper.topics[r["key"]][0], TITLE), "closeness": round(r["closeness"], 4), "shelf": textutil.clean(str(r["shelf"]), 80), "finish": r["finish"],
              "title": textutil.clean(r["title"], TITLE), "extract": placement.plain(r["text"], EXTRACT)} for r in ready]
    return {"below": keeper.cut, "ready": items, "skipped": skipped, "digest": _digest(keeper.cut, [r["id"] for r in ready])}


def _named(books):
    if not isinstance(books, list) or not 1 <= len(books) <= MAX_NAMED:
        raise KbError(f"--book is the id of a book, given 1 to {MAX_NAMED} times")
    return [ids.check_id(b) for b in books]


def command(store, cfg, now, below, books, embed=None):
    """What `python3 -m kb withdraw-kept --below N --book ID ...` runs: the listing. The agent topics are read once, read only. `KbError` for a bound that is not a number from 0 to 1, for books that are not
    1 to 50 ids, and for a store of topics that cannot be read or holds none."""
    if type(below) not in (int, float) or not 0 <= below <= 1:
        raise KbError("--below is a number from 0 to 1")
    books = _named(books)
    keeper, why = topickeep.load(store.cfg["index_root"], below, now)
    if keeper is None:
        raise KbError(why or "there are no agent topics")
    if not keeper.topics:
        raise KbError("there are no agent topics")
    return listing(store, cfg, keeper, books, embed)
