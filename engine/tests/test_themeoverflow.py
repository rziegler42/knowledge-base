"""The books that the window of a model cannot take: what `themeoverflow` keeps in the index root (`kb/themeoverflow.py`).

A book whose theme call came back with `context_overflow` is the same book next time, so it is noted and left out of the plans of later runs until its version, the extraction model, the prompt or the piece size changes. The file is
derived data that may be deleted. Run these with `python3 -W error::ResourceWarning -m unittest engine.tests.test_themeoverflow`."""
import json
import os
import stat
import tempfile
import unittest

from kb import KbError, cardstate, themeoverflow

BOOK = "01M6SR0ZCZ1P0XFDV3KMEHG1PT"
OTHER = "01M73EX71EM1N3KJC5A05JMX2M"
EXTRACTION = {"model": "gemma4:12b", "prompt_version": "v4"}
PIECE = 20000


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = os.path.join(os.path.realpath(self._tmp.name), "index")
        os.mkdir(self.root, 0o700)

    def path(self, book=BOOK, version="v1"):
        return os.path.join(self.root, cardstate.FOLDER, themeoverflow.RUN, f"{book}-{version}.json")

    def raw(self, text, mode=0o600):
        folder = os.path.dirname(self.path())
        for each in (os.path.join(self.root, cardstate.FOLDER), folder):
            if not os.path.isdir(each):
                os.mkdir(each, 0o700)
                os.chmod(each, 0o700)
        with open(self.path(), "w") as f:
            f.write(text)
        os.chmod(self.path(), mode)


class WriteRead(Base):
    def test_what_is_written_is_read_back_and_a_book_without_a_file_has_none(self):
        self.assertIsNone(themeoverflow.read(self.root, BOOK, "v1"))
        themeoverflow.write(self.root, BOOK, "v1", EXTRACTION, PIECE)
        self.assertEqual(themeoverflow.read(self.root, BOOK, "v1"), {"model": "gemma4:12b", "prompt_version": "v4", "piece_bytes": PIECE})
        self.assertIsNone(themeoverflow.read(self.root, OTHER, "v1"))
        self.assertIsNone(themeoverflow.read(self.root, BOOK, "v2"))

    def test_the_file_is_private_and_holds_the_four_things_and_no_text(self):
        themeoverflow.write(self.root, BOOK, "v1", EXTRACTION, PIECE)
        self.assertEqual(stat.S_IMODE(os.stat(self.path()).st_mode), 0o600)
        with open(self.path()) as f:
            doc = json.load(f)
        self.assertEqual(set(doc), {"format", "book_id", "version_id", "model", "prompt_version", "piece_bytes"})

    def test_a_second_write_replaces_the_first_and_remove_deletes_the_file(self):
        themeoverflow.write(self.root, BOOK, "v1", EXTRACTION, PIECE)
        themeoverflow.write(self.root, BOOK, "v1", {"model": "other:1b", "prompt_version": "v5"}, 10)
        self.assertEqual(themeoverflow.read(self.root, BOOK, "v1"), {"model": "other:1b", "prompt_version": "v5", "piece_bytes": 10})
        themeoverflow.remove(self.root, BOOK, "v1")
        self.assertIsNone(themeoverflow.read(self.root, BOOK, "v1"))
        themeoverflow.remove(self.root, BOOK, "v1")                 # nothing there: nothing to say

    def test_what_is_not_a_book_a_version_an_extraction_or_a_size_is_refused(self):
        for args in (("not a book", "v1", EXTRACTION, PIECE), (BOOK, "x", EXTRACTION, PIECE), (BOOK, "v1", {"model": "m"}, PIECE), (BOOK, "v1", {"model": 5, "prompt_version": "v4"}, PIECE),
                     (BOOK, "v1", EXTRACTION, 0), (BOOK, "v1", EXTRACTION, True), (BOOK, "v1", EXTRACTION, "20000"), (BOOK, "v1", "gemma", PIECE)):
            with self.subTest(args), self.assertRaises(KbError):
                themeoverflow.write(self.root, *args)


class Held(Base):
    def test_a_book_is_held_while_its_version_model_prompt_and_piece_size_are_the_same(self):
        themeoverflow.write(self.root, BOOK, "v1", EXTRACTION, PIECE)
        self.assertTrue(themeoverflow.held(self.root, BOOK, "v1", EXTRACTION, PIECE))

    def test_a_change_of_the_model_the_prompt_the_piece_size_or_the_version_releases_it(self):
        themeoverflow.write(self.root, BOOK, "v1", EXTRACTION, PIECE)
        for label, args in (("model", (BOOK, "v1", dict(EXTRACTION, model="gemma4:27b"), PIECE)), ("prompt", (BOOK, "v1", dict(EXTRACTION, prompt_version="v5"), PIECE)),
                            ("piece size", (BOOK, "v1", EXTRACTION, PIECE - 1)), ("version", (BOOK, "v2", EXTRACTION, PIECE)), ("book", (OTHER, "v1", EXTRACTION, PIECE))):
            with self.subTest(label):
                self.assertFalse(themeoverflow.held(self.root, *args))

    def test_a_deleted_file_releases_the_book(self):
        themeoverflow.write(self.root, BOOK, "v1", EXTRACTION, PIECE)
        os.unlink(self.path())
        self.assertFalse(themeoverflow.held(self.root, BOOK, "v1", EXTRACTION, PIECE))

    def test_a_file_that_is_not_as_described_releases_the_book_and_is_not_an_error_for_the_plan(self):
        good = {"format": 1, "book_id": BOOK, "version_id": "v1", "model": "gemma4:12b", "prompt_version": "v4", "piece_bytes": PIECE}
        for label, text, mode in (("not json", "not json", 0o600), ("not an object", "[]", 0o600), ("a key too many", json.dumps(dict(good, extra=1)), 0o600),
                                  ("another book", json.dumps(dict(good, book_id=OTHER)), 0o600), ("another format", json.dumps(dict(good, format=2)), 0o600),
                                  ("readable by others", json.dumps(good), 0o644), ("a size that is text", json.dumps(dict(good, piece_bytes="20000")), 0o600)):
            self.raw(text, mode)
            with self.subTest(label):
                self.assertFalse(themeoverflow.held(self.root, BOOK, "v1", EXTRACTION, PIECE))
                with self.assertRaises(KbError):
                    themeoverflow.read(self.root, BOOK, "v1")
        self.raw(json.dumps(good))
        self.assertTrue(themeoverflow.held(self.root, BOOK, "v1", EXTRACTION, PIECE))
