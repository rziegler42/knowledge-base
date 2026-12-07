"""The owner's command that judges the weeded books of agent topics again (`kb/crawlrejudge.py`, Increment E of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Every test runs on a temporary library with a fake embedding function. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlrejudge`."""
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawljudge import NOW, TOPIC, TOPIC_MARK, FakeEmbed, RecordCase, document, plan

from kb import KbError, agenttopics, crawlbooks, crawlguard, crawljudge, crawlrejudge, topickeep


class Case(RecordCase):
    def keeper(self, cut=0.8):
        return topickeep.Keeper(cut, {agenttopics.key_of(TOPIC): (TOPIC + TOPIC_MARK, ["How is a hand scored?" + TOPIC_MARK])})

    def weeded(self, topic=TOPIC, slug="gene-editing", score=0.3, text=None):
        """A crawl book that the judge weeded for shelf fit, as the engine has always done."""
        book, version, row = self.crawl_book(document(slug, score) if text is None else text, topic=topic)
        got, _ = self.judge_book(book, version, p=plan())
        self.assertEqual((got["outcome"], self.store.read_book(book)["state"]), ("rejected", "weeded"))
        return book, version, row

    def listing(self, cut=0.8, embed=None):
        return crawlrejudge.listing(self.store, self.cfg, self.keeper(cut), embed or FakeEmbed())

    def apply(self, digest, cut=0.8, embed=None):
        return crawlrejudge.apply(self.store, self.cfg, self.keeper(cut), digest, embed or FakeEmbed())


class Listing(Case):
    def test_a_weeded_agent_book_close_to_its_topic_is_listed_with_its_closeness_and_a_digest(self):
        book, _, _ = self.weeded()
        got = self.listing()
        self.assertEqual([item["book"] for item in got["ready"]], [book])
        item = got["ready"][0]
        self.assertGreater(item["closeness"], 0.9)
        self.assertEqual((item["shelf"], item["shelf_score"]), ("gene-editing", 0.3))
        self.assertRegex(got["digest"], r"^[0-9a-f]{32}$")

    def test_the_listing_writes_nothing(self):
        book, _, row = self.weeded()
        before = (self.events(book), self.store.read_book(book), self.row(row))
        self.listing()
        self.assertEqual((self.events(book), self.store.read_book(book), self.row(row)), before)

    def test_a_book_under_the_closeness_is_not_listed_and_is_counted(self):
        self.weeded()
        got = self.listing(cut=0.999)
        self.assertEqual((got["ready"], got["below"]), ([], 1))

    def test_a_seed_topic_and_a_book_with_no_topic_are_never_listed(self):
        for topic in ("A seed topic", None, ""):
            self.weeded(topic=topic)
        self.assertEqual(self.listing(cut=0.0)["ready"], [])

    def test_a_book_weeded_for_another_reason_is_never_listed(self):
        book, _, _ = self.crawl_book(document("gene-editing", 0.3), topic=TOPIC)
        crawlbooks.weed(self.store, book, "the converted text is too short", None, "convert")
        other, _, _ = self.crawl_book(document("gene-editing", 0.3), topic=TOPIC)
        crawlbooks.weed(self.store, other, "the best shelf is x at 0.300, under the threshold 0.4", 0.3, "card")
        third, _, _ = self.crawl_book(document("gene-editing", 0.3), topic=TOPIC)
        crawlbooks.weed(self.store, third, "not the words the judge writes", 0.3, "judge")
        self.assertEqual(self.listing(cut=0.0)["ready"], [])

    def test_a_book_with_another_terminal_event_or_a_verdict_or_a_rejudging_already_is_not_listed(self):
        book, _, _ = self.weeded()
        self.assertEqual(len(self.listing()["ready"]), 1)
        self.store.append_event(book, "crawl_unplaced", reason="none")
        self.assertEqual(self.listing()["ready"], [])
        other, _, _ = self.weeded()
        crawlbooks.record_judged(self.store, other, 0.3, "gene-editing", False)
        self.assertEqual(self.listing()["ready"], [])
        third, _, _ = self.weeded()
        crawlbooks.record_rejudged(self.store, third, 0.9)
        self.store.set_state(third, "weeded")
        self.assertEqual(self.listing()["ready"], [])

    def test_a_book_that_was_kept_by_its_topic_once_and_weeded_after_is_not_listed(self):
        book, _, _ = self.weeded()
        self.store.append_event(book, "crawl_held_by_topic", reason="close to its topic, 0.900")           # what a stop between the shelf and the verdict leaves, before the cut-off was raised
        self.assertEqual(self.listing()["ready"], [])

    def test_a_book_whose_files_are_gone_is_skipped_with_a_reason_and_the_others_are_listed(self):
        gone, _, _ = self.weeded()
        kept, _, _ = self.weeded()
        def reader(store, book, version):
            if book == gone:
                raise KbError("the converted text is not there")
            return self.texts[book]

        with mock.patch.object(crawljudge, "converted_text", side_effect=reader):
            got = self.listing()
        self.assertEqual([i["book"] for i in got["ready"]], [kept])
        self.assertEqual([s["book"] for s in got["skipped"]], [gone])
        self.assertTrue(got["skipped"][0]["why"])

    def test_the_digest_names_the_books_and_the_closeness_and_not_the_figures(self):
        self.weeded()
        first, second = self.listing(), self.listing()
        self.assertEqual(first["digest"], second["digest"])
        self.assertNotEqual(first["digest"], self.listing(cut=0.7)["digest"])
        self.weeded()
        self.assertNotEqual(first["digest"], self.listing()["digest"])

    def test_the_listing_is_cut_at_the_most_books_and_says_so(self):
        for _ in range(3):
            self.weeded()
        with mock.patch.object(crawlrejudge, "MAX_BOOKS", 2):
            got = self.listing()
        self.assertEqual(len(got["ready"]), 2)
        self.assertTrue(any("2" in note for note in got["notes"]))

    def test_a_closeness_that_is_not_a_number_from_0_to_1_is_refused_by_the_keeper(self):
        for bad in (None, True, "0.5", 2, -0.1, float("nan")):
            with self.assertRaises(KbError, msg=repr(bad)):
                topickeep.Keeper(bad, {})


