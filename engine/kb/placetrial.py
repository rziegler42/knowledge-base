"""The trial of the prompt place-2 on two sets of books, before it is used (`docs/specs/shelf.md`, "Placement on a subfield shelf, for a work broader than any topic",
"Measured before it is used"; the plan `2026-12-29-place-a-broad-work-on-a-subfield-shelf`, Increment D).

`place-trial --set none|placed --out PATH` asks the chat model with place-2 for each book of a set, as `place-propose --prompt place-2` would, and writes one new report file at
`PATH`, which the owner reads. **It writes nothing in the library**: no event, no shelf, no card; the store is opened read only and the report may not be written inside the index root
or the library's own folder (`bulk_root`), through a link or a linked parent folder either, and is made new, never over a file that is there. `--check` names the books it would ask and
sends nothing.

The two sets:

- `none`: every active book on the shelf `default` whose newest answer is `none` (to any proposal of the book, current or not); the report counts the owner's typed answers apart from
  those taken by `place-review --accept-picks`, and per book gives the closeness of each shelf and subfield offered and says when the book is under `LOW` to every shelf.
- `placed`: 100 books drawn with a fixed seed (`SEED`) from the active books on a home shelf whose newest `reshelved` move went to the shelf they are on, followed a place-1 proposal and
  went to the shelf the model picked: by the owner's answer equal to the pick, by `--accept-picks`, or by the crawl. The report says which moved each book, the seed and the size of the
  population drawn from. Drawn from the sorted ids with `random.Random(SEED)`, the draw is the same for the same population.

What is sent is what `place-propose` sends, to the same entries on the owner's model server over plain unauthenticated http, in the clear: the text of each book to the embedding entry
and one prompt to the chat entry, with the names and scope sentences of the five shelves and three subfields. The fixed models are refused as `place-propose` refuses them.

Every text in the report that came from a book, a web page or the model (a title, a reason, a reply) is cleaned as `place-review` cleans what it shows (`placereview.safe`)."""
import hashlib
import json
import os
import random
import time

from . import KbError, models, placement, placereview, shelfmatch, shelfvectors

SEED = 20261229
SAMPLE = 100
SETS = ("none", "placed")
FORMAT = 1
SHOWN_TITLE = 300
SHOWN_REASON = placereview.SHOWN_REASON
LOW = 0.45            # the closeness under which a book is far from every shelf (`docs/specs/shelf.md`, the starting bar of "Measured before it is used")


def _newest(events, name):
    found = [e for e in events if isinstance(e, dict) and e.get("event") == name]
    return found[-1] if found else None


def _none_set(store, schema):
    """`(books, how)`: the active books on `default` whose newest answer is `none` (`docs/specs/shelf.md`, "Measured before it is used"), each with `typed` or `accept-picks`. The newest
    answer is the newest `placement_confirmed` line of the shape `place-review` writes that answers a proposal of the book of the shape `place-propose` writes, whatever came after it: a
    newer proposal, a changed card or schema, or a failed call does not take a book's `none` away."""
    books, how = [], {}
    for book_id in sorted(store.list_books()):
        try:
            root = store.read_book(book_id)
            events = store.read_events(book_id)
        except KbError:
            continue
        if root.get("state") != "active" or root.get("shelf") != placement.SHELF:
            continue
        proposals = {e["at"]: e for e in events if isinstance(e, dict) and e.get("event") == placement.EVENT and type(e.get("at")) is str and placereview.proposal_ok(e, schema)}
        answers = [e for e in events if isinstance(e, dict) and e.get("event") == placereview.EVENT and type(e.get("proposal")) is str and e["proposal"] in proposals
                   and placereview._confirmation_ok(e, schema, proposals[e["proposal"]])]
        if not answers or answers[-1]["result"]["kind"] != "none":
            continue
        books.append(book_id)
        how[book_id] = "accept-picks" if answers[-1].get("answer") == placereview.ACCEPT_ANSWER else "typed"
    return books, how


