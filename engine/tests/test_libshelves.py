"""The shelves the system makes (`kb/libshelves.py`, Increment B of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Every test runs on a temporary library with a fixture schema and fixture vectors; nothing makes a model call. Run them with
`python3 -W error::ResourceWarning -m unittest engine.tests.test_libshelves`."""
import os
import re
import sqlite3
import struct
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawljudge import ALL, DIM, SCHEMA, vector_for
from engine.tests.test_shelfvectors import MEASURED, ShelfCase

from kb import KbError, crawljudge, libshelves, shelfmatch, shelfvectors

BOOKS = ["b1", "b2", "b3"]


class LibCase(ShelfCase):
    def setUp(self):
        super().setUp()
        self.schema = shelfmatch.load_schema(self.schema_path)
        self.root = self.store.cfg["index_root"]
        self.path = libshelves.path_of(self.root)

    def add(self, name="Card Games", scope="Works on card games.", topic="cribbage", books=BOOKS, vector=(1.0, 2.0, 3.0, 4.0), **kw):
        return libshelves.add(self.store, self.mcfg, self.schema, name, scope, topic, list(books), list(vector), **kw)

    def rows(self):
        return libshelves.load(self.root, self.mcfg, self.schema)

    def sql(self, statement, *args):
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute(statement, args)
            conn.commit()


class Make(LibCase):
    def test_a_shelf_and_its_vector_are_one_row_that_reads_back_the_same(self):
        row = self.add()
        self.assertEqual(row["slug"], "card-games")
        [got] = self.rows()
        self.assertEqual({k: got[k] for k in ("slug", "name", "scope", "topic", "books")}, {"slug": "card-games", "name": "Card Games", "scope": "Works on card games.", "topic": "cribbage", "books": BOOKS})
        unit = shelfmatch.unit([1.0, 2.0, 3.0, 4.0])
        for a, b in zip(got["vector"], unit):
            self.assertAlmostEqual(a, b, places=5)
        self.assertEqual(os.stat(self.path).st_mode & 0o777, 0o600)
        self.assertEqual([n for n in os.listdir(self.root) if n.startswith(libshelves.BUILD_PREFIX)], [])

    def test_a_second_shelf_is_added_to_the_first(self):
        self.add()
        self.add(name="Poker Odds", topic="poker", books=["b9"])
        self.assertEqual([r["slug"] for r in self.rows()], ["card-games", "poker-odds"])

    def test_no_file_gives_no_rows_and_no_vectors_and_no_reason(self):
        self.assertEqual(self.rows(), [])
        self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, None))

    def test_the_shelves_are_given_with_their_topics_for_the_shelf_step(self):
        self.add()
        self.add(name="Poker Odds", topic="poker", books=["b9"])
        got, why = libshelves.shelves_or_none(self.root, ENTRY_OF(self), self.schema)
        self.assertIsNone(why)
        self.assertEqual({slug: v["topic"] for slug, v in got.items()}, {"card-games": "cribbage", "poker-odds": "poker"})
        vectors, _ = libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema)
        self.assertEqual({slug: v["vector"] for slug, v in got.items()}, vectors)

    def test_a_file_that_cannot_be_used_gives_no_shelves_and_its_sentence(self):
        self.add()
        self.sql("UPDATE shelves SET name = ?", "")
        self.assertEqual(libshelves.shelves_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.NOT_USABLE))

    def test_the_topic_of_a_row_is_the_key_cut_to_its_length_or_no_topic(self):
        self.assertEqual(libshelves.topic_field("cribbage"), "cribbage")
        self.assertEqual(libshelves.topic_field("x" * 300), "x" * libshelves.TOPIC_MAX)
        for nothing in (None, "", 7):
            self.assertEqual(libshelves.topic_field(nothing), libshelves.NO_TOPIC)

    def test_the_vectors_file_of_the_schema_is_not_touched(self):
        self.build()
        before = Path(shelfvectors.path_of(self.root)).read_bytes()
        identity = self.load()["identity"]
        self.add()
        self.assertEqual(Path(shelfvectors.path_of(self.root)).read_bytes(), before)
        self.assertEqual(self.load()["identity"], identity)
        self.assertEqual(sorted(self.load()["vectors"]), sorted(shelfvectors.load(self.root, self.mcfg, self.schema_path)["vectors"]))

    def test_a_vector_of_the_wrong_length_or_without_direction_is_refused_and_nothing_is_written(self):
        for vector in ((1.0, 2.0), (0.0, 0.0, 0.0, 0.0), (1.0, float("nan"), 1.0, 1.0)):
            with self.assertRaises(KbError):
                self.add(vector=vector)
        self.assertFalse(os.path.lexists(self.path))

    def test_a_name_scope_topic_or_books_that_are_not_plain_are_refused(self):
        bad = [dict(name=""), dict(name="x" * 81), dict(name="one two three four five six seven"), dict(name="line\nbreak"), dict(name="tab\tname"), dict(name="zero​width"),
               dict(scope=""), dict(scope="s" * 301), dict(scope="a\u0000b"), dict(topic=""), dict(topic="t" * 201), dict(books=[]), dict(books=["a", "a"]), dict(books=["has space"]),
               dict(books=["x" * 81]), dict(books=[7]), dict(books=[["a"]]), dict(books=[{}]), dict(books=["b"] * 501)]
        for kw in bad:
            with self.assertRaises(KbError, msg=str(kw)):
                self.add(**kw)
        self.assertFalse(os.path.lexists(self.path))


