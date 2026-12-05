"""The decay of topic weights as a field fills (`docs/specs/crawl-topics.md`, "Weights fall as a field fills"; plan
`2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, increment D).

Once a UTC day, before the day's queries, each topic's **novelty** is measured on the books the library already holds, by the method
that increment A measured and the owner's numbers were read from:

- a book counts if its state is `active`, at its current version only;
- the books are in the order of their first `filed` event (the time the book was added when it has none);
- a book's topic is the one of its `crawl_found` event; a book with no topic still counts as an earlier book;
- the closeness of two books is the highest cosine, over the neutral fields both have, of their vectors; a book's score is its highest
  closeness to any active book before it; a book with no vector, or no field shared with an earlier book, is not measured;
- a topic's window is its last `window` measured books, and its novelty is the share of them at or under the threshold. A topic with
  fewer measured books than the window has no novelty and keeps its full weight.

The record (`crawl/topic-decay.json` in the index root, mode 600) keeps each topic's novelty and number of books for the day, and a
reason when the measure could not run. It is outside what the approval covers, so the weights are worked out from it when they are
used, with the approved plan's floor: a weight is the topic's starting weight times `SCALE` times the larger of the floor and the
novelty, so a record that someone else wrote can move a weight only between its floor and its full weight. The weights change only
the day's quota of queries; a queue row keeps its topic's starting weight (the owner's choice), so the fetch order is unchanged."""

import datetime
import json
import math
import os
import re
import sqlite3
import stat

from . import KbError, vectors

FILE = os.path.join("crawl", "topic-decay.json")
FORMAT = 1
SCALE = 100                     # the weights are scaled so that a decayed weight stays a whole number: a seed weight of 1 is 100, its floor 25
MAX_BYTES = 4 * 1024 * 1024
FIELDS = ("neutral_problem", "neutral_approach", "neutral_provides")
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


def path_of(index_root):
    return os.path.join(index_root, FILE)


def day_of(now):
    """The UTC date of an aware time, as `YYYY-MM-DD`."""
    return now.astimezone(datetime.timezone.utc).date().isoformat()


# ---- the measure

def _numpy():
    try:
        import numpy
    except ImportError:
        raise KbError("numpy is not installed: run the crawl with the engine's own python") from None
    return numpy


def book_scores(order, fields, block=512):
    """`{book: score or None}` for the books of `order` (earliest first): the highest closeness to any earlier book over the fields
    both have, or None when the book shares no field with an earlier one. `fields` is `{book: {field: vector}}`. Each book is compared
    only with the books before it, `block` books at a time, so the memory grows with the books and not their square."""
    np = _numpy()
    n = len(order)
    best = np.full(n, -np.inf, dtype=np.float64)
    for field in FIELDS:
        idx = np.array([i for i, b in enumerate(order) if field in fields.get(b, {})], dtype=np.int64)
        if len(idx) < 2:
            continue
        m = np.array([fields[order[i]][field] for i in idx], dtype=np.float64)      # the cosines in 64-bit floats, as increment A's
        m /= np.linalg.norm(m, axis=1, keepdims=True)
        top = np.full(len(idx), -np.inf, dtype=np.float64)
        for lo in range(1, len(idx), block):
            hi = min(len(idx), lo + block)
            sims = m[lo:hi] @ m[:hi].T                       # each row against every book up to the end of the block
            later = np.arange(hi)[None, :] >= np.arange(lo, hi)[:, None]
            sims[later] = -np.inf                            # only books before it
            top[lo:hi] = sims.max(axis=1)
        best[idx] = np.maximum(best[idx], top)
    return {b: (None if not math.isfinite(best[i]) else float(best[i])) for i, b in enumerate(order)}


def novelty_by_topic(entries, scores, window, threshold):
    """`{topic: {"novelty", "books"}}` from `entries`, `(book, topic or None)` in filing order: over each topic's last `window` measured
    books, the share whose score is at or under `threshold`, or None with fewer than `window`; and the topic's number of measured books."""
    measured = {}
    for book_id, topic in entries:
        if topic is None:
            continue
        measured.setdefault(topic, [])
        if scores.get(book_id) is not None:
            measured[topic].append(scores[book_id])
    out = {}
    for topic, got in measured.items():
        if len(got) < window:
            out[topic] = {"novelty": None, "books": len(got)}
        else:
            last = got[-window:]
            out[topic] = {"novelty": round(sum(1 for s in last if s <= threshold) / window, 6), "books": len(got)}
    return out


def _library(store):
    """`[(book, topic or None, version)]` of the active books, in filing order."""
    found = []
    for book_id in store.list_books():
        try:
            root = store.read_book(book_id)
            if root.get("state") != "active":
                continue
            events = store.read_events(book_id)
        except KbError:
            continue
        filed, topic = None, None
        for event in events:
            if not isinstance(event, dict):
                continue
            if event.get("event") == "filed" and filed is None and isinstance(event.get("at"), str):
                filed = event["at"]
            if event.get("event") == "crawl_found" and topic is None and isinstance(event.get("topic"), str):
                topic = event["topic"]
        added = root.get("added") if isinstance(root.get("added"), str) else ""
        found.append((filed or added, book_id, topic, root.get("current_version")))
    found.sort(key=lambda item: (item[0], item[1]))
    return [(book_id, topic, version) for _when, book_id, topic, version in found]