def _moved_by(store, book_id, shelf, schema):
    """How a book came to be on `shelf` by a place-1 model's pick, or None: `crawl`, `accept-picks` or `owner answer equal to the pick`."""
    events = store.read_events(book_id)
    moved = _newest(events, "reshelved")
    if not isinstance(moved, dict) or moved.get("to") != shelf or type(moved.get("proposal")) is not str:
        return None
    matching = [e for e in events if isinstance(e, dict) and e.get("event") == placement.EVENT and e.get("at") == moved["proposal"]]
    if len(matching) != 1:                         # none, or two proposals made in the same second: which one the move followed cannot be told
        return None
    proposal = matching[0]
    if proposal.get("prompt") != placement.PROMPT_VERSION or not placereview.proposal_ok(proposal, schema):
        return None
    picked = proposal["answer"].get("chosen") if proposal["answer"]["kind"] == "shelf" else None
    if picked != shelf:
        return None
    if moved.get("via") == "crawl" and moved.get("basis") == "model-pick":
        return "crawl"
    if moved.get("via") == "place-apply" and type(moved.get("confirmation")) is str:
        answers = [e for e in events if isinstance(e, dict) and e.get("event") == placereview.EVENT and e.get("at") == moved["confirmation"]]
        if answers and answers[-1].get("equals_pick") is True and answers[-1].get("proposal") == proposal.get("at"):
            return "accept-picks" if answers[-1].get("answer") == placereview.ACCEPT_ANSWER else "owner answer equal to the pick"
    return None


def _placed_set(store, schema):
    """`(books, how, population)`: `SAMPLE` books drawn with `SEED` from the books moved to a home shelf on a place-1 model's pick, how each was moved, and the size of the population."""
    population, how = [], {}
    home = set(schema.home)
    for book_id in sorted(store.list_books()):
        try:
            root = store.read_book(book_id)
        except KbError:
            continue
        shelf = root.get("shelf")
        if root.get("state") != "active" or shelf not in home:
            continue
        try:
            by = _moved_by(store, book_id, shelf, schema)
        except KbError:
            continue
        if by:
            population.append(book_id)
            how[book_id] = by
    drawn = sorted(random.Random(SEED).sample(population, min(SAMPLE, len(population))))
    return drawn, {b: how[b] for b in drawn}, len(population)


def choose(store, name, schema_path=None):
    """`{"set", "books", "how", "population", "seed"}` of a set, read only."""
    if name not in SETS:
        raise KbError("the set is one of %s" % ", ".join(SETS))
    schema, _ = shelfvectors._read_schema(schema_path or shelfvectors.DEFAULT_SCHEMA)
    if name == "none":
        books, how = _none_set(store, schema)
        return {"set": name, "books": books, "how": how, "population": len(books), "seed": None}
    books, how, population = _placed_set(store, schema)
    return {"set": name, "books": books, "how": how, "population": population, "seed": SEED}


def _identity(path):
    info = os.stat(path)
    return info.st_dev, info.st_ino


def _inside(path, root):
    """True if the folder `path` is `root` or lies under it. Folders are compared by device and inode, walking up from `path`, so another spelling of a folder (another case on a volume that
    ignores case, or a firmlink such as /System/Volumes/Data on macOS) is the same folder; a root that is not there holds nothing."""
    try:
        target = _identity(root)
    except OSError:
        return False
    current = os.path.realpath(path)
    while True:
        try:
            if _identity(current) == target:
                return True
        except OSError:
            raise KbError("a folder above the report path cannot be read, so it cannot be told whether the path lies inside the index root or the library folder")
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent


def check_out(store, out):
    """The real path the report is written to, or a refusal: a path that is there already, a link, a folder that is not there, or a place inside the index root or the library's own folder,
    also through a linked parent folder or another spelling of one."""
    if type(out) is not str or not out:
        raise KbError("the report needs a path (--out)")
    if os.path.lexists(out):
        raise KbError("the report path is there already; give a new one (the report is never written over a file)")
    parent = os.path.dirname(os.path.abspath(out)) or "."
    if not os.path.isdir(parent):
        raise KbError("the report's folder is not there")
    real_parent = os.path.realpath(parent)
    for root in (store.cfg["index_root"], store.cfg["bulk_root"]):
        if _inside(real_parent, root):
            raise KbError("the report may not be written inside the index root or the library's own folder; give a path outside both")
    return os.path.join(real_parent, os.path.basename(out))


def _item_text(schema, slug, score=None):
    shown = "%s | %s" % (placereview.safe(schema.by_slug[slug]["name"], 200), placereview._path(schema, slug))
    return shown if score is None else "%s | closeness %.3f" % (shown, score)


def _title(store, item):
    """The title as `place-review` shows it: the card's, or the book's title now for a card made with none."""
    if item.get("title"):
        return item["title"]
    try:
        return store.read_book(item["book"]).get("title") or ""
    except KbError:
        return ""


