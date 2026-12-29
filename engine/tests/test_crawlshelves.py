"""The crawl step that makes the shelves that are due (`kb/crawlshelves.py`; Increment H of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

Every test runs on a temporary library. The inputs of the step (the books on `holding`, the vectors of the shelves, the ended topics) are replaced by a fake that gives crafted data, and the naming model and the
embedding are fakes; none opens a model or a network. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlshelves`."""
import datetime
import json
import os
import threading
import types
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401
from engine.tests.test_crawljudge import NOW, TOPIC
from engine.tests.test_shelfapply import GOOD, Case, embed_fn

from kb import KbError, agenttopics, catalog, crawllog, crawlplan, crawlrun, crawlshelves, libshelves, shelfmake, shelfname

LOG_DAY = NOW.astimezone(datetime.timezone.utc).strftime("%Y-%m-%d")


class StepCase(Case):
    def setUp(self):
        super().setUp()
        self.log = crawllog.Log(self.index, "run-1", clock=lambda: NOW)
        self.plan = crawlplan.defaults()
        self.books = []
        self.shelves = {}
        self.ended = set()
        self.chat = lambda prompt: GOOD

    def make_books(self, n=3, topic=TOPIC):
        books = [self.on_holding(topic=topic) for _ in range(n)]
        self.books += books
        return books

    def ctx(self, **extra):
        values = dict(cfg=self.cfg, index_root=self.index, plan=self.plan, log=self.log, clock=lambda: NOW, run="run-1", deadline=None, plan_digest="a" * 64, steps={}, tripped=False)
        values.update(extra)
        return types.SimpleNamespace(**values)

    def gather(self, library, ctx, embed=None):
        rows = [dict(self.row(b), judged=getattr(self, "judged", {}).get(b)) for b in self.books if self.shelf_of(b) == "holding"]
        return {"rows": rows, "shelves": dict(self.shelves), "topics": dict(getattr(self, "topics", {})), "ended": set(self.ended), "schema": self.schema, "notes": []}

    def step(self, **extra):
        parts = dict(open_store=lambda: self.store, inputs=self.gather, chat=lambda cfg, stopped=None: self.chat, embed=embed_fn)
        parts.update(extra)
        return crawlshelves.make_step(**parts)

    def lines(self):
        path = os.path.join(self.index, "crawl", "log", "crawl-%s.jsonl" % LOG_DAY)
        if not os.path.exists(path):
            return []
        with open(path) as f:
            return [json.loads(line) for line in f if line.strip()]

    def shelf_lines(self):
        return [line for line in self.lines() if line["step"] == "shelf"]


class Makes(StepCase):
    def test_a_group_on_holding_gets_its_shelf_and_the_books_move_and_one_line_says_so(self):
        books = self.make_books(3)
        self.step()(self.ctx())
        (shelf,) = self.made()
        self.assertEqual([self.shelf_of(b) for b in books], [shelf["slug"]] * 3)
        (line,) = self.shelf_lines()
        self.assertEqual((line["outcome"], line["n"]), ("ok", 1))
        self.assertIn("made 1", line["reason"])
        self.assertIn("moved 3", line["reason"])

    def test_the_line_holds_counts_and_no_text_of_a_page_a_topic_or_a_name(self):
        self.make_books(3)
        self.step()(self.ctx())
        text = json.dumps(self.shelf_lines())
        for word in ("cribbage", "Cribbage", "A page about", TOPIC):
            self.assertNotIn(word, text)

    def test_a_second_run_makes_no_second_shelf_and_writes_no_line(self):
        self.make_books(3)
        self.step()(self.ctx())
        self.step()(self.ctx())
        self.assertEqual((len(self.made()), len(self.shelf_lines())), (1, 1))

    def test_with_nothing_on_holding_and_no_file_nothing_is_written(self):
        self.books = []
        self.step()(self.ctx())
        self.assertEqual((self.shelf_lines(), os.path.exists(libshelves.path_of(self.index))), ([], False))

    def test_with_no_model_set_the_shelf_is_named_from_the_topics_own_text(self):
        self.make_books(3)
        self.step(chat=lambda cfg, stopped=None: None)(self.ctx())
        self.assertEqual([s["name"] for s in self.made()], [TOPIC])

    def test_a_book_of_a_seed_topic_kept_by_a_made_shelf_goes_to_it_and_never_makes_one(self):
        self.make_books(3)
        self.step()(self.ctx())
        (shelf,) = self.made()
        self.shelves = {shelf["slug"]: [-x for x in shelf["vector"]]}               # far from the book: its new score would never reach shelf_near
        self.topics = {shelf["slug"]: shelf["topic"]}
        seed = self.make_books(1, topic="A seed topic")
        self.judged = {seed[0]: shelf["slug"]}
        self.plan["shelf_wait_days"] = 1e-9                                         # by its wait it would found a shelf, if it were grouped
        self.step()(self.ctx())
        self.assertEqual((self.shelf_of(seed[0]), len(self.made())), (shelf["slug"], 1))

    def test_a_later_book_of_a_topic_with_a_shelf_goes_to_it_and_makes_no_second(self):
        self.make_books(3)
        self.step()(self.ctx())
        (shelf,) = self.made()
        self.shelves = {shelf["slug"]: [-x for x in shelf["vector"]]}               # the fixture's books all have one vector: the shelf is put as far from the book as it can be
        self.topics = {shelf["slug"]: shelf["topic"]}
        later = self.make_books(1)
        self.plan["shelf_wait_days"] = 1e-9                                         # it would make a shelf of its own by its wait
        self.step()(self.ctx())
        self.assertEqual((self.shelf_of(later[0]), len(self.made())), (shelf["slug"], 1))


