"""When an agent topic is loaded or unserved (`docs/specs/crawl-topics.md`, "Serving a request"; plan
`2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment E).

**Loaded** is measured. Each test question of an outstanding topic is embedded with the model that made the card vectors and
compared with the `neutral_problem` and `neutral_provides` vectors of the **available** books, the higher of the two:

- a book is available when its record says `active` (a book the crawl's scans hold is `weeded`, so it is not), the vector is of its
  current version, the catalog has a card for that version (the book is indexed and carded), and the vector was made from the text the
  card holds now (its `text_sha256`, as a search by meaning checks it);
- a question's **best closeness** is its highest cosine with any available book; it is **answered** at `loaded_closeness` or more;
- a topic is loaded when every question is answered, or when its novelty on the day's record of topic weights (`topicdecay`) is at or
  under `decay_floor` over a full window (`decay_window` measured books: a record that gives a novelty with fewer is not believed).

**Unserved** is counted: `unserved_after` searches in a row that queued nothing new (the streak of its cursor; a search that queued
nothing and held a new row at a stuck site leaves the streak as it was, `topiccursor.HELD`), or its rows of this
life all taken and none kept. A row that was never queued (blocked, or rejected for its type, when it was found) was never taken and
does not count.

The vectors are read read-only and straight into numpy; the questions go to the embedding model on `ned` and nothing else does. This
module writes nothing: the refill writes the states and the closeness to the store (`agenttopics`)."""

import datetime
import math
import sqlite3
from contextlib import closing

from . import KbError, catalog, topicdecay, vectors

FIELDS = ("neutral_problem", "neutral_provides")


class OtherModel(KbError):
    """The card vectors, or the reply for the questions, are not of the embedding model the config sets: a different or unknown model
    is refused and nothing changes (`docs/specs/crawl-topics.md`, "Serving a request")."""


def _cards(index_root):
    """`{(book, version): {field: text}}` of the catalog's cards, for the two fields compared."""
    try:
        with closing(catalog.connect(catalog.path_of(index_root), readonly=True)) as conn:
            rows = conn.execute("SELECT book_id, version_id, card FROM cards").fetchall()
    except sqlite3.Error as e:
        raise KbError(f"the catalog cannot be read ({e})") from None
    out = {}
    for book_id, version_id, stored in rows:
        out[(book_id, version_id)] = {f: vectors._field_text(stored, f) for f in FIELDS}
    return out


def available(store, index_root, entry):
    """`(model, {field: matrix of unit vectors or None})` of the available books (above), for `neutral_problem` and
    `neutral_provides`. The file of vectors is checked against the embedding `entry`: one made by another model is refused. Reads the
    file of vectors and the catalog read-only and each book's record through `store`; writes nothing."""
    np = topicdecay._numpy()
    dimension = entry["dimension"]
    with closing(vectors.connect(vectors.path_of(index_root), readonly=True)) as conn:
        try:
            meta = vectors.check_entry(conn, entry)
        except KbError as e:
            raise OtherModel(str(e)) from None
        try:
            rows = conn.execute("SELECT book_id, version_id, field, text_sha256, vector FROM vectors WHERE field IN (?, ?)", FIELDS).fetchall()
        except sqlite3.Error as e:
            raise KbError(f"the file of vectors cannot be read ({e})") from None
    cards = _cards(index_root)
    roots, found = {}, {f: [] for f in FIELDS}
    for book_id, version_id, field, sha, blob in rows:
        text = cards.get((book_id, version_id), {}).get(field)
        if text is None or sha != vectors.sha256(text) or not isinstance(blob, bytes) or len(blob) != 4 * dimension:
            continue
        if book_id not in roots:
            try:
                root = store.read_book(book_id)
            except KbError:
                root = None
            roots[book_id] = root if isinstance(root, dict) and root.get("state") == "active" else None
        root = roots[book_id]
        if root is None or root.get("current_version") != version_id:
            continue
        vector = np.frombuffer(blob, dtype="<f4").astype(np.float64)
        length = float(np.linalg.norm(vector))
        if not math.isfinite(length) or length == 0:
            continue                                                 # model output is checked when read: finite and not all zeros
        found[field].append(vector / length)
    return meta["model"], {f: (np.vstack(v) if v else None) for f, v in found.items()}


