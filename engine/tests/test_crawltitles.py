"""The titles of papers the crawl filed with none (`kb/crawltitles.py`, plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`, Increment A): which works are asked
about, what is written and what is marked. Every test uses a temporary queue, a fake library and a fake OpenAlex; none makes a request.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawltitles`."""
import datetime
import json
import os
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import KbError, crawlqueue, crawlstate, crawltitles, srcopenalex

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 12, 28, 12, 0, 0, tzinfo=UTC)
PAPER = {"state": "active", "auto_filed": True, "kind": "paper", "title": ""}


class Library:
    """A fake library: `books` maps a book id to its root, and a book it does not hold cannot be read."""

    def __init__(self, books):
        self.books, self.read = books, []

    def read_book(self, book):
        self.read.append(book)
        if book not in self.books:
            raise KbError("no such book")
        return dict(self.books[book])


class Get:
    """A fake OpenAlex: each request is answered with the titles of the works named in it, out of `titles` (`{number: title}`)."""

    def __init__(self, titles=None, status=200):
        self.titles, self.status, self.urls = titles or {}, status, []

    def __call__(self, url, headers=None, timeout=None):
        self.urls.append(url)
        asked = parse_qs(urlsplit(url).query)["filter"][0].split("openalex:", 1)[1].split("|")
        results = [{"id": f"https://openalex.org/{n}", "display_name": self.titles[n]} for n in asked if n in self.titles]
        return self.status, {}, json.dumps({"results": results}).encode()

    def asked(self):
        return [parse_qs(urlsplit(u).query)["filter"][0].split("openalex:", 1)[1].split("|") for u in self.urls]


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.conn = crawlqueue.connect(os.path.realpath(tmp.name))
        self.addCleanup(self.conn.close)
        self.books = {}
        self.added = 0

    def row(self, number="W1", book=None, status="kept", source="openalex", title=None, root=PAPER):
        self.added += 1
        book = book if book is not None else f"BOOK{self.added}"
        if root is not None and book:
            self.books.setdefault(book, root)
        address = f"https://repo.example.org/{self.added}.pdf"
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, source_id, domain, status, book_id, title, added, updated) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (address, address, source, f"openalex:{number}" if number else None, "example.org", status, book or None, title,
                           f"2026-12-0{min(self.added, 9)}T10:00:00Z", "2026-12-10T10:00:00Z"))
        return self.conn.execute("SELECT max(id) FROM candidates").fetchone()[0]

    def title(self, ident):
        return self.conn.execute("SELECT title FROM candidates WHERE id = ?", (ident,)).fetchone()[0]

    def run_pass(self, get, library=None):
        self.library = library or Library(self.books)
        return crawltitles.run(self.conn, get, NOW, lambda: self.library)


class Asking(Case):
    def test_the_title_of_an_untitled_paper_is_asked_and_written_to_its_row_and_the_work_is_marked(self):
        a = self.row("W1")
        get = Get({"W1": "A found title"})
        said = self.run_pass(get)
        self.assertEqual(get.asked(), [["W1"]])
        self.assertEqual(parse_qs(urlsplit(get.urls[0]).query)["select"], ["id,display_name"])
        self.assertEqual(self.title(a), "A found title")
        self.assertTrue(crawlstate.title_looked_up(self.conn, "W1"))
        self.assertEqual(said, {"asked": 1, "found": 1, "refused": None})

    def test_a_marked_work_is_not_asked_again(self):
        self.row("W1")
        self.run_pass(Get({}))
        get = Get({"W1": "Late"})
        self.assertIsNone(self.run_pass(get))
        self.assertEqual(get.urls, [])

    def test_a_work_with_no_title_in_the_answer_is_marked_and_its_row_left_as_it_is(self):
        a = self.row("W1")
        said = self.run_pass(Get({}))
        self.assertIsNone(self.title(a))
        self.assertTrue(crawlstate.title_looked_up(self.conn, "W1"))
        self.assertEqual(said, {"asked": 1, "found": 0, "refused": None})

    def test_at_most_twenty_works_in_one_request_the_oldest_rows_first(self):
        for n in range(1, 26):
            self.row(f"W{n}")
        get = Get({})
        self.run_pass(get)
        self.assertEqual(get.asked(), [[f"W{n}" for n in range(1, 21)]])
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W21"))
        get = Get({})
        self.run_pass(get)
        self.assertEqual(get.asked(), [[f"W{n}" for n in range(21, 26)]])

    def test_two_rows_of_one_work_are_asked_once_and_both_written(self):
        a, b = self.row("W1"), self.row("W1")
        get = Get({"W1": "T"})
        self.run_pass(get)
        self.assertEqual(get.asked(), [["W1"]])
        self.assertEqual((self.title(a), self.title(b)), ("T", "T"))


