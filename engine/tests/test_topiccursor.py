"""The cursor of each crawl topic (`kb/topiccursor.py`; `docs/specs/crawl-topics.md`, "Serving a request"; plan
`2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment C). Every file here is made in a temporary folder."""

import os
import sqlite3
import tempfile
import unittest

from kb import KbError, topiccursor

FRESH = {"searches": 0, "query": 0, "page": 1, "streak": 0, "since": 0}


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, "crawl"))
        self.path = topiccursor.path_of(self.root)

    def open(self, queries=3, pages=5):
        cursors = topiccursor.open_cursors(self.root, queries_per_topic=queries, max_pages=pages)
        self.addCleanup(cursors.close)
        return cursors

    def aside(self):
        return [n for n in os.listdir(os.path.join(self.root, "crawl")) if n.startswith("topic-cursor.sqlite.aside-")]


class Moves(Case):
    def test_a_missing_file_is_made_private_and_a_new_topic_starts_fresh(self):
        cursors = self.open()
        self.assertEqual(cursors.get("opponentmodelling"), FRESH)
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)
        self.assertEqual(cursors.notes, [])

    def test_a_search_asks_the_next_query_then_the_next_page_and_starts_again_after_the_last_page(self):
        cursors = self.open(queries=2, pages=3)
        seen = []
        for _ in range(7):
            c = cursors.get("k")
            seen.append((c["query"], c["page"]))
            cursors.advance("k", new_rows=True, pages=3)
        self.assertEqual(seen, [(0, 1), (1, 1), (0, 2), (1, 2), (0, 3), (1, 3), (0, 1)])
        self.assertEqual(cursors.get("k")["searches"], 7)

    def test_with_no_source_that_takes_a_page_only_the_first_page_is_asked(self):
        cursors = self.open(queries=2, pages=5)
        seen = []
        for _ in range(4):
            c = cursors.get("k")
            seen.append((c["query"], c["page"]))
            cursors.advance("k", new_rows=False, pages=1)
        self.assertEqual(seen, [(0, 1), (1, 1), (0, 1), (1, 1)])

    def test_the_streak_counts_searches_in_a_row_that_queued_nothing_new(self):
        cursors = self.open()
        for new in (False, False, True, False):
            cursors.advance("k", new_rows=new, pages=5)
        self.assertEqual((cursors.get("k")["streak"], cursors.get("k")["searches"]), (1, 4))

    def test_a_search_whose_new_rows_were_all_held_counts_and_leaves_the_streak(self):
        cursors = self.open()
        cursors.advance("k", new_rows=False, pages=5)
        cursors.advance("k", new_rows="held", pages=5)
        self.assertEqual((cursors.get("k")["streak"], cursors.get("k")["searches"], cursors.get("k")["query"]), (1, 2, 2))

    def test_new_rows_is_true_false_or_held_and_nothing_else(self):
        cursors = self.open()
        for bad in (1, 0, None, "yes", "", [], "HELD"):
            with self.subTest(bad=bad):
                with self.assertRaises(KbError):
                    cursors.advance("k", new_rows=bad, pages=5)
        self.assertEqual(cursors.get("k"), FRESH)

    def test_a_skip_moves_on_without_counting(self):
        cursors = self.open()
        cursors.skip("k", pages=5)
        self.assertEqual(cursors.get("k"), dict(FRESH, query=1))

    def test_a_restart_clears_the_tries_and_records_since(self):
        cursors = self.open()
        for _ in range(4):
            cursors.advance("k", new_rows=False, pages=5)
        cursors.restart("k", since=1764936000)
        self.assertEqual(cursors.get("k"), dict(FRESH, since=1764936000))

    def test_the_cursor_is_kept_between_runs(self):
        cursors = self.open()
        cursors.advance("k", new_rows=False, pages=5)
        cursors.close()
        self.assertEqual(self.open().get("k"), {"searches": 1, "query": 1, "page": 1, "streak": 1, "since": 0})

    def test_a_key_that_is_not_text_or_is_too_long_is_refused(self):
        cursors = self.open()
        for key in ("", 3, None, "x" * 2001):
            with self.subTest(key=key):
                with self.assertRaises(KbError):
                    cursors.get(key)

    def test_the_settings_are_checked(self):
        for queries, pages in ((0, 5), (11, 5), (3, 0), (3, 101), ("3", 5)):
            with self.subTest(queries=queries, pages=pages):
                with self.assertRaises(KbError):
                    topiccursor.open_cursors(self.root, queries_per_topic=queries, max_pages=pages)

    def test_the_memory_cursors_move_the_same_way(self):
        cursors = topiccursor.Memory(queries_per_topic=2, max_pages=3)
        for _ in range(3):
            cursors.advance("k", new_rows=False, pages=3)
        self.assertEqual(cursors.get("k"), {"searches": 3, "query": 1, "page": 2, "streak": 3, "since": 0})


