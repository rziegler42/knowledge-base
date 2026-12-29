"""The trial of the prompt place-2 (`kb/placetrial.py`, Increment D of the plan `2026-12-29-place-a-broad-work-on-a-subfield-shelf`).

The sets are made on a fixture library with proposals from `placement.propose`, answers from `placereview` and moves written as the crawl and `place-apply` write them, and the
models are fake hooks, so nothing here needs a network, a model or a terminal."""
import hashlib
import os
import tempfile
import unittest
from unittest import mock

from kb import KbError, placereview, placetrial
from kb.store import Store

from .test_placereview import ReviewCase
from kb import shelfvectors
from .test_placement import LONG, MEASURED_CHAT, MODEL, cfg_with, entry


class TrialCase(ReviewCase):
    def setUp(self):
        super().setUp()
        self.reader = Store(self.store.cfg, write=False)
        self.outdir = tempfile.mkdtemp(dir=self.base)                      # the fixture's base folder holds the index root and the bulk root, and is neither
        self.assertFalse(placetrial._inside(self.outdir, self.store.cfg["index_root"]) or placetrial._inside(self.outdir, self.store.cfg["bulk_root"]))

    def out(self, name="report.txt"):
        return os.path.join(self.outdir, name)

    def run_trial(self, name, out=None, **kw):
        kw.setdefault("schema_path", self.schema_path)
        kw.setdefault("embed", self.embed)
        kw.setdefault("call", self.call)
        self.embedded, self.prompts = [], []                                   # what the setting up of the fixture sent is not the trial's
        return placetrial.run(kw.pop("store", self.reader), kw.pop("cfg", self.cfg_models), name, self.out() if out is None else out, **kw)

    def moved(self, book, to, via, confirmation=None):
        """Move a book as the crawl (`via` crawl) or `place-apply` (`via` place-apply) records it, on its newest proposal."""
        proposal = self.pick_of(book)
        origin = self.store.read_book(book)["shelf"]
        self.store.set_shelf(book, to)
        fields = {"from": origin, "to": to, "action": "move", "proposal": proposal["at"], "schema_sha256": proposal["schema_sha256"]}
        if via == "crawl":
            fields.update(basis="model-pick", via="crawl", run="r1", plan_digest="0" * 32)
        else:
            fields.update(via="place-apply", confirmation=confirmation, digest="0" * 32)
        self.store.append_event(book, "reshelved", **fields)

    def snapshot(self):
        found = {}
        for top in (self.store.cfg["bulk_root"], self.store.cfg["index_root"]):
            for folder, _, files in os.walk(top):
                for name in files:
                    path = os.path.join(folder, name)
                    with open(path, "rb") as f:
                        found[path] = hashlib.sha256(f.read()).hexdigest()
        return found


