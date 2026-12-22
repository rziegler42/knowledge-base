"""Which books on the `holding` shelf get a shelf, and which go to one that exists (the decision `2026-12-06-keep-agent-topic-books-by-their-topic-and-make-shelves-for-them-automatically`; the plan of the same date,
Increment F). It makes no shelf and moves no book: the naming, the making and the move are Increment G.

`plan(books, shelves, ended, *, group_min, wait_days, near, group_closeness, topics=None)` is **pure**. `books` are `{"id", "topic" (the key of the topic text, or None), "vector", "waited_days"}`, and `"judged"`, the
slug of the made shelf the judge kept the book by, or None; `shelves` is
`{slug: vector}` for the home shelves of the schema and the shelves of the file of shelves the system made; `topics` is `{slug: topic}` for the shelves of the file (as the row keeps it, `libshelves.topic_field`);
`ended` is the set of topic keys that have ended. It answers `{"assign", "make", "wait"}` (the plan `2026-12-07-assign-a-held-book-to-an-existing-shelf-only-when-the-book-itself-is-near-it`, by the owner's choice):

1. **A book whose topic has a shelf the system made goes to it, however far** (`via` "topic"; the nearest, if the topic has two), so that a topic never gets a second shelf. A book with no topic, and a row whose topic
   is `(no topic)`, match nothing.
2. **A book the judge kept by a shelf the system made goes to that shelf** (`via` "judged"; the plan `2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf`), with no new score: a score made
   here can differ in its last places from the judge's, and a book just under `near` would be grouped and, of a seed topic or with no topic, found a shelf. Such a book is never grouped; if that shelf is no longer a
   made shelf, it waits. This holds for a book of any topic or none, after the shelf of its own topic.
3. **A book near a shelf goes to it, alone, whatever else is true.** A book whose cosine with its nearest shelf reaches `near` is assigned to that shelf (`via` "book"); it is not counted toward any group. This is the only
   way onto a shelf of the schema, or a made shelf of another topic: **a group's mean never sends books to a shelf**, because the mean of books that agree can be near a shelf that none of them is near.
4. **A topic that has ended makes one group of whatever of its books are left** (trigger `topic_ended`), however few and however far from one another: the decision names the end of the topic as a trigger on its own. A topic that
   is not in `ended`, a topic that is not in the store of agent topics (a seed topic, an unknown text) and a book with no topic never trigger it.
5. **Close books of one topic make a group when they reach `group_min`** (trigger `group`). The books of a topic are put in clusters, oldest waiting first: a book joins the cluster whose mean it is nearest to if that cosine
   reaches `group_closeness`, else it starts one. Two topics never share a cluster. **`group_closeness` is a starting value that nothing measured** (the plan's Increment D measured the closeness of a book to its topic, not
   of books to one another); it is a plan key so that the owner can change it.
6. **A book that has waited `wait_days` makes a group of itself** (trigger `waited`), so that no book is left on `holding` for ever; the books of its own cluster that are close to it go with it, because a second
   shelf for them a day later would be a duplicate.
7. **Every group makes a shelf, and the groups of one topic that trigger in one pass make one** (with the first of their triggers in `TRIGGERS`); groups of books with no topic stay apart. A shelf's vector for the plan is the
   unit vector of the sum of its books' unit vectors (the first book's, if they cancel).
8. Every other book waits.

A book is in one group only: the shelf of its topic takes it first, then the made shelf it was judged by, then a near shelf, then the end of its topic, then the group of close books, then its own wait. The answer does not depend on the order of the books: they are put in order by how long they waited, then by id, and a
tie between shelves goes to the name that sorts first. Nothing given is changed.

`holding_books`, `ended_topics` and `shelf_vectors` read what `plan` needs from the library, the store of agent topics and the shelves. `holding_books` makes one call of the entry of `place-embed` (the space of the shelf
vectors and of the judge) for a few books at a time, the one model call of this module, and takes the embedding function as a parameter so that a test gives a fake one."""
import datetime
import json
import math

from . import KbError, agenttopics, crawlbooks, crawljudge, crawlholding, libshelves, shelfvectors, topicsample

TRIGGERS = ("topic_ended", "group", "waited")
NO_TOPIC = libshelves.NO_TOPIC
MAX_BOOKS = 500                            # the most books on `holding` that one pass looks at
BATCH = 8                                  # texts to a call of the embedding model
UNREADABLE_TOPICS = "the store of agent topics could not be read, so no topic is taken to have ended in this pass"
UNREADABLE_TEXT = "its converted text cannot be read"
UNKNOWN_AGE = "the time it was put on the holding shelf cannot be read"


# ---- checks