def measure(store, index_root, entry, *, window, threshold):
    """The novelty of each topic on the library: reads the books' records and events through `store` and the file of vectors read-only,
    checked against the embedding `entry` (so one model's vectors are never mixed with another's). Writes nothing."""
    _numpy()
    books = _library(store)
    current = {book_id: version for book_id, _topic, version in books}
    np = _numpy()
    dimension = entry["dimension"]
    conn = vectors.connect(vectors.path_of(index_root), readonly=True)
    fields = {}
    try:
        vectors.check_entry(conn, entry)
        try:
            rows = conn.execute("SELECT book_id, version_id, field, vector FROM vectors")
            for book_id, version_id, field, blob in rows:
                if field not in FIELDS or current.get(book_id) != version_id or not isinstance(blob, bytes) or len(blob) != 4 * dimension:
                    continue
                vector = np.frombuffer(blob, dtype="<f4")            # read straight into numpy, as increment A did: no list of floats
                if not np.all(np.isfinite(vector)) or not np.any(vector):
                    continue                                         # model output is checked when read: finite and not all zeros
                fields.setdefault(book_id, {})[field] = vector
        except sqlite3.Error as e:
            raise KbError(f"the file of vectors cannot be read ({e})") from None
    finally:
        conn.close()
    order = [book_id for book_id, _topic, _version in books if book_id in fields]
    scores = book_scores(order, fields)
    return novelty_by_topic([(book_id, topic) for book_id, topic, _version in books], scores, window, threshold)


# ---- the weights

def weight(start, entry, floor, unserved=False):
    """A topic's weight for the day's quota: `start * SCALE` times the larger of `floor` and its novelty, rounded, at least 1. A topic
    with no entry, or no novelty yet, keeps its full weight. An `unserved` agent topic is at the floor whatever its novelty (plan
    `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment E)."""
    full = start * SCALE
    if unserved:
        return max(1, min(full, round(full * floor)))
    if not entry or entry.get("novelty") is None:
        return full
    factor = max(floor, min(1.0, entry["novelty"]))
    return max(1, min(full, round(full * factor)))


# ---- the record

def _check(record, day):
    if (not isinstance(record, dict) or set(record) != {"format", "day", "topics", "fallback"} or record["format"] != FORMAT
            or not isinstance(record["day"], str) or not _DAY.fullmatch(record["day"]) or not isinstance(record["topics"], dict)
            or not (record["fallback"] is None or isinstance(record["fallback"], str))):
        raise KbError("the record of topic weights is not one this engine writes")
    for topic, entry in record["topics"].items():
        novelty = entry.get("novelty") if isinstance(entry, dict) else None
        if (not isinstance(topic, str) or not isinstance(entry, dict) or set(entry) != {"novelty", "books"}
                or type(entry["books"]) is not int or entry["books"] < 0
                or not (novelty is None or (type(novelty) in (int, float) and math.isfinite(novelty) and 0 <= novelty <= 1))):
            raise KbError("the record of topic weights holds a value that is not one this engine writes")
    return record


def _read(index_root):
    """The record, or None when there is none. A link, a file that is not plain or not the owner's alone, or one that is not what this
    engine writes, is a refusal."""
    path = path_of(index_root)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0))
    except FileNotFoundError:
        return None
    except OSError:
        raise KbError("the record of topic weights cannot be opened (a link is not followed)") from None
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o022 or st.st_size > MAX_BYTES:
            raise KbError("the record of topic weights is not a plain file of its owner's")
        data = f.read(MAX_BYTES + 1)
    try:
        return json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise KbError("the record of topic weights is not JSON") from None


def _write(index_root, record):
    path = path_of(index_root)
    tmp = path + ".tmp"
    if os.path.lexists(tmp):
        os.unlink(tmp)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0), 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(record, f, sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def for_day(index_root, day, compute, measured_today=False):
    """The record of `day`: read if it is the day's, else made by `compute()` (a function giving `{topic: {"novelty", "books"}}`) and
    written, so the weights never change within a day. A measure that fails (a `KbError`: no numpy, no file of vectors) is recorded as
    the starting weights with its reason, for the rest of the day. A record that cannot be read is not replaced: the starting weights
    are used, with the reason, and nothing is written. So is a record lost after the day's measure (`measured_today`, which the caller
    keeps outside the record), and one that cannot be written, so the weights never change within a day."""
    try:
        found = _read(index_root)
        if found is not None:
            _check(found, day)
    except KbError as e:
        return {"format": FORMAT, "day": day, "topics": {}, "fallback": f"the record of topic weights cannot be read, so the starting weights are used: {e}"}
    if found is not None and found["day"] == day:
        return found
    if measured_today:
        return {"format": FORMAT, "day": day, "topics": {}, "fallback": "the record of topic weights of the day was lost after its measure, so the starting weights are used"}
    try:
        topics, fallback = compute(), None
    except KbError as e:
        topics, fallback = {}, f"the starting weights are used: {e}"
    except Exception as e:      # the weights are optional: no error of the measure may stop the crawl
        topics, fallback = {}, f"the starting weights are used: the measure failed ({type(e).__name__})"
    record = _check({"format": FORMAT, "day": day, "topics": topics, "fallback": fallback}, day)
    try:
        _write(index_root, record)
    except OSError as e:
        record = dict(record, topics={}, fallback=f"the record of topic weights cannot be written ({e.strerror}), so the starting weights are used")
    return record
