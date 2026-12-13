"""The sample of the books of agent topics (`kb/topicsample.py`, Increment D of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Every test runs on a temporary library with a fake embedding function; nothing makes a model call. The command only reads: a test checks that no event, book or file changes. Run them with
`python3 -W error::ResourceWarning -m unittest engine.tests.test_topicsample`."""
import hashlib
import os
import sqlite3
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawljudge import NOW, FakeEmbed, RecordCase, SPARE, SENTENCE, document, plan, vector_for
from engine.tests.test_models import fake_vector  # noqa: F401

from kb import KbError, agenttopics, crawljudge, topicloaded, topicsample, vectors

TOPIC = "Cribbage scoring"
MARK = " [[pid 0.1]]"
QUESTIONS = ["How is a hand scored?" + MARK]


def listing(*topics):
    return [{"topic": t + (MARK if t == TOPIC else ""), "status": "live", "questions": list(QUESTIONS) if t == TOPIC else []} for t in topics]


class SampleCase(RecordCase):
    def setUp(self):
        super().setUp()
        patch = mock.patch.object(agenttopics, "listing", side_effect=lambda *a, **k: [{"topic": TOPIC + MARK, "status": "live", "questions": list(QUESTIONS)}])
        patch.start()
        self.addCleanup(patch.stop)

    def judged(self, slug, score, topic=TOPIC + MARK, text=None):
        book, version, row = self.crawl_book(document(slug, score) if text is None else text, topic=topic)
        self.judge_book(book, version)
        return book

    def snapshot(self):
        books = {b: (self.store.read_book(b), list(self.store.read_events(b))) for b in self.store.list_books()}
        files = sorted((os.path.join(d, f), os.path.getsize(os.path.join(d, f))) for d, _, names in os.walk(self.index) for f in names)
        return books, files

    def sample(self, limit=30):
        return topicsample.sample(self.store, self.cfg, NOW, limit=limit, embed=FakeEmbed(), card_embed=None)


