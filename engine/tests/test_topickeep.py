"""The keeper of the agent topics for the judge's second test (`kb/topickeep.py`, Increment C of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_topickeep`."""
import tempfile
import unittest
from datetime import datetime, timezone
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401

from kb import KbError, agenttopics, topickeep

NOW = datetime(2026, 12, 6, 12, 0, 0, tzinfo=timezone.utc)


def row(topic, questions=(), status="live"):
    return {"topic": topic, "status": status, "questions": list(questions)}


class Load(unittest.TestCase):
    def test_with_the_cut_off_empty_nothing_is_read(self):
        with mock.patch.object(agenttopics, "listing", side_effect=AssertionError("read")):
            self.assertEqual(topickeep.load("/index", None, NOW), (None, None))

    def test_with_both_numbers_empty_nothing_is_read_and_with_only_the_floor_set_the_keeper_does_not_keep(self):
        with mock.patch.object(agenttopics, "listing", side_effect=AssertionError("read")):
            self.assertEqual(topickeep.load("/index", None, NOW, floor=None), (None, None))
        with mock.patch.object(agenttopics, "listing", return_value=[row("Cribbage")]):
            keeper, why = topickeep.load("/index", None, NOW, floor=0.45)
            both, _ = topickeep.load("/index", 0.7, NOW, floor=0.45)
            plain, _ = topickeep.load("/index", 0.7, NOW)
        self.assertEqual((why, keeper.keeps, keeper.floor, keeper.cut), (None, False, 0.45, 0.45))
        self.assertEqual((both.keeps, both.floor, both.cut), (True, 0.45, 0.7))
        self.assertEqual((plain.keeps, plain.floor, plain.cut), (True, None, 0.7))

    def test_a_store_that_cannot_be_read_gives_no_keeper_when_only_the_floor_is_set(self):
        with mock.patch.object(agenttopics, "listing", side_effect=OSError("disk")):
            self.assertEqual(topickeep.load("/index", None, NOW, floor=0.45), (None, topickeep.UNREADABLE))

    def test_every_topic_of_the_store_is_an_agent_topic_whether_live_expired_or_removed(self):
        rows = [row("Cribbage", ["Q1"]), row("Old topic", status="expired"), row("Gone topic", status="removed")]
        with mock.patch.object(agenttopics, "listing", return_value=rows) as listing:
            keeper, why = topickeep.load("/index", 0.7, NOW)
        self.assertEqual((why, sorted(keeper.topics), keeper.cut), (None, ["cribbage", "gonetopic", "oldtopic"], 0.7))
        self.assertEqual(listing.call_args.kwargs, {"now": NOW, "upgrade": False})

    def test_a_topic_added_again_is_one_topic_with_its_questions_joined(self):
        rows = [row("Cribbage", ["Q1", "Q2"]), row("cribbage ", ["Q2", "Q3"])]
        with mock.patch.object(agenttopics, "listing", return_value=rows):
            keeper, _ = topickeep.load("/index", 0.7, NOW)
        self.assertEqual(keeper.topics["cribbage"], ("Cribbage", ["Q1", "Q2", "Q3"]))

    def test_a_store_that_cannot_be_read_gives_no_keeper_and_a_fixed_sentence(self):
        for error in (KbError("the store of agent topics cannot be read (secret detail)"), OSError("disk")):
            with mock.patch.object(agenttopics, "listing", side_effect=error):
                self.assertEqual(topickeep.load("/index", 0.7, NOW), (None, topickeep.UNREADABLE))

    def test_whatever_a_damaged_store_raises_gives_no_keeper_and_the_fixed_sentence(self):
        for error in (TypeError("x"), RecursionError("x"), ValueError("x")):
            with mock.patch.object(agenttopics, "listing", side_effect=error):
                self.assertEqual(topickeep.load("/index", 0.7, NOW), (None, topickeep.UNREADABLE))

    def test_a_missing_store_is_no_topics_and_makes_nothing(self):
        with tempfile.TemporaryDirectory() as root:
            keeper, why = topickeep.load(root, 0.7, NOW)
            self.assertEqual((keeper.topics, why), ({}, None))
            import os
            self.assertEqual(os.listdir(root), [])

    def test_a_row_that_is_not_text_is_left_out(self):
        with mock.patch.object(agenttopics, "listing", return_value=[row(None), row(""), {"topic": 7}, row("Fine", [3, "Q"])]):
            keeper, _ = topickeep.load("/index", 0.7, NOW)
        self.assertEqual(keeper.topics, {"fine": ("Fine", ["Q"])})


