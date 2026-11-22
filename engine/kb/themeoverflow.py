"""The books that the window of a model cannot take: a note kept in the index root for each, so that a later plan leaves them out.

A theme call that the bridge answers with `context_overflow` (`models.ContextOverflow`) is the same call next time: the piece, the prompt and the window have not changed. Left alone, the idle window of the crawl plans
the same book again every minute, fails after the same 45 seconds and makes nothing (the live crawl of 2026-11-22 lost a day so). This file notes, for one book and version, the extraction it overflowed with, so that `themerun.plan`
leaves the book out (`set_aside`) until its version, the extraction model, the prompt or the piece size (`themeextract.PIECE_BYTES`) changes, or the plan is asked for with `again`. The window of the model and its estimate of
bytes per token are the bridge's and are not seen here: after changing them, plan with `again` or delete the file.

    <index root>/card-runs/theme-set-aside/<book>-<version>.json
      {"format": 1, "book_id": ..., "version_id": ..., "model": ..., "prompt_version": ..., "piece_bytes": ...}

The file holds no text of a book and none of a reply. It is derived data that can be deleted at any time (the book is then tried once more), and it is written and read with the functions of `cardstate` that the other files of the
index root use: private folders, no link followed, one rename, a file of another user or readable by others refused. The folder is named like a run of the card queue (`RUN`) so that those functions serve it; it holds no run, and
`themerun` leaves it out of the runs it lists."""
import json

from . import KbError, cardstate

FORMAT = 1
RUN = "theme-set-aside"
_KEYS = {"format", "book_id", "version_id", "model", "prompt_version", "piece_bytes"}


def _check(extraction, piece_bytes):
    if not isinstance(extraction, dict) or set(extraction) != {"model", "prompt_version"} or not all(isinstance(extraction[k], str) and extraction[k] for k in extraction):
        raise KbError("an extraction is a model and a prompt version, each text")
    if type(piece_bytes) is not int or piece_bytes < 1:
        raise KbError("a piece size is a whole number of bytes, at least 1")


def write(index_root, book_id, version_id, extraction, piece_bytes):
    """Note that the book overflowed with this extraction and piece size, replacing an earlier note. Refuses what is not a book, a version, an extraction or a size."""
    cardstate._names(RUN, book_id, version_id)
    _check(extraction, piece_bytes)
    doc = {"format": FORMAT, "book_id": book_id, "version_id": version_id, "model": extraction["model"], "prompt_version": extraction["prompt_version"], "piece_bytes": piece_bytes}
    cardstate._put(index_root, RUN, f"{book_id}-{version_id}.json", (json.dumps(doc, allow_nan=False) + "\n").encode("ascii", "replace"))


def read(index_root, book_id, version_id):
    """`{"model", "prompt_version", "piece_bytes"}` of the note, or None when there is no note. Refuses a file that is not as described."""
    _, name = cardstate._names(RUN, book_id, version_id)
    doc = cardstate._get(index_root, RUN, name)
    if doc is None:
        return None
    if set(doc) != _KEYS or type(doc["format"]) is not int or doc["format"] != FORMAT or doc["book_id"] != book_id or doc["version_id"] != version_id:
        raise KbError("the note of a book that overflowed is not as described")
    held = {"model": doc["model"], "prompt_version": doc["prompt_version"], "piece_bytes": doc["piece_bytes"]}
    _check({"model": held["model"], "prompt_version": held["prompt_version"]}, held["piece_bytes"])
    return held


def remove(index_root, book_id, version_id):
    """Delete the note, and what a crash left beside it, if there are any."""
    cardstate.remove(index_root, RUN, book_id, version_id)


def held(index_root, book_id, version_id, extraction, piece_bytes):
    """Whether the book is left out: a note exists for this book, version, extraction model, prompt version and piece size. A note that cannot be read holds nothing (the book is tried again)."""
    try:
        note = read(index_root, book_id, version_id)
    except KbError:
        return False
    return note is not None and note == {"model": extraction["model"], "prompt_version": extraction["prompt_version"], "piece_bytes": piece_bytes}
