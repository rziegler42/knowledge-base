"""A sample of the books of agent topics, for the owner to judge (the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`, Increment D).

`python3 -m kb topic-sample [--limit N]` is **read only**: it writes no file and no event, and changes no book. It lists books that an agent topic brought in, kept and rejected at the judge, each with

- its **closeness to its topic**: the nearest cosine of the embedding of its title and first 1,500 characters (the vector the judge makes, by the entry of `place-embed`) to the topic's text or one of its test questions,
  which is the number the plan's `topic_keep_closeness` is compared with;
- the judge's own verdict, its best schema shelf and that shelf's score, as the book's events hold them (nothing is judged again);
- a short extract of its text (300 characters) and its title (120);
- for a book that has a card: the closeness of each of its topic's test questions to the card, in the space of `card-embed`, which is what `loaded_closeness` is compared with (a different number in a different space,
  measured at the same sitting from the same books and kept apart).

The books are chosen to mix the levels of closeness: they are ordered by closeness and picked at even steps from the nearest to the farthest, so that the owner sees the whole range. The same library gives the same sample.
The owner reads the extracts, says which books are on topic, and the cut-offs are chosen from that; the command sets nothing. It calls two embedding models on the owner's network (server `ned`; the books' texts and the topics'
questions are sent, nothing else), and it is the only thing here that does.

A text, a title or a question is untrusted: each is made plain and cut before it is printed."""
import sqlite3
from contextlib import closing

from . import KbError, crawlbooks, crawljudge, models, placement, shelfvectors, textutil, topicloaded, topickeep, vectors

DEFAULT_LIMIT = 30
MAX_LIMIT = 200
MAX_CANDIDATES = 500                       # the most books whose text is embedded in one run of the command
BATCH = 8                                  # texts to a call of the embedding model
EXTRACT = 300
TITLE = 120
QUESTION = 80
CUT_TEXT = 20_000                          # characters of a book's text that are kept: the judge embeds the first 1,500 once white space is made one space


def _verdict(events):
    """`("kept" | "rejected", score, shelf, reason)` from a book's own events, or None when the judge has not given a verdict that this sample takes."""
    judged, rejected = crawljudge._newest(events, "crawl_judged"), crawljudge._newest(crawlbooks.live(events), "crawl_rejected")
    if judged is not None and judged.get("ok") is True:
        return "kept", crawljudge._number(judged.get("score")), crawljudge._name(judged.get("shelf")), None
    if rejected is not None and rejected.get("stage") == "judge" and crawljudge._number(rejected.get("score")) is not None:
        return "rejected", crawljudge._number(rejected.get("score")), None, crawljudge._name(rejected.get("reason"))
    return None


def candidates(store, keeper):
    """`([{"id", "key", "verdict", "score", "shelf", "reason", "title", "text"}], unreadable, truncated)` for every crawl book of an agent topic that has a verdict this sample takes, oldest first, to `MAX_CANDIDATES`."""
    found, unreadable, truncated = [], 0, False
    for entry in crawlbooks.scan_crawl_books(store).entries:
        key = keeper.key(entry["found"].get("topic"))
        verdict = _verdict(entry["events"]) if key is not None and not any(isinstance(e, dict) and e.get("event") in (crawlbooks.WITHDRAWN, crawlbooks.REPLACED) for e in entry["events"]) else None      # a book the owner put away, or replaced by its paper, is not a book to judge by
        if verdict is None:
            continue
        if len(found) >= MAX_CANDIDATES:
            truncated = True
            break
        try:
            version = store.read_book(entry["id"]).get("current_version")
            title, text = crawljudge.converted_text(store, entry["id"], version)
        except (KbError, OSError, ValueError, UnicodeError):
            unreadable += 1
            continue
        if not crawljudge.embedded_text(title, text[:CUT_TEXT]).strip():          # nothing to embed: the model refuses an empty text, and one such book must not stop the sample
            unreadable += 1
            continue
        found.append({"id": entry["id"], "key": key, "verdict": verdict[0], "score": verdict[1], "shelf": verdict[2], "reason": verdict[3], "title": title, "text": text[:CUT_TEXT]})
    return found, unreadable, truncated


def closeness(cfg, keeper, rows, embed=None):
    """The closeness of each row to its topic, set on the row (`closeness`): the texts go to the entry of `place-embed` a few at a time, and each topic's embeddings are made once."""
    name, entry = shelfvectors.entry_for(cfg)
    sent = [crawljudge.embedded_text(r["title"], r["text"]) for r in rows]
    unit = []
    for start in range(0, len(sent), BATCH):
        unit += crawljudge._embed_texts(cfg, name, entry, sent[start:start + BATCH], embed)
    for row, vector in zip(rows, unit):
        row["closeness"] = keeper.closeness(row["key"], vector, lambda texts: crawljudge._embed_texts(cfg, name, entry, texts, embed), placement.plain)


def pick(rows, limit):
    """`limit` rows at even steps through the rows ordered from the nearest to the farthest from the topic; all of them when there are no more than `limit`. A tie in closeness is broken by the book's id."""
    ordered = sorted(rows, key=lambda r: (-r["closeness"], r["id"]))
    if len(ordered) <= limit:
        return ordered
    if limit == 1:
        return ordered[:1]
    step = (len(ordered) - 1) / (limit - 1)
    return [ordered[round(i * step)] for i in range(limit)]


