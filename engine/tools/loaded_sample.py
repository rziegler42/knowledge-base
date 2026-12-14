"""The sample for choosing `loaded_closeness` (plan `2026-12-14-measure-where-the-loaded-closeness-mark-should-be`, increment A).

    .venv/bin/python -B tools/loaded_sample.py sample --out <new folder outside the repository>
    .venv/bin/python -B tools/loaded_sample.py report <that folder>

Run it from `engine`. `sample` reads the library, the catalog, the card vectors, the store of agent topics and the approved crawl plan, all
read-only. It sends the test questions of the outstanding agent topics, and nothing else, to the embedding model of `card-embed`. It
writes three files in the new folder: a worksheet for the owner to judge, a form for the answers and the scores. `report` reads the
answers and the scores, calls no model and prints the figures for each mark.

It is kept outside `kb`, so that it does not change the engine that the crawl's approval covers. A card's text and a question are
untrusted: each is made plain before it is written, and the worksheet is plain text."""

import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import sys
from contextlib import closing

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ENGINE_DIR not in sys.path:
    sys.path.insert(0, ENGINE_DIR)

from kb import store as library_store  # noqa: E402
from kb import KbError, agenttopics, catalog, config, crawlapprove, crawlplan, crawlqueries, crawltopics, models, textutil, topicloaded, vectors  # noqa: E402

REPOSITORY = os.path.dirname(ENGINE_DIR)
THREE = ("neutral_problem", "neutral_approach", "neutral_provides")
TWO = topicloaded.FIELDS
WAYS = {"two": "the two fields that the crawl compares", "three": "the two fields and neutral_approach"}
PICKS = 30
NEAREST = 3
MARKS = tuple(round(0.50 + 0.02 * n, 2) for n in range(16))
TEXT = 20_000


def outstanding_topics(cfg):
    """`({topic: [question, ...]}, [topics with no question left])` of the outstanding agent topics, as the crawl's refill takes them: the
    approved plan's bound, seed topics and weight, the store read without an upgrade, and each question through the checks of a query."""
    root = cfg["index_root"]
    plan = crawlapprove.load_approved(root, cfg)["plan"]
    seed = [t[0] for t in crawltopics.read_topics(plan["topics"])]
    got = agenttopics.for_refill(root, now=_now(), bound=crawlplan.agent_bound(plan), seed=seed, weight=plan["agent_topics_weight"], upgrade=False)
    if got["unusable"] is not None:
        raise KbError(got["unusable"])
    topics, left = {}, []
    for topic in got["outstanding"]:
        questions = crawlqueries.checked_questions(got["questions"].get(topic), plan["test_questions"])
        if questions:
            topics[topic] = questions
        else:
            left.append(topic)
    return topics, left


def _now():
    import datetime
    return datetime.datetime.now(datetime.timezone.utc)


def _cards(index_root):
    try:
        with closing(catalog.connect(catalog.path_of(index_root), readonly=True)) as conn:
            return {(b, v): card for b, v, card in conn.execute("SELECT book_id, version_id, card FROM cards").fetchall()}
    except sqlite3.Error as e:
        raise KbError(f"the catalog cannot be read ({e})") from None


def available_books(store, index_root, entry):
    """`(model, {book: {"version", "card", "vectors": {field: unit vector}}})`, by the tests of `topicloaded.available`, for the three fields."""
    np = topicloaded.topicdecay._numpy()
    dimension = entry["dimension"]
    with closing(vectors.connect(vectors.path_of(index_root), readonly=True)) as conn:
        meta = vectors.check_entry(conn, entry)
        try:
            rows = conn.execute("SELECT book_id, version_id, field, text_sha256, vector FROM vectors WHERE field IN (?, ?, ?)", THREE).fetchall()
        except sqlite3.Error as e:
            raise KbError(f"the file of vectors cannot be read ({e})") from None
    cards = _cards(index_root)
    roots, books = {}, {}
    for book_id, version_id, field, sha, blob in rows:
        stored = cards.get((book_id, version_id))
        text = None if stored is None else vectors._field_text(stored, field)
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
            continue
        books.setdefault(book_id, {"card": stored, "vectors": {}})["vectors"][field] = vector / length
    return meta["model"], books


def _scores(question_vectors, books):
    """For each question vector, `{way: {book: score}}`: the highest cosine of the question with the book's vectors of the fields of the way."""
    np = topicloaded.topicdecay._numpy()
    ids = sorted(books)
    out = [{way: {} for way in WAYS} for _ in question_vectors]
    matrix = {}
    for field in THREE:
        have = [i for i in ids if field in books[i]["vectors"]]
        if have:
            matrix[field] = (have, np.vstack([books[i]["vectors"][field] for i in have]))
    for n, raw in enumerate(question_vectors):
        q = np.array(raw, dtype=np.float64)
        length = float(np.linalg.norm(q))
        if not math.isfinite(length) or length == 0:
            raise KbError("the vector of a test question has no length")
        q /= length
        for field, (have, m) in matrix.items():
            for book_id, value in zip(have, m @ q):
                value = round(min(1.0, max(-1.0, float(value))), 6)
                for way, fields in (("two", TWO), ("three", THREE)):
                    if field in fields:
                        out[n][way][book_id] = max(value, out[n][way].get(book_id, -1.0))
    return out


