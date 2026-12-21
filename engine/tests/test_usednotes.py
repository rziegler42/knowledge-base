"""The store of used notes (`kb/usednotes.py`; `docs/specs/reading.md`, "Used notes"; plan
`2026-12-20-record-which-source-was-used-and-what-it-changed`, increment A). Every store and library here is made in a temporary folder."""

import contextlib
import datetime
import io
import json
import os
import sqlite3
import tempfile
import threading
import unittest
from unittest import mock

from kb import KbError, __main__ as cli, usednotes
from kb import store as library_store

T0 = datetime.datetime(2026, 12, 21, 12, 0, 0, tzinfo=datetime.timezone.utc)
BOOK = "01MAC5GPFTTRK0KBZX3GH8XRFF"
OTHER = "01MAC2W7E87EYAWTQSN23MMJWK"
WEEDED = "01MAC1W5C1PH83795KYCGG8N7E"
DAY = 86400


def at(seconds):
    return T0 + datetime.timedelta(seconds=seconds)


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "index")
        os.makedirs(self.root)
        bulk = os.path.join(self.tmp.name, "bulk")
        self.library = library_store.Store({"bulk_root": bulk, "library_id": "test"}, write=False)
        for book, state in ((BOOK, "active"), (OTHER, "active"), (WEEDED, "weeded")):
            os.makedirs(self.library.book_dir(book))
            with open(self.library.book_file(book), "w") as f:
                json.dump({"book_id": book, "state": state}, f)

    def add(self, book=BOOK, changed="decision", found_by="search", project="sc2bot", now=T0, library=None):
        return usednotes.add(self.root, book=book, changed=changed, found_by=found_by, project=project, now=now,
                             library=self.library if library is None else library)

    def refused(self, words, **kw):
        with self.assertRaises(KbError) as caught:
            self.add(**kw)
        self.assertIn(words, str(caught.exception))
        return str(caught.exception)

    def count(self):
        if not os.path.exists(usednotes.path_of(self.root)):
            return 0
        with contextlib.closing(sqlite3.connect(usednotes.path_of(self.root))) as conn:
            return conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0]

    def report(self, **kw):
        return usednotes.report(self.root, now=kw.pop("now", T0), **kw)


class Adding(Case):
    def test_a_note_holds_only_the_book_the_two_words_the_project_and_the_time(self):
        out = self.add()
        self.assertEqual(out, {"book": BOOK, "changed": "decision", "found_by": "search", "project": "sc2bot",
                               "at": "2026-12-21T12:00:00Z", "stored": True})
        with contextlib.closing(sqlite3.connect(usednotes.path_of(self.root))) as conn:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(notes)")]
        self.assertEqual(cols, ["seq", "book", "changed", "found_by", "project", "key", "day", "at"])

    def test_the_store_is_mode_600(self):
        self.add()
        self.assertEqual(os.stat(usednotes.path_of(self.root)).st_mode & 0o777, 0o600)

    def test_every_word_of_the_lists_is_taken(self):
        for i, changed in enumerate(usednotes.CHANGED):
            for j, found in enumerate(usednotes.FOUND_BY):
                self.assertTrue(self.add(changed=changed, found_by=found, now=at(i * 10 + j))["stored"])

    def test_a_word_outside_the_lists_is_refused_and_stores_nothing(self):
        self.refused("--changed is one of", changed="Decision")
        self.refused("--changed is one of", changed="everything")
        self.refused("--found-by is one of", found_by="google")
        self.assertEqual(self.count(), 0)

    def test_an_unknown_or_inactive_book_is_refused_and_stores_nothing(self):
        self.refused("no such book", book="01MAC5GPFTTRK0KBZX3GH8XRFG")
        self.refused("not active", book=WEEDED)
        self.refused("not a book id", book="../etc/passwd")
        self.refused("not a book id", book=BOOK.lower())
        self.assertEqual(self.count(), 0)

    def test_a_library_that_cannot_be_read_is_refused_and_stores_nothing(self):
        away = library_store.Store({"bulk_root": os.path.join(self.tmp.name, "not-mounted"), "library_id": "test"}, write=False)
        self.refused("the library cannot be read", library=away)
        with mock.patch.object(library_store.Store, "read_book", side_effect=OSError("disk gone")):
            self.refused("the library cannot be read")
        self.assertEqual(self.count(), 0)

    def test_a_project_with_hidden_characters_is_stored_without_them_and_one_with_a_break_is_refused(self):
        self.assertEqual(self.add(project="sc2\u200bbot")["project"], "sc2bot")
        self.refused("line break", project="sc2bot\nrm -rf")
        self.refused("project is empty", project="\u200b")
        self.refused("at most 80", project="p" * 81)

    def test_the_same_note_on_one_day_is_one_note_also_in_another_spelling(self):
        self.add()
        again = self.add(project="SC2Bot", now=at(3600))
        self.assertFalse(again["stored"])
        self.assertEqual(self.count(), 1)
        self.assertTrue(self.add(changed="design", now=at(3601))["stored"])
        self.assertTrue(self.add(now=at(DAY))["stored"])               # the next UTC day
        self.assertEqual(self.count(), 3)


