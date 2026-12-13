"""One text is one result, however many books hold it (the plan `2026-12-12-show-one-text-once-across-books-and-bring-card-search-level-with-keyword-search`, Increment A).

Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_search_once`."""
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_search import GroupingCase, p, page

from kb import process, search

NOTICE = "the quokka notice that every page carries"


class OnceTest(GroupingCase):
    def search(self, query, **kw):
        kw.setdefault("once", True)
        return super().search(query, **kw)

    def shelved(self, *books):
        """Books of the given titles, each with its own blocks; returns their ids."""
        made = [self.book(title, text=page(*[p(text) for text in blocks])) for title, blocks in books]
        process.process(self.store)
        return made

    def test_a_text_three_books_hold_is_one_result_that_names_the_other_two(self):
        books = self.shelved(*[(f"Book number {n}", [NOTICE]) for n in range(3)])
        got = self.search("quokka")
        self.assertEqual(len(got), 1)
        self.assertEqual({got[0]["book_id"], *[o["book_id"] for o in got[0]["also_in"]]}, set(books))
        self.assertEqual(got[0]["also_in_count"], 2)
        self.assertEqual(len(search.search(self.store.cfg["index_root"], "quokka", once=False)), 3)

    def test_case_and_space_do_not_make_another_text_and_one_word_does(self):
        self.shelved(("First book", [NOTICE]), ("Second book", ["The Quokka   notice that every page carries"]), ("Third book", [NOTICE + " today"]))
        got = self.search("quokka")
        self.assertEqual([r["also_in_count"] for r in sorted(got, key=lambda r: r["also_in_count"])], [0, 1])

    def test_the_places_freed_go_to_other_texts_and_a_shared_row_uses_no_place_of_its_book(self):
        shared = ["quokka quokka quokka one.", "quokka quokka quokka two."]
        self.shelved(("First book", shared), ("Second book", [*shared, "a third passage about the quokka"]))          # no end mark: it ranks after the passages
        got = self.search("quokka", limit=3)
        self.assertEqual(len(got), 3)
        self.assertIn("third passage", got[2]["excerpt"])

    def test_a_question_heading_with_a_following_passage_is_not_collapsed(self):
        self.shelved(("First book", ["Is quokka hard to learn?", "Yes, at first."]), ("Second book", ["Is quokka hard to learn?", "No, not at all."]))
        got = self.search("quokka hard learn")
        self.assertEqual(len(got), 2)
        self.assertEqual(len({r["followed_by"]["excerpt"] for r in got}), 2)

    def test_at_most_five_other_books_are_named_and_all_are_counted(self):
        self.shelved(*[(f"Book number {n}", [NOTICE]) for n in range(6)], ("Long\x07 title\n" + "word " * 60, [NOTICE]))
        (got,) = self.search("quokka")
        self.assertEqual((len(got["also_in"]), got["also_in_count"]), (5, 6))
        for other in got["also_in"]:
            self.assertLessEqual(len(other["title"]), 100)
            self.assertTrue(other["title"].isprintable())

    def test_a_larger_window_still_shows_a_shared_text_once(self):
        self.shelved(*[(f"Book number {n}", [NOTICE, f"quokka passage number {n} of its own."]) for n in range(5)])
        with mock.patch.object(search, "FIRST_WINDOW", 2):
            got = self.search("quokka", limit=10)          # more than there are, so that every row is looked at
        self.assertEqual(len(got), 6)
        self.assertEqual(sorted(r["also_in_count"] for r in got), [0, 0, 0, 0, 0, 4])

    def test_a_search_held_to_one_book_has_no_such_field(self):
        first, _second = self.shelved(("First book", [NOTICE]), ("Second book", [NOTICE]))
        (got,) = self.search("quokka", book=first)
        self.assertNotIn("also_in", got)
        self.assertNotIn("also_in_count", got)


if __name__ == "__main__":
    unittest.main()
