"""The list of works whose page was a bot check and that have no other copy (`kb/crawlwalled.py`, plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment C).
Every test uses a temporary queue and a fake library; none makes a request.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlwalled`."""
import os
import socket
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import KbError, crawlqueue, crawlstate, crawlwalled, webaddr

WALL = crawlstate.BOT_CHECK_ROW
SUFFIXES = frozenset({"com", "org", "edu", "science"})


class Library:
    """A fake library: `books[id] = {"title": ..., "events": [...]}`."""

    def __init__(self):
        self.books = {}

    def add(self, book, final="https://repo.example.edu/h/1", title="A paper", day="2026-12-10", asked="https://doi.org/10.1/x", rejected=True, **extra):
        events = []
        if final is not None:
            events.append({"event": "filed", "at": "2026-12-01T00:00:00Z", "address_asked": asked, "address_final": final})
        if rejected:
            events.append({"event": "crawl_rejected", "at": f"{day}T10:00:00Z", "reason": "the page is a bot check", "stage": "judge"})
        self.books[book] = {"title": title, "events": events + list(extra.get("events", []))}
        return book

    def read_book(self, book):
        if book not in self.books:
            raise KbError("no such book")
        return {"title": self.books[book]["title"]}

    def read_events(self, book):
        if book not in self.books:
            raise KbError("no such book")
        return list(self.books[book]["events"])


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)
        self.conn = crawlqueue.connect(self.dir)
        self.addCleanup(self.conn.close)
        self.lib = Library()
        self.n = 0

    def row(self, status="failed", reason=WALL, source="openalex", number="W1", book=None, topic="logic", address=None, found_from=None, domain="doi.org"):
        self.n += 1
        address = address or f"https://doi.org/10.1/{self.n}"
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, source_id, found_from, topic, weight, depth, domain, status, reason, book_id, tries, added, updated) "
                          "VALUES (?,?,?,?,?,?,5,1,?,?,?,?,1,'2026-12-01T10:00:00Z','2026-12-17T10:00:00Z')",
                          (f"k{self.n}", address, source, f"openalex:{number}" if number else None, found_from, topic, domain, status, reason, book))
        return self.conn.execute("SELECT max(id) FROM candidates").fetchone()[0]

    def wall(self, number="W1", **kw):
        book = kw.pop("book", None) or self.lib.add(f"B{self.n + 1}", **{k: kw.pop(k) for k in ("final", "title", "day") if k in kw})
        return self.row(number=number, book=book, **kw)

    def read(self, spec=None):
        return crawlwalled.read(self.conn, self.lib, spec, SUFFIXES)


