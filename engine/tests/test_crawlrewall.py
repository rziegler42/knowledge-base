"""The owner's command that reopens the bot checks that were rejected as papers (`kb/crawlrewall.py`, plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment D).

Every test runs on a temporary library and queue; the converted text of a book is given by a fake reader. None makes a request.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlrewall`."""
import datetime
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests import test_crawlfetch as fetching

from kb import KbError, crawlbooks, crawlcopies, crawlguard, crawljudge, crawlrewall, crawlstate, crawlwalled, webaddr

DIGEST = fetching.DIGEST
UTC = datetime.timezone.utc
WALL_TEXT = "Making sure you're not a bot! This is a measure against bots. Proof of Work. " * 3
PAPER_TEXT = "A study of combat prediction. " + "We test attrition models on replays of the game and report the results. " * 40
SHELF_REASON = "the best shelf is user-authentication-and-security-systems at 0.420, under the threshold 0.45"


class Case(fetching.StepCase):
    def setUp(self):
        super().setUp()
        self.texts = {}
        patcher = mock.patch.object(crawljudge, "converted_text", side_effect=self.read_text)
        patcher.start()
        self.addCleanup(patcher.stop)

    def read_text(self, store, book, version):
        if self.texts[book] is None:
            raise KbError("no text")
        return "A title", self.texts[book]

    def book(self, text, status="rejected", state="weeded", stage="judge", reason=SHELF_REASON, final="https://repo.example.edu/h/1", asked="https://doi.org/10.1/x", number="W1"):
        """A crawl book with its queue row. Returns `(book, row)`."""
        row = self.add(f"/{self.rows_added + 1}", host="doi.org")
        book = self.store.create_book(title="A paper", kind="preprint", auto_filed=True)
        self.texts[book] = text
        crawlbooks.record_found(self.store, book, candidate=row, source="openalex", found_from=None, topic="logic", run="run-0", plan_digest=DIGEST)
        if final:
            self.store.append_event(book, "filed", address_asked=asked, address_final=final, sha256="0" * 64, retrieved="2026-11-16T05:00:00Z")
        if state == "weeded":
            crawlbooks.weed(self.store, book, reason, 0.42, stage)
        self.conn.execute("UPDATE candidates SET status = ?, reason = ?, book_id = ?, source_id = ?, tries = 1, updated = '2026-12-16T10:00:00Z' WHERE id = ?",
                          (status, SHELF_REASON if status == "rejected" else None, book, f"openalex:{number}" if number else None, row))
        return book, row

    def listing(self):
        return crawlrewall.listing(self.store, self.index)

    def apply(self, digest=None, now=None):
        return crawlrewall.apply(self.store, digest or self.listing()["digest"], now or self.now)

    def full(self, row):
        cur = self.conn.execute("SELECT * FROM candidates WHERE id = ?", (row,))
        return dict(zip([d[0] for d in cur.description], cur.fetchone()))

    def snapshot(self):
        return ([(b, self.store.read_book(b), list(self.store.read_events(b))) for b in sorted(self.store.list_books())], self.conn.execute("SELECT * FROM candidates ORDER BY id").fetchall(),
                self.conn.execute("SELECT * FROM counters").fetchall())


