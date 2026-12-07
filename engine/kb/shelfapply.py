"""Make the shelves that `shelfmake.plan` names and move the books to them (the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; the plan of the same date,
Increment G).

`run(store, cfg, schema, planned, rows, ...)` takes the answer of `shelfmake.plan` (`assign`, `make`) and the rows of `shelfmake.holding_books`, and does three things in this order:

1. **It finishes what an earlier pass began**, from the file of shelves the system made alone, whatever the grouping would now say: a book of a row's `books` that is still on `holding` moves to that row's shelf, and a book that
   is on its row's shelf with no `reshelved` line gets one (`action: record`); a row moves or records only a book of its own topic, and a book on any other shelf is left alone. So a stop at any point, after the file was renamed into place and before the first move, between two moves, or between a shelf and its line, is
   finished by the next pass, and a group that holds a book of an earlier shelf makes **no second shelf** (it waits until that book has moved).
2. **It moves the books that the plan assigned to a shelf that exists**: a book near a home shelf of the schema or a shelf of the file on its own (basis `near-shelf`), or a book whose topic has a shelf of the file
   (basis `topic-shelf`), or a book the judge kept by a shelf of the file, to that shelf (`via` judged, basis `near-shelf`); one `reshelved` line for each book, no shelf made.
3. **It makes the shelf of each group the plan names**, one at a time: the name and the scope (`shelfname.choose`, the model of the task `shelf-name` or the topic's own text), the vector of `name. scope` by the entry of
   `place-embed` (the text a shelf of the schema is made from), **one row with the shelf and its vector in one rename** (`libshelves.add`, the slug made by the engine), then the moves.

**A book moves only when it is ended**: it has a terminal event, which the move step writes once the card is made (`crawlmove`). A `reshelved` line is itself a terminal event, so a book moved before its card would never
be given one, and a topic is loaded by card vectors. A book that is not ended waits where it is, is counted in `not_ready`, and is moved by a later pass; its id is in its shelf's row, so no second shelf is made for it.

**A model that fails never leaves a half-made shelf and never leaves a book without one.** A failed call of the naming model writes the event `crawl_shelf_name_failed` on each book of the group, makes nothing, and the pass
stops after `MAX_FAILED_CALLS` of them; a group whose books carry `NAME_TRIES` such events is named by the fallback with no call, so the 30 days always end in a shelf. A failed embedding changes nothing, counts no try and ends the
pass. A file of shelves that cannot be used or written is said in a fixed sentence and no shelf is made. Exceptions of the writes themselves are not caught: a death at any point is healed as above.

Each move holds the catalog lock for that one book (as `crawlmove` does), re-reads the root file and the event log, and refuses a book that is not an active book the crawl filed that has the event `crawl_held_by_topic` (kept by its topic or by a
made shelf) and is on `holding`. The report holds ids, slugs and counts, never a title, a topic or a page's text."""
from . import KbError, agenttopics, catalog, crawlbooks, crawlholding, crawljudge, libshelves, placeapply, shelfname, shelfvectors
from .store import _SHELF

MOVED, RECORDED, NOT_READY, NOT_HELD, LOG_UNUSABLE = "moved", "recorded", "not_ready", "not_held", "log_unusable"
TRY_EVENT = "crawl_shelf_name_failed"
NAME_TRIES = 3                                  # failed calls of the naming model for the books of a group before the topic's own text is used with no call
MAX_FAILED_CALLS = 3                            # failed calls in one pass before it stops
NO_TOPIC_KEY = libshelves.NO_TOPIC
BASES = ("topic-shelf", "near-shelf")
NO_SUCH_SHELF = "the shelf is not one of the schema or of the file of shelves the system made"
FILE_FAILED = "the file of shelves the system made could not be written, so no shelf was made in this pass"
EVENT = placeapply.EVENT


def _held(events):
    return crawlbooks.HELD_BY_TOPIC in crawlbooks._names(events)