class NotAsked(Case):
    def test_a_book_that_has_a_title_or_is_not_a_crawled_active_paper_is_neither_asked_about_nor_marked(self):
        rows = {"titled": self.row("W1", root={**PAPER, "title": "Has one"}),
                "page": self.row("W2", root={**PAPER, "kind": "web page"}),
                "owner": self.row("W3", root={**PAPER, "auto_filed": False}),
                "weeded": self.row("W4", root={**PAPER, "state": "weeded"})}
        get = Get({"W1": "x", "W2": "x", "W3": "x", "W4": "x"})
        self.assertIsNone(self.run_pass(get))
        self.assertEqual(get.urls, [])
        for name, ident in rows.items():
            with self.subTest(name):
                self.assertIsNone(self.title(ident))
        for n in ("W1", "W2", "W3", "W4"):
            self.assertFalse(crawlstate.title_looked_up(self.conn, n))

    def test_a_work_whose_first_book_has_a_title_is_still_asked_for_its_untitled_one(self):
        self.row("W1", root={**PAPER, "title": "Has one"})
        b = self.row("W1")
        get = Get({"W1": "Found"})
        self.run_pass(get)
        self.assertEqual(get.asked(), [["W1"]])
        self.assertEqual(self.title(b), "Found")

    def test_a_work_with_a_book_that_cannot_be_read_is_left_whole_for_another_run(self):
        a = self.row("W1")
        self.row("W1", book="GONE", root=None)
        get = Get({"W1": "x"})
        self.assertIsNone(self.run_pass(get))
        self.assertEqual(get.urls, [])
        self.assertIsNone(self.title(a))
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W1"))

    def test_a_book_that_cannot_be_read_is_left_out_and_not_marked(self):
        self.row("W1", book="GONE", root=None)
        get = Get({"W1": "x"})
        self.assertIsNone(self.run_pass(get))
        self.assertEqual(get.urls, [])
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W1"))

    def test_rows_that_are_not_kept_openalex_rows_with_a_work_a_book_and_no_title_are_not_looked_at(self):
        self.row("W1", status="queued")
        self.row("W2", source="arxiv")
        self.row(None)
        self.row("W4", book="")
        self.row("W5", title="Its own")
        self.row("bad")
        get = Get({})
        self.assertIsNone(self.run_pass(get))
        self.assertEqual(get.urls, [])
        self.assertEqual(self.library.read, [])

    def test_with_openalex_off_for_the_day_nothing_is_read_or_asked(self):
        self.row("W1")
        crawlstate.note_source_off(self.conn, "2026-12-28", crawltitles.SOURCE_OFF)
        get = Get({"W1": "x"})
        self.assertIsNone(self.run_pass(get))
        self.assertEqual(get.urls, [])
        self.assertEqual(self.library.read, [])

    def test_a_library_that_cannot_be_opened_asks_nothing(self):
        self.row("W1")

        def broken():
            raise KbError("no library")
        get = Get({"W1": "x"})
        self.assertIsNone(crawltitles.run(self.conn, get, NOW, broken))
        self.assertEqual(get.urls, [])
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W1"))

    def test_a_queue_with_no_such_row_opens_no_library(self):
        def never():
            raise AssertionError("the library was opened")
        self.assertIsNone(crawltitles.run(self.conn, Get({}), NOW, never))


class Refused(Case):
    def test_a_refusal_writes_and_marks_nothing_and_turns_openalex_off_for_the_day(self):
        a = self.row("W1")
        said = self.run_pass(Get({"W1": "x"}, status=503))
        self.assertIsNone(self.title(a))
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W1"))
        self.assertTrue(crawlstate.source_off(self.conn, "2026-12-28", crawltitles.SOURCE_OFF))
        self.assertEqual(said["asked"], 1)
        self.assertEqual(said["found"], 0)
        self.assertTrue(said["refused"])

    def test_a_refusal_marks_no_work_not_even_one_that_needed_no_title(self):
        self.row("W1", root={**PAPER, "title": "Has one"})
        self.row("W2")
        self.run_pass(Get({}, status=503))
        self.assertEqual(self.conn.execute("SELECT count(*) FROM counters WHERE key LIKE 'title:%'").fetchone()[0], 0)

    def test_a_network_failure_does_not_turn_openalex_off_for_the_day(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D, step 2a
        self.row("W1")

        def get(url, headers=None, timeout=None):
            raise srcopenalex.NetworkFailed("the request was refused or failed")
        said = self.run_pass(get)
        self.assertTrue(said["refused"])
        self.assertFalse(crawlstate.source_off(self.conn, "2026-12-28", crawltitles.SOURCE_OFF))
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W1"))

    def test_a_refusal_that_shows_budget_left_does_not_turn_openalex_off(self):
        self.row("W1")

        def get(url, headers=None, timeout=None):
            return 429, {"x-ratelimit-remaining": "50"}, b""
        said = self.run_pass(get)
        self.assertTrue(said["refused"])
        self.assertFalse(crawlstate.source_off(self.conn, "2026-12-28", crawltitles.SOURCE_OFF))
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W1"))


if __name__ == "__main__":
    unittest.main()
