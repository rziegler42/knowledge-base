"""The decay of topic weights as a field fills (`kb/topicdecay.py`; `docs/specs/crawl-topics.md`, "Weights fall as a field fills";
plan `2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, increment D). Every file here is made in a temporary folder,
and no model is called."""

import json
import os
import tempfile
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import KbError, topicdecay, vectors

DIM = 4
ENTRY = {"model": "embed-test", "dimension": DIM, "document_prefix": ""}
SETTINGS = {"window": 3, "threshold": 0.85, "floor": 0.25}


def unit(*v):
    return [float(x) for x in v]


class Scores(unittest.TestCase):
    def test_a_score_is_the_highest_closeness_to_an_earlier_book_over_the_fields_both_have(self):
        order = ["a", "b", "c"]
        fields = {"a": {"neutral_problem": unit(1, 0, 0, 0)},
                  "b": {"neutral_problem": unit(0, 1, 0, 0), "neutral_approach": unit(1, 0, 0, 0)},
                  "c": {"neutral_approach": unit(1, 0.1, 0, 0)}}
        got = topicdecay.book_scores(order, fields)
        self.assertIsNone(got["a"])                       # nothing before it
        self.assertAlmostEqual(got["b"], 0.0)             # shares only the problem field with a, at right angles
        self.assertGreater(got["c"], 0.99)                # shares the approach field with b

    def test_a_book_with_no_field_shared_with_an_earlier_book_is_not_measured(self):
        got = topicdecay.book_scores(["a", "b"], {"a": {"neutral_problem": unit(1, 0, 0, 0)}, "b": {"neutral_provides": unit(1, 0, 0, 0)}})
        self.assertIsNone(got["b"])


class Novelty(unittest.TestCase):
    def test_the_window_is_the_topics_last_measured_books(self):
        entries = [("b1", "T"), ("b2", "T"), ("b3", "T"), ("b4", "T"), ("x", None)]
        scores = {"b1": None, "b2": 0.95, "b3": 0.10, "b4": 0.90, "x": 0.99}
        got = topicdecay.novelty_by_topic(entries, scores, window=3, threshold=0.85)
        self.assertEqual(got, {"T": {"novelty": round(1 - 2 / 3, 6), "books": 3}})

    def test_a_topic_with_fewer_books_than_the_window_has_no_novelty(self):
        got = topicdecay.novelty_by_topic([("b1", "T"), ("b2", "T")], {"b1": 0.9, "b2": 0.9}, window=3, threshold=0.85)
        self.assertEqual(got, {"T": {"novelty": None, "books": 2}})


class Weights(unittest.TestCase):
    def test_full_weight_scaled(self):
        self.assertEqual(topicdecay.weight(10, None, 0.25), 1000)
        self.assertEqual(topicdecay.weight(10, {"novelty": None, "books": 2}, 0.25), 1000)

    def test_falling_novelty_lowers_the_weight_down_to_the_floor(self):
        self.assertEqual(topicdecay.weight(10, {"novelty": 0.4, "books": 10}, 0.25), 400)
        self.assertEqual(topicdecay.weight(10, {"novelty": 0.0, "books": 10}, 0.25), 250)
        self.assertEqual(topicdecay.weight(1, {"novelty": 0.0, "books": 10}, 0.25), 25)

    def test_an_unserved_topic_is_at_the_floor_whatever_its_novelty(self):
        # plan 2026-12-05-serve-agent-topics-first-from-a-small-queue, increment E
        for entry in (None, {"novelty": None, "books": 2}, {"novelty": 0.9, "books": 10}, {"novelty": 0.0, "books": 10}):
            with self.subTest(entry=entry):
                self.assertEqual(topicdecay.weight(10, entry, 0.25, unserved=True), 250)
        self.assertEqual(topicdecay.weight(1, None, 0.001, unserved=True), 1)

    def test_every_weight_is_a_whole_number_of_at_least_1(self):
        for start in (1, 5, 999_999):
            for novelty in (0.0, 0.123456, 1.0):
                w = topicdecay.weight(start, {"novelty": novelty, "books": 3}, 0.001)
                self.assertIs(type(w), int)
                self.assertGreaterEqual(w, 1)
                self.assertLessEqual(w, start * topicdecay.SCALE)