def ENTRY_OF(case):
    return shelfvectors.entry_for(case.mcfg)[1]


class Slugs(unittest.TestCase):
    def test_the_slug_is_lowercase_words_joined_by_single_hyphens(self):
        self.assertEqual(libshelves.slug_for("Card Games & Strategy", "t", set()), "card-games-strategy")
        self.assertEqual(libshelves.slug_for("../../etc/passwd !!", "t", set()), "etc-passwd")
        self.assertEqual(libshelves.slug_for("!!!", "t", set()), "shelf")
        self.assertEqual(libshelves.slug_for("Café au lait", "t", set()), "caf-au-lait")

    def test_a_long_name_is_cut_to_the_store_limit_with_room_for_a_suffix(self):
        slug = libshelves.slug_for("word " * 40, "t", set())
        self.assertLessEqual(len(slug), libshelves.MAX_SLUG - 3)
        self.assertRegex(slug, r"[a-z0-9]+(-[a-z0-9]+)*")

    def test_a_taken_slug_gets_the_next_number_in_order(self):
        taken = {"card"}
        self.assertEqual(libshelves.slug_for("Card", "t", taken), "card-2")
        taken.add("card-2")
        self.assertEqual(libshelves.slug_for("Card", "t", taken), "card-3")

    def test_past_the_bound_the_slug_comes_from_the_topic_and_is_free_and_repeatable(self):
        taken = {"card"} | {f"card-{n}" for n in range(2, 100)}
        slug = libshelves.slug_for("Card", "cribbage", taken)
        self.assertNotIn(slug, taken)
        self.assertLessEqual(len(slug), libshelves.MAX_SLUG)
        self.assertEqual(slug, libshelves.slug_for("Card", "cribbage", taken))
        self.assertNotEqual(slug, libshelves.slug_for("Card", "poker", taken))
        taken.add(slug)
        again = libshelves.slug_for("Card", "cribbage", taken)
        self.assertNotIn(again, taken)

    def test_every_slug_it_makes_passes_the_stores_pattern(self):
        for name in ("A", "x" * 500, "9 lives", "-a-", "A--B"):
            self.assertRegex(libshelves.slug_for(name, "t", set()), r"[a-z0-9][a-z0-9_-]{0,63}")


