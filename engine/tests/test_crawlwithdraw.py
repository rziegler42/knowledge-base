"""The owner's command that lists kept books of agent topics to put away (`kb/crawlwithdraw.py`, Increment A of the plan `2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names`).

Every test runs on a temporary library with a fake embedding function. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlwithdraw`."""
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawljudge import NOW, TOPIC, TOPIC_MARK, FakeEmbed, RecordCase, document

from kb import KbError, agenttopics, crawlbooks, crawljudge, crawlwithdraw, topickeep

OFF = document("gene-editing", 0.99)                 # a text whose fake embedding is far from the topic (about 0.14)
ON = document("gene-editing", 0.3)                   # a text whose fake embedding is close to the topic (above 0.9)


class Case(RecordCase):
    def keeper(self, below=0.45):
        return topickeep.Keeper(below, {agenttopics.key_of(TOPIC): (TOPIC + TOPIC_MARK, ["How is a hand scored?" + TOPIC_MARK])})

    def kept(self, topic=TOPIC, text=OFF, shelved=True):
        """A crawl book that the judge kept and that the crawl then shelved: the events `crawl_judged` (ok) and `reshelved`."""
        book, version, row = self.crawl_book(text, topic=topic)
        crawlbooks.record_judged(self.store, book, 0.6, "gene-editing", True)
        if shelved:
            self.store.append_event(book, "reshelved", via="crawl", basis="model-pick", to="gene-editing")
            self.store.set_shelf(book, "gene-editing")
        return book, version, row

    def listing(self, books, below=0.45, embed=None):
        return crawlwithdraw.listing(self.store, self.cfg, self.keeper(below), list(books), embed or FakeEmbed())

    def why(self, got, book):
        return [s["why"] for s in got["skipped"] if s["book"] == book]