class Listing(Case):
    def test_a_work_whose_lookup_queued_a_copy_is_not_listed(self):
        self.wall()
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, source_id, found_from, domain, status, added, updated) VALUES ('c', 'https://pmc.ncbi.nlm.nih.gov/articles/PMC1/', "
                          "'openalex', 'openalex:W1', 'copy:openalex:W1', 'nih.gov', 'queued', '2026-12-17T10:00:00Z', '2026-12-17T10:00:00Z')")
        crawlstate.mark_copy(self.conn, "W1")
        report = self.read()
        self.assertEqual((report["counts"], report["works"]), ({"walls": 1, "listed": 0, "waiting": 0}, []))

    def copy(self, status, reason=None, book=None):
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, source_id, found_from, domain, status, reason, book_id, added, updated) VALUES (?, 'https://pmc.ncbi.nlm.nih.gov/articles/PMC1/', "
                          "'openalex', 'openalex:W1', 'copy:openalex:W1', 'nih.gov', ?, ?, ?, '2026-12-17T10:00:00Z', '2026-12-17T10:00:00Z')", (f"c{status}", status, reason, book))
        crawlstate.mark_copy(self.conn, "W1")

    def test_a_copy_that_is_in_hand_or_on_its_way_hides_the_work_and_one_that_failed_does_not(self):
        for status, reason, listed in (("queued", None, 0), ("fetching", None, 0), ("kept", None, 0), ("rejected", "the best shelf is x at 0.3", 0), ("failed", "failed 3 times: the site refused (HTTP 403)", 1),
                                       ("blocked", "owner", 1)):
            with self.subTest(status=status):
                self.setUp()
                self.wall()
                self.copy(status, reason)
                self.assertEqual(self.read()["counts"]["listed"], listed)

    def test_a_work_whose_copy_was_a_bot_check_too_is_listed_once_and_both_walls_are_counted_for_their_sites(self):
        self.wall()
        self.copy("failed", WALL, book=self.lib.add("COPY", final="https://hal.science/x"))
        report = self.read()
        self.assertEqual((report["counts"], len(report["works"])), ({"walls": 2, "listed": 1, "waiting": 0}, 1))
        self.assertEqual({s["site"] for s in report["sites"]}, {"example.edu", "hal.science"})

    def test_a_work_whose_first_row_was_a_refusal_and_whose_copy_was_a_bot_check_is_listed_by_the_copy(self):
        self.row(reason="failed 3 times: the site refused (HTTP 403)")
        self.copy("failed", WALL, book=self.lib.add("COPY", final="https://hal.science/x"))
        (work,) = self.read()["works"]
        self.assertEqual(work["site"], "hal.science")

    def test_a_work_whose_lookup_found_none_is_listed(self):
        self.wall()
        crawlstate.mark_copy(self.conn, "W1")
        report = self.read()
        self.assertEqual(report["counts"], {"walls": 1, "listed": 1, "waiting": 0})
        (work,) = report["works"]
        self.assertEqual((work["title"], work["topic"], work["site"], work["state"]), ("A paper", "logic", "example.edu", crawlwalled.LOOKED_UP))

    def test_a_work_whose_lookup_is_still_to_be_made_is_counted_as_waiting_and_not_listed(self):
        self.wall()
        report = self.read()
        self.assertEqual((report["counts"], report["works"]), ({"walls": 1, "listed": 0, "waiting": 1}, []))

    def test_a_lookup_put_off_for_the_day_is_still_waiting(self):
        self.wall()
        crawlstate.mark_copy(self.conn, "W1", "2026-12-18")
        self.assertEqual(self.read()["counts"]["waiting"], 1)

    def test_a_row_that_is_not_openalex_is_listed_with_no_lookup_possible(self):
        self.wall(source="web-search", number=None)
        (work,) = self.read()["works"]
        self.assertEqual(work["state"], crawlwalled.NO_LOOKUP)

    def test_a_row_of_another_failure_or_status_is_not_a_wall(self):
        for status, reason in (("failed", "failed 3 times: the site refused (HTTP 403)"), ("failed", "failed 3 times: timed out"), ("rejected", "the best shelf is x at 0.4"), ("rejected", WALL),
                               ("queued", WALL), ("kept", None)):
            with self.subTest(status=status, reason=reason):
                self.row(status=status, reason=reason, book=self.lib.add(f"X{self.n}"))
        self.assertEqual(self.read()["counts"], {"walls": 0, "listed": 0, "waiting": 0})

    def test_the_reason_is_read_with_the_failed_times_prefix_too(self):
        self.wall(reason="failed 3 times: " + WALL)
        self.assertEqual(self.read()["counts"]["walls"], 1)

    def test_a_row_with_no_book_or_an_unreadable_one_is_listed_with_no_title_and_the_site_unknown(self):
        crawlstate.mark_copy(self.conn, "W1")
        crawlstate.mark_copy(self.conn, "W2")
        self.row(number="W1", book=None)
        self.row(number="W2", book="MISSING")
        works = self.read()["works"]
        self.assertEqual([(w["title"], w["site"]) for w in works], [("", "unknown"), ("", "unknown")])

    def test_a_book_with_no_title_gives_an_empty_one(self):
        crawlstate.mark_copy(self.conn, "W1")
        self.wall(title=None)
        self.assertEqual(self.read()["works"][0]["title"], "")