class Listing(Case):
    def test_the_listing_names_the_rejected_walls_and_the_kept_ones_and_writes_nothing(self):
        wall, wall_row = self.book(WALL_TEXT)
        self.book(PAPER_TEXT)
        kept, _ = self.book(WALL_TEXT, status="kept", state="active")
        self.book(PAPER_TEXT, status="kept", state="active")
        before = self.snapshot()
        got = self.listing()
        self.assertEqual([(i["row"], i["book"]) for i in got["reopen"]], [(wall_row, wall)])
        self.assertEqual([i["book"] for i in got["kept_walls"]], [kept])
        self.assertEqual(got["counts"], {"reopen": 1, "kept_walls": 1, "skipped": 0})
        self.assertRegex(got["digest"], r"^[0-9a-f]{32}$")
        self.assertEqual(self.snapshot(), before)

    def test_a_rejected_row_of_any_other_text_is_untouched_and_not_listed(self):
        self.book(PAPER_TEXT)
        self.book("Short.")
        self.assertEqual(self.listing()["reopen"], [])

    def test_a_book_whose_text_cannot_be_read_is_named_and_skipped(self):
        book, _ = self.book(WALL_TEXT)
        self.texts[book] = None
        got = self.listing()
        self.assertEqual((got["reopen"], got["skipped"]), ([], [{"book": book, "why": crawlrewall.UNREADABLE}]))

    def test_a_wall_rejected_at_the_convert_or_the_card_stage_is_reopened_too(self):
        short, _ = self.book(WALL_TEXT, stage="convert", reason="the converted text is shorter than min_chars")
        card, _ = self.book(WALL_TEXT, stage="card", reason="the card has no sentence at all")
        self.assertEqual({i["book"] for i in self.listing()["reopen"]}, {short, card})

    def test_a_book_already_a_bot_check_or_with_a_row_that_is_not_its_own_is_left_alone(self):
        self.book(WALL_TEXT, reason=crawljudge.BOT_CHECK)
        other, row = self.book(WALL_TEXT)
        self.conn.execute("UPDATE candidates SET book_id = 'ANOTHER' WHERE id = ?", (row,))
        self.book(WALL_TEXT, status="failed")
        self.assertEqual(self.listing()["reopen"], [])

    def test_a_rejected_row_whose_book_has_no_rejection_in_force_or_that_was_rejudged_is_left_alone(self):
        book, row = self.book(WALL_TEXT, state="active")                       # a row `rejected` but the book active: no rejection in force
        self.book(WALL_TEXT, status="kept", state="active", reason="x")
        self.assertEqual(self.listing()["reopen"], [])

    def test_a_kept_book_that_was_held_or_rejected_is_not_named(self):
        book, _ = self.book(WALL_TEXT, status="kept", state="weeded", reason="x")
        self.assertEqual(self.listing()["kept_walls"], [])

    def test_the_queue_is_opened_read_only_and_a_missing_one_is_refused_and_not_made(self):
        import os
        import tempfile
        empty = tempfile.mkdtemp(dir=self.dir)
        with self.assertRaises(KbError):
            crawlrewall.listing(self.store, empty)
        self.assertEqual(os.listdir(empty), [])


class Apply(Case):
    def test_with_the_digest_the_rows_become_failed_walls_and_their_books_keep_their_state_and_nothing_is_charged(self):
        book, row = self.book(WALL_TEXT)
        self.book(PAPER_TEXT)
        kept, kept_row = self.book(WALL_TEXT, status="kept", state="active")
        events = list(self.store.read_events(book))
        got = self.apply()
        self.assertEqual(got, {"reopened": [row], "kept_walls": [kept]})
        full = self.full(row)
        self.assertEqual((full["status"], full["reason"], full["book_id"], full["tries"], full["updated"]), ("failed", crawlstate.BOT_CHECK_ROW, book, 1, "2026-11-16T12:00:00Z"))
        self.assertEqual(self.conn.execute("SELECT count(*) FROM counters").fetchone()[0], 0)
        self.assertEqual((self.store.read_book(book)["state"], list(self.store.read_events(book))), ("weeded", events))
        self.assertEqual((self.full(kept_row)["status"], self.store.read_book(kept)["state"]), ("kept", "active"))

    def test_a_second_run_changes_nothing_and_is_refused(self):
        self.book(WALL_TEXT)
        digest = self.listing()["digest"]
        self.apply(digest)
        before = self.snapshot()
        with self.assertRaises(KbError):
            self.apply(digest)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(self.listing()["reopen"], [])

    def test_a_bad_wrong_or_stale_digest_a_held_lock_or_nothing_listed_writes_nothing(self):
        self.book(WALL_TEXT)
        good = self.listing()["digest"]
        before = self.snapshot()
        for bad in (None, "", "xyz", "A" * 32, "0" * 32, good[:-1]):
            with self.subTest(digest=bad), self.assertRaises(KbError):
                crawlrewall.apply(self.store, bad, self.now)
        lock = crawlguard.acquire_run_lock(self.index)
        with lock, self.assertRaises(KbError):
            self.apply(good)
        self.assertEqual(self.snapshot(), before)
        self.book(WALL_TEXT)                              # the list changed since the preview
        with self.assertRaises(KbError):
            self.apply(good)
        self.assertEqual(len(self.listing()["reopen"]), 2)

    def test_the_command_needs_the_owners_terminal_for_the_change_and_not_for_the_listing(self):
        self.book(WALL_TEXT)
        digest = self.listing()["digest"]
        with self.assertRaises(KbError):
            crawlrewall.command(self.store, self.now, digest, lambda: False)
        self.assertEqual(self.listing()["reopen"][0]["row"], crawlrewall.command(self.store, self.now, None, lambda: False)["reopen"][0]["row"])
        self.assertEqual(len(crawlrewall.command(self.store, self.now, digest, lambda: True)["reopened"]), 1)


