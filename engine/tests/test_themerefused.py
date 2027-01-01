"""The books whose themes the idle window could not make: what `themerefused` keeps in the index root (`kb/themerefused.py`; plan
`2027-01-01-try-books-whose-themes-failed-before-after-the-others-in-the-idle-window`).

The file is derived data that may be deleted. Run these with `python3 -W error::ResourceWarning -m unittest engine.tests.test_themerefused`."""
import json
import os
import stat
import tempfile
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import KbError, cardstate, themerefused, themerun

BOOK = "01M6SR0ZCZ1P0XFDV3KMEHG1PT"
OTHER = "01M73EX71EM1N3KJC5A05JMX2M"


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = os.path.join(os.path.realpath(self._tmp.name), "index")
        os.mkdir(self.root, 0o700)

    def path(self, book=BOOK, version="v1"):
        return os.path.join(self.root, cardstate.FOLDER, themerefused.RUN, f"{book}-{version}.json")

    def raw(self, text, mode=0o600):
        folder = os.path.dirname(self.path())
        for each in (os.path.join(self.root, cardstate.FOLDER), folder):
            if not os.path.isdir(each):
                os.mkdir(each, 0o700)
                os.chmod(each, 0o700)
        with open(self.path(), "w") as f:
            f.write(text)
        os.chmod(self.path(), mode)


class NoteTest(Base):
    def test_a_note_is_raised_read_and_removed_and_a_book_without_one_counts_zero(self):
        self.assertEqual(themerefused.count(self.root, BOOK, "v1"), 0)
        self.assertIsNone(themerefused.read(self.root, BOOK, "v1"))
        self.assertEqual(themerefused.raise_count(self.root, BOOK, "v1"), 1)
        self.assertEqual(themerefused.raise_count(self.root, BOOK, "v1"), 2)
        self.assertEqual(themerefused.count(self.root, BOOK, "v1"), 2)
        self.assertEqual((themerefused.count(self.root, OTHER, "v1"), themerefused.count(self.root, BOOK, "v2")), (0, 0))   # another book, another version
        themerefused.remove(self.root, BOOK, "v1")
        self.assertEqual(themerefused.count(self.root, BOOK, "v1"), 0)
        themerefused.remove(self.root, BOOK, "v1")                 # nothing there: nothing to say

    def test_the_file_is_private_and_holds_ids_and_a_count_and_no_text(self):
        themerefused.raise_count(self.root, BOOK, "v1")
        self.assertEqual(stat.S_IMODE(os.stat(self.path()).st_mode), 0o600)
        with open(self.path()) as f:
            self.assertEqual(json.load(f), {"format": 1, "book_id": BOOK, "version_id": "v1", "count": 1})

    def test_a_raise_past_the_top_keeps_the_top(self):
        themerefused.write(self.root, BOOK, "v1", themerefused.TOP)
        self.assertEqual(themerefused.raise_count(self.root, BOOK, "v1"), themerefused.TOP)

    def test_what_is_not_a_book_a_version_or_a_count_is_refused(self):
        for args in (("not a book", "v1", 1), (BOOK, "x", 1), (BOOK, "v1", 0), (BOOK, "v1", -1), (BOOK, "v1", themerefused.TOP + 1), (BOOK, "v1", True), (BOOK, "v1", "1"), (BOOK, "v1", 1.0)):
            with self.subTest(args), self.assertRaises(KbError):
                themerefused.write(self.root, *args)
        for args in (("not a book", "v1"), (BOOK, "x")):
            with self.subTest(args), self.assertRaises(KbError):
                themerefused.raise_count(self.root, *args)

    def test_a_file_that_is_not_as_described_counts_zero_and_a_raise_writes_it_again_from_one(self):
        good = {"format": 1, "book_id": BOOK, "version_id": "v1", "count": 3}
        for label, text, mode in (("not json", "not json", 0o600), ("not an object", "[]", 0o600), ("a key too many", json.dumps(dict(good, extra=1)), 0o600),
                                  ("another book", json.dumps(dict(good, book_id=OTHER)), 0o600), ("another format", json.dumps(dict(good, format=2)), 0o600),
                                  ("readable by others", json.dumps(good), 0o644), ("a count that is text", json.dumps(dict(good, count="3")), 0o600),
                                  ("a count of zero", json.dumps(dict(good, count=0)), 0o600), ("a count past the top", json.dumps(dict(good, count=themerefused.TOP + 1)), 0o600)):
            self.raw(text, mode)
            with self.subTest(label):
                self.assertEqual(themerefused.count(self.root, BOOK, "v1"), 0)
                with self.assertRaises(KbError):
                    themerefused.read(self.root, BOOK, "v1")
        self.raw(json.dumps(good))
        self.assertEqual(themerefused.count(self.root, BOOK, "v1"), 3)
        self.raw("not json")
        self.assertEqual(themerefused.raise_count(self.root, BOOK, "v1"), 1)
        self.assertEqual(themerefused.read(self.root, BOOK, "v1"), 1)

    def test_a_note_that_is_a_link_counts_zero(self):
        self.raw(json.dumps({"format": 1, "book_id": BOOK, "version_id": "v1", "count": 3}))
        target = os.path.join(self.root, "elsewhere.json")
        os.rename(self.path(), target)
        os.symlink(target, self.path())
        self.assertEqual(themerefused.count(self.root, BOOK, "v1"), 0)
        with self.assertRaises(KbError):
            themerefused.read(self.root, BOOK, "v1")

    def test_a_note_of_another_user_counts_zero(self):
        themerefused.raise_count(self.root, BOOK, "v1")
        with mock.patch.object(cardstate.os, "getuid", return_value=os.getuid() + 1):
            self.assertEqual(themerefused.count(self.root, BOOK, "v1"), 0)
            with self.assertRaises(KbError):
                themerefused.read(self.root, BOOK, "v1")

    def test_the_folder_is_not_listed_as_a_run(self):
        themerefused.raise_count(self.root, BOOK, "v1")
        self.assertTrue(os.path.isdir(os.path.join(self.root, cardstate.FOLDER, themerefused.RUN)))
        self.assertNotIn(themerefused.RUN, themerun._run_names(self.root))


if __name__ == "__main__":
    unittest.main()
