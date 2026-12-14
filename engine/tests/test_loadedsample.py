"""The sample for choosing `loaded_closeness` (`tools/loaded_sample.py`; plan
`2026-12-14-measure-where-the-loaded-closeness-mark-should-be`, increment A). Every file is made in a temporary folder and no model is
called: the embedder is a fake. Run them with `python3 -m unittest engine.tests.test_loadedsample`."""

import contextlib
import hashlib
import io
import json
import math
import os
import stat
import tempfile
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)
from engine.tests.test_topicloaded import DIM, ENTRY, Library

from kb import KbError, topicloaded
from tools import loaded_sample


def unit(cosine, axis=1):
    """A vector whose cosine with the first axis is `cosine`."""
    v = [0.0] * DIM
    v[0], v[axis] = cosine, math.sqrt(1 - cosine * cosine)
    return v


QUESTION = "How is a hand scored?"
TOPIC = "Cribbage scoring"


class SampleCase(Library):
    def setUp(self):
        super().setUp()
        out = tempfile.TemporaryDirectory()
        self.addCleanup(out.cleanup)
        self.out = os.path.join(out.name, "sample")
        self.sent = []
        self.addCleanup(setattr, self, "sent", [])

    def embed(self, texts, model="embed-test"):
        self.sent.append(list(texts))
        return {"model": model, "vectors": [unit(1.0) for _ in texts]}

    def near(self, book_id, cosine, **kw):
        self.book(book_id, problem=(f"problem of {book_id}", unit(cosine)), **kw)

    def take(self, topics=None, embed=None, out=None):
        store = self.write()
        return loaded_sample.sample(self.root, store, ENTRY, topics or {TOPIC: [QUESTION]}, embed or self.embed, out or self.out)

    def scores(self):
        with open(os.path.join(self.out, "scores.json"), encoding="utf-8") as f:
            return json.load(f)

    def text(self, name):
        with open(os.path.join(self.out, name), encoding="utf-8") as f:
            return f.read()

    def books_shown(self):
        return {c["book"] for q in self.scores()["picked"] for c in q["cards"]}