class TheKeeper(unittest.TestCase):
    def keeper(self):
        return topickeep.Keeper(0.5, {"cribbage": ("Cribbage", ["How is a hand scored?"])})

    def test_the_cut_off_is_a_number_from_0_to_1(self):
        for bad in (-0.1, 1.1, None, "0.5", True, float("nan"), float("inf")):
            with self.assertRaises(KbError, msg=repr(bad)):
                topickeep.Keeper(bad, {})
        for good in (0, 1, 0.5):
            self.assertEqual(topickeep.Keeper(good, {}).cut, float(good))

    def test_the_floor_is_a_number_from_0_to_1_or_none(self):
        for bad in (-0.1, 1.1, "0.5", True, float("nan"), float("inf")):
            with self.assertRaises(KbError, msg=repr(bad)):
                topickeep.Keeper(0.5, {}, floor=bad)
        for good in (None, 0, 1, 0.45):
            keeper = topickeep.Keeper(0.5, {}, floor=good)
            self.assertEqual(keeper.floor, None if good is None else float(good))
        self.assertTrue(topickeep.Keeper(0.5, {}).keeps)
        self.assertFalse(topickeep.Keeper(0.5, {}, keeps=False).keeps)

    def test_the_key_of_a_topic_is_found_by_case_and_spacing_and_only_for_a_topic_of_the_store(self):
        keeper = self.keeper()
        self.assertEqual((keeper.key(" CRIBBAGE "), keeper.key("Poker"), keeper.key(None), keeper.key(""), keeper.key(7)), ("cribbage", None, None, None, None))

    def test_the_closeness_is_the_nearest_of_the_topic_and_its_questions_and_the_embeddings_are_made_once(self):
        keeper, calls = self.keeper(), []

        def embed(texts):
            calls.append(list(texts))
            return [[1.0, 0.0], [0.0, 1.0]]

        plain = lambda text, limit: text[:limit]
        self.assertAlmostEqual(keeper.closeness("cribbage", [0.0, 1.0], embed, plain), 1.0)
        self.assertAlmostEqual(keeper.closeness("cribbage", [1.0, 0.0], embed, plain), 1.0)
        self.assertEqual(calls, [["Cribbage", "How is a hand scored?"]])

    def test_a_text_is_cut_and_one_that_is_empty_when_plain_is_not_embedded(self):
        keeper = topickeep.Keeper(0.5, {"t": ("x" * 1000, ["", "q"])})
        seen = []
        keeper.closeness("t", [1.0], lambda texts: seen.extend(texts) or [[1.0]] * len(texts), lambda text, limit: text[:limit])
        self.assertEqual(seen, ["x" * topickeep.CUT, "q"])

    def test_the_closeness_stays_in_the_range_of_a_cosine(self):
        keeper = self.keeper()
        self.assertEqual(keeper.closeness("cribbage", [1.0, 0.0], lambda texts: [[1.0000001, 0.0]] * len(texts), lambda t, n: t), 1.0)

    def test_the_module_opens_no_model_and_no_network(self):
        for name in ("models", "socket", "urllib", "subprocess", "webclient", "placement"):
            self.assertNotIn(name, vars(topickeep), name)


if __name__ == "__main__":
    unittest.main()