class Faults(Case):
    def plant(self, statements):
        conn = sqlite3.connect(self.path)
        for statement in statements:
            conn.execute(statement)
        conn.commit()
        conn.close()
        os.chmod(self.path, 0o600)

    def test_a_row_out_of_range_is_reset_and_noted_without_its_key(self):
        cursors = self.open()
        cursors.advance("good", new_rows=True, pages=5)
        cursors.close()
        conn = sqlite3.connect(self.path)
        for key, column, value in (("pagezero", "page", 0), ("pagehigh", "page", 6), ("queryhigh", "query", 3), ("negative", "searches", -1),
                                   ("text", "streak", "many"), ("float", "since", 1.5)):
            conn.execute("INSERT INTO cursors (key, searches, query, page, streak, since) VALUES (?, 1, 0, 1, 0, 0)", (key,))
            conn.execute(f"UPDATE cursors SET {column} = ? WHERE key = ?", (value, key))
        conn.commit()
        conn.close()
        cursors = self.open()
        for key in ("pagezero", "pagehigh", "queryhigh", "negative", "text", "float"):
            with self.subTest(key=key):
                self.assertEqual(cursors.get(key), FRESH)
        self.assertEqual(cursors.get("good")["searches"], 1)
        self.assertEqual(len(cursors.notes), 6)
        self.assertFalse(any(k in " ".join(cursors.notes) for k in ("pagezero", "queryhigh", "negative")))

    def test_a_smaller_number_of_queries_in_the_plan_resets_a_row_past_it(self):
        cursors = self.open(queries=5)
        for _ in range(4):
            cursors.advance("k", new_rows=True, pages=5)
        cursors.close()
        self.assertEqual(self.open(queries=3).get("k"), FRESH)

    def test_a_file_of_another_shape_is_put_aside_and_a_new_one_made(self):
        self.plant(["CREATE TABLE other (x)"])
        cursors = self.open()
        self.assertEqual(cursors.get("k"), FRESH)
        self.assertEqual(len(self.aside()), 1)
        self.assertTrue(any("put aside" in n for n in cursors.notes))
        cursors.advance("k", new_rows=True, pages=5)
        self.assertEqual(cursors.get("k")["searches"], 1)

    def test_a_file_that_is_not_sqlite_is_put_aside(self):
        with open(self.path, "wb") as f:
            f.write(b"not a database" * 100)
        os.chmod(self.path, 0o600)
        cursors = self.open()
        self.assertEqual(cursors.get("k"), FRESH)
        self.assertEqual(len(self.aside()), 1)

    def test_a_trigger_or_an_extra_column_is_put_aside(self):
        for statements in (["CREATE TABLE cursors (key TEXT PRIMARY KEY, searches INTEGER NOT NULL, query INTEGER NOT NULL, page INTEGER NOT NULL, "
                            "streak INTEGER NOT NULL, since INTEGER NOT NULL, extra TEXT)", "PRAGMA user_version = 1"],
                           ["CREATE TABLE cursors (key TEXT PRIMARY KEY, searches INTEGER NOT NULL, query INTEGER NOT NULL, page INTEGER NOT NULL, "
                            "streak INTEGER NOT NULL, since INTEGER NOT NULL)", "PRAGMA user_version = 1",
                            "CREATE TRIGGER t AFTER INSERT ON cursors BEGIN DELETE FROM cursors; END"]):
            with self.subTest(statements=statements[0][-20:] + statements[-1][:20]):
                if os.path.exists(self.path):
                    os.unlink(self.path)
                self.plant(statements)
                before = set(self.aside())
                cursors = self.open()
                self.assertEqual(len(self.aside()), 1)          # the newest put aside is kept, an older one removed
                self.assertFalse(set(self.aside()) & before)    # and it is this one, put aside now
                cursors.close()

    def test_only_the_newest_file_put_aside_is_kept(self):
        # a file that is put aside at every run would otherwise pile up a file a run
        crawl = os.path.join(self.root, "crawl")
        for n in range(3):
            with open(self.path, "wb") as f:
                f.write(b"not a database %d" % n * 100)
            os.chmod(self.path, 0o600)
            self.open().close()
        names = self.aside()
        self.assertEqual(len(names), 1)
        with open(os.path.join(crawl, names[0]), "rb") as f:
            self.assertTrue(f.read().startswith(b"not a database 2"))

    def test_an_older_aside_name_that_is_a_link_or_a_folder_never_reaches_its_target(self):
        crawl = os.path.join(self.root, "crawl")
        target = os.path.join(self.root, "elsewhere.sqlite")
        with open(target, "wb") as f:
            f.write(b"keep me")
        os.symlink(target, os.path.join(crawl, "topic-cursor.sqlite.aside-20000101T000000Z"))
        os.mkdir(os.path.join(crawl, "topic-cursor.sqlite.aside-20000101T000001Z"))
        with open(os.path.join(crawl, "topic-cursor.sqlite.aside-20000101T000001Z", "inside"), "wb") as f:
            f.write(b"x")
        with open(self.path, "wb") as f:
            f.write(b"not a database" * 100)
        os.chmod(self.path, 0o600)
        self.open().close()
        with open(target, "rb") as f:
            self.assertEqual(f.read(), b"keep me")
        self.assertFalse(os.path.lexists(os.path.join(crawl, "topic-cursor.sqlite.aside-20000101T000000Z")))   # the link itself goes
        self.assertTrue(os.path.isfile(os.path.join(crawl, "topic-cursor.sqlite.aside-20000101T000001Z", "inside")))  # a folder stays

    def test_a_folder_that_cannot_be_listed_after_the_rename_still_puts_the_file_aside(self):
        from unittest import mock
        with open(self.path, "wb") as f:
            f.write(b"not a database" * 100)
        os.chmod(self.path, 0o600)
        with mock.patch.object(topiccursor.os, "listdir", side_effect=PermissionError(13, "denied")):
            cursors = self.open()
        self.assertIsInstance(cursors, topiccursor.Store)               # a new file was made: not the memory of a run
        self.assertTrue(any("put aside" in n for n in cursors.notes))
        self.assertEqual(len(self.aside()), 1)

    def test_a_link_is_put_aside_and_its_target_is_untouched(self):
        target = os.path.join(self.root, "elsewhere.sqlite")
        with open(target, "wb") as f:
            f.write(b"keep me")
        os.symlink(target, self.path)
        cursors = self.open()
        self.assertEqual(cursors.get("k"), FRESH)
        self.assertFalse(os.path.islink(self.path))
        with open(target, "rb") as f:
            self.assertEqual(f.read(), b"keep me")

    def test_a_file_others_can_write_is_put_aside(self):
        self.open().advance("k", new_rows=True, pages=5)
        os.chmod(self.path, 0o666)
        cursors = self.open()
        self.assertEqual(cursors.get("k"), FRESH)
        self.assertEqual(len(self.aside()), 1)
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)

    def test_when_nothing_can_be_written_the_cursors_are_kept_in_memory_for_the_run(self):
        with open(self.path, "wb") as f:
            f.write(b"not a database" * 100)
        folder = os.path.join(self.root, "crawl")
        os.chmod(folder, 0o500)
        self.addCleanup(os.chmod, folder, 0o700)
        cursors = self.open()
        self.assertIsInstance(cursors, topiccursor.Memory)
        cursors.advance("k", new_rows=True, pages=5)
        self.assertEqual(cursors.get("k")["searches"], 1)
        self.assertTrue(any("memory" in n for n in cursors.notes))



