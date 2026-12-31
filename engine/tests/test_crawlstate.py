"""The ceilings, the counters and the changes of a candidate row (`kb/crawlstate.py`, Increment E of the plan `2026-11-16-build-the-safeguards-of-the-unattended-crawl`).

`crawlstate` is the only module that changes the state of a row of `candidates.sqlite` and the only one that writes its counters. Every test runs against a temporary queue made by `crawlqueue.connect`, with a clock it
passes in; a crash is a failure injected before each statement. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlstate engine.tests.test_crawlqueue`."""
import datetime
import os
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing

from engine.tests import ENGINE_DIR

from kb import KbError, crawlplan, crawlqueue, crawlstate

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC)


def plan(**changes):
    out = crawlplan.defaults()
    out.update(timezone="UTC", fetches_per_day=100, per_domain_per_day=100, batch=100, cards_per_day=100, retries=3, domain_refusals=3)
    out.update(changes)
    return out


def stamp(moment):
    return moment.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class Failing:
    """A connection that fails once, before its n-th statement, and otherwise passes everything to the real one."""

    def __init__(self, conn, fail_at):
        self.conn, self.fail_at, self.calls, self.failed = conn, fail_at, 0, False

    def execute(self, *args):
        self.calls += 1
        if self.calls == self.fail_at and not self.failed:
            self.failed = True
            raise sqlite3.OperationalError("injected failure")
        return self.conn.execute(*args)

    def __getattr__(self, name):
        return getattr(self.conn, name)


class Case(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.folder = os.path.realpath(self._tmp.name)
        self.conn = crawlqueue.connect(self.folder)
        self.addCleanup(self.conn.close)
        self.plan = plan()

    def other(self):
        conn = crawlqueue.connect(self.folder)
        self.addCleanup(conn.close)
        return conn

    def add(self, name, domain="a.example", weight=1, added="2026-11-16T10:00:00Z", depth=0, status="queued", tries=0, next_try=None, updated=None, run_id=None, topic=None):
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, domain, weight, depth, status, tries, next_try, run_id, added, updated, topic) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                          (name, f"https://{domain}/{name}", "openalex", domain, weight, depth, status, tries, next_try, run_id, added, updated or added, topic))
        return self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (name,)).fetchone()[0]

    def row(self, ident):
        cur = self.conn.execute("SELECT * FROM candidates WHERE id = ?", (ident,))
        return dict(zip([d[0] for d in cur.description], cur.fetchone()))

    def counters(self):
        return dict(((day, key), n) for day, key, n in self.conn.execute("SELECT day, key, n FROM counters"))

    def table(self):
        return self.conn.execute("SELECT * FROM candidates ORDER BY id").fetchall(), self.conn.execute("SELECT * FROM counters ORDER BY day, key").fetchall()

    def reserve(self, now=NOW, run="run-1", **kw):
        kw.setdefault("filed", 0)
        return crawlstate.reserve(self.conn, self.plan, now, run, **kw)


class Order(Case):
    def topic_of(self, row):
        return self.conn.execute("SELECT topic FROM candidates WHERE id = ?", (row,)).fetchone()[0]

    def take(self, n, **kw):
        return [self.reserve(run=f"run-{i}", **kw)[0]["id"] for i in range(n)]

    def test_within_a_group_oldest_first_then_lower_depth_then_the_first_found_and_a_wandered_row_last(self):
        a = self.add("a", weight=5, added="2026-11-16T09:00:00Z")
        b = self.add("b", weight=5, added="2026-11-16T07:00:00Z", depth=2)
        c = self.add("c", weight=5, added="2026-11-16T07:00:00Z", depth=1)
        d = self.add("d", weight=5, added="2026-11-16T07:00:00Z", depth=1)
        w = self.add("w", weight=None, added="2026-11-16T01:00:00Z")
        self.assertEqual(self.take(5), [c, d, b, a, w])
        self.assertEqual(self.reserve(), (None, "nothing_queued"))

    def test_a_group_of_weight_5_and_one_of_weight_1_share_the_fetches_five_to_one_and_the_heavier_goes_first_on_a_tie(self):
        heavy = [self.add(f"h{n}", weight=5, topic="heavy", domain=f"h{n}.example") for n in range(12)]
        light = [self.add(f"l{n}", weight=1, topic="light", domain=f"l{n}.example") for n in range(4)]
        got = self.take(12)
        self.assertEqual(got[0], heavy[0])
        self.assertEqual((sum(g in heavy for g in got), sum(g in light for g in got)), (10, 2))

    def test_topics_of_equal_weight_are_taken_in_turn_and_not_the_first_one_to_the_end(self):
        rows = {t: [self.add(f"{t}{n}", weight=10, topic=t, domain=f"{t}{n}.example", added="2026-11-17T18:34:27Z") for n in range(4)] for t in "abc"}
        got = self.take(9)
        self.assertEqual([self.topic_of(g) for g in got], ["a", "b", "c"] * 3)
        self.assertEqual(got[:3], [rows["a"][0], rows["b"][0], rows["c"][0]])

    def test_within_a_topic_the_oldest_row_goes_first(self):
        late = self.add("late", weight=10, topic="a", domain="late.example", added="2026-11-17T12:00:00Z")
        early = self.add("early", weight=10, topic="a", domain="early.example", added="2026-11-17T08:00:00Z")
        other = self.add("other", weight=10, topic="b", domain="other.example", added="2026-11-17T20:00:00Z")
        self.assertEqual(self.take(3), [early, other, late])

    def test_topics_of_weight_10_and_5_share_the_fetches_two_to_one_over_thirty(self):
        for n in range(40):
            self.add(f"h{n}", weight=10, topic="core", domain=f"h{n}.example")
            self.add(f"e{n}", weight=5, topic="exploratory", domain=f"e{n}.example")
        got = self.take(30)
        self.assertEqual([sum(self.topic_of(g) == t for g in got) for t in ("core", "exploratory")], [20, 10])

    def test_the_turn_goes_to_the_smallest_fetches_for_its_weight_and_a_tie_to_the_heavier_topic(self):
        for n in range(12):
            self.add(f"h{n}", weight=10, topic="core", domain=f"h{n}.example")
            self.add(f"e{n}", weight=5, topic="exploratory", domain=f"e{n}.example")
        got = [self.topic_of(g) for g in self.take(8)]
        self.assertEqual(got, ["core", "exploratory", "core", "core", "exploratory", "core", "core", "exploratory"])      # fetches over weight: 0 0 (tie: heavier), .1 .0, .1 .2, .2 .2 (tie), ...

    def test_a_topic_of_weight_1_gets_one_fetch_for_ten_of_a_topic_of_weight_10(self):
        for n in range(20):
            self.add(f"h{n}", weight=10, topic="core", domain=f"h{n}.example")
            self.add(f"l{n}", weight=1, topic="low", domain=f"l{n}.example")
        got = self.take(11)
        self.assertEqual([sum(self.topic_of(g) == t for g in got) for t in ("core", "low")], [10, 1])

    def test_a_topic_with_nothing_eligible_is_skipped_and_the_turn_goes_on(self):
        self.add("a1", weight=10, topic="a", domain="a1.example", next_try="2026-11-17T00:00:00Z")      # waiting for its next try (the clock is 2026-11-16)
        b1 = self.add("b1", weight=10, topic="b", domain="b1.example")
        b2 = self.add("b2", weight=10, topic="b", domain="b2.example")
        self.assertEqual(self.take(2), [b1, b2])

    def test_a_row_of_a_site_at_its_cap_does_not_take_its_topics_turn(self):
        self.plan = plan(per_domain_per_day=1)
        a1 = self.add("a1", weight=10, topic="a", domain="shared.example")
        a2 = self.add("a2", weight=10, topic="a", domain="shared.example")
        b1 = self.add("b1", weight=10, topic="b", domain="b1.example")
        b2 = self.add("b2", weight=10, topic="b", domain="b2.example")
        self.assertEqual(self.take(3), [a1, b1, b2])                                              # a2 waits: its site is at the cap, so b gets the turns

    def test_the_counts_are_kept_across_runs_so_two_runs_of_three_take_six_topics(self):
        for t in range(12):
            for n in range(2):
                self.add(f"t{t}n{n}", weight=10, topic=f"topic-{t:02d}", domain=f"t{t}n{n}.example", added="2026-11-17T18:34:27Z")
        self.plan = plan(batch=3)
        first = [self.reserve(run="run-a")[0]["id"] for _ in range(3)]
        second = [self.reserve(run="run-b")[0]["id"] for _ in range(3)]
        self.assertEqual(len({self.topic_of(r) for r in first + second}), 6)

    def test_rows_already_fetched_count_toward_their_topics_share_whatever_became_of_them(self):
        for status in ("kept", "rejected", "failed"):
            self.add(f"done-{status}", weight=10, topic="a", domain=f"done-{status}.example", status=status, tries=1)
        a = self.add("a1", weight=10, topic="a", domain="a1.example")
        b = self.add("b1", weight=10, topic="b", domain="b1.example")
        self.assertEqual(self.take(2), [b, a])                                                    # a has had three, b none

    def test_a_row_never_tried_does_not_count_and_a_queued_row_tried_before_does(self):
        self.add("retry", weight=10, topic="a", domain="retry.example", tries=1)                   # queued again after a failed try: it was fetched once
        a = self.add("a1", weight=10, topic="a", domain="a1.example")
        b = self.add("b1", weight=10, topic="b", domain="b1.example")
        got = self.take(2)
        self.assertEqual(got[0], b)                                                               # a has had one, b none

    def test_a_row_that_was_never_taken_leaves_its_topics_share_alone_whatever_its_status(self):
        for status in ("rejected", "blocked"):
            self.add(f"never-{status}", weight=10, topic="a", domain=f"never-{status}.example", status=status, tries=0)     # rejected for its type at discovery, or blocked: never fetched
        a = self.add("a1", weight=10, topic="a", domain="a1.example", added="2026-11-16T08:00:00Z")
        b = self.add("b1", weight=10, topic="b", domain="b1.example", added="2026-11-16T09:00:00Z")
        self.assertEqual(self.take(2), [a, b])                                                    # both at none: the older goes first, as if the rejected rows were not there

    def test_a_wandered_row_is_taken_only_when_no_weighted_row_is_eligible(self):
        w = self.add("w", weight=None, topic=None, domain="w.example", added="2026-11-16T01:00:00Z")
        a = self.add("a1", weight=10, topic="a", domain="a1.example")
        self.assertEqual(self.take(2), [a, w])

    def test_a_wandered_candidate_counts_as_weight_zero_and_ties_with_it_by_age(self):
        zero = self.add("zero", weight=0, added="2026-11-16T10:00:00Z")
        wandered = self.add("wandered", weight=None, added="2026-11-16T09:00:00Z")
        self.assertEqual([self.reserve()[0]["id"], self.reserve()[0]["id"]], [wandered, zero])

    def test_only_queued_rows_are_taken_and_a_row_waits_for_its_next_try(self):
        for status in ("fetching", "kept", "rejected", "failed", "blocked"):
            self.add(status, status=status)
        later = self.add("later", next_try="2026-11-16T12:00:01Z")
        self.assertEqual(self.reserve(), (None, "nothing_queued"))
        ready = self.add("ready", next_try="2026-11-16T12:00:00Z")
        self.assertEqual(self.reserve()[0]["id"], ready)
        self.assertEqual(self.reserve(), (None, "nothing_queued"))
        self.assertEqual(self.reserve(now=NOW + datetime.timedelta(seconds=1))[0]["id"], later)

    def test_a_row_with_no_site_is_not_taken_because_it_cannot_be_paced(self):
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, status, added, updated) VALUES ('x', 'https://x.example/', 'openalex', 'queued', ?, ?)", ("2026-11-16T10:00:00Z",) * 2)
        self.assertEqual(self.reserve(), (None, "nothing_queued"))