def _hash(*parts):
    return hashlib.sha256("\x00".join(parts).encode("utf-8")).hexdigest()


def pick(ranked, count):
    """The names of `count` of `ranked` (`[(score or None, name), ...]`), taken at even steps through their order by score, from a start
    that the names themselves give: the same questions give the same picks. All of them when there are no more than `count`."""
    order = [name for _, name in sorted(ranked, key=lambda r: (-2.0 if r[0] is None else r[0], r[1]))]
    if len(order) <= count:
        return order
    start = int(_hash(*sorted(order))[:8], 16) / 16**8
    return [order[int((i + start) * len(order) / count)] for i in range(count)]


def _inside_repository(path):
    at = os.path.realpath(path)
    while True:
        if os.path.exists(at) and os.path.samefile(at, REPOSITORY):
            return True
        parent = os.path.dirname(at)
        if parent == at:
            return False
        at = parent


def _plain(value):
    return textutil.clean(value, TEXT) if isinstance(value, str) else ""


def _card_lines(number, stored):
    card = json.loads(stored)
    model = card.get("model") or {}
    lines = [f"  Card {number}: {_plain(card.get('title'))}"]
    for field in ("summary",) + THREE:
        lines.append(f"    {field}: {_plain(model.get(field)) or '(none)'}")
    return lines


