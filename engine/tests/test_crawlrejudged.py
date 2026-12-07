"""A later `crawl_rejudged` event supersedes the newest `crawl_rejected` of a crawl book (`kb/crawlbooks.py` and the readers of the terminal events; Increment E of the plan
`2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Every test runs on a temporary library. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlrejudged`."""
import datetime
import sqlite3
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawlbooks import Case

from kb import KbError, crawlbooks, crawlreport, crawlsteps

NOW = datetime.datetime(2026, 12, 6, 12, 0, tzinfo=datetime.timezone.utc)


class Live(Case):
    """`crawlbooks.live(events)`: the events as the readers read them, with a `crawl_rejected` left out when a `crawl_rejudged` comes after it."""

    def test_a_rejection_followed_by_a_rejudging_is_left_out(self):
        events = [{"event": "crawl_found"}, {"event": "crawl_rejected", "reason": "r"}, {"event": "crawl_rejudged"}]
        self.assertEqual([e["event"] for e in crawlbooks.live(events)], ["crawl_found", "crawl_rejudged"])

    def test_a_rejection_after_the_rejudging_stands(self):
        events = [{"event": "crawl_rejected"}, {"event": "crawl_rejudged"}, {"event": "crawl_rejected", "reason": "again"}]
        self.assertEqual([e.get("reason") for e in crawlbooks.live(events) if e["event"] == "crawl_rejected"], ["again"])

    def test_a_rejudging_alone_or_with_no_rejection_changes_nothing(self):
        events = [{"event": "crawl_found"}, {"event": "crawl_rejudged"}]
        self.assertEqual(crawlbooks.live(events), events)
        self.assertEqual(crawlbooks.live([]), [])

    def test_an_item_that_is_not_an_event_is_kept_and_does_not_stop_it(self):
        events = ["x", {"event": "crawl_rejected"}, None, {"event": "crawl_rejudged"}]
        self.assertEqual(crawlbooks.live(events), ["x", None, {"event": "crawl_rejudged"}])

    def test_other_terminal_events_are_never_superseded(self):
        for name in ("crawl_held", "reshelved", "crawl_unplaced"):
            events = [{"event": name}, {"event": "crawl_rejudged"}]
            self.assertTrue(crawlbooks._has_terminal(events), name)


class Writer(Case):
    def rejected(self):
        ident = self.found()
        crawlbooks.weed(self.store, ident, "the best shelf is x at 0.300, under the threshold 0.4", 0.3, "judge")
        return ident

    def test_a_rejudging_is_written_once_for_a_rejected_book(self):
        ident = self.rejected()
        self.assertTrue(crawlbooks.record_rejudged(self.store, ident, 0.7))
        self.assertFalse(crawlbooks.record_rejudged(self.store, ident, 0.7))
        self.assertEqual(self.names(ident), ["crawl_found", "crawl_rejected", "crawl_rejudged"])
        (event,) = [e for e in self.events(ident) if e["event"] == "crawl_rejudged"]
        self.assertEqual(event["closeness"], 0.7)

    def test_a_book_is_rescued_once_even_if_it_was_rejected_again(self):
        ident = self.rejected()
        self.assertTrue(crawlbooks.record_rejudged(self.store, ident, 0.7))
        crawlbooks.weed(self.store, ident, "under the threshold, again", 0.2, "judge")
        self.assertFalse(crawlbooks.record_rejudged(self.store, ident, 0.7))
        self.assertEqual(self.names(ident).count("crawl_rejudged"), 1)

    def test_a_book_with_no_rejection_or_with_another_terminal_event_is_left_alone(self):
        plain = self.found()
        self.assertFalse(crawlbooks.record_rejudged(self.store, plain, 0.7))
        held = self.found()
        crawlbooks.hold(self.store, held, ["scan_failed"])
        self.assertFalse(crawlbooks.record_rejudged(self.store, held, 0.7))
        self.assertEqual((self.names(plain), self.names(held)), (["crawl_found"], ["crawl_found", "crawl_held"]))

    def test_a_book_the_crawl_did_not_file_and_a_closeness_out_of_range_are_refused(self):
        with self.assertRaises(KbError):
            crawlbooks.record_rejudged(self.store, self.book(), 0.7)
        ident = self.rejected()
        for bad in (None, True, "0.7", 2, float("nan")):
            with self.assertRaises(KbError, msg=repr(bad)):
                crawlbooks.record_rejudged(self.store, ident, bad)
        self.assertEqual(self.names(ident), ["crawl_found", "crawl_rejected"])