class Reserve(Case):
    def test_it_marks_the_row_fetching_adds_a_try_and_one_to_both_counters_in_one_step(self):
        ident = self.add("a")
        row, why = self.reserve(run="run-7")
        self.assertEqual(why, "")
        self.assertEqual((row["id"], row["status"], row["tries"], row["run_id"], row["updated"], row["address"]), (ident, "fetching", 1, "run-7", "2026-11-16T12:00:00Z", "https://a.example/a"))
        self.assertEqual(self.row(ident)["status"], "fetching")
        self.assertEqual(self.counters(), {("2026-11-16", "fetch"): 1, ("2026-11-16", "fetch:a.example"): 1})
        self.add("b", domain="b.example")
        self.reserve()
        self.assertEqual(self.counters(), {("2026-11-16", "fetch"): 2, ("2026-11-16", "fetch:a.example"): 1, ("2026-11-16", "fetch:b.example"): 1})

    def test_fetches_per_day_is_a_ceiling_that_ends_with_the_day(self):
        self.plan = plan(fetches_per_day=2)
        for name in "abcd":
            self.add(name, domain=f"{name}.example")
        self.assertIsNotNone(self.reserve()[0])
        self.assertIsNotNone(self.reserve()[0])
        self.assertEqual(self.reserve(), (None, "fetches_per_day"))
        self.assertEqual(self.counters()[("2026-11-16", "fetch")], 2)
        self.assertIsNotNone(self.reserve(now=NOW + datetime.timedelta(days=1))[0])

    def test_a_site_at_its_cap_is_skipped_and_not_blocked_and_other_sites_go_on(self):
        self.plan = plan(per_domain_per_day=1)
        first = self.add("a1", domain="a.example", weight=9)
        second = self.add("a2", domain="a.example", weight=9)
        other = self.add("b1", domain="b.example", weight=1)
        self.assertEqual(self.reserve()[0]["id"], first)
        self.assertEqual(self.reserve()[0]["id"], other)
        self.assertEqual(self.reserve(), (None, "nothing_queued"))
        self.assertEqual(self.row(second)["status"], "queued")
        self.assertEqual(self.reserve(now=NOW + datetime.timedelta(days=1))[0]["id"], second)

    def test_a_site_stopped_for_the_day_is_skipped_and_other_sites_are_still_taken(self):
        self.plan = plan(domain_refusals=2)
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-16', 'refusal:bad.example', 2)")
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-16', 'refusal:near.example', 1)")
        bad = self.add("bad", domain="bad.example", weight=9)
        near = self.add("near", domain="near.example", weight=5)
        good = self.add("good", domain="good.example", weight=1)
        self.assertEqual(self.reserve()[0]["id"], near)
        self.assertEqual(self.reserve()[0]["id"], good)
        self.assertEqual(self.reserve(), (None, "nothing_queued"))
        self.assertEqual(self.row(bad)["status"], "queued")
        self.assertEqual(self.row(bad)["tries"], 0)
        self.assertEqual(self.reserve(now=NOW + datetime.timedelta(days=1))[0]["id"], bad)

    def test_the_takeable_rows_are_the_queued_rows_that_reserve_would_take_one_after_the_other(self):
        self.plan = plan(domain_refusals=2, per_domain_per_day=2)
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-16', 'refusal:bad.example', 2)")
        for i in range(5):
            self.add(f"bad{i}", domain="bad.example")                       # a site stopped for the day: queued, not takeable
        for i in range(4):
            self.add(f"cap{i}", domain="cap.example")                       # a site that may give two a day
        self.add("waits", domain="wait.example", next_try="2026-11-16T18:00:00Z")   # not due yet
        self.add("nosite", domain=None)                                     # a row with no site cannot be paced
        self.add("good", domain="good.example")
        self.add("fetching", domain="good2.example", status="fetching")
        taken = crawlstate.takeable_count(self.conn, self.plan, NOW)
        self.assertEqual(taken, 3)                                          # two at the capped site (its day's limit), one at good.example
        got = 0
        while self.reserve()[0] is not None:
            got += 1
        self.assertEqual(got, taken)                                        # the count is what reserve then takes
        self.assertEqual(crawlstate.takeable_count(self.conn, self.plan, NOW), 0)

    def test_a_site_at_its_limit_of_the_day_is_not_takeable_and_is_again_the_next_day(self):
        self.plan = plan(per_domain_per_day=1)
        self.add("a1")
        self.add("a2")
        self.assertEqual(self.reserve()[0]["domain"], "a.example")
        self.assertEqual(crawlstate.takeable_count(self.conn, self.plan, NOW), 0)
        self.assertEqual(crawlstate.takeable_count(self.conn, self.plan, NOW + datetime.timedelta(days=1)), 1)

    def test_the_rows_set_apart_are_those_reserve_leaves_and_are_not_takeable(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment E
        linked, made, other = self.add("linked", domain="l.example"), self.add("made", domain="m.example"), self.add("other", domain="o.example")
        apart = crawlstate.set_apart({linked}, {made})
        self.assertEqual(apart, frozenset({linked, made}))
        self.assertEqual(crawlstate.takeable_count(self.conn, self.plan, NOW, apart=apart), 1)
        self.assertEqual(crawlstate.queued_apart(self.conn, apart), 2)
        self.assertEqual(self.reserve(held=apart)[0]["id"], other)                                 # in the ordinary order, reserve leaves the same rows
        self.assertEqual(crawlstate.takeable_count(self.conn, self.plan, NOW, apart=frozenset()), 2)   # once its request has ended, a row counts again

    def test_the_takeable_count_changes_nothing(self):
        self.plan = plan(domain_refusals=1)
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-16', 'refusal:bad.example', 1)")
        self.add("x", domain="bad.example")
        self.add("y")
        before = self.table()
        crawlstate.takeable_count(self.conn, self.plan, NOW)
        self.assertEqual(self.table(), before)

    def test_the_takeable_count_refuses_a_plan_and_a_time_it_cannot_read(self):
        for bad in ({"per_domain_per_day": True}, {"per_domain_per_day": 0}, {"domain_refusals": "3"}):
            with self.subTest(bad), self.assertRaises(KbError):
                crawlstate.takeable_count(self.conn, dict(self.plan, **bad), NOW)
        with self.assertRaises(KbError):
            crawlstate.takeable_count(self.conn, self.plan, datetime.datetime(2026, 11, 16, 12, 0))   # no time zone

    def claim(self, minutes=0, **keys):
        return crawlstate.claim_stalled_refill(self.conn, dict(self.plan, **keys), NOW + datetime.timedelta(minutes=minutes))

    def test_a_second_claim_waits_for_the_gap_and_says_that_it_is_not_the_first(self):
        self.assertEqual(self.claim(), "first")
        self.assertIsNone(self.claim())
        self.assertIsNone(self.claim(59))
        self.assertEqual(self.claim(60), "again")
        self.assertIsNone(self.claim(119))
        self.assertEqual(self.claim(120), "again")

    def test_the_gap_is_the_plans(self):
        self.assertEqual(self.claim(stalled_refill_gap_min=5), "first")
        self.assertIsNone(self.claim(4, stalled_refill_gap_min=5))
        self.assertEqual(self.claim(5, stalled_refill_gap_min=5), "again")

    def test_the_daily_cap_holds_however_long_the_gap_has_passed(self):
        self.assertEqual(self.claim(stalled_refills_per_day=2), "first")
        self.assertEqual(self.claim(60, stalled_refills_per_day=2), "again")
        self.assertIsNone(self.claim(600, stalled_refills_per_day=2))

    def test_a_new_day_starts_again_with_a_first_claim_and_no_gap(self):
        self.assertEqual(self.claim(11 * 60 + 50, stalled_refills_per_day=1), "first")
        self.assertIsNone(self.claim(11 * 60 + 55, stalled_refills_per_day=1))
        self.assertEqual(self.claim(12 * 60, stalled_refills_per_day=1), "first")   # 2026-11-17 00:00Z, the next day in UTC

    def test_a_stored_time_later_than_now_does_not_hold_refills_off(self):
        self.assertEqual(self.claim(300), "first")
        self.assertEqual(self.claim(0), "again")

    def test_two_connections_asking_at_once_get_one_claim(self):
        from kb import crawlqueue
        other = crawlqueue.connect(os.path.dirname(self.conn.execute("PRAGMA database_list").fetchone()[2]))
        self.addCleanup(other.close)
        got = [crawlstate.claim_stalled_refill(c, self.plan, NOW) for c in (self.conn, other)]
        self.assertEqual(got, ["first", None])

    def test_the_claim_follows_the_crawl_day_of_a_zone_that_is_not_utc_and_not_the_utc_date(self):
        zone = plan(timezone="America/New_York")                           # UTC-5 in November: the day ends at 05:00Z
        zone["stalled_refills_per_day"] = 1
        self.assertTrue(crawlstate.claim_stalled_refill(self.conn, zone, datetime.datetime(2026, 11, 17, 3, 0, tzinfo=UTC)))     # 22:00 on the 16th
        self.assertFalse(crawlstate.claim_stalled_refill(self.conn, zone, datetime.datetime(2026, 11, 17, 4, 30, tzinfo=UTC)))   # 23:30, the 17th in UTC and the 16th there
        self.assertTrue(crawlstate.claim_stalled_refill(self.conn, zone, datetime.datetime(2026, 11, 17, 5, 30, tzinfo=UTC)))    # 00:30 on the 17th
        self.assertFalse(crawlstate.claim_stalled_refill(self.conn, zone, datetime.datetime(2026, 11, 17, 20, 0, tzinfo=UTC)))

    def test_the_claim_refuses_a_plan_it_cannot_read_and_writes_its_count_and_its_time(self):
        with self.assertRaises(KbError):
            crawlstate.claim_stalled_refill(self.conn, dict(self.plan, timezone="Nowhere/Land"), NOW)
        with self.assertRaises(KbError):
            crawlstate.claim_stalled_refill(self.conn, self.plan, datetime.datetime(2026, 11, 16, 12, 0))
        crawlstate.claim_stalled_refill(self.conn, self.plan, NOW)
        self.assertEqual(self.counters(), {("2026-11-16", "refill_stalled"): 1, ("2026-11-16", "refill_stalled_at"): int(NOW.timestamp())})

    def test_the_batch_limits_the_rows_one_run_takes_and_another_run_takes_its_own(self):
        self.plan = plan(batch=2)
        for name in "abcde":
            self.add(name, domain=f"{name}.example")
        self.assertIsNotNone(self.reserve(run="r1")[0])
        self.assertIsNotNone(self.reserve(run="r1")[0])
        self.assertEqual(self.reserve(run="r1"), (None, "batch"))
        self.assertIsNotNone(self.reserve(run="r2")[0])
        self.assertEqual(self.reserve(run="r1"), (None, "batch"))

    def test_the_total_filed_ceiling_given_by_the_caller_stops_new_fetches(self):
        self.plan = plan(filed_total=5)
        self.add("a")
        self.assertEqual(self.reserve(filed=5), (None, "filed_total"))
        self.assertEqual(self.reserve(filed=99), (None, "filed_total"))
        self.assertEqual(self.row(1)["status"], "queued")
        self.assertIsNotNone(self.reserve(filed=4)[0])

    def test_the_order_of_the_ceilings_is_the_fetch_then_filed_then_batch_then_nothing(self):
        self.plan = plan(fetches_per_day=1, batch=1, filed_total=1)
        self.add("a")
        self.assertEqual(self.reserve(filed=1), (None, "filed_total"))
        self.assertIsNotNone(self.reserve(filed=0)[0])
        self.assertEqual(self.reserve(filed=1)[1], "fetches_per_day")
        self.assertEqual(self.reserve(filed=0)[1], "fetches_per_day")

    def test_the_day_is_the_plans_day_at_midnight_in_a_zone_with_a_change_of_clock(self):
        self.plan = plan(timezone="America/New_York", fetches_per_day=1)
        self.add("a", domain="a.example")
        self.add("b", domain="b.example")
        self.add("c", domain="c.example")
        late = datetime.datetime(2026, 11, 2, 4, 59, 59, tzinfo=UTC)               # 23:59:59 on the 1st, after the clocks went back
        self.assertIsNotNone(self.reserve(now=late)[0])
        self.assertEqual(self.reserve(now=late)[1], "fetches_per_day")
        self.assertEqual(self.reserve(now=datetime.datetime(2026, 11, 1, 6, 30, tzinfo=UTC))[1], "fetches_per_day")     # 01:30 EST: still the 1st
        self.assertIsNotNone(self.reserve(now=datetime.datetime(2026, 11, 2, 5, 0, 0, tzinfo=UTC))[0])                 # 00:00 on the 2nd
        self.assertEqual(sorted(day for day, key in self.counters() if key == "fetch"), ["2026-11-01", "2026-11-02"])

    def test_a_clock_set_back_counts_in_the_day_it_shows_and_does_not_lose_a_count(self):
        self.plan = plan(fetches_per_day=2)
        for name in "abc":
            self.add(name, domain=f"{name}.example")
        self.assertIsNotNone(self.reserve(now=NOW)[0])
        self.assertIsNotNone(self.reserve(now=NOW - datetime.timedelta(days=1))[0])        # yesterday's own count
        self.assertEqual(self.counters()[("2026-11-15", "fetch")], 1)
        self.assertIsNotNone(self.reserve(now=NOW)[0])
        self.assertEqual(self.reserve(now=NOW)[1], "fetches_per_day")
        self.assertEqual(self.counters()[("2026-11-16", "fetch")], 2)

    def test_a_time_without_a_zone_a_bad_run_name_or_a_bad_plan_is_refused_and_changes_nothing(self):
        self.add("a")
        before = self.table()
        with self.assertRaises(KbError):
            crawlstate.reserve(self.conn, self.plan, datetime.datetime(2026, 11, 16, 12), "r", 0)
        for run in ("", "a b", None, 5, "x" * 65):
            with self.assertRaises(KbError):
                crawlstate.reserve(self.conn, self.plan, NOW, run, 0)
        for bad in (None, {}, [], dict(self.plan, batch="8"), dict(self.plan, batch=True), dict(self.plan, batch=0), dict(self.plan, fetches_per_day=-1), dict(self.plan, timezone=5)):
            with self.assertRaises(KbError):
                crawlstate.reserve(self.conn, bad, NOW, "r", 0)
        for filed in (None, -1, True, "5", 1.5):
            with self.assertRaises(KbError):
                crawlstate.reserve(self.conn, self.plan, NOW, "r", filed=filed)
        self.assertEqual(self.table(), before)
        self.assertFalse(self.conn.in_transaction)

    def test_a_failure_before_any_statement_leaves_all_of_it_or_none_of_it(self):
        self.add("a")
        self.add("b", domain="b.example")
        before = self.table()
        probe = Failing(self.conn, 10**6)
        self.assertIsNotNone(crawlstate.reserve(probe, self.plan, NOW, "r", 0)[0])
        statements = probe.calls
        self.assertGreaterEqual(statements, 5)
        self.conn.execute("UPDATE candidates SET status = 'queued', tries = 0, run_id = NULL, updated = added")
        self.conn.execute("DELETE FROM counters")
        self.assertEqual(self.table(), before)
        for n in range(1, statements + 1):
            failing = Failing(self.conn, n)
            with self.subTest(statement=n):
                with self.assertRaises(sqlite3.OperationalError):
                    crawlstate.reserve(failing, self.plan, NOW, "r", 0)
                self.assertFalse(self.conn.in_transaction)
                self.assertEqual(self.table(), before)
        done = Failing(self.conn, 10**6)
        self.assertIsNotNone(crawlstate.reserve(done, self.plan, NOW, "r", 0)[0])
        self.assertEqual(self.counters(), {("2026-11-16", "fetch"): 1, ("2026-11-16", "fetch:a.example"): 1})

    def test_two_connections_racing_for_one_row_get_it_once(self):
        self.add("only")
        second = self.other()
        first_row, _ = self.reserve(run="r1")
        again, why = crawlstate.reserve(second, self.plan, NOW, "r2", 0)
        self.assertIsNotNone(first_row)
        self.assertEqual((again, why), (None, "nothing_queued"))
        self.assertEqual(self.counters()[("2026-11-16", "fetch")], 1)

    def test_threads_racing_over_many_rows_take_each_row_once_and_count_each_once(self):
        for i in range(12):
            self.add(f"r{i}", domain=f"s{i}.example", weight=i)
        results, errors = [], []
        barrier = threading.Barrier(4)

        def work(name):
            conn = crawlqueue.connect(self.folder)
            try:
                barrier.wait()
                while True:
                    row, why = crawlstate.reserve(conn, self.plan, NOW, name, 0)
                    if row is None:
                        break
                    results.append(row["id"])
            except BaseException as e:           # noqa: BLE001
                errors.append(e)
            finally:
                conn.close()

        threads = [threading.Thread(target=work, args=(f"w{i}",)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=120)
        self.assertEqual(errors, [])
        self.assertEqual(sorted(results), list(range(1, 13)))
        self.assertEqual(self.counters()[("2026-11-16", "fetch")], 12)
        self.assertEqual([r[0] for r in self.conn.execute("SELECT tries FROM candidates")], [1] * 12)


class Stale(Case):
    def test_a_row_fetching_for_over_30_minutes_goes_back_to_queued_as_a_try_and_the_count_stays(self):
        old = self.add("old", status="fetching", tries=1, updated="2026-11-16T11:29:59Z", run_id="r0")
        edge = self.add("edge", domain="b.example", status="fetching", tries=1, updated="2026-11-16T11:30:00Z")
        fresh = self.add("fresh", domain="c.example", status="fetching", tries=1, updated="2026-11-16T11:45:00Z")
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-16', 'fetch', 3)")
        self.assertEqual(crawlstate.requeue_stale(self.conn, self.plan, NOW), {"requeued": 1, "failed": 0})
        got = self.row(old)
        self.assertEqual((got["status"], got["tries"], got["next_try"], got["updated"]), ("queued", 1, "2026-11-16T13:00:00Z", "2026-11-16T12:00:00Z"))
        self.assertIn("stalled", got["reason"])
        self.assertEqual(self.row(edge)["status"], "fetching")                    # exactly 30 minutes is not over it
        self.assertEqual(self.row(fresh)["status"], "fetching")
        self.assertEqual(self.counters(), {("2026-11-16", "fetch"): 3})
        self.assertEqual(crawlstate.requeue_stale(self.conn, self.plan, NOW + datetime.timedelta(seconds=1))["requeued"], 1)

    def test_a_row_that_has_reached_its_tries_is_failed_with_a_reason_and_not_queued_again(self):
        gone = self.add("gone", status="fetching", tries=3, updated="2026-11-16T10:00:00Z")
        under = self.add("under", domain="b.example", status="fetching", tries=2, updated="2026-11-16T10:00:00Z")
        self.assertEqual(crawlstate.requeue_stale(self.conn, self.plan, NOW), {"requeued": 1, "failed": 1})
        got = self.row(gone)
        self.assertEqual((got["status"], got["next_try"]), ("failed", None))
        self.assertIn("3", got["reason"])
        self.assertEqual(self.row(under)["status"], "queued")
        self.assertEqual(self.row(under)["next_try"], "2026-11-16T18:00:00Z")      # the second try waits 6 hours

    def test_the_wait_grows_with_the_tries_and_other_rows_are_left_alone(self):
        self.plan = plan(retries=10)
        ids = [self.add(f"t{n}", domain=f"s{n}.example", status="fetching", tries=n, updated="2026-11-16T09:00:00Z") for n in (1, 2, 3, 4)]
        other = [self.add(s, domain=f"{s}.example", status=s, tries=1, updated="2026-11-16T09:00:00Z") for s in ("queued", "kept", "rejected", "failed", "blocked")]
        before = [self.row(i) for i in other]
        crawlstate.requeue_stale(self.conn, self.plan, NOW)
        self.assertEqual([self.row(i)["next_try"] for i in ids], ["2026-11-16T13:00:00Z", "2026-11-16T18:00:00Z", "2026-11-17T12:00:00Z", "2026-11-17T12:00:00Z"])
        self.assertEqual([self.row(i) for i in other], before)

    def test_a_failure_part_way_leaves_every_row_as_it_was(self):
        for n in range(3):
            self.add(f"s{n}", domain=f"s{n}.example", status="fetching", tries=1, updated="2026-11-16T09:00:00Z")
        before = self.table()
        probe = Failing(self.conn, 10**6)
        crawlstate.requeue_stale(probe, self.plan, NOW)
        statements = probe.calls
        self.conn.execute("UPDATE candidates SET status = 'fetching', next_try = NULL, reason = NULL, updated = '2026-11-16T09:00:00Z'")
        self.assertEqual(self.table(), before)
        for n in range(1, statements + 1):
            with self.subTest(statement=n):
                with self.assertRaises(sqlite3.OperationalError):
                    crawlstate.requeue_stale(Failing(self.conn, n), self.plan, NOW)
                self.assertFalse(self.conn.in_transaction)
                self.assertEqual(self.table(), before)


class Finish(Case):
    def fetching(self, **kw):
        kw.setdefault("tries", 1)
        return self.add("x", status="fetching", **kw)

    def finish(self, ident, status, reason="", book_id=None, now=NOW, **kw):
        return crawlstate.finish(self.conn, self.plan, ident, status, reason, book_id, now, **kw)

    def test_kept_needs_a_book_and_sets_it_and_only_a_fetching_row_is_finished(self):
        ident = self.fetching()
        with self.assertRaises(KbError):
            self.finish(ident, "kept")
        with self.assertRaises(KbError):
            self.finish(ident, "kept", book_id=5)
        self.assertEqual(self.row(ident)["status"], "fetching")
        self.finish(ident, "kept", "a book", "book-1")
        got = self.row(ident)
        self.assertEqual((got["status"], got["book_id"], got["reason"], got["updated"]), ("kept", "book-1", "a book", "2026-11-16T12:00:00Z"))
        for status in ("kept", "rejected", "failed"):
            with self.assertRaises(KbError):
                self.finish(ident, status, "again", "book-2")
        self.assertEqual(self.row(ident)["book_id"], "book-1")

    def test_rejected_is_final_and_may_carry_the_book_of_a_duplicate(self):
        ident = self.fetching()
        self.finish(ident, "rejected", "already held", "book-9")
        got = self.row(ident)
        self.assertEqual((got["status"], got["reason"], got["book_id"], got["next_try"]), ("rejected", "already held", "book-9", None))
        other = self.add("y", domain="b.example", status="fetching", tries=1)
        self.finish(other, "rejected", "not about the topic")
        self.assertIsNone(self.row(other)["book_id"])

    def test_a_put_off_try_is_given_back_and_waits_ten_minutes(self):
        ident = self.add("put", domain="p.example", status="fetching", tries=3)
        self.finish(ident, "failed", "busy", count_try=False)
        got = self.row(ident)
        self.assertEqual((got["status"], got["tries"], got["next_try"], got["reason"]), ("queued", 2, "2026-11-16T12:10:00Z", "busy"))
        longer = self.add("long", domain="l.example", status="fetching", tries=1)
        self.finish(longer, "failed", "unusable", count_try=False, put_off_minutes=24 * 60)
        self.assertEqual((self.row(longer)["tries"], self.row(longer)["next_try"]), (0, "2026-11-17T12:00:00Z"))
        for bad in (0, -1, 2 * 24 * 60, True, "10"):
            with self.subTest(bad), self.assertRaises(KbError):
                self.finish(self.add(f"m{bad}", domain="m.example", status="fetching", tries=1), "failed", "x", count_try=False, put_off_minutes=bad)
        with self.assertRaises(KbError):
            self.finish(self.add("bad", domain="b.example", status="fetching", tries=1), "rejected", "x", count_try=False)
        with self.assertRaises(KbError):
            self.finish(self.add("odd", domain="o.example", status="fetching", tries=1), "failed", "x", count_try="no")

    def test_a_try_given_back_for_a_failed_lookup_waits_as_a_counted_try_would(self):
        # plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment C
        for tries, wait in ((1, "2026-11-16T13:00:00Z"), (2, "2026-11-16T18:00:00Z"), (3, "2026-11-17T12:00:00Z")):
            ident = self.add(f"look{tries}", domain="l.example", status="fetching", tries=tries)
            self.finish(ident, "failed", "the host name gave no address that is fetched", count_try=False, usual_wait=True)
            got = self.row(ident)
            self.assertEqual((got["status"], got["tries"], got["next_try"]), ("queued", tries - 1, wait))
        for kw in ({"usual_wait": True}, {"usual_wait": "yes", "count_try": False}, {"usual_wait": True, "count_try": False, "give_back": "{}"}):
            with self.subTest(kw=kw), self.assertRaises(KbError):
                self.finish(self.add(f"u{len(str(kw))}", domain="u.example", status="fetching", tries=1), "failed", "x", **kw)

    def test_a_put_off_try_gives_back_the_units_of_the_days_fetches_that_its_reserve_took(self):
        self.plan = plan(fetches_per_day=20, per_domain_per_day=5, requests_per_day=5)
        ordinary = self.add("p", domain="p.example", topic="seed")
        for n in range(5):
            moment = NOW + datetime.timedelta(minutes=11 * n)
            row, _why = self.reserve(now=moment)
            self.assertEqual(row["id"], ordinary)
            self.finish(ordinary, "failed", "busy", now=moment, count_try=False, give_back=row["units"])
        self.assertEqual({k: n for k, n in self.counters().items() if n}, {})          # put off five times: the day's count is as it was
        self.assertEqual(self.row(ordinary)["tries"], 0)
        later = NOW + datetime.timedelta(hours=2)
        asked = self.add("q", domain="q.example")
        row, _why = self.reserve(now=later, requested={asked})
        self.finish(asked, "failed", "busy", now=later, count_try=False, give_back=row["units"])
        self.conn.execute("DELETE FROM candidates WHERE id IN (?, ?)", (ordinary, asked))      # so the seed side has no row, and the agent's is taken
        agent = self.add("r", domain="r.example", topic="agent topic")
        row, _why = self.reserve(now=later, outstanding={"agent topic"})
        self.assertEqual(row["id"], agent)
        self.finish(agent, "failed", "busy", now=later, count_try=False, give_back=row["units"])
        self.assertEqual({k: n for k, n in self.counters().items() if n}, {})

    def test_units_given_back_are_only_those_a_reserve_of_the_row_takes(self):
        ident = self.add("p", domain="p.example")
        row, _why = self.reserve()
        day = row["units"][0]
        for bad in ((day, ("fetch:other.example",)), (day, ("cards",)), (day, ("fetch", "fetch")), ("yesterday", ("fetch",)), (day, "fetch"), day, 3):
            with self.subTest(bad), self.assertRaises(KbError):
                self.finish(ident, "failed", "busy", count_try=False, give_back=bad)
        with self.assertRaises(KbError):
            self.finish(ident, "failed", "busy", give_back=row["units"])                # only a put-off gives units back
        self.finish(ident, "failed", "busy", count_try=False, give_back=row["units"])
        self.assertEqual({k: n for k, n in self.counters().items() if n}, {})

    def test_a_failed_try_waits_1_then_6_then_24_hours_and_the_last_try_is_final(self):
        for tries, wait in ((1, "2026-11-16T13:00:00Z"), (2, "2026-11-16T18:00:00Z")):
            ident = self.add(f"t{tries}", domain=f"s{tries}.example", status="fetching", tries=tries)
            self.finish(ident, "failed", "timed out")
            got = self.row(ident)
            self.assertEqual((got["status"], got["next_try"], got["reason"]), ("queued", wait, "timed out"))
        self.plan = plan(retries=5)
        ident = self.add("t3", domain="s3.example", status="fetching", tries=3)
        self.finish(ident, "failed", "timed out")
        self.assertEqual(self.row(ident)["next_try"], "2026-11-17T12:00:00Z")
        ident = self.add("t4", domain="s4.example", status="fetching", tries=4)
        self.finish(ident, "failed", "timed out")
        self.assertEqual(self.row(ident)["next_try"], "2026-11-17T12:00:00Z")
        self.plan = plan(retries=3)
        last = self.add("last", domain="s5.example", status="fetching", tries=3)
        self.finish(last, "failed", "timed out")
        got = self.row(last)
        self.assertEqual((got["status"], got["next_try"]), ("failed", None))
        self.assertIn("failed 3 times", got["reason"])
        self.assertIn("timed out", got["reason"])
        once = self.add("once", domain="s6.example", status="fetching", tries=1)
        self.plan = plan(retries=1)
        self.finish(once, "failed", "no")
        self.assertEqual(self.row(once)["status"], "failed")

    def test_a_failed_fetch_keeps_its_count_and_a_refusal_waits_a_day_and_counts_for_the_site(self):
        self.reserve_one = self.add("a", status="queued")
        row, _ = self.reserve()
        self.finish(row["id"], "failed", "timed out")
        self.assertEqual(self.counters(), {("2026-11-16", "fetch"): 1, ("2026-11-16", "fetch:a.example"): 1})
        other = self.add("b", domain="b.example", status="fetching", tries=1)
        self.finish(other, "failed", "403", refusal=True)
        got = self.row(other)
        self.assertEqual((got["status"], got["next_try"]), ("queued", "2026-11-17T12:00:00Z"))
        self.assertEqual(self.counters()[("2026-11-16", "refusal:b.example")], 1)
        third = self.add("c", domain="b.example", status="fetching", tries=1)
        self.finish(third, "failed", "429", refusal=True)
        self.assertEqual(self.counters()[("2026-11-16", "refusal:b.example")], 2)

    def test_a_refusal_that_is_not_counted_for_the_row_still_waits_a_day_and_counts_nothing_for_its_site(self):
        ident = self.add("b", domain="b.example", status="fetching", tries=1)
        self.finish(ident, "failed", "403", refusal=True, count=False)
        got = self.row(ident)
        self.assertEqual((got["status"], got["next_try"]), ("queued", "2026-11-17T12:00:00Z"))
        self.assertNotIn(("2026-11-16", "refusal:b.example"), self.counters())

    def test_a_refusal_counts_for_the_rows_site_unless_it_is_told_not_to(self):
        ident = self.add("c", domain="c.example", status="fetching", tries=1)
        self.finish(ident, "failed", "403", refusal=True, count=True)
        self.assertEqual(self.counters()[("2026-11-16", "refusal:c.example")], 1)

    def test_count_is_a_flag_and_only_means_something_for_a_refusal(self):
        ident = self.fetching()
        for bad in (None, 0, 1, "no"):
            with self.subTest(bad), self.assertRaises(KbError):
                self.finish(ident, "failed", "403", refusal=True, count=bad)
        self.assertEqual(self.row(ident)["status"], "fetching")

    def test_a_refusal_with_no_tries_left_is_final_and_still_counts(self):
        self.plan = plan(retries=1)
        ident = self.fetching()
        self.finish(ident, "failed", "403", refusal=True)
        self.assertEqual(self.row(ident)["status"], "failed")
        self.assertEqual(self.counters()[("2026-11-16", "refusal:a.example")], 1)

    def test_other_statuses_unknown_rows_and_rows_that_are_not_fetching_are_refused_and_change_nothing(self):
        ident = self.fetching()
        before = self.table()
        for status in ("queued", "fetching", "blocked", "done", "", None, 5, "KEPT"):
            with self.subTest(status=status):
                with self.assertRaises(KbError):
                    self.finish(ident, status, "x", "b")
        for bad in (99999, None, "1", True):
            with self.assertRaises(KbError):
                self.finish(bad, "rejected", "x")
        for status in ("queued", "kept", "rejected", "failed", "blocked"):
            other = self.add(f"o-{status}", domain=f"{status}.example", status=status)
            with self.assertRaises(KbError):
                self.finish(other, "rejected", "x")
        self.assertEqual(self.row(ident)["status"], "fetching")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM counters").fetchone()[0], 0)
        del before

    def test_only_the_run_that_took_the_row_can_finish_it_when_it_says_which_run_it_is(self):
        row_id = self.add("a")
        self.reserve(run="run-a")
        crawlstate.requeue_stale(self.conn, self.plan, NOW + datetime.timedelta(hours=1))                # run A is given up on
        later = NOW + datetime.timedelta(hours=3)
        self.reserve(now=later, run="run-b")                                                              # run B takes it
        with self.assertRaises(KbError):
            crawlstate.finish(self.conn, self.plan, row_id, "kept", "late", "book-1", later, run="run-a")
        self.assertEqual(self.row(row_id)["status"], "fetching")
        crawlstate.finish(self.conn, self.plan, row_id, "kept", "ok", "book-1", later, run="run-b")
        self.assertEqual(self.row(row_id)["status"], "kept")

    def test_a_domain_that_is_not_a_site_is_not_paced_taken_or_counted(self):
        for name, domain in (("empty", ""), ("upper", "Bad.Example"), ("space", "a b"), ("colon", "refusal:x")):
            self.add(name, domain=domain)
        self.assertEqual(self.reserve(), (None, "nothing_queued"))
        self.assertEqual(self.counters(), {})
        odd = self.add("odd", domain="Odd.Example", status="fetching", tries=1)
        self.finish(odd, "failed", "403", refusal=True)
        self.assertEqual(self.counters(), {})

    def test_a_failure_part_way_leaves_the_row_and_the_counter_as_they_were(self):
        ident = self.fetching()
        before = self.table()
        probe = Failing(self.conn, 10**6)
        crawlstate.finish(probe, self.plan, ident, "failed", "403", None, NOW, refusal=True)
        statements = probe.calls
        self.conn.execute("UPDATE candidates SET status = 'fetching', next_try = NULL, reason = NULL, updated = added")
        self.conn.execute("DELETE FROM counters")
        self.assertEqual(self.table(), before)
        for n in range(1, statements + 1):
            with self.subTest(statement=n):
                with self.assertRaises(sqlite3.OperationalError):
                    crawlstate.finish(Failing(self.conn, n), self.plan, ident, "failed", "403", None, NOW, refusal=True)
                self.assertFalse(self.conn.in_transaction)
                self.assertEqual(self.table(), before)

    def test_reasons_and_book_names_are_cleaned_and_cut(self):
        ident = self.fetching()
        self.finish(ident, "rejected", "a\x1b[31m red\r\nline‮ " + "zz " * 200, "bk\x00" + "b" * 200)
        got = self.row(ident)
        self.assertLessEqual(len(got["reason"]), 300)
        self.assertTrue(got["reason"].startswith("a[31m red line zz"))
        self.assertNotIn("\x1b", got["reason"])
        self.assertNotIn("‮", got["reason"])
        self.assertEqual(len(got["book_id"]), 120)
        self.assertFalse(any(ord(c) < 32 for c in got["book_id"]))
        other = self.add("o", domain="b.example", status="fetching", tries=1)
        self.finish(other, "rejected", 12345)
        self.assertEqual(self.row(other)["reason"], "12345")
        third = self.add("p", domain="c.example", status="fetching", tries=1)
        self.finish(third, "rejected", None)
        self.assertIsNone(self.row(third)["reason"])

    def test_a_book_name_that_is_empty_once_cleaned_is_not_a_book(self):
        ident = self.fetching()
        for bad in ("", "  ", "\x00\x07", "‮"):
            with self.assertRaises(KbError):
                self.finish(ident, "kept", "", bad)


class Checks(Case):
    def test_a_time_in_a_zone_with_a_change_of_clock_is_added_to_as_elapsed_time(self):
        import zoneinfo
        ny = zoneinfo.ZoneInfo("America/New_York")
        start = datetime.datetime(2026, 11, 1, 0, 30, tzinfo=ny)                    # 04:30Z, the night the clocks go back
        self.assertEqual(start.astimezone(UTC).strftime("%H:%M"), "04:30")
        ident = self.add("a", status="fetching", tries=2)
        crawlstate.finish(self.conn, self.plan, ident, "failed", "x", None, start)
        self.assertEqual(self.row(ident)["next_try"], "2026-11-01T10:30:00Z")        # 6 hours later, not 11:30Z
        stale = self.add("s", domain="s.example", status="fetching", tries=1, updated="2026-11-01T06:00:00Z")
        early = datetime.datetime(2026, 11, 1, 2, 31, tzinfo=ny)                    # 07:31Z: over 30 minutes after 06:00Z
        self.assertEqual(crawlstate.requeue_stale(self.conn, self.plan, early)["requeued"], 1)
        self.assertEqual(self.row(stale)["status"], "queued")
        fresh = self.add("f", domain="f.example", status="fetching", tries=1, updated="2026-11-01T07:00:00Z")
        self.assertEqual(crawlstate.requeue_stale(self.conn, self.plan, datetime.datetime(2026, 11, 1, 2, 29, tzinfo=ny))["requeued"], 0)      # 07:29Z
        self.assertEqual(self.row(fresh)["status"], "fetching")

    def test_the_stale_limit_is_30_elapsed_minutes_even_across_the_change_of_clock(self):
        import zoneinfo
        ny = zoneinfo.ZoneInfo("America/New_York")
        now = datetime.datetime(2026, 11, 1, 1, 10, tzinfo=ny, fold=1)              # 06:10Z, the second 01:10 of the night
        self.assertEqual(now.astimezone(UTC).strftime("%H:%M"), "06:10")
        over = self.add("over", status="fetching", tries=1, updated="2026-11-01T05:39:00Z")      # 31 minutes before
        under = self.add("under", domain="u.example", status="fetching", tries=1, updated="2026-11-01T05:41:00Z")
        self.assertEqual(crawlstate.requeue_stale(self.conn, self.plan, now)["requeued"], 1)
        self.assertEqual((self.row(over)["status"], self.row(under)["status"]), ("queued", "fetching"))

    def test_a_transaction_the_caller_has_open_is_not_broken_by_an_operation(self):
        self.add("a")
        self.conn.execute("BEGIN")
        with self.assertRaises(sqlite3.OperationalError):
            self.reserve()
        self.assertTrue(self.conn.in_transaction)                                    # the caller's own transaction is still open
        self.conn.execute("ROLLBACK")
        self.assertIsNotNone(self.reserve()[0])

    def test_a_time_without_a_zone_is_refused_by_every_operation_and_changes_nothing(self):
        naive = datetime.datetime(2026, 11, 16, 12)
        ident = self.add("a")
        fetching = self.add("f", domain="f.example", status="fetching", tries=1, updated="2026-11-16T08:00:00Z")
        before = self.table()
        for call in (lambda: crawlstate.block(self.conn, ident, "x", naive), lambda: crawlstate.requeue_stale(self.conn, self.plan, naive),
                     lambda: crawlstate.finish(self.conn, self.plan, fetching, "rejected", "x", None, naive), lambda: crawlstate.reserve_card(self.conn, self.plan, naive),
                     lambda: crawlstate.note_refusal(self.conn, self.plan, naive, "a.example"), lambda: crawlstate.ceilings(self.conn, self.plan, naive)):
            with self.assertRaises(KbError):
                call()
        self.assertEqual(self.table(), before)

    def test_a_plan_that_is_not_a_table_of_whole_numbers_is_refused_by_every_operation(self):
        ident = self.add("f", status="fetching", tries=1)
        for call in (lambda: crawlstate.finish(self.conn, None, ident, "failed", "x", None, NOW), lambda: crawlstate.requeue_stale(self.conn, {}, NOW),
                     lambda: crawlstate.reserve_card(self.conn, dict(self.plan, cards_per_day=True), NOW), lambda: crawlstate.note_refusal(self.conn, [], NOW, "a.example"),
                     lambda: crawlstate.ceilings(self.conn, dict(self.plan, fetches_per_day=0), NOW), lambda: crawlstate.ceilings(self.conn, dict(self.plan, filed_total=True), NOW),
                     lambda: crawlstate.finish(self.conn, dict(self.plan, retries=0), ident, "failed", "x", None, NOW)):
            with self.assertRaises(KbError):
                call()
        self.assertEqual(self.row(ident)["status"], "fetching")

    def test_a_truth_value_is_not_a_candidate_number_and_a_refusal_is_only_a_failed_try(self):
        queued = self.add("q")
        self.assertEqual(queued, 1)
        with self.assertRaises(KbError):
            crawlstate.block(self.conn, True, "x", NOW)
        self.assertEqual(self.row(queued)["status"], "queued")
        fetching = self.add("f", domain="f.example", status="fetching", tries=1)
        for status in ("kept", "rejected"):
            with self.assertRaises(KbError):
                crawlstate.finish(self.conn, self.plan, fetching, status, "x", "book-1", NOW, refusal=True)
        for refusal in ("yes", 1, None):
            with self.assertRaises(KbError):
                crawlstate.finish(self.conn, self.plan, fetching, "failed", "x", None, NOW, refusal=refusal)
        self.assertEqual(self.row(fetching)["status"], "fetching")
        self.assertEqual(self.counters(), {})


class Block(Case):
    def test_only_a_queued_row_is_blocked_with_its_reason(self):
        ident = self.add("a")
        crawlstate.block(self.conn, ident, "list:phishing_domains", NOW)
        got = self.row(ident)
        self.assertEqual((got["status"], got["reason"], got["updated"]), ("blocked", "list:phishing_domains", "2026-11-16T12:00:00Z"))
        for status in ("fetching", "kept", "rejected", "failed", "blocked"):
            other = self.add(f"o-{status}", domain=f"{status}.example", status=status)
            with self.assertRaises(KbError):
                crawlstate.block(self.conn, other, "x", NOW)
            self.assertEqual(self.row(other)["status"], status)
        for bad in (99999, None, "1", True):
            with self.assertRaises(KbError):
                crawlstate.block(self.conn, bad, "x", NOW)

    def test_the_reason_is_cleaned_and_a_blocked_row_is_never_taken(self):
        ident = self.add("a")
        crawlstate.block(self.conn, ident, "a\x1b[0m" + "q " * 400, NOW)
        self.assertLessEqual(len(self.row(ident)["reason"]), 300)
        self.assertNotIn("\x1b", self.row(ident)["reason"])
        self.assertEqual(self.reserve(), (None, "nothing_queued"))


class Counters(Case):
    def test_cards_are_reserved_up_to_the_day_and_a_new_day_starts_again(self):
        self.plan = plan(cards_per_day=2)
        self.assertTrue(crawlstate.reserve_card(self.conn, self.plan, NOW))
        self.assertTrue(crawlstate.reserve_card(self.conn, self.plan, NOW))
        self.assertFalse(crawlstate.reserve_card(self.conn, self.plan, NOW))
        self.assertEqual(self.counters()[("2026-11-16", "card")], 2)
        self.assertTrue(crawlstate.reserve_card(self.conn, self.plan, NOW + datetime.timedelta(days=1)))

    def test_a_card_unit_is_given_back_for_its_day_and_never_below_zero(self):
        # the plan `2026-12-31-stop-the-card-step-between-model-calls-and-take-up-a-stopped-book-where-it-left-off`, Increment B
        self.plan = plan(cards_per_day=2)
        crawlstate.reserve_card(self.conn, self.plan, NOW)
        crawlstate.reserve_card(self.conn, self.plan, NOW)
        crawlstate.release_card(self.conn, self.plan, "2026-11-16")
        self.assertEqual(self.counters()[("2026-11-16", "card")], 1)
        self.assertTrue(crawlstate.reserve_card(self.conn, self.plan, NOW))      # the unit given back can be taken again
        for _ in range(3):
            crawlstate.release_card(self.conn, self.plan, "2026-11-16")
        self.assertEqual(self.counters()[("2026-11-16", "card")], 0)
        crawlstate.release_card(self.conn, self.plan, "2026-11-17")             # a day with no unit: nothing
        self.assertNotIn(("2026-11-17", "card"), self.counters())
        for bad in ("2026-11-16;", None, 20261116):
            with self.subTest(day=bad), self.assertRaises(KbError):
                crawlstate.release_card(self.conn, self.plan, bad)

    def test_a_hop_to_another_site_is_counted_apart_up_to_the_same_cap_and_not_when_it_is_stopped(self):
        self.plan = plan(per_domain_per_day=2, domain_refusals=2)
        self.assertEqual([crawlstate.charge_hop(self.conn, self.plan, NOW, "v.example") for _ in range(3)], ["", "", "the site is at its limit for the day"])
        self.assertEqual(self.counters()[("2026-11-16", "hop:v.example")], 2)
        self.assertNotIn(("2026-11-16", "fetch:v.example"), self.counters())              # the units that `reserve` reads are not touched
        crawlstate.note_refusal(self.conn, self.plan, NOW, "w.example")
        crawlstate.note_refusal(self.conn, self.plan, NOW, "w.example")
        self.assertEqual(crawlstate.charge_hop(self.conn, self.plan, NOW, "w.example"), "the site is stopped for the day")
        self.assertNotIn(("2026-11-16", "hop:w.example"), self.counters())
        self.assertEqual(crawlstate.charge_hop(self.conn, self.plan, NOW + datetime.timedelta(days=1), "v.example"), "")      # a new day
        for bad in ("", "A.example", "a b", None, 3, "x" * 300):
            with self.subTest(bad), self.assertRaises(KbError):
                crawlstate.charge_hop(self.conn, self.plan, NOW, bad)

    def test_hops_to_a_site_leave_all_its_units_to_the_candidates_that_are_queued_for_it(self):
        self.plan = plan(per_domain_per_day=3)
        ids = [self.add(f"c{n}", domain="v.example") for n in range(3)]
        self.assertEqual([crawlstate.charge_hop(self.conn, self.plan, NOW, "v.example") for _ in range(4)], ["", "", "", "the site is at its limit for the day"])
        taken = [self.reserve(run=f"run-{n}")[0] for n in range(3)]
        self.assertEqual([row["id"] for row in taken], ids)                                  # the three real candidates are all taken
        self.assertEqual(self.reserve(run="run-9"), (None, "nothing_queued"))
        self.assertEqual((self.counters()[("2026-11-16", "fetch:v.example")], self.counters()[("2026-11-16", "hop:v.example")]), (3, 3))

    def test_a_hop_to_a_site_whose_real_fetches_are_at_the_cap_is_refused_and_counts_nothing(self):
        self.plan = plan(per_domain_per_day=2)
        for n in range(2):
            self.add(f"c{n}", domain="v.example")
            self.assertIsNotNone(self.reserve(run=f"run-{n}")[0])
        self.assertEqual(crawlstate.charge_hop(self.conn, self.plan, NOW, "v.example"), "the site is at its limit for the day")
        self.assertNotIn(("2026-11-16", "hop:v.example"), self.counters())

    def test_hops_do_not_count_toward_the_fetches_of_the_day(self):
        self.plan = plan(fetches_per_day=1)
        self.add("c", domain="a.example")
        for _ in range(3):
            crawlstate.charge_hop(self.conn, self.plan, NOW, "v.example")
        self.assertIsNotNone(self.reserve()[0])                                               # the one fetch of the day is still there
        self.assertEqual(self.counters()[("2026-11-16", "fetch")], 1)                        # only the candidate's own fetch is in the day's count

    def test_the_hop_counters_of_two_sites_are_independent_and_a_new_day_starts_afresh(self):
        self.plan = plan(per_domain_per_day=1)
        self.assertEqual((crawlstate.charge_hop(self.conn, self.plan, NOW, "v.example"), crawlstate.charge_hop(self.conn, self.plan, NOW, "w.example")), ("", ""))
        self.assertEqual(crawlstate.charge_hop(self.conn, self.plan, NOW, "v.example"), "the site is at its limit for the day")
        self.assertEqual(crawlstate.charge_hop(self.conn, self.plan, NOW + datetime.timedelta(days=1), "v.example"), "")

    def test_a_failure_part_way_through_a_hop_charge_counts_nothing(self):
        before = self.table()
        probe = Failing(self.conn, 10**6)
        crawlstate.charge_hop(probe, self.plan, NOW, "v.example")
        statements = probe.calls
        self.conn.execute("DELETE FROM counters")
        for n in range(1, statements + 1):
            with self.subTest(statement=n):
                with self.assertRaises(sqlite3.OperationalError):
                    crawlstate.charge_hop(Failing(self.conn, n), self.plan, NOW, "v.example")
                self.assertFalse(self.conn.in_transaction)
                self.assertEqual(self.table(), before)

    def test_a_card_failure_part_way_loses_nothing_and_counts_nothing(self):
        before = self.table()
        probe = Failing(self.conn, 10**6)
        crawlstate.reserve_card(probe, self.plan, NOW)
        statements = probe.calls
        self.conn.execute("DELETE FROM counters")
        for n in range(1, statements + 1):
            with self.subTest(statement=n):
                with self.assertRaises(sqlite3.OperationalError):
                    crawlstate.reserve_card(Failing(self.conn, n), self.plan, NOW)
                self.assertFalse(self.conn.in_transaction)
                self.assertEqual(self.table(), before)

    def test_threads_reserving_cards_never_pass_the_ceiling(self):
        self.plan = plan(cards_per_day=7)
        got, errors = [], []
        barrier = threading.Barrier(4)

        def work():
            conn = crawlqueue.connect(self.folder)
            try:
                barrier.wait()
                for _ in range(5):
                    got.append(crawlstate.reserve_card(conn, self.plan, NOW))
            except BaseException as e:           # noqa: BLE001
                errors.append(e)
            finally:
                conn.close()

        threads = [threading.Thread(target=work) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=120)
        self.assertEqual(errors, [])
        self.assertEqual(got.count(True), 7)
        self.assertEqual(self.counters()[("2026-11-16", "card")], 7)

    def test_threads_charging_hops_never_pass_a_sites_cap(self):
        self.plan = plan(per_domain_per_day=7)
        got, errors = [], []
        barrier = threading.Barrier(4)

        def work():
            conn = crawlqueue.connect(self.folder)
            try:
                barrier.wait()
                for _ in range(5):
                    got.append(crawlstate.charge_hop(conn, self.plan, NOW, "v.example"))
            except BaseException as e:           # noqa: BLE001
                errors.append(e)
            finally:
                conn.close()

        threads = [threading.Thread(target=work) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=120)
        self.assertEqual(errors, [])
        self.assertEqual(got.count(""), 7)
        self.assertEqual(self.counters()[("2026-11-16", "hop:v.example")], 7)

    def test_a_refusal_is_counted_for_its_site_in_the_plans_day(self):
        self.plan = plan(timezone="Asia/Tokyo")
        crawlstate.note_refusal(self.conn, self.plan, NOW, "bad.example")
        crawlstate.note_refusal(self.conn, self.plan, NOW, "bad.example")
        crawlstate.note_refusal(self.conn, self.plan, datetime.datetime(2026, 11, 16, 15, 30, tzinfo=UTC), "bad.example")
        self.assertEqual(self.counters(), {("2026-11-16", "refusal:bad.example"): 2, ("2026-11-17", "refusal:bad.example"): 1})
        for site in ("", None, 5, "a b", "x/y", "A\x00", "x" * 254, "refusal:x"):
            with self.assertRaises(KbError):
                crawlstate.note_refusal(self.conn, self.plan, NOW, site)

    def test_the_ceilings_are_read_without_changing_anything(self):
        self.plan = plan(fetches_per_day=5, cards_per_day=4, filed_total=9)
        self.add("a")
        self.add("b", domain="b.example")
        self.reserve()
        self.reserve()
        crawlstate.reserve_card(self.conn, self.plan, NOW)
        before = self.table()
        got = crawlstate.ceilings(self.conn, self.plan, NOW, filed=3)
        self.assertEqual(got, {"day": "2026-11-16", "fetch": (2, 5), "card": (1, 4), "filed": (3, 9)})
        self.assertEqual(crawlstate.ceilings(self.conn, self.plan, NOW)["filed"], (None, 9))
        self.assertEqual(crawlstate.ceilings(self.conn, self.plan, NOW + datetime.timedelta(days=1))["fetch"], (0, 5))
        self.assertNotEqual(self.plan["filed_total"], self.plan["fetches_per_day"])
        self.assertEqual(self.table(), before)
        self.assertFalse(self.conn.in_transaction)

    def test_the_books_filed_are_those_with_a_crawl_found_event_counted_once(self):
        events = {
            "b1": [{"event": "created", "at": "x"}, {"event": "crawl_found", "at": "x"}],
            "b2": [{"event": "created", "at": "x"}],
            "b3": [{"event": "crawl_found", "at": "x"}, {"event": "crawl_found", "at": "y"}],
            "b4": [],
            "b5": [{"event": "crawl_found", "at": "x"}, {"event": "weeded", "at": "y"}],
            "b6": [{"event": "crawl_found", "at": "x"}] * 3,
            "b7": [{"event": "weeded", "at": "x"}],
            "b8": [{"event": "weeded", "at": "x"}, {"event": "weeded", "at": "y"}],
            "b9": [{"event": "weeded", "at": "x"}],
        }
        self.assertEqual(crawlstate.filed_total(events), 4)
        self.assertEqual(crawlstate.filed_total({}), 0)
        for bad in (None, [], "x", {"b": "event"}, {"b": [5]}, {"b": [{"at": "x"}]}, {"b": [{"event": 5}]}, {5: []}):
            with self.assertRaises(KbError):
                crawlstate.filed_total(bad)


class Wiring(Case):
    def test_no_function_deletes_a_row_and_none_adds_one_or_drops_a_table(self):
        with open(os.path.join(ENGINE_DIR, "kb", "crawlstate.py"), encoding="utf-8") as f:
            source = f.read()
        for word in ("DELETE", "DROP", "INSERT INTO candidates", "REPLACE INTO", "INSERT OR REPLACE", "TRUNCATE", "ALTER"):
            self.assertNotIn(word, source, word)
        for word in ("socket", "urllib", "subprocess", "os.environ", "getenv", "webclient"):
            self.assertNotIn(word, source, word)

    def test_all_the_operations_together_never_remove_a_row(self):
        ids = [self.add(f"r{i}", domain=f"s{i}.example") for i in range(6)]
        crawlstate.block(self.conn, ids[0], "x", NOW)
        a, _ = self.reserve()
        b, _ = self.reserve()
        crawlstate.finish(self.conn, self.plan, a["id"], "kept", "ok", "book-1", NOW)
        crawlstate.finish(self.conn, self.plan, b["id"], "failed", "403", None, NOW, refusal=True)
        crawlstate.requeue_stale(self.conn, self.plan, NOW + datetime.timedelta(days=3))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0], 6)
        self.assertEqual(sorted(r[0] for r in self.conn.execute("SELECT id FROM candidates")), sorted(ids))

    def test_the_queue_module_itself_still_has_no_update_in_it(self):
        with open(os.path.join(ENGINE_DIR, "kb", "crawlqueue.py"), encoding="utf-8") as f:
            source = f.read()
        self.assertNotIn("UPDATE", source)
        self.assertNotIn("DELETE", source)

    def test_counts_of_the_queue_follow_the_transitions(self):
        for i in range(3):
            self.add(f"r{i}", domain=f"s{i}.example")
        a, _ = self.reserve()
        self.assertEqual(crawlqueue.counts(self.conn)["fetching"], 1)
        crawlstate.finish(self.conn, self.plan, a["id"], "rejected", "no", None, NOW)
        got = crawlqueue.counts(self.conn)
        self.assertEqual((got["queued"], got["fetching"], got["rejected"]), (2, 0, 1))