class Limits(Case):
    def test_one_project_is_held_at_its_limit_while_others_still_add(self):
        with mock.patch.object(usednotes, "PER_PROJECT", 3), mock.patch.object(usednotes, "PER_DAY", 5):
            for i, changed in enumerate(("decision", "design", "test")):
                self.add(changed=changed, now=at(i))
            said = self.refused("for one project", changed="nothing", now=at(10))
            self.assertIn("3", said)
            self.assertTrue(self.add(project="cribbage", now=at(11))["stored"])
            self.assertTrue(self.add(project="cribbage", changed="design", now=at(12))["stored"])
            self.refused("over all projects", project="other", now=at(13))
            self.assertEqual(self.count(), 5)
            self.assertTrue(self.add(changed="nothing", now=at(DAY + 1))["stored"])   # 24 hours after the first

    def test_a_repeated_note_succeeds_at_the_limit(self):
        with mock.patch.object(usednotes, "PER_PROJECT", 1):
            self.add()
            self.assertFalse(self.add(now=at(5))["stored"])

    def test_the_numbers_of_the_plan(self):
        self.assertEqual((usednotes.PER_DAY, usednotes.PER_PROJECT, usednotes.KEEP_DAYS), (200, 50, 180))


class Retention(Case):
    def test_a_stored_add_deletes_notes_older_than_180_days_and_a_refused_one_deletes_nothing(self):
        self.add(now=at(-181 * DAY))
        self.add(changed="design", now=at(-179 * DAY))
        self.refused("--changed is one of", changed="x")
        self.refused("not active", book=WEEDED)
        self.assertEqual(self.count(), 2)
        self.add()
        self.assertEqual(self.count(), 2)
        self.assertEqual(self.report()["notes"], 2)

    def test_the_report_leaves_out_notes_older_than_180_days(self):
        self.add(now=at(-181 * DAY))
        self.add(changed="design", now=at(-10 * DAY))
        out = self.report()
        self.assertEqual(out["notes"], 1)
        self.assertEqual(out["from"], "2026-06-24")
        self.assertEqual(out["to"], "2026-12-21")
        self.assertEqual(self.count(), 2)                              # the report reads only

    def test_clear_deletes_the_notes_before_a_day(self):
        self.add(now=at(-3 * DAY))
        self.add(changed="design", now=at(-1 * DAY))
        self.add(changed="test")
        self.assertEqual(usednotes.clear(self.root, before="2026-12-20"), {"cleared": 1, "before": "2026-12-20"})
        self.assertEqual(self.report()["notes"], 2)
        self.assertEqual(usednotes.clear(self.root, before="2026-12-22")["cleared"], 2)
        with self.assertRaises(KbError):
            usednotes.clear(self.root, before="21 December")

    def test_clear_with_no_store_makes_none(self):
        self.assertEqual(usednotes.clear(self.root, before="2026-12-20")["cleared"], 0)
        self.assertFalse(os.path.lexists(usednotes.path_of(self.root)))


class Reporting(Case):
    def test_the_counts_match_the_notes_by_project_by_change_and_by_how_found(self):
        self.add()
        self.add(book=OTHER, changed="nothing", found_by="theme-walk", now=at(1))
        self.add(changed="design", found_by="search", project="Cribbage", now=at(2))
        self.add(book=OTHER, changed="nothing", found_by="known", project="cribbage", now=at(3))
        out = self.report(now=at(10))
        self.assertEqual(out["notes"], 4)
        self.assertEqual(out["books"], 2)
        self.assertEqual(out["changed"], {"decision": 1, "design": 1, "test": 0, "nothing": 2})
        self.assertEqual(out["found_by"], {"search": 2, "problem-search": 0, "theme-walk": 1, "asked-for": 0, "known": 1})
        projects = {p["project"]: p for p in out["projects"]}
        self.assertEqual(set(projects), {"sc2bot", "cribbage"})        # one entry for two spellings, in the latest one
        self.assertEqual(projects["cribbage"]["notes"], 2)
        self.assertEqual(projects["cribbage"]["changed"]["nothing"], 1)
        self.assertEqual(projects["sc2bot"]["books"], 2)
        self.assertIn("claims", out["note"])

    def test_one_project_and_a_start_day(self):
        self.add(now=at(-2 * DAY))
        self.add(changed="design")
        self.add(project="cribbage")
        self.assertEqual(self.report(project="SC2BOT")["notes"], 2)
        self.assertEqual(self.report(project="sc2bot", since="2026-12-21")["notes"], 1)
        self.assertEqual(self.report(since="2026-12-21")["from"], "2026-12-21")
        with self.assertRaises(KbError):
            self.report(since="yesterday")
        with self.assertRaises(KbError):
            self.report(project="\u200b")

    def test_a_report_with_no_store_makes_none(self):
        out = self.report()
        self.assertEqual((out["notes"], out["books"], out["projects"]), (0, 0, []))
        self.assertFalse(os.path.lexists(usednotes.path_of(self.root)))


