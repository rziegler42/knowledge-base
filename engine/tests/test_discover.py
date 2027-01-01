"""The refill of the candidate queue (`kb/discover.py`; `docs/specs/population.md`, "Discovery"), and the command that shows what it would do.

No test opens a socket, starts a process or reads the owner's library or config: the sources are fakes or the real source modules with a fake
`get`, the clock and the sleep are fakes, the queue and every file are in a temporary folder, and the command runs in this process against a
config folder that the test makes."""

import contextlib
import io
import json
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from engine.tests import ENGINE_DIR
from engine.tests.test_srcopenalex import fixture as openalex_fixture
from engine.tests.test_srcopenalex import ok

from kb import KbError, __main__ as cli, agenttopics, crawlqueries, crawlqueue, crawltopics, discover, srcarxiv, srcgithub, srclangsearch, srcopenalex, topiccursor

NOW = "2026-11-16T10:00:00Z"
LATER = "2026-11-17T10:00:00Z"
FIXTURES = Path(ENGINE_DIR) / "tests" / "fixtures" / "crawl"
TOPICS = [("Control theory", 10, "core"), ("Signal processing", 10, "core"), ("Category theory", 5, "exploratory"), ("SystemVerilog", 1, "low")]
HOSTS = lambda host: ".".join(host.split(".")[-2:])  # noqa: E731  a stand-in for webaddr.site_of
KW = {"canon_address": lambda a: a, "site_of": HOSTS}


def candidate(address, source="openalex", **kw):
    return dict({"address": address, "source": source, "found_from": "q", "depth": 0}, **kw)


class Source:
    """A fake source: `search` answers from a function of the query, and every call is kept."""

    def __init__(self, name, rows=None, refuse=None, for_day=True):
        self.name, self.rows, self.refuse, self.for_day = name, rows or (lambda q: []), refuse, for_day
        self.searches, self.wanders, self.pages = [], [], []

    def search(self, query, get, limit, *more, page=1):
        self.searches.append((query, limit))
        self.pages.append((query, page))
        if self.refuse:
            raise srcopenalex.SourceRefused(self.refuse, for_day=self.for_day)
        return {"candidates": [dict(c, found_from=query) for c in self.rows(query)], "rejected": []}

    def wander(self, kept, get, per_work, max_depth, seen=()):
        self.wanders.append((list(kept), per_work, max_depth, set(seen)))
        return {"candidates": [], "rejected": []}


def rows_for(source, n=3):
    def rows(query):
        stem = "".join(c for c in query.lower() if c.isalnum())
        return [candidate(f"https://{source}.example.org/{stem}/{i}", "web-search" if source == "web" else source) for i in range(n)]
    return rows


class Clock:
    def __init__(self):
        self.now, self.slept = 1000.0, []

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


class Log:
    def __init__(self):
        self.lines = []

    def __call__(self, step, outcome, **fields):
        self.lines.append((step, outcome, fields))

    def of(self, step, outcome=None):
        return [f for s, o, f in self.lines if s == step and (outcome is None or o == outcome)]


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.conn = crawlqueue.connect(self.tmp.name)
        self.addCleanup(self.conn.close)
        self.clock = Clock()
        self.log = Log()

    def sources(self, openalex=None, arxiv=None, wikipedia=None):
        return {"openalex": openalex or Source("openalex", rows_for("openalex")), "arxiv": arxiv or Source("arxiv", rows_for("arxiv")),
                "wikipedia": wikipedia or Source("wikipedia", rows_for("wikipedia"))}

    def crowded(self, total, name="openalex", extra=5):
        """A source that, on its first answer, finds the queue filled to `total` by another writer, and then gives new rows."""
        done = []

        def rows(query):
            if not done:
                done.append(1)
                for i in range(total):
                    crawlqueue.enqueue(self.conn, candidate(f"https://writer{i}.example.net/x"), limits={"queued_total": 10**6, "queued_per_domain": 10**6},
                                       now=NOW, **KW)
            return [candidate(f"https://{name}.example.org/new{i}") for i in range(extra)]

        return Source(name, rows)

    def fill(self, plan=None, topics=None, now=NOW, sources=None, **kw):
        kw.setdefault("get", lambda url, headers=None, timeout=None: (_ for _ in ()).throw(AssertionError("a real request")))
        kw.setdefault("clock", self.clock)
        kw.setdefault("sleep", self.clock.sleep)
        kw.setdefault("log", self.log)
        return discover.fill(self.conn, plan or {}, TOPICS if topics is None else topics, now=now,
                             sources=self.sources() if sources is None else sources, **KW, **kw)

    def rows(self, where=""):
        self.conn.row_factory = None
        return self.conn.execute(f"SELECT address, source, topic, weight, depth, found_from, status, reason FROM candidates {where} ORDER BY id").fetchall()

    def counters(self):
        return dict(((d, k), n) for d, k, n in self.conn.execute("SELECT day, key, n FROM counters"))

    def drain(self):
        """The queued rows taken, as fetches would take them: a later refill finds the queue low and has room under `queue_high`."""
        self.conn.execute("UPDATE candidates SET status = 'failed' WHERE status = 'queued'")
        self.conn.commit()


class PlanTest(unittest.TestCase):
    def test_every_key_has_the_default_the_spec_gives(self):
        self.assertEqual(discover.normalize_plan({}), {
            "queued_total": 20000, "queued_per_domain": 50, "site_backlog": 40, "queue_low": 10, "queries_per_topic": 3,
            "queue_high": 30, "max_pages": 5, "seed_share": 0.2,
            "wander_share": 0.2, "wander_depth": 2, "wander_per_work": 5, "openalex": True, "openalex_key": False, "arxiv": True, "wikipedia": True,
            "web_search": False, "web_search_engine": "duckduckgo", "gap_openalex_s": 1, "gap_arxiv_s": 3, "gap_wikipedia_s": 1, "gap_web_search_s": 30,
            "web_search_per_day": 20, "github": False, "gap_github_s": 10, "github_per_day": 20, "github_min_stars": 10, "github_size_factor": 2,
            "github_query_words": 3, "web_search_markdown_share": 0, "web_search_markdown_words": ["markdown", "README"],
            "web_search_markdown_domains": ["raw.githubusercontent.com"]})

    def test_a_value_given_replaces_the_default_and_the_rest_stay(self):
        got = discover.normalize_plan({"queue_low": 5, "wikipedia": False, "wander_share": 0.5, "gap_arxiv_s": 10})
        self.assertEqual((got["queue_low"], got["wikipedia"], got["wander_share"], got["gap_arxiv_s"], got["arxiv"]), (5, False, 0.5, 10, True))

    def test_a_key_that_is_not_one_of_the_plan_is_refused_by_name(self):
        for key in ("fetches_per_day", "batch", "colour", "", None, 5):
            with self.subTest(key=key):
                with self.assertRaises(KbError):
                    discover.normalize_plan({key: 1})

    def test_values_of_the_wrong_kind_or_out_of_range_are_refused(self):
        bad = {"queued_total": (0, -1, 1.5, True, "5", 10**7), "queued_per_domain": (0, True, 10**6), "queue_low": (-1, 1.5, True, 10**7),
               "queue_high": (0, 2001, True), "queries_per_topic": (0, 11, True), "wander_share": (-0.1, 1.1, "0.5", True, float("nan")),
               "wander_depth": (-1, 11, 1.5, True), "wander_per_work": (0, 21, True), "openalex": (1, "on", None), "web_search": (0, "yes"),
               "gap_openalex_s": (-1, 3601, "1", True, float("inf")), "gap_arxiv_s": (-0.5, 3601), "web_search_per_day": (-1, 1001, True),
               "github": (1, "on", None), "gap_github_s": (6.9, 0, 3601, True, "10"), "github_per_day": (-1, 1001, 2.5, True),
               "github_min_stars": (-1, 10**6 + 1, 1.5, True), "github_size_factor": (0.5, 20.5, True, float("nan"), "2"),
               "github_query_words": (1, 7, 3.0, True)}
        for key, values in bad.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    with self.assertRaises(KbError):
                        discover.normalize_plan({key: value})

    def test_the_edges_are_taken(self):
        discover.normalize_plan({"queue_low": 0, "queue_high": 2000, "queries_per_topic": 10, "wander_share": 0, "wander_depth": 0,
                                 "wander_per_work": 20, "gap_openalex_s": 0, "gap_arxiv_s": 3600, "web_search_per_day": 0})
        discover.normalize_plan({"wander_share": 1})
        discover.normalize_plan({"wander_share": 1.0})

    def test_the_plan_must_be_a_dictionary(self):
        for plan in (None, [], "x", 5):
            with self.assertRaises(KbError):
                discover.normalize_plan(plan)


class PlanEdgeTest(unittest.TestCase):
    def test_each_number_is_taken_at_its_edges_and_not_one_beyond(self):
        edges = {"queued_total": (1, 10**6), "queued_per_domain": (1, 10**5), "queue_low": (0, 10**6), "queue_high": (1, 2000),
                 "queries_per_topic": (1, 10), "wander_depth": (0, 10), "wander_per_work": (1, 20), "web_search_per_day": (0, 1000),
                 "gap_openalex_s": (0, 3600), "gap_arxiv_s": (0, 3600), "gap_wikipedia_s": (0, 3600), "gap_web_search_s": (0, 3600),
                 "wander_share": (0, 1), "gap_github_s": (7, 3600), "github_per_day": (0, 1000), "github_min_stars": (0, 10**6),
                 "github_size_factor": (1, 20), "github_query_words": (2, 6)}
        for key, (low, high) in edges.items():
            with self.subTest(key=key):
                self.assertEqual(discover.normalize_plan({key: low})[key], low)
                self.assertEqual(discover.normalize_plan({key: high})[key], high)
                for outside in (low - 1, high + 1):
                    with self.assertRaises(KbError):
                        discover.normalize_plan({key: outside})

    def test_a_fraction_is_taken_where_a_number_of_seconds_or_a_share_is_and_not_where_a_count_is(self):
        self.assertEqual(discover.normalize_plan({"gap_wikipedia_s": 0.5})["gap_wikipedia_s"], 0.5)
        self.assertEqual(discover.normalize_plan({"wander_share": 0.25})["wander_share"], 0.25)
        for key in ("queue_low", "queue_high", "wander_per_work", "web_search_per_day"):
            with self.assertRaises(KbError):
                discover.normalize_plan({key: 2.5})


class UnitTest(unittest.TestCase):
    # the rows and searches of a refill (plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment C)

    def test_the_rows_wanted_are_up_to_the_high_or_for_a_stalled_queue_the_high_more_within_the_room(self):
        plan = discover.normalize_plan({"queue_high": 30})
        self.assertEqual(discover._rows_wanted(plan, 0, False), 30)
        self.assertEqual(discover._rows_wanted(plan, 25, False), 5)
        self.assertEqual(discover._rows_wanted(plan, 40, False), 0)
        self.assertEqual(discover._rows_wanted(plan, 40, True), 30)
        self.assertEqual(discover._rows_wanted(dict(plan, queued_total=50), 40, True), 10)      # room for ten rows
        self.assertEqual(discover._rows_wanted(dict(plan, queued_total=10), 15, False), 0)       # none

    def test_the_number_of_searches_is_the_rows_over_ten_at_least_one_and_at_most_fifty(self):
        for rows, want in ((1, 1), (10, 1), (11, 2), (15, 2), (30, 3), (499, 50), (500, 50), (501, 50), (2000, 50)):
            with self.subTest(rows=rows):
                self.assertEqual(discover._slots(rows), want)

    def test_the_seed_side_has_the_turn_while_the_day_owes_it(self):
        plan = discover.normalize_plan({"seed_share": 0.2})
        self.assertTrue(discover._seed_turn(plan, 0, 0, []))            # no agent topic outstanding: always the seed's
        self.assertTrue(discover._seed_turn(plan, 0, 0, [4]))           # 0 of 1 is under a fifth
        self.assertFalse(discover._seed_turn(plan, 4, 1, [4]))          # 1 of 5 is a fifth
        self.assertTrue(discover._seed_turn(plan, 5, 1, [4]))           # 1 of 6 is not
        self.assertFalse(discover._seed_turn(dict(plan, seed_share=0), 0, 0, [4]))
        self.assertTrue(discover._seed_turn(dict(plan, seed_share=1), 9, 9, [4]))
        self.assertEqual(discover._seed_owed(plan, 0, 0, 3, [4]), 1)
        self.assertEqual(discover._seed_owed(plan, 10, 0, 3, [4]), 3)    # a day of agent searches: every slot is owed, at most the slots
        self.assertEqual(discover._seed_owed(plan, 10, 5, 3, [4]), 0)
        self.assertEqual(discover._seed_owed(plan, 10, 0, 3, []), 3)

    def test_the_next_topic_is_the_least_searched_then_the_first_listed_and_on_the_seed_side_by_weight(self):
        done = {0: 2, 1: 1, 2: 1}
        self.assertEqual(discover._next([0, 1, 2], done.get), 1)
        self.assertEqual(discover._next([2, 1, 0], done.get), 2)
        weights = {0: 30, 1: 10, 2: 10}
        self.assertEqual(discover._next([0, 1, 2], done.get, weights.get), 0)    # 2 of 30 under 1 of 10

    def test_a_time_is_a_utc_time_with_a_date_that_exists(self):
        self.assertEqual(discover.date_of("2026-11-16T10:00:00Z").isoformat(), "2026-11-16")
        for bad in ("2026-11-16", "2026-11-16T10:00:00", "2026-11-16T10:00:00+00:00", "2026-13-01T00:00:00Z", "2026-02-30T00:00:00Z", "", None, 5,
                    "2026-11-16T10:00:00Z ", " 2026-11-16T10:00:00Z", "26-11-16T10:00:00Z"):
            with self.subTest(now=bad):
                with self.assertRaises(KbError):
                    discover.date_of(bad)


class GapTest(unittest.TestCase):
    def test_the_gap_is_slept_whole_after_a_request_at_once_and_in_part_after_a_while_and_never_longer_than_itself(self):
        clock = Clock()
        gap = discover._Gap(2.0, clock, clock.sleep)
        gap.wait()
        self.assertEqual(clock.slept, [])
        gap.wait()
        self.assertEqual(clock.slept, [2.0])
        clock.now += 0.5
        gap.wait()
        self.assertEqual(clock.slept, [2.0, 1.5])
        clock.now += 2.0
        gap.wait()
        self.assertEqual(clock.slept, [2.0, 1.5])
        clock.now -= 500.0
        gap.wait()
        self.assertEqual(clock.slept, [2.0, 1.5, 2.0])

    def test_a_wait_that_slept_is_the_start_of_the_next_gap_and_a_gap_of_nothing_never_sleeps(self):
        clock = Clock()
        gap = discover._Gap(2.0, clock, clock.sleep)
        for _ in range(4):
            gap.wait()
        self.assertEqual(clock.slept, [2.0, 2.0, 2.0])
        none = discover._Gap(0, clock, clock.sleep)
        for _ in range(3):
            none.wait()
        self.assertEqual(len(clock.slept), 3)

    def test_the_get_that_is_paced_waits_first_and_passes_the_address_the_headers_and_the_timeout_on(self):
        clock, seen = Clock(), []
        gap = discover._Gap(3.0, clock, clock.sleep)

        def get(url, headers=None, timeout=None):
            seen.append((url, headers, timeout, clock.now))
            return 200, {}, b"x"

        paced = discover._paced(get, gap)
        self.assertEqual(paced("https://a.example/", headers={"X": "1"}, timeout=7), (200, {}, b"x"))
        paced("https://b.example/")
        self.assertEqual(seen, [("https://a.example/", {"X": "1"}, 7, 1000.0), ("https://b.example/", None, None, 1003.0)])


class ReadPlanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, text, name="plan.txt", raw=False):
        path = os.path.join(self.tmp.name, name)
        with open(path, "wb" if raw else "w", **({} if raw else {"encoding": "utf-8"})) as f:
            f.write(text)
        return path

    def test_the_form_of_the_spec_is_read_and_the_keys_this_plan_does_not_use_are_left_alone(self):
        got = discover.read_plan(self.write("""
# the plan
[limits]
fetches_per_day = 20        # candidate fetches started per local day
queue_low = 50
queue_high = 120            # a refill stops when this many rows are queued
queued_total = 5000
queued_per_domain = 40
queries_per_topic = 2
timezone = local
[pacing]
min_gap_s = 8
[sources]
openalex = on
arxiv = off
wikipedia = on
web_search = off            # duckduckgo to use it
wander_share = 0.25
wander_depth = 1
wander_per_work = 4
gap_openalex_s = 2
gap_arxiv_s = 5
gap_wikipedia_s = 1.5
gap_web_search_s = 60
web_search_per_day = 10
[lists]
phishing_domains = on
[files]
topics = ~/.config/knowledge-base/crawl-topics.txt
"""))
        self.assertEqual(got, {"queue_low": 50, "queue_high": 120, "queued_total": 5000, "queued_per_domain": 40, "queries_per_topic": 2,
                               "openalex": True, "arxiv": False, "wikipedia": True, "web_search": False, "wander_share": 0.25, "wander_depth": 1,
                               "wander_per_work": 4, "gap_openalex_s": 2, "gap_arxiv_s": 5, "gap_wikipedia_s": 1.5, "gap_web_search_s": 60,
                               "web_search_per_day": 10})

    def test_a_file_with_none_of_the_keys_gives_no_value_and_so_the_defaults(self):
        self.assertEqual(discover.read_plan(self.write("# nothing\n[limits]\nbatch = 8\n")), {})
        self.assertEqual(discover.normalize_plan(discover.read_plan(self.write(""))), discover.normalize_plan({}))

    def test_web_search_is_on_when_it_names_duckduckgo_and_off_when_it_says_off(self):
        for text, want in (("duckduckgo", True), ("DuckDuckGo", True), ("on", True), ("off", False), ("OFF", False)):
            with self.subTest(text=text):
                self.assertEqual(discover.read_plan(self.write(f"[sources]\nweb_search = {text}\n"))["web_search"], want)
        for text in ("bing", "", "yes", "1"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    discover.read_plan(self.write(f"[sources]\nweb_search = {text}\n"))

    def test_a_hash_starts_a_comment_anywhere_in_a_plan_line(self):
        self.assertEqual(discover.read_plan(self.write("[limits]\nqueue_low = 7 # seven\n# queue_low = 99\n")), {"queue_low": 7})

    def test_a_malformed_line_is_refused_and_names_the_line_without_quoting_it(self):
        for text in ("queue_low = 5\n", "[limits\nqueue_low = 5\n", "[limits]\nqueue_low 5\n", "[limits]\nqueue_low = \n", "[limits]\n= 5\n",
                     "[limits]\nqueue_low = 5 6\n", "[limits]\nqueue_low = five\n", "[limits]\nqueue_low = 5\nqueue_low = 6\n", "[ limits ]\n",
                     "[limits]\nqueue_low == 5\n", "[limits]\nqueue_low = 1.5\n", "[limits]\nqueue_low = -1\n", "[sources]\nopenalex = maybe\n"):
            with self.subTest(text=text):
                with self.assertRaises(KbError) as cm:
                    discover.read_plan(self.write(text))
                self.assertIn("line", str(cm.exception))
                self.assertNotIn("five", str(cm.exception))

    def test_the_same_key_in_two_sections_is_not_a_repeat_and_duckduckgo_is_a_value_for_web_search_only(self):
        self.assertEqual(discover.read_plan(self.write("[a]\nname = 1\n[b]\nname = 2\n")), {})
        for key in ("openalex", "arxiv", "wikipedia"):
            with self.subTest(key=key):
                with self.assertRaises(KbError):
                    discover.read_plan(self.write(f"[sources]\n{key} = duckduckgo\n"))

    def test_the_retired_keys_are_refused_with_their_successors_names(self):
        # plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment F
        for key, successor in (("agent_topics_share", "seed_share"), ("discover_target", "queue_high"),
                               ("agent_topics_per_period", "max_outstanding"), ("agent_topics_period_days", "backlog_days")):
            with self.subTest(key=key):
                self.assertNotIn(key, discover.PLAN)
                with self.assertRaises(KbError) as caught:
                    discover.normalize_plan({key: 1})
                self.assertIn(successor, str(caught.exception))
                with self.assertRaises(KbError) as caught:
                    discover.read_plan(self.write(f"[limits]\n{key} = 1\n"))
                self.assertIn(successor, str(caught.exception))

    def test_lines_may_be_indented_and_have_spaces_after_them(self):
        self.assertEqual(discover.read_plan(self.write("\t[limits]  \n  queue_low = 5   \n\t\tqueue_high=40\t\n")),
                         {"queue_low": 5, "queue_high": 40})

    def test_a_line_that_is_more_than_a_section_is_refused_and_so_is_a_key_before_any_section(self):
        for text in ("[limits] extra\nqueue_low = 5\n", "[limits]x\n", "name = 1\n", "# a comment\nhold_kinds =\n", "queue_low = 5\n[limits]\n"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    discover.read_plan(self.write(text))

    def test_a_run_of_thousands_of_digits_is_a_refusal_and_not_an_error_of_the_interpreter(self):
        for section, text in (("limits", "queue_low = " + "9" * 5000), ("sources", "wander_share = 0." + "9" * 5000),
                              ("sources", "gap_arxiv_s = " + "9" * 5000 + ".5"), ("limits", "queue_high = " + "1" * 4301),
                              ("sources", "gap_arxiv_s = " + "9" * 5000), ("limits", "queue_low = 1234567890"),
                              ("sources", "wander_share = 0.1234567890123456")):
            with self.subTest(text=text[:30]):
                with self.assertRaises(KbError):
                    discover.read_plan(self.write(f"[{section}]\n{text}\n"))
        self.assertEqual(discover.read_plan(self.write("[limits]\nqueue_low = 123456789\n[sources]\nwander_share = 0.123456789012345\n")),
                         {"queue_low": 123456789, "wander_share": 0.123456789012345})

    def test_a_number_that_is_not_a_plain_number_is_refused(self):
        for text in ("wander_share = 0.5abc", "wander_share = 1.2.3", "wander_share = .", "wander_share = .5", "wander_share = 5.", "gap_arxiv_s = 3s",
                     "gap_arxiv_s = 3 s", "gap_arxiv_s = --3", "gap_arxiv_s = 1e3", "gap_arxiv_s = 0x10"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    discover.read_plan(self.write(f"[sources]\n{text}\n"))
        self.assertEqual(discover.read_plan(self.write("[sources]\nwander_share = 0.5\ngap_arxiv_s = 3\ngap_wikipedia_s = 0.25\n")),
                         {"wander_share": 0.5, "gap_arxiv_s": 3, "gap_wikipedia_s": 0.25})

    def test_a_key_of_the_plan_in_another_section_is_refused(self):
        with self.assertRaises(KbError):
            discover.read_plan(self.write("[sources]\nqueue_low = 5\n"))
        with self.assertRaises(KbError):
            discover.read_plan(self.write("[limits]\nopenalex = on\n"))

    def test_the_file_is_read_as_the_topics_file_is_read(self):
        folder = self.tmp.name
        real = self.write("[limits]\nqueue_low = 5\n")
        os.symlink(real, os.path.join(folder, "link.txt"))
        os.mkdir(os.path.join(folder, "dir"))
        os.mkfifo(os.path.join(folder, "pipe"))
        for name in ("link.txt", "dir", "pipe", "missing.txt"):
            with self.subTest(name=name):
                with self.assertRaises(KbError):
                    discover.read_plan(os.path.join(folder, name))
        for body in (b"[limits]\nqueue_low = 5\n" + b"#" * (256 * 1024), b"[limits]\nqueue_low = \xff\n", b"[limits]\nqueue_low = 5\x00\n"):
            with self.subTest(body=body[:20]):
                with self.assertRaises(KbError):
                    discover.read_plan(self.write(body, raw=True))
        for path in (None, 5, "", b"x"):
            with self.assertRaises(KbError):
                discover.read_plan(path)

    def test_the_values_read_are_what_the_plan_takes(self):
        got = discover.normalize_plan(discover.read_plan(self.write("[limits]\nqueue_low = 0\n[sources]\nwander_share = 1\ngap_arxiv_s = 3\n")))
        self.assertEqual((got["queue_low"], got["wander_share"], got["gap_arxiv_s"]), (0, 1, 3))


class FillTest(Case):
    def test_a_queue_that_holds_the_low_water_mark_or_more_is_not_refilled_and_no_request_is_made(self):
        sources = self.sources()
        for i in range(5):
            crawlqueue.enqueue(self.conn, candidate(f"https://seed{i}.example.org/x"), limits={"queued_total": 100, "queued_per_domain": 100},
                               now=NOW, **KW)
        got = self.fill({"queue_low": 5}, sources=sources)
        self.assertEqual(got["added"], 0)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])
        self.assertEqual(self.log.of("discover", "skipped")[0]["reason"], "the queue holds enough")
        self.assertGreater(self.fill({"queue_low": 6}, sources=self.sources())["added"], 0)

    def test_the_rows_set_apart_for_requests_are_not_counted_as_the_queue(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment E: a row of the crawl that a request linked
        self.seed(5)
        first = self.conn.execute("SELECT id FROM candidates ORDER BY id").fetchone()[0]
        sources = self.sources()
        self.assertEqual(self.fill({"queue_low": 5}, sources=sources, apart=frozenset())["added"], 0)
        self.assertGreater(self.fill({"queue_low": 5}, sources=self.sources(), apart=frozenset({first}))["added"], 0)

    def seed(self, n):
        for i in range(n):
            crawlqueue.enqueue(self.conn, candidate(f"https://seed{i}.example.org/x"), limits={"queued_total": 100, "queued_per_domain": 100}, now=NOW, **KW)

    def test_a_queue_at_the_mark_is_refilled_when_the_stalled_check_says_so_and_not_when_it_says_no(self):
        self.seed(5)
        asked = []
        sources = self.sources()
        got = self.fill({"queue_low": 5}, sources=sources, stalled=lambda: asked.append("no") or False)
        self.assertEqual((got["added"], asked), (0, ["no"]))
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])
        self.assertEqual(self.log.of("discover", "skipped")[0]["reason"], "the queue holds enough")
        got = self.fill({"queue_low": 5}, sources=self.sources(), stalled=lambda: asked.append("yes") or True)
        self.assertGreater(got["added"], 0)
        self.assertEqual(asked, ["no", "yes"])

    def test_the_stalled_check_is_not_asked_when_the_queue_is_below_the_mark_or_the_mark_is_nothing(self):
        asked = []
        self.seed(3)
        self.assertGreater(self.fill({"queue_low": 5}, stalled=lambda: asked.append(1) or True)["added"], 0)    # below the mark: filled as before
        self.assertEqual(asked, [])
        self.assertEqual(self.fill({"queue_low": 0}, stalled=lambda: asked.append(2) or True)["added"], 0)      # a mark of nothing: never refilled
        self.assertEqual(asked, [])

    def test_a_refill_for_a_stalled_queue_still_stays_within_the_real_total_of_the_queue(self):
        self.seed(5)
        got = self.fill({"queue_low": 5, "queue_high": 40, "queued_total": 8, "wander_share": 0.0}, stalled=lambda: True)
        self.assertGreater(got["added"], 0)
        self.assertLessEqual(got["added"], 3)                                # 8 in all, 5 queued: the room is the real count and not the takeable one

    def test_a_queue_below_the_mark_is_filled_with_rows_that_have_the_topic_and_its_weight(self):
        got = self.fill({"queue_low": 100, "queue_high": 40, "wander_share": 0.0})
        self.assertGreater(got["added"], 0)
        self.assertLessEqual(got["added"], 40)
        for address, source, topic, weight, depth, found_from, status, reason in self.rows():
            self.assertEqual(status, "queued")
            self.assertIn((topic, weight), [(t, w) for t, w, _ in TOPICS])
            self.assertEqual(depth, 0)
        self.assertEqual(len({r[2] for r in self.rows()}) > 1, True)

    def test_it_adds_no_more_than_the_target_and_none_past_the_caps(self):
        self.assertLessEqual(self.fill({"queue_high": 7, "wander_share": 0.0})["added"], 7)
        with tempfile.TemporaryDirectory() as folder, closing(crawlqueue.connect(folder)) as conn:
            got = discover.fill(conn, {"queued_total": 4, "wander_share": 0.0}, TOPICS, now=NOW, get=lambda *a, **k: None,
                                sources=self.sources(), clock=self.clock, sleep=self.clock.sleep, **KW)
            self.assertEqual(got["added"], 4)  # the room that the cap leaves is the refill's budget
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0], 4)

    def test_a_domain_at_its_cap_leaves_the_row_and_the_refill_goes_on_with_the_other_sources_and_domains(self):
        many = Source("openalex", lambda q: [candidate(f"https://same.example.org/{i}") for i in range(10)])
        other = Source("arxiv", lambda q: [candidate(f"https://other.example.net/{q.replace(' ', '')}/{i}", "arxiv") for i in range(2)])
        wiki = Source("wikipedia")
        got = self.fill({"queued_per_domain": 3, "wander_share": 0.0, "queue_high": 40}, sources=self.sources(openalex=many, arxiv=other, wikipedia=wiki))
        self.assertFalse(got["capped"])
        self.assertEqual(len(self.rows("WHERE address LIKE 'https://same.example.org/%'")), 3)  # the domain's cap
        self.assertEqual(len(self.rows("WHERE address LIKE 'https://other.example.net/%'")), 3)  # another domain was asked, and has its own cap
        self.assertTrue(wiki.searches)
        self.assertGreater(got["skipped"], 0)
        self.assertEqual(got["skipped"], len(self.log.of("enqueue", "skipped")))  # every row left is counted, and said
        self.assertIn("domain cap", [f["reason"] for f in self.log.of("enqueue", "skipped")])
        self.assertNotIn("capped", [f["reason"] for f in self.log.of("enqueue", "skipped")])

    def test_the_topic_part_and_the_wander_part_are_the_target_split_by_wander_share(self):
        sources = self.sources()
        got = self.fill({"queue_high": 30, "wander_share": 0.2, "queries_per_topic": 1}, sources=sources)
        self.assertLessEqual(got["added"], 30 - 6)  # the wander part (6) is for the kept works, and there are none
        self.assertEqual(sources["openalex"].wanders, [])

    def test_each_pick_asks_each_source_that_is_on_once_in_the_order_openalex_arxiv_wikipedia(self):
        order = []

        class Ordered(Source):
            def search(self, query, get, limit, *more, page=1):
                order.append((self.name, query))
                return super().search(query, get, limit, *more)

        sources = {n: Ordered(n, rows_for(n, 1)) for n in ("openalex", "arxiv", "wikipedia")}
        self.fill({"queue_high": 3, "wander_share": 0.0, "queries_per_topic": 1}, sources=sources)
        names = [n for n, _ in order]
        self.assertEqual(names[:3], ["openalex", "arxiv", "wikipedia"])
        self.assertEqual(len({q for _, q in order[:3]}), 1)  # the three sources are asked the same query
        self.assertEqual(names, ["openalex", "arxiv", "wikipedia"] * (len(names) // 3))

    def test_a_source_that_the_plan_turns_off_is_never_asked_and_with_every_source_off_nothing_is_asked(self):
        sources = self.sources()
        self.fill({"arxiv": False}, sources=sources)
        self.assertEqual(sources["arxiv"].searches, [])
        self.assertTrue(sources["openalex"].searches and sources["wikipedia"].searches)
        sources = self.sources()
        got = self.fill({"openalex": False, "arxiv": False, "wikipedia": False, "web_search": False}, sources=sources)
        self.assertEqual(got["added"], 0)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])

    def test_the_queries_are_the_topics_own_without_a_model_and_the_models_with_one(self):
        sources = self.sources()
        self.fill({"queue_high": 6, "wander_share": 0.0, "queries_per_topic": 2}, sources=sources)
        asked = {q for q, _ in sources["openalex"].searches}
        self.assertTrue(asked <= {t for t, _, _ in TOPICS} | {f"{t} {v}" for t, _, _ in TOPICS for v in ("survey", "introduction")})
        calls = []

        def chat(prompt):
            calls.append(prompt)
            return "model query one\nmodel query two"

        sources = self.sources()
        self.drain()
        self.fill({"queue_high": 6, "wander_share": 0.0, "queries_per_topic": 2}, sources=sources, chat=chat, cache={})
        self.assertTrue(calls)
        self.assertTrue({q for q, _ in sources["openalex"].searches} <= {"model query one", "model query two"})

    def test_a_cache_given_keeps_the_model_from_being_asked_again(self):
        calls, cache = [], {}

        def chat(prompt):
            calls.append(prompt)
            return "model query one\nmodel query two"

        self.fill({"queue_high": 6, "wander_share": 0.0}, chat=chat, cache=cache)
        first = len(calls)
        self.assertGreater(first, 0)
        self.fill({"queue_high": 6, "wander_share": 0.0}, chat=chat, cache=cache)
        self.assertEqual(len(calls), first)

    def test_refills_of_one_day_reach_other_topics_by_their_cursors(self):
        spread = [(f"Topic {i}", 1, "s") for i in range(40)]
        cursor = topiccursor.Memory(queries_per_topic=1, max_pages=5)
        asked = []
        for _ in range(3):
            sources = self.sources()
            self.drain()
            self.fill({"queue_high": 20, "wander_share": 0.0, "queries_per_topic": 1, "queue_low": 10**5}, topics=spread, sources=sources, cursor=cursor)
            asked.append({q for q, _ in sources["openalex"].searches})
        self.assertTrue(all(asked))
        self.assertEqual(len(asked[0] | asked[1] | asked[2]), sum(len(a) for a in asked))     # no topic twice: each refill goes on from the last
    def test_the_picks_are_taken_in_turn_so_that_a_refill_that_stops_early_has_reached_many_topics(self):
        sources = self.sources()
        self.fill({"queue_high": 12, "wander_share": 0.0, "queries_per_topic": 1}, sources=sources)
        self.assertGreater(len({q for q, _ in sources["openalex"].searches}), 1)

    def test_rows_that_are_blocked_are_recorded_as_blocked_and_never_queued(self):
        def is_blocked(address):
            return "owner" if "openalex.example.org" in address else None

        got = self.fill({"queue_high": 20, "wander_share": 0.0}, is_blocked=is_blocked)
        self.assertGreater(got["blocked"], 0)
        self.assertEqual({r[7] for r in self.rows("WHERE status = 'blocked'")}, {"owner"})
        self.assertFalse([r for r in self.rows("WHERE status = 'queued'") if "openalex.example.org" in r[0]])
        self.assertEqual(len(self.log.of("block", "blocked")), got["blocked"])

    def test_a_reason_that_is_not_one_the_queue_takes_is_a_fault_and_is_not_swallowed(self):
        for reason in ("any old reason", "", "list:", 5):
            with self.subTest(reason=reason):
                with self.assertRaises(KbError):
                    self.fill({"queue_high": 20, "wander_share": 0.0}, is_blocked=lambda a, r=reason: r)

    def test_a_work_whose_only_text_is_a_pdf_is_recorded_as_rejected_for_its_type(self):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: {"candidates": [], "rejected": [candidate("https://repo.example.edu/a.pdf")]}
        got = self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.sources(openalex=source, arxiv=Source("arxiv"),
                                                                                         wikipedia=Source("wikipedia")))
        self.assertEqual(got["rejected"], 1)
        self.assertEqual(self.rows("WHERE status = 'rejected'")[0][7], "type")

    def pdf_source(self, *addresses):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: {"candidates": [], "rejected": [candidate(a) for a in addresses]}
        return self.sources(openalex=source, arxiv=Source("arxiv"), wikipedia=Source("wikipedia"))

    def test_with_pdfs_on_a_work_whose_only_text_is_a_pdf_is_queued_as_a_candidate_and_not_rejected(self):
        got = self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.pdf_source("https://repo.example.edu/a.pdf", "https://repo.example.edu/b"), pdfs=True)
        self.assertEqual((got["added"], got["rejected"]), (2, 0))
        self.assertEqual([(r[0], r[6], r[7]) for r in self.rows()], [("https://repo.example.edu/a.pdf", "queued", None), ("https://repo.example.edu/b", "queued", None)])
        self.assertEqual((len(self.log.of("enqueue", "ok")), self.log.of("enqueue", "rejected")), (2, []))

    def test_with_pdfs_off_the_same_works_are_rejected_for_their_type_as_before(self):
        for kw in ({}, {"pdfs": False}):
            with self.subTest(kw):
                self.setUp()
                got = self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.pdf_source("https://repo.example.edu/a.pdf"), **kw)
                self.assertEqual((got["added"], got["rejected"]), (0, 1))
                self.assertEqual([(r[6], r[7]) for r in self.rows()], [("rejected", "type")])

    def test_a_pdf_work_that_the_owner_or_a_list_blocks_is_blocked_and_one_at_a_site_over_its_cap_is_left_out(self):
        got = self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.pdf_source("https://repo.example.edu/a.pdf"), pdfs=True, is_blocked=lambda address: "owner")
        self.assertEqual((got["added"], got["blocked"], got["rejected"]), (0, 1, 0))
        self.setUp()
        got = self.fill({"queue_high": 5, "wander_share": 0.0, "queued_per_domain": 1}, sources=self.pdf_source("https://repo.example.edu/a.pdf", "https://repo.example.edu/b.pdf"), pdfs=True)
        self.assertEqual((got["added"], got["skipped"], got["rejected"]), (1, 1, 0))

    def test_a_row_found_again_is_skipped_and_changes_nothing(self):
        self.fill({"queue_high": 10, "wander_share": 0.0})
        before = self.rows()
        got = self.fill({"queue_high": 10, "wander_share": 0.0, "queue_low": 10**5})
        self.assertEqual(got["added"], 0)
        self.assertEqual(self.rows(), before)
        self.assertTrue(self.log.of("enqueue", "skipped"))

    def test_a_second_refill_in_the_same_day_adds_nothing_the_first_would_not(self):
        plan = {"queue_high": 200, "wander_share": 0.0, "queue_low": 10**5}  # a target that the sources do not reach, so that nothing is cut off
        self.fill(plan)
        first = self.rows()
        self.assertGreater(len(first), 10)
        self.assertLess(len(first), 200)
        self.assertEqual(self.fill(plan)["added"], 0)
        self.assertEqual(self.rows(), first)

    def test_a_refill_that_stopped_at_its_target_leaves_the_rest_for_the_next_one(self):
        plan = {"queue_high": 15, "wander_share": 0.0, "queue_low": 10**5}
        self.assertEqual(self.fill(plan)["added"], 15)
        self.drain()
        again = self.fill(plan)["added"]
        self.assertGreater(again, 0)  # the rows that the first target cut off
        self.assertLessEqual(again, 15)

    def test_every_row_it_adds_is_one_the_queue_would_take(self):
        self.fill({"queue_high": 30, "wander_share": 0.0})
        for address, source, topic, weight, depth, found_from, status, reason in self.rows():
            self.assertRegex(address, r"^https://[a-z]+\.example\.org/")
            self.assertIn(source, ("openalex", "arxiv", "wikipedia"))
            self.assertTrue(found_from)


class FillMoreTest(Case):
    def test_each_request_asks_for_ten_works_and_the_requests_are_counted(self):
        sources = self.sources()
        got = self.fill({"queue_high": 30, "wander_share": 0.0}, sources=sources)
        for name, source in sources.items():
            self.assertEqual({limit for _, limit in source.searches}, {10})
            self.assertEqual(got["requests"][name], len(source.searches))

    def test_a_refill_makes_at_most_fifty_picks_whatever_the_target(self):
        sources = self.sources()
        self.fill({"queue_high": 2000, "wander_share": 0.0, "queue_low": 10**6, "queued_per_domain": 10**5}, sources=sources)
        self.assertEqual(len(sources["openalex"].searches), 50)

    def test_the_budget_is_the_room_the_queue_has_and_no_more(self):
        for i in range(5):
            crawlqueue.enqueue(self.conn, candidate(f"https://seed{i}.example.org/x"), limits={"queued_total": 100, "queued_per_domain": 100}, now=NOW, **KW)
        got = self.fill({"queue_high": 100, "wander_share": 0.0, "queued_total": 8, "queue_low": 100})
        self.assertEqual(got["added"], 3)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0], 8)

    def test_arxiv_is_given_the_get_itself_and_the_others_a_paced_one(self):
        seen = {}

        class Keeping(Source):
            def search(inner, query, get, limit, *more):
                seen.setdefault(inner.name, get)
                return super().search(query, get, limit, *more)

        def get(url, headers=None, timeout=None):
            return 200, {}, b"{}"

        sources = {n: Keeping(n, rows_for(n)) for n in ("openalex", "arxiv", "wikipedia")}
        self.fill({"queue_high": 10, "wander_share": 0.0}, sources=sources, get=get)
        self.assertIs(seen["arxiv"], get)
        self.assertIsNot(seen["openalex"], get)
        self.assertIsNot(seen["wikipedia"], get)

    def test_a_topic_that_is_picked_more_than_once_goes_through_its_queries_in_turn(self):
        sources = self.sources()
        self.fill({"queue_high": 30, "wander_share": 0.0, "queries_per_topic": 3}, topics=[("Control theory", 1, "core")], sources=sources)
        self.assertEqual([q for q, _ in sources["openalex"].searches], ["Control theory", "Control theory survey", "Control theory introduction"])

    def test_a_row_that_is_blocked_twice_or_rejected_twice_is_a_skip_the_second_time(self):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: {"candidates": [candidate("https://bad.example.org/a")],
                                                   "rejected": [candidate("https://repo.example.edu/a.pdf")]}
        sources = self.sources(openalex=source, arxiv=Source("arxiv"), wikipedia=Source("wikipedia"))
        plan = {"queue_high": 10, "wander_share": 0.0, "queue_low": 10**5}
        self.fill(plan, sources=sources, is_blocked=lambda a: "owner" if "bad.example.org" in a else None)
        got = self.fill(plan, sources=sources, is_blocked=lambda a: "owner" if "bad.example.org" in a else None)
        self.assertEqual((got["blocked"], got["rejected"], got["added"], got["skipped"]), (0, 0, 0, 2))
        self.assertTrue(self.log.of("block", "skipped"))
        self.assertTrue(self.log.of("enqueue", "skipped"))
        self.assertEqual([r[6] for r in self.rows()], ["blocked", "rejected"])

    def test_a_refill_that_hit_a_cap_walks_nowhere(self):
        self.conn.execute("INSERT INTO candidates (identity_key, address, source, source_id, depth, status, added, updated) "
                          "VALUES ('k', 'https://k.example.org/1', 'openalex', 'openalex:W1', 0, 'kept', 'n', 'n')")
        many = self.crowded(40)
        many.wander = lambda *a, **k: (_ for _ in ()).throw(AssertionError("a walk after a cap"))
        got = self.fill({"queue_high": 100, "wander_share": 0.5, "queued_total": 40, "queue_low": 10**5},
                        sources=self.sources(openalex=many, arxiv=Source("arxiv"), wikipedia=Source("wikipedia")))
        self.assertTrue(got["capped"])

    def test_the_works_walked_are_counted_and_a_walk_that_found_nothing_is_still_a_walk(self):
        for n in (1, 2):
            self.conn.execute("INSERT INTO candidates (identity_key, address, source, source_id, depth, status, added, updated) "
                              "VALUES (?, ?, 'openalex', ?, 0, 'kept', 'n', 'n')", (f"k{n}", f"https://k.example.org/{n}", f"openalex:W{n}"))
        got = self.fill({"queue_high": 50, "wander_share": 0.5, "queue_low": 10**5}, sources=self.sources())
        self.assertEqual(got["walked"], 2)

    def test_what_the_caller_gives_is_checked_before_anything_is_asked(self):
        sources = self.sources()
        for kw in ({"arxiv_pacer": object()}, {"sources": {"bing": Source("bing")}}, {"sources": {"arxiv": object()}},
                   {"sources": {"openalex": SimpleNamespace(search=lambda *a: None)}}, {"sources": {"wikipedia": SimpleNamespace(search=5)}}):
            with self.subTest(kw=kw):
                with self.assertRaises(KbError):
                    self.fill({}, sources=kw.pop("sources", sources), **kw)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])

