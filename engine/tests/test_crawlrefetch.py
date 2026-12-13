"""The owner's command that replaces the crawl's arXiv abstract-page books with the papers (`kb/crawlrefetch.py`, the plan `2026-12-12-replace-arxiv-abstract-page-books-with-the-papers`).

Every test runs on a temporary library and queue with a fake capture for arXiv. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlrefetch`."""
import unittest

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests import test_crawlfetch as fetching

from kb import KbError, crawlbooks, crawlguard, crawlrefetch, crawlwithdraw

DIGEST = fetching.DIGEST


class Case(fetching.StepCase):
    def setUp(self):
        super().setUp()
        self.plan.update(pdf_max_mb=5)
        self.calls = []

    def set_row(self, row, **values):
        for name, value in values.items():
            self.conn.execute(f"UPDATE candidates SET {name} = ? WHERE id = ?", (value, row))

    def finished(self, book, ok=True, shelved=True):
        crawlbooks.record_judged(self.store, book, 0.6, "gene-editing", ok)
        if shelved:
            self.store.append_event(book, "reshelved", via="crawl", basis="model-pick", to="gene-editing")

    def abstract(self, paper="2101.00001", shelved=True, host="arxiv.org", path="/abs/"):
        """A web page book of an abstract page that the crawl kept, with its queue row. Returns `(book, row)`."""
        address = f"http://{host}{path}{paper}"
        book = self.store.create_book(title="Abstract " + paper, kind="web page", authors=[], year=None, identity_keys={"url": address}, auto_filed=True)
        self.ident.reassign("url", address, book)
        row = self.add(f"{path}{paper}", host=host)
        self.set_row(row, status="kept", book_id=book, identity_key="arxiv:" + paper, source_id=f"openalex:W{row}", tries=1)
        crawlbooks.record_found(self.store, book, candidate=row, source="openalex", found_from=None, topic="t", run="run-0", plan_digest=DIGEST)
        self.finished(book, shelved=shelved)
        return book, row

    def paper(self, paper="2101.00001", owner=False, judged=True, ok=True, shelved=True, key=True):
        keys = {"arxiv": paper} if key else {}
        book = self.store.create_book(title="Paper " + paper, kind="preprint", authors=[], year=None, identity_keys=keys, auto_filed=not owner)
        if key:
            self.ident.reassign("arxiv", paper, book)
        if not owner:
            crawlbooks.record_found(self.store, book, candidate=900 + len(self.store.list_books()), source="openalex", found_from=None, topic="t", run="run-0", plan_digest=DIGEST)
            if judged:
                self.finished(book, ok=ok, shelved=shelved)
        return book

    def listing(self):
        return crawlrefetch.listing(self.store, self.conn)

    def apply(self, digest=None):
        return crawlrefetch.apply(self.store, digest or self.listing()["digest"], self.now)

    def why(self, got, book):
        return [s["why"] for s in got["skipped"] if s["book"] == book]

    def state(self, book):
        return self.store.read_book(book)["state"]

    def snapshot(self):
        return ([(b, self.store.read_book(b), list(self.store.read_events(b))) for b in sorted(self.store.list_books())],
                self.conn.execute("SELECT * FROM candidates ORDER BY id").fetchall())