def card_closeness(store, cfg, keeper, chosen, embed=None):
    """`{book id: [(question, closeness)]}` for the chosen books that have a card whose vector is current: the nearest of the fields `neutral_problem` and `neutral_provides` to each test question of the book's topic, in the
    space of `card-embed`. `KbError` when the card vectors or the entry cannot be read; the caller leaves the figure out and says so."""
    index_root = store.cfg["index_root"]
    name, _ = models.choose(cfg, "card-embed")
    entry = models.registry(cfg)[name]
    wanted = {r["id"] for r in chosen if _active(store, r["id"])}
    asked = {r["key"]: [q for q in keeper.topics[r["key"]][1] if isinstance(q, str) and q] for r in chosen}
    texts = list(dict.fromkeys(q for qs in asked.values() for q in qs))
    if not texts:
        return {}
    got = (embed or (lambda t: models.embed(cfg, name, t, kind="query")))(texts)
    vecs = got.get("vectors") if isinstance(got, dict) else None
    if not isinstance(vecs, list) or len(vecs) != len(texts):
        raise KbError("the reply for the test questions does not hold one vector for each question")
    asked_vector = {q: _unit(v) for q, v in zip(texts, vecs)}
    cards = topicloaded._cards(index_root)
    with closing(vectors.connect(vectors.path_of(index_root), readonly=True)) as conn:
        meta = vectors.check_entry(conn, entry)
        if got.get("model") != meta["model"]:                       # as `topicloaded.measure` asks: the questions must be embedded by the model that made the card vectors
            raise KbError("the model that answered for the test questions is not the one that made the card vectors")
        try:
            rows = conn.execute("SELECT book_id, version_id, field, text_sha256, vector FROM vectors WHERE field IN (?, ?)", topicloaded.FIELDS).fetchall()
        except sqlite3.Error as e:
            raise KbError(f"the file of vectors cannot be read ({e})") from None
    by_book = {}
    for book_id, version_id, field, sha, blob in rows:
        if book_id not in wanted:
            continue
        text = cards.get((book_id, version_id), {}).get(field)
        if text is None or sha != vectors.sha256(text) or store.read_book(book_id).get("current_version") != version_id:
            continue
        try:
            by_book.setdefault(book_id, []).append(_unit(vectors.unpack(blob, entry["dimension"])))
        except KbError:
            continue
    out = {}
    for row in chosen:
        have = by_book.get(row["id"])
        if have:
            out[row["id"]] = [(q, max(sum(a * b for a, b in zip(asked_vector[q], v)) for v in have)) for q in asked[row["key"]]]
    return out


def _active(store, book_id):
    """A book is counted for `loaded_closeness` only when its record says `active` (`topicloaded.available`)."""
    try:
        return store.read_book(book_id).get("state") == "active"
    except KbError:
        return False


def _unit(vector):
    length = sum(x * x for x in vector) ** 0.5
    if not length:
        raise KbError("a vector has no direction")
    return [x / length for x in vector]


def sample(store, cfg, now, limit=DEFAULT_LIMIT, embed=None, card_embed=None):
    """The sample, as a dictionary: counts, notes and `items`, the chosen books from the nearest to their topic to the farthest. Reads; writes nothing."""
    if type(limit) is not int or not 1 <= limit <= MAX_LIMIT:
        raise KbError(f"--limit is a whole number from 1 to {MAX_LIMIT}")
    keeper, why = topickeep.load(store.cfg["index_root"], 0.0, now)
    if keeper is None:
        raise KbError(why or "no agent topics to sample")
    rows, unreadable, truncated = candidates(store, keeper)
    notes = [f"only the first {MAX_CANDIDATES} books were taken"] if truncated else []
    if not rows:
        return {"topics": len(keeper.topics), "books": 0, "unreadable": unreadable, "chosen": 0, "notes": ["no book of an agent topic has a verdict that this sample takes"], "items": []}
    closeness(cfg, keeper, rows, embed)
    chosen = pick(rows, limit)
    cards = {}
    try:
        cards = card_closeness(store, cfg, keeper, chosen, card_embed)
    except KbError:
        notes.append("the closeness of the test questions to the cards was left out: the card vectors, the catalog or the embedding model could not be read")
    items = []
    for n, row in enumerate(chosen, 1):
        items.append({"n": n, "book": row["id"], "topic": textutil.clean(keeper.topics[row["key"]][0], TITLE), "verdict": row["verdict"], "shelf": None if row["shelf"] is None else textutil.clean(row["shelf"], 80), "shelf_score": row["score"], "reason": None if row["reason"] is None else textutil.clean(row["reason"], 160),
                      "closeness": round(row["closeness"], 4), "title": textutil.clean(row["title"], TITLE), "extract": placement.plain(row["text"], EXTRACT),
                      "card": None if row["id"] not in cards else [{"question": textutil.clean(q, QUESTION), "closeness": round(c, 4)} for q, c in cards[row["id"]]]})
    return {"topics": len(keeper.topics), "books": len(rows), "unreadable": unreadable, "chosen": len(items), "notes": notes, "items": items}
