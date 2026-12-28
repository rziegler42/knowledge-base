"""The titles of the papers the crawl filed with none (`docs/specs/population.md`, "Titles of papers filed with none"; the plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`).

Before the crawl gave a paper the title of its OpenAlex work (the plan `2026-12-22-fix-the-crawl-faults-the-traces-found-in-one-approval#C`), a paper whose PDF held no title was filed with none. At each run,
in the refill step, `run` takes the kept rows of OpenAlex with a work number, a book and no title, oldest first; a row whose book (read through the library given, read only) is active, filed by the
crawl, of the kind `paper` and has no title is one to ask about. It asks OpenAlex for the titles of at most `srcopenalex.TITLES_BATCH` such works in one request that sends their numbers and nothing
else, and writes each title found to the rows of its work, with a counter that never resets for each work asked (`title:<work>`), in one transaction (`crawlstate.record_titles`). A row whose book
has a title or is not such a paper has nothing to ask and is not marked, so it is read again at the next run. A work with a book that cannot be read is left whole for another run. With `openalex`
off for the day, or after a refusal, nothing is asked, written or marked; a refusal for the day turns the source off for the day as discovery does. The book is given its title by the fetch step (`crawlfetch`), which
holds the library writable. It reads no environment variable."""
import datetime

from . import KbError, crawlstate, srcopenalex

SOURCE_OFF = "source_off:openalex"       # the counter that discovery keeps for a source that refused today
_ROWS = ("SELECT id, source_id, book_id FROM candidates WHERE source = 'openalex' AND status = 'kept' AND (title IS NULL OR title = '') "
         "AND book_id IS NOT NULL AND book_id != '' AND source_id LIKE 'openalex:W%' ORDER BY id")


def wants_title(root):
    """Whether a book's root is that of an active paper filed by the crawl with no title."""
    return (isinstance(root, dict) and root.get("state") == "active" and root.get("auto_filed") is True and root.get("kind") == "paper"
            and not (root.get("title") if isinstance(root.get("title"), str) else "").strip())


def run(conn, get, now, open_store):
    """One pass, at most one request through `get` (OpenAlex's `get` of the refill). `now` is an aware time; `open_store()` gives the library, read only. Returns None when nothing was asked,
    else `{"asked": works, "found": titles, "refused": reason or None}`."""
    utc_day = now.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d")      # the day of the source's counter, as discovery counts it
    if crawlstate.source_off(conn, utc_day, SOURCE_OFF):
        return None
    rows = conn.execute(_ROWS).fetchall()
    if not rows:
        return None
    try:
        store = open_store()
    except (KbError, OSError, ValueError):
        return None
    by_work = {}                                        # the rows of each work not yet asked about, in the order of their oldest row
    for ident, source_id, book in rows:
        number = srcopenalex.work_number(source_id)
        if number is not None and not crawlstate.title_looked_up(conn, number):
            by_work.setdefault(number, []).append((ident, book))
    works = {}
    for number, held in by_work.items():
        if len(works) == srcopenalex.TITLES_BATCH:
            break
        wanting = []
        try:
            for ident, book in held:
                if wants_title(store.read_book(book)):
                    wanting.append(ident)
        except (KbError, OSError, ValueError):
            continue                                    # a book of the work cannot be read: the whole work is left for another run, so that none of its rows is passed over
        if wanting:
            works[number] = wanting
    if not works:
        return None
    try:
        found = srcopenalex.titles(list(works), get)
    except srcopenalex.SourceRefused as refused:
        if refused.for_day is not False:
            crawlstate.note_source_off(conn, utc_day, SOURCE_OFF)
        return {"asked": len(works), "found": 0, "refused": refused.reason}
    crawlstate.record_titles(conn, {number: (found.get(number), idents) for number, idents in works.items()})
    return {"asked": len(works), "found": sum(1 for number in works if found.get(number)), "refused": None}