class Served(Case):
    """A reopened row is looked up like a refused one, and no copy is queued at the site of its book's final address (Increment B, step 4, run on a row this command reopened)."""

    def test_a_reopened_row_behind_a_resolver_is_looked_up_and_no_copy_is_queued_at_the_repository_that_served_the_wall(self):
        for asked in ("https://doi.org/10.1/x", "https://hdl.handle.net/1/2"):
            with self.subTest(asked=asked):
                self.setUp()
                book, row = self.book(WALL_TEXT, asked=asked, final="https://repo.example.edu/h/1")
                self.apply()
                self.assertEqual(crawlcopies._eligible(self.conn, "2026-11-16")["W1"][0]["id"], row)
                site = lambda host: webaddr.site_of(host, frozenset({"edu", "org"}))      # noqa: E731
                got = crawlcopies.run(self.conn, self.plan, self.get({"W1": [{"is_oa": True, "landing_page_url": None, "pdf_url": "https://repo.example.edu/1/paper.pdf", "source": {"type": "repository"}},
                                                                             {"is_oa": True, "landing_page_url": None, "pdf_url": "https://other.example.org/p.pdf", "source": {"type": "repository"}}]}),
                                      self.now, pdfs=True, canon_address=webaddr.canon_address, is_blocked=lambda a: None, site_of=site,
                                      wall_site=lambda r: crawljudge.wall_site(self.store, r["book_id"], frozenset({"edu", "org"})))
                self.assertEqual((got["asked"], got["queued"]), (1, 1))
                copies = [r[0] for r in self.conn.execute("SELECT address FROM candidates WHERE found_from = 'copy:openalex:W1'")]
                self.assertEqual(copies, ["https://other.example.org/p.pdf"])

    def test_a_reopened_row_with_no_copy_is_then_listed_by_the_list_of_walls(self):
        self.book(WALL_TEXT)
        self.apply()
        crawlstate.mark_copy(self.conn, "W1")
        report = crawlwalled.read(self.conn, self.store, None, frozenset({"edu", "org"}))
        self.assertEqual((report["counts"]["listed"], report["sites"][0]["site"], report["sites"][0]["first_day"] is not None), (1, "example.edu", True))

    @staticmethod
    def get(works):
        import json
        from urllib.parse import unquote, urlsplit

        def get(url, headers=None, timeout=None):
            asked = unquote(urlsplit(url).query).split("openalex:", 1)[1].split("&")[0].split("|")
            results = [{"id": f"https://openalex.org/{n}", "locations": works[n]} for n in asked if n in works]
            return 200, {}, json.dumps({"results": results}).encode()
        return get


if __name__ == "__main__":
    unittest.main()
