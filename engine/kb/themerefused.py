"""The books whose themes the idle window of the crawl could not make for a reason that is the book's: a note kept in the index root for each, so that a later
window plans them after the others (plan `2027-01-01-try-books-whose-themes-failed-before-after-the-others-in-the-idle-window`).

A book whose themes are refused is the first of each batch, oldest first, and a short window can spend all its themes' time on it. The records of the runs cannot
remember it: a new record is written for every batch and only the newest are read, and a book moved to the back leaves no new failure in them, so its failure would
age out and the book come back to the front. This note does not age out: `crawlidle` raises its count when the book's themes fail in a window for a reason that is
the book's, and removes it when the window makes the book. It changes only the order: a noted book is still planned when the batch has room.

    <index root>/card-runs/theme-refused/<book>-<version>.json
      {"format": 1, "book_id": ..., "version_id": ..., "count": <1 to TOP>}

The file holds no text of a book and none of a reply. It is derived data that can be deleted at any time (the book then takes its place by age again), and it is
written and read with the functions of `cardstate` that the other files of the index root use: private folders, no link followed, one rename, a file of another
user or readable by others refused. The folder is named like a run of the card queue (`RUN`) so that those functions serve it; it holds no run, and `themerun`
leaves it out of the runs it lists. The owner's `themes-run` neither reads nor writes it."""
import json

from . import KbError, cardstate

FORMAT = 1
RUN = "theme-refused"
TOP = 1_000_000                               # the highest count; a raise past it keeps it
_KEYS = {"format", "book_id", "version_id", "count"}


def _check_count(n):
    if type(n) is not int or not 1 <= n <= TOP:
        raise KbError(f"the count of a note is a whole number from 1 to {TOP}")


def write(index_root, book_id, version_id, n):
    """Note the book's version with the count `n`, replacing an earlier note. Refuses what is not a book, a version or a count."""
    _, name = cardstate._names(RUN, book_id, version_id)
    _check_count(n)
    doc = {"format": FORMAT, "book_id": book_id, "version_id": version_id, "count": n}
    cardstate._put(index_root, RUN, name, (json.dumps(doc, allow_nan=False) + "\n").encode("ascii"))


def read(index_root, book_id, version_id):
    """The count of the note, or None when there is none. Refuses a file that is not as described."""
    _, name = cardstate._names(RUN, book_id, version_id)
    doc = cardstate._get(index_root, RUN, name)
    if doc is None:
        return None
    if set(doc) != _KEYS or type(doc["format"]) is not int or doc["format"] != FORMAT or doc["book_id"] != book_id or doc["version_id"] != version_id:
        raise KbError("the note of a book whose themes failed is not as described")
    _check_count(doc["count"])
    return doc["count"]


def count(index_root, book_id, version_id):
    """The count of the note, 0 when there is none, **and 0 when it cannot be read**: a note that is not as described holds nothing (the book takes its place by age)."""
    try:
        return read(index_root, book_id, version_id) or 0
    except KbError:
        return 0


def raise_count(index_root, book_id, version_id):
    """Add one to the count of the note, or write one with a count of 1; a note that cannot be read is written again from 1. Returns the new count. Refuses what is
    not a book or a version, and a note that cannot be written (`KbError`)."""
    n = min(count(index_root, book_id, version_id) + 1, TOP)
    write(index_root, book_id, version_id, n)
    return n


def remove(index_root, book_id, version_id):
    """Delete the note, and what a crash left beside it, if there are any."""
    cardstate.remove(index_root, RUN, book_id, version_id)