class Record(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, "crawl"))
        self.calls = []

    def compute(self, novelty=0.5):
        def run():
            self.calls.append(1)
            return {"T": {"novelty": novelty, "books": 3}}
        return run

    def test_the_first_call_of_a_day_computes_and_records_and_a_later_one_reads(self):
        first = topicdecay.for_day(self.root, "2026-12-05", self.compute(0.5))
        later = topicdecay.for_day(self.root, "2026-12-05", self.compute(0.1))
        self.assertEqual(first, later)
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(first["topics"]["T"]["novelty"], 0.5)
        self.assertEqual(os.stat(topicdecay.path_of(self.root)).st_mode & 0o777, 0o600)

    def test_falling_novelty_lowers_the_next_days_weight(self):
        day1 = topicdecay.for_day(self.root, "2026-12-05", self.compute(1.0))
        day2 = topicdecay.for_day(self.root, "2026-12-06", self.compute(0.3))
        self.assertGreater(topicdecay.weight(10, day1["topics"]["T"], 0.25), topicdecay.weight(10, day2["topics"]["T"], 0.25))

    def test_an_unreadable_record_falls_back_to_the_starting_weights_and_says_so(self):
        with open(topicdecay.path_of(self.root), "w", encoding="utf-8") as f:
            f.write("not json")
        got = topicdecay.for_day(self.root, "2026-12-05", self.compute())
        self.assertEqual(got["topics"], {})
        self.assertIn("cannot be read", got["fallback"])
        self.assertEqual(self.calls, [])

    def test_a_measure_that_fails_records_the_starting_weights_for_the_day(self):
        def fails():
            raise KbError("numpy is not installed")
        got = topicdecay.for_day(self.root, "2026-12-05", fails)
        self.assertEqual(got["topics"], {})
        self.assertIn("numpy", got["fallback"])
        self.assertEqual(topicdecay.for_day(self.root, "2026-12-05", self.compute()), got)   # fixed for the day

    def test_a_planted_record_cannot_set_a_weight_outside_its_bounds(self):
        for novelty in (-5, 7, "x", float("nan")):
            with self.subTest(novelty=novelty):
                with open(topicdecay.path_of(self.root), "w", encoding="utf-8") as f:
                    json.dump({"format": 1, "day": "2026-12-05", "topics": {"T": {"novelty": novelty, "books": 3}}, "fallback": None}, f)
                got = topicdecay.for_day(self.root, "2026-12-05", self.compute())
                self.assertEqual(got["topics"], {})
                self.assertIsNotNone(got["fallback"])
        for novelty in (0.0, 1.0):
            w = topicdecay.weight(10, {"novelty": novelty, "books": 3}, 0.25)
            self.assertTrue(250 <= w <= 1000)

    def test_a_link_at_the_record_is_refused(self):
        target = os.path.join(self.root, "elsewhere.json")
        with open(target, "w", encoding="utf-8") as f:
            f.write("{}")
        os.symlink(target, topicdecay.path_of(self.root))
        got = topicdecay.for_day(self.root, "2026-12-05", self.compute())
        self.assertEqual(got["topics"], {})
        with open(target, encoding="utf-8") as f:
            self.assertEqual(f.read(), "{}")


class FakeStore:
    def __init__(self, books):
        self.books = books     # id -> (book.json dict, events)

    def list_books(self):
        return sorted(self.books)

    def read_book(self, book_id):
        return dict(self.books[book_id][0])

    def read_events(self, book_id):
        return list(self.books[book_id][1])


def book(state, filed, topic=None, version="v1"):
    events = [{"event": "filed", "at": filed}]
    if topic is not None:
        events.append({"event": "crawl_found", "topic": topic})
    return ({"state": state, "current_version": version, "added": filed}, events)


