"""What the planning of `kb/shelfmake.py` is given: the books on `holding` with their vectors and ages, the topics that have ended, and the vectors of the shelves (Increment F of the plan
`2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Every test runs on a temporary library with a fake embedding function. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_shelfmake_inputs`."""
import datetime
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawljudge import DIM, NOW, TOPIC, FakeEmbed, RecordCase, document

from kb import KbError, agenttopics, crawlbooks, crawljudge, crawlholding, libshelves, shelfmake

UTC = datetime.timezone.utc


class Books(RecordCase):
    def on_holding(self, topic=TOPIC, slug="gene-editing", score=0.3, days=1.0, text=None):
        """A crawl book that the judge kept by its topic, put on `holding` `days` days before `NOW`."""
        book, version, row = self.crawl_book(document(slug, score) if text is None else text, topic=topic)
        stamp = (NOW - datetime.timedelta(days=days)).isoformat(timespec="seconds")
        with mock.patch("kb.store.now", return_value=stamp):
            crawlholding.set_on_holding(self.store, book, "close to its topic, 0.900")
        return book

    def held(self, embed=None):
        return shelfmake.holding_books(self.store, self.cfg, NOW, embed or FakeEmbed())

    def test_a_book_on_holding_is_given_with_its_topic_key_its_age_and_a_unit_vector(self):
        book = self.on_holding(days=12.5)
        rows, skipped, truncated = self.held()
        self.assertEqual((skipped, truncated), ([], False))
        (row,) = rows
        self.assertEqual((row["id"], row["topic"], row["topic_text"]), (book, "cribbagescoring", TOPIC))
        self.assertAlmostEqual(row["waited_days"], 12.5, places=6)
        self.assertAlmostEqual(sum(x * x for x in row["vector"]), 1.0, places=9)
        self.assertEqual(len(row["vector"]), DIM)
        self.assertNotIn("sent", row)

    def test_only_active_crawl_books_on_holding_with_the_event_are_given(self):
        kept = self.on_holding()
        default, _, _ = self.crawl_book(topic=TOPIC)                                       # judged in, never put on holding
        weeded = self.on_holding()
        self.store.set_state(weeded, "weeded")
        moved = self.on_holding()
        self.store.set_shelf(moved, "pid")
        no_event, _, _ = self.crawl_book(topic=TOPIC)
        self.store.set_shelf(no_event, "holding")
        owner = self.store.create_book(title="Mine", kind="web page")
        self.store.set_shelf(owner, "holding")
        rows, _, _ = self.held()
        self.assertEqual([r["id"] for r in rows], [kept])

    def test_a_book_kept_by_a_made_shelf_is_given_with_that_shelf_and_others_with_none(self):
        by_topic = self.on_holding()
        crawlbooks.record_judged(self.store, by_topic, 0.3, "gene-editing", True, via="topic", closeness=0.9)
        by_shelf = self.on_holding()
        crawlbooks.record_judged(self.store, by_shelf, 0.7, "brand-new", True, via="made-shelf")
        no_verdict = self.on_holding()
        rows, _, _ = self.held()
        self.assertEqual({r["id"]: r["judged"] for r in rows}, {by_topic: None, by_shelf: "brand-new", no_verdict: None})

    def test_a_book_with_no_topic_is_given_with_none(self):
        self.on_holding(topic=None)
        (row,), _, _ = self.held()
        self.assertEqual((row["topic"], row["topic_text"]), (None, None))

    def test_the_texts_go_to_the_model_a_few_at_a_time_and_only_once_each(self):
        for _ in range(9):
            self.on_holding()
        embed = FakeEmbed()
        rows, _, _ = self.held(embed)
        self.assertEqual((len(rows), [len(c["texts"]) for c in embed.calls], {c["kind"] for c in embed.calls}), (9, [8, 1], {"document"}))

    def test_the_second_pass_of_a_run_embeds_only_the_books_it_has_not_seen(self):
        # the chain runs the shelf step twice a run: a book unchanged since the first pass is not embedded again
        for _ in range(3):
            self.on_holding()
        known, embed = {}, FakeEmbed()
        first, _, _ = shelfmake.holding_books(self.store, self.cfg, NOW, embed, known=known)
        self.assertEqual(sum(len(c["texts"]) for c in embed.calls), 3)
        again, _, _ = shelfmake.holding_books(self.store, self.cfg, NOW, embed, known=known)
        self.assertEqual(sum(len(c["texts"]) for c in embed.calls), 3)
        self.assertEqual([r["vector"] for r in again], [r["vector"] for r in first])
        self.on_holding()                                                                   # new in the second pass
        third, _, _ = shelfmake.holding_books(self.store, self.cfg, NOW, embed, known=known)
        self.assertEqual((len(third), sum(len(c["texts"]) for c in embed.calls)), (4, 4))

    def test_a_vector_is_reused_only_for_the_same_version_and_embedding_entry(self):
        book = self.on_holding()
        known, embed = {}, FakeEmbed()
        shelfmake.holding_books(self.store, self.cfg, NOW, embed, known=known)
        (key,) = list(known)
        self.assertEqual(key[0], book)
        self.assertIn(self.store.read_book(book)["current_version"], key)
        seeded = {"title": "seeded", "vector": [1.0] + [0.0] * (DIM - 1)}
        stale = {(book, "another-version") + key[2:]: seeded, key[:2] + ("another-entry",) + key[3:]: seeded,
                 key[:3] + ('{"other": "settings"}',): seeded}
        (row,), _, _ = shelfmake.holding_books(self.store, self.cfg, NOW, embed, known=stale)
        self.assertEqual(sum(len(c["texts"]) for c in embed.calls), 2)                    # no stale vector was used
        self.assertNotEqual((row["title"], row["vector"]), (seeded["title"], seeded["vector"]))

    def test_a_book_whose_text_cannot_be_read_is_skipped_with_a_reason_and_the_others_are_given(self):
        gone, kept = self.on_holding(), self.on_holding()

        def reader(store, book, version):
            if book == gone:
                raise KbError("the converted text is not there")
            return self.texts[book]

        with mock.patch.object(crawljudge, "converted_text", side_effect=reader):
            rows, skipped, _ = self.held()
        self.assertEqual(([r["id"] for r in rows], skipped), ([kept], [{"book": gone, "why": shelfmake.UNREADABLE_TEXT}]))

    def test_a_book_whose_time_cannot_be_read_is_skipped_with_a_reason(self):
        book, _, _ = self.crawl_book(topic=TOPIC)
        with mock.patch("kb.store.now", return_value="not a time"):
            crawlholding.set_on_holding(self.store, book, "close to its topic, 0.900")
        rows, skipped, _ = self.held()
        self.assertEqual((rows, skipped), ([], [{"book": book, "why": shelfmake.UNKNOWN_AGE}]))

    def test_a_time_without_a_zone_is_not_read_as_utc(self):
        book, _, _ = self.crawl_book(topic=TOPIC)
        with mock.patch("kb.store.now", return_value="2026-11-16T05:00:00"):
            crawlholding.set_on_holding(self.store, book, "close to its topic, 0.900")
        self.assertEqual(self.held()[1], [{"book": book, "why": shelfmake.UNKNOWN_AGE}])

    def test_a_time_without_a_zone_for_now_is_refused(self):
        self.on_holding()
        with self.assertRaises(KbError):
            shelfmake.holding_books(self.store, self.cfg, NOW.replace(tzinfo=None), FakeEmbed())

    def test_a_model_that_fails_stops_the_pass(self):
        self.on_holding()
        with self.assertRaises(KbError):
            self.held(FakeEmbed(fail=KbError("the server is down")))

    def test_the_most_books_are_cut_and_it_is_said(self):
        for _ in range(3):
            self.on_holding()
        with mock.patch.object(shelfmake, "MAX_BOOKS", 2):
            rows, _, truncated = self.held()
        self.assertEqual((len(rows), truncated), (2, True))

    def test_the_books_are_given_oldest_first_and_the_same_every_time(self):
        first = self.on_holding(days=1)
        second = self.on_holding(days=40)
        self.assertEqual([r["id"] for r in self.held()[0]], [r["id"] for r in self.held()[0]])
        self.assertEqual(sorted(r["id"] for r in self.held()[0]), sorted([first, second]))

    def test_a_book_the_move_step_ended_with_crawl_unplaced_is_still_waiting(self):
        book = self.on_holding()
        self.store.append_event(book, "crawl_unplaced", reason="left on holding")          # what the move step writes for a book on `holding`: it still waits
        self.assertEqual([r["id"] for r in self.held()[0]], [book])