def _number(value, what, low, high, whole=False):
    if type(value) not in ((int,) if whole else (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise KbError(f"{what} is {'a whole number' if whole else 'a number'} from {low} to {high}")
    return value


def _unit(vector, what, dimension=None):
    if not isinstance(vector, (list, tuple)) or not vector or any(type(x) not in (int, float) or not math.isfinite(x) for x in vector):
        raise KbError(f"{what} is a vector of numbers")
    if dimension is not None and len(vector) != dimension:
        raise KbError(f"{what} is not as long as the others")
    length = math.sqrt(sum(x * x for x in vector))
    if not length:
        raise KbError(f"{what} has no direction")
    return [x / length for x in vector]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def _direction(total, fallback):
    """The unit vector of a sum of unit vectors, or `fallback` (a book's vector) when they cancel."""
    length = math.sqrt(sum(x * x for x in total))
    return [x / length for x in total] if length > 1e-12 else list(fallback)


def _mean(vectors):
    return _direction([sum(column) for column in zip(*vectors)], vectors[0])


def _nearest(vector, shelves):
    """`(score, slug)` of the nearest shelf, a tie to the name that sorts first, or None with no shelf."""
    if not shelves:
        return None
    return min(((_dot(vector, v), slug) for slug, v in shelves.items()), key=lambda t: (-t[0], t[1]))


# ---- the plan

def plan(books, shelves, ended, *, group_min, wait_days, near, group_closeness, topics=None):
    topics = {} if topics is None else topics
    if not isinstance(topics, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in topics.items()):
        raise KbError("the topics of the shelves are a map of a shelf's name to text")
    _number(group_min, "the size of a group", 1, 10_000, whole=True)
    _number(wait_days, "the days a book waits", 0.0, 100_000)
    if wait_days <= 0:
        raise KbError("the days a book waits is a number above 0")
    _number(near, "the number for a near shelf", 0, 1)
    _number(group_closeness, "the closeness of books in a group", 0, 1)
    if not isinstance(ended, (set, frozenset)) or not all(isinstance(k, str) for k in ended):
        raise KbError("the ended topics are a set of keys")
    dimension = None
    if books:
        dimension = len(books[0].get("vector") or []) if isinstance(books[0], dict) else None
    if dimension is None and shelves:
        dimension = len(next(iter(shelves.values())))
    made = {}
    for slug, vector in sorted(shelves.items()):
        if not isinstance(slug, str) or not slug:
            raise KbError("a shelf is named by text")
        made[slug] = _unit(vector, f"the vector of the shelf {slug}", dimension)
    seen, items = set(), []
    for item in books:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"] or item["id"] in seen:
            raise KbError("a book is named by an id of its own")
        seen.add(item["id"])
        topic = item.get("topic")
        if topic is not None and not isinstance(topic, str):
            raise KbError("a book's topic is text or none")
        days = item.get("waited_days")
        if type(days) not in (int, float) or not math.isfinite(days) or days < 0:
            raise KbError("the days a book has waited are a number from 0")
        judged = item.get("judged")
        if judged is not None and (not isinstance(judged, str) or not judged):
            raise KbError("the shelf a book was judged by is text or none")
        items.append({"id": item["id"], "topic": topic, "days": float(days), "judged": judged, "vector": _unit(item.get("vector"), f"the vector of the book {item['id']}", dimension)})
    items.sort(key=lambda b: (-b["days"], b["id"]))

    of_topic = {}                                                          # the shelves the system made, by the topic they were made for
    for slug, topic in topics.items():
        if slug in made and topic != NO_TOPIC:
            of_topic.setdefault(topic, {})[slug] = made[slug]
    assign, groups, wait, pool = {}, [], [], []
    for item in items:
        own = of_topic.get(libshelves.topic_field(item["topic"])) if item["topic"] is not None else None
        if own:                                                            # 1. a book of a topic that has a shelf goes to it, however far
            best = _nearest(item["vector"], own)
            slot = assign.setdefault((best[1], "topic"), {"shelf": best[1], "books": [], "via": "topic", "score": best[0]})
            slot["books"].append(item["id"])
            slot["score"] = min(slot["score"], best[0])
            continue
        if item["judged"] is not None:                                     # 2. a book the judge kept by a made shelf goes to that shelf, with no new score; if it is gone the book waits, never grouped
            if item["judged"] in made and item["judged"] in topics:
                score = _dot(item["vector"], made[item["judged"]])
                slot = assign.setdefault((item["judged"], "judged"), {"shelf": item["judged"], "books": [], "via": "judged", "score": score})
                slot["books"].append(item["id"])
                slot["score"] = min(slot["score"], score)
            else:
                wait.append(item["id"])
            continue
        best = _nearest(item["vector"], made)                              # 3. a book near a shelf goes to it alone
        if best is not None and best[0] >= near:
            slot = assign.setdefault((best[1], "book"), {"shelf": best[1], "books": [], "via": "book", "score": best[0]})
            slot["books"].append(item["id"])
            slot["score"] = min(slot["score"], best[0])
        else:
            pool.append(item)
    by_topic = {}
    for item in pool:
        by_topic.setdefault(item["topic"], []).append(item)
    for topic in sorted(by_topic, key=lambda t: (t is None, t or "")):
        rest = by_topic[topic]
        if topic is not None and topic in ended:                           # 4. the end of the topic takes whatever is left of it
            groups.append(("topic_ended", topic, rest))
            continue
        clusters = []                                                      # 5. close books of one topic; each cluster keeps the sum of its books' vectors, so a book costs one dot product for each cluster
        for item in rest:
            best, where = None, None
            for n, cluster in enumerate(clusters):
                score = _dot(item["vector"], _direction(cluster["sum"], cluster["members"][0]["vector"]))
                if score >= group_closeness and (best is None or score > best):
                    best, where = score, n
            if where is None:
                clusters.append({"members": [item], "sum": list(item["vector"])})
            else:
                clusters[where]["members"].append(item)
                clusters[where]["sum"] = [a + b for a, b in zip(clusters[where]["sum"], item["vector"])]
        for cluster in clusters:
            members = cluster["members"]
            if len(members) >= group_min:
                groups.append(("group", topic, members))
            elif any(m["days"] >= wait_days for m in members):             # 6. a book that has waited takes its close companions with it: a second shelf for them would be a duplicate
                groups.append(("waited", topic, members))
            else:
                wait.extend(m["id"] for m in members)

    order = {name: n for n, name in enumerate(TRIGGERS)}
    merged, at = [], {}                                                    # 7. the groups of one topic that trigger in one pass make one shelf; a group's mean never sends it to a shelf
    for trigger, topic, members in groups:
        if topic is not None and topic in at:
            first = merged[at[topic]]
            first[0] = min(first[0], trigger, key=order.get)
            first[2].extend(members)
            continue
        if topic is not None:
            at[topic] = len(merged)
        merged.append([trigger, topic, list(members)])
    make = [{"topic": topic, "books": sorted(m["id"] for m in members), "trigger": trigger, "vector": _mean([m["vector"] for m in members])} for trigger, topic, members in merged]
    make.sort(key=lambda m: (order[m["trigger"]], m["books"][0]))
    out = [dict(a, books=sorted(a["books"])) for _, a in sorted(assign.items(), key=lambda kv: (kv[1]["shelf"], kv[1]["via"], kv[1]["books"]))]
    return {"assign": out, "make": make, "wait": sorted(wait)}


# ---- what the plan is given

def ended_topics(index_root, now):
    """`(keys, why)`: the keys of the agent topics that have ended, and `None`; or an empty set and a fixed sentence when the store cannot be read (the 30 days still make a shelf for every book). A topic has ended when
    its newest row has a finish of the state `loaded` or `unserved`, or its life has run out (`expired`). A topic that is outstanding, and one that was removed with no finish, has not: removal is the owner's act and is
    not an end. A topic added again is one topic, judged by its newest row. Read only, never upgraded."""
    try:
        rows = agenttopics.listing(index_root, now=now, upgrade=False)
    except Exception:                                                      # whatever a damaged store does, it never stops the pass
        return set(), UNREADABLE_TOPICS
    newest = {}
    for row in rows:
        topic = row.get("topic") if isinstance(row, dict) else None
        if isinstance(topic, str) and topic:
            newest[agenttopics.key_of(topic)] = row
    return {key for key, row in newest.items() if row.get("state") in agenttopics.FINISHED or row.get("status") == "expired"}, None


def shelf_vectors(store, cfg):
    """`({slug: unit vector}, {slug: topic}, why)`: the home shelves of the schema (the `topic` and `custom` levels, the shelves the judge scores; a subfield, field or domain shelf is never one a book goes to) and every
    shelf in the file of shelves the system made, with the topic each made shelf was made for. The schema's vectors are checked as the judge checks them; a file that cannot be used is left out and said in the last value
    (`libshelves.shelves_or_none`, a fixed sentence), and the schema alone then decides."""
    _, entry = shelfvectors.entry_for(cfg)
    loaded = shelfvectors.load(store.cfg["index_root"], cfg)
    made, why = libshelves.shelves_or_none(store.cfg["index_root"], entry, loaded["schema"])
    home = set(loaded["schema"].home)
    both = {slug: vector for slug, vector in loaded["vectors"].items() if slug in home}
    both.update({slug: v["vector"] for slug, v in made.items()})
    return {slug: _unit(vector, f"the vector of the shelf {slug}") for slug, vector in both.items()}, {slug: v["topic"] for slug, v in made.items()}, why


def _seconds(stamp):
    """The time of an event as the store writes it (ISO 8601 with a zone), or None for anything else, a time with no zone included."""
    try:
        at = datetime.datetime.fromisoformat(stamp)
    except (TypeError, ValueError):
        return None
    return at if at.tzinfo is not None else None


def _vector_key(book, version, name, entry):
    """What a vector of a book on `holding` is reused by in a later pass of the run: the book, its current version and the embedding entry
    (its name and its settings), so that a new version or another model is embedded again."""
    return (book, version, name, json.dumps(entry, sort_keys=True, default=str))


def holding_books(store, cfg, now, embed=None, known=None):
    """`(books, skipped, truncated)` for the crawl books on the `holding` shelf that wait for a shelf: active, with the event `crawl_held_by_topic`, oldest first, to `MAX_BOOKS`. Each is
    `{"id", "topic" (the key), "topic_text", "title", "vector", "waited_days", "judged"}`; the days run from the time of that event, and `judged` is the made shelf named by the book's newest verdict when that verdict's
    `via` is "made-shelf", else None. A book whose text cannot be read, or whose time cannot be read, is **skipped with a reason**
    (`{"book", "why"}`) and is left alone. The texts go to the entry of `place-embed` a few at a time (`embed` replaces the call in a test); `KbError` when the model fails.
    `known` is a dictionary the caller keeps over the passes of one run (`_vector_key` to `{"title", "vector"}`): a book in it is not read or
    embedded again, and each vector made is put in it. Its text is not read again either, so a change of its title or conversion within
    the run, which nothing in the crawl makes under one version, is not seen until the next run."""
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("the time of the pass needs a time zone")
    name, entry = shelfvectors.entry_for(cfg)
    rows, skipped, truncated = [], [], False
    for item in crawlbooks.scan_crawl_books(store).entries:
        if item["state"] != "active" or crawlbooks.HELD_BY_TOPIC not in crawlbooks._names(item["events"]):
            continue
        try:
            root = store.read_book(item["id"])
        except KbError:
            continue
        if root.get("shelf") != crawlholding.HOLDING:
            continue
        if len(rows) + len(skipped) >= MAX_BOOKS:
            truncated = True
            break
        held = next((e for e in reversed(item["events"]) if isinstance(e, dict) and e.get("event") == crawlbooks.HELD_BY_TOPIC), {})
        since = _seconds(held.get("at"))
        if since is None:
            skipped.append({"book": item["id"], "why": UNKNOWN_AGE})
            continue
        key = _vector_key(item["id"], root.get("current_version"), name, entry)
        seen = known.get(key) if known is not None else None
        if seen is not None:
            title, sent = seen["title"], None
        else:
            try:
                title, text = crawljudge.converted_text(store, item["id"], root.get("current_version"))
                sent = crawljudge.embedded_text(title, text[:topicsample.CUT_TEXT])
            except (KbError, OSError, ValueError, UnicodeError):
                sent = ""
            if not sent.strip():
                skipped.append({"book": item["id"], "why": UNREADABLE_TEXT})
                continue
        topic = item["found"].get("topic")
        verdict = next((e for e in reversed(item["events"]) if isinstance(e, dict) and e.get("event") == "crawl_judged"), {})
        judged = verdict.get("shelf") if verdict.get("via") == "made-shelf" and isinstance(verdict.get("shelf"), str) and verdict.get("shelf") else None
        rows.append({"id": item["id"], "topic": agenttopics.key_of(topic) if isinstance(topic, str) and topic else None, "topic_text": topic if isinstance(topic, str) else None,
                     "title": title, "sent": sent, "waited_days": max(0.0, (now - since).total_seconds() / 86400), "judged": judged,
                     "vector": list(seen["vector"]) if seen is not None else None, "key": key})
    fresh = [r for r in rows if r["sent"] is not None]
    for start in range(0, len(fresh), BATCH):
        vectors = crawljudge._embed_texts(cfg, name, entry, [r["sent"] for r in fresh[start:start + BATCH]], embed)
        for row, vector in zip(fresh[start:start + BATCH], vectors):
            row["vector"] = vector
            if known is not None:
                known[row["key"]] = {"title": row["title"], "vector": list(vector)}
    for row in rows:
        del row["sent"], row["key"]
    return rows, skipped, truncated