class FillFurtherTest(Case):
    def test_a_row_is_stamped_with_the_time_of_the_refill_whatever_its_status(self):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: {"candidates": [candidate("https://a.example.org/1"), candidate("https://bad.example.org/1")],
                                                   "rejected": [candidate("https://repo.example.edu/a.pdf")]}
        self.fill({"queue_high": 10, "wander_share": 0.0}, sources=self.sources(openalex=source, arxiv=Source("arxiv"), wikipedia=Source("wikipedia")),
                  is_blocked=lambda a: "owner" if "bad.example.org" in a else None)
        stamps = self.conn.execute("SELECT status, added, updated FROM candidates ORDER BY id").fetchall()
        self.assertEqual({s for s, _, _ in stamps}, {"queued", "blocked", "rejected"})
        self.assertEqual({(a, u) for _, a, u in stamps}, {(NOW, NOW)})

    def test_a_blocked_row_is_never_also_offered_to_the_queue(self):
        got = self.fill({"queue_high": 20, "wander_share": 0.0}, is_blocked=lambda a: "owner" if "openalex.example.org" in a else None)
        self.assertEqual(got["skipped"], 0)
        self.assertFalse([f["candidate"] for f in self.log.of("enqueue") if "openalex.example.org" in f["candidate"]])

    def test_a_rejected_row_is_said_with_its_reason(self):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: {"candidates": [], "rejected": [candidate("https://repo.example.edu/a.pdf")]}
        self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.sources(openalex=source, arxiv=Source("arxiv"), wikipedia=Source("wikipedia")))
        self.assertEqual([(f["candidate"], f["reason"]) for f in self.log.of("enqueue", "rejected")], [("https://repo.example.edu/a.pdf", "type")])

    def test_a_request_is_said_with_the_number_of_works_it_gave_the_candidates_and_the_rejected_together(self):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: {"candidates": [candidate("https://a.example.org/1"), candidate("https://a.example.org/2")],
                                                   "rejected": [candidate("https://repo.example.edu/a.pdf")]}
        self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.sources(openalex=source, arxiv=Source("arxiv"), wikipedia=Source("wikipedia")))
        self.assertEqual({f["n"] for f in self.log.of("discover", "ok") if f["source"] == "openalex"}, {3})

    def test_a_row_found_again_is_counted_as_skipped(self):
        self.fill({"queue_high": 10, "wander_share": 0.0})
        before = len(self.log.of("enqueue", "skipped"))
        got = self.fill({"queue_high": 10, "wander_share": 0.0, "queue_low": 10**5})
        self.assertGreater(got["skipped"], 0)
        self.assertEqual(got["skipped"], len(self.log.of("enqueue", "skipped")) - before)

    def test_a_full_queue_is_said_and_counted_once_and_nothing_is_offered_after_it(self):
        got = self.fill({"queued_total": 40, "wander_share": 0.0}, sources=self.sources(openalex=self.crowded(40), arxiv=Source("arxiv"),
                                                                                       wikipedia=Source("wikipedia")))
        self.assertEqual([f["reason"] for f in self.log.of("enqueue", "skipped")], ["capped"])
        self.assertEqual((got["skipped"], got["capped"]), (1, True))

    def test_a_row_rejected_for_its_type_is_recorded_once_the_target_is_reached_and_a_queued_row_is_not(self):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: {"candidates": [candidate(f"https://c{i}.example{i}.org/a") for i in range(20)],
                                                   "rejected": [candidate("https://repo.example.edu/a.pdf")]}
        got = self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.sources(openalex=source, arxiv=Source("arxiv"), wikipedia=Source("wikipedia")))
        self.assertEqual((got["added"], got["rejected"]), (5, 1))

    def test_once_the_target_or_a_cap_is_reached_the_sources_after_it_are_not_asked(self):
        def big(q):
            return [candidate(f"https://same.example.org/{q.replace(' ', '')}/{i}") for i in range(20)]

        arxiv, wiki = Source("arxiv"), Source("wikipedia")
        self.fill({"queue_high": 10, "wander_share": 0.0}, sources=self.sources(openalex=Source("openalex", big), arxiv=arxiv, wikipedia=wiki))
        self.assertEqual((arxiv.searches, wiki.searches), ([], []))  # the target was met by the first source
        arxiv, wiki = Source("arxiv"), Source("wikipedia")
        self.fill({"queue_high": 100, "wander_share": 0.0, "queued_total": 40, "queue_low": 10**5, "queued_per_domain": 10**5},
                  sources=self.sources(openalex=self.crowded(40), arxiv=arxiv, wikipedia=wiki))
        self.assertEqual((arxiv.searches, wiki.searches), ([], []))  # and a full queue, by the first

    def test_a_model_is_not_asked_for_queries_that_no_source_would_get(self):
        calls = []
        self.fill({"openalex": False, "arxiv": False, "wikipedia": False}, chat=lambda p: calls.append(p) or "model query")
        self.assertEqual(calls, [])

    def test_a_model_is_not_asked_for_picks_after_the_target_was_met(self):
        calls = []

        def chat(prompt):
            calls.append(prompt)
            return "model query one\nmodel query two"

        spread = [(f"Topic {i}", 1, "s") for i in range(30)]
        big = Source("openalex", lambda q: [candidate(f"https://openalex.example.org/{i}") for i in range(20)])
        self.fill({"queue_high": 15, "wander_share": 0.0, "queries_per_topic": 2}, topics=spread, chat=chat, cache={},
                  sources=self.sources(openalex=big, arxiv=Source("arxiv"), wikipedia=Source("wikipedia")))
        self.assertEqual(len(calls), 1)

    def test_a_model_that_failed_is_not_asked_again_in_the_refill(self):
        # a model that is down fails each call only after its timeout: after the first failure the refill uses the plain queries
        calls = []

        def chat(prompt):
            calls.append(prompt)
            raise KbError("the model cannot be reached")

        spread = [(f"Topic {i}", 1, "s") for i in range(10)]
        sources = self.sources()
        got = self.fill({"queue_high": 400, "wander_share": 0.0}, topics=spread, chat=chat, cache={}, sources=sources)
        self.assertEqual(len(calls), 1)
        self.assertGreater(got["searches"], 1)
        self.assertTrue({q for q, _ in sources["openalex"].searches} & {f"Topic {i}" for i in range(10)})   # the plain queries

    def test_a_model_is_not_asked_for_picks_after_a_cap_was_hit(self):
        calls = []

        def chat(prompt):
            calls.append(prompt)
            return "model query one\nmodel query two"

        spread = [(f"Topic {i}", 1, "s") for i in range(30)]
        got = self.fill({"queue_high": 200, "wander_share": 0.0, "queued_total": 40, "queued_per_domain": 10**5, "queries_per_topic": 2}, topics=spread,
                        chat=chat, cache={}, sources=self.sources(openalex=self.crowded(40), arxiv=Source("arxiv"), wikipedia=Source("wikipedia")))
        self.assertTrue(got["capped"])
        self.assertEqual(len(calls), 1)

    def test_a_low_water_mark_of_nothing_means_the_queue_is_never_refilled(self):
        sources = self.sources()
        got = self.fill({"queue_low": 0}, sources=sources)
        self.assertEqual(got["added"], 0)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])

    def test_the_number_of_queries_a_topic_has_is_the_plans(self):
        sources = self.sources()
        self.fill({"queue_high": 100, "wander_share": 0.0, "queries_per_topic": 1, "queue_low": 10**5}, sources=sources)
        self.assertTrue({q for q, _ in sources["openalex"].searches} <= {t for t, _, _ in TOPICS})


class Asking(Source):
    """A source that calls the `get` it is given, once for each search, and keeps what it got."""

    def __init__(self, name, rows=None):
        super().__init__(name, rows)
        self.got = []

    def search(self, query, get, limit, *more):
        self.got.append(get("https://api.example.org/" + self.name))
        return super().search(query, get, limit, *more)


class GetsTest(Case):
    def test_a_source_with_a_get_of_its_own_is_asked_through_it_and_the_others_through_the_shared_one(self):
        sources = {"openalex": Asking("openalex", rows_for("openalex")), "arxiv": Asking("arxiv", rows_for("arxiv")), "wikipedia": Asking("wikipedia", rows_for("wikipedia"))}
        shared = lambda url, headers=None, timeout=None: ("shared", url)  # noqa: E731
        own = lambda url, headers=None, timeout=None: ("own", url)  # noqa: E731
        self.fill({"queue_high": 20, "wander_share": 0.0, "queue_low": 10**5}, sources=sources, get=shared, gets={"openalex": own})
        self.assertTrue(sources["openalex"].got and {g[0] for g in sources["openalex"].got} == {"own"})
        for name in ("arxiv", "wikipedia"):
            self.assertTrue(sources[name].got and {g[0] for g in sources[name].got} == {"shared"}, name)

    def test_no_gets_is_the_shared_get_for_everyone(self):
        sources = {"openalex": Asking("openalex", rows_for("openalex")), "arxiv": Asking("arxiv"), "wikipedia": Asking("wikipedia")}
        shared = lambda url, headers=None, timeout=None: ("shared", url)  # noqa: E731
        self.fill({"queue_high": 20, "wander_share": 0.0, "queue_low": 10**5}, sources=sources, get=shared)
        self.assertEqual({g[0] for name in sources for g in sources[name].got}, {"shared"})

    def test_a_get_of_none_for_a_source_means_the_shared_one_and_a_get_for_a_source_that_is_not_asked_is_not_used(self):
        sources = {"openalex": Asking("openalex", rows_for("openalex")), "arxiv": Asking("arxiv", rows_for("arxiv"))}
        shared = lambda url, headers=None, timeout=None: ("shared", url)  # noqa: E731
        own = lambda url, headers=None, timeout=None: ("own", url)  # noqa: E731
        self.fill({"queue_high": 20, "wander_share": 0.0, "queue_low": 10**5, "wikipedia": False}, sources=sources, get=shared,
                  gets={"openalex": None, "arxiv": None, "wikipedia": own})
        self.assertEqual({g[0] for name in sources for g in sources[name].got}, {"shared"})


class WebSearchEngineTest(Case):
    """`web_search_engine` chooses the adapter: DuckDuckGo's page through the shared `get`, or LangSearch through the `post` that the caller gives for `web_search`."""
    DDG = (b'<html><body><div id="links" class="results"><div class="result web-result"><h2 class="result__title">'
           b'<a rel="nofollow" class="result__a" href="https://ddg.example/a">t</a></h2></div></div></body></html>')
    PLAN = {"openalex": False, "arxiv": False, "wikipedia": False, "web_search": True, "wander_share": 0.0, "queue_low": 10**5, "queue_high": 100}

    @staticmethod
    def answer(*urls):
        return (200, {"content-type": "application/json"}, json.dumps({"code": 200, "data": {"webPages": {"value": [{"url": u} for u in urls]}}}).encode())

    def test_langsearch_is_asked_through_the_post_for_web_search_and_the_shared_get_is_never_used(self):
        calls = []

        def post(body):
            calls.append(body)
            return self.answer("https://ls.example/p")

        def shared(*args, **kw):
            raise AssertionError("the shared get")

        got = self.fill(dict(self.PLAN, web_search_engine="langsearch"), sources={}, get=shared, gets={"web_search": post})
        self.assertTrue(calls)
        for body in calls:
            self.assertEqual(set(body), {"query", "count"})
        rows = self.rows("WHERE source = 'web-search'")
        self.assertEqual({r[0] for r in rows}, {"https://ls.example/p"})
        self.assertEqual({r[6] for r in rows}, {"queued"})
        self.assertEqual(got["requests"]["web_search"], len(calls))

    def test_duckduckgo_is_asked_through_the_shared_get_by_default_and_when_the_plan_says_so(self):
        for plan in (dict(self.PLAN), dict(self.PLAN, web_search_engine="duckduckgo")):
            with self.subTest(plan=sorted(plan)):
                self.setUp()
                urls = []

                def shared(url, headers=None, timeout=None):
                    urls.append(url)
                    return 200, {"content-type": "text/html"}, self.DDG

                self.fill(plan, sources={}, get=shared)
                self.assertTrue(urls and all(u.startswith("https://html.duckduckgo.com/") for u in urls))
                self.assertEqual({r[0] for r in self.rows("WHERE source = 'web-search'")}, {"https://ddg.example/a"})

    def test_the_daily_number_of_queries_is_the_same_for_either_engine(self):
        calls = []

        def post(body):
            calls.append(body)
            return self.answer()

        self.fill(dict(self.PLAN, web_search_engine="langsearch", web_search_per_day=2), sources={}, gets={"web_search": post})
        self.assertEqual(len(calls), 2)
        self.fill(dict(self.PLAN, web_search_engine="langsearch", web_search_per_day=2), sources={}, gets={"web_search": post})
        self.assertEqual(len(calls), 2)   # the day's two are spent: nothing more is asked
        self.assertEqual(self.counters()[("2026-11-16", "web_search_queries")], 2)

    def test_a_refusal_of_langsearch_is_the_search_off_for_the_day_with_its_reason(self):
        def post(body):
            raise srcopenalex.SourceRefused("the LangSearch key file is refused: the key file must have mode 600")

        got = self.fill(dict(self.PLAN, web_search_engine="langsearch"), sources={}, gets={"web_search": post})
        self.assertEqual(list(got["refused"]), ["web_search"])
        self.assertIn("the LangSearch key file is refused", got["refused"]["web_search"])
        self.assertIn(("2026-11-16", "source_off:web_search"), self.counters())

    def test_the_plan_reader_of_a_refill_refuses_duckduckgo_for_the_search_with_the_engine_langsearch_too(self):
        for text in ("[sources]\nweb_search = duckduckgo\nweb_search_engine = langsearch\n", "[sources]\nweb_search_engine = langsearch\nweb_search = duckduckgo\n"):
            with self.subTest(text):
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "plan.txt"
                    path.write_text(text, encoding="utf-8")
                    with self.assertRaises(KbError) as caught:
                        discover.read_plan(str(path))
                    self.assertIn("line 3", str(caught.exception))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "plan.txt"
            path.write_text("[sources]\nweb_search = on\nweb_search_engine = langsearch\n", encoding="utf-8")
            self.assertEqual(discover.read_plan(str(path)), {"web_search": True, "web_search_engine": "langsearch"})

    def test_the_engine_is_one_of_the_two_words_in_the_plan_of_a_refill(self):
        self.assertEqual(discover.normalize_plan({"web_search_engine": "langsearch"})["web_search_engine"], "langsearch")
        for bad in ("bing", "LangSearch", "", None, True, 5, ["langsearch"]):
            with self.subTest(repr(bad)):
                with self.assertRaises(KbError):
                    discover.normalize_plan({"web_search_engine": bad})

    def test_a_post_with_one_argument_is_paced_like_a_get_with_three(self):
        calls = []

        def post(body):
            calls.append(len(self.clock.slept))
            return self.answer()

        self.fill(dict(self.PLAN, web_search_engine="langsearch", web_search_per_day=3, gap_web_search_s=30), sources={}, gets={"web_search": post})
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.clock.slept, [30, 30])   # before the second and the third, not before the first


class RefusalTest(Case):
    def test_a_source_that_refuses_is_off_for_the_rest_of_the_day_and_the_others_go_on(self):
        sources = self.sources(arxiv=Source("arxiv", refuse="status 429"))
        got = self.fill({"queue_high": 20, "wander_share": 0.0, "queue_low": 10**5}, sources=sources)
        self.assertEqual(len(sources["arxiv"].searches), 1)  # asked once, refused, not asked again
        self.assertGreater(len(sources["openalex"].searches), 1)
        self.assertGreater(len(sources["wikipedia"].searches), 1)
        self.assertEqual(got["refused"], {"arxiv": "status 429"})
        self.assertEqual(got["off"], ["arxiv"])
        self.assertEqual(self.counters()[("2026-11-16", "source_off:arxiv")], 1)
        self.assertEqual(self.log.of("discover", "refused")[0]["source"], "arxiv")
        self.assertEqual(self.log.of("discover", "refused")[0]["reason"], "status 429")

    def test_a_refusal_for_this_refill_only_stops_the_source_for_the_refill_and_writes_no_count_of_the_day(self):
        sources = self.sources(arxiv=Source("arxiv", refuse="status 429 (remaining 5, retry-after 2)", for_day=False))
        got = self.fill({"queue_high": 20, "wander_share": 0.0, "queue_low": 10**5}, sources=sources)
        self.assertEqual(len(sources["arxiv"].searches), 1)  # asked once, refused, not asked again in this refill
        self.assertGreater(len(sources["openalex"].searches), 1)
        self.assertGreater(len(sources["wikipedia"].searches), 1)
        self.assertEqual(got["refused"], {"arxiv": "status 429 (remaining 5, retry-after 2)"})
        self.assertEqual(got["off"], ["arxiv"])
        self.assertNotIn(("2026-11-16", "source_off:arxiv"), self.counters())
        line, = self.log.of("discover", "refused")
        self.assertEqual((line["source"], line["reason"]), ("arxiv", "status 429 (remaining 5, retry-after 2)"))

    def test_a_source_refused_for_one_refill_is_asked_again_by_the_next_refill_of_the_same_day(self):
        self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5}, sources=self.sources(arxiv=Source("arxiv", refuse="status 429", for_day=False)))
        later = self.sources()
        self.drain()
        self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5}, sources=later)
        self.assertGreater(len(later["arxiv"].searches), 0)
        self.assertNotIn("arxiv", [f["source"] for f in self.log.of("discover", "skipped") if f.get("source")])

    def test_a_refusal_on_each_of_two_days_is_counted_for_each_day_alone(self):
        for now in (NOW, LATER):
            self.drain()
            self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5}, sources=self.sources(arxiv=Source("arxiv", refuse="status 429")),
                      now=now)
        counters = self.counters()
        self.assertEqual((counters[("2026-11-16", "source_off:arxiv")], counters[("2026-11-17", "source_off:arxiv")]), (1, 1))

    def test_a_source_that_the_plan_turns_off_says_nothing_even_when_it_is_off_for_the_day(self):
        self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5}, sources=self.sources(arxiv=Source("arxiv", refuse="status 429")))
        self.log.lines.clear()
        self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5, "arxiv": False})
        self.assertNotIn("arxiv", [f.get("source") for f in self.log.of("discover", "skipped")])

    def test_a_source_that_the_plan_leaves_off_says_nothing_and_the_web_search_engine_is_left_off_by_default(self):
        self.fill({"queue_high": 5, "wander_share": 0.0}, sources=self.sources())
        self.assertEqual(self.log.of("discover", "skipped"), [])
        self.assertNotIn("web_search", [f.get("source") for _, _, f in self.log.lines])

    def test_it_stays_off_in_a_later_refill_of_the_same_day_and_is_asked_again_the_next_day(self):
        self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5}, sources=self.sources(arxiv=Source("arxiv", refuse="status 429")))
        later = self.sources()
        self.drain()
        self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5}, sources=later)
        self.assertEqual(later["arxiv"].searches, [])
        self.assertIn("arxiv", [f["source"] for f in self.log.of("discover", "skipped")])
        nextday = self.sources()
        self.drain()
        self.fill({"queue_high": 5, "wander_share": 0.0, "queue_low": 10**5}, sources=nextday, now=LATER)
        self.assertTrue(nextday["arxiv"].searches)

    def test_every_source_refusing_ends_the_refill_with_what_there_is(self):
        refusing = {n: Source(n, refuse="status 403") for n in ("openalex", "arxiv", "wikipedia")}
        got = self.fill({"wander_share": 0.0}, sources=refusing)
        self.assertEqual((got["added"], sorted(got["refused"])), (0, ["arxiv", "openalex", "wikipedia"]))
        self.assertEqual([len(s.searches) for s in refusing.values()], [1, 1, 1])

    def test_the_refusal_is_the_one_every_source_raises_and_a_fault_of_the_caller_is_not_one(self):
        source = Source("openalex")
        source.search = lambda q, get, limit, *m: (_ for _ in ()).throw(KbError("a fault of the caller"))
        with self.assertRaises(KbError):
            self.fill({"wander_share": 0.0}, sources=self.sources(openalex=source))
        self.assertEqual(self.counters(), {})

    def test_a_refusal_of_each_of_the_real_source_modules_is_caught_and_named(self):
        for name, module in (("arxiv", srcarxiv), ("openalex", srcopenalex), ("wikipedia", __import__("kb.srcwikipedia", fromlist=["x"]))):
            with self.subTest(source=name):
                self.setUp()
                get = lambda url, headers=None, timeout=None: (429, {}, b"")  # noqa: E731
                sources = {"openalex": srcopenalex, "arxiv": srcarxiv, "wikipedia": __import__("kb.srcwikipedia", fromlist=["x"])}
                got = discover.fill(self.conn, {"wander_share": 0.0, "openalex": name == "openalex", "arxiv": name == "arxiv",
                                                "wikipedia": name == "wikipedia"}, TOPICS, now=NOW, get=get, sources=sources, clock=self.clock,
                                    sleep=self.clock.sleep, **KW)
                self.assertEqual(list(got["refused"]), [name])
                self.assertTrue(got["refused"][name].startswith("status 429"))

    def test_a_429_with_budget_left_ends_only_the_refill_of_openalex_through_the_real_modules_and_of_no_other_source(self):
        for name in ("openalex", "arxiv", "wikipedia"):
            with self.subTest(source=name):
                self.setUp()
                get = lambda url, headers=None, timeout=None: (429, {"x-ratelimit-remaining": "5", "retry-after": "2"}, b"")  # noqa: E731
                sources = {"openalex": srcopenalex, "arxiv": srcarxiv, "wikipedia": __import__("kb.srcwikipedia", fromlist=["x"])}
                got = discover.fill(self.conn, {"wander_share": 0.0, "openalex": name == "openalex", "arxiv": name == "arxiv",
                                                "wikipedia": name == "wikipedia"}, TOPICS, now=NOW, get=get, sources=sources, clock=self.clock,
                                    sleep=self.clock.sleep, **KW)
                self.assertEqual(list(got["refused"]), [name])
                counted = ("2026-11-16", f"source_off:{name}") in self.counters()
                self.assertEqual(counted, name != "openalex")  # OpenAlex's is written for no day; the others stay for the day whatever the header says
                if name == "openalex":
                    self.assertEqual(got["refused"][name], "status 429 (remaining 5, retry-after 2)")