class NoneSet(TrialCase):
    def test_the_books_answered_none_are_the_set_with_typed_and_accepted_told_apart(self):
        typed, _ = self.proposed("Book typed", answer="1: x.")
        taken, _ = self.proposed("Book taken", answer="none: Nothing fits.")
        shelf, _ = self.proposed("Book shelf", answer="1: x.")
        old, _ = self.proposed("Book old", answer="1: x.")
        self.session(["none"], book_ids=[typed])
        self.session(["ok"], book_ids=[shelf])
        self.session(["none"], book_ids=[old])
        self.answers["Book old"] = "I cannot tell"                                 # the newer proposal is malformed, so accept-picks leaves it unanswered
        with mock.patch("kb.store.now", return_value="2099-01-01T00:00:00+00:00"):   # a later time than the first: times are kept to the second
            self.propose(book_ids=[old], again=True)                               # a newer proposal, not answered: its newest answer is to the old one
        text, digest, _, _ = placereview.accept_preview(self.store, schema_path=self.schema_path)
        placereview.accept_picks(self.store, digest, schema_path=self.schema_path, is_tty=lambda: True, say=lambda t: None)
        chosen = placetrial.choose(self.reader, "none", self.schema_path)
        self.assertEqual(chosen["books"], sorted([typed, taken, old]))             # old: its newest answer is none, though a newer proposal came after it
        self.assertEqual(chosen["how"], {typed: "typed", taken: "accept-picks", old: "typed"})
        self.assertEqual((chosen["population"], chosen["seed"]), (3, None))

    def test_a_none_whose_card_changed_since_is_still_in_the_set(self):
        book, version = self.proposed("Book a", answer="none: no.")
        self.session(["ok"], book_ids=[book])
        placereview_card = __import__("kb.card", fromlist=["card"])
        placereview_card.file(self.store, placereview_card.make(self.store, book, version, model=dict(__import__("copy").deepcopy(MODEL), summary=LONG + " changed", topics=["t"]), records=[]))
        self.assertEqual(placereview.state_of(self.store, book, *shelfvectors._read_schema(self.schema_path))[0], "stale")
        self.assertEqual(placetrial.choose(self.reader, "none", self.schema_path)["books"], [book])

    def test_a_book_no_longer_on_default_is_not_in_the_set(self):
        book, _ = self.proposed("Book a", answer="none: no.")
        self.session(["ok"], book_ids=[book])
        self.store.set_shelf(book, "gene-editing")
        self.assertEqual(placetrial.choose(self.reader, "none", self.schema_path)["books"], [])


class PlacedSet(TrialCase):
    def setUp(self):
        super().setUp()
        self.crawl, _ = self.proposed("Book crawl", answer="2: x.")
        self.typed, _ = self.proposed("Book typed", answer="2: x.")
        self.taken, _ = self.proposed("Book taken", answer="2: x.")
        self.other, _ = self.proposed("Book other", answer="2: x.")
        self.gone, _ = self.proposed("Book gone", answer="2: x.")
        pick = {b: self.pick_of(b)["answer"]["chosen"] for b in (self.crawl, self.typed, self.taken, self.other, self.gone)}
        self.moved(self.crawl, pick[self.crawl], "crawl")
        self.session(["ok"], book_ids=[self.typed])
        self.moved(self.typed, pick[self.typed], "place-apply", self.confirmations(self.typed)[-1]["at"])
        text, digest, _, _ = placereview.accept_preview(self.store, schema_path=self.schema_path)
        placereview.accept_picks(self.store, digest, schema_path=self.schema_path, is_tty=lambda: True, say=lambda t: None, )
        self.moved(self.taken, pick[self.taken], "place-apply", self.confirmations(self.taken)[-1]["at"])
        another = next(s for s in self.pick_of(self.other)["order"] if s != pick[self.other])
        self.store.append_event(self.other, "placement_confirmed", proposal=self.pick_of(self.other)["at"], answer="3", result={"kind": "shelf", "shelf": another, "words": None},
                                equals_pick=False, generation=1, version=1, text_sha256="x", schema_sha256="x")
        self.moved(self.other, another, "place-apply", self.confirmations(self.other)[-1]["at"])     # the owner chose another shelf than the pick: not in the set
        self.moved(self.gone, pick[self.gone], "crawl")
        self.store.set_shelf(self.gone, "handicrafts")                              # moved on afterwards by hand: not on the shelf its move went to

    def test_the_books_moved_on_the_models_pick_are_drawn_with_how_each_was_moved(self):
        chosen = placetrial.choose(self.reader, "placed", self.schema_path)
        self.assertEqual(chosen["books"], sorted([self.crawl, self.typed, self.taken]))
        self.assertEqual(chosen["how"], {self.crawl: "crawl", self.typed: "owner answer equal to the pick", self.taken: "accept-picks"})
        self.assertEqual((chosen["population"], chosen["seed"]), (3, placetrial.SEED))

    def test_the_draw_is_the_same_each_time_and_holds_at_most_the_sample(self):
        with mock.patch.object(placetrial, "SAMPLE", 2):
            first = placetrial.choose(self.reader, "placed", self.schema_path)
            second = placetrial.choose(self.reader, "placed", self.schema_path)
        self.assertEqual(first, second)
        self.assertEqual((len(first["books"]), first["population"]), (2, 3))
        self.assertTrue(set(first["books"]) <= {self.crawl, self.typed, self.taken})

    def test_a_place_2_move_is_not_drawn(self):
        book, _ = self.book_with("Book two", target="gene-editing")
        self.answers["Book two"] = "2: x."
        self.propose(prompt="place-2", book_ids=[book])
        self.moved(book, self.pick_of(book)["answer"]["chosen"], "crawl")
        self.assertNotIn(book, placetrial.choose(self.reader, "placed", self.schema_path)["books"])


