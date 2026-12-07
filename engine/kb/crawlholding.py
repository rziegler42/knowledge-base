"""The `holding` shelf for a crawl book that the judge kept by its topic (the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; the plan of the same date, Increment A),
or by a shelf the system made (the plan `2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf`; the same event, with a reason that names the shelf).

`set_on_holding(store, book_id, reason)` sets the book on the shelf `holding`, reads the shelf back, and then writes the event `crawl_held_by_topic` (`crawlbooks.record_held_by_topic`), which is not terminal: the book is
still unfinished work and gets its card, because a topic is loaded by card vectors. The shelf is set first, so that a death between the two writes leaves a book on `holding` with no event, and a second call finishes it. What the
engine does with a book on `holding` is in `crawlmove` (it leaves the book there and ends it with `crawl_unplaced`, and asks no model). The report does not name such a book yet (the plan's Increment H shows the books on
`holding` in `crawl-status`). This module is the only place where a crawl book is put on `holding`; it opens no model and no network, and it never touches a book the crawl did not file or one that is not active. It takes no
lock: its caller, the judge, does (Increment C of the plan)."""
from . import KbError, crawlbooks

HOLDING = "holding"                                                    # the shelf of the books that fit no shelf yet (`docs/specs/shelf.md`)


def set_on_holding(store, book_id, reason):
    """Set a crawl book on `holding` with one `crawl_held_by_topic` event. Returns whether the event was written now: `False` for a book that has a terminal event or the event already, which is left as it is. A reason that
    is not text or is empty, and a book the crawl did not file, are refused and nothing is written. A book that is not active is left as it is."""
    if crawlbooks.check_held_by_topic(store, book_id, reason) is None:
        return False
    if store.read_book(book_id).get("state") != "active":
        return False
    store.set_shelf(book_id, HOLDING)
    if store.read_book(book_id).get("shelf") != HOLDING:
        raise KbError("the shelf read back is not the one set")
    return crawlbooks.record_held_by_topic(store, book_id, reason)