class Measure(unittest.TestCase):
    """The measure on a library: increment A's method."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def vectors_file(self, rows):
        conn = vectors.connect(vectors.path_of(self.root), create=True)
        meta = {"format": str(vectors.FORMAT), "model": "embed-test", "configured": "embed-test", "dimension": str(DIM),
                "built": "2026-12-04", "document_prefix_sha256": vectors.prefix_hash(ENTRY)}
        vectors._insert(conn, meta, [(b, v, 1, f, "0" * 64, vec) for b, v, f, vec in rows])
        conn.commit()
        conn.close()

    def test_close_books_lower_novelty_and_a_book_with_no_vector_is_left_out(self):
        store = FakeStore({
            "a": book("active", "2026-11-01T00:00:00Z"),
            "b": book("active", "2026-11-02T00:00:00Z", "T"),
            "c": book("active", "2026-11-03T00:00:00Z", "T"),
            "d": book("active", "2026-11-04T00:00:00Z", "T"),
            "e": book("active", "2026-11-05T00:00:00Z", "T"),       # no vector yet
            "w": book("weeded", "2026-11-01T12:00:00Z"),            # not active: not an earlier book
        })
        self.vectors_file([("a", "v1", "neutral_problem", unit(1, 0, 0, 0)), ("b", "v1", "neutral_problem", unit(1, 0.01, 0, 0)),
                           ("c", "v1", "neutral_problem", unit(0, 1, 0, 0)), ("d", "v1", "neutral_problem", unit(0, 1, 0.01, 0)),
                           ("w", "v1", "neutral_problem", unit(0, 0, 1, 0))])
        got = topicdecay.measure(store, self.root, ENTRY, window=3, threshold=0.85)
        self.assertEqual(got, {"T": {"novelty": round(1 - 2 / 3, 6), "books": 3}})

    def test_a_vector_that_is_not_finite_or_all_zeros_is_left_out(self):
        store = FakeStore({"a": book("active", "2026-11-01T00:00:00Z"), "b": book("active", "2026-11-02T00:00:00Z", "T"),
                           "c": book("active", "2026-11-03T00:00:00Z", "T")})
        self.vectors_file([("a", "v1", "neutral_problem", unit(1, 0, 0, 0)), ("b", "v1", "neutral_problem", unit(0, 0, 0, 0)),
                           ("c", "v1", "neutral_problem", [float("nan"), 1.0, 0.0, 0.0])])
        self.assertEqual(topicdecay.measure(store, self.root, ENTRY, window=1, threshold=0.85), {"T": {"novelty": None, "books": 0}})

    def test_only_the_current_version_is_used(self):
        store = FakeStore({"a": book("active", "2026-11-01T00:00:00Z"), "b": book("active", "2026-11-02T00:00:00Z", "T", version="v2")})
        self.vectors_file([("a", "v1", "neutral_problem", unit(1, 0, 0, 0)), ("b", "v1", "neutral_problem", unit(1, 0, 0, 0))])
        self.assertEqual(topicdecay.measure(store, self.root, ENTRY, window=1, threshold=0.85), {"T": {"novelty": None, "books": 0}})

    def test_without_numpy_the_measure_is_a_refusal(self):
        with mock.patch.dict("sys.modules", {"numpy": None}):
            with self.assertRaises(KbError) as caught:
                topicdecay.measure(FakeStore({}), self.root, ENTRY, window=3, threshold=0.85)
        self.assertIn("numpy", str(caught.exception))


class ReviewRoundOneOfD(Record):
    """Cases from the first review of increment D."""

    def test_a_record_lost_after_the_days_measure_gives_the_starting_weights_and_says_so(self):
        topicdecay.for_day(self.root, "2026-12-05", self.compute(0.5))
        os.unlink(topicdecay.path_of(self.root))
        got = topicdecay.for_day(self.root, "2026-12-05", self.compute(0.1), measured_today=True)
        self.assertEqual(got["topics"], {})
        self.assertIn("lost", got["fallback"])
        self.assertEqual(len(self.calls), 1)

    def test_a_record_that_cannot_be_written_gives_the_starting_weights(self):
        with mock.patch.object(topicdecay, "_write", side_effect=OSError(28, "No space left on device")):
            got = topicdecay.for_day(self.root, "2026-12-05", self.compute(0.5))
        self.assertEqual(got["topics"], {})
        self.assertIn("cannot be written", got["fallback"])

    def test_the_record_keeps_the_topics_measured_books(self):
        entries = [(f"b{i}", "T") for i in range(12)]
        got = topicdecay.novelty_by_topic(entries, {f"b{i}": 0.1 for i in range(12)}, window=10, threshold=0.85)
        self.assertEqual(got["T"], {"novelty": 1.0, "books": 12})

    def test_the_blocked_scores_are_the_whole_ones(self):
        import random
        rng = random.Random(7)
        order = [f"b{i}" for i in range(300)]
        fields = {b: {f: [rng.uniform(-1, 1) for _ in range(DIM)] for f in topicdecay.FIELDS if rng.random() < 0.8} for b in order}
        got = topicdecay.book_scores(order, fields, block=37)
        whole = topicdecay.book_scores(order, fields, block=10_000)
        for b in order:
            if whole[b] is None:
                self.assertIsNone(got[b])
            else:
                self.assertAlmostEqual(got[b], whole[b], places=5)


if __name__ == "__main__":
    unittest.main()