class Report(TrialCase):
    def test_the_report_names_each_book_with_what_was_offered_and_picked_and_the_set_and_seed(self):
        a, _ = self.proposed("Book a", answer="none: no.")
        b, _ = self.proposed("Book b", answer="none: no.")
        self.session(["ok", "ok"], book_ids=[a, b])
        self.answers["Book a"] = "B: It is a general work."
        self.answers["Book b"] = "none: Still nothing."
        got = self.run_trial("none")
        with open(got["report"], "rb") as f:
            data = f.read()
        self.assertEqual(got["sha256"], hashlib.sha256(data).hexdigest())
        text = data.decode()
        self.assertEqual(got["asked"], sorted([a, b]))
        self.assertEqual(got["kinds"], {"shelf": 0, "subfield": 1, "none": 1, "malformed": 0, "error": 0})
        self.assertIn("set: none", text)
        self.assertIn("population: 2 books", text)
        self.assertIn("prompt place-2", text)
        self.assertIn("[1 of 2] book %s" % min(a, b), text)
        self.assertIn("current answer: none, typed", text)
        self.assertRegex(text, r"(?m)^pick: B\. .* \(a subfield\)$")
        self.assertIn("reason: It is a general work.", text)
        self.assertIn("subfields offered:\n  A. ", text)
        self.assertIn("the books to ask, by their current answer: typed 2", text)
        self.assertRegex(text, r"(?m)^  1\. .* \| closeness \d\.\d{3}$")
        self.assertRegex(text, r"(?m)^  A\. .* \| closeness \d\.\d{3}$")
        self.assertRegex(text, r"(?m)^nearest shelf closeness: \d\.\d{3}")
        self.assertRegex(text, r"(?m)^books under 0\.45 to every shelf offered: \d+, of which given a subfield: \d+$")
        self.assertNotIn("picks that differ", text)
        self.assertEqual(oct(os.stat(got["report"]).st_mode & 0o777), oct(0o600))
        self.assertEqual(len(self.prompts), 2)
        self.assertTrue(all("Broader fields:" in p["prompt"] for p in self.prompts))          # asked with place-2

    def test_the_placed_report_says_the_seed_and_the_shelf_and_how_it_was_moved(self):
        book, _ = self.proposed("Book a", answer="2: x.")
        self.moved(book, self.pick_of(book)["answer"]["chosen"], "crawl")
        with open(self.run_trial("placed")["report"]) as f:
            text = f.read()
        self.assertIn("population: 1 books; drawn: 1 with the seed %d" % placetrial.SEED, text)
        self.assertRegex(text, r"current answer: .* > .*, moved by crawl")
        self.assertIn("the books to ask, by what moved them: crawl 1", text)
        self.assertRegex(text, r"(?m)^pick differs from the book's shelf: (yes|no)$")
        self.assertRegex(text, r"(?m)^picks that differ from the book's shelf: a shelf \d+, a subfield 0$")

    def test_a_title_and_a_reason_with_escapes_or_line_breaks_are_cleaned(self):
        book, _ = self.proposed("Book a\x1b]0;title\x07\nshelves offered: forged", answer="none: no.")
        self.session(["none"], book_ids=[book])
        self.answers["Book a"] = "1: Fine\x1b[31m red\nreason: forged line"
        got = self.run_trial("none")
        with open(got["report"]) as f:
            text = f.read()
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\x07", text)
        self.assertNotRegex(text, r"(?m)^reason: forged line")
        self.assertRegex(text, r"(?m)^engine note \(not the model's words\): ")           # the reply is not readable: the line under it is the engine's, and says so
        self.assertNotRegex(text, r"(?m)^reason: ")
        self.assertEqual(len(__import__("re").findall(r"(?m)^shelves offered:", text)), 1)

    def test_the_closeness_bar_counts_the_books_far_from_every_shelf_and_their_subfield_picks(self):
        a, _ = self.proposed("Book a", answer="none: no.")
        b, _ = self.proposed("Book b", answer="none: no.")
        self.session(["ok", "ok"], book_ids=[a, b])
        self.answers["Book a"] = "B: broad."
        self.answers["Book b"] = "1: x."
        real = placetrial.shelfmatch.place

        def far(space, vector, k):
            placed = real(space, vector, k=k)
            return dict(placed, home=[(slug, 0.3) for slug, _ in placed["home"]])
        with mock.patch.object(placetrial.shelfmatch, "place", far):
            got = self.run_trial("none")
        with open(got["report"]) as f:
            text = f.read()
        self.assertIn("books under 0.45 to every shelf offered: 2, of which given a subfield: 1", text)
        self.assertEqual(text.count("(under 0.45 to every shelf offered)"), 2)

    def test_it_stops_after_five_failed_calls_in_a_row_and_says_so(self):
        books = []
        for i in range(7):
            book, _ = self.proposed("Book %d" % i, answer="none: no.")
            books.append(book)
        self.session(["ok"] * 7, book_ids=books)
        for i in range(7):
            self.answers["Book %d" % i] = KbError("down")
        got = self.run_trial("none")
        self.assertTrue(got["stopped"])
        self.assertEqual((len(got["asked"]), len(self.prompts)), (5, 5))
        with open(got["report"]) as f:
            self.assertIn("stopped after 5 failed calls in a row: 5 of 7 books asked", f.read())

    def test_a_book_left_out_for_its_text_is_named(self):
        a, _ = self.proposed("Book a", answer="none: no.")
        b, vb = self.proposed("Book b", answer="none: no.")
        self.session(["ok", "ok"], book_ids=[a, b])
        made = __import__("kb.card", fromlist=["card"])
        made.file(self.store, made.make(self.store, b, vb, model=dict(__import__("copy").deepcopy(MODEL), summary="short", topics=["t"]), records=[]))   # too little text now
        text = self.run_trial("none", check=True)
        self.assertIn("left out: %s" % b, text)
        self.assertRegex(text, r"(?m)^left out, by reason: .+ 1$")

    def test_an_error_of_the_chat_model_is_reported_and_the_run_goes_on(self):
        a, _ = self.proposed("Book a", answer="none: no.")
        b, _ = self.proposed("Book b", answer="none: no.")
        self.session(["ok", "ok"], book_ids=[a, b])
        self.answers["Book a"] = KbError("the call ran past its time limit")
        self.answers["Book b"] = "1: x."
        got = self.run_trial("none")
        self.assertEqual((got["kinds"]["error"], got["kinds"]["shelf"]), (1, 1))


