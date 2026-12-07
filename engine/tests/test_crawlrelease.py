"""The owner's command that releases the crawl books held only for embedded content or a meta refresh (`kb/crawlrelease.py`, Increment B of the plan
`2026-12-07-release-the-books-held-for-embedded-content-or-a-meta-refresh`).

Every test runs on a temporary library. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlrelease`."""
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawlbooks import DIGEST, Case as BooksCase

from kb import KbError, crawlbooks, crawlguard, crawlrelease

APPROVED = {DIGEST}


class Case(BooksCase):
    def held(self, kinds=("meta_refresh",), digest=DIGEST, title="A page", topic="verification"):
        ident = self.store.create_book(title=title, kind="web page", auto_filed=True)
        crawlbooks.record_found(self.store, ident, **self.found_args(digest, topic=topic))
        crawlbooks.hold(self.store, ident, list(kinds))
        return ident

    def listing(self):
        return crawlrelease.listing(self.store, APPROVED)

    def release(self, digest):
        return crawlrelease.release(self.store, APPROVED, digest)

    def snapshot(self, *books):
        return [(self.store.read_book(b), list(self.events(b))) for b in books]


class Listing(Case):
    def test_books_held_only_for_embedded_content_a_meta_refresh_or_both_are_listed_with_a_digest(self):
        framed, refreshed, both = self.held(["embedded_content"]), self.held(["meta_refresh"]), self.held(["embedded_content", "meta_refresh"])
        got = self.listing()
        self.assertEqual([i["book"] for i in got["ready"]], [framed, refreshed, both])
        self.assertEqual([i["kinds"] for i in got["ready"]], [["embedded_content"], ["meta_refresh"], ["embedded_content", "meta_refresh"]])
        self.assertEqual(got["ready"][0]["topic"], "verification")
        self.assertRegex(got["digest"], r"^[0-9a-f]{32}$")

    def test_a_book_held_for_another_kind_or_a_mix_or_released_once_or_not_weeded_or_unapproved_is_not_listed(self):
        self.held(["encrypted"])
        self.held(["meta_refresh", "javascript"])
        self.held(["scan_failed"])
        once = self.held()
        self.store.set_state(once, "active")
        crawlbooks.record_released(self.store, once, ["meta_refresh"])
        self.store.set_state(once, "weeded")                                       # weeded again by another way: a book is released once
        active = self.held()
        self.store.set_state(active, "active")                                     # a hold whose state was not written: the next run weeds it, then it is listed
        self.held(digest="b" * 32)
        rejected = self.found()
        crawlbooks.weed(self.store, rejected, "too short", None, "convert")
        twice = self.held(["scan_failed"])
        self.store.append_event(twice, "crawl_held", kinds=["meta_refresh"])               # two holds in force: no writer does this, a hand-edited log could
        self.assertEqual(self.listing()["ready"], [])

    def test_the_listing_writes_nothing_and_reads_no_page(self):
        book = self.held()
        before = self.snapshot(book)
        with mock.patch.object(self.store, "payload_path", side_effect=AssertionError("a stored page was opened")), \
                mock.patch.object(self.store, "payload_dir", side_effect=AssertionError("a stored page was opened")):
            self.listing()
        self.assertEqual(self.snapshot(book), before)

    def test_what_a_page_chose_is_cleaned_and_cut(self):
        self.held(title="Evil\x1b[31m title\n" + "x" * 500, topic="topic\x07 with a bell")
        (item,) = self.listing()["ready"]
        for text in (item["title"], item["topic"]):
            self.assertFalse(any(ord(c) < 32 or ord(c) == 127 for c in text), repr(text))
        self.assertLessEqual(len(item["title"]), crawlrelease.TITLE)

    def test_the_digest_follows_the_books_and_their_kinds(self):
        self.held()
        first = self.listing()["digest"]
        self.assertEqual(self.listing()["digest"], first)
        self.held(["embedded_content"])
        self.assertNotEqual(self.listing()["digest"], first)


class Release(Case):
    def test_with_the_digest_each_listed_book_is_active_with_one_release_and_is_work_again(self):
        framed, refreshed = self.held(["embedded_content"]), self.held(["meta_refresh"])
        got = self.release(self.listing()["digest"])
        self.assertEqual(got["released"], [framed, refreshed])
        for book in (framed, refreshed):
            self.assertEqual(self.store.read_book(book)["state"], "active")
            self.assertEqual(self.names(book).count("crawl_released"), 1)
        self.assertEqual(crawlbooks.crawl_books(self.store, APPROVED), [framed, refreshed])
        self.assertEqual(self.listing()["ready"], [])

    def test_a_list_that_changed_by_one_book_is_refused_before_any_book_is_changed(self):
        first, second = self.held(), self.held()
        digest = self.listing()["digest"]
        self.held(["embedded_content"])
        before = self.snapshot(first, second)
        with self.assertRaises(KbError):
            self.release(digest)
        self.assertEqual(self.snapshot(first, second), before)

    def test_a_digest_that_is_not_32_hex_characters_or_an_empty_list_is_refused(self):
        for digest in ("", "x" * 32, "A" * 32, None, "a" * 31):
            with self.assertRaises(KbError, msg=repr(digest)):
                self.release(digest)
        with self.assertRaises(KbError):
            self.release("0" * 32)

    def test_the_release_is_refused_while_a_crawl_run_holds_the_run_lock(self):
        book = self.held()
        digest = self.listing()["digest"]
        before = self.snapshot(book)
        with crawlguard.acquire_run_lock(self.index):
            with self.assertRaises(KbError):
                self.release(digest)
        self.assertEqual(self.snapshot(book), before)

    def test_a_stop_between_the_state_and_the_event_is_weeded_again_by_the_next_run_and_listed_again(self):
        book = self.held()
        digest = self.listing()["digest"]
        with mock.patch.object(crawlbooks, "record_released", side_effect=KbError("the log cannot take a line")):
            with self.assertRaises(KbError):
                self.release(digest)
        self.assertEqual(self.store.read_book(book)["state"], "active")
        self.assertEqual(crawlbooks.finish_weeds(self.store), [book])
        self.assertEqual([i["book"] for i in self.listing()["ready"]], [book])

    def test_the_command_needs_the_owners_terminal_to_release(self):
        self.held()
        digest = self.listing()["digest"]
        with mock.patch.object(crawlbooks, "approved_digests", return_value=APPROVED):
            with self.assertRaises(KbError):
                crawlrelease.command(self.store, digest, is_tty=lambda: False)
            self.assertEqual(crawlrelease.command(self.store, None, is_tty=lambda: False)["digest"], digest)
            self.assertEqual(len(crawlrelease.command(self.store, digest, is_tty=lambda: True)["released"]), 1)


class CommandLine(Case):
    def test_release_held_with_no_digest_prints_the_listing_and_writes_nothing(self):
        import json
        import os
        import subprocess
        import sys
        book = self.held()
        before = self.snapshot(book)
        out = subprocess.run([sys.executable, "-B", "-m", "kb", "release-held"], cwd=ENGINE_DIR, env=dict(os.environ, KB_CONFIG_DIR=self.cfgdir), capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stderr)
        got = json.loads(out.stdout)
        self.assertEqual((got["count"], got["ready"]), (0, []))                   # the test's plan digest is not one the index approved
        self.assertRegex(got["digest"], r"^[0-9a-f]{32}$")
        self.assertEqual(self.snapshot(book), before)


if __name__ == "__main__":
    unittest.main()