class Ended(unittest.TestCase):
    def row(self, topic, status="live", state="outstanding"):
        return {"topic": topic, "status": status, "state": state}

    def ended(self, rows):
        with mock.patch.object(agenttopics, "listing", return_value=rows) as listing:
            got = shelfmake.ended_topics("/index", NOW)
        self.assertEqual(listing.call_args.kwargs, {"now": NOW, "upgrade": False})
        return got

    def test_a_finish_of_loaded_or_unserved_or_a_life_that_ran_out_is_an_end(self):
        got, why = self.ended([self.row("Loaded", state="loaded"), self.row("Unserved", state="unserved"), self.row("Old", status="expired", state=None), self.row("Live")])
        self.assertEqual((got, why), ({"loaded", "unserved", "old"}, None))

    def test_a_topic_still_outstanding_and_one_removed_with_no_finish_are_not_an_end(self):
        got, _ = self.ended([self.row("Outstanding"), self.row("Removed", status="removed", state=None), self.row("Quiet", status="live", state=None)])
        self.assertEqual(got, set())

    def test_a_removed_topic_that_had_finished_has_a_finish_and_so_an_end(self):
        got, _ = self.ended([self.row("Gone", status="removed", state="loaded")])
        self.assertEqual(got, {"gone"})

    def test_a_topic_added_again_is_judged_by_its_newest_row(self):
        got, _ = self.ended([self.row("Cribbage", state="loaded"), self.row("cribbage ", state="outstanding")])
        self.assertEqual(got, set())
        got, _ = self.ended([self.row("Cribbage", state="outstanding"), self.row("cribbage ", state="loaded")])
        self.assertEqual(got, {"cribbage"})

    def test_a_row_that_is_not_text_is_left_out(self):
        got, _ = self.ended([self.row(None, state="loaded"), self.row("", state="loaded"), {"topic": 7, "state": "loaded"}, "x", self.row("Fine", state="loaded")])
        self.assertEqual(got, {"fine"})

    def test_a_store_that_cannot_be_read_ends_nothing_and_gives_a_fixed_sentence(self):
        for error in (KbError("the store cannot be read (detail)"), OSError("disk"), TypeError("x"), RecursionError("x")):
            with mock.patch.object(agenttopics, "listing", side_effect=error):
                self.assertEqual(shelfmake.ended_topics("/index", NOW), (set(), shelfmake.UNREADABLE_TOPICS))