class AgentRowsFirst(Case):
    """Rows of outstanding agent topics are taken first, and the seed rows keep `seed_share` of the plan's day of fetches (plan
    `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment D)."""

    AGENT = frozenset({"Card games"})

    def seed(self, name, domain="s.example", **kw):
        return self.add(name, domain=domain, weight=kw.pop("weight", 10), topic=kw.pop("topic", "Control theory"), **kw)

    def agent(self, name, domain="g.example", **kw):
        return self.add(name, domain=domain, weight=5, topic="Card games", **kw)

    def taken(self, n, **kw):
        out = []
        for i in range(n):
            row, why = self.reserve(run=f"run-{i}", outstanding=kw.get("outstanding", self.AGENT))
            if row is None:
                break
            out.append(row["topic"])
        return out

    def plant(self, fetch, seed, day="2026-11-16"):
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES (?, 'fetch', ?)", (day, fetch))
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES (?, 'fetch_agent', ?)", (day, fetch - seed))

    def test_an_outstanding_agent_topics_row_is_taken_before_an_older_seed_row(self):
        self.plant(fetch=1, seed=1)                               # the seed has had its share of the day
        self.seed("s", added="2026-11-01T00:00:00Z")
        self.agent("a")
        self.assertEqual(self.taken(1), ["Card games"])

    def test_without_outstanding_topics_the_order_is_as_built(self):
        self.seed("s", added="2026-11-01T00:00:00Z")
        self.agent("a")
        self.assertEqual(self.taken(1, outstanding=frozenset()), ["Control theory"])

    def test_the_seed_keeps_its_share_of_the_days_fetches(self):
        for i in range(25):
            self.seed(f"s{i}")
            self.agent(f"a{i}")
        got = self.taken(23)
        for n in range(1, 24):                                     # wherever the day ends, the seed has at least its share
            self.assertGreaterEqual(got[:n].count("Control theory"), 0.2 * n - 1e-9, (n, got[:n]))
        self.assertEqual(got[:20].count("Control theory"), 4)     # and no more: a fifth of twenty
        self.assertEqual(got[0], "Control theory")                 # the day's first fetch is the seed's
        self.assertEqual(self.counters()[("2026-11-16", "fetch_agent")], 23 - got.count("Control theory"))

    def test_the_seed_takes_its_turn_when_the_day_owes_it(self):
        self.plant(fetch=10, seed=1)
        self.seed("s")
        self.agent("a")
        self.assertEqual(self.taken(1), ["Control theory"])

    def test_the_share_is_counted_by_the_plans_day(self):
        self.plant(fetch=1, seed=1)
        self.plant(fetch=10, seed=0, day="2026-11-15")            # the day before owed the seed much: it does not count
        self.seed("s")
        self.agent("a")
        self.assertEqual(self.taken(1), ["Card games"])

    def test_wandered_rows_and_rows_of_finished_agent_topics_are_seed_rows(self):
        self.plant(fetch=4, seed=0)                                               # 0 of 4: the seed is owed two
        self.add("w", domain="w.example", weight=0)
        self.add("old", domain="o.example", weight=5, topic="Belief states")      # an agent topic no longer outstanding
        self.agent("a")
        self.agent("b", domain="h.example")
        got = [self.reserve(run=f"run-{i}", outstanding=self.AGENT)[0]["identity_key"] for i in range(3)]
        self.assertEqual(got, ["old", "w", "a"])                                  # both on the seed side, then the agent
        self.assertEqual(self.counters()[("2026-11-16", "fetch_agent")], 5)

    def test_with_no_seed_row_to_take_the_agent_row_is_taken_and_without_an_agent_row_the_seed(self):
        self.plant(fetch=10, seed=0)
        self.agent("a")
        self.assertEqual(self.taken(1), ["Card games"])
        self.seed("s")
        self.assertEqual(self.taken(1), ["Control theory"])

    def test_an_agent_row_at_a_capped_site_is_passed_over_and_stays_queued(self):
        self.plan = plan(per_domain_per_day=1)
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-16', 'fetch:g.example', 1)")
        ident = self.agent("a")
        self.seed("s")
        self.assertEqual(self.taken(1), ["Control theory"])
        self.assertEqual(self.row(ident)["status"], "queued")

    def test_the_agent_rows_share_their_turns_by_weight_and_fetches(self):
        self.add("x1", domain="x.example", weight=5, topic="Card games", tries=1, status="kept")
        self.add("x2", domain="x.example", weight=5, topic="Card games")
        self.add("y1", domain="y.example", weight=5, topic="Opponent modelling", added="2026-11-16T11:00:00Z")
        row, _ = self.reserve(outstanding=frozenset({"Card games", "Opponent modelling"}))
        self.assertEqual(row["topic"], "Opponent modelling")      # the topic fetched least for its weight

    def test_a_bad_list_of_outstanding_topics_is_refused(self):
        self.agent("a")
        for bad in ("Card games", [3], {"x": 1}):
            with self.subTest(bad=bad), self.assertRaises(KbError):
                self.reserve(outstanding=bad)
        self.assertEqual(self.counters(), {})