class Readers(Writer):
    """Each reader of the terminal events honours the rejudging: the book is work again, and what finished it before no longer does."""

    def rescued(self, digest=None):
        digest = digest or self.approve()
        ident = self.found(digest)
        crawlbooks.weed(self.store, ident, "under the threshold", 0.3, "judge")
        crawlbooks.record_rejudged(self.store, ident, 0.7)
        self.store.set_state(ident, "active")
        return digest, ident

    def test_a_rescued_book_is_unfinished_work_and_a_rejected_one_is_not(self):
        digest, ident = self.rescued()
        other = self.found(digest)
        crawlbooks.weed(self.store, other, "under the threshold", 0.3, "judge")
        self.assertEqual(crawlbooks.crawl_books(self.store, {digest}), [ident])

    def test_finish_weeds_does_not_weed_a_rescued_book_again_but_still_weeds_a_rejected_one(self):
        digest, ident = self.rescued()
        other = self.found(digest)
        crawlbooks.record_rejected(self.store, other, "under the threshold", 0.3, "judge")           # a death after the event, before the state
        self.assertEqual(crawlbooks.finish_weeds(self.store), [other])
        self.assertEqual(self.store.read_book(ident)["state"], "active")

    def test_a_rescued_book_can_be_weeded_again_by_a_new_rejection(self):
        digest, ident = self.rescued()
        self.assertTrue(crawlbooks.weed(self.store, ident, "under the threshold, again", 0.2, "judge"))
        self.assertEqual((self.names(ident).count("crawl_rejected"), self.store.read_book(ident)["state"]), (2, "weeded"))
        self.assertFalse(crawlbooks.weed(self.store, ident, "and again", 0.2, "judge"))

    def test_a_failed_step_of_a_rescued_book_is_a_try_and_not_a_parked_book(self):
        digest, ident = self.rescued()
        self.assertEqual(crawlbooks.fail_step(self.store, self.plan, ident, "card", "the model failed", "run-1"), "retry")

    def test_the_conversion_step_does_not_call_a_rescued_book_final(self):
        digest, ident = self.rescued()
        library = self.store
        self.assertEqual(crawlsteps.convert_and_index(None, library, ident, None, None, None)[0], "skipped")
        other = self.found(digest)
        crawlbooks.weed(self.store, other, "under the threshold", 0.3, "judge")
        self.assertEqual(crawlsteps.convert_and_index(None, library, other, None, None, None)[0], "final")

    def test_the_recovery_of_the_conversion_step_leaves_a_rescued_book_active_and_its_row_alone(self):
        digest, ident = self.rescued()
        conn = mock.MagicMock()
        conn.execute.return_value.fetchone.return_value = ("kept",)
        ctx = mock.MagicMock(conn=conn)
        with mock.patch.object(crawlsteps.crawlstate, "reject_kept") as reject:
            self.assertEqual(crawlsteps._finish_rejections(ctx, self.store), [])
        self.assertEqual(self.store.read_book(ident)["state"], "active")
        reject.assert_not_called()

    def test_the_reason_of_a_rescued_book_is_none(self):
        digest, ident = self.rescued()
        self.assertIsNone(crawlsteps._rejection_reason(self.store, ident))
        other = self.found(digest)
        crawlbooks.weed(self.store, other, "under the threshold", 0.3, "judge")
        self.assertEqual(crawlsteps._rejection_reason(self.store, other), "under the threshold")

    def test_the_report_does_not_list_a_rescued_book_as_judged_out(self):
        digest, ident = self.rescued()
        other = self.rejected()
        facts = crawlreport.book_facts(self.store, [ident, other])
        self.assertEqual([r["book"] for r in facts["rejected"]], [other])
        self.assertEqual(facts["totals"]["rejected"], 1)


if __name__ == "__main__":
    unittest.main()