class Apply(Case):
    def test_the_listed_books_are_put_on_holding_with_the_events_the_readers_need(self):
        book, _, row = self.weeded()
        digest = self.listing()["digest"]
        done = self.apply(digest)
        self.assertEqual(done["moved"], [book])
        read = self.store.read_book(book)
        self.assertEqual((read["state"], read["shelf"]), ("active", "holding"))
        self.assertEqual([e["event"] for e in self.events(book)], ["crawl_found", "crawl_rejected", "crawl_rejudged", "crawl_held_by_topic", "crawl_judged"])
        (judged,) = self.named(book, "crawl_judged")
        self.assertEqual((judged["ok"], judged["via"], judged["shelf"]), (True, "topic", "gene-editing"))
        self.assertAlmostEqual(judged["closeness"], self.named(book, "crawl_rejudged")[0]["closeness"], places=9)
        self.assertEqual(self.row(row)["status"], "rejected")                    # the queue row is left as it was: nothing reads it for a filed book
        self.assertFalse(crawlbooks._has_terminal(self.events(book)))

    def test_a_rescued_book_is_work_for_the_card_step_and_is_not_judged_again(self):
        book, version, _ = self.weeded()
        self.apply(self.listing()["digest"])
        got, embed = self.judge_book(book, version)
        self.assertEqual((got["outcome"], len(embed.calls)), ("already_kept", 0))

    def test_a_digest_that_is_not_the_list_is_refused_and_nothing_is_changed(self):
        book, _, _ = self.weeded()
        before = (self.events(book), self.store.read_book(book))
        for digest in ("0" * 32, "x", "", None, self.listing(cut=0.7)["digest"]):
            with self.assertRaises(KbError, msg=repr(digest)):
                self.apply(digest)
        self.assertEqual((self.events(book), self.store.read_book(book)), before)

    def test_a_list_that_changed_since_the_preview_is_refused(self):
        self.weeded()
        digest = self.listing()["digest"]
        self.weeded()
        with self.assertRaises(KbError):
            self.apply(digest)

    def test_a_second_run_with_the_same_digest_does_nothing_more(self):
        book, _, _ = self.weeded()
        digest = self.listing()["digest"]
        self.apply(digest)
        with self.assertRaises(KbError):
            self.apply(digest)
        self.assertEqual(len(self.named(book, "crawl_rejudged")), 1)

    def test_nothing_is_listed_to_apply_when_the_list_is_empty(self):
        with self.assertRaises(KbError):
            self.apply(self.listing()["digest"])

    def test_a_crawl_that_is_running_blocks_it_and_nothing_is_changed(self):
        book, _, _ = self.weeded()
        digest = self.listing()["digest"]
        with crawlguard.acquire_run_lock(self.index):
            with self.assertRaises(KbError):
                self.apply(digest)
        self.assertEqual(self.store.read_book(book)["state"], "weeded")
        self.assertEqual(self.apply(digest)["moved"], [book])                    # and the lock was let go by the first refusal

    def test_the_run_lock_is_let_go_after_a_run(self):
        self.weeded()
        self.apply(self.listing()["digest"])
        lock = crawlguard.acquire_run_lock(self.index)
        self.assertIsNotNone(lock)
        lock.release()

    def test_a_book_that_changed_between_the_list_and_the_move_is_skipped_with_a_reason(self):
        a, _, _ = self.weeded()
        b, _, _ = self.weeded()
        digest = self.listing()["digest"]
        real = crawlbooks.record_rejudged

        def fussy(store, book, closeness):
            if book == a:
                return False
            return real(store, book, closeness)

        with mock.patch.object(crawlbooks, "record_rejudged", side_effect=fussy):
            done = self.apply(digest)
        self.assertEqual(done["moved"], [b])
        self.assertEqual([s["book"] for s in done["skipped"]], [a])

    def test_a_stop_after_the_event_leaves_a_book_that_the_judge_finishes(self):
        book, version, _ = self.weeded()
        digest = self.listing()["digest"]
        with mock.patch.object(crawlrejudge.crawlholding, "set_on_holding", side_effect=KbError("the shelf cannot be set")):
            with self.assertRaises(KbError):
                self.apply(digest)
        self.assertEqual((self.store.read_book(book)["state"], self.store.read_book(book)["shelf"]), ("active", "default"))
        self.assertEqual(self.listing()["ready"], [])                           # it is active now: the list is of weeded books
        got = crawljudge.judge_book(self.store, self.conn, self.cfg, plan(), book, version, "r2", NOW, embed=FakeEmbed(), keeper=self.keeper())
        self.assertEqual((got["outcome"], got.get("via"), self.store.read_book(book)["shelf"]), ("kept", "topic", "holding"))

    def test_a_stop_before_the_event_is_weeded_again_by_the_recovery_and_listed_again(self):
        book, _, _ = self.weeded()
        digest = self.listing()["digest"]
        with mock.patch.object(crawlbooks, "record_rejudged", side_effect=KbError("the log cannot take a line")):
            with self.assertRaises(KbError):
                self.apply(digest)
        self.assertEqual(self.store.read_book(book)["state"], "active")         # state first, so that a stop leaves a rejection in force
        self.assertEqual(crawlbooks.finish_weeds(self.store), [book])
        self.assertEqual([i["book"] for i in self.listing()["ready"]], [book])