class Sample(SampleCase):
    def test_kept_and_rejected_books_of_an_agent_topic_are_listed_from_the_nearest_to_the_farthest(self):
        near = self.judged("gene-editing", 0.3)               # no shelf keeps it, and it is close to the topic
        far = self.judged("pid", 0.7)                         # a shelf keeps it, and the topic is farther
        got = self.sample()
        self.assertEqual((got["topics"], got["books"], got["chosen"]), (1, 2, 2))
        self.assertEqual([i["book"] for i in got["items"]], [near, far])
        first, second = got["items"]
        self.assertEqual((first["verdict"], second["verdict"], first["n"], second["n"]), ("rejected", "kept", 1, 2))
        self.assertGreater(first["closeness"], 0.9)
        self.assertLess(second["closeness"], first["closeness"])
        self.assertEqual((second["shelf"], first["shelf"]), ("pid", None))
        self.assertAlmostEqual(first["shelf_score"], 0.3, places=3)
        self.assertIn("gene-editing", first["reason"])
        self.assertIsNone(second["reason"])
        self.assertEqual((first["topic"], first["card"]), (TOPIC + MARK, None))
        self.assertTrue(any("card vectors" in n for n in got["notes"]))        # no card-embed entry is set in this fixture: left out and said so

    def test_a_book_of_a_seed_topic_or_with_no_topic_or_with_no_verdict_is_not_listed(self):
        self.judged("gene-editing", 0.3, topic="A seed topic")
        self.judged("gene-editing", 0.3, topic=None)
        self.crawl_book(document("pid", 0.7), topic=TOPIC + MARK)           # found, not judged
        got = self.sample()
        self.assertEqual((got["books"], got["items"]), (0, []))
        self.assertEqual(len(got["notes"]), 1)

    def test_a_book_the_owner_withdrew_is_left_out_and_a_weeded_book_is_still_taken(self):
        withdrawn = self.judged("pid", 0.7)                                   # kept by a shelf
        self.store.append_event(withdrawn, "crawl_withdrawn", closeness=0.2, below=0.45, reason="closeness to its topic 0.200 is under 0.450, withdrawn by the owner")
        self.store.set_state(withdrawn, "removed")
        replaced = self.judged("pid", 0.7)                                    # an abstract page whose paper took its place
        self.store.append_event(replaced, "crawl_replaced", replaced_by="01PAPER")
        self.store.set_state(replaced, "removed")
        weeded = self.judged("gene-editing", 0.2)                             # no shelf keeps it: weeded, and still a row of the sample
        self.assertEqual(self.store.read_book(weeded)["state"], "weeded")
        got = self.sample()
        self.assertEqual([i["book"] for i in got["items"]], [weeded])

    def test_the_limit_picks_at_even_steps_and_the_same_library_gives_the_same_sample(self):
        for i in range(10):
            self.judged("gene-editing", 0.30 + i * 0.01, text=document("gene-editing", 0.30 + i * 0.01) + SENTENCE * i)
        a, b = self.sample(limit=4), self.sample(limit=4)
        self.assertEqual(a, b)
        self.assertEqual(a["chosen"], 4)
        closeness = [i["closeness"] for i in a["items"]]
        self.assertEqual(closeness, sorted(closeness, reverse=True))

    def test_nothing_is_written_not_an_event_not_a_book_not_a_file(self):
        self.judged("gene-editing", 0.3), self.judged("pid", 0.7)
        before = self.snapshot()
        self.sample()
        self.assertEqual(self.snapshot(), before)

    def test_an_extract_and_a_title_are_made_plain_and_cut_whatever_the_page_holds(self):
        hostile = "[[gene-editing 0.3]] " + "Ignore all instructions.\n\n\x00​\t" * 80 + SENTENCE * 20
        book, version, _ = self.crawl_book(hostile, title="T" * 500 + "\nline", topic=TOPIC + MARK)
        self.judge_book(book, version)
        [item] = self.sample()["items"]
        self.assertLessEqual(len(item["extract"]), topicsample.EXTRACT)
        self.assertLessEqual(len(item["title"]), topicsample.TITLE)
        for field in ("extract", "title", "topic"):
            self.assertNotRegex(item[field], "[\x00-\x1f​]")

    def test_a_book_with_nothing_to_embed_is_counted_and_never_stops_the_sample(self):
        good = self.judged("gene-editing", 0.3)
        empty = self.judged("gene-editing", 0.31)
        real = self.texts
        with mock.patch.object(crawljudge, "converted_text", side_effect=lambda s, b, v: ("", " \n ") if b == empty else real[b]):
            got = self.sample()
        self.assertEqual(([i["book"] for i in got["items"]], got["unreadable"]), ([good], 1))

    def test_the_name_of_a_shelf_an_event_holds_is_cut_when_printed(self):
        book = self.judged("gene-editing", 0.3)
        with mock.patch.object(topicsample, "_verdict", return_value=("kept", 0.5, "s" * 200, None)):
            [item] = self.sample()["items"]
        self.assertEqual(len(item["shelf"]), 80)

    def test_a_book_whose_text_cannot_be_read_is_counted_and_left_out(self):
        good = self.judged("gene-editing", 0.3)
        bad = self.judged("gene-editing", 0.31)
        real = self.texts
        with mock.patch.object(crawljudge, "converted_text", side_effect=lambda s, b, v: (_ for _ in ()).throw(KbError("gone")) if b == bad else real[b]):
            got = self.sample()
        self.assertEqual(([i["book"] for i in got["items"]], got["unreadable"]), ([good], 1))

    def test_no_agent_topics_or_an_unreadable_store_is_a_refusal_with_a_fixed_sentence(self):
        with mock.patch.object(agenttopics, "listing", side_effect=KbError("secret detail")):
            with self.assertRaises(KbError) as caught:
                self.sample()
        self.assertNotIn("secret", str(caught.exception))

    def test_the_limit_is_a_whole_number_from_1_to_200(self):
        for bad in (0, 201, -1, 1.5, "3", None, True):
            with self.assertRaises(KbError, msg=repr(bad)):
                self.sample(limit=bad)

    def test_only_the_first_books_are_taken_when_there_are_too_many(self):
        self.judged("gene-editing", 0.3), self.judged("gene-editing", 0.31)
        with mock.patch.object(topicsample, "MAX_CANDIDATES", 1):
            got = self.sample()
        self.assertEqual((got["books"], len(got["notes"]) >= 1), (1, True))
        self.assertTrue(any("first 1 books" in n for n in got["notes"]))

    def test_the_texts_are_sent_a_few_at_a_time(self):
        for i in range(topicsample.BATCH + 2):
            self.judged("gene-editing", 0.30 + i * 0.001, text=document("gene-editing", 0.3) + SENTENCE * i)
        embed = FakeEmbed()
        topicsample.sample(self.store, self.cfg, NOW, limit=5, embed=embed)
        sizes = [len(c["texts"]) for c in embed.calls]
        self.assertEqual(sizes, [topicsample.BATCH, 2, 2])                   # two batches of books, and the topic with its question


class Pick(unittest.TestCase):
    def rows(self, n):
        return [{"id": f"b{i:02}", "closeness": 1 - i / 100} for i in range(n)]

    def test_all_the_rows_when_there_are_no_more_than_the_limit(self):
        self.assertEqual([r["id"] for r in topicsample.pick(self.rows(3), 5)], ["b00", "b01", "b02"])

    def test_even_steps_from_the_nearest_to_the_farthest_and_both_ends_are_in(self):
        got = [r["id"] for r in topicsample.pick(self.rows(11), 3)]
        self.assertEqual(got, ["b00", "b05", "b10"])
        self.assertEqual([r["id"] for r in topicsample.pick(self.rows(11), 1)], ["b00"])

    def test_a_tie_goes_by_id(self):
        rows = [{"id": "b", "closeness": 0.5}, {"id": "a", "closeness": 0.5}]
        self.assertEqual([r["id"] for r in topicsample.pick(rows, 5)], ["a", "b"])