def _write(folder, name, text):
    handle = os.open(os.path.join(folder, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(text)


def sample(index_root, store, entry, topics, embed, out):
    """Write the worksheet, the form for the answers and the scores of `topics` (`{topic: [question, ...]}`) into the new folder `out`.
    `embed` turns texts into `{"model", "vectors"}`. Nothing is written when anything is refused. Returns the number of picked questions."""
    if os.path.lexists(out):
        raise KbError("the folder exists already: name a new one")
    if _inside_repository(out):
        raise KbError("the folder is inside the repository: card text is not written there")
    asked = [(topic, i, q) for topic in sorted(topics) for i, q in enumerate(topics[topic])]
    if not asked:
        raise KbError("no outstanding agent topic has a test question")
    model, books = available_books(store, index_root, entry)
    if not books:
        raise KbError("no book with a card vector is available")
    texts = list(dict.fromkeys(q for _, _, q in asked))
    got = embed(texts)
    if got.get("model") != model:
        raise KbError("the model that answered for the test questions is not the one that made the card vectors")
    if len(got.get("vectors") or []) != len(texts):
        raise KbError("the reply for the test questions does not hold one vector for each question")
    by_text = dict(zip(texts, got["vectors"]))
    scored = _scores([by_text[q] for _, _, q in asked], books)
    best = [{way: max(s[way].values()) if s[way] else None for way in WAYS} for s in scored]

    # the crawl's own figure, from the same question vectors; 2e-6 allows for the last place, the two being summed in another order
    crawls = topicloaded.best_closeness([by_text[q] for _, _, q in asked], topicloaded.available(store, index_root, entry)[1])
    for mine, theirs in zip(best, crawls):
        same = mine["two"] == theirs or (None not in (mine["two"], theirs) and abs(mine["two"] - theirs) <= 2e-6)
        if not same:
            raise KbError("a score differs from the crawl's own figure; the card vectors may have been rebuilt, so run again")

    names = [f"{n:05}" for n in range(len(asked))]
    chosen = sorted(int(name) for name in pick([(best[n]["two"], names[n]) for n in range(len(asked))], PICKS))
    picked, sheet, form = [], [], []
    sheet.append("Which cards answer the question? Judge each question from the cards below it.")
    sheet.append("Write your answers in answers.txt, one line for each question:")
    sheet.append("  Q01: 1 3p    card 1 answers it, card 3 answers it in part")
    sheet.append("  Q02: none    no card shown answers it")
    for label_number, n in enumerate(chosen, 1):
        topic, _, question = asked[n]
        label = f"Q{label_number:02}"
        shown = set()
        for way in WAYS:
            shown.update(sorted(scored[n][way], key=lambda b: (-scored[n][way][b], b))[:NEAREST])
        cards = []
        sheet += ["", "=" * 78, f"{label}. {_plain(question)}", f"Topic: {_plain(topic)}", ""]
        for number, book_id in enumerate(sorted(shown, key=lambda b: _hash(question, b)), 1):
            sheet += _card_lines(number, books[book_id]["card"]) + [""]
            cards.append({"n": number, "book": book_id, "two": scored[n]["two"].get(book_id), "three": scored[n]["three"].get(book_id)})
        picked.append({"label": label, "topic": topic, "question": question, "two": best[n]["two"], "three": best[n]["three"], "cards": cards})
        form.append(f"{label}: ")
    by_topic = {}
    for (topic, _, _), found in zip(asked, best):
        for way in WAYS:
            by_topic.setdefault(topic, {}).setdefault(way, []).append(found[way])

    os.mkdir(out, 0o700)
    os.chmod(out, 0o700)
    _write(out, "worksheet.txt", "\n".join(sheet) + "\n")
    _write(out, "answers.txt", "\n".join(form) + "\n")
    _write(out, "scores.json", json.dumps({"topics": by_topic, "picked": picked}, indent=1, sort_keys=True) + "\n")
    return len(picked)


def parse_answers(text, picked):
    """`{label: {card number: "full" or "part"}}` from the form. Every picked question has exactly one filled line."""
    shown = {q["label"]: {c["n"] for c in q["cards"]} for q in picked}
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        label, colon, rest = line.partition(":")
        label = label.strip()
        if not colon or label not in shown:
            raise KbError(f"the answers hold a line that is not of a picked question: {textutil.clean(label, 20)}")
        if label in out:
            raise KbError(f"{label} is answered twice")
        words, got = rest.split(), {}
        if not words:
            raise KbError(f"{label} is not filled in")
        if words != ["none"]:
            for word in words:
                found = re.fullmatch(r"([1-9])(p?)", word)
                if found is None or int(found[1]) not in shown[label] or int(found[1]) in got:
                    raise KbError(f"{label}: give card numbers that are shown, each once, with p for a part answer, or none")
                got[int(found[1])] = "part" if found[2] else "full"
        out[label] = got
    missing = sorted(set(shown) - set(out))
    if missing:
        raise KbError(f"not answered: {', '.join(missing)}")
    return out


def figures(data, answers):
    """`{way: [one row for each mark]}`: the judged questions counted answered at the mark, split into `full` (a card that answers in full
    is at the mark or more, by this way's score), `part` (only a part answer is) and `neither`; `missed` (not counted, though a shown card
    answers in full); and `topics`, those whose every question is counted."""
    def reaches(score, mark):
        return score is not None and score >= mark - 1e-9

    out = {}
    for way in WAYS:
        out[way] = []
        for mark in MARKS:
            row = {"mark": mark, "full": 0, "part": 0, "neither": 0, "missed": 0}
            for q in data["picked"]:
                said = answers[q["label"]]
                if reaches(q[way], mark):
                    at_mark = {said.get(c["n"]) for c in q["cards"] if reaches(c[way], mark)}
                    row["full" if "full" in at_mark else "part" if "part" in at_mark else "neither"] += 1
                elif "full" in said.values():
                    row["missed"] += 1
            row["topics"] = sum(1 for t in data["topics"].values() if t[way] and all(reaches(s, mark) for s in t[way]))
            out[way].append(row)
    return out


def render(data, answers):
    rows = figures(data, answers)
    lines = [f"{len(data['picked'])} questions judged, {len(data['topics'])} outstanding topics."]
    for way, title in WAYS.items():
        lines += ["", f"Scored by {title}", "mark  counted  full  part  neither  share full  missed (shown cards only)  topics all counted"]
        for r in rows[way]:
            counted = r["full"] + r["part"] + r["neither"]
            share = f"{r['full'] / counted:.0%}" if counted else "-"
            lines.append(f"{r['mark']:.2f}  {counted:7}  {r['full']:4}  {r['part']:4}  {r['neither']:7}  {share:>10}  {r['missed']:25}  {r['topics']:18}")
    lines += ["", "Missed counts answering cards among the shown cards only, so it is a least figure. An answering card that was not shown is",
              "not seen, so the share at a low mark is understated. Topics that would load by novelty are not counted."]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="loaded_sample.py", description="the sample for choosing loaded_closeness")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("sample", help="write the worksheet of the outstanding agent topics' questions").add_argument("--out", required=True)
    sub.add_parser("report", help="print the figures from a filled folder").add_argument("folder")
    args = parser.parse_args(argv)
    try:
        if args.command == "report":
            with open(os.path.join(args.folder, "scores.json"), encoding="utf-8") as f:
                data = json.load(f)
            with open(os.path.join(args.folder, "answers.txt"), encoding="utf-8") as f:
                print(render(data, parse_answers(f.read(), data["picked"])))
            return 0
        cfg = config.load()
        topics, left = outstanding_topics(cfg)
        for topic in left:
            print(f"left out, no question passes the checks: {_plain(topic)}")
        name, _ = models.choose(cfg, "card-embed")
        entry = models.registry(cfg)[name]
        store = library_store.Store(cfg, write=False)
        n = sample(cfg["index_root"], store, entry, topics, lambda texts: models.embed(cfg, name, texts, kind="query"), args.out)
        print(f"{n} questions of {sum(map(len, topics.values()))} picked from {len(topics)} topics; written to {args.out}")
        return 0
    except (KbError, OSError, ValueError, KeyError, TypeError) as e:
        print(f"loaded_sample: {textutil.clean(str(e), 500)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