class SlugsInTheFile(LibCase):
    def test_a_shelf_of_the_system_is_never_the_slug_of_a_made_shelf(self):
        for name, want in (("Holding", "holding-2"), ("Default", "default-2")):
            self.assertEqual(self.add(name=name)["slug"], want)
        self.sql("UPDATE shelves SET slug = 'holding' WHERE slug = 'holding-2'")
        with self.assertRaises(KbError):
            self.rows()

    def test_a_slug_of_the_schema_is_never_made(self):
        row = self.add(name="Lean")
        self.assertEqual(row["slug"], "lean-2")
        self.assertNotIn(row["slug"], self.schema.by_slug)

    def test_the_same_name_twice_makes_two_shelves_with_two_slugs(self):
        self.assertEqual([self.add()["slug"] for _ in range(3)], ["card-games", "card-games-2", "card-games-3"])


class Refused(LibCase):
    def made(self):
        self.add()

    def test_a_slug_of_the_schema_in_the_file_is_refused(self):
        self.made()
        self.sql("UPDATE shelves SET slug = 'lean'")
        with self.assertRaises(KbError):
            self.rows()
        self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.NOT_USABLE))

    def test_a_row_the_engine_would_not_write_is_refused(self):
        for statement in ("UPDATE shelves SET name = 'a\nb'", "UPDATE shelves SET name = '" + "w" * 90 + "'", "UPDATE shelves SET scope = ''", "UPDATE shelves SET books = 'not json'",
                          "UPDATE shelves SET books = '[]'", "UPDATE shelves SET books = '[1]'", "UPDATE shelves SET slug = 'Bad Slug'", "UPDATE shelves SET slug = '" + "a" * 65 + "'",
                          "UPDATE shelves SET vector = x'00'", "UPDATE shelves SET vector = zeroblob(16)", "UPDATE shelves SET made = '" + "m" * 41 + "'"):
            self.setUp()
            self.made()
            self.sql(statement)
            with self.assertRaises(KbError, msg=statement):
                self.rows()
            self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.NOT_USABLE), statement)

    def test_books_that_are_nested_or_not_hashable_are_refused_and_never_stop_the_judge(self):
        for books in ("[[\"a\"]]", "[{}]", "[" * 5000 + "]" * 5000):
            self.setUp()
            self.made()
            self.sql("UPDATE shelves SET books = ?", books)
            with self.assertRaises(KbError, msg=books[:10]):
                self.rows()
            self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.NOT_USABLE))

    def test_a_vector_that_is_not_finite_is_refused(self):
        self.made()
        self.sql("UPDATE shelves SET vector = ?", struct.pack("<4f", 1.0, float("inf"), 1.0, 1.0))
        with self.assertRaises(KbError):
            self.rows()

    def test_a_file_that_is_not_a_database_or_is_damaged_is_refused_and_the_judge_gets_a_fixed_sentence(self):
        for blob in (b"not a database at all" * 50, b""):
            with open(self.path, "wb") as f:
                f.write(blob)
            os.chmod(self.path, 0o600)
            with self.assertRaises(KbError):
                self.rows()
            self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.NOT_USABLE))

    def test_a_truncated_file_is_refused(self):
        self.made()
        data = Path(self.path).read_bytes()
        with open(self.path, "wb") as f:
            f.write(data[: len(data) // 2])
        self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.NOT_USABLE))

    def test_a_link_is_refused_and_never_followed(self):
        self.made()
        real = os.path.join(self.base, "elsewhere.sqlite")
        os.replace(self.path, real)
        os.symlink(real, self.path)
        with self.assertRaises(KbError):
            self.rows()
        self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.NOT_USABLE))

    def test_a_file_others_can_write_is_refused(self):
        self.made()
        for mode in (0o666, 0o662, 0o620):
            os.chmod(self.path, mode)
            with self.assertRaises(KbError, msg=oct(mode)):
                self.rows()
        os.chmod(self.path, 0o600)
        self.assertEqual(len(self.rows()), 1)

    def test_a_file_that_is_not_the_owners_is_refused(self):
        self.made()
        with mock.patch.object(libshelves.os, "getuid", return_value=os.getuid() + 1):
            with self.assertRaises(KbError):
                self.rows()
        self.assertEqual(len(self.rows()), 1)

    def test_a_trigger_a_view_or_another_table_is_refused(self):
        for statement in ("CREATE TRIGGER t AFTER INSERT ON shelves BEGIN SELECT 1; END", "CREATE VIEW v AS SELECT 1", "CREATE TABLE extra (a)"):
            self.setUp()
            self.made()
            self.sql(statement)
            with self.assertRaises(KbError, msg=statement):
                self.rows()

    def test_a_meta_key_the_checker_does_not_know_is_refused(self):
        self.made()
        self.sql("INSERT INTO meta (key, value) VALUES ('extra', 'x')")
        with self.assertRaises(KbError):
            self.rows()

    def test_a_file_made_for_another_model_or_dimension_gives_the_foreign_sentence_and_no_shelves(self):
        self.made()
        for key, value in (("configured", "another-model:7b"), ("dimension", "8"), ("model", "another-model:7b"), ("document_prefix_sha256", "0" * 64)):
            self.sql("UPDATE meta SET value = ? WHERE key = ?", value, key)
            self.assertEqual(libshelves.vectors_or_none(self.root, ENTRY_OF(self), self.schema), ({}, libshelves.FOREIGN), key)
            with self.assertRaises(KbError):
                self.rows()
            self.setUp()
            self.made()

    def test_a_damaged_file_is_never_replaced_by_a_write(self):
        with open(self.path, "wb") as f:
            f.write(b"garbage")
        os.chmod(self.path, 0o600)
        with self.assertRaises(KbError):
            self.add()
        self.assertEqual(Path(self.path).read_bytes(), b"garbage")
        self.assertEqual([n for n in os.listdir(self.root) if n.startswith(libshelves.BUILD_PREFIX)], [])

    def test_a_write_that_dies_leaves_the_old_file_and_no_folder(self):
        self.add()
        before = Path(self.path).read_bytes()
        with mock.patch.object(libshelves.os, "replace", side_effect=OSError("disk")):
            with self.assertRaises(OSError):
                self.add(name="Poker")
        self.assertEqual(Path(self.path).read_bytes(), before)
        self.assertEqual([n for n in os.listdir(self.root) if n.startswith(libshelves.BUILD_PREFIX)], [])

    def test_a_leftover_folder_of_a_killed_write_is_removed_by_the_next(self):
        left = os.path.join(self.root, libshelves.BUILD_PREFIX + "old")
        os.mkdir(left)
        with open(os.path.join(left, "x"), "w") as f:
            f.write("x")
        self.add()
        self.assertFalse(os.path.lexists(left))


