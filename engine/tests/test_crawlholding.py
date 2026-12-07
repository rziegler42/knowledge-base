"""The `holding` shelf for a book kept by its topic (`kb/crawlholding.py`, Increment A of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Every test runs on a temporary library. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlholding`."""
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawlbooks import Case

from kb import KbError, crawlbooks, crawlholding


class SetOnHolding(Case):
    def test_the_book_is_set_on_holding_with_one_event_and_is_still_work_for_the_card_step(self):
        digest = self.approve()
        ident = self.found(digest)
        self.assertTrue(crawlholding.set_on_holding(self.store, ident, "close to its topic"))
        self.assertEqual(self.store.read_book(ident)["shelf"], "holding")
        self.assertEqual(self.names(ident), ["crawl_found", "crawl_held_by_topic"])
        self.assertEqual(crawlbooks.crawl_books(self.store, {digest}), [ident])

    def test_a_second_call_writes_nothing_more(self):
        ident = self.found()
        self.assertTrue(crawlholding.set_on_holding(self.store, ident, "close to its topic"))
        self.assertFalse(crawlholding.set_on_holding(self.store, ident, "again"))
        self.assertEqual(self.names(ident), ["crawl_found", "crawl_held_by_topic"])
        self.assertEqual(self.store.read_book(ident)["shelf"], "holding")

    def test_a_death_between_the_shelf_and_the_event_is_finished_by_a_second_call(self):
        ident = self.found()
        with mock.patch.object(self.store, "append_event", side_effect=KbError("the log cannot take a line")):
            with self.assertRaises(KbError):
                crawlholding.set_on_holding(self.store, ident, "close to its topic")
        self.assertEqual(self.store.read_book(ident)["shelf"], "holding")
        self.assertEqual(self.names(ident), ["crawl_found"])
        self.assertTrue(crawlholding.set_on_holding(self.store, ident, "close to its topic"))
        self.assertEqual(self.names(ident), ["crawl_found", "crawl_held_by_topic"])

    def test_a_book_the_crawl_did_not_file_is_refused_and_keeps_its_shelf(self):
        for ident in (self.book(auto_filed=False), self.book()):
            with self.assertRaises(KbError):
                crawlholding.set_on_holding(self.store, ident, "close to its topic")
            self.assertEqual(self.store.read_book(ident)["shelf"], "default")
            self.assertEqual(self.events(ident), [])

    def test_a_finished_book_keeps_its_shelf(self):
        ident = self.found()
        crawlbooks.record_unplaced(self.store, ident, "none")
        self.assertFalse(crawlholding.set_on_holding(self.store, ident, "late"))
        self.assertEqual(self.store.read_book(ident)["shelf"], "default")
        self.assertEqual(self.names(ident), ["crawl_found", "crawl_unplaced"])

    def test_a_book_that_is_not_active_keeps_its_shelf(self):
        for state in ("weeded", "removed", "duplicate"):
            ident = self.found()
            self.store.set_state(ident, state)
            self.assertFalse(crawlholding.set_on_holding(self.store, ident, "close to its topic"), state)
            self.assertEqual(self.store.read_book(ident)["shelf"], "default", state)
            self.assertEqual(self.names(ident), ["crawl_found"], state)

    def test_a_reason_that_is_not_text_or_is_empty_is_refused_before_the_shelf_is_set(self):
        ident = self.found()
        for reason in ("", None, 7):
            with self.assertRaises(KbError):
                crawlholding.set_on_holding(self.store, ident, reason)
        self.assertEqual(self.store.read_book(ident)["shelf"], "default")
        self.assertEqual(self.names(ident), ["crawl_found"])

    def test_a_shelf_that_reads_back_differently_is_refused_and_no_event_is_written(self):
        ident = self.found()
        with mock.patch.object(self.store, "set_shelf"):
            with self.assertRaises(KbError):
                crawlholding.set_on_holding(self.store, ident, "close to its topic")
        self.assertEqual(self.names(ident), ["crawl_found"])

    def test_the_module_opens_no_model_and_no_network(self):
        for name in ("models", "socket", "urllib", "subprocess", "webclient", "placement"):
            self.assertNotIn(name, vars(crawlholding), name)


if __name__ == "__main__":
    unittest.main()