class Sites(Case):
    def test_a_row_of_a_resolver_is_counted_under_the_repository_of_its_final_address(self):
        for n in range(2):
            self.wall(number=f"W{n}", final="https://repo.example.edu/h/1", address="https://doi.org/10.1/a")
        self.wall(number="W9", final="https://hal.science/x/y", address="https://hdl.handle.net/1/2")
        sites = {s["site"]: s["walls"] for s in self.read()["sites"]}
        self.assertEqual(sites, {"example.edu": 2, "hal.science": 1})
        self.assertNotIn("doi.org", sites)
        self.assertNotIn("handle.net", sites)

    def test_a_row_whose_book_has_no_address_is_counted_under_unknown_and_shown_so(self):
        self.wall(final=None)
        report = self.read()
        self.assertEqual([s["site"] for s in report["sites"]], ["unknown"])
        self.assertIn("unknown: 1 walls", crawlwalled.render(report))

    def test_the_first_day_is_the_earliest_of_the_events_of_the_books(self):
        self.wall(number="W1", day="2026-12-12")
        self.wall(number="W2", day="2026-12-09")
        (site,) = self.read()["sites"]
        self.assertEqual((site["walls"], site["first_day"], site["no_day"]), (2, "2026-12-09", 0))

    def test_a_reopened_row_reports_the_day_of_its_books_event_and_not_its_updated(self):
        ident = self.wall(day="2026-12-05")
        self.conn.execute("UPDATE candidates SET updated = '2026-12-18T09:00:00Z' WHERE id = ?", (ident,))
        (site,) = self.read()["sites"]
        self.assertEqual(site["first_day"], "2026-12-05")

    def test_a_row_whose_book_has_no_event_is_counted_and_gives_no_day_and_the_output_says_so(self):
        self.wall(number="W1", day="2026-12-12")
        self.wall(number="W2")
        self.lib.add("NOEVENT", rejected=False)
        self.row(number="W3", book="NOEVENT")
        report = self.read()
        (site,) = report["sites"]
        self.assertEqual((site["walls"], site["first_day"], site["no_day"]), (3, "2026-12-10", 1))
        self.assertIn("1 with no day", crawlwalled.render(report))

    def test_a_site_with_no_day_at_all_says_no_day_known(self):
        self.row(book=self.lib.add("N", rejected=False))
        self.assertIn("example.edu: 1 walls, no day known", crawlwalled.render(self.read()))

    def test_a_bad_event_time_gives_no_day(self):
        book = self.lib.add("B", rejected=False, events=[{"event": "crawl_rejected", "at": "yesterday"}, {"event": "crawl_rejected", "at": 5}])
        self.row(book=book)
        self.assertIsNone(self.read()["sites"][0]["first_day"])

    def test_a_site_is_new_when_the_spec_has_no_entry_and_every_site_is_new_without_a_spec(self):
        self.wall(final="https://repo.example.edu/h/1")
        self.wall(number="W2", final="https://hal.science/x")
        spec = "# Walled sites\n\n### example.edu\n\ntext\n\n## Other\n### `www.hal.science`\n"
        sites = {s["site"]: s["new"] for s in self.read(spec)["sites"]}
        self.assertEqual(sites, {"example.edu": False, "hal.science": False})
        sites = {s["site"]: s["new"] for s in self.read("# Walled sites\n\n### other.example.org\n")["sites"]}
        self.assertEqual(sites, {"example.edu": True, "hal.science": True})
        report = self.read(None)
        self.assertEqual((report["spec"], [s["new"] for s in report["sites"]]), (False, [True, True]))
        self.assertIn("does not exist yet, so every site reads as new", crawlwalled.render(report))

    def test_a_heading_that_is_not_a_site_matches_nothing(self):
        self.assertEqual(crawlwalled.known_sites("###\n### \u0000\n### \n", SUFFIXES), set())
        self.assertNotIn("example.edu", crawlwalled.known_sites("### Notes on example.edu\n", SUFFIXES))
        self.assertIsNone(crawlwalled.known_sites(None))