class PlaceWithExtra(unittest.TestCase):
    def space(self):
        vectors = {slug: [1.0 if i == n else 0.0 for i in range(DIM)] for n, slug in enumerate(ALL)}
        return shelfmatch.build_space(SCHEMA, vectors)

    def test_with_no_extra_the_answer_is_what_it_was(self):
        space = self.space()
        query = vector_for("pid", 0.8)
        self.assertEqual(shelfmatch.place(space, query, k=3), shelfmatch.place(space, query, k=3, extra=None))
        self.assertEqual(shelfmatch.place(space, query, k=3), shelfmatch.place(space, query, k=3, extra={}))

    def test_a_made_shelf_can_be_the_nearest_home_shelf_and_the_levels_never_hold_it(self):
        space = self.space()
        query = vector_for("pid", 0.8)
        made = [0.0] * DIM
        made[ALL.index("lean")] = 1.0                       # a made shelf at right angles to the text
        got = shelfmatch.place(space, query, k=2, extra={"made-one": made})
        self.assertEqual(got["home"][0][0], "pid")
        near = [0.0] * DIM
        near[ALL.index("pid")] = 0.8
        near[DIM - 1] = 0.6
        got = shelfmatch.place(space, query, k=2, extra={"made-one": near})
        self.assertEqual(got["home"][0][0], "made-one")
        for level in shelfmatch.COARSE:
            self.assertNotIn("made-one", [s for s, _ in got[level]])

    def test_an_extra_with_a_slug_of_the_schema_or_a_wrong_length_is_refused(self):
        space = self.space()
        query = vector_for("pid", 0.8)
        for extra in ({"pid": [1.0] * DIM}, {"made": [1.0, 2.0]}, {"made": [0.0] * DIM}, {7: [1.0] * DIM}, [("made", [1.0] * DIM)]):
            with self.assertRaises(KbError, msg=str(extra)):
                shelfmatch.place(space, query, k=1, extra=extra)