class WanderTest(Case):
    def keep(self, number, depth=0, source="openalex"):
        self.conn.execute("INSERT INTO candidates (identity_key, address, source, source_id, depth, status, added, updated) "
                          "VALUES (?, ?, ?, ?, ?, 'kept', 'n', 'n')", (f"https://k.example.org/{number}", f"https://k.example.org/{number}", source,
                                                                        f"openalex:W{number}", depth))

    def wanderer(self, found=None):
        source = Source("openalex")
        source.wander = lambda kept, get, per_work, max_depth, seen=(): (source.wanders.append((list(kept), per_work, max_depth, set(seen))),
                                                                          found or {"candidates": [], "rejected": []})[1]
        return source

    def test_kept_works_are_walked_from_one_level_at_a_time_with_the_plans_numbers(self):
        for n in (1, 2, 3):
            self.keep(n)
        source = self.wanderer()
        self.fill({"queue_high": 100, "wander_share": 0.5, "wander_per_work": 5, "wander_depth": 2, "queue_low": 10**5},
                  sources=self.sources(openalex=source))
        (kept, per_work, depth, seen), = source.wanders
        self.assertEqual((kept, per_work, depth), ([("openalex:W1", 0), ("openalex:W2", 0), ("openalex:W3", 0)], 5, 2))
        self.assertEqual(seen, {"openalex:W1", "openalex:W2", "openalex:W3"})

    def test_no_more_kept_works_are_walked_than_the_wander_part_can_hold(self):
        for n in range(1, 31):
            self.keep(n)
        source = self.wanderer()
        self.fill({"queue_high": 20, "wander_share": 0.5, "wander_per_work": 5, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(len(source.wanders[0][0]), 2)  # a wander part of 10 rows, 5 from each kept work

    def test_a_kept_work_is_walked_once_and_the_next_refill_goes_on_with_the_next(self):
        for n in range(1, 7):
            self.keep(n)
        source = self.wanderer()
        plan = {"queue_high": 20, "wander_share": 0.5, "wander_per_work": 5, "queue_low": 10**5}
        for _ in range(3):
            self.drain()
            self.fill(plan, sources=self.sources(openalex=source))
        walked = [[k[0] for k in w[0]] for w in source.wanders]
        self.assertEqual(walked, [["openalex:W1", "openalex:W2"], ["openalex:W3", "openalex:W4"], ["openalex:W5", "openalex:W6"]])
        self.fill(plan, sources=self.sources(openalex=source))
        self.assertEqual(len(source.wanders), 3)  # nothing is left to walk from, and no request is made
        self.assertEqual(self.counters()[("permanent", "walked:W1")], 1)

    def test_what_is_found_is_queued_one_level_deeper_with_no_topic_and_the_source_of_the_work(self):
        self.keep(1)
        found = {"candidates": [candidate("https://w.example.org/a", found_from="openalex:W1", depth=1, source_id="openalex:W2000001")],
                 "rejected": [candidate("https://w.example.org/b.pdf", found_from="openalex:W1", depth=1)]}
        self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, sources=self.sources(openalex=self.wanderer(found)))
        row = self.rows("WHERE address = 'https://w.example.org/a'")[0]
        self.assertEqual((row[2], row[3], row[4], row[5], row[6]), (None, None, 1, "openalex:W1", "queued"))
        self.assertEqual(self.rows("WHERE address = 'https://w.example.org/b.pdf'")[0][6:], ("rejected", "type"))

    def test_a_work_of_another_source_or_at_the_depth_limit_is_not_walked_from(self):
        self.keep(1, depth=2)
        self.keep(2, source="arxiv")
        source = self.wanderer()
        self.fill({"queue_high": 50, "wander_share": 0.5, "wander_depth": 2, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(source.wanders, [])

    def test_with_the_source_off_or_refused_nothing_is_walked(self):
        self.keep(1)
        source = self.wanderer()
        self.fill({"queue_high": 50, "wander_share": 0.5, "openalex": False, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(source.wanders, [])

    def test_a_refusal_during_a_walk_keeps_what_was_found_and_does_not_mark_the_work_as_walked(self):
        self.keep(1)
        partial = {"candidates": [candidate("https://w.example.org/p", found_from="openalex:W1", depth=1)], "rejected": []}
        source = Source("openalex")

        def wander(kept, get, per_work, max_depth, seen=()):
            error = srcopenalex.SourceRefused("status 429")
            error.partial = partial
            raise error

        source.wander = wander
        got = self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(got["added"], 1)
        self.assertEqual(got["refused"], {"openalex": "status 429"})
        self.assertNotIn(("permanent", "walked:W1"), self.counters())
        self.assertIn(("2026-11-16", "source_off:openalex"), self.counters())

    def test_a_refusal_for_this_refill_during_a_walk_keeps_the_rows_leaves_the_work_to_walk_again_and_writes_no_count_of_the_day(self):
        self.keep(1)
        partial = {"candidates": [candidate("https://w.example.org/q", found_from="openalex:W1", depth=1)], "rejected": []}
        source = Source("openalex")

        def wander(kept, get, per_work, max_depth, seen=()):
            error = srcopenalex.SourceRefused("status 429 (remaining 4, retry-after none)", for_day=False)
            error.partial = partial
            raise error

        source.wander = wander
        got = self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(got["added"], 1)
        self.assertEqual(got["refused"], {"openalex": "status 429 (remaining 4, retry-after none)"})
        self.assertNotIn(("permanent", "walked:W1"), self.counters())
        self.assertNotIn(("2026-11-16", "source_off:openalex"), self.counters())

    def test_a_network_failure_during_a_walk_writes_no_count_of_the_day(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D, step 2a: the refusal is the one OpenAlex gives
        self.keep(1)
        source = Source("openalex")

        def down(url, headers=None, timeout=None):
            raise srcopenalex.NetworkFailed("the request was refused or failed")

        def wander(kept, get, per_work, max_depth, seen=()):
            srcopenalex._fetch(down, "https://api.openalex.org/works?filter=cites:W1")

        source.wander = wander
        got = self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertIn("openalex", got["refused"])
        self.assertNotIn(("2026-11-16", "source_off:openalex"), self.counters())
        self.assertNotIn(("2026-11-16", "source_off:openalex-walk"), self.counters())

    def test_the_walk_is_counted_as_a_request_and_said_in_the_log(self):
        self.keep(1)
        got = self.fill({"queue_high": 20, "wander_share": 1.0, "queue_low": 10**5}, sources=self.sources(openalex=self.wanderer()))
        self.assertEqual(got["requests"], {"openalex": 1})
        self.assertEqual([f["source"] for f in self.log.of("discover", "ok")], ["openalex"])

    def test_the_walk_is_given_the_plans_works_per_kept_work_and_depth_and_every_kept_work_as_seen(self):
        for n in range(1, 31):
            self.keep(n)
        source = self.wanderer()
        self.fill({"queue_high": 40, "wander_share": 0.5, "wander_per_work": 4, "wander_depth": 1, "queue_low": 10**5},
                  sources=self.sources(openalex=source))
        (kept, per_work, depth, seen), = source.wanders
        self.assertEqual((per_work, depth, len(kept), len(seen)), (4, 1, 5, 30))  # a wander part of 20 rows: five works of four

    def test_after_openalex_refused_in_the_topic_phase_nothing_is_walked(self):
        self.keep(1)
        source = self.wanderer()
        source.refuse = "status 429"
        got = self.fill({"queue_high": 40, "wander_share": 0.5, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(got["off"], ["openalex"])
        self.assertEqual(source.wanders, [])

    def test_the_number_of_kept_works_walked_is_the_wander_part_over_the_works_per_work_rounded_down(self):
        for n in range(1, 31):
            self.keep(n)
        source = self.wanderer()
        self.fill({"queue_high": 20, "wander_share": 0.6, "wander_per_work": 5, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual([len(w[0]) for w in source.wanders], [2])  # a wander part of 12 rows: two works of five, and two rows are left

    def test_a_wander_part_smaller_than_one_works_share_still_walks_one_work(self):
        for n in (1, 2, 3):
            self.keep(n)
        source = self.wanderer()
        self.fill({"queue_high": 10, "wander_share": 0.3, "wander_per_work": 5, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual([len(w[0]) for w in source.wanders], [1])

    def test_a_walk_adds_no_more_than_its_share_and_a_work_with_rows_left_over_is_walked_again_until_none_is(self):
        self.keep(1)
        rows = [candidate(f"https://w{i}.example{i}.org/a", found_from="openalex:W1", depth=1) for i in range(5)]
        source = self.wanderer({"candidates": rows, "rejected": []})
        plan = {"queue_high": 5, "wander_share": 0.4, "wander_per_work": 5, "queue_low": 10**5}  # a share of two rows, and no topics
        added = []
        for _ in range(3):
            self.drain()
            added.append(self.fill(plan, topics=[], sources=self.sources(openalex=source)))
        self.assertEqual([g["added"] for g in added], [2, 2, 1])  # five rows, two at a time; the rows taken before are found again and skipped
        self.assertEqual([g["walked"] for g in added], [0, 0, 1])
        self.assertEqual(self.counters()[("permanent", "walked:W1")], 1)
        self.assertEqual(len(source.wanders), 3)
        self.assertEqual(len(self.rows("WHERE status IN ('queued', 'failed')")), 5)      # each row once: drained, or still queued

    def test_of_two_works_walked_together_the_one_with_rows_left_over_is_walked_again_and_the_other_is_not(self):
        self.keep(1)
        self.keep(2)
        rows = [candidate("https://one.example1.org/a", found_from="openalex:W1", depth=1)]
        rows += [candidate(f"https://two{i}.example{i}.org/a", found_from="openalex:W2", depth=1) for i in range(3)]
        source = self.wanderer({"candidates": rows, "rejected": []})
        got = self.fill({"queue_high": 3, "wander_share": 0.67, "wander_per_work": 1, "queue_low": 10**5}, topics=[], sources=self.sources(openalex=source))
        self.assertEqual(got["added"], 2)  # a share of two rows: the one row of the first work, and the first of the three of the second
        self.assertEqual(got["walked"], 1)
        self.assertEqual(self.counters().get(("permanent", "walked:W1")), 1)
        self.assertNotIn(("permanent", "walked:W2"), self.counters())

    def test_a_walk_after_a_topic_phase_that_added_rows_still_takes_its_own_share(self):
        self.keep(1)
        found = {"candidates": [candidate(f"https://w{i}.example{i}.net/a", found_from="openalex:W1", depth=1) for i in range(2)], "rejected": []}
        got = self.fill({"queue_high": 20, "wander_share": 0.2, "wander_per_work": 5, "queue_low": 10**5}, sources=self.sources(openalex=self.wanderer(found)))
        self.assertEqual(len(self.rows("WHERE topic IS NOT NULL")), 12)  # the topic rows (more than the walk's share of four)
        self.assertEqual(len(self.rows("WHERE topic IS NULL AND status = 'queued'")), 2)  # and the two rows of the walk, on top of them
        self.assertEqual((got["added"], got["walked"]), (14, 1))

    def test_a_row_rejected_for_its_type_takes_no_room_so_it_is_recorded_and_does_not_keep_a_work_from_being_walked_for_good(self):
        self.keep(1)
        found = {"candidates": [candidate("https://w.example1.org/a", found_from="openalex:W1", depth=1)],
                 "rejected": [candidate("https://repo.example.edu/a.pdf", found_from="openalex:W1", depth=1)]}
        got = self.fill({"queue_high": 5, "wander_share": 0.2, "wander_per_work": 5, "queue_low": 10**5}, topics=[],
                        sources=self.sources(openalex=self.wanderer(found)))
        self.assertEqual((got["added"], got["rejected"]), (1, 1))  # a share of one row: the candidate takes it, the rejected row takes none
        self.assertEqual(got["walked"], 1)

    def test_a_full_queue_during_the_walk_leaves_the_work_to_be_walked_again(self):
        self.keep(1)

        def wander(kept, get, per_work, max_depth, seen=()):
            for i in range(40):
                crawlqueue.enqueue(self.conn, candidate(f"https://writer{i}.example.net/x"), limits={"queued_total": 10**6, "queued_per_domain": 10**6},
                                   now=NOW, **KW)
            return {"candidates": [candidate("https://w.example.org/a", found_from="openalex:W1", depth=1)], "rejected": []}

        source = Source("openalex")
        source.wander = wander
        got = self.fill({"queue_high": 100, "wander_share": 1.0, "queued_total": 40, "queue_low": 10**5}, topics=[], sources=self.sources(openalex=source))
        self.assertTrue(got["capped"])
        self.assertEqual(got["walked"], 0)
        self.assertNotIn(("permanent", "walked:W1"), self.counters())

    def test_a_refusal_is_recorded_before_what_was_found_before_it_is_stored(self):
        self.keep(1)

        def wander(kept, get, per_work, max_depth, seen=()):
            error = srcopenalex.SourceRefused("status 429")
            error.partial = {"candidates": [dict(candidate("https://w.example.org/a"), source="nonsense")], "rejected": []}
            raise error

        source = Source("openalex")
        source.wander = wander
        with self.assertRaises(KbError):  # the row is not one the queue takes: a fault of the source, which is not swallowed
            self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, topics=[], sources=self.sources(openalex=source))
        self.assertEqual(self.counters()[("2026-11-16", "source_off:openalex")], 1)

    def test_a_work_kept_twice_is_walked_from_once(self):
        for key in ("k1", "k2"):
            self.conn.execute("INSERT INTO candidates (identity_key, address, source, source_id, depth, status, added, updated) "
                              "VALUES (?, ?, 'openalex', 'openalex:W1', 0, 'kept', 'n', 'n')", (key, f"https://k.example.org/{key}"))
        source = self.wanderer()
        self.fill({"queue_high": 50, "wander_share": 0.5, "wander_per_work": 5, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual([w[0] for w in source.wanders], [[("openalex:W1", 0)]])

    def test_a_wander_share_of_nothing_walks_nowhere(self):
        self.keep(1)
        source = self.wanderer()
        self.fill({"queue_high": 50, "wander_share": 0.0}, sources=self.sources(openalex=source))
        self.assertEqual(source.wanders, [])


    def refusing_walk(self, reason, status=None, for_day=True, address="https://w.example.org/r"):
        source = Source("openalex", rows_for("openalex"))
        partial = {"candidates": [candidate(address, found_from="openalex:W1", depth=1)], "rejected": []}

        def wander(kept, get, per_work, max_depth, seen=()):
            source.wanders.append(list(kept))
            error = srcopenalex.SourceRefused(reason, status=status, for_day=for_day)
            error.partial = partial
            raise error

        source.wander = wander
        return source

    def test_a_walk_refused_for_a_status_other_than_401_403_and_429_ends_only_the_walk_for_the_day(self):
        for status in (400, 404, 500, 503):
            with self.subTest(status=status):
                self.conn.execute("DELETE FROM counters")
                self.conn.execute("DELETE FROM candidates")
                self.conn.commit()
                self.log.lines.clear()
                self.keep(1)
                source = self.refusing_walk(f"status {status}", status=status, address=f"https://w.example.org/s{status}")
                got = self.fill({"queue_high": 50, "wander_share": 0.5, "queue_low": 10**5}, sources=self.sources(openalex=source))
                self.assertEqual(got["refused"], {"openalex": f"walk: status {status}"})
                counters = self.counters()
                self.assertNotIn(("2026-11-16", "source_off:openalex"), counters)
                self.assertEqual(counters[("2026-11-16", "source_off:openalex-walk")], 1)
                self.assertNotIn(("permanent", "walked:W1"), counters)
                self.assertIn(f"https://w.example.org/s{status}", [r[0] for r in self.rows()])   # the rows found before the refusal are kept
                refused = self.log.of("discover", "refused")
                self.assertEqual([(f["source"], f["reason"]) for f in refused], [("openalex", f"walk: status {status}")])
                self.assertNotIn("openalex", got["off"])

    def test_a_later_refill_of_the_day_after_a_walk_refusal_searches_openalex_and_does_not_walk(self):
        self.keep(1)
        source = self.refusing_walk("status 400", status=400)
        self.fill({"queue_high": 50, "wander_share": 0.5, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(len(source.wanders), 1)
        searches = len(source.searches)
        self.drain()
        self.log.lines.clear()
        got = self.fill({"queue_high": 50, "wander_share": 0.5, "queue_low": 10**5}, sources=self.sources(openalex=source))
        self.assertEqual(len(source.wanders), 1)                     # no second walk that day
        self.assertGreater(len(source.searches), searches)           # the search is still asked
        self.assertNotIn("openalex", got["refused"])
        self.assertEqual(got["requests"].get("openalex", 0), len(source.searches) - searches)   # the skipped walk counts no request
        skipped = [f for f in self.log.of("discover", "skipped") if f.get("source") == "openalex"]
        self.assertEqual([f["reason"] for f in skipped], ["the walk is off for the day"])
        self.fill({"queue_high": 50, "wander_share": 0.5, "queue_low": 10**5}, now=LATER, sources=self.sources(openalex=source))
        self.assertEqual(len(source.wanders), 2)                     # the next day walks again

    def test_the_walk_off_count_is_written_before_the_rows_are_stored(self):
        self.keep(1)

        def wander(kept, get, per_work, max_depth, seen=()):
            error = srcopenalex.SourceRefused("status 400", status=400)
            error.partial = {"candidates": [dict(candidate("https://w.example.org/a"), source="nonsense")], "rejected": []}
            raise error

        source = Source("openalex")
        source.wander = wander
        with self.assertRaises(KbError):
            self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, topics=[], sources=self.sources(openalex=source))
        self.assertEqual(self.counters()[("2026-11-16", "source_off:openalex-walk")], 1)

    def test_a_walk_refused_with_401_403_a_day_ending_429_or_no_status_turns_openalex_off_for_the_day_as_before(self):
        cases = [("status 401", 401), ("status 403", 403), ("status 429 (remaining none, retry-after none)", 429),
                 ("status 429 (remaining 0, retry-after 30)", 429), ("the answer repeats the key, so it is not used", None),
                 ("the OpenAlex key file is refused: the key file must have mode 600", None),
                 ("the address is not one that the key may be sent to", None), ("the request was refused or failed", None),
                 ("the answer is not a JSON object", None)]
        for reason, status in cases:
            with self.subTest(reason=reason):
                self.conn.execute("DELETE FROM counters")
                self.conn.execute("DELETE FROM candidates")
                self.conn.commit()
                self.keep(1)
                source = self.refusing_walk(reason, status=status)
                got = self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, topics=[], sources=self.sources(openalex=source))
                self.assertEqual(got["refused"], {"openalex": reason})
                counters = self.counters()
                self.assertEqual(counters[("2026-11-16", "source_off:openalex")], 1)
                self.assertNotIn(("2026-11-16", "source_off:openalex-walk"), counters)

    def test_a_walk_refused_with_a_429_for_this_refill_only_is_handled_as_before(self):
        self.keep(1)
        source = self.refusing_walk("status 429 (remaining 4, retry-after none)", status=429, for_day=False)
        got = self.fill({"queue_high": 50, "wander_share": 1.0, "queue_low": 10**5}, topics=[], sources=self.sources(openalex=source))
        self.assertEqual(got["refused"], {"openalex": "status 429 (remaining 4, retry-after none)"})
        counters = self.counters()
        self.assertNotIn(("2026-11-16", "source_off:openalex"), counters)
        self.assertNotIn(("2026-11-16", "source_off:openalex-walk"), counters)


class NoChangeTest(Case):
    def test_a_refill_only_inserts_rows_and_only_changes_counters_whatever_the_sources_answer(self):
        self.conn.execute("INSERT INTO candidates (identity_key, address, source, source_id, depth, status, added, updated) "
                          "VALUES ('k', 'https://k.example.org/1', 'openalex', 'openalex:W1', 0, 'kept', 'n', 'n')")
        found = {"candidates": [candidate("https://w.example.org/a", found_from="openalex:W1", depth=1)],
                 "rejected": [candidate("https://repo.example.edu/a.pdf", found_from="openalex:W1", depth=1)]}
        walker = Source("openalex", rows_for("openalex"))
        walker.wander = lambda *a, **k: found
        statements = []
        self.conn.set_trace_callback(statements.append)
        self.fill({"queue_high": 60, "wander_share": 0.5, "queue_low": 10**5}, sources=self.sources(openalex=walker, arxiv=Source("arxiv", refuse="status 429")),
                  is_blocked=lambda a: "owner" if "wikipedia.example.org/" in a and a.endswith("/1") else None)
        self.fill({"queue_high": 60, "wander_share": 0.5, "queue_low": 10**5}, sources=self.sources(openalex=walker), is_blocked=lambda a: None)
        self.conn.set_trace_callback(None)
        changes = [" ".join(s.lower().split()) for s in statements if " ".join(s.lower().split()).startswith(("update", "delete", "drop", "alter", "replace",
                                                                                                               "insert or replace"))]
        self.assertTrue(changes)
        for sql in changes:
            self.assertTrue(sql.startswith("update counters set n = n + 1 where day"), sql)  # the one change there is, and it is on counters
        self.assertFalse([s for s in statements if "candidates" in s.lower() and not s.lower().lstrip().startswith(("select", "insert"))])

    def test_the_kept_rows_and_every_row_there_was_are_as_they_were_after_a_refill(self):
        for n in (1, 2):
            self.conn.execute("INSERT INTO candidates (identity_key, address, source, source_id, depth, status, reason, book_id, tries, added, updated) "
                              "VALUES (?, ?, 'openalex', ?, 0, 'kept', 'r', 'book', 2, 'then', 'then')", (f"k{n}", f"https://k.example.org/{n}", f"openalex:W{n}"))
        before = self.rows()
        self.fill({"queue_high": 30, "wander_share": 0.5, "queue_low": 10**5})
        after = self.rows()
        self.assertEqual(after[:len(before)], before)
        self.assertGreater(len(after), len(before))


class PaceTest(Case):
    def test_the_gap_of_a_source_is_slept_between_two_requests_to_it_and_not_before_the_first(self):
        class Asking(Source):
            def search(inner, query, get, limit, *more):
                get(f"https://api.example.org/{inner.name}")  # the request, made through the get that the refill paces
                return super().search(query, get, limit, *more)

        times = {"openalex": [], "wikipedia": []}

        def get(url, headers=None, timeout=None):
            times[url.rsplit("/", 1)[1]].append(self.clock.now)
            return 200, {}, b"{}"

        sources = {"openalex": Asking("openalex"), "arxiv": Source("arxiv"), "wikipedia": Asking("wikipedia")}
        self.fill({"queue_high": 30, "wander_share": 0.0, "gap_openalex_s": 2, "gap_wikipedia_s": 5, "arxiv": False}, sources=sources, get=get)
        for name, gap in (("openalex", 2.0), ("wikipedia", 5.0)):
            seen = times[name]
            self.assertGreaterEqual(len(seen), 3, name)
            self.assertTrue(all(b - a >= gap for a, b in zip(seen, seen[1:])), (name, seen))
        self.assertEqual((times["openalex"][0], times["wikipedia"][0]), (1000.0, 1000.0))  # the first request to a source waited for nothing

    def test_wikipedias_pause_is_kept_between_its_requests(self):
        events = []

        def get(url, headers=None, timeout=None):
            events.append(("get", url, self.clock.now))
            return 200, {}, open(FIXTURES / "wikipedia_empty.json", "rb").read()

        from kb import srcwikipedia
        sources = {"openalex": Source("openalex"), "arxiv": Source("arxiv"), "wikipedia": srcwikipedia}
        self.fill({"queue_high": 30, "wander_share": 0.0, "openalex": False, "arxiv": False, "gap_wikipedia_s": 4, "queue_low": 10**5},
                  sources=sources, get=get)
        times = [t for _, _, t in events]
        self.assertGreaterEqual(len(times), 3)
        self.assertTrue(all(b - a >= 4.0 for a, b in zip(times, times[1:])), times)

    def test_openalexs_pause_is_kept_between_the_three_requests_of_a_walk_too(self):
        for n in (1,):
            self.conn.execute("INSERT INTO candidates (identity_key, address, source, source_id, depth, status, added, updated) "
                              "VALUES ('k', 'https://k.example.org/1', 'openalex', 'openalex:W1000001', 0, 'kept', 'n', 'n')")
        times = []

        def get(url, headers=None, timeout=None):
            times.append(self.clock.now)
            if "/works/W1000001" in url:
                return ok(openalex_fixture("openalex_work_refs.json"))
            if "cites%3A" in url or "cites:" in url:
                return ok(openalex_fixture("openalex_citing.json"))
            return ok(openalex_fixture("openalex_refs_batch.json"))

        sources = {"openalex": srcopenalex, "arxiv": Source("arxiv"), "wikipedia": Source("wikipedia")}
        self.fill({"queue_high": 100, "wander_share": 1.0, "gap_openalex_s": 1.5, "arxiv": False, "wikipedia": False, "queue_low": 10**5},
                  sources=sources, get=get)
        self.assertEqual(len(times), 3)
        self.assertTrue(all(b - a >= 1.5 for a, b in zip(times, times[1:])), times)

    def test_arxiv_is_asked_through_the_pacer_that_was_given_and_never_wrapped_a_second_time(self):
        calls = []

        class Pace:
            def wait(self):
                calls.append("wait")

        class Arxiv(Source):
            def search(self, query, get, limit, pacer):
                calls.append(pacer)
                return super().search(query, get, limit)

        pace = Pace()
        self.fill({"queue_high": 5, "wander_share": 0.0, "openalex": False, "wikipedia": False}, sources=self.sources(arxiv=Arxiv("arxiv")),
                  arxiv_pacer=pace)
        self.assertTrue(calls and all(c is pace for c in calls))
        self.assertEqual(self.clock.slept, [])

    def test_without_a_pacer_given_arxiv_gets_one_that_keeps_three_seconds_at_the_least(self):
        seen = []

        class Arxiv(Source):
            def search(self, query, get, limit, pacer):
                seen.append(pacer)
                pacer.wait()
                return super().search(query, get, limit)

        self.fill({"queue_high": 20, "wander_share": 0.0, "openalex": False, "wikipedia": False, "gap_arxiv_s": 1}, sources=self.sources(arxiv=Arxiv("arxiv")))
        self.assertIsInstance(seen[0], srcarxiv.Pacer)
        self.assertTrue(all(s >= 3.0 for s in self.clock.slept), self.clock.slept)
        self.assertEqual(len({id(p) for p in seen}), 1)  # one pacer for the whole refill

    def test_a_longer_plan_gap_for_arxiv_is_the_pacers(self):
        seen = []

        class Arxiv(Source):
            def search(self, query, get, limit, pacer):
                seen.append(pacer)
                return super().search(query, get, limit)

        self.fill({"queue_high": 5, "wander_share": 0.0, "openalex": False, "wikipedia": False, "gap_arxiv_s": 9}, sources=self.sources(arxiv=Arxiv("arxiv")))
        self.assertEqual(seen[0].gap, 9)


class WebSearchTest(Case):
    def test_web_search_is_asked_last_only_when_the_plan_switches_it_on_and_up_to_its_daily_number(self):
        web = Source("web_search", rows_for("web"))
        sources = dict(self.sources(), web_search=web)
        self.fill({"queue_high": 100, "wander_share": 0.0, "web_search": True, "web_search_per_day": 2, "queue_low": 10**5}, sources=sources)
        self.assertEqual(len(web.searches), 2)
        self.assertEqual(self.counters()[("2026-11-16", "web_search_queries")], 2)
        more = Source("web_search", rows_for("web"))
        self.fill({"queue_high": 100, "wander_share": 0.0, "web_search": True, "web_search_per_day": 2, "queue_low": 10**5},
                  sources=dict(self.sources(), web_search=more))
        self.assertEqual(more.searches, [])
        self.assertIn("the daily number of queries is reached", [f.get("reason") for f in self.log.of("discover", "skipped")])
        again = Source("web_search", rows_for("web"))
        self.fill({"queue_high": 100, "wander_share": 0.0, "web_search": True, "web_search_per_day": 2, "queue_low": 10**5}, now=LATER,
                  sources=dict(self.sources(), web_search=again))
        self.assertEqual(len(again.searches), 2)

    def test_web_search_off_is_never_asked_even_when_a_module_is_there(self):
        web = Source("web_search", rows_for("web"))
        self.fill({"queue_high": 20, "wander_share": 0.0}, sources=dict(self.sources(), web_search=web))
        self.assertEqual(web.searches, [])

    def engine_page(self, name="ddg_results.html", status=200, urls=None):
        def get(url, headers=None, timeout=None):
            if urls is not None:
                urls.append(url)
            return status, {"content-type": "text/html; charset=utf-8"}, (FIXTURES / name).read_bytes()

        return get

    def test_the_real_module_is_the_default_and_its_pages_are_queued_as_web_search_rows(self):
        urls = []
        got = self.fill({"queue_high": 20, "wander_share": 0.0, "web_search": True, "openalex": False, "arxiv": False, "wikipedia": False},
                        sources={}, get=self.engine_page(urls=urls))
        self.assertTrue(urls and all(u.startswith("https://html.duckduckgo.com/html/?q=") for u in urls))
        rows = self.rows()
        self.assertEqual({r[1] for r in rows}, {"web-search"})
        self.assertIn("https://example.org/control/theory", [r[0] for r in rows])
        self.assertGreater(got["added"], 0)
        self.assertEqual(self.counters()[("2026-11-16", "web_search_queries")], len(urls))

    def test_a_page_that_asks_for_a_challenge_turns_the_engine_off_for_the_day_and_is_not_asked_again(self):
        urls = []
        plan = {"queue_high": 20, "wander_share": 0.0, "web_search": True, "openalex": False, "arxiv": False, "wikipedia": False, "queue_low": 10**5}
        got = self.fill(plan, sources={}, get=self.engine_page("ddg_challenge.html", urls=urls))
        self.assertEqual(len(urls), 1)
        self.assertEqual(list(got["refused"]), ["web_search"])
        self.assertEqual(self.counters()[("2026-11-16", "source_off:web_search")], 1)
        self.fill(plan, sources={}, get=self.engine_page("ddg_results.html", urls=urls))
        self.assertEqual(len(urls), 1)  # off for the rest of the day
        self.fill(plan, sources={}, get=self.engine_page("ddg_results.html", urls=urls), now=LATER)
        self.assertGreater(len(urls), 1)  # asked again the next day

    def test_with_the_plan_leaving_web_search_off_the_engine_is_never_asked(self):
        urls = []
        self.fill({"queue_high": 20, "wander_share": 0.0}, sources={"openalex": Source("openalex"), "arxiv": Source("arxiv"), "wikipedia": Source("wikipedia")},
                  get=self.engine_page(urls=urls))
        self.assertEqual(urls, [])

    def test_the_engine_is_asked_last_after_the_other_sources_of_a_pick(self):
        order = []

        class Ordered(Source):
            def search(self, query, get, limit, *more, page=1):
                order.append(self.name)
                return super().search(query, get, limit, *more)

        sources = {n: Ordered(n, rows_for(n, 1)) for n in ("openalex", "arxiv", "wikipedia", "web_search")}
        sources["web_search"].rows = rows_for("web", 1)
        self.fill({"queue_high": 4, "wander_share": 0.0, "queries_per_topic": 1, "web_search": True}, sources=sources)
        self.assertEqual(order[:4], ["openalex", "arxiv", "wikipedia", "web_search"])

    def test_a_per_day_number_of_nothing_asks_nothing(self):
        web = Source("web_search", rows_for("web"))
        self.fill({"queue_high": 20, "wander_share": 0.0, "web_search": True, "web_search_per_day": 0}, sources=dict(self.sources(), web_search=web))
        self.assertEqual(web.searches, [])


class LogTest(Case):
    def test_the_steps_and_outcomes_are_those_of_the_spec_and_each_row_has_its_line(self):
        self.fill({"queue_high": 10, "wander_share": 0.0}, is_blocked=lambda a: "owner" if "arxiv.example.org" in a else None)
        steps = {s for s, _, _ in self.log.lines}
        outcomes = {o for _, o, _ in self.log.lines}
        self.assertTrue(steps <= {"discover", "enqueue", "block"}, steps)
        self.assertTrue(outcomes <= {"ok", "skipped", "rejected", "failed", "blocked", "held", "refused", "tripped"}, outcomes)
        rows = self.rows()
        self.assertEqual(len(self.log.of("enqueue", "ok")) + len(self.log.of("block", "blocked")), len(rows))
        self.assertTrue(self.log.of("discover", "ok"))

    def test_a_line_names_the_row_by_address_and_never_holds_a_query_or_a_key(self):
        self.fill({"queue_high": 10, "wander_share": 0.0})
        for step, outcome, fields in self.log.lines:
            self.assertNotIn("query", fields)
            self.assertNotIn("found_from", fields)
        self.assertTrue(all("candidate" in f for f in self.log.of("enqueue")))

    def test_with_no_log_nothing_is_logged_and_nothing_fails(self):
        self.assertGreater(self.fill({"queue_high": 5, "wander_share": 0.0}, log=None)["added"], 0)

    def test_a_log_that_fails_is_not_swallowed(self):
        def broken(step, outcome, **fields):
            raise OSError("the log is full")

        with self.assertRaises(OSError):
            self.fill({"queue_high": 5, "wander_share": 0.0}, log=broken)


class IntegrationTest(Case):
    def test_the_real_source_modules_with_a_fake_get_fill_the_queue_from_the_fixtures(self):
        urls = []

        def get(url, headers=None, timeout=None):
            urls.append(url)
            if "api.openalex.org" in url:
                return ok(openalex_fixture("openalex_search.json"))
            if "export.arxiv.org" in url:
                return 200, {"content-type": "application/atom+xml"}, (FIXTURES / "arxiv_search.xml").read_bytes()
            return ok((FIXTURES / "wikipedia_search.json").read_bytes())

        from kb import srcwikipedia
        sources = {"openalex": srcopenalex, "arxiv": srcarxiv, "wikipedia": srcwikipedia}
        got = self.fill({"queue_high": 30, "wander_share": 0.0, "queries_per_topic": 1}, sources=sources, get=get)
        self.assertGreater(got["added"], 5)
        hosts = {u.split("/")[2] for u in urls}
        self.assertEqual(hosts, {"api.openalex.org", "export.arxiv.org", "en.wikipedia.org"})
        by_source = {r[1] for r in self.rows()}
        self.assertEqual(by_source, {"openalex", "arxiv", "wikipedia"})
        self.assertTrue(any(r[0] == "https://arxiv.org/abs/2401.00001" for r in self.rows()))
        self.assertEqual(self.rows("WHERE status = 'rejected'")[0][7], "type")  # the PDF-only work of the search fixture

    def test_a_topic_weight_the_topics_file_takes_is_one_the_queue_takes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "topics.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write("[core weight=999999]\nControl theory\n")
            topics = crawltopics.read_topics(path)
            with open(path, "w", encoding="utf-8") as f:
                f.write("[core weight=1000000]\nControl theory\n")
            with self.assertRaises(KbError):
                crawltopics.read_topics(path)
        got = self.fill({"queue_high": 5, "wander_share": 0.0}, topics=topics)
        self.assertGreater(got["added"], 0)
        self.assertEqual({r[3] for r in self.rows()}, {999999})

    def test_with_no_address_functions_given_and_none_built_the_refill_refuses_and_says_so(self):
        try:
            import kb.webaddr  # noqa: F401
        except ImportError:
            with self.assertRaises(KbError) as cm:
                discover.fill(self.conn, {"wander_share": 0.0}, TOPICS, now=NOW, get=lambda *a, **k: None, sources=self.sources(),
                              clock=self.clock, sleep=self.clock.sleep)
            self.assertIn("webaddr", str(cm.exception))

    def test_the_arguments_are_checked_before_anything_is_asked(self):
        sources = self.sources()
        for kw in ({"now": "2026-11-16"}, {"now": None}, {"now": "2026-13-45T10:00:00Z"}, {"get": "not a function"}, {"chat": "not a function"},
                   {"sources": []}, {"sources": {"openalex": 5}}, {"log": "not a function"}, {"cache": []}, {"is_blocked": "x"},
                   {"clock": 5}, {"sleep": None}):
            with self.subTest(kw=kw):
                call = dict(plan={}, topics=TOPICS, now=NOW, get=lambda *a, **k: None, sources=sources, **KW)
                call.update(kw)
                with self.assertRaises(KbError):
                    discover.fill(self.conn, call.pop("plan"), call.pop("topics"), **call)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])

    def test_no_topics_asks_no_topic_query_and_only_walks(self):
        sources = self.sources()
        got = self.fill({"queue_high": 20}, topics=[], sources=sources)
        self.assertEqual(got["added"], 0)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])


class CommandTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = self.tmp.name
        self.plan = os.path.join(self.folder, "plan.txt")
        self.topics = os.path.join(self.folder, "topics.txt")
        with open(self.plan, "w", encoding="utf-8") as f:
            f.write("[limits]\nqueue_low = 40\nqueue_high = 40\nqueries_per_topic = 2\n[sources]\nwander_share = 0.25\nweb_search = off\n")
        with open(self.topics, "w", encoding="utf-8") as f:
            f.write("[core weight=10]\nControl theory\nSignal processing\n[low weight=1]\nSystemVerilog\n")
        self.config = os.path.join(self.folder, "config")
        os.mkdir(self.config, 0o700)
        self.env = mock.patch.dict(os.environ, {"KB_CONFIG_DIR": self.config})
        self.env.start()
        self.addCleanup(self.env.stop)

    def put_config(self, **cfg):
        path = os.path.join(self.config, "config.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
        os.chmod(path, 0o600)

    def run_command(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["crawl-discover", *args])
        return code, out.getvalue(), err.getvalue()

    def tree(self):
        found = {}
        for root, _, files in os.walk(self.folder):
            for name in files:
                path = os.path.join(root, name)
                with open(path, "rb") as f:
                    found[path] = (f.read(), os.stat(path).st_mtime_ns)
        return found

    def test_check_prints_what_a_refill_would_send_and_sends_and_writes_nothing(self):
        before = self.tree()
        with mock.patch("socket.socket.connect", side_effect=AssertionError("a connection")), \
                mock.patch("socket.create_connection", side_effect=AssertionError("a connection")), \
                mock.patch.object(discover, "fill", side_effect=AssertionError("a refill")):
            code, out, err = self.run_command(self.plan, self.topics, "--check")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.tree(), before)
        got = json.loads(out)
        self.assertEqual((got["check"], got["sends"], got["writes"]), (True, "nothing", "nothing"))
        self.assertEqual(got["topics"], 3)
        self.assertEqual(sorted(s for s, v in got["sources"].items() if v["on"]), ["arxiv", "openalex", "wikipedia"])
        self.assertFalse(got["sources"]["web_search"]["on"])
        self.assertEqual(got["plan"]["queue_low"], 40)
        self.assertEqual(got["model"], {"configured": False, "would_call": False, "calls": 0, "why": "there is no config that sets crawl-query"})

    def test_check_gives_the_number_of_queries_each_source_would_get_and_the_queries_when_no_model_makes_them(self):
        code, out, err = self.run_command(self.plan, self.topics, "--check")
        got = json.loads(out)
        picks = got["picks"]
        self.assertEqual(picks, 4)  # 40 rows from an empty queue, ten to a search
        for name in ("openalex", "arxiv", "wikipedia"):
            self.assertEqual(got["sources"][name]["requests"], picks)
            self.assertEqual(len(got["sources"][name]["queries"]), picks)
        self.assertEqual(got["sources"]["openalex"]["queries"], got["sources"]["arxiv"]["queries"])
        self.assertTrue(set(got["sources"]["openalex"]["queries"]) <= {"Control theory", "Control theory survey", "Signal processing",
                                                                         "Signal processing survey", "SystemVerilog", "SystemVerilog survey"})
        self.assertEqual(got["sources"]["web_search"]["requests"], 0)
        self.assertEqual(got["wander"]["kept_works_at_most"], 2)  # a wander part of 10 rows (no agent topic: the seed side is all), five from each work

    def test_check_says_a_model_would_be_called_when_the_config_sets_crawl_query_and_makes_no_call(self):
        self.put_config(models_on=True, models={"local": {"bridge": "ask-ollama", "server": "srv", "model": "m1:latest"}}, tasks={"crawl-query": "local"})
        code, out, err = self.run_command(self.plan, self.topics, "--check")
        got = json.loads(out)
        self.assertEqual(code, 0, err)
        self.assertEqual((got["model"]["configured"], got["model"]["would_call"]), (True, True))
        self.assertGreaterEqual(got["model"]["calls"], 1)
        self.assertLessEqual(got["model"]["calls"], 3)
        self.assertIsNone(got["sources"]["openalex"]["queries"])  # the model makes them, when it is asked
        self.assertNotIn("srv", out)
        self.assertNotIn("m1:latest", out)

    def test_check_with_model_work_off_or_the_task_unset_would_call_no_model(self):
        self.put_config(models_on=False, models={"local": {"bridge": "ask-ollama", "server": "srv", "model": "m1:latest"}}, tasks={"crawl-query": "local"})
        self.assertFalse(json.loads(self.run_command(self.plan, self.topics, "--check")[1])["model"]["would_call"])
        self.put_config(models_on=True, models={"local": {"bridge": "ask-ollama", "server": "srv", "model": "m1:latest"}}, tasks={})
        self.assertFalse(json.loads(self.run_command(self.plan, self.topics, "--check")[1])["model"]["would_call"])

    def test_check_with_every_source_off_says_it_would_send_nothing(self):
        with open(self.plan, "w", encoding="utf-8") as f:
            f.write("[sources]\nopenalex = off\narxiv = off\nwikipedia = off\n")
        got = json.loads(self.run_command(self.plan, self.topics, "--check")[1])
        self.assertEqual([v["requests"] for v in got["sources"].values()], [0, 0, 0, 0, 0])

    def test_check_reads_the_agent_topics_from_the_index_root_and_writes_nothing(self):
        import datetime
        from kb import agenttopics
        index = os.path.join(self.folder, "index")
        os.makedirs(os.path.join(index, "crawl"))
        past = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=2)
        agenttopics.add(index, topic="Opponent modelling", reason="r", project="p", seed=[], bound=dict(agenttopics.DEFAULT_BOUND), now=past)
        self.put_config(index_root=index)
        before = self.tree()
        code, out, err = self.run_command(self.plan, self.topics, "--check")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(self.tree(), before)
        self.assertEqual(json.loads(out)["agent_topics"]["used"], ["Opponent modelling"])

    def test_check_without_a_config_shows_no_agent_topics(self):
        code, out, err = self.run_command(self.plan, self.topics, "--check")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["agent_topics"]["used"], [])

    def test_without_check_the_command_is_refused_with_the_reason_and_does_nothing(self):
        before = self.tree()
        code, out, err = self.run_command(self.plan, self.topics)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("refused", err)
        self.assertIn("owner", err)
        self.assertEqual(self.tree(), before)

    def test_a_plan_or_topics_file_that_is_wrong_is_a_refusal_and_not_a_traceback(self):
        for args in ((os.path.join(self.folder, "no-plan.txt"), self.topics), (self.plan, os.path.join(self.folder, "no-topics.txt"))):
            code, out, err = self.run_command(*args, "--check")
            self.assertEqual((code, out), (2, ""))
            self.assertIn("refused", err)
        with open(self.plan, "w", encoding="utf-8") as f:
            f.write("[limits]\nqueue_low = lots\n")
        self.assertEqual(self.run_command(self.plan, self.topics, "--check")[0], 2)

    def test_check_says_why_there_is_no_model_and_does_not_fail_on_a_config_that_does_not_say(self):
        entry = {"bridge": "ask-ollama", "server": "srv", "model": "m1:latest"}
        for cfg, why in ((dict(models_on=False, models={"local": entry}, tasks={"crawl-query": "local"}), "model work is off in the config"),
                         (dict(models_on=True, models={"local": entry}, tasks={}), "tasks.crawl-query is not set in the config")):
            with self.subTest(why=why):
                self.put_config(**cfg)
                model = json.loads(self.run_command(self.plan, self.topics, "--check")[1])["model"]
                self.assertEqual((model["would_call"], model["why"]), (False, why))
        self.put_config(models_on=True, models={"local": entry}, tasks={"crawl-query": "nowhere"})
        code, out, err = self.run_command(self.plan, self.topics, "--check")
        model = json.loads(out)["model"]
        self.assertEqual(code, 0, err)
        self.assertEqual((model["configured"], model["would_call"]), (False, False))
        self.assertTrue(model["why"].startswith("the config does not say"))

    def test_check_of_a_given_moment_and_of_the_moment_it_is_run(self):
        self.assertEqual(discover.check(self.plan, self.topics, now="2031-05-05T10:00:00Z")["day"], "2031-05-05")
        before = discover.datetime.datetime.now(discover.datetime.timezone.utc).date().isoformat()
        got = discover.check(self.plan, self.topics)["day"]
        after = discover.datetime.datetime.now(discover.datetime.timezone.utc).date().isoformat()
        self.assertIn(got, {before, after})

    def test_check_with_one_topic_goes_through_the_queries_in_turn_and_would_call_a_model_once(self):
        with open(self.topics, "w", encoding="utf-8") as f:
            f.write("[core weight=10]\nControl theory\n")
        got = json.loads(self.run_command(self.plan, self.topics, "--check")[1])
        self.assertEqual(got["sources"]["openalex"]["queries"], ["Control theory", "Control theory survey", "Control theory", "Control theory survey"])
        self.put_config(models_on=True, models={"local": {"bridge": "ask-ollama", "server": "srv", "model": "m1:latest"}}, tasks={"crawl-query": "local"})
        self.assertEqual(json.loads(self.run_command(self.plan, self.topics, "--check")[1])["model"]["calls"], 1)

    def test_check_says_the_search_engine_is_off_unless_the_plan_switches_it_on_and_then_asks_it_up_to_its_daily_number(self):
        off = json.loads(self.run_command(self.plan, self.topics, "--check")[1])["sources"]
        self.assertEqual((off["web_search"]["on"], off["web_search"]["requests"], off["web_search"]["queries"]), (False, 0, []))
        with open(self.plan, "w", encoding="utf-8") as f:
            f.write("[sources]\nweb_search = duckduckgo\nweb_search_per_day = 2\n")
        got = json.loads(self.run_command(self.plan, self.topics, "--check")[1])["sources"]
        self.assertEqual((got["web_search"]["on"], got["web_search"]["requests"]), (True, 2))
        self.assertEqual(got["web_search"]["queries"], got["openalex"]["queries"][:2])
        self.assertGreater(got["openalex"]["requests"], 2)
        self.assertNotIn("built", got["web_search"])

    def test_check_gives_each_sources_gap_from_the_plan_or_the_default(self):
        got = json.loads(self.run_command(self.plan, self.topics, "--check")[1])["sources"]
        self.assertEqual({n: v["gap_s"] for n, v in got.items()}, {"openalex": 1, "arxiv": 3, "wikipedia": 1, "github": 10, "web_search": 30})

    def test_check_gives_the_wander_figures_of_the_plan(self):
        cases = (("[limits]\nqueue_high = 40\n[sources]\nwander_share = 0.25\n", (True, 10, 2)),
                 ("[limits]\nqueue_high = 10\n[sources]\nwander_share = 0.3\n", (True, 3, 1)),
                 ("[limits]\nqueue_high = 40\n[sources]\nwander_share = 0\n", (False, 0, 0)),
                 ("[limits]\nqueue_high = 40\n[sources]\nwander_share = 0.25\nopenalex = off\n", (False, 10, 0)))
        for text, (on, rows, works) in cases:
            with self.subTest(text=text):
                with open(self.plan, "w", encoding="utf-8") as f:
                    f.write(text)
                wander = json.loads(self.run_command(self.plan, self.topics, "--check")[1])["wander"]
                self.assertEqual((wander["on"], wander["rows"], wander["kept_works_at_most"]), (on, rows, works))
        self.assertEqual((wander["per_work"], wander["depth"], wander["requests_per_kept_work"]), (5, 2, 3))

    def test_the_command_is_listed_and_takes_a_plan_a_topics_file_and_check(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            cli.main(["crawl-discover", "--help"])
        self.assertIn("--check", out.getvalue())
        self.assertIn("plan", out.getvalue())


AGENTS = [("Opponent modelling", 7, "agent"), ("Card games", 7, "agent")]


class AgentTopicsTest(Case):
    """Agent topics in a refill (plan `2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, increment C)."""

    def test_rows_from_an_agent_topic_carry_it_and_its_weight(self):
        got = self.fill({"queue_high": 400, "wander_share": 0.0, "seed_share": 0.5}, agent_topics=AGENTS)
        self.assertGreater(got["added"], 0)
        by_topic = {}
        for _address, _source, topic, weight, *_ in self.rows():
            by_topic.setdefault(topic, set()).add(weight)
        agent = {t: w for t, w in by_topic.items() if t in ("Opponent modelling", "Card games")}
        self.assertTrue(agent)
        self.assertEqual(set().union(*agent.values()), {7})
        self.assertTrue({t for t in by_topic} - set(agent))   # the seed was asked too

    def test_a_bad_agent_list_is_refused_before_anything_is_asked(self):
        sources = self.sources()
        for bad in ("Opponent modelling", [("x", 0, "agent")], [("x",)]):
            with self.subTest(bad=bad):
                with self.assertRaises(KbError):
                    self.fill(agent_topics=bad, sources=sources)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])

    def test_check_shows_the_agent_topics_it_would_use(self):
        folder = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, folder)
        plan, topics = os.path.join(folder, "plan.txt"), os.path.join(folder, "topics.txt")
        with open(plan, "w", encoding="utf-8") as f:
            f.write("[limits]\nqueue_high = 400\n[sources]\nwander_share = 0\n[agents]\nseed_share = 0.5\n")
        with open(topics, "w", encoding="utf-8") as f:
            f.write("[core weight=10]\nControl theory\n")
        agent = {"topics": AGENTS, "outstanding": ["Card games"], "dropped": [{"id": 3, "reason": "over the limit"}], "unusable": None}
        got = discover.check(plan, topics, now=NOW, load_config=lambda: {}, agent=agent)
        self.assertEqual(got["agent_topics"]["used"], ["Opponent modelling", "Card games"])
        self.assertEqual(got["agent_topics"]["dropped"], 1)
        self.assertEqual((got["agent_topics"]["seed_share"], got["agent_topics"]["outstanding"]), (0.5, 1))
        self.assertEqual(got["sources"]["openalex"]["queries"][0], "Card games")          # a new request first
        self.assertTrue(set(got["sources"]["openalex"]["queries"]) & {"Opponent modelling", "Opponent modelling survey", "Card games", "Card games survey"})


class QueryRefusedTest(Case):
    """A query no source takes (security review after increment C)."""

    def test_a_query_with_no_letter_or_digit_is_skipped_and_the_refill_goes_on(self):
        class Strict(Source):
            def search(self, query, get, limit, *more, page=1):
                self.searches.append((query, limit))
                if not any(c.isalnum() for c in query):
                    raise KbError("a query needs at least one letter or digit")    # as the real sources do
                return {"candidates": [dict(c, found_from=query) for c in self.rows(query)], "rejected": []}
        strict = Strict("arxiv", rows_for("arxiv"))
        got = self.fill({"queue_high": 400, "wander_share": 0.0, "seed_share": 0.5}, sources=self.sources(arxiv=strict),
                        agent_topics=[("\u2605\u2605\u2605", 5, "agent")])
        self.assertGreater(got["added"], 0)
        self.assertFalse([q for q, _ in strict.searches if not any(c.isalnum() for c in q)])
        self.assertTrue([f for f in self.log.of("discover", "skipped") if "no letter or digit" in str(f.get("reason"))])


class QuotaWeightsTest(Case):
    """The decayed weights set the day's quota, and a row keeps its topic's starting weight (increment D)."""

    def test_the_quota_follows_the_weights_given_and_rows_keep_the_starting_weight(self):
        self.fill({"queue_high": 400, "wander_share": 0.0}, quota_weights=[500, 1000, 500, 100])
        weights = {(t, w) for _a, _s, t, w, *_ in self.rows() if t}
        self.assertTrue(weights)
        self.assertTrue(weights <= {(t, w) for t, w, _ in TOPICS})

    def test_bad_quota_weights_are_refused_before_anything_is_asked(self):
        sources = self.sources()
        for bad in ([1, 2], [0, 1, 1, 1], ["1", 1, 1, 1], "x"):
            with self.subTest(bad=bad):
                with self.assertRaises(KbError):
                    self.fill(quota_weights=bad, sources=sources)
        self.assertEqual([s.searches for s in sources.values()], [[], [], []])


class SiteBacklogTest(Case):
    """A topic search, seed or outstanding agent, queues no row at a site that is stopped for the day or already holds `site_backlog`
    queued rows (plan `2026-12-16-keep-the-crawl-fetching-when-one-site-fills-the-queue-and-refuses`, increment A; outstanding agent
    topics since the plan `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment A)."""

    SEED = [("Control theory", 10, "core")]
    AGENT = [("Opponent modelling", 5, "agent")]
    PLAN = {"wander_share": 0.0, "queue_low": 10, "queue_high": 30, "queued_per_domain": 1000, "site_backlog": 3}

    def found(self):
        return {"openalex": Source("openalex", lambda q: [candidate("https://stuck.org/new"), candidate("https://other.org/new")]),
                "arxiv": Source("arxiv"), "wikipedia": Source("wikipedia")}

    def waiting(self, n):
        for i in range(n):
            crawlqueue.enqueue(self.conn, candidate(f"https://stuck.org/{i}"), limits={"queued_total": 10**6, "queued_per_domain": 10**6}, now=NOW, **KW)

    def addresses(self):
        return {r[0] for r in self.rows()}

    def test_a_seed_search_queues_nothing_at_a_stopped_site_and_queues_the_rest(self):
        self.fill(self.PLAN, topics=self.SEED, sources=self.found(), site_stopped=lambda d: d == "stuck.org")
        self.assertEqual(self.addresses(), {"https://other.org/new"})

    def test_a_site_at_its_backlog_gets_no_new_seed_rows(self):
        self.waiting(3)
        self.fill(self.PLAN, topics=self.SEED, sources=self.found())
        self.assertNotIn("https://stuck.org/new", self.addresses())
        self.assertIn("https://other.org/new", self.addresses())

    def test_a_site_one_under_its_backlog_gets_one(self):
        self.waiting(2)
        self.fill(self.PLAN, topics=self.SEED, sources=self.found())
        self.assertIn("https://stuck.org/new", self.addresses())

    def test_only_queued_rows_are_a_backlog(self):
        self.waiting(3)
        self.drain()
        self.fill(self.PLAN, topics=self.SEED, sources=self.found())
        self.assertIn("https://stuck.org/new", self.addresses())

    def test_an_agent_topic_that_is_not_outstanding_is_the_seed_side(self):
        self.fill(self.PLAN, topics=[], agent_topics=self.AGENT, sources=self.found(), site_stopped=lambda d: d == "stuck.org")
        self.assertEqual(self.addresses(), {"https://other.org/new"})

    # an outstanding agent topic is held back too (plan `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`,
    # increment A)

    def agent_fill(self, sources, cursor=None, plan=None, **kw):
        return self.fill(dict(self.PLAN, **(plan or {})), topics=self.SEED, agent_topics=self.AGENT, outstanding=["Opponent modelling"],
                         since={"Opponent modelling": 1}, sources=sources, cursor=cursor, **kw)

    def test_an_outstanding_agent_topic_queues_nothing_at_a_stopped_site_and_queues_the_rest(self):
        self.agent_fill(self.found(), site_stopped=lambda d: d == "stuck.org")
        self.assertEqual(self.addresses(), {"https://other.org/new"})
        self.assertIn("site held back", [f.get("reason") for f in self.log.of("discover", "ok")])

    def test_an_outstanding_agent_topic_gets_no_new_row_at_a_site_at_its_backlog(self):
        self.waiting(3)
        self.agent_fill(self.found())
        self.assertNotIn("https://stuck.org/new", self.addresses())
        self.assertIn("https://other.org/new", self.addresses())
        self.assertIn("site held back", [f.get("reason") for f in self.log.of("discover", "ok")])

    def streak_after(self, rows, streak=1):
        """The streak of the outstanding topic after one search whose one source finds `rows`, from a cursor that held `streak`
        after one search (so that the search is the refill's, not the one for a topic never searched)."""
        cursor = topiccursor.Memory(queries_per_topic=3, max_pages=5)
        key = agenttopics.key_of("Opponent modelling")
        cursor.restart(key, since=1)     # the time the topic became outstanding, as `since` gives it, so the refill does not start it again
        for _ in range(streak):
            cursor.advance(key, new_rows=False, pages=5)
        if not streak:
            cursor.advance(key, new_rows=True, pages=5)
        before = cursor.get(key)["searches"]
        sources = {"openalex": Source("openalex", lambda q: [candidate(a) for a in rows]), "arxiv": Source("arxiv"),
                   "wikipedia": Source("wikipedia")}
        # one search, the agent's: a refill of one slot, with no seed share
        self.agent_fill(sources, cursor=cursor, plan={"queue_high": 10, "seed_share": 0}, site_stopped=lambda d: d == "stuck.org")
        got = cursor.get(key)
        self.assertEqual(got["searches"], before + 1)
        return got["streak"]

    def test_a_search_whose_only_new_rows_were_held_leaves_the_streak(self):
        self.assertEqual(self.streak_after(["https://stuck.org/a", "https://stuck.org/b"]), 1)

    def test_a_search_with_a_held_row_and_a_row_already_seen_and_none_queued_leaves_the_streak(self):
        crawlqueue.enqueue(self.conn, candidate("https://other.org/seen"), limits={"queued_total": 100, "queued_per_domain": 100}, now=NOW, **KW)
        self.assertEqual(self.streak_after(["https://stuck.org/a", "https://other.org/seen"]), 1)

    def test_a_search_that_queued_a_row_clears_the_streak(self):
        self.assertEqual(self.streak_after(["https://stuck.org/a", "https://other.org/new"]), 0)

    def test_a_search_with_nothing_new_and_nothing_held_raises_the_streak(self):
        crawlqueue.enqueue(self.conn, candidate("https://other.org/seen"), limits={"queued_total": 100, "queued_per_domain": 100}, now=NOW, **KW)
        self.assertEqual(self.streak_after(["https://other.org/seen"]), 2)

    def test_a_held_back_row_is_logged_with_a_fixed_reason_and_not_recorded(self):
        self.fill(self.PLAN, topics=self.SEED, sources=self.found(), site_stopped=lambda d: d == "stuck.org")
        self.assertIn(("site held back", 3), [(f.get("reason"), f.get("n")) for f in self.log.of("discover", "ok")])   # not a kind of line the run log caps
        self.assertEqual(self.rows("WHERE domain = 'stuck.org'"), [])

    def test_a_row_already_held_is_a_duplicate_whatever_its_site(self):
        crawlqueue.enqueue(self.conn, candidate("https://stuck.org/new"), limits={"queued_total": 100, "queued_per_domain": 100}, now=NOW, **KW)
        self.fill(self.PLAN, topics=self.SEED, sources=self.found(), site_stopped=lambda d: d == "stuck.org")
        reasons = [f.get("reason") for f in self.log.of("enqueue", "skipped")]
        self.assertIn("duplicate", reasons)
        self.assertNotIn("site held back", reasons)

    def test_a_full_queue_still_ends_the_asking(self):
        self.waiting(8)
        got = self.fill(dict(self.PLAN, queued_total=8), topics=self.SEED, sources=self.found(), stalled=lambda: True, site_stopped=lambda d: True)
        self.assertEqual(got["added"], 0)

    def test_a_held_site_that_is_also_at_the_per_site_cap_is_held_back_and_not_capped(self):
        self.waiting(3)
        self.fill(dict(self.PLAN, queued_per_domain=3), topics=self.SEED, sources=self.found())
        self.assertIn("site held back", [f.get("reason") for f in self.log.of("discover", "ok")])
        self.assertNotIn("domain cap", [f.get("reason") for f in self.log.of("enqueue", "skipped")])

    def walk(self, held):
        crawlqueue.enqueue(self.conn, candidate("https://kept.org/1", source_id="openalex:W1"), limits={"queued_total": 100, "queued_per_domain": 100}, now=NOW, **KW)
        self.conn.execute("UPDATE candidates SET status = 'kept'")
        self.conn.commit()
        sources = {"openalex": Source("openalex"), "arxiv": Source("arxiv"), "wikipedia": Source("wikipedia")}
        sources["openalex"].wander = lambda *a, **k: {"candidates": [candidate("https://stuck.org/cited", found_from="openalex:W1", depth=1)], "rejected": []}
        return self.fill(dict(self.PLAN, wander_share=1.0), topics=self.SEED, sources=sources, site_stopped=lambda d: held and d == "stuck.org")

    def test_a_cited_work_with_a_held_back_row_is_not_marked_walked(self):
        self.assertEqual(self.walk(held=True)["walked"], 0)
        self.assertNotIn((discover.PERMANENT, "walked:W1"), self.counters())

    def test_a_cited_work_with_no_held_back_row_is_marked_walked(self):
        self.assertEqual(self.walk(held=False)["walked"], 1)


SEEDS = [("Control theory", 10, "core"), ("Signal processing", 10, "core")]
PAIR = [("Opponent modelling", 5, "agent"), ("Card games", 5, "agent")]


class Paged(Source):
    """A fake source whose rows differ by query and page, `n` a search."""

    def __init__(self, name, n=10, **kw):
        super().__init__(name, **kw)
        self.n = n

    def search(self, query, get, limit, *more, page=1):
        self.searches.append((query, limit))
        self.pages.append((query, page))
        if self.refuse:
            raise srcopenalex.SourceRefused(self.refuse, for_day=self.for_day)
        stem = "".join(c for c in query.lower() if c.isalnum())
        label = "web-search" if self.name == "web_search" else self.name
        return {"candidates": [candidate(f"https://{self.name}.example.org/{stem}/{page}/{i}", label, found_from=query) for i in range(self.n)],
                "rejected": []}


class SmallQueueTest(Case):
    """The small queue: a refill as needed, agent topics first, the seed's floor over a UTC day, and a cursor for every topic
    (`docs/specs/crawl-topics.md`, "Serving a request"; plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment C)."""

    def setUp(self):
        super().setUp()
        self.cursor = topiccursor.Memory(queries_per_topic=3, max_pages=5)
        self.srcs = {"openalex": Paged("openalex"), "arxiv": Paged("arxiv"), "wikipedia": Paged("wikipedia")}

    def run_fill(self, plan=None, outstanding=(), since=None, agents=PAIR, topics=SEEDS, **kw):
        base = {"wander_share": 0.0, "queue_low": 10, "queue_high": 30, "queued_per_domain": 10**5, "site_backlog": 10**5}   # the fakes share one site
        return self.fill(dict(base, **(plan or {})), topics=topics, agent_topics=agents, outstanding=list(outstanding),
                         since=since if since is not None else {t: 1 for t in outstanding}, cursor=self.cursor,
                         sources=kw.pop("sources", self.srcs), **kw)

    def queued(self):
        return crawlqueue.counts(self.conn)["queued"]

    def fill_by_writer(self, n):
        for i in range(n):
            crawlqueue.enqueue(self.conn, candidate(f"https://writer{i}.example.net/x"), limits={"queued_total": 10**6, "queued_per_domain": 10**6},
                               now=NOW, **KW)

    def searches(self, text):
        return self.cursor.get(agenttopics.key_of(text))["searches"]

    def day(self):
        c = self.counters()
        return c.get(("2026-11-16", discover.TOPIC_SEARCHES), 0), c.get(("2026-11-16", discover.SEED_SEARCHES), 0)

    def asked(self):
        """The topics searched, in order, from the queries OpenAlex was asked (a query starts with its topic's text)."""
        names = [t for t, _, _ in SEEDS + PAIR]
        return [next(n for n in sorted(names, key=len, reverse=True) if q.startswith(n)) for q, _ in self.srcs["openalex"].pages]

    # when a refill runs

    def test_a_queue_that_holds_enough_is_left_alone(self):
        self.fill_by_writer(10)
        got = self.run_fill(stalled=lambda: False)
        self.assertEqual((got["added"], got["requests"]), (0, {}))

    def test_a_low_queue_is_refilled_and_the_refill_stops_at_the_high(self):
        self.fill_by_writer(5)
        got = self.run_fill()
        self.assertEqual(self.queued(), 30)
        self.assertEqual(got["added"], 25)

    def test_the_stalled_refill_adds_at_most_the_high_whatever_is_queued(self):
        self.fill_by_writer(40)
        calls = []
        got = self.run_fill(stalled=lambda: calls.append(1) or True)
        self.assertEqual(got["added"], 30)
        self.assertEqual(calls, [1])

    def test_the_days_first_stalled_refill_searches_the_outstanding_topics(self):
        self.run_fill(outstanding=["Card games"], stalled=lambda: False)     # its search as a new topic, out of the way
        before = self.searches("Card games")
        self.fill_by_writer(40)
        self.run_fill({"seed_share": 0}, outstanding=["Card games"], stalled=lambda: "first")
        self.assertGreater(self.searches("Card games"), before)

    # a later stalled refill serves the outstanding topics as the day's first does (plan
    # `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment B; it replaces the seed-only rule of the
    # plan `2026-12-16-keep-the-crawl-fetching-when-one-site-fills-the-queue-and-refuses`)

    def searched_before(self, *texts, times=1):
        """Cursors of outstanding topics already searched `times`, at the time the refill gives them (no restart, not new)."""
        for text in texts:
            key = discover.cursor_key(text)
            self.cursor.restart(key, since=1)
            for _ in range(times):
                self.cursor.advance(key, new_rows=True, pages=5)

    def test_a_later_stalled_refill_searches_an_outstanding_topic(self):
        self.searched_before("Card games")
        self.fill_by_writer(40)
        got = self.run_fill({"seed_share": 0}, outstanding=["Card games"], stalled=lambda: "again")
        self.assertGreater(got["added"], 0)
        self.assertEqual(self.searches("Card games"), 2)

    def test_a_later_stalled_refill_with_no_seed_side_searches_the_outstanding_topic(self):
        self.searched_before("Card games")
        self.fill_by_writer(40)
        got = self.run_fill(topics=[], agents=PAIR[1:], outstanding=["Card games"], stalled=lambda: "again")
        self.assertGreater(got["added"], 0)
        self.assertEqual(self.searches("Card games"), 2)

    def test_a_later_stalled_refill_counts_in_the_days_split_between_seed_and_agent_searches(self):
        self.searched_before("Card games")
        self.fill_by_writer(40)
        got = self.run_fill(outstanding=["Card games"], stalled=lambda: "again")
        self.assertEqual(got["searches"], 2)
        self.assertEqual(self.day(), (2, 1))

    # one agent search in every refill that searches for the queue, the seed's rule unchanged

    def test_a_refill_whose_seed_search_reached_its_rows_goes_on_to_one_agent_search_and_ends(self):
        self.searched_before("Card games")
        self.fill_by_writer(40)
        got = self.run_fill(outstanding=["Card games"], stalled=lambda: "first")
        self.assertEqual(self.asked(), ["Control theory", "Card games"])
        self.assertEqual((got["searches"], got["added"]), (2, 60))
        self.assertEqual(self.day(), (2, 1))

    def test_the_agent_search_past_the_rows_adds_at_most_queue_high_rows(self):
        self.searched_before("Card games")
        for s in self.srcs.values():
            s.n = 15                                   # 45 rows a search, over the refill's 30
        got = self.run_fill(outstanding=["Card games"])
        self.assertEqual(self.asked(), ["Control theory", "Card games"])
        self.assertEqual(got["added"], 60)             # 30 of the seed search, at the target, and 30 of the agent's

    def test_a_refill_whose_agent_search_reached_its_rows_ends_there(self):
        self.searched_before("Card games")
        self.run_fill(outstanding=["Card games"])      # the day's seed search and an agent search: the seed is owed nothing now
        self.drain()
        self.srcs["openalex"].pages.clear()
        got = self.run_fill(outstanding=["Card games"])
        self.assertEqual(self.asked(), ["Card games"])
        self.assertEqual(got["searches"], 1)

    def test_a_refill_whose_next_search_is_the_seeds_ends_at_its_rows(self):
        self.searched_before("Card games")
        got = self.run_fill({"seed_share": 0.6}, outstanding=["Card games"])   # after one seed search the seed is still owed the next
        self.assertEqual(self.asked(), ["Control theory"])
        self.assertEqual(got["searches"], 1)

    def test_at_a_seed_share_of_one_no_agent_topic_is_searched_for_the_queue(self):
        self.searched_before("Card games")
        for _ in range(3):
            self.drain()
            self.run_fill({"seed_share": 1}, outstanding=["Card games"])
        self.assertNotIn("Card games", self.asked())
        self.assertEqual(self.searches("Card games"), 1)

    def test_at_a_seed_share_of_one_with_no_seed_topic_the_outstanding_topic_is_searched(self):
        self.searched_before("Card games")
        self.run_fill({"seed_share": 1}, topics=[], agents=PAIR[1:], outstanding=["Card games"])
        self.assertEqual(self.searches("Card games"), 2)

    def test_a_refill_that_searched_a_new_topic_makes_no_agent_search_past_its_rows(self):
        self.fill_by_writer(40)
        got = self.run_fill(outstanding=["Card games"], stalled=lambda: "first")   # Card games is new: searched before the queue's part
        self.assertEqual(self.asked(), ["Card games", "Control theory"])
        self.assertEqual(got["searches"], 2)

    def test_an_agent_pick_that_asks_no_source_leaves_the_condition_unmet_and_the_next_slot_is_tried(self):
        agents = [("★★★", 5, "agent")]
        self.cursor = topiccursor.Memory(queries_per_topic=1, max_pages=5)
        self.searched_before("★★★")
        got = self.run_fill({"queries_per_topic": 1}, agents=agents, outstanding=["★★★"])
        place = self.cursor.get(discover.cursor_key("★★★"))
        self.assertEqual((got["searches"], place["searches"]), (1, 1))     # the seed's search only: the agent's picks asked nothing
        self.assertEqual(place["page"], 4)                                # both later slots were tried, each a skip to the next page

    def test_the_agent_search_past_the_rows_stays_within_the_slots(self):
        self.searched_before("Card games")
        got = self.run_fill({"queue_high": 10}, outstanding=["Card games"])   # one slot, the seed's
        self.assertEqual(self.asked(), ["Control theory"])
        self.assertEqual(got["searches"], 1)

    def test_the_agent_search_past_the_rows_stays_within_the_total_cap(self):
        self.searched_before("Card games")
        self.fill_by_writer(40)
        got = self.run_fill({"queued_total": 80}, outstanding=["Card games"], stalled=lambda: "first")
        self.assertTrue(got["capped"])
        self.assertEqual(self.queued(), 80)
        self.assertEqual(self.day(), (1, 1))                               # the capped agent search counts for nothing

    def test_a_later_stalled_refill_with_seed_topics_and_outstanding_topics_walks_as_the_first_does(self):
        self.searched_before("Card games")
        for n in (1, 2, 3, 4):     # more kept works than either walk takes, so the number taken shows the walk's part
            crawlqueue.enqueue(self.conn, candidate(f"https://kept.example.net/{n}", source_id=f"openalex:W{n}"),
                               limits={"queued_total": 10**6, "queued_per_domain": 10**6}, now=NOW, **KW)
        self.conn.execute("UPDATE candidates SET status = 'kept' WHERE source_id LIKE 'openalex:W%'")
        self.conn.commit()
        self.fill_by_writer(40)
        walks = {}
        for claim in ("first", "again"):
            walked = []
            self.srcs["openalex"].wander = lambda *a, **k: walked.append(len(a[0])) or {"candidates": [], "rejected": []}
            self.conn.execute("DELETE FROM counters")      # the same day's counts, and the kept work not yet walked, for each claim
            self.conn.commit()
            self.cursor = topiccursor.Memory(queries_per_topic=3, max_pages=5)
            self.searched_before("Card games")
            self.run_fill({"wander_share": 0.5}, outstanding=["Card games"], stalled=lambda c=claim: c)
            walks[claim] = walked
        self.assertTrue(walks["first"])
        self.assertEqual(walks["first"], walks["again"])

    def test_a_later_stalled_refill_with_no_seed_side_walks_no_citations(self):
        self.run_fill(topics=[], agents=PAIR[1:], outstanding=["Card games"], stalled=lambda: False)
        crawlqueue.enqueue(self.conn, candidate("https://kept.example.net/1", source_id="openalex:W1"), limits={"queued_total": 10**6, "queued_per_domain": 10**6}, now=NOW, **KW)
        self.conn.execute("UPDATE candidates SET status = 'kept' WHERE source_id = 'openalex:W1'")
        self.conn.commit()
        self.fill_by_writer(40)
        walked = []
        self.srcs["openalex"].wander = lambda *a, **k: walked.append(1) or {"candidates": [], "rejected": []}
        self.run_fill({"wander_share": 1.0}, topics=[], agents=PAIR[1:], outstanding=["Card games"], stalled=lambda: "again")
        self.assertEqual(walked, [])

    def test_a_new_agent_topic_is_still_searched_at_a_later_stalled_refill(self):
        self.fill_by_writer(40)
        self.run_fill(outstanding=["Card games"], stalled=lambda: "again")
        self.assertEqual(self.searches("Card games"), 1)

    def test_queue_low_nothing_never_refills_for_the_queue(self):
        got = self.run_fill({"queue_low": 0}, stalled=lambda: True)
        self.assertEqual(got["added"], 0)

    # a new agent topic

    def test_a_new_agent_topic_is_searched_once_whatever_the_queue_holds(self):
        self.fill_by_writer(100)
        got = self.run_fill(outstanding=["Opponent modelling", "Card games"], stalled=lambda: False)
        self.assertEqual((self.searches("Opponent modelling"), self.searches("Card games")), (1, 1))
        self.assertEqual((self.searches("Control theory"), self.searches("Signal processing")), (0, 0))
        self.assertEqual(got["added"], 60)          # past queue_high: one whole search each
        self.assertEqual(self.day(), (2, 0))
        again = self.run_fill(outstanding=["Opponent modelling", "Card games"], stalled=lambda: False)
        self.assertEqual(again["requests"], {})     # searched once: no new-topic refill again

    def test_a_new_topic_is_searched_ahead_of_every_seed_topic(self):
        self.run_fill(outstanding=["Card games"])
        self.assertEqual(self.asked()[0], "Card games")

    def test_a_new_topic_is_left_for_a_later_run_when_no_source_can_be_asked(self):
        for s in self.srcs.values():
            s.refuse = "down"
        self.fill_by_writer(100)
        self.run_fill(outstanding=["Card games"], stalled=lambda: False)
        self.assertEqual(self.searches("Card games"), 0)
        before = sum(len(s.searches) for s in self.srcs.values())
        self.run_fill(outstanding=["Card games"], stalled=lambda: False)
        self.assertEqual(sum(len(s.searches) for s in self.srcs.values()), before)   # every source is off for the day: no new try

    # the order of searches

    def test_outstanding_topics_go_least_searched_first_then_oldest(self):
        for _ in range(2):
            self.cursor.advance(agenttopics.key_of("Opponent modelling"), new_rows=True, pages=5)
        self.cursor.advance(agenttopics.key_of("Card games"), new_rows=True, pages=5)
        for s in self.srcs.values():
            s.n = 1                                   # three rows a search: every slot is used
        self.run_fill({"seed_share": 0.0, "queue_high": 60}, outstanding=["Opponent modelling", "Card games"],
                      since={"Opponent modelling": 0, "Card games": 0})       # the time their cursors hold: no restart
        self.assertEqual(self.asked(), ["Card games", "Opponent modelling", "Card games", "Opponent modelling", "Card games", "Opponent modelling"])

    def test_without_outstanding_agent_topics_every_search_is_the_seeds(self):
        for s in self.srcs.values():
            s.n = 1
        self.run_fill({"queue_high": 60})
        searched, seed = self.day()
        self.assertEqual((searched, seed), (6, 6))
        self.assertEqual(set(self.asked()), {"Control theory", "Signal processing", "Opponent modelling", "Card games"})

    def test_the_seed_side_goes_by_searches_for_weight(self):
        for s in self.srcs.values():
            s.n = 1
        topics = [("Control theory", 30, "core"), ("Signal processing", 10, "core")]
        self.run_fill({"queue_high": 120}, topics=topics, agents=[])
        self.assertEqual(self.asked().count("Control theory"), 9)
        self.assertEqual(self.asked().count("Signal processing"), 3)

    def test_the_decayed_weights_set_the_seed_side(self):
        for s in self.srcs.values():
            s.n = 1
        self.run_fill({"queue_high": 120}, agents=[], quota_weights=[3000, 1000])
        self.assertEqual((self.asked().count("Control theory"), self.asked().count("Signal processing")), (9, 3))
        weights = {(t, w) for _a, _s, t, w, *_ in self.rows() if t}
        self.assertEqual(weights, {("Control theory", 10), ("Signal processing", 10)})   # a row keeps its topic's own weight

    # the seed's floor over a UTC day

    def test_a_refill_for_new_topics_searches_agents_only_and_the_next_makes_up_the_seeds_share(self):
        self.run_fill(outstanding=["Opponent modelling", "Card games"])
        self.assertEqual(self.day(), (2, 0))
        self.drain()
        self.run_fill(outstanding=["Opponent modelling", "Card games"])
        searched, seed = self.day()
        self.assertGreaterEqual(seed, 0.2 * searched)
        self.assertGreater(seed, 0)

    def test_the_seed_keeps_its_share_over_a_day_of_refills_that_each_fill_the_queue(self):
        for _ in range(30):
            self.drain()
            self.run_fill(outstanding=["Opponent modelling", "Card games"])
        searched, seed = self.day()
        self.assertGreaterEqual(searched, 30)
        self.assertGreaterEqual(seed, 0.2 * searched)
        self.assertLessEqual(seed, 0.2 * searched + 1)     # and the agents get the rest
        self.assertGreater(self.searches("Opponent modelling") + self.searches("Card games"), seed)

    def test_the_floor_is_counted_by_the_day(self):
        self.run_fill(outstanding=["Opponent modelling", "Card games"])
        self.drain()
        self.run_fill(outstanding=["Opponent modelling", "Card games"], now=LATER)
        self.assertEqual(self.counters().get(("2026-11-17", discover.SEED_SEARCHES), 0), 1)   # a new day owes the seed its share at once

    # the cursor

    def test_the_cursor_moves_through_queries_and_pages_across_refills_and_starts_again(self):
        self.cursor = topiccursor.Memory(queries_per_topic=2, max_pages=2)
        topics = [("Control theory", 10, "core")]
        for _ in range(5):
            self.drain()
            self.run_fill({"queries_per_topic": 2, "max_pages": 2}, topics=topics, agents=[])
        self.assertEqual(self.srcs["openalex"].pages[:5], [("Control theory", 1), ("Control theory survey", 1), ("Control theory", 2),
                                                           ("Control theory survey", 2), ("Control theory", 1)])
        self.assertEqual([p for _, p in self.srcs["arxiv"].pages][:5], [1, 1, 2, 2, 1])
        # the fifth refill finds the first page again, all seen, and goes on to the next query and page in the same refill
        self.assertEqual(self.srcs["openalex"].pages[5:], [("Control theory survey", 1), ("Control theory", 2)])

    def test_with_no_source_that_takes_a_page_the_first_page_is_asked_again(self):
        web = Paged("web_search", n=30)
        self.cursor = topiccursor.Memory(queries_per_topic=2, max_pages=5)
        topics = [("Control theory", 10, "core")]
        for _ in range(3):
            self.drain()
            self.run_fill({"openalex": False, "arxiv": False, "wikipedia": False, "web_search": True, "queries_per_topic": 2}, topics=topics,
                          agents=[], sources={"web_search": web})
        self.assertEqual(web.pages[:3], [("Control theory", 1), ("Control theory survey", 1), ("Control theory", 1)])
        self.assertEqual({p for _, p in web.pages}, {1})

    def test_the_web_engine_is_asked_only_on_a_first_page(self):
        web = Paged("web_search")
        self.cursor = topiccursor.Memory(queries_per_topic=1, max_pages=5)
        topics = [("Control theory", 10, "core")]
        self.run_fill({"web_search": True, "queries_per_topic": 1, "queue_high": 70}, topics=topics, agents=[],
                      sources=dict(self.srcs, web_search=web))     # 40 rows from the first page, 30 from the second
        self.assertEqual([p for _, p in web.pages], [1])
        self.assertEqual([p for _, p in self.srcs["openalex"].pages], [1, 2])

    def test_a_renewal_after_a_finish_starts_the_cursor_again_and_a_renewal_before_it_does_not(self):
        key = agenttopics.key_of("Card games")
        self.cursor.restart(key, since=100)
        for _ in range(4):
            self.cursor.advance(key, new_rows=False, pages=5)
        self.fill_by_writer(100)
        self.run_fill(outstanding=["Card games"], since={"Card games": 100}, stalled=lambda: False)
        self.assertEqual((self.searches("Card games"), self.cursor.get(key)["streak"]), (4, 4))
        self.run_fill(outstanding=["Card games"], since={"Card games": 200}, stalled=lambda: False)
        self.assertEqual(self.cursor.get(key)["searches"], 1)      # cleared, then its one new-topic search
        self.assertEqual(self.cursor.get(key)["since"], 200)

    # what counts as a search

    def test_a_search_no_source_answered_counts_for_nothing(self):
        for s in self.srcs.values():
            s.refuse = "down"
        self.run_fill()
        self.assertEqual(self.day(), (0, 0))
        self.assertEqual(self.searches("Control theory"), 0)

    def test_a_query_with_no_letter_or_digit_moves_the_cursor_and_counts_for_nothing(self):
        self.cursor = topiccursor.Memory(queries_per_topic=1, max_pages=5)
        self.run_fill({"queries_per_topic": 1}, topics=[("★★★", 10, "core")], agents=[])
        self.assertEqual(self.day(), (0, 0))
        place = self.cursor.get(discover.cursor_key("★★★"))
        self.assertEqual((place["searches"], place["page"]), (0, 4))        # three slots, each a skip to the next page
        self.assertEqual([s.searches for s in self.srcs.values()], [[], [], []])

    def test_a_refill_ended_by_the_total_cap_counts_for_nothing(self):
        got = self.run_fill({"queued_total": 40}, sources=dict(self.srcs, openalex=self.crowded(40)))   # another writer fills the queue
        self.assertTrue(got["capped"])
        self.assertEqual(self.day(), (0, 0))
        self.assertEqual(self.searches("Control theory") + self.searches("Signal processing"), 0)

    def test_a_search_cut_by_the_high_still_counts(self):
        self.run_fill()
        self.assertEqual(self.day(), (1, 1))

    def test_a_topic_with_no_letter_or_digit_has_a_cursor_key_of_no_text(self):
        key = discover.cursor_key("★★★")
        self.assertTrue(key.startswith("#") and "★" not in key)
        self.assertEqual(discover.cursor_key("Card games"), "cardgames")

    def test_bad_cursor_inputs_are_refused_before_anything_is_asked(self):
        for bad in ({"outstanding": "Card games"}, {"since": {"Card games": "x"}, "outstanding": ["Card games"]}, {"cursor": object()}):
            with self.subTest(bad=bad):
                with self.assertRaises(KbError):
                    self.fill({"wander_share": 0.0}, topics=SEEDS, agent_topics=PAIR, sources=self.srcs, **bad)
        self.assertEqual([s.searches for s in self.srcs.values()], [[], [], []])



class ReviewRoundOneOfC(SmallQueueTest):
    """Findings of the first review of increment C."""

    def one_line(self, prompt):
        return "control theory books"

    def test_a_topic_whose_model_gives_one_query_asks_its_next_page_not_the_same_page_again(self):
        topics = [("Control theory", 10, "core")]
        for _ in range(3):
            self.drain()
            self.run_fill(topics=topics, agents=[], chat=self.one_line, cache={})
        self.assertEqual(self.srcs["openalex"].pages[:3], [("control theory books", 1), ("control theory books", 2), ("control theory books", 3)])

    def test_with_more_queries_in_the_plan_than_made_the_cursor_goes_round_those_made(self):
        self.cursor = topiccursor.Memory(queries_per_topic=4, max_pages=5)
        topics = [("Control theory", 10, "core")]
        for _ in range(4):
            self.drain()
            self.run_fill({"queries_per_topic": 4}, topics=topics, agents=[])
        self.assertEqual([p for _, p in self.srcs["openalex"].pages[:4]], [1, 1, 1, 2])

    def test_a_cursor_left_past_the_queries_made_goes_on_from_the_next_page(self):
        self.cursor.seek(discover.cursor_key("Control theory"), query=2, page=1)
        self.run_fill(topics=[("Control theory", 10, "core")], agents=[], chat=self.one_line, cache={})
        self.assertEqual(self.srcs["openalex"].pages[0], ("control theory books", 2))

    def test_cursors_kept_in_memory_for_the_run_make_no_refill_for_new_topics(self):
        self.cursor.fallback = True
        self.fill_by_writer(100)
        got = self.run_fill(outstanding=["Card games"], stalled=lambda: False)
        self.assertEqual(got["requests"], {})
        self.assertEqual(self.searches("Card games"), 0)

    def test_a_since_out_of_range_is_taken_as_none_and_the_refill_goes_on(self):
        got = self.run_fill(outstanding=["Card games"], since={"Card games": -5})
        self.assertGreater(got["added"], 0)
        self.assertEqual(self.cursor.get(discover.cursor_key("Card games"))["since"], 0)

    def test_the_old_picks_are_gone(self):
        self.assertFalse(hasattr(discover, "_picks"))


class GitHub(Source):
    """A fake GitHub source: `search` takes the floors as keywords, as `srcgithub.search` does, and answers with the counts of what it skipped."""

    def __init__(self, rows=None, refuse=None, skip=False, skipped=None):
        super().__init__("github", rows or rows_for("github"), refuse)
        self.skip, self.skipped, self.kw = skip, skipped or {}, []

    def search(self, query, get, limit, page=1, **kw):
        self.kw.append(kw)
        if self.skip:
            raise srcgithub.QuerySkipped("GitHub could not read the query")
        found = super().search(query, get, limit, page=page)
        return dict(found, skipped=dict(self.skipped))


class GitHubTest(Case):
    PLAN = {"queue_high": 100, "wander_share": 0.0, "queue_low": 10**5, "github": True, "github_per_day": 2}

    def test_github_is_asked_after_wikipedia_and_before_the_web_engine_only_when_the_plan_switches_it_on(self):
        self.assertEqual(discover.SOURCES, ("openalex", "arxiv", "wikipedia", "github", "web_search"))
        self.assertIn("github", discover.PAGED)
        order = []

        class Ordered(Source):
            def search(self, query, get, limit, *more, **kw):   # arXiv's pacer, or GitHub's page, comes fourth
                order.append(self.name)
                return Source.search(self, query, get, limit, page=kw.get("page", 1))

        sources = {name: Ordered(name, lambda q: []) for name in ("openalex", "arxiv", "wikipedia", "github", "web_search")}
        self.fill(dict(self.PLAN, web_search=True), sources=sources, repo_max_mb=25)
        self.assertEqual(order[:5], ["openalex", "arxiv", "wikipedia", "github", "web_search"])
        off = GitHub()
        self.fill({"queue_high": 20, "wander_share": 0.0}, sources=dict(self.sources(), github=off), repo_max_mb=25)
        self.assertEqual(off.searches, [])

    def test_the_floors_and_the_number_of_words_come_from_the_plan_and_the_size_bound_from_repo_max_mb(self):
        github = GitHub()
        self.fill(dict(self.PLAN, github_min_stars=7, github_size_factor=1.5, github_query_words=4), sources=dict(self.sources(), github=github),
                  repo_max_mb=25)
        self.assertTrue(github.kw)
        self.assertEqual(github.kw[0], {"min_stars": 7, "max_size_kb": int(1.5 * 25 * 1024), "words": 4})

    def test_without_an_archive_size_github_is_not_asked(self):
        github = GitHub()
        self.fill(self.PLAN, sources=dict(self.sources(), github=github))
        self.assertEqual(github.searches, [])
        self.assertIn("github: repo_max_mb is 0, so no repository can be taken",
                      [f"{f.get('source')}: {f.get('reason')}" for f in self.log.of("discover", "skipped")])

    def test_github_is_asked_at_most_its_number_a_day_and_again_the_next_day(self):
        github = GitHub()
        self.fill(self.PLAN, sources=dict(self.sources(), github=github), repo_max_mb=25)
        self.assertEqual(len(github.searches), 2)
        self.assertEqual(self.counters()[("2026-11-16", "github_queries")], 2)
        more = GitHub()
        self.fill(self.PLAN, sources=dict(self.sources(), github=more), repo_max_mb=25)
        self.assertEqual(more.searches, [])
        again = GitHub()
        self.fill(self.PLAN, now=LATER, sources=dict(self.sources(), github=again), repo_max_mb=25)
        self.assertEqual(len(again.searches), 2)

    def test_github_requests_are_paced_by_their_own_gap(self):
        sources = {"github": Asking("github", rows_for("github"))}
        sources["github"].search = lambda query, get, limit, page=1, **kw: (sources["github"].got.append(get("https://api.github.com/x")),
                                                                              {"candidates": [], "rejected": [], "skipped": {}})[1]
        self.fill(dict(self.PLAN, openalex=False, arxiv=False, wikipedia=False, github_per_day=3, gap_github_s=8), sources=sources, repo_max_mb=25,
                  get=lambda url, headers=None, timeout=None: (200, {}, b""))
        self.assertEqual(len(sources["github"].got), 3)
        self.assertEqual(self.clock.slept, [8, 8])

    def test_a_query_github_cannot_read_is_skipped_and_counted_and_the_source_stays_on(self):
        github = GitHub(skip=True)
        got = self.fill(dict(self.PLAN, github_per_day=3), sources=dict(self.sources(), github=github), repo_max_mb=25)
        self.assertEqual(len(github.searches), 0)
        self.assertEqual(len(github.kw), 3)
        self.assertNotIn("github", got["refused"])
        self.assertEqual(self.counters()[("2026-11-16", "github_skipped_queries")], 3)
        self.assertNotIn(("2026-11-16", "source_off:github"), self.counters())
        self.assertTrue(self.rows())     # the other sources went on

    def test_a_query_github_alone_cannot_read_moves_the_topic_on_and_is_not_asked_again(self):
        # review of increment D, F1: with no other source answering, the cursor still moves past the query GitHub skipped
        github = GitHub(skip=True)
        self.fill(dict(self.PLAN, openalex=False, arxiv=False, wikipedia=False, github_per_day=6), sources={"github": github}, repo_max_mb=25)
        asked = [q for q, _ in github.pages]
        self.assertEqual(len(asked), 0)        # the fake records pages only when it answers
        self.assertEqual(self.counters()[("2026-11-16", "github_skipped_queries")], 6)
        sent = []

        class Recording(GitHub):
            def search(self, query, get, limit, page=1, **kw):
                sent.append((query, page))
                return super().search(query, get, limit, page, **kw)

        self.counters()
        recording = Recording(skip=True)
        self.fill(dict(self.PLAN, openalex=False, arxiv=False, wikipedia=False, github_per_day=6), now=LATER, sources={"github": recording}, repo_max_mb=25)
        self.assertEqual(len(sent), 6)
        self.assertEqual(len(set(sent)), 6)     # no query is sent twice

    def test_a_query_with_no_word_for_github_costs_none_of_its_daily_searches(self):
        # review of increment D, F2: GitHub is sent no request for such a query, so it is not counted as one
        github = GitHub()
        with mock.patch.object(crawlqueries, "make_queries", lambda *a, **k: ["the and of", "OR not", "a to the"]):
            self.fill(dict(self.PLAN, openalex=False, arxiv=False, wikipedia=False), sources={"github": github}, repo_max_mb=25)
        self.assertEqual(github.kw, [])
        self.assertNotIn(("2026-11-16", "github_queries"), self.counters())

    def test_the_archive_size_takes_the_plans_bound(self):
        # review of increment D, F3: fill takes what the plan reader takes, so the size bound always reaches the source in range
        for bad in (-1, 201, 25.0, True, "25"):
            with self.subTest(bad), self.assertRaises(KbError):
                self.fill(self.PLAN, repo_max_mb=bad)

    def test_a_refusal_turns_github_off_for_the_day_and_the_others_go_on(self):
        github = GitHub(refuse="status 403")
        got = self.fill(self.PLAN, sources=dict(self.sources(), github=github), repo_max_mb=25)
        self.assertEqual(got["refused"], {"github": "status 403"})
        self.assertEqual(self.counters()[("2026-11-16", "source_off:github")], 1)
        self.assertTrue(self.rows())

    def test_rows_are_queued_as_github_and_floor_rejects_are_noted_by_reason_and_never_queued(self):
        github = GitHub(rows=lambda q: [candidate("https://github.com/owner/" + "".join(c for c in q if c.isalnum()), "github")],
                        skipped={"fork": 2, "under the star floor": 3})
        got = self.fill(dict(self.PLAN, openalex=False, arxiv=False, wikipedia=False), sources={"github": github}, repo_max_mb=25)
        rows = self.rows()
        self.assertTrue(rows and {r[1] for r in rows} == {"github"})
        self.assertEqual(got["github_floor"], {"fork": 4, "under the star floor": 6})
        floor = [(f.get("reason"), f.get("n")) for f in self.log.of("discover", "ok") if f.get("source") == "github" and f.get("reason")]
        self.assertEqual(sorted(floor), [("below the floor: fork", 4), ("below the floor: under the star floor", 6)])

    def test_the_real_module_is_the_default(self):
        self.assertIs(discover._registry({"web_search_engine": "duckduckgo"})["github"], srcgithub)

    def test_the_check_goes_round_the_queries_made_as_a_refill_does(self):
        # with no model a topic has its three plain queries whatever `queries_per_topic` says: a refill goes to the next page after
        # them, so the web engine, which is asked on the first page only, is asked three times, not `queries_per_topic` times
        with tempfile.TemporaryDirectory() as tmp:
            plan, topics = Path(tmp, "plan.txt"), Path(tmp, "topics.txt")
            plan.write_text("[sources]\nweb_search = on\nweb_search_per_day = 50\nwander_share = 0\n[limits]\nqueue_high = 60\n"
                            "queries_per_topic = 5\n", encoding="utf-8")      # six searches: one round of the three queries on two pages
            topics.write_text("[core weight=10]\nControl theory\n", encoding="utf-8")
            got = discover.check(str(plan), str(topics), now=NOW, load_config=lambda: {})
        self.assertEqual(got["sources"]["web_search"]["queries"],
                         ["Control theory", "Control theory survey", "Control theory introduction"])

    def test_the_check_lists_github_its_words_and_cuts_its_requests_to_the_days_number(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan, topics = Path(tmp, "plan.txt"), Path(tmp, "topics.txt")
            plan.write_text("[sources]\ngithub = on\ngithub_per_day = 2\ngithub_query_words = 2\n[limits]\nqueue_high = 100\n", encoding="utf-8")
            topics.write_text("[core weight=10]\nControl theory and its uses\nSignal processing\nCategory theory\n", encoding="utf-8")
            got = discover.check(str(plan), str(topics), now=NOW, load_config=lambda: {})
        shown = got["sources"]["github"]
        self.assertTrue(shown["on"])
        self.assertEqual(shown["requests"], 2)
        self.assertEqual(shown["gap_s"], 10)
        self.assertEqual(len(shown["queries"]), 2)
        self.assertTrue(all(len(q.split()) <= 2 for q in shown["queries"]))
        self.assertEqual(shown["min_stars"], 10)


class Web(Source):
    """A fake web engine that takes a Markdown search's keywords, as `srclangsearch.search` does, and says how many it dropped."""

    def __init__(self, dropped=1):
        super().__init__("web_search", rows_for("web"))
        self.kw, self.dropped = [], dropped

    def search(self, query, get, limit, **kw):
        self.kw.append(kw)
        found = super().search(query, get, limit)
        return dict(found, dropped=self.dropped) if kw.get("suffixes") else found


class MarkdownTest(Case):
    """Web searches aimed at Markdown and text files (plan `2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`, increment E)."""
    PLAN = {"queue_high": 100, "wander_share": 0.0, "queue_low": 10**5, "openalex": False, "arxiv": False, "wikipedia": False, "web_search": True,
            "web_search_engine": "langsearch", "web_search_per_day": 5}

    def test_the_keys_have_their_defaults_and_bounds(self):
        plan = discover.normalize_plan({})
        self.assertEqual((plan["web_search_markdown_share"], plan["web_search_markdown_words"], plan["web_search_markdown_domains"]),
                         (0, ["markdown", "README"], ["raw.githubusercontent.com"]))
        plan["web_search_markdown_words"].append("x")
        self.assertEqual(discover.normalize_plan({})["web_search_markdown_words"], ["markdown", "README"])   # a default is never shared
        for key, bad in (("web_search_markdown_share", (-0.1, 1.1, True, "0.2")), ("web_search_markdown_words", ([], ["a", "b", "c", "d"], ["site:x"], "markdown", [5])),
                         ("web_search_markdown_domains", ([], ["d{}.example".format(i) for i in range(11)], ["Raw.example.org"], ["1.2.3.4"], "raw.githubusercontent.com"))):
            for value in bad:
                with self.subTest(key=key, value=value), self.assertRaises(KbError):
                    discover.normalize_plan({key: value})

    def test_the_plan_file_gives_the_words_apart_by_spaces_and_the_domains_by_commas(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "plan.txt")
            path.write_text("[sources]\nweb_search_markdown_share = 0.25\nweb_search_markdown_words = markdown docs\n"
                            "web_search_markdown_domains = raw.githubusercontent.com, docs.example.org\n", encoding="utf-8")
            got = discover.read_plan(str(path))
            self.assertEqual(got, {"web_search_markdown_share": 0.25, "web_search_markdown_words": ["markdown", "docs"],
                                   "web_search_markdown_domains": ["raw.githubusercontent.com", "docs.example.org"]})
            for text in ("web_search_markdown_words = a b c d", "web_search_markdown_words = site:x", "web_search_markdown_domains = x.org/path",
                         "web_search_markdown_domains = A.org", "web_search_markdown_words ="):
                path.write_text("[sources]\n" + text + "\n", encoding="utf-8")
                with self.subTest(text), self.assertRaises(KbError):
                    discover.read_plan(str(path))

    def test_by_default_no_search_is_a_markdown_search(self):
        web = Web()
        self.fill(self.PLAN, sources={"web_search": web})
        self.assertTrue(web.kw)
        self.assertEqual([k for k in web.kw if k], [])

    def test_the_share_of_searches_are_markdown_searches_and_count_against_the_days_number(self):
        web = Web(dropped=2)
        got = self.fill(dict(self.PLAN, web_search_markdown_share=0.4), sources={"web_search": web})
        self.assertEqual(len(web.kw), 5)
        marked = [k for k in web.kw if k]
        self.assertEqual(len(marked), 2)
        self.assertEqual([bool(k) for k in web.kw], [False, False, True, False, True])     # the n-th is one once n is within 0.4 of the searches
        self.assertEqual(marked[0], {"extra_words": ["markdown", "README"], "domains": ["raw.githubusercontent.com"], "suffixes": srclangsearch.TEXT_SUFFIXES})
        self.assertEqual(self.counters()[("2026-11-16", "web_search_queries")], 5)
        self.assertEqual(self.counters()[("2026-11-16", "web_search_markdown")], 2)
        self.assertEqual(got["markdown"], {"searches": 2, "queued": 6, "dropped": 4})
        lines = [(f.get("reason"), f.get("n")) for f in self.log.of("discover", "ok") if f.get("source") == "web_search" and f.get("reason")]
        self.assertEqual(lines, [("markdown searches", 2), ("markdown search queued", 6), ("markdown search dropped, not a text file", 4)])

    def test_only_the_rows_the_queue_took_count_as_queued(self):
        # review of increment E, F1: every Markdown result is on one site, so the site's cap leaves most of them out
        web = Web(dropped=0)
        got = self.fill(dict(self.PLAN, web_search_markdown_share=1, queued_per_domain=2), sources={"web_search": web})
        self.assertEqual(got["markdown"]["searches"], 5)
        self.assertEqual(got["markdown"]["queued"], 2)

    def test_the_share_is_kept_across_refills_of_the_day(self):
        for _ in range(5):
            web = Web()
            self.fill(dict(self.PLAN, web_search_markdown_share=0.4, web_search_per_day=10, queue_high=3), sources={"web_search": web})
            self.drain()
        counts = self.counters()
        self.assertEqual(counts[("2026-11-16", "web_search_markdown")], int(0.4 * counts[("2026-11-16", "web_search_queries")]))

    def test_with_duckduckgo_no_search_is_a_markdown_search(self):
        web = Web()
        self.fill(dict(self.PLAN, web_search_engine="duckduckgo", web_search_markdown_share=1), sources={"web_search": web})
        self.assertTrue(web.kw)
        self.assertEqual([k for k in web.kw if k], [])

    def test_the_check_shows_the_share_the_words_and_the_domains(self):
        with tempfile.TemporaryDirectory() as tmp:
            plan, topics = Path(tmp, "plan.txt"), Path(tmp, "topics.txt")
            plan.write_text("[sources]\nweb_search = on\nweb_search_engine = langsearch\nweb_search_markdown_share = 0.5\n", encoding="utf-8")
            topics.write_text("[core weight=10]\nControl theory\n", encoding="utf-8")
            shown = discover.check(str(plan), str(topics), now=NOW, load_config=lambda: {})["sources"]["web_search"]
        self.assertEqual(shown["markdown"], {"share": 0.5, "words": ["markdown", "README"], "domains": ["raw.githubusercontent.com"]})


if __name__ == "__main__":
    unittest.main()