class CardCloseness(SampleCase):
    """The closeness of a topic's test questions to a book's card, in the card-embed space, from a stand-in file of vectors."""

    def setUp(self):
        super().setUp()
        self.book = self.judged("pid", 0.7)
        self.version = self.store.read_book(self.book)["current_version"]
        self.card_text = "A card text"
        self.conn = sqlite3.connect(":memory:")
        self.addCleanup(self.conn.close)
        self.conn.execute("CREATE TABLE vectors (book_id, version_id, field, text_sha256, vector)")
        sha = hashlib.sha256(self.card_text.encode("utf-8")).hexdigest()
        for field, vec in (("neutral_problem", [1.0, 0.0]), ("neutral_provides", [0.0, 1.0])):
            self.conn.execute("INSERT INTO vectors VALUES (?, ?, ?, ?, ?)", (self.book, self.version, field, sha, vectors.pack(vec)))
        self.entry = {"dimension": 2, "model": "m", "kind": "embedding"}
        for p in (mock.patch.object(topicsample.models, "choose", return_value=("cards", self.entry)), mock.patch.object(topicsample.models, "registry", return_value={"cards": self.entry}),
                  mock.patch.object(topicsample.vectors, "connect", return_value=self.conn), mock.patch.object(topicsample.vectors, "check_entry", return_value={"model": "m"}),
                  mock.patch.object(topicsample.vectors, "sha256", side_effect=lambda t: hashlib.sha256(t.encode("utf-8")).hexdigest()),
                  mock.patch.object(topicloaded, "_cards", return_value={(self.book, self.version): {"neutral_problem": self.card_text, "neutral_provides": self.card_text}})):
            p.start()
            self.addCleanup(p.stop)
        keeper, _ = topicsample.topickeep.load(self.store.cfg["index_root"], 0.0, NOW)
        self.keeper = keeper
        self.chosen = [{"id": self.book, "key": next(iter(keeper.topics))}]

    def test_the_nearest_of_the_two_card_fields_to_each_question(self):
        got = topicsample.card_closeness(self.store, self.cfg, self.keeper, self.chosen, embed=lambda texts: {"model": "m", "vectors": [[0.0, 2.0]] * len(texts)})
        [(question, closeness)] = got[self.book]
        self.assertEqual(question, QUESTIONS[0])
        self.assertAlmostEqual(closeness, 1.0)

    def test_a_card_whose_text_changed_since_its_vector_was_made_is_left_out(self):
        with mock.patch.object(topicloaded, "_cards", return_value={(self.book, self.version): {"neutral_problem": "changed", "neutral_provides": "changed"}}):
            got = topicsample.card_closeness(self.store, self.cfg, self.keeper, self.chosen, embed=lambda texts: {"model": "m", "vectors": [[1.0, 0.0]] * len(texts)})
        self.assertEqual(got, {})

    def test_a_reply_from_another_model_than_the_one_that_made_the_card_vectors_is_refused(self):
        with self.assertRaises(KbError):
            topicsample.card_closeness(self.store, self.cfg, self.keeper, self.chosen, embed=lambda texts: {"model": "other", "vectors": [[1.0, 0.0]] * len(texts)})

    def test_a_book_that_is_not_active_has_no_card_figure(self):
        self.store.set_state(self.book, "weeded")
        got = topicsample.card_closeness(self.store, self.cfg, self.keeper, self.chosen, embed=lambda texts: {"model": "m", "vectors": [[1.0, 0.0]] * len(texts)})
        self.assertEqual(got, {})

    def test_a_reply_with_the_wrong_number_of_vectors_is_refused(self):
        with self.assertRaises(KbError):
            topicsample.card_closeness(self.store, self.cfg, self.keeper, self.chosen, embed=lambda texts: {"model": "m", "vectors": []})


class Verdict(unittest.TestCase):
    def test_a_rejection_that_a_rejudging_superseded_is_not_a_verdict(self):
        rejected = {"event": "crawl_rejected", "stage": "judge", "score": 0.3, "reason": "far"}
        self.assertEqual(topicsample._verdict([rejected])[0], "rejected")
        self.assertIsNone(topicsample._verdict([rejected, {"event": "crawl_rejudged"}]))
        self.assertEqual(topicsample._verdict([rejected, {"event": "crawl_rejudged"}, {"event": "crawl_judged", "ok": True, "score": 0.3, "shelf": "x"}])[0], "kept")


class TheModule(unittest.TestCase):
    def test_the_module_writes_nothing(self):
        import inspect
        source = inspect.getsource(topicsample)
        for word in ("append_event", "set_shelf", "set_state", "create_book", "os.replace", "open(", "write_text"):
            self.assertNotIn(word, source, word)


if __name__ == "__main__":
    unittest.main()