class TheJudge(LibCase):
    """The judgement over the real files: the vectors of the schema that `shelfvectors.build` makes and the file of made shelves."""

    def embed(self, cfg, name, texts, launcher=None, root=None, kind="document"):
        return {"model": MEASURED, "dimension": 4, "vectors": [self.vector for _ in texts]}

    def judged(self, vector):
        self.vector = vector
        store = mock.Mock()
        store.cfg = {"index_root": self.root}
        real = shelfvectors.load
        notes = []
        with mock.patch.object(shelfvectors, "load", side_effect=lambda root, cfg: real(root, cfg, schema_path=self.schema_path)):
            sent = "Title\n\ntext"
            return crawljudge._best(store, self.mcfg, sent, self.embed, notes), notes

    def test_with_no_file_the_best_shelf_is_the_schemas_and_no_note_is_made(self):
        self.build()
        (score, shelf), notes = self.judged([1.0, 0.5, 0.2, 0.1])
        self.assertIn(shelf, self.schema.home)
        self.assertEqual(notes, [])

    def test_a_made_shelf_close_to_the_text_is_the_best_shelf_and_a_far_one_is_not(self):
        self.build()
        (_, schema_best), _ = self.judged([1.0, 0.5, 0.2, 0.1])
        self.add(name="Close One", vector=[1.0, 0.5, 0.2, 0.1])
        (score, shelf), notes = self.judged([1.0, 0.5, 0.2, 0.1])
        self.assertEqual((shelf, notes), ("close-one", []))
        self.assertAlmostEqual(score, 1.0, places=5)
        self.setUp()
        self.build()
        self.add(name="Far One", vector=[-1.0, 0.5, -0.2, 0.1])
        (_, shelf), _ = self.judged([1.0, 0.5, 0.2, 0.1])
        self.assertEqual(shelf, schema_best)

    def test_a_damaged_file_is_left_out_with_a_fixed_note_and_the_verdict_is_the_schemas(self):
        self.build()
        (want_score, want_shelf), _ = self.judged([1.0, 0.5, 0.2, 0.1])
        with open(self.path, "wb") as f:
            f.write(b"junk")
        os.chmod(self.path, 0o600)
        (score, shelf), notes = self.judged([1.0, 0.5, 0.2, 0.1])
        self.assertEqual((shelf, notes), (want_shelf, [libshelves.NOT_USABLE]))
        self.assertAlmostEqual(score, want_score, places=9)

    def test_the_vectors_loader_and_the_proposals_answer_the_same_with_the_file_present_and_absent(self):
        from kb import placement
        self.build()
        before = self.load()
        self.add()
        after = self.load()
        self.assertEqual((before["identity"], before["meta"], before["vectors"]), (after["identity"], after["meta"], after["vectors"]))
        self.assertEqual(list(before["schema"].home), list(after["schema"].home))
        self.assertNotIn("card-games", after["schema"].home)
        self.assertNotIn("libshelves", vars(placement))


class TheJudgeBook(unittest.TestCase):
    def test_a_note_is_logged_once_for_the_book_and_never_stops_the_judgement(self):
        # the log line is checked in test_crawljudge (the record case); here only that the source names the notes
        import inspect
        self.assertIn("notes", inspect.signature(crawljudge._best).parameters)
        self.assertIn("notes", inspect.signature(crawljudge._verdict).parameters)

    def test_the_module_opens_no_model_and_no_network(self):
        for name in ("models", "socket", "urllib", "subprocess", "webclient", "placement"):
            self.assertNotIn(name, vars(libshelves), name)


if __name__ == "__main__":
    unittest.main()