class TheStore(Case):
    def test_a_link_is_not_followed(self):
        target = os.path.join(self.tmp.name, "elsewhere.sqlite")
        open(target, "w").close()
        os.symlink(target, usednotes.path_of(self.root))
        self.refused("a link")
        with self.assertRaises(KbError):
            self.report()

    def test_a_store_others_can_write_is_not_used(self):
        self.add()
        os.chmod(usednotes.path_of(self.root), 0o622)
        self.refused("someone other than its owner", changed="design")
        with self.assertRaises(KbError):
            self.report()

    def test_a_row_this_engine_would_not_write_stops_the_store(self):
        self.add()
        for column, value in (("changed", "everything"), ("book", "../x"), ("project", "a\nb"), ("key", "other"), ("day", "2026-01-01"),
                              ("found_by", "web")):
            with self.subTest(column=column):
                with contextlib.closing(sqlite3.connect(usednotes.path_of(self.root))) as conn:
                    old = conn.execute(f"SELECT {column} FROM notes").fetchone()[0]
                    conn.execute(f"UPDATE notes SET {column} = ?", (value,))
                    conn.commit()
                with self.assertRaises(KbError) as caught:
                    self.report()
                self.assertIn("not one this engine writes", str(caught.exception))
                self.refused("not one this engine writes", changed="design")
                with contextlib.closing(sqlite3.connect(usednotes.path_of(self.root))) as conn:
                    conn.execute(f"UPDATE notes SET {column} = ?", (old,))
                    conn.commit()

    def test_a_store_of_another_shape_is_not_used(self):
        with contextlib.closing(sqlite3.connect(usednotes.path_of(self.root))) as conn:
            conn.execute("CREATE TABLE other (x)")
            conn.commit()
        os.chmod(usednotes.path_of(self.root), 0o600)
        self.refused("not one this engine writes")

    def test_two_adds_at_once_cannot_both_take_the_last_place(self):
        with mock.patch.object(usednotes, "PER_PROJECT", 1):
            self.add(changed="design", now=at(-5))       # the store exists, so both threads open the same file
            with mock.patch.object(usednotes, "PER_PROJECT", 2):
                results, refusals, start = [], [], threading.Barrier(2)

                def one(changed):
                    start.wait()
                    try:
                        results.append(self.add(changed=changed)["stored"])
                    except KbError as e:
                        results.append("for one project" in str(e) and False)
                        refusals.append(str(e))

                threads = [threading.Thread(target=one, args=(c,)) for c in ("test", "nothing")]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()
                self.assertEqual(sorted(results), [False, True])
                self.assertEqual(len(refusals), 1)
                self.assertIn("for one project", refusals[0])     # refused by the limit, not by a lock or another failure
                self.assertEqual(self.count(), 2)


class Command(Case):
    def run_cli(self, *argv):
        out = io.StringIO()
        with mock.patch.object(cli.config, "load", return_value={"index_root": self.root, "bulk_root": self.library.bulk, "library_id": "test"}), \
                contextlib.redirect_stdout(out):
            code = cli.main(list(argv))
        return code, json.loads(out.getvalue()) if out.getvalue() else None

    def test_add_report_and_clear_through_the_command(self):
        code, out = self.run_cli("used", "add", "--book", BOOK, "--changed", "test", "--found-by", "problem-search", "--project", "sc2bot")
        self.assertEqual((code, out["stored"]), (0, True))
        code, out = self.run_cli("used", "report", "--project", "sc2bot")
        self.assertEqual((code, out["notes"], out["changed"]["test"]), (0, 1, 1))
        code, out = self.run_cli("used", "clear", "--before", "2100-01-01")
        self.assertEqual((code, out["cleared"]), (0, 1))

    def test_a_word_outside_the_lists_is_refused_by_the_command(self):
        with contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                self.run_cli("used", "add", "--book", BOOK, "--changed", "all", "--found-by", "search", "--project", "p")


if __name__ == "__main__":
    unittest.main()