class TwoSteps(Case):
    def test_the_listing_names_both_groups_and_writes_nothing(self):
        lone, _ = self.abstract("2101.00001")
        held, _ = self.abstract("2101.00002")
        paper = self.paper("2101.00002")
        before = self.snapshot()
        got = self.listing()
        self.assertEqual([(i["book"], i["paper"]) for i in got["queue"]], [(lone, "2101.00001")])
        self.assertEqual([(i["book"], i["replaced_by"]) for i in got["put_away"]], [(held, paper)])
        self.assertRegex(got["digest"], r"^[0-9a-f]{32}$")
        self.assertEqual(self.snapshot(), before)

    def test_with_the_digest_a_row_is_queued_again_and_a_held_papers_abstract_is_put_away(self):
        lone, lone_row = self.abstract("2101.00001")
        held, held_row = self.abstract("2101.00002")
        paper = self.paper("2101.00002")
        got = self.apply()
        self.assertEqual((got["queued"], got["put_away"], got["skipped"]), ([lone], [held], []))
        row = self.row(lone_row)
        self.assertEqual((row["status"], row["tries"], row["reason"], row["next_try"], row["book_id"]), ("queued", 0, None, None, None))
        self.assertEqual((self.state(lone), self.state(held), self.state(paper)), ("active", "removed", "active"))
        self.assertEqual(self.row(held_row)["status"], "kept")
        (event,) = [e for e in self.store.read_events(held) if e["event"] == "crawl_replaced"]
        self.assertEqual(event["replaced_by"], paper)
        before = self.snapshot()
        second = self.apply()
        self.assertEqual((second["queued"], second["put_away"]), ([], []))
        self.assertEqual(self.snapshot(), before)

    def test_the_owners_paper_and_a_kept_open_copy_count_as_the_paper(self):
        mine_page, _ = self.abstract("2101.00001")
        mine = self.paper("2101.00001", owner=True)
        copied_page, copied_row = self.abstract("2101.00002")
        copy = self.paper("2101.00002", key=False)
        other = self.add("/copy.pdf", found_from=f"copy:openalex:W{copied_row}")
        self.set_row(other, status="kept", book_id=copy)
        got = self.listing()
        self.assertEqual({(i["book"], i["replaced_by"]) for i in got["put_away"]}, {(mine_page, mine), (copied_page, copy)})


class LeftAlone(Case):
    def test_a_paper_the_scan_holds_is_said_to_be_held(self):
        page, row = self.abstract("2101.00001")
        paper = self.paper("2101.00001", judged=False)
        crawlbooks.hold(self.store, paper, ["scan_failed"])
        self.set_row(row, book_id=paper)
        got = self.listing()
        self.assertEqual((got["queue"], got["put_away"]), ([], []))
        self.assertEqual(self.why(got, page), [crawlrefetch.PAPER_HELD])

    def test_a_paper_not_judged_not_finished_or_judged_out_and_an_unfinished_abstract_are_left_alone(self):
        unfinished, _ = self.abstract("2101.00001", shelved=False)
        unjudged, _ = self.abstract("2101.00002")
        self.paper("2101.00002", judged=False)
        unshelved, _ = self.abstract("2101.00003")
        self.paper("2101.00003", shelved=False)
        judged_out, _ = self.abstract("2101.00004")
        out = self.paper("2101.00004", judged=False)
        crawlbooks.weed(self.store, out, "not close enough", 0.1, "judge")
        got = self.listing()
        self.assertEqual((got["queue"], got["put_away"]), ([], []))
        for book in (unfinished, unjudged, unshelved, judged_out):
            self.assertTrue(self.why(got, book), book)
        self.assertIn("finished", self.why(got, unfinished)[0])

    def test_a_row_that_is_not_the_books_kept_row_of_the_paper_is_left_alone(self):
        books = {}
        for number, status in enumerate(("queued", "failed", "rejected"), 1):
            book, row = self.abstract(f"2101.0000{number}")
            self.set_row(row, status=status, book_id=None)
            books[book] = status
        other, other_row = self.abstract("2101.00004")
        self.set_row(other_row, book_id="01AAAAAAAAAAAAAAAAAAAAAAAA")
        elsewhere, elsewhere_row = self.abstract("2101.00005")
        self.set_row(elsewhere_row, address="https://doi.org/10.48550/arXiv.2101.00005")
        missing, missing_row = self.abstract("2101.00006")
        self.conn.execute("DELETE FROM candidates WHERE id = ?", (missing_row,))
        got = self.listing()
        self.assertEqual((got["queue"], got["put_away"]), ([], []))
        for book in (*books, other, elsewhere, missing):
            self.assertTrue(self.why(got, book), book)

    def test_the_owners_books_and_pages_of_other_sites_are_not_listed(self):
        self.abstract("2101.00001", host="example.org")
        self.abstract("2101.00002", path="/pdf/")
        self.store.create_book(title="Mine", kind="web page", authors=[], year=None, identity_keys={"url": "http://arxiv.org/abs/2101.00003"})
        got = self.listing()
        self.assertEqual((got["queue"], got["put_away"], got["skipped"]), ([], [], []))

    def test_a_rejection_in_force_stops_it_and_an_overturned_one_does_not(self):
        standing, _ = self.abstract("2101.00001")
        self.store.append_event(standing, "crawl_rejected", reason="x", score=None, stage="judge")
        overturned, _ = self.abstract("2101.00002")
        self.store.append_event(overturned, "crawl_rejected", reason="x", score=None, stage="judge")
        self.store.append_event(overturned, "crawl_rejudged", closeness=0.9)
        self.paper("2101.00002")
        got = self.listing()
        self.assertEqual([i["book"] for i in got["put_away"]], [overturned])
        self.assertIn("rejection", self.why(got, standing)[0])
        self.assertEqual(self.apply()["put_away"], [overturned])

    def test_a_book_left_half_done_is_finished_here_and_left_alone_by_withdraw_kept(self):
        page, _ = self.abstract("2101.00001")
        paper = self.paper("2101.00001")
        self.assertTrue(crawlbooks.record_replaced(self.store, page, paper))
        entry = next(e for e in crawlbooks.scan_crawl_books(self.store).entries if e["id"] == page)
        keeper = type("K", (), {"key": lambda self, topic: "k"})()
        self.assertEqual(crawlwithdraw._eligible(entry, keeper), crawlwithdraw.REPLACED_ALREADY)
        self.assertEqual(self.apply()["put_away"], [page])
        self.assertEqual(self.state(page), "removed")
        self.assertEqual([e["event"] for e in self.store.read_events(page)].count("crawl_replaced"), 1)