def _counts_line(label, counts):
    return "%s: %s" % (label, "; ".join("%s %d" % (key, counts[key]) for key in sorted(counts)) or "none")


def run(store, cfg, name, out, check=False, schema_path=None, launcher=None, root=None, embed=None, call=None, clock=time.monotonic):
    """With `check`, the text that names the books the trial would ask, and nothing sent or written. Otherwise ask the chat model with place-2 for each book of the set, write the report at
    `out` and return `{"report", "sha256", "asked", "kinds", "left_out", "seconds", "stopped"}`. Refused: a store opened for writing, a report path `check_out` refuses, an empty set, and what
    `place-propose` refuses (model work off, an entry that is not the measured one, no shelf vectors or stale ones, a model that the bridge reports as another than the measured one; then no
    report is written). As `place-propose` does, it stops after `placement.ERRORS_IN_A_ROW` failed calls in a row, and the report says so and holds the books asked until then."""
    if getattr(store, "write", True):
        raise KbError("the trial reads the library only; open the store read only")
    real = check_out(store, out)                     # a path it may not write is refused before anything is chosen or sent
    chosen = choose(store, name, schema_path)
    if not chosen["books"]:
        raise KbError("the set %s holds no book; there is nothing to ask" % name)
    # the refusals of place-propose, and its choice of the books' texts: place-1's plan with `again`, because the trial writes no event and so needs neither the skip of a current
    # proposal nor the refusal of a crawl book (that refusal keeps a place-2 proposal from the crawl; the trial records none)
    (embed_name, embed_entry), (chat_name, _), loaded, _, _, left, items = placement._plan(store, cfg, chosen["books"], True, schema_path)
    schema = loaded["schema"]
    if len(schema.levels["subfield"]) < placement.SUBFIELDS:
        raise KbError("place-2 offers three subfields and the schema has fewer")
    asked = {i["book"] for i in items}
    missing = [b for b in chosen["books"] if b not in asked]
    head = ["place-trial report, format %d, prompt %s" % (FORMAT, placement.PROMPT_2), "set: %s" % name,
            "population: %d books%s" % (chosen["population"], "; drawn: %d with the seed %d" % (len(chosen["books"]), SEED) if chosen["seed"] is not None else ""),
            "books to ask: %d" % len(items),
            _counts_line("left out, by reason", left),
            "left out: %s" % (", ".join(placereview.safe(b, 40) for b in missing) or "none"),
            _counts_line("the books to ask, by their current answer" if name == "none" else "the books to ask, by what moved them", _tally(chosen["how"][i["book"]] for i in items))]
    if check:
        return "\n".join(head + ["report path: %s" % placereview.safe(real, 1000),
                                 "Would send to the entries' model server on your network (plain unauthenticated http, in the clear), and write nothing in the library:"]
                         + ["  %s" % placereview.safe(i["book"], 40) for i in items])
    if os.path.lexists(real):
        raise KbError("the report path is there already; give a new one (the report is never written over a file)")
    embed = embed or models.embed
    call = call or models.call
    space = shelfmatch.build_space(schema, loaded["vectors"])
    by_slug = schema.by_slug
    kinds = {"shelf": 0, "subfield": 0, "none": 0, "malformed": 0, "error": 0}
    low = {"books": 0, "subfield": 0}            # the books under LOW to every shelf offered, and of them those given a subfield (the spec's bar for set none)
    changed = {"shelf": 0, "subfield": 0}        # picks that differ from the book's shelf now, by kind (what is read in set placed)
    blocks, started, number, in_a_row, stopped = [], clock(), 0, 0, False
    per = max(1, min(placement.GROUP, models.MAX_EMBED_NUMBERS // embed_entry["dimension"]))
    for start in range(0, len(items), per):
        if stopped:
            break
        group = items[start:start + per]
        got = embed(cfg, embed_name, [i["text"] for i in group], launcher=launcher, root=root, kind="document")
        if got["model"] != shelfvectors.MEASURED_MODEL or got["model"] != loaded["meta"]["model"]:
            raise KbError("the model the bridge reports is not the measured one that made the shelf vectors; no report was written")
        if len(got["vectors"]) != len(group) or any(len(v) != embed_entry["dimension"] for v in got["vectors"]):
            raise KbError("the embedding model answered with another number of vectors, or other widths, than were asked for; no report was written")
        for item, vector in zip(group, got["vectors"]):
            placed = shelfmatch.place(space, vector, k=placement.K)
            near = placed["home"]
            offered = placement.choose_subfields(schema, near, placed["subfield"], lambda slug: shelfmatch.closeness(space, vector, slug))
            prompt, order, letters = placement.build_prompt_2(item["text"], [(s, by_slug[s]["name"], by_slug[s]["scope"]) for s, _ in near],
                                                               [(s, by_slug[s]["name"], by_slug[s]["scope"]) for s, _ in offered])
            score = dict(near)
            score.update(dict(offered))
            try:
                answered = call(cfg, chat_name, prompt, launcher=launcher, root=root)
            except KbError as e:
                parsed, reply = {"kind": "error", "index": None, "letter": None, "reason": None, "why": str(e)}, None
            else:
                if answered.get("model") != placement.MEASURED_CHAT_MODEL:
                    raise KbError("the model the bridge reports is not the measured one (%s); no report was written" % placement.MEASURED_CHAT_MODEL)
                parsed, reply = placement.parse_answer_2(answered["reply"]), answered["reply"]
            kinds[parsed["kind"]] += 1
            in_a_row = in_a_row + 1 if parsed["kind"] == "error" else 0
            target = None
            if parsed["kind"] == "shelf":
                target = order[parsed["index"] - 1]
                pick = "%d. %s" % (parsed["index"], _item_text(schema, target))
            elif parsed["kind"] == "subfield":
                target = letters[placement.LETTERS.index(parsed["letter"])]
                pick = "%s. %s (a subfield)" % (parsed["letter"], _item_text(schema, target))
            else:
                pick = parsed["kind"]
            book_id = item["book"]
            number += 1
            try:
                current = store.read_book(book_id).get("shelf")
            except KbError:
                current = None
            nearest = max(s for _, s in near) if near else 0.0
            is_low = nearest < LOW
            if is_low:
                low["books"] += 1
                low["subfield"] += parsed["kind"] == "subfield"
            differs = target is not None and target != current
            if differs:
                changed[parsed["kind"]] += 1
            if name == "none":
                now = "none, %s" % chosen["how"][book_id]
            else:
                now = "%s, moved by %s" % (_item_text(schema, current) if current in by_slug else placereview.safe(current, 100), chosen["how"][book_id])
            blocks += ["", "[%d of %d] book %s" % (number, len(items), placereview.safe(book_id, 40)), "title: %s" % placereview.safe(_title(store, item), SHOWN_TITLE),
                       "current answer: %s" % now,
                       "nearest shelf closeness: %.3f%s" % (nearest, " (under %.2f to every shelf offered)" % LOW if is_low else ""), "shelves offered:"]
            blocks += ["  %d. %s" % (n, _item_text(schema, s, score.get(s))) for n, s in enumerate(order, 1)]
            blocks += ["subfields offered:"] + ["  %s. %s" % (placement.LETTERS[n], _item_text(schema, s, score.get(s))) for n, s in enumerate(letters)]
            blocks += ["pick: %s" % pick]
            if name == "placed":
                blocks.append("pick differs from the book's shelf: %s" % ("yes" if differs else "no"))
            if parsed["kind"] in ("malformed", "error"):
                blocks.append("engine note (not the model's words): %s" % placereview.safe(parsed.get("why") or "", SHOWN_REASON))
            else:
                blocks.append("reason: %s" % placereview.safe(parsed.get("reason") or "", SHOWN_REASON))
            blocks.append("reply: %s" % placereview.safe(reply or "", placement.KEEP_REPLY))
            if in_a_row >= placement.ERRORS_IN_A_ROW:
                stopped = True
                break
    seconds = round(clock() - started, 3)
    summary = ["picks by kind: %s" % json.dumps(kinds, sort_keys=True),
               "books under %.2f to every shelf offered: %d, of which given a subfield: %d" % (LOW, low["books"], low["subfield"])]
    if name == "placed":
        summary.append("picks that differ from the book's shelf: a shelf %d, a subfield %d" % (changed["shelf"], changed["subfield"]))
    if stopped:
        summary.append("stopped after %d failed calls in a row: %d of %d books asked" % (placement.ERRORS_IN_A_ROW, number, len(items)))
    text = "\n".join(head + summary + ["seconds: %s" % seconds] + blocks) + "\n"
    data = text.encode("utf-8")
    fd = os.open(real, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    return {"report": real, "sha256": hashlib.sha256(data).hexdigest(), "asked": [i["book"] for i in items[:number]], "kinds": kinds, "left_out": left, "seconds": seconds,
            "stopped": stopped}


def _tally(values):
    counts = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts
