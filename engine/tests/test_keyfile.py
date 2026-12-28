"""Tests of the reader of the crawl's key files (`kb/keyfile.py`; plan
`2026-12-28-give-the-key-reader-its-own-module-and-let-a-walk-refusal-end-only-the-walk`, Increment A). The key is made up."""
import os
import tempfile
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import KbError, keyfile

CANARY = "CANARY-key-5d1f0c2e-never-leak"


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = os.path.realpath(self._tmp.name)
        self.key_path = os.path.join(self.dir, "some.key")
        self.write_key()

    def write_key(self, text=CANARY + "\n", mode=0o600):
        if os.path.lexists(self.key_path):
            os.chmod(self.key_path, 0o600)
        with open(self.key_path, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(self.key_path, mode)


class KeyFile(Case):
    def test_the_error_is_a_kb_error(self):
        self.assertTrue(issubclass(keyfile.KeyFileError, KbError))

    def test_the_bounds_of_a_key(self):
        self.assertEqual((keyfile.MIN_KEY_LENGTH, keyfile.MAX_KEY_BYTES), (16, 200))

    def test_a_good_key_file_is_read_without_its_line_end(self):
        self.assertEqual(keyfile.read_key(self.key_path), CANARY)
        self.write_key(CANARY)
        self.assertEqual(keyfile.read_key(self.key_path), CANARY)
        self.write_key(CANARY + "\r\n")
        self.assertEqual(keyfile.read_key(self.key_path), CANARY)

    def test_a_key_file_that_is_not_exactly_ours_alone_is_refused(self):
        for mode in (0o644, 0o640, 0o660, 0o700, 0o400, 0o666, 0o604):
            with self.subTest(oct(mode)):
                self.write_key(mode=mode)
                with self.assertRaises(keyfile.KeyFileError):
                    keyfile.read_key(self.key_path)

    def test_a_key_file_of_another_owner_is_refused(self):
        real = os.fstat

        def fstat(fd):
            info = real(fd)
            return os.stat_result((info.st_mode, info.st_ino, info.st_dev, info.st_nlink, os.getuid() + 1, info.st_gid, info.st_size, info.st_atime, info.st_mtime, info.st_ctime))

        with mock.patch.object(keyfile.os, "fstat", fstat):
            with self.assertRaises(keyfile.KeyFileError):
                keyfile.read_key(self.key_path)

    def test_a_key_file_with_a_second_hard_link_is_refused_and_the_message_holds_no_key(self):
        other = os.path.join(self.dir, "elsewhere")
        os.link(self.key_path, other)
        with self.assertRaises(keyfile.KeyFileError) as caught:
            keyfile.read_key(self.key_path)
        self.assertIn("more than one link", str(caught.exception))
        self.assertNotIn(CANARY, str(caught.exception))
        os.unlink(other)
        self.assertEqual(keyfile.read_key(self.key_path), CANARY)   # with the second name gone it reads again

    def test_a_key_file_in_a_folder_of_another_owner_is_refused(self):
        # a test cannot make a folder of another user, so the folder's owner is a stand-in; the file's own checks are the real ones
        real, folder = os.stat, os.path.dirname(self.key_path)

        def stat_(path, *a, **kw):
            info = real(path, *a, **kw)
            if os.path.abspath(os.fspath(path)) != folder:
                return info
            return os.stat_result((info.st_mode, info.st_ino, info.st_dev, info.st_nlink, os.getuid() + 1, info.st_gid, info.st_size, info.st_atime, info.st_mtime, info.st_ctime))

        with mock.patch.object(keyfile.os, "stat", stat_):
            with self.assertRaises(keyfile.KeyFileError) as caught:
                keyfile.read_key(self.key_path)
        self.assertIn("folder", str(caught.exception))
        self.assertNotIn(CANARY, str(caught.exception))

    def test_a_key_file_that_is_a_link_a_folder_a_pipe_or_missing_is_refused(self):
        target = os.path.join(self.dir, "real.key")
        os.rename(self.key_path, target)
        os.symlink(target, self.key_path)
        with self.assertRaises(keyfile.KeyFileError):
            keyfile.read_key(self.key_path)
        os.remove(self.key_path)
        os.mkdir(self.key_path)
        with self.assertRaises(keyfile.KeyFileError):
            keyfile.read_key(self.key_path)
        os.rmdir(self.key_path)
        os.mkfifo(self.key_path, 0o600)
        with self.assertRaises(keyfile.KeyFileError):
            keyfile.read_key(self.key_path)
        os.remove(self.key_path)
        with self.assertRaises(keyfile.KeyFileError):
            keyfile.read_key(self.key_path)
        for odd in (None, 5, b"x\x00y", "a\x00b"):
            with self.assertRaises(keyfile.KeyFileError):
                keyfile.read_key(odd)

    def test_a_key_file_with_no_key_more_than_one_line_or_odd_text_is_refused_and_the_message_holds_no_key(self):
        for text in ("", "\n", "   \n", CANARY + "\nsecond\n", CANARY + "\n\n", "\n" + CANARY, CANARY + " extra\n", "has space " + CANARY, "café-" + CANARY, CANARY + "\x00", CANARY + "\t",
                     "k" * 201):
            with self.subTest(repr(text)[:30]):
                self.write_key(text)
                with self.assertRaises(keyfile.KeyFileError) as caught:
                    keyfile.read_key(self.key_path)
                self.assertNotIn(CANARY, str(caught.exception))
                self.assertNotIn(CANARY, repr(caught.exception))
                self.assertNotIn(CANARY, repr(caught.exception.args))

    def test_the_longest_allowed_key_is_taken(self):
        self.write_key("k" * 200)
        self.assertEqual(keyfile.read_key(self.key_path), "k" * 200)

    def test_a_key_that_is_too_short_is_refused_and_the_shortest_allowed_is_taken(self):
        self.write_key("short")
        with self.assertRaises(keyfile.KeyFileError):
            keyfile.read_key(self.key_path)
        self.write_key("k" * 15)
        with self.assertRaises(keyfile.KeyFileError):
            keyfile.read_key(self.key_path)
        self.write_key("k" * 16)
        self.assertEqual(keyfile.read_key(self.key_path), "k" * 16)

    def test_a_key_file_of_a_huge_size_is_refused_without_reading_it_all(self):
        with open(self.key_path, "wb") as f:
            f.write(b"k" * 100000)
        os.chmod(self.key_path, 0o600)
        sizes = []
        real = os.read

        def spy(fd, n):
            sizes.append(n)
            return real(fd, n)

        with mock.patch.object(keyfile.os, "read", spy):
            with self.assertRaises(keyfile.KeyFileError):
                keyfile.read_key(self.key_path)
        self.assertTrue(sizes and max(sizes) <= keyfile.MAX_KEY_BYTES + 4)

    def test_a_plain_key_is_printable_ascii_with_no_space_within_the_bounds(self):
        self.assertTrue(keyfile._plain_key("k" * 16))
        self.assertTrue(keyfile._plain_key("k" * 200))
        for bad in ("k" * 15, "k" * 201, "has space " + "k" * 16, "k" * 16 + "\t", "é" + "k" * 16, None, b"k" * 16):
            with self.subTest(repr(bad)[:20]):
                self.assertFalse(keyfile._plain_key(bad))


if __name__ == "__main__":
    unittest.main()