class FailKept(Case):
    """A kept row whose book was a bot check ends `failed` with a fixed reason, and the site that answered with the wall is charged one refusal, in one transaction
    (plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment B)."""

    def kept(self, name="a", domain="doi.org", book="BOOK"):
        ident = self.add(name, domain=domain, status="kept", tries=1)
        self.conn.execute("UPDATE candidates SET book_id = ? WHERE id = ?", (book, ident))
        return ident

    def test_the_row_ends_failed_with_the_reason_keeps_its_book_and_charges_the_site_one_refusal(self):
        ident = self.kept()
        crawlstate.fail_kept(self.conn, self.plan, ident, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"], row["book_id"], row["next_try"], row["tries"], row["updated"]), ("failed", crawlstate.BOT_CHECK_ROW, "BOOK", None, 1, stamp(NOW)))
        self.assertEqual(self.counters(), {("2026-11-16", "refusal:hal.science"): 1})
        self.assertEqual(crawlstate.BOT_CHECK_ROW, "the site asked for a bot check")

    def test_the_site_is_the_one_given_and_not_the_domain_of_the_row(self):
        ident = self.kept(domain="doi.org")
        crawlstate.fail_kept(self.conn, self.plan, ident, crawlstate.BOT_CHECK_ROW, "ojs.aaai.org", NOW)
        self.assertEqual(list(self.counters()), [("2026-11-16", "refusal:ojs.aaai.org")])

    def test_no_site_and_a_value_that_is_not_a_site_name_charge_nothing_and_still_end_the_row(self):
        for site in (None, "", "Not A Site", "x" * 300, 5, ["a.example"]):
            with self.subTest(site=site):
                ident = self.kept(name=f"n{abs(hash(repr(site)))}")
                crawlstate.fail_kept(self.conn, self.plan, ident, crawlstate.BOT_CHECK_ROW, site, NOW)
                self.assertEqual(self.row(ident)["status"], "failed")
        self.assertEqual(self.counters(), {})

    def test_only_a_kept_row_changes_and_nothing_is_written_for_another(self):
        for status in ("queued", "fetching", "rejected", "failed", "blocked"):
            with self.subTest(status=status):
                ident = self.add(f"s-{status}", status=status)
                before = self.table()
                with self.assertRaises(KbError):
                    crawlstate.fail_kept(self.conn, self.plan, ident, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)
                self.assertEqual(self.table(), before)
        with self.assertRaises(KbError):
            crawlstate.fail_kept(self.conn, self.plan, 999999, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)

    def test_the_row_and_the_count_are_one_transaction(self):
        ident = self.kept()
        before = self.table()
        with self.assertRaises(sqlite3.OperationalError):
            crawlstate.fail_kept(Failing(self.conn, 3), self.plan, ident, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)      # 1 BEGIN, 2 the row, 3 the count
        self.assertEqual(self.table(), before)
        self.assertEqual(self.row(ident)["status"], "kept")
        crawlstate.fail_kept(self.conn, self.plan, ident, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)
        self.assertEqual((self.row(ident)["status"], self.counters()), ("failed", {("2026-11-16", "refusal:hal.science"): 1}))

    def test_it_can_run_inside_no_other_transaction_and_leaves_none_open(self):
        ident = self.kept()
        crawlstate.fail_kept(self.conn, self.plan, ident, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)
        self.assertFalse(self.conn.in_transaction)

    def test_the_day_is_the_plans_day(self):
        ident = self.kept()
        crawlstate.fail_kept(self.conn, plan(timezone="Pacific/Auckland"), ident, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)      # 12:00 UTC on the 16th is the 17th there
        self.assertEqual(list(self.counters()), [("2026-11-17", "refusal:hal.science")])

    def test_walls_count_toward_the_refusals_that_stop_a_site_for_the_day(self):
        self.add("next", domain="hal.science")
        for n in range(2):
            crawlstate.fail_kept(self.conn, self.plan, self.kept(name=f"w{n}"), crawlstate.BOT_CHECK_ROW, "hal.science", NOW)
        self.assertEqual(self.counters(), {("2026-11-16", "refusal:hal.science"): 2})
        self.assertIsNotNone(self.reserve(run="run-a")[0])          # two walls: the site is still taken (`domain_refusals` is 3)
        self.conn.execute("UPDATE candidates SET status = 'queued' WHERE identity_key = 'next'")
        crawlstate.fail_kept(self.conn, self.plan, self.kept(name="w3"), crawlstate.BOT_CHECK_ROW, "hal.science", NOW)
        self.assertEqual(self.reserve(run="run-b")[0], None)        # three: the site is stopped for the day

    def test_a_plan_with_no_number_for_the_day_is_refused_before_anything_is_written(self):
        ident = self.kept()
        bad = plan()
        del bad["timezone"]
        before = self.table()
        with self.assertRaises((KbError, KeyError)):
            crawlstate.fail_kept(self.conn, bad, ident, crawlstate.BOT_CHECK_ROW, "hal.science", NOW)
        self.assertEqual(self.table(), before)


class ReopenRejected(Case):
    """A rejected row whose book was a bot check becomes the refusal of `fail_kept` (plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment D)."""

    def rejected(self, name="a", domain="doi.org", book="BOOK"):
        ident = self.add(name, domain=domain, status="rejected", tries=1)
        self.conn.execute("UPDATE candidates SET book_id = ?, reason = 'the best shelf is x at 0.420, under the threshold 0.45' WHERE id = ?", (book, ident))
        return ident

    def test_the_row_ends_failed_with_the_reason_and_changes_nothing_else_and_charges_no_refusal(self):
        ident = self.rejected()
        before = self.row(ident)
        crawlstate.reopen_rejected(self.conn, ident, crawlstate.BOT_CHECK_ROW, NOW)
        after = self.row(ident)
        self.assertEqual((after["status"], after["reason"], after["updated"]), ("failed", crawlstate.BOT_CHECK_ROW, stamp(NOW)))
        self.assertEqual({k: v for k, v in after.items() if k not in ("status", "reason", "updated")}, {k: v for k, v in before.items() if k not in ("status", "reason", "updated")})
        self.assertEqual(self.counters(), {})
        self.assertFalse(self.conn.in_transaction)

    def test_a_row_in_any_other_status_is_refused_and_nothing_is_written(self):
        for status in ("queued", "fetching", "kept", "failed", "blocked"):
            with self.subTest(status=status):
                ident = self.add(f"s-{status}", status=status)
                before = self.table()
                with self.assertRaises(KbError):
                    crawlstate.reopen_rejected(self.conn, ident, crawlstate.BOT_CHECK_ROW, NOW)
                self.assertEqual(self.table(), before)
        with self.assertRaises(KbError):
            crawlstate.reopen_rejected(self.conn, 999999, crawlstate.BOT_CHECK_ROW, NOW)

    def test_a_failure_in_the_middle_leaves_the_row_rejected(self):
        ident = self.rejected()
        before = self.table()
        with self.assertRaises(sqlite3.OperationalError):
            crawlstate.reopen_rejected(Failing(self.conn, 2), ident, crawlstate.BOT_CHECK_ROW, NOW)
        self.assertEqual(self.table(), before)

    def test_a_second_call_is_refused_because_the_row_is_no_longer_rejected(self):
        ident = self.rejected()
        crawlstate.reopen_rejected(self.conn, ident, crawlstate.BOT_CHECK_ROW, NOW)
        with self.assertRaises(KbError):
            crawlstate.reopen_rejected(self.conn, ident, crawlstate.BOT_CHECK_ROW, NOW)


class Titles(Case):
    """The titles a refill pass found for papers filed with none (plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`, Increment A)."""

    def kept(self, name, title=None):
        ident = self.add(name, status="kept")
        if title is not None:
            self.conn.execute("UPDATE candidates SET title = ? WHERE id = ?", (title, ident))
        return ident

    def test_a_work_not_asked_about_is_not_looked_up(self):
        self.assertFalse(crawlstate.title_looked_up(self.conn, "W1"))

    def test_record_titles_writes_each_title_and_marks_each_work_for_good(self):
        a, b, c = self.kept("a"), self.kept("b"), self.kept("c")
        crawlstate.record_titles(self.conn, {"W1": ("A title", [a, b]), "W2": (None, [c])})
        self.assertEqual((self.row(a)["title"], self.row(b)["title"], self.row(c)["title"]), ("A title", "A title", None))
        self.assertEqual(self.counters(), {("permanent", "title:W1"): 1, ("permanent", "title:W2"): 1})
        self.assertTrue(crawlstate.title_looked_up(self.conn, "W1"))
        self.assertTrue(crawlstate.title_looked_up(self.conn, "W2"))

    def test_a_row_that_has_a_title_or_is_not_kept_keeps_what_it_has(self):
        titled = self.kept("t", title="Its own")
        queued = self.add("q")
        crawlstate.record_titles(self.conn, {"W1": ("New", [titled, queued])})
        self.assertEqual(self.row(titled)["title"], "Its own")
        self.assertIsNone(self.row(queued)["title"])
        self.assertTrue(crawlstate.title_looked_up(self.conn, "W1"))

    def test_only_the_title_of_a_row_changes(self):
        a = self.kept("a")
        before = self.row(a)
        crawlstate.record_titles(self.conn, {"W1": ("A title", [a])})
        after = self.row(a)
        self.assertEqual({k: v for k, v in after.items() if k != "title"}, {k: v for k, v in before.items() if k != "title"})

    def test_a_failure_part_way_leaves_no_title_and_no_mark(self):
        a, b = self.kept("a"), self.kept("b")
        before = self.table()
        for fail_at in range(2, 7):
            with self.subTest(fail_at=fail_at):
                with self.assertRaises(sqlite3.OperationalError):
                    crawlstate.record_titles(Failing(self.conn, fail_at), {"W1": ("A", [a]), "W2": ("B", [b])})
                self.assertEqual(self.table(), before)

    def test_the_works_due_are_the_marked_ones_not_settled_oldest_mark_first_and_bounded(self):
        crawlstate.record_titles(self.conn, {"W3": (None, [])})
        crawlstate.record_titles(self.conn, {"W1": (None, [])})
        crawlstate.record_titles(self.conn, {"W2": (None, [])})
        crawlstate.note_source_off(self.conn, "2026-11-16", "title:W9")      # a key of another day is no mark
        self.assertEqual(crawlstate.titles_due(self.conn, 10), ["W3", "W1", "W2"])
        self.assertEqual(crawlstate.titles_due(self.conn, 2), ["W3", "W1"])
        crawlstate.settle_title(self.conn, "W1")
        self.assertEqual(crawlstate.titles_due(self.conn, 10), ["W3", "W2"])

    def test_a_try_is_counted_for_good_and_the_count_given(self):
        self.assertEqual(crawlstate.title_try(self.conn, "W1"), 1)
        self.assertEqual(crawlstate.title_try(self.conn, "W1"), 2)
        self.assertEqual(self.counters()[("permanent", "title_tries:W1")], 2)

    def test_a_bad_work_or_bound_is_refused(self):
        for call in (lambda: crawlstate.settle_title(self.conn, "X1"), lambda: crawlstate.title_try(self.conn, "W1;"),
                     lambda: crawlstate.titles_due(self.conn, 0), lambda: crawlstate.titles_due(self.conn, True)):
            with self.assertRaises(KbError):
                call()

    def test_a_bad_argument_is_refused_and_changes_nothing(self):
        a = self.kept("a")
        before = self.table()
        for bad in ({"X1": ("A", [a])}, {"W1": (3, [a])}, {"W1": ("A", ["1"])}, {"W1": ("A", a)}, [("W1", ("A", [a]))]):
            with self.subTest(bad=bad):
                with self.assertRaises(KbError):
                    crawlstate.record_titles(self.conn, bad)
                self.assertEqual(self.table(), before)


if __name__ == "__main__":
    unittest.main()