class Limits(StepCase):
    def groups(self):
        self.make_books(3, topic="Cribbage scoring")
        self.make_books(3, topic="Gardening in clay")

    def test_the_stop_file_is_looked_at_between_shelves(self):
        self.groups()
        stop = os.path.join(self.index, "crawl.stop")

        def chat(prompt):
            open(stop, "w").close()
            return GOOD

        self.chat = chat
        self.step()(self.ctx())
        self.assertEqual(len(self.made()), 1)
        (line,) = self.shelf_lines()
        self.assertIn("stopped", line["reason"])

    def test_the_most_shelves_of_a_run_are_made_and_the_rest_wait_for_the_next(self):
        self.groups()
        with mock.patch.object(crawlshelves, "MAX_MAKE", 1):
            self.step()(self.ctx())
        self.assertEqual(len(self.made()), 1)
        self.step()(self.ctx())
        self.assertEqual(len(self.made()), 2)

    def test_the_bound_is_for_the_run_and_not_for_each_call_of_the_step(self):
        self.groups()
        ctx = self.ctx()
        with mock.patch.object(crawlshelves, "MAX_MAKE", 1):
            self.step()(ctx)
            self.step()(ctx)                                                          # the chain runs the step twice in a run, with one context
        self.assertEqual(len(self.made()), 1)
        with mock.patch.object(crawlshelves, "MAX_MAKE", 1):
            self.step()(self.ctx())                                                   # the next run has a context of its own
        self.assertEqual(len(self.made()), 2)

    def test_a_spent_time_budget_makes_none(self):
        self.groups()
        past = NOW - datetime.timedelta(seconds=1)
        self.step()(self.ctx(deadline=past))
        self.assertEqual(self.made() if os.path.exists(libshelves.path_of(self.index)) else [], [])

    def test_a_stop_file_before_the_step_makes_none(self):
        self.groups()
        open(os.path.join(self.index, "crawl.stop"), "w").close()
        self.step()(self.ctx())
        self.assertFalse(os.path.exists(libshelves.path_of(self.index)))


class Failures(StepCase):
    def test_a_naming_entry_that_cannot_be_asked_gives_the_fallback_and_the_shelf_is_still_made(self):
        self.make_books(3)

        def refused(cfg, stopped=None):
            raise KbError("model work is off")

        self.step(chat=refused)(self.ctx())
        self.assertEqual([s["name"] for s in self.made()], [TOPIC])

    def test_a_plan_that_refuses_its_input_is_said_and_the_run_goes_on(self):
        self.make_books(3)
        with mock.patch.object(shelfmake, "plan", side_effect=KbError("a vector has another length")):
            self.step()(self.ctx())
        (line,) = self.shelf_lines()
        self.assertEqual(line["outcome"], "skipped")
        self.assertNotIn("another length", json.dumps(line))
        self.assertFalse(os.path.exists(libshelves.path_of(self.index)))

    def test_inputs_that_cannot_be_read_are_said_in_a_fixed_sentence_and_nothing_is_changed(self):
        books = self.make_books(3)

        def down(library, ctx, embed=None):
            raise KbError("the server at 10.0.0.9 refused")

        self.step(inputs=down)(self.ctx())
        (line,) = self.shelf_lines()
        self.assertEqual(line["outcome"], "skipped")
        self.assertNotIn("10.0.0.9", json.dumps(line))
        self.assertEqual([self.shelf_of(b) for b in books], ["holding"] * 3)

    def test_a_naming_model_that_fails_is_counted_and_nothing_is_made(self):
        books = self.make_books(3)

        def down(prompt):
            raise KbError("the server is down")

        self.chat = down
        self.step()(self.ctx())
        (line,) = self.shelf_lines()
        self.assertEqual(line["outcome"], "failed")
        self.assertIn("naming failed 1", line["reason"])
        self.assertEqual([self.shelf_of(b) for b in books], ["holding"] * 3)

    def test_a_file_of_shelves_that_cannot_be_used_is_said_and_no_shelf_is_made(self):
        books = self.make_books(3)
        with open(libshelves.path_of(self.index), "w") as f:
            f.write("not a database")
        self.step()(self.ctx())
        (line,) = self.shelf_lines()
        self.assertEqual(line["outcome"], "failed")
        self.assertIn("cannot be used", line["reason"])
        self.assertEqual([self.shelf_of(b) for b in books], ["holding"] * 3)

    def test_a_move_that_the_catalog_refuses_does_not_end_the_run(self):
        books = self.make_books(3)

        def busy(store, cfg, schema, planned, rows, **kw):
            raise KbError("the catalog is being written by another process (detail)")

        self.step(apply=busy)(self.ctx())
        (line,) = self.shelf_lines()
        self.assertEqual(line["outcome"], "failed")
        self.assertNotIn("detail", json.dumps(line))
        self.assertEqual([self.shelf_of(b) for b in books], ["holding"] * 3)

    def test_a_library_that_cannot_be_opened_does_not_end_the_run(self):
        def closed():
            raise KbError("the library cannot be opened")

        self.step(open_store=closed)(self.ctx())
        (line,) = self.shelf_lines()
        self.assertEqual(line["outcome"], "skipped")

    def test_the_catalog_lock_is_not_held_while_the_shelves_are_made(self):
        self.make_books(3)
        free = []

        def run(store, cfg, schema, planned, rows, **kw):
            def probe():
                with catalog.lock(self.index):
                    free.append(True)

            thread = threading.Thread(target=probe, daemon=True)
            thread.start()
            thread.join(5)
            return {"made": [], "moved": [], "recorded": [], "assigned": [], "not_ready": [], "skipped": [], "naming_failed": 0, "embed_failed": False, "stopped": False, "problem": None}

        self.step(apply=run)(self.ctx())
        self.assertEqual(free, [True])

    def report(self, **counts):
        base = {"made": [], "moved": [], "recorded": [], "assigned": [], "not_ready": [], "skipped": [], "naming_failed": 0, "embed_failed": False, "stopped": False, "problem": None}
        base.update(counts)
        return lambda store, cfg, schema, planned, rows, **kw: base

    def test_a_pass_where_books_only_wait_writes_no_line(self):
        # plan `2026-12-29-fix-five-small-crawl-faults-in-one-approval`, increment B: books waiting for more of their topic are no event
        self.make_books(1)
        self.step(apply=self.report(not_ready=["a", "b"]))(self.ctx())
        self.assertEqual(self.shelf_lines(), [])

    def test_a_pass_with_an_event_still_says_how_many_books_wait(self):
        self.make_books(1)
        self.step(apply=self.report(moved=["a"], not_ready=["b", "c"]))(self.ctx())
        (line,) = self.shelf_lines()
        self.assertIn("waiting 2", line["reason"])