def move_book(store, book, to, basis):
    """Move one book from `holding` to the shelf `to` with one `reshelved` line. Returns `MOVED`, or why it was left: `NOT_HELD` (not an active book of the crawl, with the event `crawl_held_by_topic`, on `holding`), `NOT_READY` (not ended yet:
    no terminal event, so it has no card or the move step has not run) or `LOG_UNUSABLE`. A shelf that the store refuses, or a basis that is not one of `BASES`, is a refusal (`KbError`) and nothing is written."""
    if not isinstance(to, str) or not _SHELF.fullmatch(to) or to in (crawlholding.HOLDING, "default"):
        raise KbError("the shelf to move a book to is a shelf of the library other than holding and default")
    if basis not in BASES:
        raise KbError("the basis of a move is one of: " + ", ".join(BASES))
    with catalog.lock(store.cfg["index_root"]):
        try:
            root = store.read_book(book)
            events = store.read_events(book)
        except KbError:
            return NOT_HELD
        if (root.get("state") != "active" or root.get("auto_filed") is not True or crawlbooks._found(events) is None or not _held(events)
                or root.get("shelf") != crawlholding.HOLDING):
            return NOT_HELD
        if not crawlbooks._has_terminal(events):
            return NOT_READY
        if placeapply._log_unusable(store, book):
            return LOG_UNUSABLE
        store.set_shelf(book, to)
        if store.read_book(book).get("shelf") != to:
            raise KbError("the shelf read back is not the one set")
        store.append_event(book, EVENT, **{"from": crawlholding.HOLDING, "to": to, "action": "move", "basis": basis, "via": "crawl"})
    return MOVED


def _record(store, book, shelf, basis):
    """The line of a move whose shelf was set and whose line was not written (a stop between the two): `action: record`, moving nothing."""
    with catalog.lock(store.cfg["index_root"]):
        try:                                                                       # read again under the lock: the scan that found the book may be old
            root, events = store.read_book(book), store.read_events(book)
        except KbError:
            return False
        if (root.get("state") != "active" or root.get("auto_filed") is not True or root.get("shelf") != shelf or not _held(events) or crawlbooks._found(events) is None
                or any(isinstance(e, dict) and e.get("event") == EVENT for e in events) or placeapply._log_unusable(store, book)):
            return False
        store.append_event(book, EVENT, **{"from": crawlholding.HOLDING, "to": shelf, "action": "record", "basis": basis, "via": "crawl"})
    return True


def _count_try(store, book):
    """One `crawl_shelf_name_failed` line for a book, under the lock and only to a log that can take it; a book whose log cannot is left out (the try is then not counted for it)."""
    with catalog.lock(store.cfg["index_root"]):
        try:
            if not placeapply._log_unusable(store, book):
                store.append_event(book, TRY_EVENT, reason=shelfname.FAILED)
        except KbError:
            pass


def _topic_of(events):
    """The topic key of a crawl book as a row of the file stores it, or `NO_TOPIC_KEY`."""
    found = crawlbooks._found(events)
    topic = found.get("topic") if isinstance(found, dict) else None
    return _topic_field(agenttopics.key_of(topic) if isinstance(topic, str) and topic else None)


def finish(store, rows, schema):
    """What an earlier pass left, from the rows of the file of shelves the system made: `{"moved", "recorded", "waiting"}` (book ids). A book of a row that is still on `holding` moves to the row's shelf (it waits when not
    ended); a book kept by its topic that is on its row's shelf with no `reshelved` line gets one. A row moves or records only a book of its own topic, and a book on any other shelf (one the owner chose, or a
    shelf of the schema) is left alone."""
    by_book = {book: row for row in rows for book in row["books"]}
    out = {"moved": [], "recorded": [], "waiting": []}
    for entry in crawlbooks.scan_crawl_books(store).entries:
        book, events = entry["id"], entry["events"]
        if entry["state"] != "active" or not _held(events):
            continue
        try:
            shelf = store.read_book(book).get("shelf")
        except KbError:
            continue
        row = by_book.get(book)
        if row is None or _topic_of(events) != row["topic"]:                          # a row moves only the books of its own topic
            continue
        if shelf == crawlholding.HOLDING:
            status = move_book(store, book, row["slug"], "topic-shelf")
            if status == MOVED:
                out["moved"].append(book)
            elif status == NOT_READY:
                out["waiting"].append(book)
        elif shelf == row["slug"] and not any(isinstance(e, dict) and e.get("event") == EVENT for e in events):
            if _record(store, book, shelf, "topic-shelf"):
                out["recorded"].append(book)
    return out


