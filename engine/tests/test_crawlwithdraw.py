"""The owner's command that lists kept books of agent topics to put away (`kb/crawlwithdraw.py`, Increment A of the plan `2026-12-10-withdraw-kept-books-of-agent-topics-that-the-owner-names`).

Every test runs on a temporary library with a fake embedding function. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlwithdraw`."""
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawljudge import NOW, TOPIC, TOPIC_MARK, FakeEmbed, RecordCase, document

from kb import KbError, agenttopics, crawlbooks, crawlguard, crawljudge, crawlstate, crawlwithdraw, topickeep

OFF = document("gene-editing", 0.99)                 # a text whose fake embedding is far from the topic (about 0.14)
ON = document("gene-editing", 0.3)                   # a text whose fake embedding is close to the topic (above 0.9)


class Case(RecordCase):
    def crawl_book(self, *args, **kwargs):
        """The shared crawl book, with its queue row holding the book's id, as the fetch step leaves a filed row (`crawlstate`)."""
        book, version, row = super().crawl_book(*args, **kwargs)
        self.conn.execute("UPDATE candidates SET book_id = ? WHERE id = ?", (book, row))
        return book, version, row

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


class Apply(Case):
    def apply(self, books, digest=None, below=0.45, embed=None):
        digest = digest or self.listing(books, below)["digest"]
        return crawlwithdraw.apply(self.store, self.cfg, self.keeper(below), list(books), digest, NOW, embed or FakeEmbed())

    def test_the_listed_books_get_the_event_a_rejected_row_and_the_state_removed(self):
        book, _, row = self.kept()
        done = self.apply([book])
        self.assertEqual(done["withdrawn"], [book])
        (event,) = self.named(book, "crawl_withdrawn")
        self.assertLess(event["closeness"], 0.3)
        self.assertEqual(event["below"], 0.45)
        self.assertTrue(event["reason"].startswith("closeness to its topic 0.") and event["reason"].endswith("withdrawn by the owner"))
        self.assertEqual(self.store.read_book(book)["state"], "removed")
        state = self.row(row)
        self.assertEqual((state["status"], state["reason"]), ("rejected", event["reason"]))
        self.assertEqual([e["event"] for e in self.events(book)][-2:], ["reshelved", "crawl_withdrawn"])

    def test_only_the_listed_books_are_moved_and_a_named_book_over_the_bound_is_left_as_it_was(self):
        off, _, _ = self.kept()
        on, _, on_row = self.kept(text=ON)
        other, _, _ = self.kept()
        done = self.apply([off, on])
        self.assertEqual(done["withdrawn"], [off])
        for book in (on, other):
            self.assertEqual((self.store.read_book(book)["state"], self.named(book, "crawl_withdrawn")), ("active", []))
        self.assertEqual(self.row(on_row)["status"], "kept")

    def test_a_malformed_or_changed_digest_an_empty_list_and_a_held_run_lock_are_refused_with_nothing_written(self):
        book, _, row = self.kept()
        good = self.listing([book])["digest"]
        before = (self.events(book), self.store.read_book(book), self.row(row))
        for bad in (None, "", "xyz", good.upper(), good[:-1], "0" * 32):
            with self.assertRaises(KbError, msg=repr(bad)):
                crawlwithdraw.apply(self.store, self.cfg, self.keeper(), [book], bad, NOW, FakeEmbed())
        on, _, _ = self.kept(text=ON)
        with self.assertRaises(KbError):
            self.apply([on], digest=self.listing([on])["digest"])                    # nothing is listed
        with mock.patch.object(crawlguard, "acquire_run_lock", return_value=None), self.assertRaises(KbError):
            self.apply([book], digest=good)
        self.assertEqual((self.events(book), self.store.read_book(book), self.row(row)), before)

    def test_a_stop_after_the_event_is_finished_by_a_second_run_and_no_crawl_step_acts_on_the_book_in_between(self):
        book, _, row = self.kept()
        with mock.patch.object(crawlstate, "reject_kept", side_effect=KbError("stopped")), self.assertRaises(KbError):
            self.apply([book])
        self.assertEqual((len(self.named(book, "crawl_withdrawn")), self.store.read_book(book)["state"], self.row(row)["status"]), (1, "active", "kept"))
        scan = crawlbooks.scan_crawl_books(self.store)
        self.assertNotIn(book, crawlbooks.crawl_books(self.store, {"a" * 32}, scan))              # the terminal event `reshelved` keeps every crawl step off it
        got = self.listing([book])
        self.assertEqual([(i["book"], i["finish"]) for i in got["ready"]], [(book, True)])
        self.assertEqual(self.apply([book])["withdrawn"], [book])
        self.assertEqual((len(self.named(book, "crawl_withdrawn")), self.store.read_book(book)["state"], self.row(row)["status"]), (1, "removed", "rejected"))

    def test_a_book_whose_queue_row_is_no_longer_kept_is_skipped_with_nothing_written(self):
        book, _, row = self.kept()
        digest = self.listing([book])["digest"]
        self.conn.execute("UPDATE candidates SET status = 'blocked' WHERE id = ?", (row,))
        before = (self.events(book), self.store.read_book(book))
        done = self.apply([book], digest=digest)
        self.assertEqual((done["withdrawn"], [s["book"] for s in done["skipped"]]), ([], [book]))
        self.assertEqual((self.events(book), self.store.read_book(book), self.row(row)["status"]), (before[0], before[1], "blocked"))

    def test_a_book_whose_kept_queue_row_holds_another_book_is_skipped_and_the_row_is_left_as_it_was(self):
        book, _, row = self.kept()
        other, _, _ = self.kept(text=ON)
        digest = self.listing([book])["digest"]
        self.conn.execute("UPDATE candidates SET book_id = ? WHERE id = ?", (other, row))      # the row named by the book's event is now another book's
        before = (self.events(book), self.store.read_book(book), self.row(row))
        done = self.apply([book], digest=digest)
        self.assertEqual((done["withdrawn"], [(s["book"], s["why"]) for s in done["skipped"]]), ([], [(book, crawlwithdraw.NOT_PUT_AWAY)]))
        self.assertEqual((self.events(book), self.store.read_book(book), self.row(row)), before)

    def test_a_book_that_rejudge_rejected_rescued_can_be_put_away_though_its_queue_row_stays_rejected(self):
        book, _, row = self.crawl_book(OFF, topic=TOPIC)
        crawlbooks.weed(self.store, book, "the best shelf is gene-editing at 0.300, under the threshold 0.4", 0.3, "judge")
        self.conn.execute("UPDATE candidates SET status = 'rejected' WHERE id = ?", (row,))
        crawlbooks.record_rejudged(self.store, book, 0.9)                    # what the owner's command writes, then the move, then the card and the shelf
        self.store.set_state(book, "active")
        crawlbooks.record_judged(self.store, book, 0.3, "gene-editing", True, via="topic", closeness=0.9)
        self.store.append_event(book, "reshelved", via="crawl", basis="model-pick", to="gene-editing")
        self.store.set_shelf(book, "gene-editing")
        done = self.apply([book])
        self.assertEqual((done["withdrawn"], self.store.read_book(book)["state"], self.row(row)["status"]), ([book], "removed", "rejected"))
        self.assertEqual(len(self.named(book, "crawl_withdrawn")), 1)

    def test_a_book_to_finish_whose_queue_row_is_neither_kept_nor_rejected_is_skipped(self):
        book, _, row = self.kept()
        with mock.patch.object(crawlstate, "reject_kept", side_effect=KbError("stopped")), self.assertRaises(KbError):
            self.apply([book])
        self.conn.execute("UPDATE candidates SET status = 'blocked' WHERE id = ?", (row,))
        done = self.apply([book])
        self.assertEqual((done["withdrawn"], self.store.read_book(book)["state"]), ([], "active"))

    def test_a_book_to_finish_is_finished_even_when_its_closeness_has_moved_to_the_bound(self):
        book, _, row = self.kept()
        with mock.patch.object(crawlstate, "reject_kept", side_effect=KbError("stopped")), self.assertRaises(KbError):
            self.apply([book])
        done = self.apply([book], below=0.05)                    # the figure is now over the bound given: the book is already half put away
        self.assertEqual((done["withdrawn"], self.store.read_book(book)["state"], self.row(row)["status"]), ([book], "removed", "rejected"))

    def test_the_reason_of_a_book_to_finish_is_the_one_its_event_holds(self):
        book, _, row = self.kept()
        with mock.patch.object(crawlstate, "reject_kept", side_effect=KbError("stopped")), self.assertRaises(KbError):
            self.apply([book])
        (event,) = self.named(book, "crawl_withdrawn")
        self.apply([book])
        self.assertEqual(self.row(row)["reason"], event["reason"])

    def test_a_stop_after_the_queue_row_is_finished_by_a_second_run(self):
        book, _, row = self.kept()
        with mock.patch.object(self.store, "set_state", side_effect=KbError("stopped")), self.assertRaises(KbError):
            self.apply([book])
        self.assertEqual((len(self.named(book, "crawl_withdrawn")), self.store.read_book(book)["state"], self.row(row)["status"]), (1, "active", "rejected"))
        self.assertEqual(self.apply([book])["withdrawn"], [book])
        self.assertEqual((len(self.named(book, "crawl_withdrawn")), self.store.read_book(book)["state"]), (1, "removed"))

    def test_a_withdrawn_book_is_not_listed_again_and_the_crawl_steps_never_met_it(self):
        book, _, _ = self.kept()
        self.apply([book])
        self.assertEqual(self.listing([book])["ready"], [])
        scan = crawlbooks.scan_crawl_books(self.store)
        self.assertNotIn(book, crawlbooks.crawl_books(self.store, {"a" * 32}, scan))


class Command(Case):
    """`crawlwithdraw.command`: what `python3 -m kb withdraw-kept` runs."""

    def run_it(self, books, below=0.45, keeper=None, why=None, digest=None, tty=True):
        with mock.patch.object(topickeep, "load", return_value=(keeper, why)):
            return crawlwithdraw.command(self.store, self.cfg, NOW, below, books, digest, lambda: tty, embed=FakeEmbed())

    def test_with_a_digest_it_moves_the_books_only_in_a_terminal(self):
        book, _, _ = self.kept()
        digest = self.listing([book])["digest"]
        with self.assertRaises(KbError):
            self.run_it([book], keeper=self.keeper(), digest=digest, tty=False)
        self.assertEqual(self.store.read_book(book)["state"], "active")
        self.assertEqual(self.run_it([book], keeper=self.keeper(), digest=digest)["withdrawn"], [book])
        self.assertEqual(self.store.read_book(book)["state"], "removed")

    def test_with_no_digest_it_lists_and_needs_no_terminal(self):
        book, _, _ = self.kept()
        self.run_it([book], keeper=self.keeper(), tty=False)
        self.assertEqual(self.store.read_book(book)["state"], "active")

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