class InTheChain(unittest.TestCase):
    def test_the_step_runs_after_the_move_so_that_a_book_is_ended_before_it_is_moved(self):
        seen = []
        names = ("stale", "lists", "reconcile", "scan", "convert", "judge", "cards", "move", "shelves", "refill", "fetch", "idle")
        parts = {name: (lambda ctx, name=name: seen.append(name)) for name in names}
        steps = crawlrun.default_steps(parts)
        ctx = types.SimpleNamespace(index_root="/nonexistent-index-root", clock=lambda: NOW, deadline=None)
        steps["earlier_work"](ctx)
        self.assertEqual(seen, ["reconcile", "scan", "convert", "judge", "cards", "move", "shelves"])

    def test_the_log_has_a_step_called_shelf(self):
        self.assertIn("shelf", crawllog.STEPS)


class Real(StepCase):
    def test_the_default_inputs_read_the_ended_topics_the_shelf_vectors_and_the_books_on_holding(self):
        with mock.patch.object(shelfmake, "ended_topics", return_value=({agenttopics.key_of(TOPIC)}, None)) as ended, \
                mock.patch.object(shelfmake, "shelf_vectors", return_value=({}, {"made-shelf": "cribbage"}, None)) as vectors, \
                mock.patch.object(shelfmake, "holding_books", return_value=([], [], False)) as holding, \
                mock.patch.object(crawlshelves.shelfvectors, "load", return_value={"schema": self.schema, "vectors": {}}):
            got = crawlshelves.gather(self.store, self.ctx(), embed=embed_fn)
        self.assertEqual((got["rows"], got["shelves"], got["topics"], got["ended"], got["schema"]), ([], {}, {"made-shelf": "cribbage"}, {agenttopics.key_of(TOPIC)}, self.schema))
        for called in (ended, vectors, holding):
            self.assertEqual(called.call_count, 1)
        self.assertIsNotNone(shelfname)

    def test_the_two_passes_of_a_run_share_the_vectors_of_the_books_on_holding(self):
        ctx = self.ctx()
        with mock.patch.object(shelfmake, "ended_topics", return_value=(set(), None)), \
                mock.patch.object(shelfmake, "shelf_vectors", return_value=({}, {}, None)), \
                mock.patch.object(shelfmake, "holding_books", return_value=([], [], False)) as holding, \
                mock.patch.object(crawlshelves.shelfvectors, "load", return_value={"schema": self.schema, "vectors": {}}):
            crawlshelves.gather(self.store, ctx, embed=embed_fn)
            crawlshelves.gather(self.store, ctx, embed=embed_fn)
        first, second = (c.kwargs["known"] for c in holding.call_args_list)
        self.assertIsInstance(first, dict)
        self.assertIs(first, second)


if __name__ == "__main__":
    unittest.main()