class Listing(Case):
    def test_a_named_kept_book_under_the_bound_is_listed_with_its_closeness_its_topic_and_a_digest(self):
        book, _, _ = self.kept()
        got = self.listing([book])
        self.assertEqual([item["book"] for item in got["ready"]], [book])
        item = got["ready"][0]
        self.assertLess(item["closeness"], 0.3)
        self.assertEqual((item["finish"], item["shelf"]), (False, "gene-editing"))
        self.assertIn(TOPIC, item["topic"])
        self.assertTrue(item["title"] and item["extract"])
        self.assertRegex(got["digest"], r"^[0-9a-f]{32}$")
        self.assertEqual(got["below"], 0.45)

    def test_the_listing_writes_nothing(self):
        book, _, row = self.kept()
        before = (self.events(book), self.store.read_book(book), self.row(row))
        self.listing([book])
        self.assertEqual((self.events(book), self.store.read_book(book), self.row(row)), before)

    def test_a_named_book_at_or_over_the_bound_is_skipped_and_never_listed(self):
        book, _, _ = self.kept(text=ON)
        got = self.listing([book])
        self.assertEqual(got["ready"], [])
        self.assertIn("not under", self.why(got, book)[0])

    def test_a_book_that_is_not_named_is_never_listed(self):
        named, _, _ = self.kept()
        other, _, _ = self.kept()
        self.assertEqual([i["book"] for i in self.listing([named])["ready"]], [named])
        self.assertNotIn(other, [s["book"] for s in self.listing([named])["skipped"]])

    def test_each_book_that_cannot_be_put_away_is_skipped_with_a_reason(self):
        seed, _, _ = self.kept(topic="A seed topic")
        no_topic, _, _ = self.kept(topic=None)
        unshelved, _, _ = self.kept(shelved=False)                         # kept, but the card and move steps have not finished with it: no terminal event yet
        weeded, _, _ = self.crawl_book(OFF, topic=TOPIC)
        crawlbooks.weed(self.store, weeded, "the converted text is too short", None, "convert")
        not_crawl = self.store.create_book(title="Mine", kind="preprint")
        got = self.listing([seed, no_topic, unshelved, weeded, not_crawl, "01AAAAAAAAAAAAAAAAAAAAAAAA"])
        self.assertEqual(got["ready"], [])
        for book in (seed, no_topic, unshelved, weeded, not_crawl, "01AAAAAAAAAAAAAAAAAAAAAAAA"):
            self.assertTrue(self.why(got, book), book)
        self.assertIn("agent topic", self.why(got, seed)[0])
        self.assertIn("shelved", self.why(got, unshelved)[0])
        self.assertIn("active", self.why(got, weeded)[0])

    def test_a_book_on_the_holding_shelf_is_skipped_with_its_own_reason(self):
        book, _, _ = self.kept(shelved=False)
        self.store.set_shelf(book, "holding")
        self.assertIn("holding", self.why(self.listing([book]), book)[0])

    def test_a_shelved_book_whose_shelf_is_holding_is_skipped_too(self):
        book, _, _ = self.kept()
        self.store.set_shelf(book, "holding")
        got = self.listing([book])
        self.assertEqual(got["ready"], [])
        self.assertIn("holding", self.why(got, book)[0])

    def test_a_book_with_a_rejection_in_force_or_no_kept_verdict_is_skipped(self):
        book, _, _ = self.crawl_book(OFF, topic=TOPIC)
        self.store.append_event(book, "reshelved", via="crawl")
        self.assertIn("kept", self.listing([book])["skipped"][0]["why"])
        rejected, _, _ = self.kept()
        self.store.append_event(rejected, "crawl_rejected", reason="x", score=None, stage="judge")
        self.assertTrue(self.why(self.listing([rejected]), rejected))

    def test_a_book_that_is_withdrawn_already_is_skipped_and_one_with_the_event_still_active_is_to_finish(self):
        done, _, _ = self.kept()
        self.store.append_event(done, "crawl_withdrawn", closeness=0.1, below=0.45, reason="x")
        self.store.set_state(done, "removed")
        half, _, _ = self.kept()
        self.store.append_event(half, "crawl_withdrawn", closeness=0.1, below=0.45, reason="x")
        got = self.listing([done, half])
        self.assertEqual([(i["book"], i["finish"]) for i in got["ready"]], [(half, True)])
        self.assertIn("withdrawn", self.why(got, done)[0])

    def test_a_book_whose_files_are_gone_is_skipped_with_a_reason_and_the_others_are_listed(self):
        gone, _, _ = self.kept()
        fine, _, _ = self.kept()

        def reader(store, book, version):
            if book == gone:
                raise KbError("the converted text is not there")
            return self.texts[book]

        with mock.patch.object(crawljudge, "converted_text", side_effect=reader):
            got = self.listing([gone, fine])
        self.assertEqual([i["book"] for i in got["ready"]], [fine])
        self.assertTrue(self.why(got, gone))

    def test_a_failed_embedding_is_refused_and_writes_nothing(self):
        book, _, _ = self.kept()
        before = self.events(book)
        with self.assertRaises(KbError):
            self.listing([book], embed=FakeEmbed(fail=KbError("down")))
        self.assertEqual(self.events(book), before)

    def test_the_digest_names_the_books_and_the_bound_and_not_the_figures(self):
        a, _, _ = self.kept()
        b, _, _ = self.kept()
        first = self.listing([a])["digest"]
        self.assertEqual(first, self.listing([a])["digest"])
        self.assertNotEqual(first, self.listing([a], below=0.4)["digest"])
        self.assertNotEqual(first, self.listing([a, b])["digest"])
        self.assertEqual(self.listing([a, b])["digest"], self.listing([b, a])["digest"])


class Command(Case):
    """`crawlwithdraw.command`: what `python3 -m kb withdraw-kept` runs."""

    def run_it(self, books, below=0.45, keeper=None, why=None):
        with mock.patch.object(topickeep, "load", return_value=(keeper, why)):
            return crawlwithdraw.command(self.store, self.cfg, NOW, below, books, embed=FakeEmbed())

    def test_it_lists_the_named_books(self):
        book, _, _ = self.kept()
        self.assertEqual([i["book"] for i in self.run_it([book], keeper=self.keeper())["ready"]], [book])

    def test_the_bound_and_the_books_are_asked_for_in_their_form(self):
        book, _, _ = self.kept()
        for bad in (None, True, "0.4", 1.5, -0.1, float("nan")):
            with self.assertRaises(KbError, msg=repr(bad)):
                self.run_it([book], below=bad, keeper=self.keeper())
        for bad in ([], None, ["not an id"], [book] * 2 + ["x"], [book[:-1] + "!"], [book[:-1] + "I"], ["8" + book[1:]], list(map(str, range(51)))):
            with self.assertRaises(KbError, msg=repr(bad)):
                self.run_it(bad, keeper=self.keeper())

    def test_a_store_of_topics_that_cannot_be_read_is_refused_with_its_sentence(self):
        book, _, _ = self.kept()
        with self.assertRaises(KbError) as why:
            self.run_it([book], keeper=None, why=topickeep.UNREADABLE)
        self.assertIn("could not be read", str(why.exception))


if __name__ == "__main__":
    unittest.main()