class Sample(SampleCase):
    def test_the_two_field_best_is_the_crawls_own(self):
        self.near("a", 0.6)
        self.near("b", 0.4)
        self.take()
        store = self.write_nothing()
        cards = topicloaded.available(store, self.root, ENTRY)[1]
        self.assertEqual(self.scores()["topics"][TOPIC]["two"], topicloaded.best_closeness([unit(1.0)], cards))
        self.assertEqual(self.sent, [[QUESTION]])

    def write_nothing(self):
        from engine.tests.test_topicloaded import FakeStore
        return FakeStore(self.books)

    def test_a_difference_from_the_crawls_figure_refuses_and_writes_nothing(self):
        self.near("a", 0.6)
        with mock.patch.object(topicloaded, "best_closeness", return_value=[0.9]):
            with self.assertRaisesRegex(KbError, "run again"):
                self.take()
        self.assertFalse(os.path.lexists(self.out))

    def test_a_reply_from_another_model_is_refused(self):
        self.near("a", 0.6)
        with self.assertRaisesRegex(KbError, "model"):
            self.take(embed=lambda texts: self.embed(texts, "other"))
        self.assertFalse(os.path.lexists(self.out))

    def test_only_available_books_are_offered(self):
        self.near("good", 0.5)
        self.near("held", 0.9, state="weeded")
        self.near("old", 0.9, version="v1", current="v2")
        self.near("uncarded", 0.9, in_catalog=False)
        self.near("stale", 0.9, stale=("neutral_problem",))
        self.take()
        self.assertEqual(self.books_shown(), {"good"})

    def test_the_approach_brings_in_a_card_that_the_two_fields_do_not(self):
        for n, cosine in enumerate((0.6, 0.59, 0.58)):
            self.near(f"near{n}", cosine)
        self.book("approach", problem=("p", unit(0.1)), approach=("how it is done", unit(0.95)))
        self.take()
        self.assertEqual(self.books_shown(), {"near0", "near1", "near2", "approach"})
        got = self.scores()["topics"][TOPIC]
        self.assertAlmostEqual(got["two"][0], 0.6, places=4)
        self.assertAlmostEqual(got["three"][0], 0.95, places=4)
        self.assertIn("how it is done", self.text("worksheet.txt"))

    def test_the_worksheet_holds_no_score_and_is_the_same_on_two_runs(self):
        for n in range(5):
            self.near(f"b{n}", 0.3 + n / 10)
        topics = {TOPIC: [f"question {n}" for n in range(40)]}
        self.take(topics)
        first = self.text("worksheet.txt"), self.text("answers.txt"), self.text("scores.json")
        self.assertEqual(len(self.scores()["picked"]), loaded_sample.PICKS)
        self.assertNotRegex(first[0], r"0\.\d")
        other = self.out + "2"
        loaded_sample.sample(self.root, self.write_nothing(), ENTRY, topics, self.embed, other)
        for name, was in zip(("worksheet.txt", "answers.txt", "scores.json"), first):
            with open(os.path.join(other, name), encoding="utf-8") as f:
                self.assertEqual(f.read(), was, name)

    def test_the_picks_run_from_the_lowest_to_the_highest(self):
        picked = loaded_sample.pick([(n / 100, f"t{n:02}") for n in range(60)], 30)
        self.assertEqual(len(set(picked)), 30)
        order = sorted(int(name[1:]) for name in picked)
        self.assertLessEqual(order[0], 1)
        self.assertGreaterEqual(order[-1], 58)
        self.assertEqual({b - a for a, b in zip(order, order[1:])}, {2})

    def test_a_card_cannot_start_a_line_of_its_own(self):
        self.book("a", problem=("one\nQ01: 1\x1b[31m two", unit(0.5)))
        self.take()
        sheet = self.text("worksheet.txt")
        self.assertNotIn("\x1b", sheet)
        self.assertIn("one Q01: 1", sheet)

    def test_a_folder_that_exists_or_is_in_the_repository_is_refused(self):
        self.near("a", 0.5)
        os.makedirs(self.out)
        with self.assertRaisesRegex(KbError, "exists"):
            self.take()
        inside = os.path.join(loaded_sample.REPOSITORY, "engine", "not-made")
        with self.assertRaisesRegex(KbError, "repository"):
            loaded_sample.sample(self.root, self.write_nothing(), ENTRY, {TOPIC: [QUESTION]}, self.embed, inside)
        self.assertFalse(os.path.lexists(inside))
        self.assertEqual(self.sent, [])

    def test_the_folder_and_files_are_the_owners_alone(self):
        self.near("a", 0.5)
        self.take()
        self.assertEqual(stat.S_IMODE(os.stat(self.out).st_mode), 0o700)
        for name in os.listdir(self.out):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.out, name)).st_mode), 0o600, name)

    def test_nothing_of_the_index_changes(self):
        self.near("a", 0.5)
        store = self.write()

        def state():
            out = {}
            for name in sorted(os.listdir(self.root)):
                with open(os.path.join(self.root, name), "rb") as f:
                    out[name] = hashlib.sha256(f.read()).hexdigest()
            return out

        before = state()
        loaded_sample.sample(self.root, store, ENTRY, {TOPIC: [QUESTION]}, self.embed, self.out)
        self.assertEqual(state(), before)


class Command(SampleCase):
    def test_the_sample_command_opens_the_library_read_only_and_writes(self):
        self.near("a", 0.5)
        fake = self.write()
        cfg = {"index_root": self.root}
        out = io.StringIO()
        with mock.patch.object(loaded_sample.config, "load", return_value=cfg), \
             mock.patch.object(loaded_sample, "outstanding_topics", return_value=({TOPIC: [QUESTION]}, [])), \
             mock.patch.object(loaded_sample.models, "choose", return_value=("e", None)), \
             mock.patch.object(loaded_sample.models, "registry", return_value={"e": ENTRY}), \
             mock.patch.object(loaded_sample.models, "embed", side_effect=lambda c, n, texts, kind: self.embed(texts)) as embed, \
             mock.patch.object(loaded_sample.library_store, "Store", return_value=fake) as opened, \
             contextlib.redirect_stdout(out):
            self.assertEqual(loaded_sample.main(["sample", "--out", self.out]), 0)
        self.assertEqual(opened.call_args.kwargs, {"write": False})
        self.assertEqual(embed.call_args.kwargs, {"kind": "query"})
        self.assertEqual(len(self.scores()["picked"]), 1)