def _tries(store, book):
    try:
        return sum(1 for e in store.read_events(book) if isinstance(e, dict) and e.get("event") == TRY_EVENT)
    except KbError:
        return 0


_topic_field = libshelves.topic_field


def run(store, cfg, schema, planned, rows, chat=None, embed=None, now=None, stopped=None):
    """Do the work of one pass, as the top of this module says. `chat` is `shelfname.chat_for(cfg)` (or None), `embed` replaces the embedding call in a test, `now` is the time of the pass (a `datetime` with a zone) and
    `stopped` a function that says whether the stop file is there, looked at before each group. Returns a report of ids, slugs and counts."""
    stopped = stopped or (lambda: False)
    report = {"made": [], "moved": [], "recorded": [], "assigned": [], "not_ready": [], "skipped": [], "naming_failed": 0, "embed_failed": False, "stopped": False, "problem": None}

    def moved_to(shelf, book, basis, assigned=False):
        status = move_book(store, book, shelf, basis)
        if status == MOVED:
            report["moved"].append(book)
            if assigned:
                report["assigned"].append(book)
        elif status == NOT_READY and book not in report["not_ready"]:
            report["not_ready"].append(book)

    try:
        made = libshelves.load(store.cfg["index_root"], cfg, schema)
    except KbError:
        made = None
        report["problem"] = libshelves.NOT_USABLE
    if made is not None:
        done = finish(store, made, schema)
        report["moved"] += done["moved"]
        report["recorded"] += done["recorded"]
        report["not_ready"] += [b for b in done["waiting"] if b not in report["not_ready"]]
    known = set(schema.by_slug) | {row["slug"] for row in made or []}
    for item in planned.get("assign", []):
        if stopped():
            report["stopped"] = True
            return report
        if not isinstance(item.get("shelf"), str) or item["shelf"] not in known:
            report["skipped"].append({"shelf": item.get("shelf") if isinstance(item.get("shelf"), str) else None, "why": NO_SUCH_SHELF})
            continue
        basis = "topic-shelf" if item.get("via") == "topic" else "near-shelf"
        for book in item["books"]:
            moved_to(item["shelf"], book, basis, assigned=True)
    if made is None:
        return report
    held = {book for row in made for book in row["books"]}
    by_id = {row["id"]: row for row in rows}
    name, entry = shelfvectors.entry_for(cfg)
    failed = 0
    for item in planned.get("make", []):
        if stopped():
            report["stopped"] = True
            break
        ids = list(item["books"])[:libshelves.BOOKS_MAX]                            # the file takes this many for a shelf; the rest wait for the next pass
        if held.intersection(ids):
            report["skipped"].append({"shelf": None, "why": "a book of the group waits for the shelf that was made for it"})
            continue
        members = [by_id[i] for i in ids if i in by_id]
        topic_text = next((m.get("topic_text") for m in members if m.get("topic_text")), None)
        use = chat if max((_tries(store, i) for i in ids), default=0) < NAME_TRIES else None
        try:
            title, scope, by = shelfname.choose(topic_text, [m.get("title") for m in members], use)
        except shelfname.NamingFailed:
            for i in ids:
                _count_try(store, i)
            failed += 1
            report["naming_failed"] += 1
            if failed >= MAX_FAILED_CALLS:
                break
            continue
        try:
            vector = crawljudge._embed_texts(cfg, name, entry, ["%s. %s" % (title, scope)], embed)[0]
        except KbError:
            report["embed_failed"] = True
            break
        try:
            row = libshelves.add(store, cfg, schema, title, scope, _topic_field(item.get("topic")), ids, vector, now=now)
        except KbError:
            report["problem"] = FILE_FAILED
            break
        held.update(ids)
        report["made"].append({"slug": row["slug"], "trigger": item.get("trigger"), "by": by, "books": len(ids)})
        for book in ids:
            moved_to(row["slug"], book, "topic-shelf")
    return report