class Command(Case):
    """`crawlrejudge.command`: what `python3 -m kb rejudge-rejected` runs."""

    def run_it(self, closeness=0.8, digest=None, tty=True, keeper=None, why=None):
        with mock.patch.object(topickeep, "load", return_value=(keeper, why) if keeper is not False else (None, why)):
            return crawlrejudge.command(self.store, self.cfg, NOW, closeness, digest, is_tty=lambda: tty, embed=FakeEmbed())

    def test_with_no_digest_it_lists_and_needs_no_terminal(self):
        book, _, _ = self.weeded()
        got = self.run_it(tty=False, keeper=self.keeper())
        self.assertEqual([i["book"] for i in got["ready"]], [book])
        self.assertEqual(self.store.read_book(book)["state"], "weeded")

    def test_with_a_digest_it_moves_the_books_only_in_a_terminal(self):
        book, _, _ = self.weeded()
        digest = self.listing()["digest"]
        with self.assertRaises(KbError):
            self.run_it(digest=digest, tty=False, keeper=self.keeper())
        self.assertEqual(self.store.read_book(book)["state"], "weeded")
        self.assertEqual(self.run_it(digest=digest, keeper=self.keeper())["moved"], [book])

    def test_a_store_of_topics_that_cannot_be_read_or_has_no_keeper_is_refused_with_its_sentence(self):
        self.weeded()
        with self.assertRaises(KbError) as why:
            self.run_it(keeper=False, why=topickeep.UNREADABLE)
        self.assertIn("could not be read", str(why.exception))

    def test_the_closeness_is_asked_for(self):
        for bad in (None, "0.5", True):
            with self.assertRaises(KbError, msg=repr(bad)):
                crawlrejudge.command(self.store, self.cfg, NOW, bad, None, is_tty=lambda: True, embed=FakeEmbed())


if __name__ == "__main__":
    unittest.main()