class ReviewRoundOneOfC(Case):
    """Findings of the first review of increment C: a file of the right columns but another table is put aside, a write that fails
    never stops the run, and a topic with fewer queries than the plan's number moves on to its next page."""

    def plant(self, statements, mode=0o600):
        conn = sqlite3.connect(self.path)
        for statement in statements:
            conn.execute(statement)
        conn.commit()
        conn.close()
        os.chmod(self.path, mode)

    def test_the_same_columns_with_no_key_or_another_check_are_put_aside(self):
        for schema in ("CREATE TABLE cursors (key, searches, query, page, streak, since)",
                       topiccursor._SCHEMA[:-1] + ", CHECK (page < 0))"):
            with self.subTest(schema=schema[-30:]):
                if os.path.exists(self.path):
                    os.unlink(self.path)
                self.plant([schema, "PRAGMA user_version = 1"])
                before = set(self.aside())
                cursors = self.open()
                self.assertEqual(len(self.aside()), 1)          # put aside, and the newest put aside is the one kept
                self.assertFalse(set(self.aside()) & before)
                cursors.advance("k", new_rows=True, pages=5)
                self.assertEqual(cursors.get("k")["searches"], 1)
                cursors.close()

    def test_a_file_the_owner_cannot_write_is_made_writable_again(self):
        self.open().advance("k", new_rows=True, pages=5)
        os.chmod(self.path, 0o400)
        cursors = self.open()
        cursors.advance("k", new_rows=True, pages=5)
        self.assertEqual(cursors.get("k")["searches"], 2)
        self.assertEqual(self.aside(), [])

    def test_a_write_that_fails_keeps_the_cursors_in_memory_and_puts_the_file_aside(self):
        cursors = self.open()
        cursors.advance("k", new_rows=True, pages=5)
        other = sqlite3.connect(self.path)
        other.execute("DROP TABLE cursors")
        other.commit()
        other.close()
        cursors.advance("k", new_rows=True, pages=5)          # no error: the rest of the run is in memory
        cursors.advance("k", new_rows=True, pages=5)
        self.assertGreaterEqual(cursors.get("k")["searches"], 1)
        self.assertTrue(any("memory" in n for n in cursors.notes))
        self.assertEqual(len(self.aside()), 1)

    def test_the_cursors_kept_in_memory_for_a_run_say_so(self):
        with open(self.path, "wb") as f:
            f.write(b"not a database" * 100)
        folder = os.path.join(self.root, "crawl")
        os.chmod(folder, 0o500)
        self.addCleanup(os.chmod, folder, 0o700)
        self.assertTrue(self.open().fallback)
        os.chmod(folder, 0o700)
        os.unlink(self.path)
        self.assertFalse(self.open().fallback)

    def test_a_topic_with_fewer_queries_goes_round_them_and_then_to_the_next_page(self):
        cursors = self.open(queries=3, pages=5)
        seen = []
        for _ in range(3):
            c = cursors.get("k")
            seen.append((c["query"], c["page"]))
            cursors.advance("k", new_rows=True, pages=5, queries=1)
        self.assertEqual(seen, [(0, 1), (0, 2), (0, 3)])

    def test_seek_moves_the_place_and_keeps_the_counts(self):
        cursors = self.open(queries=3, pages=5)
        cursors.advance("k", new_rows=False, pages=5)
        cursors.seek("k", query=0, page=4)
        self.assertEqual(cursors.get("k"), {"searches": 1, "query": 0, "page": 4, "streak": 1, "since": 0})
        for query, page in ((3, 1), (0, 6), (0, 0)):
            with self.assertRaises(KbError):
                cursors.seek("k", query=query, page=page)


if __name__ == "__main__":
    unittest.main()