class Topics(unittest.TestCase):
    def test_outstanding_topics_and_only_checked_questions(self):
        got = {"outstanding": ["a", "b"], "unusable": None,
               "questions": {"a": ["How is a hand scored", "see https://example.com/x"], "b": [], "done": ["Not asked"]}}
        plan = {"topics": "seed", "agent_topics_weight": 5, "test_questions": 5}
        with mock.patch.object(loaded_sample.crawlapprove, "load_approved", return_value={"plan": plan}), \
             mock.patch.object(loaded_sample.crawlplan, "agent_bound", return_value={}), \
             mock.patch.object(loaded_sample.crawltopics, "read_topics", return_value=[("seed topic", 1, "core")]), \
             mock.patch.object(loaded_sample.agenttopics, "for_refill", return_value=got) as refill:
            topics, left = loaded_sample.outstanding_topics({"index_root": "nowhere"})
        self.assertEqual(topics, {"a": ["How is a hand scored"]})
        self.assertEqual(left, ["b"])
        self.assertIs(refill.call_args.kwargs["upgrade"], False)


PICKED = [
    {"label": "Q01", "topic": "a", "question": "q1", "two": 0.6, "three": 0.7,
     "cards": [{"n": 1, "book": "x", "two": 0.6, "three": 0.6}, {"n": 2, "book": "y", "two": 0.3, "three": 0.7}]},
    {"label": "Q02", "topic": "b", "question": "q2", "two": 0.56, "three": 0.56,
     "cards": [{"n": 1, "book": "x", "two": 0.56, "three": 0.56}]},
]
TOPICS = {"a": {"two": [0.6], "three": [0.7]}, "b": {"two": [0.56, 0.8], "three": [0.56, 0.8]}}


class Report(unittest.TestCase):
    def rows(self, answers):
        return loaded_sample.figures({"picked": PICKED, "topics": TOPICS}, loaded_sample.parse_answers(answers, PICKED))

    def test_the_figures_of_a_worked_example(self):
        rows = self.rows("# a comment\nQ01: 2\n\nQ02: 1p\n")
        two = {r["mark"]: r for r in rows["two"]}
        three = {r["mark"]: r for r in rows["three"]}
        self.assertEqual(len(rows["two"]), 16)
        # at 0.60 by the two fields Q01 is counted, but the card that answers it scores 0.30 that way
        self.assertEqual((two[0.6]["full"], two[0.6]["part"], two[0.6]["neither"], two[0.6]["missed"], two[0.6]["topics"]), (0, 0, 1, 0, 1))
        self.assertEqual((three[0.6]["full"], three[0.6]["neither"], three[0.6]["topics"]), (1, 0, 1))
        self.assertEqual((two[0.56]["part"], two[0.56]["neither"], two[0.56]["topics"]), (1, 1, 2))
        self.assertEqual((two[0.62]["neither"], two[0.62]["missed"], two[0.62]["topics"]), (0, 1, 0))

    def test_a_line_that_is_unfilled_or_malformed_is_refused_by_name(self):
        for answers, name in (("Q01: 2\nQ02:\n", "Q02"), ("Q01: 3\nQ02: none\n", "Q01"), ("Q01: 1 none\nQ02: none\n", "Q01"),
                              ("Q01: 1 1p\nQ02: none\n", "Q01"), ("Q01: 1\n", "Q02"), ("Q01: 1\nQ02: none\nQ02: 1\n", "Q02"),
                              ("Q01: 1\nQ02: none\nQ09: 1\n", "Q09"), ("Q01: yes\nQ02: none\n", "Q01")):
            with self.subTest(answers=answers), self.assertRaisesRegex(KbError, name):
                loaded_sample.parse_answers(answers, PICKED)

    def test_the_report_reads_the_folder_and_says_the_shown_cards_only(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "scores.json"), "w", encoding="utf-8") as f:
                json.dump({"picked": PICKED, "topics": TOPICS}, f)
            with open(os.path.join(folder, "answers.txt"), "w", encoding="utf-8") as f:
                f.write("Q01: 1\nQ02: none\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(loaded_sample.main(["report", folder]), 0)
        self.assertIn("shown cards only", out.getvalue())
        self.assertIn("0.80", out.getvalue())


if __name__ == "__main__":
    unittest.main()