def best_closeness(question_vectors, cards):
    """For each question vector, its highest cosine with any row of `cards` (`{field: matrix of unit vectors or None}`), rounded to six
    places, or None when there is no card or the vector has no length."""
    np = topicdecay._numpy()
    q = np.array(question_vectors, dtype=np.float64)
    norms = np.linalg.norm(q, axis=1)
    usable = np.isfinite(norms) & (norms > 0)
    q[usable] /= norms[usable][:, None]
    best = np.full(len(q), -np.inf)
    for m in cards.values():
        if m is not None and len(m):
            best = np.maximum(best, (q @ m.T).max(axis=1))
    return [round(min(1.0, max(-1.0, float(b))), 6) if ok and math.isfinite(b) else None for b, ok in zip(best, usable)]


def measure(questions, *, cards, model, embed):
    """`{topic: [best closeness or None, ...]}` for `questions` (`{topic: [question, ...]}`). Every distinct question goes to `embed`
    (texts to `{"model", "vectors"}`) in one call; a reply from another model than `model`, the one that made the card vectors, or with
    the wrong number of vectors, is refused."""
    texts = list(dict.fromkeys(q for asked in questions.values() for q in asked))
    if not texts:
        return {}
    got = embed(texts)
    if not isinstance(got, dict) or got.get("model") != model:
        raise OtherModel("the model that answered for the test questions is not the one that made the card vectors")
    vecs = got.get("vectors")
    if not isinstance(vecs, list) or len(vecs) != len(texts):
        raise KbError("the reply for the test questions does not hold one vector for each question")
    best = dict(zip(texts, best_closeness(vecs, cards)))
    return {topic: [best[q] for q in asked] for topic, asked in questions.items()}


def decide(*, best, novelty, books, streak, rows, closeness, floor, unserved_after, window):
    """`"loaded"`, `"unserved"` or None for one outstanding topic:

    - `best`: each test question's best closeness (None for a question with none), or None when the closeness was not measured;
    - `novelty` and `books`: the topic's novelty on the day's record (or None) and its measured books, which must fill `window`;
    - `streak`: its cursor's searches in a row that queued nothing new, or None when the cursors last this run only;
    - `rows`: `(rows, rows still to take, rows kept)` of this life (`rows_of_life`).

    Loaded is looked at first: a topic whose books are available is served, whatever its searches found."""
    if best and all(b is not None and b >= closeness - 1e-9 for b in best):
        return "loaded"
    if novelty is not None and type(books) is int and books >= window and novelty <= floor + 1e-9:
        return "loaded"
    if streak is not None and streak >= unserved_after:
        return "unserved"
    total, waiting, kept = rows
    if total > 0 and waiting == 0 and kept == 0:
        return "unserved"
    return None


def rows_of_life(conn, topic, since):
    """`(rows, still to take, kept)` of the queue rows of `topic` added since `since` (seconds, when the topic last became outstanding),
    so that the rows of an earlier life of the same topic do not count. A row to take is queued (waiting for a try or not) or fetching.
    A row is counted only when it was queued: one the fetch has taken (`tries` above 0) or one still to take. A row found and never
    queued (blocked, or rejected for its type) was never taken. Nor is a queued row that the lists blocked before it was taken
    (`crawlstate`, which does not count a try for it): a topic whose rows all went that way is left to its streak."""
    stamp = datetime.datetime.fromtimestamp(since, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    total, waiting, kept = conn.execute(
        "SELECT COUNT(*), COALESCE(SUM(status IN ('queued', 'fetching')), 0), COALESCE(SUM(status = 'kept'), 0) "
        "FROM candidates WHERE topic = ? AND added >= ? AND (tries > 0 OR status IN ('queued', 'fetching'))", (topic, stamp)).fetchone()
    return total, waiting, kept