class Shelves(RecordCase):
    def test_the_vectors_of_the_schema_and_the_file_are_given_as_unit_vectors(self):
        made = {"my-shelf": {"vector": [2.0] + [0.0] * (DIM - 1), "topic": "cribbage"}}
        with mock.patch.object(libshelves, "shelves_or_none", return_value=(made, None)):
            got, topics, why = shelfmake.shelf_vectors(self.store, self.cfg)
        self.assertIsNone(why)
        self.assertEqual(got["my-shelf"], [1.0] + [0.0] * (DIM - 1))
        self.assertEqual(topics, {"my-shelf": "cribbage"})
        self.assertTrue(set(got) > {"my-shelf"})
        self.assertTrue(all(abs(sum(x * x for x in v) - 1.0) < 1e-9 for v in got.values()))

    def test_only_the_home_shelves_of_the_schema_are_given_as_the_judge_scores(self):
        from kb import shelfvectors
        schema = shelfvectors.load(self.store.cfg["index_root"], self.cfg)["schema"]
        with mock.patch.object(libshelves, "shelves_or_none", return_value=({}, None)):
            got, _, _ = shelfmake.shelf_vectors(self.store, self.cfg)
        self.assertTrue(got)
        self.assertEqual(set(got), set(schema.home))
        self.assertTrue(any(s["level"] not in ("topic", "custom") for s in schema.shelves))

    def test_a_file_that_cannot_be_used_is_left_out_with_its_sentence(self):
        with mock.patch.object(libshelves, "shelves_or_none", return_value=({}, libshelves.NOT_USABLE)):
            got, topics, why = shelfmake.shelf_vectors(self.store, self.cfg)
        self.assertEqual((why, topics), (libshelves.NOT_USABLE, {}))
        self.assertNotIn("my-shelf", got)


if __name__ == "__main__":
    unittest.main()