class Guards(Case):
    def test_without_the_right_digest_a_free_lock_or_a_terminal_nothing_is_written(self):
        self.abstract("2101.00001")
        digest = self.listing()["digest"]
        self.abstract("2101.00002")
        before = self.snapshot()
        for bad in (None, "x", digest):
            with self.subTest(bad), self.assertRaises(KbError):
                crawlrefetch.apply(self.store, bad, self.now)
        lock = crawlguard.acquire_run_lock(self.index)
        with lock, self.assertRaises(KbError):
            self.apply()
        with self.assertRaises(KbError):
            crawlrefetch.command(self.store, self.now, self.listing()["digest"], is_tty=lambda: False)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(len(crawlrefetch.command(self.store, self.now, None, is_tty=lambda: False)["queue"]), 2)


class Fetched(Case):
    def test_a_row_put_back_is_fetched_as_a_paper_beside_the_abstract_and_the_abstract_is_then_put_away(self):
        page, row = self.abstract("2101.00001")
        self.apply()

        def capture(library, ident, arxiv_id, **kw):
            self.calls.append(arxiv_id)
            book = library.create_book(title="A paper", kind="preprint", authors=[], year=None, identity_keys={"arxiv": arxiv_id}, auto_filed=kw["auto_filed"])
            ident.reassign("arxiv", arxiv_id, book)
            return {"status": "filed", "book_id": book, "version_id": "v1"}

        self.run_step(capture_paper=capture, rss_reader=fetching.readable)
        got = self.row(row)
        self.assertEqual((self.calls, got["status"]), (["2101.00001"], "kept"))
        self.assertNotEqual(got["book_id"], page)
        self.assertEqual(self.state(page), "active")
        self.finished(got["book_id"])
        self.assertEqual(self.apply()["put_away"], [page])


if __name__ == "__main__":
    unittest.main()