class WritesNothing(TrialCase):
    def setUp(self):
        super().setUp()
        self.book, _ = self.proposed("Book a", answer="none: no.")
        self.session(["ok"], book_ids=[self.book])

    def test_the_library_is_byte_for_byte_the_same_after_a_run(self):
        before = self.snapshot()
        self.run_trial("none")
        self.assertEqual(self.snapshot(), before)

    def test_a_store_opened_for_writing_is_refused(self):
        with self.assertRaisesRegex(KbError, "read only"):
            self.run_trial("none", store=self.store)
        self.assertEqual((self.embedded, self.prompts), ([], []))

    def test_check_names_the_books_and_sends_and_writes_nothing(self):
        text = self.run_trial("none", check=True)
        self.assertIn("  %s" % self.book, text)
        self.assertIn("in the clear", text)
        self.assertEqual((self.embedded, self.prompts), ([], []))
        self.assertFalse(os.path.lexists(self.out()))

    def test_the_report_path_is_refused_inside_either_root_through_a_link_when_it_is_there_or_a_link(self):
        index_root, bulk_root = self.store.cfg["index_root"], self.store.cfg["bulk_root"]
        linked = os.path.join(self.outdir, "linked")
        os.symlink(index_root, linked)
        there = self.out("there.txt")
        open(there, "w").close()
        link = self.out("link.txt")
        os.symlink(os.path.join(self.outdir, "elsewhere.txt"), link)
        for path, why in ((os.path.join(index_root, "r.txt"), "index root"), (os.path.join(bulk_root, "r.txt"), "index root"),
                          (os.path.join(linked, "r.txt"), "index root"), (there, "there already"), (link, "there already"),
                          (os.path.join(self.outdir, "no-folder", "r.txt"), "folder is not there"), ("", "needs a path")):
            with self.subTest(path=path):
                with self.assertRaisesRegex(KbError, why):
                    self.run_trial("none", out=path)
                with self.assertRaisesRegex(KbError, why):
                    self.run_trial("none", out=path, check=True)
                self.assertEqual((self.embedded, self.prompts), ([], []))
        self.assertFalse(os.path.lexists(os.path.join(self.outdir, "elsewhere.txt")))

    def test_another_spelling_of_a_root_is_refused(self):
        bulk_root = self.store.cfg["bulk_root"]
        swapped = bulk_root.swapcase()
        if not os.path.isdir(swapped) or os.path.samefile(swapped, bulk_root) is False:
            self.skipTest("this volume tells letter cases apart")
        with self.assertRaisesRegex(KbError, "index root"):
            self.run_trial("none", out=os.path.join(swapped, "r.txt"))

    def test_a_damaged_move_line_does_not_stop_the_choice(self):
        self.store.append_event(self.book, "reshelved", to="gene-editing", proposal=["not", "a", "time"])
        self.store.set_shelf(self.book, "gene-editing")
        self.assertEqual(placetrial.choose(self.reader, "placed", self.schema_path)["books"], [])

    def test_an_empty_set_and_an_unknown_set_are_refused(self):
        with self.assertRaisesRegex(KbError, "holds no book"):
            self.run_trial("placed")
        with self.assertRaisesRegex(KbError, "one of"):
            self.run_trial("all")


class FixedModels(TrialCase):
    def setUp(self):
        super().setUp()
        self.book, _ = self.proposed("Book a", answer="none: no.")
        self.session(["ok"], book_ids=[self.book])
        self.embedded, self.prompts = [], []

    def test_an_entry_that_is_not_the_measured_one_is_refused_before_anything_is_sent(self):
        with self.assertRaisesRegex(KbError, "measured"):
            self.run_trial("none", cfg=cfg_with(chat=entry(model="gpt-oss:20b", thinking="off")))
        self.assertEqual((self.embedded, self.prompts), ([], []))

    def test_a_chat_model_reported_as_another_writes_no_report(self):
        self.chat_model = "other:1b"
        with self.assertRaisesRegex(KbError, "not the measured one"):
            self.run_trial("none")
        self.assertFalse(os.path.lexists(self.out()))
        self.assertEqual(MEASURED_CHAT, "gemma4:12b")

    def test_an_embedding_model_reported_as_another_writes_no_report(self):
        self.embed_model = "other-embed"
        with self.assertRaisesRegex(KbError, "not the measured one"):
            self.run_trial("none")
        self.assertFalse(os.path.lexists(self.out()))


if __name__ == "__main__":
    unittest.main()