class Output(Case):
    def test_the_counts_come_first_and_each_work_is_one_line_with_the_five_fields(self):
        self.wall()
        crawlstate.mark_copy(self.conn, "W1")
        lines = crawlwalled.render(self.read("")).splitlines()
        self.assertEqual(lines[0], "bot-check rows: 1; listed (no other copy): 1; waiting for a lookup: 0")
        self.assertEqual(lines[1], "https://doi.org/10.1/1 | A paper | topic: logic | site: example.edu | " + crawlwalled.LOOKED_UP)
        self.assertEqual(lines[2], "sites that served a bot check:")
        self.assertEqual(lines[3], "example.edu: 1 walls, first 2026-12-10, new")

    def test_nothing_but_those_fields_is_printed_no_key_no_path_no_book_id(self):
        self.wall(book="SECRETBOOKID0000000000000", **{})
        crawlstate.mark_copy(self.conn, "W1")
        text = crawlwalled.render(self.read())
        for word in ("SECRETBOOKID", self.dir, "openalex:W1", "k1"):
            self.assertNotIn(word, text)

    def test_a_control_character_and_an_escape_sequence_in_a_title_a_topic_or_an_address_do_not_reach_the_output(self):
        crawlstate.mark_copy(self.conn, "W1")
        book = self.lib.add("E", title="Good\x1b[31m red\x07 title\r\nsecond line‮")
        self.row(book=book, topic="to\x00pic\x1b]0;x\x07\n", address="https://doi.org/10.1/\x1b[2Jx\ny")
        text = crawlwalled.render(self.read())
        for bad in ("\x1b", "\x07", "\x00", "\r", "‮"):
            self.assertNotIn(bad, text)
        self.assertEqual(len(text.splitlines()), 5)                 # counts, one work, the sites title, the note of the missing spec, one site: no line was added by the data
        self.assertIn("Good", text)

    def test_a_long_text_is_cut(self):
        crawlstate.mark_copy(self.conn, "W1")
        self.row(book=self.lib.add("L", title="t" * 5000), topic="p" * 5000)
        work = self.read()["works"][0]
        self.assertLessEqual(len(work["title"]), crawlwalled.SHOWN)
        self.assertLessEqual(len(work["topic"]), crawlwalled.SHOWN)

    def test_with_no_wall_the_output_says_so(self):
        text = crawlwalled.render(self.read())
        self.assertIn("bot-check rows: 0; listed (no other copy): 0; waiting for a lookup: 0", text)
        self.assertIn("no site served a bot check", text)


class Command(Case):
    def test_the_command_reads_the_queue_read_only_makes_no_request_and_changes_no_file(self):
        self.wall()
        crawlstate.mark_copy(self.conn, "W1")
        self.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        os.chmod(self.dir, 0o700)
        path = os.path.join(self.dir, crawlqueue.FILE)
        before = Path(path).read_bytes()
        repo = os.path.join(self.dir, "repo")
        os.makedirs(os.path.join(repo, "docs", "specs"))
        spec = os.path.join(repo, crawlwalled.SPEC)
        with open(spec, "w", encoding="utf-8") as f:
            f.write("### example.edu\n")
        with mock.patch.object(socket, "create_connection", side_effect=AssertionError("a request")), mock.patch.object(socket.socket, "connect", side_effect=AssertionError("a request")):
            text = crawlwalled.command(self.dir, self.lib, repo, SUFFIXES)
        self.assertIn("example.edu: 1 walls, first 2026-12-10\n", text)
        self.assertNotIn(", new", text)
        self.assertEqual(Path(path).read_bytes(), before)
        self.assertEqual(Path(spec).read_text(encoding="utf-8"), "### example.edu\n")

    def test_a_missing_spec_reads_every_site_as_new_and_a_missing_queue_is_refused_and_not_made(self):
        self.wall()
        text = crawlwalled.command(self.dir, self.lib, self.dir, SUFFIXES)
        self.assertIn("does not exist yet", text)
        empty = tempfile.mkdtemp(dir=self.dir)
        with self.assertRaises(KbError):
            crawlwalled.command(empty, self.lib, self.dir)
        self.assertEqual(os.listdir(empty), [])

    def test_a_spec_is_matched_through_the_registrable_domain_of_the_site(self):
        self.assertEqual(crawlwalled.known_sites("### `example.edu` (Anubis, since December)\n", SUFFIXES), {"example.edu"})
        self.assertEqual(crawlwalled.known_sites("### www.repo.example.edu\n", SUFFIXES), {webaddr.site_of("www.repo.example.edu", SUFFIXES)})


if __name__ == "__main__":
    unittest.main()
