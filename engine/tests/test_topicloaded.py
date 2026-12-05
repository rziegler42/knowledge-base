"""When an agent topic is loaded or unserved (`kb/topicloaded.py`; `docs/specs/crawl-topics.md`, "Serving a request"; plan
`2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment E). Every file is made in a temporary folder, and no model is
called: the embedder is a fake."""

import json
import os
import tempfile
import unittest
from contextlib import closing

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import KbError, catalog, crawlqueue, topicloaded, vectors

DIM = 4
ENTRY = {"model": "embed-test", "dimension": DIM, "document_prefix": ""}


class FakeStore:
    def __init__(self, books):
        self.books = books           # id -> book.json

    def read_book(self, book_id):
        if book_id not in self.books:
            raise KbError("no such book")
        return dict(self.books[book_id])


def card(problem=None, provides=None, approach=None):
    model = {k: v for k, v in (("neutral_problem", problem), ("neutral_provides", provides), ("neutral_approach", approach)) if v}
    return json.dumps({"model": model})


class Library(unittest.TestCase):
    """A catalog, a file of vectors and a library of book records in a temporary index."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.cards, self.vecs, self.books = [], [], {}

    def book(self, book_id, *, state="active", version="v1", current="v1", problem=None, provides=None, approach=None,
             in_catalog=True, stale=()):
        """A book with a card and its vectors: `problem`, `provides` and `approach` are `(text, vector)`."""
        self.books[book_id] = {"state": state, "current_version": current}
        texts = {"neutral_problem": problem, "neutral_provides": provides, "neutral_approach": approach}
        if in_catalog:
            self.cards.append((book_id, version, card(*(t[0] if t else None for t in (problem, provides, approach)))))
        for field, got in texts.items():
            if got:
                sha = "0" * 64 if field in stale else vectors.sha256(got[0])
                self.vecs.append((book_id, version, 1, field, sha, [float(x) for x in got[1]]))

    def write(self):
        with closing(catalog.connect(catalog.path_of(self.root), create=True)) as conn:
            for book_id, version, text in self.cards:
                conn.execute("INSERT INTO cards (book_id, version_id, generation, is_current, added, citation, card) VALUES (?, ?, 1, 1, ?, ?, ?)",
                             (book_id, version, "2026-12-01T00:00:00Z", "", text))
            conn.commit()
        conn = vectors.connect(vectors.path_of(self.root), create=True)
        meta = {"format": str(vectors.FORMAT), "model": "embed-test", "configured": "embed-test", "dimension": str(DIM),
                "built": "2026-12-04", "document_prefix_sha256": vectors.prefix_hash(ENTRY)}
        vectors._insert(conn, meta, self.vecs)
        conn.commit()
        conn.close()
        return FakeStore(self.books)

    def available(self):
        store = self.write()
        return topicloaded.available(store, self.root, ENTRY)

    def count(self, cards):
        return {f: (0 if m is None else len(m)) for f, m in cards.items()}


class Available(Library):
    def test_an_active_current_carded_book_with_its_vectors_is_available(self):
        self.book("a", problem=("opponents", (1, 0, 0, 0)), provides=("a model", (0, 1, 0, 0)))
        model, cards = self.available()
        self.assertEqual(model, "embed-test")
        self.assertEqual(self.count(cards), {"neutral_problem": 1, "neutral_provides": 1})

    def test_a_held_or_weeded_book_an_old_version_and_a_book_not_in_the_catalog_are_not(self):
        self.book("held", state="weeded", problem=("x", (1, 0, 0, 0)))
        self.book("old", version="v1", current="v2", problem=("x", (1, 0, 0, 0)))
        self.book("uncarded", in_catalog=False, problem=("x", (1, 0, 0, 0)))
        self.book("gone", problem=("x", (1, 0, 0, 0)))
        del self.books["gone"]                                    # a record that cannot be read
        _model, cards = self.available()
        self.assertEqual(self.count(cards), {"neutral_problem": 0, "neutral_provides": 0})

    def test_a_vector_whose_text_changed_is_left_out_and_the_approach_is_not_used(self):
        self.book("a", problem=("p", (1, 0, 0, 0)), provides=("q", (0, 1, 0, 0)), approach=("r", (0, 0, 1, 0)), stale=("neutral_provides",))
        _model, cards = self.available()
        self.assertEqual(self.count(cards), {"neutral_problem": 1, "neutral_provides": 0})

    def test_a_vector_that_is_all_zeros_or_not_finite_is_left_out(self):
        self.book("a", problem=("p", (0, 0, 0, 0)))
        self.book("b", problem=("p", (float("nan"), 1, 0, 0)))
        _model, cards = self.available()
        self.assertEqual(self.count(cards), {"neutral_problem": 0, "neutral_provides": 0})

    def test_a_file_of_vectors_for_another_model_is_refused(self):
        self.book("a", problem=("p", (1, 0, 0, 0)))
        store = self.write()
        with self.assertRaises(topicloaded.OtherModel):
            topicloaded.available(store, self.root, dict(ENTRY, model="another"))

    def test_no_file_of_vectors_is_a_refusal_that_is_not_another_model(self):
        with self.assertRaises(KbError) as caught:
            topicloaded.available(FakeStore({}), self.root, ENTRY)
        self.assertNotIsInstance(caught.exception, topicloaded.OtherModel)


class Closeness(Library):
    def test_each_question_gets_the_higher_of_problem_and_provides_over_every_available_book(self):
        self.book("a", problem=("p", (1, 0, 0, 0)), provides=("q", (0, 1, 0, 0)))
        self.book("b", provides=("q", (0.6, 0.8, 0, 0)))
        self.book("c", approach=("r", (0, 0, 1, 0)))              # the approach is not compared
        _model, cards = self.available()
        got = topicloaded.best_closeness([[1, 0, 0, 0], [0, 0, 1, 0], [0, 2, 0, 0]], cards)
        self.assertEqual(got, [1.0, 0.0, 1.0])

    def test_with_no_available_book_a_question_has_no_closeness(self):
        _model, cards = self.available()
        self.assertEqual(topicloaded.best_closeness([[1, 0, 0, 0]], cards), [None])

    def test_a_question_vector_with_no_length_has_no_closeness(self):
        self.book("a", problem=("p", (1, 0, 0, 0)))
        _model, cards = self.available()
        self.assertEqual(topicloaded.best_closeness([[0, 0, 0, 0], [1, 0, 0, 0]], cards), [None, 1.0])


class Measure(Library):
    def embedder(self, model="embed-test", by_text=None):
        seen = []

        def embed(texts):
            seen.append(list(texts))
            return {"model": model, "vectors": [list((by_text or {}).get(t, (1, 0, 0, 0))) for t in texts]}
        return embed, seen

    def test_the_questions_are_embedded_in_one_call_and_each_gets_its_best(self):
        self.book("a", problem=("p", (1, 0, 0, 0)))
        _model, cards = self.available()
        embed, seen = self.embedder(by_text={"Q1": (1, 0, 0, 0), "Q2": (0, 1, 0, 0)})
        got = topicloaded.measure({"T": ["Q1", "Q2"], "U": ["Q1"]}, cards=cards, model="embed-test", embed=embed)
        self.assertEqual(got, {"T": [1.0, 0.0], "U": [1.0]})
        self.assertEqual(seen, [["Q1", "Q2"]])                    # each text once, in one call

    def test_a_reply_from_another_model_is_refused(self):
        self.book("a", problem=("p", (1, 0, 0, 0)))
        _model, cards = self.available()
        embed, _seen = self.embedder(model="another")
        with self.assertRaises(KbError):
            topicloaded.measure({"T": ["Q1"]}, cards=cards, model="embed-test", embed=embed)

    def test_a_reply_with_the_wrong_number_of_vectors_is_refused(self):
        _model, cards = self.available()
        with self.assertRaises(KbError):
            topicloaded.measure({"T": ["Q1", "Q2"]}, cards=cards, model="embed-test", embed=lambda texts: {"model": "embed-test", "vectors": [[1, 0, 0, 0]]})

    def test_no_question_asks_nothing(self):
        embed, seen = self.embedder()
        self.assertEqual(topicloaded.measure({}, cards={}, model="embed-test", embed=embed), {})
        self.assertEqual(seen, [])


SETTINGS = {"closeness": 0.7, "floor": 0.25, "unserved_after": 3, "window": 10}


class Decide(unittest.TestCase):
    def decide(self, best=None, novelty=None, streak=0, rows=(0, 0, 0), books=10):
        return topicloaded.decide(best=best, novelty=novelty, books=books, streak=streak, rows=rows, **SETTINGS)

    def test_every_question_answered_is_loaded_and_one_unanswered_is_not(self):
        self.assertEqual(self.decide(best=[0.7, 0.9]), "loaded")
        self.assertIsNone(self.decide(best=[0.7, 0.69]))
        self.assertIsNone(self.decide(best=[0.9, None]))
        self.assertIsNone(self.decide(best=[]))

    def test_novelty_at_or_under_the_floor_is_loaded_and_no_novelty_is_not(self):
        self.assertEqual(self.decide(novelty=0.25), "loaded")
        self.assertIsNone(self.decide(novelty=0.3))
        self.assertIsNone(self.decide(novelty=None))              # fewer measured books than a full window
        self.assertIsNone(self.decide(novelty=0.0, books=9))      # a record that says so all the same is not believed

    def test_searches_in_a_row_that_queued_nothing_new_make_it_unserved(self):
        self.assertEqual(self.decide(streak=3), "unserved")
        self.assertIsNone(self.decide(streak=2))
        self.assertIsNone(self.decide(streak=None))               # cursors that last one run say nothing

    def test_rows_all_taken_and_none_kept_make_it_unserved(self):
        self.assertEqual(self.decide(rows=(4, 0, 0)), "unserved")
        self.assertIsNone(self.decide(rows=(4, 1, 0)))            # one still to take
        self.assertIsNone(self.decide(rows=(4, 0, 1)))            # one kept
        self.assertIsNone(self.decide(rows=(0, 0, 0)))            # none found yet

    def test_loaded_comes_before_unserved(self):
        self.assertEqual(self.decide(best=[0.8], streak=5, rows=(3, 0, 0)), "loaded")


class RowsOfLife(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        os.makedirs(os.path.join(self.tmp.name, "crawl"), mode=0o700)
        self.conn = crawlqueue.connect(self.tmp.name)
        self.addCleanup(self.conn.close)

    def add(self, name, topic, status, added, tries=None):
        tries = (0 if status == "queued" else 1) if tries is None else tries
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, domain, status, topic, added, updated, tries) VALUES (?,?,?,?,?,?,?,?,?)",
                          (name, f"https://a.example/{name}", "openalex", "a.example", status, topic, added, added, tries))

    def test_rows_never_queued_do_not_count(self):
        self.add("b", "T", "blocked", "2026-12-03T00:00:00Z", tries=0)
        self.add("t", "T", "rejected", "2026-12-03T00:00:00Z", tries=0)
        self.assertEqual(topicloaded.rows_of_life(self.conn, "T", 1796083200), (0, 0, 0))

    def test_only_the_rows_of_this_life_are_counted(self):
        self.add("old", "T", "rejected", "2026-11-01T00:00:00Z")
        self.add("r", "T", "rejected", "2026-12-01T00:00:00Z")
        self.add("q", "T", "queued", "2026-12-02T00:00:00Z")
        self.add("f", "T", "fetching", "2026-12-02T00:00:00Z")
        self.add("k", "T", "kept", "2026-12-03T00:00:00Z")
        self.add("x", "U", "kept", "2026-12-03T00:00:00Z")
        self.add("b", "T", "blocked", "2026-12-03T00:00:00Z", tries=0)     # never queued: blocked when found
        self.add("t", "T", "rejected", "2026-12-03T00:00:00Z", tries=0)    # never queued: its type refused when found
        since = 1796083200                                         # 2026-12-01T00:00:00Z
        self.assertEqual(topicloaded.rows_of_life(self.conn, "T", since), (4, 2, 1))
        self.assertEqual(topicloaded.rows_of_life(self.conn, "V", since), (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
