"""The store of crawl topics added by agents (`kb/agenttopics.py`; `docs/specs/crawl-topics.md`, plan
`2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, increment B; plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`,
increment B). Every store here is made in a temporary folder."""

import datetime
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

from kb import KbError, agenttopics

DAY = 86400
T0 = datetime.datetime(2026, 12, 5, 12, 0, 0, tzinfo=datetime.timezone.utc)
# A small bound: at the start rate of 1 a day and a horizon of 3 days, 3 topics may be outstanding, and the backstop is 3 too.
BOUND = {"expiry_days": 30, "backlog_days": 3, "start_rate": 1, "rate_window_days": 14, "max_outstanding": 3, "max_per_project": 3,
         "max_live": 6}
WIDE = dict(BOUND, start_rate=100, max_outstanding=100, max_per_project=100, max_live=100)
SEED = ["Control theory", "Signal processing"]
ENGINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def at(seconds):
    return T0 + datetime.timedelta(seconds=seconds)


class StoreCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, "crawl"))

    def add(self, topic, now=T0, bound=BOUND, project="cribbage", reason="a gap the project met"):
        return agenttopics.add(self.root, topic=topic, reason=reason, project=project, seed=SEED, bound=bound, now=now)

    def live(self, now=T0):
        return [t["topic"] for t in agenttopics.listing(self.root, now=now) if t["status"] == "live"]


class TopicText(StoreCase):
    def refused(self, topic, words):
        with self.assertRaises(KbError) as caught:
            self.add(topic)
        self.assertIn(words, str(caught.exception))
        self.assertEqual(self.live(), [])

    def test_a_plain_topic_is_stored_cleaned(self):
        self.add("  Opponent   modelling in card games ")
        self.assertEqual(self.live(), ["Opponent modelling in card games"])

    def test_too_long(self):
        self.refused("x" * 301, "at most 300")

    def test_empty(self):
        self.refused("   ", "empty")

    def test_an_address(self):
        for text in ("see https://example.org/x for it", "www.example.org topics", "papers on arxiv.org about games"):
            with self.subTest(text=text):
                self.refused(text, "address")

    def test_a_path(self):
        for text in ("notes in /Users/me/project", "~/projects/cribbage notes", "a file like docs/specs/crawl.md", "C:\\Users\\me"):
            with self.subTest(text=text):
                self.refused(text, "path")

    def test_an_email(self):
        self.refused("ask someone@example.com about it", "e-mail")

    def test_a_line_break_or_control_character(self):
        for text in ("two\nlines", "two\rlines", "a\u2028b", "tab\tinside", "bell\x07"):
            with self.subTest(text=repr(text)):
                self.refused(text, "line break or control")

    def test_ordinary_slashes_and_dots_pass(self):
        wide = WIDE
        texts = ("TCP/IP stacks", "A/B testing of user interfaces", "C# and F# type systems", "Bayes nets, e.g. in diagnosis")
        for text in texts:
            with self.subTest(text=text):
                self.add(text, bound=wide)
        self.assertEqual(sorted(self.live()), sorted(texts))

    def test_repeat_of_a_seed_topic_without_case_or_spacing(self):
        self.refused("control   THEORY", "already a topic")
        self.refused("ControlTheory", "already a topic")

    def test_repeat_of_a_live_agent_topic(self):
        self.add("Opponent modelling")
        with self.assertRaises(KbError) as caught:
            self.add("opponent  Modelling", now=at(60))
        self.assertIn("already a topic", str(caught.exception))

    def test_repeat_of_a_topic_the_owner_removed(self):
        self.add("Opponent modelling")
        agenttopics.remove(self.root, topic="Opponent modelling", now=at(60))
        with self.assertRaises(KbError) as caught:
            self.add("Opponent modelling", now=at(40 * DAY))
        self.assertIn("removed", str(caught.exception))


class ReasonAndProject(StoreCase):
    def test_refusals(self):
        cases = [({"project": ""}, "project"), ({"project": "p" * 81}, "project"), ({"project": "a\nb"}, "project"),
                 ({"reason": ""}, "reason"), ({"reason": "r" * 501}, "reason"), ({"reason": "a\x1b[31mred"}, "reason"),
                 ({"reason": "line\nbreak"}, "reason")]
        for fields, words in cases:
            with self.subTest(fields=fields):
                with self.assertRaises(KbError) as caught:
                    self.add("Opponent modelling", **fields)
                self.assertIn(words, str(caught.exception))
        self.assertEqual(self.live(), [])


class Backlog(StoreCase):
    """The bound of 2026-12-05: a backlog of `backlog_days`, from the rate at which topics finish, and a backstop (plan
    `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment B)."""

    def refused(self, topic, *words, now=T0, bound=BOUND, project="cribbage"):
        before = agenttopics.listing(self.root, now=now)
        with self.assertRaises(KbError) as caught:
            self.add(topic, now=now, bound=bound, project=project)
        for w in words:
            self.assertIn(w, str(caught.exception))
        self.assertEqual(agenttopics.listing(self.root, now=now), before)     # nothing is stored
        return str(caught.exception)

    def test_an_add_past_the_backlog_is_refused_with_the_backlog_in_days(self):
        bound = dict(BOUND, max_outstanding=10, max_per_project=10, max_live=10)
        for n in range(3):
            self.add(f"Topic number {n}", now=at(n), bound=bound)          # 3 outstanding at the start rate of 1 a day: 3 days
        self.refused("One too many", "4.0 days", "3 days", now=at(60), bound=bound)

    def test_the_backstop_in_all(self):
        bound = dict(BOUND, start_rate=100, max_outstanding=2, max_live=6)
        self.add("First", bound=bound)
        self.add("Second", bound=bound, project="other")
        self.refused("Third", "at most 2 outstanding", "days", now=at(60), bound=bound, project="third")

    def test_the_backstop_of_one_project(self):
        bound = dict(BOUND, start_rate=100, max_outstanding=10, max_per_project=2, max_live=10)
        self.add("First", bound=bound)
        self.add("Second", bound=bound, project="CRIBBAGE ")                # the same project without case or spacing
        self.refused("Third", "at most 2 outstanding", "one project", "days", now=at(60), bound=bound)
        self.add("Third", now=at(120), bound=bound, project="boardgames")

    def plant_finishes(self, times):
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.executemany("INSERT INTO finishes (topic_id, state, at) VALUES (1, 'loaded', ?)", [(int(x.timestamp()),) for x in times])
        conn.commit()
        conn.close()

    def test_the_rate_is_the_finished_topics_per_day_of_the_whole_window(self):
        bound = dict(BOUND, max_outstanding=30, max_per_project=30, max_live=30)
        self.add("Finished long ago", now=at(-20 * DAY), bound=bound)
        agenttopics.finish(self.root, topic="Finished long ago", state="loaded", now=at(-20 * DAY + 60))
        self.plant_finishes([at(-n * 3600) for n in range(1, 29)])          # 28 in the window of 14 days: 2 a day, 6 topics in 3 days
        for n in range(6):
            self.add(f"Topic number {n}", now=at(60), bound=bound)
        self.refused("One too many", "3.5 days", now=at(60), bound=bound)

    def test_a_short_history_is_counted_over_the_whole_window(self):
        bound = dict(BOUND, max_outstanding=30, max_per_project=30, max_live=30)
        self.add("Finished first", now=at(-2 * DAY), bound=bound)
        agenttopics.finish(self.root, topic="Finished first", state="loaded", now=at(-DAY))
        self.plant_finishes([at(-DAY + n * 60) for n in range(1, 21)])     # 21 finishes, all within a day: 21 / 14 = 1.5 a day
        for n in range(4):
            self.add(f"Topic number {n}", bound=bound)
        self.refused("One too many", "3.3 days", bound=bound)

    def test_finishes_before_the_window_do_not_count(self):
        bound = dict(BOUND, max_outstanding=30, max_per_project=30, max_live=30)
        self.add("Finished long ago", now=at(-40 * DAY), bound=bound)
        agenttopics.finish(self.root, topic="Finished long ago", state="loaded", now=at(-40 * DAY + 60))
        self.plant_finishes([at(-15 * DAY - n * 60) for n in range(100)])  # all before the window: the start rate, 1 a day
        for name in ("A", "B", "C"):
            self.add(name, bound=bound)
        self.refused("D", "4.0 days", bound=bound)

    def test_the_start_rate_holds_until_topics_have_finished_over_a_day(self):
        bound = dict(BOUND, max_outstanding=30, max_per_project=30, max_live=30)
        for name in ("A", "B", "C"):
            self.add(name, bound=bound)
            agenttopics.finish(self.root, topic=name, state="unserved", now=at(60))
        soon = at(3600)                                                       # 3 finished within an hour: the start rate, 1 a day
        for name in ("D", "E", "F"):
            self.add(name, now=soon, bound=bound)
        self.refused("G", "4.0 days", now=soon, bound=bound)

    def test_the_start_rate_is_a_floor_after_a_quiet_stretch(self):
        bound = dict(BOUND, max_outstanding=30, max_per_project=30, max_live=30)
        self.add("A", bound=bound)
        agenttopics.finish(self.root, topic="A", state="loaded", now=at(DAY))
        quiet = at(13 * DAY)                                                  # 1 finished in 12 days, under the start rate of 1 a day
        for name in ("B", "C", "D"):
            self.add(name, now=quiet, bound=bound)
        self.refused("E", "4.0 days", now=quiet, bound=bound)

    def test_the_rate_is_capped_at_the_backstop_over_the_horizon(self):
        import sqlite3
        bound = dict(BOUND, max_outstanding=6, max_per_project=6, max_live=6)
        self.add("Planted", bound=bound)
        agenttopics.finish(self.root, topic="Planted", state="loaded", now=at(60))
        conn = sqlite3.connect(agenttopics.path_of(self.root))                 # finish times written by other means
        conn.executemany("INSERT INTO finishes (topic_id, state, at) VALUES (1, 'loaded', ?)", [(int(T0.timestamp()) - n * 600,) for n in range(1, 400)])
        conn.commit()
        conn.close()
        for n in range(6):
            self.add(f"Topic number {n}", now=at(DAY), bound=bound)
        message = self.refused("One too many", "3.5 days", now=at(DAY), bound=bound)   # 7 over the capped rate of 6 / 3 = 2 a day
        self.assertIn("at most 6 outstanding", message)

    def test_a_removed_or_expired_topic_is_not_outstanding(self):
        for n in range(3):
            self.add(f"Topic number {n}")
        agenttopics.remove(self.root, topic="Topic number 0", now=at(60))
        self.add("After a removal", now=at(120))
        self.add("After an expiry", now=at(30 * DAY + 1), bound=dict(BOUND, max_outstanding=10, max_per_project=10, max_live=10))
        self.add("Third", now=at(30 * DAY + 2))                               # topics 1 and 2 expired: 3 outstanding again
        self.refused("One too many", "days", now=at(30 * DAY + 3))

    def test_two_threads_racing_for_the_last_place(self):
        self.add("First")
        self.add("Second")
        results, start = [], threading.Barrier(6)

        def worker(n):
            start.wait()
            try:
                self.add(f"Racer {n}", now=at(60))
                results.append("ok")
            except KbError:
                results.append("refused")

        threads = [threading.Thread(target=worker, args=(n,)) for n in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results.count("ok"), 1)
        self.assertEqual(len(self.live(at(60))), 3)

    def test_a_bound_of_the_wrong_shape_is_refused(self):
        for bad in ({"per_period": 5, "period_days": 7, "expiry_days": 30}, dict(BOUND, start_rate=0), dict(BOUND, max_live=True)):
            with self.subTest(bound=bad):
                with self.assertRaises(KbError):
                    self.add("Opponent modelling", bound=bad)


class Renew(StoreCase):
    def test_a_renewal_of_an_outstanding_topic_only_moves_its_expiry(self):
        for n in range(3):
            self.add(f"Topic number {n}")                                     # the backlog is full
        out = agenttopics.renew(self.root, topic="Topic number 0", bound=BOUND, now=at(20 * DAY))
        self.assertEqual((out["expires"], out["state"]), ("2027-01-24T12:00:00Z", "outstanding"))
        self.assertIn("Topic number 0", self.live(at(31 * DAY)))               # past the first expiry
        self.assertNotIn("Topic number 0", self.live(at(50 * DAY)))            # past the new one (20 + 30 days)

    def test_a_live_topic_may_be_renewed_at_any_time(self):
        self.add("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(60))
        out = agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(120))
        self.assertEqual(out["expires"], "2027-01-04T12:02:00Z")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(DAY + 60))
        self.assertEqual(len(agenttopics.listing(self.root, now=at(DAY + 120))[0]["renewals"]), 1)

    def test_renewals_of_an_outstanding_topic_within_a_day_move_one_renewal(self):
        # the security review after increment E: renewals of an outstanding topic were unbounded, and the read grew with them
        self.add("Opponent modelling")
        for n in range(1, 50):
            agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(60 * n))
        row = agenttopics.listing(self.root, now=at(3600))[0]
        self.assertEqual((len(row["renewals"]), row["expires"]), (1, "2027-01-04T12:49:00Z"))
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(DAY))      # within a day of the last renewal: moved
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(DAY + 60))
        self.assertEqual(len(agenttopics.listing(self.root, now=at(DAY + 120))[0]["renewals"]), 1)
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(2 * DAY + 120))  # a day after it: recorded
        self.assertEqual(len(agenttopics.listing(self.root, now=at(2 * DAY + 180))[0]["renewals"]), 2)

    def test_the_crawl_keeps_a_topic_renewed_within_a_day_as_long_as_the_store_does(self):
        # review of increment F: the crawl works the expiry out from the events, so a renewal it did not see ended the topic early
        self.add("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(20 * 3600))
        when = at(30 * DAY + 3600)                                             # past 30 days from the add, within 30 from the renewal
        got = agenttopics.for_refill(self.root, now=when, bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["outstanding"], ["Opponent modelling"])
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=when)
        got = agenttopics.for_refill(self.root, now=at(50 * DAY), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["outstanding"], ["Opponent modelling"])
        self.assertIn("Opponent modelling", self.live(at(50 * DAY)))

    def test_a_renewal_moved_past_the_end_of_the_earlier_life_is_recorded_instead(self):
        # review of increment F, round 2: a moved renewal that falls after the life the earlier events give would end the topic for the crawl
        self.add("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(29 * DAY + 12 * 3600))
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(30 * DAY + 5 * 3600))
        for when in (at(31 * DAY), at(59 * DAY)):
            got = agenttopics.for_refill(self.root, now=when, bound=BOUND, seed=SEED, weight=5)
            self.assertEqual(got["outstanding"], ["Opponent modelling"])
            self.assertIn("Opponent modelling", self.live(when))

    def test_a_renewal_that_made_a_topic_outstanding_again_is_not_moved(self):
        # review of increment F, round 2: moving it would move the time the topic became outstanding, and the refill would start it again
        self.add("Opponent modelling")
        agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(60))
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(120))
        for n in range(3, 10):
            agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(60 * n))
        got = agenttopics.for_refill(self.root, now=at(700), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["since"]["Opponent modelling"], int(at(120).timestamp()))
        self.assertEqual(len(agenttopics.listing(self.root, now=at(700))[0]["renewals"]), 2)   # the one that renewed the request, then one moved

    def test_a_renewal_of_a_finished_topic_within_a_day_is_recorded(self):
        self.add("Opponent modelling")
        agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(60))
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(120))
        self.assertEqual(self.state("Opponent modelling", at(180)), "outstanding")
        self.assertEqual(len(agenttopics.listing(self.root, now=at(180))[0]["renewals"]), 1)

    def test_a_renewal_of_a_finished_topic_makes_it_outstanding_within_the_bound(self):
        for name in ("A", "B", "C"):
            self.add(name)
        agenttopics.finish(self.root, topic="A", state="loaded", now=at(60))
        self.add("D", now=at(120))                                            # B, C and D outstanding: 3 days
        with self.assertRaises(KbError) as caught:
            agenttopics.renew(self.root, topic="A", bound=BOUND, now=at(180))
        self.assertIn("4.0 days", str(caught.exception))
        self.assertEqual(self.state("A", at(180)), "loaded")
        agenttopics.finish(self.root, topic="B", state="unserved", now=at(240))
        out = agenttopics.renew(self.root, topic="A", bound=BOUND, now=at(300))
        self.assertEqual(out["state"], "outstanding")
        self.assertEqual(self.state("A", at(300)), "outstanding")

    def state(self, topic, now):
        return {r["topic"]: r["state"] for r in agenttopics.listing(self.root, now=now)}[topic]

    def test_an_expired_topic_cannot_be_renewed_but_can_be_added_again(self):
        self.add("Opponent modelling")
        with self.assertRaises(KbError) as caught:
            agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(31 * DAY))
        self.assertIn("expired", str(caught.exception))
        self.add("opponent modelling", now=at(31 * DAY), reason="still needed")
        rows = agenttopics.listing(self.root, now=at(31 * DAY))
        self.assertEqual([(r["topic"], r["status"], r["expires"]) for r in rows],
                         [("opponent modelling", "live", "2027-02-04T12:00:00Z")])  # the text of the last add is kept

    def test_renew_of_an_unknown_topic(self):
        with self.assertRaises(KbError):
            agenttopics.renew(self.root, topic="Nothing here", bound=BOUND, now=T0)


class Since(unittest.TestCase):
    """When a topic last became outstanding (`agenttopics._since`): the same answer as the rule read plainly, in one pass over the
    finishes (the security review after increment E measured a read that grew with renewals times finishes)."""

    @staticmethod
    def plain(events, finishes, t):
        since = None
        for _id, _tid, kind, when in sorted((e for e in events if e[3] <= t), key=lambda e: (e[3], e[0])):
            if kind == "add":
                since = when
            elif since is not None and any(since <= f[3] <= when for f in finishes):
                since = when
        return since

    def test_the_same_answer_as_the_rule(self):
        import random
        rng = random.Random(7)
        for _case in range(300):
            events = [(i, 1, rng.choice(["add", "renew", "renew"]), rng.randrange(0, 50)) for i in range(rng.randrange(0, 12))]
            finishes = [(i, 1, "loaded", rng.randrange(0, 50)) for i in range(rng.randrange(0, 6))]
            t = rng.randrange(0, 60)
            self.assertEqual(agenttopics._since(events, finishes, t), self.plain(events, finishes, t), (events, finishes, t))

    def test_many_renewals_and_finishes_are_read_quickly(self):
        import time
        events = [(0, 1, "add", 0)] + [(i, 1, "renew", 10 * i + 5) for i in range(1, 20001)]
        finishes = [(i, 1, "loaded", 100 * i) for i in range(1, 2001)]
        start = time.perf_counter()
        since = agenttopics._since(events, finishes, 10 ** 7)
        took = time.perf_counter() - start
        self.assertEqual(since, 200005)
        self.assertLess(took, 0.5)


class States(StoreCase):
    """The crawl's write path: a topic loaded or unserved, and its test questions (increment B)."""

    def row(self, topic, now=at(600)):
        return {r["topic"]: r for r in agenttopics.listing(self.root, now=now)}[topic]

    def test_a_new_topic_is_outstanding_and_a_finished_one_records_when(self):
        self.add("Opponent modelling")
        self.assertEqual((self.row("Opponent modelling")["state"], self.row("Opponent modelling")["state_at"]),
                         ("outstanding", "2026-12-05T12:00:00Z"))
        out = agenttopics.finish(self.root, topic="opponent  MODELLING", state="loaded", now=at(300))
        self.assertEqual(out, {"topic": "Opponent modelling", "state": "loaded", "at": "2026-12-05T12:05:00Z"})
        self.assertEqual((self.row("Opponent modelling")["state"], self.row("Opponent modelling")["state_at"]), ("loaded", "2026-12-05T12:05:00Z"))

    def test_only_a_live_outstanding_topic_can_be_finished(self):
        self.add("Opponent modelling")
        self.add("Card games")
        agenttopics.finish(self.root, topic="Opponent modelling", state="unserved", now=at(60))
        agenttopics.remove(self.root, topic="Card games", now=at(60))
        cases = [("Opponent modelling", "loaded", at(120), "outstanding"), ("Card games", "loaded", at(120), "live"),
                 ("Nothing here", "loaded", at(120), "no agent topic"), ("Opponent modelling", "finished", at(120), "loaded or unserved")]
        for topic, state, now, words in cases:
            with self.subTest(topic=topic, state=state):
                with self.assertRaises(KbError) as caught:
                    agenttopics.finish(self.root, topic=topic, state=state, now=now)
                self.assertIn(words, str(caught.exception))
        self.add("Expiring", now=at(60))
        with self.assertRaises(KbError):
            agenttopics.finish(self.root, topic="Expiring", state="loaded", now=at(31 * DAY))

    def test_the_test_questions_are_checked_stored_and_replaced(self):
        self.add("Opponent modelling")
        asked = ["How do players model an opponent?", "What is a belief state?"]
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=asked, now=at(60))
        self.assertEqual(self.row("Opponent modelling")["questions"], asked)
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["Which games hide information?"], now=at(120))
        self.assertEqual(self.row("Opponent modelling")["questions"], ["Which games hide information?"])
        for bad in ([], ["ok"] * 11, ["see https://example.org/x"], ["two\nlines"], "not a list", [3]):
            with self.subTest(bad=bad):
                with self.assertRaises(KbError):
                    agenttopics.set_questions(self.root, topic="Opponent modelling", questions=bad, now=at(180))
                self.assertEqual(self.row("Opponent modelling")["questions"], ["Which games hide information?"])
        with self.assertRaises(KbError):
            agenttopics.set_questions(self.root, topic="Nothing here", questions=asked, now=at(180))


class WritePath(StoreCase):
    """The crawl writes by the command's checked path: under the lock, refusing a link, a file of another owner and one that others
    can write (increment B)."""

    def setUp(self):
        super().setUp()
        self.add("Opponent modelling")
        self.writes = (lambda: agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(60)),
                       lambda: agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["A question?"], now=at(60)),
                       lambda: self.add("Card games", now=at(60)),
                       lambda: agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(60)))

    def refused_all(self, words):
        for n, write in enumerate(self.writes):
            with self.subTest(write=n):
                with self.assertRaises(KbError) as caught:
                    write()
                self.assertIn(words, str(caught.exception))

    def test_a_file_others_can_write_is_refused(self):
        os.chmod(agenttopics.path_of(self.root), 0o664)
        self.refused_all("someone other than its owner")
        self.assertEqual(os.stat(agenttopics.path_of(self.root)).st_mode & 0o777, 0o664)     # left as it was

    def test_a_file_of_another_owner_is_refused(self):
        from unittest import mock
        with mock.patch.object(agenttopics.os, "getuid", return_value=os.getuid() + 1):
            self.refused_all("someone other than its owner")

    def test_a_link_is_refused(self):
        path = agenttopics.path_of(self.root)
        os.rename(path, path + ".real")
        os.symlink(path + ".real", path)
        self.refused_all("link")


OLD_SCHEMA = (
    "CREATE TABLE topics (id INTEGER PRIMARY KEY, topic TEXT NOT NULL, key TEXT NOT NULL UNIQUE, project TEXT NOT NULL, "
    "reason TEXT NOT NULL, added INTEGER NOT NULL, expires INTEGER NOT NULL, removed INTEGER)",
    "CREATE TABLE events (id INTEGER PRIMARY KEY, topic_id INTEGER NOT NULL REFERENCES topics(id), "
    "kind TEXT NOT NULL CHECK (kind IN ('add', 'renew')), at INTEGER NOT NULL, project TEXT NOT NULL, reason TEXT NOT NULL)",
)


class OldShapeCase(StoreCase):
    """A store of the 2026-12-04 shape, with two topics; no tests of its own."""

    def setUp(self):
        super().setUp()
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        for statement in OLD_SCHEMA:
            conn.execute(statement)
        conn.execute("PRAGMA user_version = 1")
        t = int(T0.timestamp())
        for n, (text, added) in enumerate((("Opponent modelling", t - DAY), ("Card games", t - 40 * DAY)), start=1):
            conn.execute("INSERT INTO topics VALUES (?, ?, ?, 'cribbage', 'a gap', ?, ?, NULL)", (n, text, agenttopics.key_of(text), added, added + 30 * DAY))
            conn.execute("INSERT INTO events VALUES (?, ?, 'add', ?, 'cribbage', 'a gap')", (n, n, added))
        conn.commit()
        conn.close()
        os.chmod(agenttopics.path_of(self.root), 0o600)

    def shape(self):
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        try:
            return (conn.execute("PRAGMA user_version").fetchone()[0],
                    sorted(r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")))
        finally:
            conn.close()

    def bytes(self):
        with open(agenttopics.path_of(self.root), "rb") as f:
            return f.read()


class Upgrade(OldShapeCase):
    """A store of the 2026-12-04 shape is upgraded once, under the lock, by whichever opens it first, and its live topics are
    outstanding (increment B)."""

    def test_opened_first_by_the_command(self):
        self.add("Belief states")
        self.assertEqual(self.shape(), (3, ["events", "finishes", "fulfillments", "questions", "topics"]))
        states = {r["topic"]: (r["status"], r["state"]) for r in agenttopics.listing(self.root, now=T0)}
        self.assertEqual(states, {"Opponent modelling": ("live", "outstanding"), "Card games": ("expired", None),
                                  "Belief states": ("live", "outstanding")})

    def test_opened_first_by_the_crawl(self):
        got = agenttopics.for_refill(self.root, now=T0, bound=BOUND, seed=SEED, weight=5)
        self.assertEqual((got["outstanding"], got["unusable"]), (["Opponent modelling"], None))
        self.assertEqual(self.shape(), (3, ["events", "finishes", "fulfillments", "questions", "topics"]))

    def test_a_reading_that_may_not_write_reads_the_old_shape_as_it_is(self):
        before = self.bytes()
        got = agenttopics.for_refill(self.root, now=T0, bound=BOUND, seed=SEED, weight=5, upgrade=False)
        self.assertEqual(got["outstanding"], ["Opponent modelling"])
        self.assertEqual(self.bytes(), before)

    def test_an_upgrade_that_fails_leaves_the_store_as_it_was(self):
        before = self.bytes()
        os.chmod(agenttopics.path_of(self.root), 0o400)
        self.addCleanup(os.chmod, agenttopics.path_of(self.root), 0o600)
        got = agenttopics.for_refill(self.root, now=T0, bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["topics"], [])
        self.assertIsInstance(got["unusable"], str)
        self.assertEqual(self.bytes(), before)
        self.assertEqual(self.shape()[0], 1)


class VanishedDuringTheUpgrade(OldShapeCase):
    """A store of the old shape that goes away while a reading upgrades it is a refusal that says so, and no store is made in its
    place, whichever moment it goes (plan `2026-12-29-fix-five-small-crawl-faults-in-one-approval`, increment A)."""

    def path(self):
        return agenttopics.path_of(self.root)

    def refused(self):
        with self.assertRaises(KbError) as raised:
            agenttopics._open_read(self.root, True)
        self.assertIn("went away", str(raised.exception))
        self.assertFalse(os.path.lexists(self.path()))

    def test_gone_after_the_upgrade_and_before_the_read_connects_again(self):
        real = agenttopics._write

        def write_then_remove(index_root, act, **kwargs):
            result = real(index_root, act, **kwargs)
            os.remove(self.path())
            return result
        with mock.patch.object(agenttopics, "_write", write_then_remove):
            self.refused()

    def connects(self, before):
        """`_connect` with `before()` run at the start of its second call, the one of the upgrade's write."""
        real, calls = agenttopics._connect, []

        def connect(*args, **kwargs):
            calls.append(1)
            if len(calls) == 2:
                before()
            return real(*args, **kwargs)
        return mock.patch.object(agenttopics, "_connect", connect)

    def test_gone_before_the_write_looks_for_it(self):
        with self.connects(lambda: os.remove(self.path())):
            self.refused()

    def test_gone_between_the_writes_look_that_it_exists_and_its_look_at_its_type(self):
        real_isfile, armed = os.path.isfile, []

        def isfile(path):
            if armed and path == self.path() and os.path.lexists(path):
                os.remove(path)
            return real_isfile(path)
        with self.connects(lambda: armed.append(1)), mock.patch.object(agenttopics.os.path, "isfile", isfile):
            self.refused()

    def test_gone_after_the_writes_looks_and_before_sqlite_opens_it(self):
        import sqlite3
        real = sqlite3.connect

        def connect(target, *args, **kwargs):
            if "mode=ro" not in str(target) and os.path.lexists(self.path()):
                os.remove(self.path())
            return real(target, *args, **kwargs)
        with mock.patch.object(agenttopics.sqlite3, "connect", connect):
            self.refused()

    def test_the_upgrade_a_reading_makes_still_lets_only_the_owner_read_the_store(self):
        os.chmod(self.path(), 0o640)
        conn, _shape = agenttopics._open_read(self.root, True)
        conn.close()
        self.assertEqual(os.stat(self.path()).st_mode & 0o777, 0o600)


class ForRefill(StoreCase):
    """The crawl's strict reading of the store: the agent topics of a refill (plan of 2026-12-04, increment C; plan of 2026-12-05,
    increment B: eligible from the next refill, and the read side's bounds)."""

    def day(self, now, bound=BOUND, seed=SEED, weight=5):
        return agenttopics.for_refill(self.root, now=now, bound=bound, seed=seed, weight=weight)

    def used(self, now, **kw):
        return [t[0] for t in self.day(now, **kw)["topics"]]

    def sql(self, statement, args=()):
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.execute(statement, args)
        conn.commit()
        conn.close()

    def test_a_missing_store_is_no_topic_and_makes_no_file(self):
        got = self.day(T0)
        self.assertEqual((got["topics"], got["dropped"], got["unusable"], got["outstanding"], got["finished"]), ([], [], None, [], []))
        self.assertFalse(os.path.exists(agenttopics.path_of(self.root)))

    def test_a_topic_is_eligible_from_the_next_refill(self):
        self.add("Opponent modelling")
        self.assertEqual(self.used(at(60)), ["Opponent modelling"])
        self.assertEqual(self.used(at(-60)), [])                               # a refill before the add

    def test_a_removed_topic_is_gone_from_the_next_refill(self):
        self.add("Opponent modelling")
        agenttopics.remove(self.root, topic="Opponent modelling", now=at(60))
        self.assertEqual(self.used(at(30)), ["Opponent modelling"])
        self.assertEqual(self.used(at(61)), [])

    def test_the_topics_carry_the_plan_weight_and_the_agent_section(self):
        self.add("Opponent modelling")
        self.assertEqual(self.day(at(60), weight=7)["topics"], [("Opponent modelling", 7, "agent")])

    def test_the_outstanding_come_oldest_first_and_the_finished_most_recent_first(self):
        wide = dict(BOUND, max_outstanding=10, max_per_project=10, max_live=10, start_rate=100)
        for n, name in enumerate(("A", "B", "C", "D", "E")):
            self.add(name, now=at(n), bound=wide)
        agenttopics.finish(self.root, topic="B", state="loaded", now=at(60))
        agenttopics.finish(self.root, topic="D", state="unserved", now=at(120))
        got = self.day(at(180), bound=wide)
        self.assertEqual((got["outstanding"], got["finished"]), (["A", "C", "E"], ["D", "B"]))
        self.assertEqual(got["states"]["D"], {"state": "unserved", "at": "2026-12-05T12:02:00Z", "project": "cribbage"})

    def test_an_expired_topic_gets_no_place(self):
        self.add("Opponent modelling")
        self.assertEqual(self.used(at(31 * DAY)), [])

    def test_the_plan_expiry_governs_not_the_stored_one(self):
        self.add("Opponent modelling")
        short = dict(BOUND, expiry_days=2)
        self.assertEqual(self.used(at(3 * DAY), bound=short), [])
        self.assertEqual(self.used(at(DAY), bound=short), ["Opponent modelling"])

    def test_a_renewal_keeps_it_going(self):
        self.add("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(25 * DAY))
        self.assertEqual(self.used(at(40 * DAY)), ["Opponent modelling"])

    def test_a_row_with_no_add_is_dropped_and_noted(self):
        self.add("Opponent modelling")
        self.sql("INSERT INTO topics (topic, key, project, reason, added, expires, removed) VALUES ('Card games', 'cardgames', 'p', 'r', ?, ?, NULL)",
                 (int(T0.timestamp()), int(T0.timestamp()) + 30 * DAY))
        got = self.day(at(2 * DAY))
        self.assertEqual([t[0] for t in got["topics"]], ["Opponent modelling"])
        self.assertEqual(got["dropped"], [{"id": 2, "reason": "has no add"}])

    def plant(self, n, project="cribbage", offset=0):
        text = f"Planted topic {n}"
        t = int(T0.timestamp()) + offset
        self.sql("INSERT INTO topics (topic, key, project, reason, added, expires, removed) VALUES (?, ?, ?, 'r', ?, ?, NULL)",
                 (text, agenttopics.key_of(text), project, t, t + 30 * DAY))
        self.sql("INSERT INTO events (topic_id, kind, at, project, reason) SELECT id, 'add', ?, ?, 'r' FROM topics WHERE topic = ?", (t, project, text))
        return text

    def test_outstanding_topics_written_by_other_means_past_the_backstop_are_dropped_oldest_kept(self):
        self.add("Opponent modelling")
        planted = [self.plant(n, offset=n + 1) for n in range(4)]
        got = self.day(at(DAY))
        self.assertEqual(got["outstanding"], ["Opponent modelling", planted[0], planted[1]])
        self.assertEqual([d["reason"] for d in got["dropped"]], ["over the backstop of outstanding topics"] * 2)

    def test_outstanding_topics_of_one_project_past_its_backstop_are_dropped(self):
        bound = dict(BOUND, max_outstanding=5, max_per_project=2, max_live=6)
        self.add("Made the store", now=at(-10))
        agenttopics.remove(self.root, topic="Made the store", now=at(-5))
        planted = [self.plant(n, offset=n) for n in range(3)] + [self.plant(9, project="boardgames", offset=10)]
        got = self.day(at(DAY), bound=bound)
        self.assertEqual(got["outstanding"], [planted[0], planted[1], planted[3]])
        self.assertEqual([d["reason"] for d in got["dropped"]], ["over the backstop of outstanding topics from one project"])

    def test_a_new_outstanding_topic_is_kept_while_the_finished_fill_max_live(self):
        wide = dict(BOUND, max_outstanding=100, max_per_project=100, max_live=100, start_rate=100)
        for n in range(8):
            self.add(f"Finished {n}", now=at(n), bound=wide)
            agenttopics.finish(self.root, topic=f"Finished {n}", state="loaded", now=at(100 + n))
        self.add("Fresh request", now=at(200), bound=wide)
        got = self.day(at(300))                                               # max_live 6: the new request and the 5 most recent
        self.assertEqual(got["outstanding"], ["Fresh request"])
        self.assertEqual(got["finished"], [f"Finished {n}" for n in (7, 6, 5, 4, 3)])
        self.assertEqual([d["reason"] for d in got["dropped"]], ["over the bound of live agent topics"] * 3)

    def test_the_test_questions_are_read_back_checked(self):
        self.add("Opponent modelling")
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["How is an opponent modelled?", "What is a belief?"], now=at(60))
        self.sql("UPDATE questions SET question = 'see https://example.org/x' WHERE question = 'What is a belief?'")
        self.assertEqual(self.day(at(120))["questions"], {"Opponent modelling": ["How is an opponent modelled?"]})

    def test_text_that_fails_the_checks_is_dropped_and_noted(self):
        self.add("Opponent modelling")
        self.sql("UPDATE topics SET topic = ?", ("see https://example.org/x",))
        got = self.day(at(2 * DAY))
        self.assertEqual(got["topics"], [])
        self.assertEqual(len(got["dropped"]), 1)
        self.assertNotIn("example", json.dumps(got["dropped"]))

    def test_an_entry_that_repeats_a_seed_topic_is_dropped(self):
        self.add("Opponent modelling")
        got = self.day(at(2 * DAY), seed=SEED + ["opponent  MODELLING"])
        self.assertEqual(got["topics"], [])
        self.assertEqual(len(got["dropped"]), 1)

    def test_an_event_after_now_is_dropped(self):
        self.add("Opponent modelling")
        self.sql("UPDATE events SET at = ?", (int(T0.timestamp()) + 400 * DAY,))
        got = self.day(at(2 * DAY))
        self.assertEqual(got["topics"], [])
        self.assertEqual(len(got["dropped"]), 1)

    def test_a_finish_after_now_is_not_counted(self):
        self.add("Opponent modelling")
        agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(600))
        self.assertEqual(self.day(at(300))["outstanding"], ["Opponent modelling"])

    def test_a_store_that_cannot_be_used_is_no_topic_and_a_reason(self):
        with open(agenttopics.path_of(self.root), "wb") as f:
            f.write(b"not a database" * 100)
        got = self.day(T0)
        self.assertEqual(got["topics"], [])
        self.assertIsInstance(got["unusable"], str)

    def test_reading_writes_nothing(self):
        self.add("Opponent modelling")
        path = agenttopics.path_of(self.root)
        def state():
            with open(path, "rb") as f:
                return f.read(), os.stat(path).st_mtime_ns
        before = state()
        self.day(at(2 * DAY))
        self.assertEqual(state(), before)


class RemoveAndList(StoreCase):
    def test_remove_keeps_the_record(self):
        self.add("Opponent modelling")
        agenttopics.remove(self.root, topic="opponent modelling", now=at(60))
        rows = agenttopics.listing(self.root, now=at(120))
        self.assertEqual([(r["topic"], r["status"]) for r in rows], [("Opponent modelling", "removed")])
        self.assertEqual(rows[0]["removed"], "2026-12-05T12:01:00Z")

    def test_remove_of_an_unknown_or_removed_topic(self):
        with self.assertRaises(KbError):
            agenttopics.remove(self.root, topic="Nothing", now=T0)
        self.add("Opponent modelling")
        agenttopics.remove(self.root, topic="Opponent modelling", now=at(60))
        with self.assertRaises(KbError):
            agenttopics.remove(self.root, topic="Opponent modelling", now=at(120))

    def test_listing_holds_the_record_and_prints_as_literal_text(self):
        self.add("Théorie des jeux", reason="a need for \u202eRTL text")  # a direction mark is cleaned away before storing
        rows = agenttopics.listing(self.root, now=at(60))
        self.assertEqual(rows[0]["project"], "cribbage")
        self.assertEqual(rows[0]["added"], "2026-12-05T12:00:00Z")
        self.assertEqual(rows[0]["expires"], "2027-01-04T12:00:00Z")
        self.assertEqual(rows[0]["renewals"], [])
        self.assertNotIn("\u202e", rows[0]["reason"])
        printed = json.dumps(rows)
        self.assertTrue(printed.isascii())

    def test_an_empty_store_lists_nothing_and_makes_no_file(self):
        self.assertEqual(agenttopics.listing(self.root, now=T0), [])
        self.assertFalse(os.path.exists(agenttopics.path_of(self.root)))


class StoreFile(StoreCase):
    def test_the_file_is_private(self):
        self.add("Opponent modelling")
        mode = os.stat(agenttopics.path_of(self.root)).st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_a_link_is_refused(self):
        os.symlink(os.path.join(self.root, "elsewhere.sqlite"), agenttopics.path_of(self.root))
        with self.assertRaises(KbError):
            agenttopics.listing(self.root, now=T0)

    def test_a_file_of_another_shape_is_refused(self):
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.execute("CREATE TABLE other (x)")
        conn.commit()
        conn.close()
        with self.assertRaises(KbError):
            agenttopics.listing(self.root, now=T0)

    def test_two_processes_at_once_leave_the_store_whole(self):
        code = ("import datetime, sys; from kb import agenttopics; "
                "now = datetime.datetime(2026, 12, 5, 12, 0, tzinfo=datetime.timezone.utc); "
                "bound = {'expiry_days': 30, 'backlog_days': 3, 'start_rate': 100, 'rate_window_days': 14, 'max_outstanding': 100, 'max_per_project': 100, 'max_live': 100}\n"
                "for i in range(15):\n"
                "    agenttopics.add(sys.argv[1], topic=f'{sys.argv[2]} topic {i}', reason='r', project='p', seed=[], bound=bound, now=now)\n")
        procs = [subprocess.Popen([sys.executable, "-c", code, self.root, name], cwd=ENGINE) for name in ("first", "second")]
        for p in procs:
            self.assertEqual(p.wait(timeout=120), 0)
        rows = agenttopics.listing(self.root, now=T0)
        self.assertEqual(len(rows), 30)
        self.assertEqual(len({r["topic"] for r in rows}), 30)



class ReviewRoundOne(StoreCase):
    """Cases from the first review of increment B."""

    def test_more_ordinary_topics_pass(self):
        wide = WIDE
        texts = ("ASP.NET Core web services", "Socket.IO and real time messaging", "Model/View/Controller architecture",
                 "CPU/GPU/TPU accelerators", "set difference A \\ B in measure theory")
        for text in texts:
            with self.subTest(text=text):
                self.add(text, bound=wide)

    def test_more_addresses_are_refused(self):
        for text in ("servers at 10.0.0.1", "a service on localhost:8080", "a host such as example.tv", "write to admin@intranet",
                     "pages on example．com", "paths like (/etc/passwd)", "papers.example.gg on games"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    self.add(text)
        self.assertEqual(self.live(), [])

    def test_a_fullwidth_spelling_repeats_a_seed_topic(self):
        with self.assertRaises(KbError) as caught:
            self.add("Ｃontrol theory")
        self.assertIn("already a topic", str(caught.exception))

    def test_a_removed_topic_is_matched_without_case_or_spacing(self):
        self.add("Opponent modelling")
        agenttopics.remove(self.root, topic="Opponent modelling", now=at(60))
        with self.assertRaises(KbError) as caught:
            self.add("OPPONENT   modelling", now=at(40 * DAY))
        self.assertIn("removed", str(caught.exception))

    def test_a_control_character_in_the_project(self):
        with self.assertRaises(KbError) as caught:
            self.add("Opponent modelling", project="crib\x1bbage")
        self.assertIn("project", str(caught.exception))

    def test_a_naive_time_is_refused(self):
        with self.assertRaises(KbError):
            self.add("Opponent modelling", now=datetime.datetime(2026, 12, 5, 12, 0))

    def test_adding_an_expired_topic_again_takes_a_slot(self):
        self.add("A")
        self.add("B", now=at(31 * DAY))
        self.add("A", now=at(31 * DAY + 60))  # expired; added again, which takes a place
        self.add("C", now=at(31 * DAY + 120))
        with self.assertRaises(KbError):
            self.add("D", now=at(31 * DAY + 180))

    def test_a_planted_control_character_is_escaped_when_printed(self):
        import sqlite3
        self.add("Opponent modelling")
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.execute("UPDATE topics SET reason = ?", ("planted \x1b[31m text",))
        conn.commit()
        conn.close()
        printed = json.dumps({"topics": agenttopics.listing(self.root, now=T0)}, indent=1)
        self.assertNotIn("\x1b", printed)
        self.assertIn("\\u001b", printed)

    def test_a_file_that_is_not_sqlite_is_a_refusal(self):
        with open(agenttopics.path_of(self.root), "wb") as f:
            f.write(b"this is not a database" * 100)
        with self.assertRaises(KbError):
            agenttopics.listing(self.root, now=T0)
        with self.assertRaises(KbError):
            self.add("Opponent modelling")

    def test_a_value_of_the_wrong_type_is_a_refusal(self):
        import sqlite3
        self.add("Opponent modelling")
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.execute("UPDATE topics SET expires = 'soon'")
        conn.commit()
        conn.close()
        with self.assertRaises(KbError):
            agenttopics.listing(self.root, now=T0)
        with self.assertRaises(KbError):
            self.add("Another topic", now=at(60))

    def test_two_processes_racing_for_the_last_slot(self):
        self.add("First")
        self.add("Second")
        code = ("import datetime, sys; from kb import KbError, agenttopics; "
                "now = datetime.datetime(2026, 12, 5, 12, 1, tzinfo=datetime.timezone.utc); "
                "bound = {'expiry_days': 30, 'backlog_days': 3, 'start_rate': 1, 'rate_window_days': 14, 'max_outstanding': 3, 'max_per_project': 3, 'max_live': 6}\n"
                "try:\n"
                "    agenttopics.add(sys.argv[1], topic=sys.argv[2], reason='r', project='p', seed=[], bound=bound, now=now)\n"
                "    print('ok')\n"
                "except KbError:\n"
                "    print('refused')\n")
        procs = [subprocess.Popen([sys.executable, "-c", code, self.root, f"Racer {n}"], cwd=ENGINE, stdout=subprocess.PIPE, text=True)
                 for n in range(4)]
        outs = [p.communicate(timeout=120)[0].strip() for p in procs]
        self.assertEqual(sorted(outs), ["ok", "refused", "refused", "refused"])
        self.assertEqual(len(self.live(at(60))), 3)


class ReviewRoundTwo(StoreCase):
    """Cases from the second review of increment B."""

    def test_ordinary_topics_pass(self):
        for text in ("ISO 9001:2015 quality management", "ISO/IEC 27001:2022 information security", "1:100 scale models",
                     "scheduling at 10:30", "John 3:16 in textual criticism", "precision@k and recall@k in information retrieval",
                     "hits@10 and nDCG@10 evaluation", "model/view/controller pattern", "read/write/execute permissions",
                     "client/server/peer architectures", "and/or/not logic", "home/office ergonomics"):
            with self.subTest(text=text):
                self.assertEqual(agenttopics.check_topic(text), text)

    def test_capitalised_hosts_and_other_paths_are_refused(self):
        for text in ("GitHub.com projects", "Wikipedia.org articles", "ArXiv.org preprints", "notes in Users/name/projects",
                     "C:/Users/name/x", "a file like docs/specs/crawl.md", "host:443 services"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    agenttopics.check_topic(text)

    def test_a_null_kind_is_refused(self):
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))  # a store built by hand, without the constraints this engine writes
        conn.execute("CREATE TABLE topics (id INTEGER PRIMARY KEY, topic TEXT, key TEXT, project TEXT, reason TEXT, added INTEGER, "
                     "expires INTEGER, removed INTEGER)")
        conn.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, topic_id INTEGER, kind TEXT, at INTEGER, project TEXT, reason TEXT)")
        conn.execute("PRAGMA user_version = 1")
        conn.execute("INSERT INTO events (topic_id, kind, at, project, reason) VALUES (1, NULL, 0, 'p', 'r')")
        conn.commit()
        conn.close()
        with self.assertRaises(KbError):
            agenttopics.listing(self.root, now=T0)


class SecurityReview(StoreCase):
    """Cases from the security review after increment C."""

    def test_a_topic_with_no_letter_or_digit_is_refused(self):
        for text in ("\u2605\u2605\u2605", "___", "+++", "...", "\u2211 \u222b \u2202"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    agenttopics.check_topic(text)

    def test_more_hosts_and_secrets_are_refused(self):
        for text in ("secret_host.com notes", "\u00e9example.com", "acme.internal roadmap", "ned.local server", "intranet.lan",
                     "acme\u3002org", "acme\uff61org", "fe80::1 routing", "sk-ant-api03-abcdefghijklmnop", "AKIAIOSFODNN7EXAMPLE",
                     "ghp_abcdefghijklmnopqrstuvwxyz0123", "token 9f8e7d6c5b4a39281706f5e4d3c2b1a0"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    agenttopics.check_topic(text)

    def test_ordinary_topics_still_pass(self):
        for text in ("Opponent modelling", "C++ templates", "IPv6 routing", "SHA-256 collisions", "COVID-19 epidemiology", "GPT-4 evaluation",
                     "home/office ergonomics", "read/write/execute permissions", "ISO 9001:2015 quality management", "E. coli genetics"):
            with self.subTest(text=text):
                self.assertEqual(agenttopics.check_topic(text), text)

    def test_near_spellings_of_a_removed_topic_are_the_same_topic(self):
        self.add("Opponent modelling")
        agenttopics.remove(self.root, topic="Opponent modelling", now=at(60))
        for text in ("Opponent modelling.", "Opponent-modelling", "Opp\u00f3nent modelling"):
            with self.subTest(text=text):
                with self.assertRaises(KbError) as caught:
                    self.add(text, now=at(40 * DAY))
                self.assertIn("removed", str(caught.exception))

    def handmade(self, pk):
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        key = "PRIMARY KEY" if pk else ""
        conn.execute(f"CREATE TABLE topics (id INTEGER {key}, topic TEXT, key TEXT, project TEXT, reason TEXT, added INTEGER, expires INTEGER, removed INTEGER)")
        conn.execute(f"CREATE TABLE events (id INTEGER {key}, topic_id INTEGER, kind TEXT, at INTEGER, project TEXT, reason TEXT)")
        conn.execute("PRAGMA user_version = 1")
        t = int(T0.timestamp())
        for n in range(30):
            conn.execute("INSERT INTO topics VALUES (1, ?, ?, 'p', 'r', ?, ?, NULL)", (f"Topic {n}", f"topic{n}", t, t + 30 * DAY))
        conn.execute("INSERT INTO events VALUES (1, 1, 'add', ?, 'p', 'r')", (t,))
        conn.commit()
        conn.close()
        os.chmod(agenttopics.path_of(self.root), 0o600)

    def test_a_store_whose_ids_are_not_keys_is_refused(self):
        self.handmade(pk=False)
        got = agenttopics.for_refill(self.root, now=at(2 * DAY), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["topics"], [])
        self.assertIsInstance(got["unusable"], str)

    def test_a_store_others_can_write_is_not_used(self):
        self.add("Opponent modelling")
        os.chmod(agenttopics.path_of(self.root), 0o666)
        got = agenttopics.for_refill(self.root, now=at(2 * DAY), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["topics"], [])
        self.assertIsInstance(got["unusable"], str)


class ReviewRoundTwoOfC(StoreCase):
    """Cases from the second review of increment C."""

    def test_model_and_product_names_pass(self):
        for text in ("text-embedding-3-large", "Mixtral-8x7B-Instruct", "Qwen2.5-Coder-32B-Instruct", "SARS-CoV-2-infection",
                     "stable-diffusion-xl-1", "ASIA-PACIFIC trade", "sk-learn pipelines"):
            with self.subTest(text=text):
                self.assertEqual(agenttopics.check_topic(text), text)

    def test_an_ipv6_address_that_starts_with_two_colons_is_refused(self):
        for text in ("::1 loopback", "::ffff:10.0.0.1 mapping"):
            with self.subTest(text=text):
                with self.assertRaises(KbError):
                    agenttopics.check_topic(text)

    def test_kana_that_differ_by_voicing_are_different_topics(self):
        self.assertNotEqual(agenttopics.key_of("\u30d0\u30b9"), agenttopics.key_of("\u30cf\u30b9"))
        self.assertEqual(agenttopics.key_of("Opp\u00f3nent"), agenttopics.key_of("Opponent"))

    def test_a_row_with_only_renewals_is_dropped_and_noted(self):
        import sqlite3
        self.add("Opponent modelling")
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.execute("UPDATE events SET kind = 'renew'")
        conn.commit()
        conn.close()
        got = agenttopics.for_refill(self.root, now=at(2 * DAY), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["topics"], [])
        self.assertEqual(got["dropped"], [{"id": 1, "reason": "has no add"}])


class ReviewRoundOneOfB(StoreCase):
    """Cases from the first review of increment B of the plan of 2026-12-05."""

    def test_a_renewal_in_the_second_of_a_finish_is_refused_and_changes_nothing(self):
        self.add("Opponent modelling")
        agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(60))
        with self.assertRaises(KbError) as caught:
            agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(60))
        self.assertIn("this very second", str(caught.exception))
        row = agenttopics.listing(self.root, now=at(60))[0]
        self.assertEqual((row["state"], row["renewals"]), ("loaded", []))
        self.assertEqual(agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(61))["state"], "outstanding")
        self.assertEqual(agenttopics.listing(self.root, now=at(61))[0]["state"], "outstanding")

    def test_a_renewal_of_a_finished_topic_meets_the_backstop_of_its_project(self):
        bound = dict(BOUND, start_rate=100, max_outstanding=10, max_per_project=2, max_live=10)
        self.add("A", bound=bound)
        self.add("B", bound=bound)
        agenttopics.finish(self.root, topic="A", state="unserved", now=at(60))
        self.add("C", now=at(120), bound=bound)
        with self.assertRaises(KbError) as caught:
            agenttopics.renew(self.root, topic="A", bound=bound, now=at(180))
        self.assertIn("one project", str(caught.exception))
        self.assertEqual({r["topic"]: r["state"] for r in agenttopics.listing(self.root, now=at(180))}["A"], "unserved")

    def test_questions_are_given_only_to_a_live_topic_and_a_new_add_starts_without_them(self):
        self.add("Opponent modelling")
        self.add("Card games")
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["What is a belief state?"], now=at(60))
        agenttopics.remove(self.root, topic="Card games", now=at(60))
        with self.assertRaises(KbError):
            agenttopics.set_questions(self.root, topic="Card games", questions=["Which games hide information?"], now=at(120))
        with self.assertRaises(KbError):
            agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["Again?"], now=at(31 * DAY))
        self.add("Opponent modelling", now=at(31 * DAY))                       # expired, added again: a new life
        self.assertEqual({r["topic"]: r["questions"] for r in agenttopics.listing(self.root, now=at(31 * DAY))}["Opponent modelling"], [])

    def test_the_bound_at_its_capped_rate_allows_the_whole_backstop(self):
        for days, most in ((3, 7), (7, 10), (3, 11), (9, 13), (7, 29)):
            with self.subTest(days=days, most=most):
                bound = dict(BOUND, start_rate=1000, backlog_days=days, max_outstanding=most, max_per_project=most, max_live=most)
                self.assertFalse(agenttopics._over(most, agenttopics._rate([], bound, 0), days))
                self.assertTrue(agenttopics._over(most + 1, agenttopics._rate([], bound, 0), days))


class PerProject(StoreCase):
    """The backlog of 2026-12-27: an add is refused by its own project's backlog, not by every project's, under a ceiling over all
    projects (decision `2026-12-27-the-backlog-bound-of-agent-topics-is-per-project`, plan
    `2026-12-27-count-the-backlog-of-agent-topics-per-project`, increment A). The bound puts `max_per_project` above `start_rate` times
    `backlog_days`, so that the backlog refuses on its own: 3 topics a project at the start rate of 1 a day and a horizon of 3 days."""

    SPLIT = dict(BOUND, max_outstanding=10, max_per_project=6, max_live=20)
    refused = Backlog.refused

    def fill(self, project, count, now=T0, bound=SPLIT):
        for n in range(count):
            self.add(f"Topic {n} of {project}", now=now, bound=bound, project=project)

    def test_other_projects_past_the_old_shared_backlog_do_not_refuse_an_add(self):
        self.fill("cribbage", 3)
        self.fill("home", 3)                                                # 6 outstanding in all: 6 days at the old shared count
        self.add("Opponent modelling in strategy games", now=at(60), bound=self.SPLIT, project="sc2bot")
        self.assertIn("Opponent modelling in strategy games", self.live(at(60)))

    def test_an_add_past_its_own_projects_backlog_is_refused_with_that_backlog(self):
        self.fill("home", 3)
        self.fill("sc2bot", 3)
        message = self.refused("One too many", "4.0 days", "3 days", now=at(60), bound=self.SPLIT, project="sc2bot")
        self.assertIn("this project", message)
        self.assertNotIn("7.0 days", message)                               # not the wait over all projects

    def test_a_project_name_in_another_case_or_spacing_is_the_same_project(self):
        self.fill("sc2bot", 3)
        self.refused("One too many", "4.0 days", now=at(60), bound=self.SPLIT, project="SC2BOT ")

    def test_a_renewal_of_a_finished_topic_meets_its_own_projects_backlog(self):
        self.fill("home", 3)
        self.add("Finished topic", bound=self.SPLIT, project="sc2bot")
        agenttopics.finish(self.root, topic="Finished topic", state="loaded", now=at(60))
        self.fill("sc2bot", 2, now=at(90))
        out = agenttopics.renew(self.root, topic="Finished topic", bound=self.SPLIT, now=at(120))   # 3 of its own: room
        self.assertEqual(out["state"], "outstanding")
        self.add("Finished second", now=at(130), bound=dict(self.SPLIT, start_rate=100), project="cribbage")
        agenttopics.finish(self.root, topic="Finished second", state="loaded", now=at(140))
        self.fill("cribbage", 3, now=at(150), bound=dict(self.SPLIT, start_rate=100))
        with self.assertRaises(KbError) as caught:
            agenttopics.renew(self.root, topic="Finished second", bound=self.SPLIT, now=at(180))
        self.assertIn("4.0 days", str(caught.exception))

    def test_the_ceiling_over_all_projects_refuses_with_the_wait_over_all_projects(self):
        bound = dict(self.SPLIT, max_outstanding=5)
        self.fill("cribbage", 3, bound=bound)
        self.fill("home", 2, bound=bound)
        message = self.refused("A topic of another project", "at most 5 outstanding", "6.0 days", "all projects", now=at(60), bound=bound,
                               project="sc2bot")
        self.assertNotIn("one project", message)

    def test_the_report_gives_each_projects_count_and_backlog(self):
        self.fill("home", 2)
        self.fill("sc2bot", 3)
        _rows, backlog = agenttopics.report(self.root, now=at(60), bound=self.SPLIT)
        self.assertEqual((backlog["outstanding"], backlog["days"]), (5, 5.0))
        self.assertEqual(backlog["by_project"], {agenttopics.key_of("home"): {"outstanding": 2, "days": 2.0},
                                                 agenttopics.key_of("sc2bot"): {"outstanding": 3, "days": 3.0}})


class OutstandingSince(StoreCase):
    """When a topic last became outstanding, for the cursor of increment C: an add, or a renewal of a finished topic; a renewal of an
    outstanding topic only moves its expiry, so its tries are kept (plan of 2026-12-05, increment C)."""

    def since(self, now):
        return agenttopics.for_refill(self.root, now=now, bound=WIDE, seed=SEED, weight=5)["since"]

    def test_an_add_sets_it(self):
        self.add("Opponent modelling", now=at(60))
        self.assertEqual(self.since(at(120)), {"Opponent modelling": int(T0.timestamp()) + 60})

    def test_a_renewal_of_an_outstanding_topic_keeps_it(self):
        self.add("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(DAY))
        self.assertEqual(self.since(at(DAY + 60)), {"Opponent modelling": int(T0.timestamp())})

    def test_a_renewal_of_a_finished_topic_moves_it(self):
        self.add("Opponent modelling")
        agenttopics.finish(self.root, topic="Opponent modelling", state="unserved", now=at(60))
        self.assertEqual(self.since(at(90)), {})                                # finished: not outstanding
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(120))
        self.assertEqual(self.since(at(180)), {"Opponent modelling": int(T0.timestamp()) + 120})

    def test_an_add_after_an_expiry_moves_it(self):
        self.add("Opponent modelling")
        self.add("Opponent modelling", now=at(31 * DAY))
        self.assertEqual(self.since(at(31 * DAY + 60)), {"Opponent modelling": int(T0.timestamp()) + 31 * DAY})


class Report(StoreCase):
    def test_the_backlog_says_whether_the_start_rate_is_in_use(self):
        self.add("Opponent modelling")
        slow = dict(WIDE, start_rate=1)
        _rows, backlog = agenttopics.report(self.root, now=at(60), bound=slow)
        self.assertTrue(backlog["at_start_rate"])
        for n in range(28):                             # 2 a day over the window of 14 days, above the start rate of 1
            self.add(f"Topic {n} finished", now=at(120 + 2 * n), bound=slow)
            agenttopics.finish(self.root, topic=f"Topic {n} finished", state="loaded", now=at(121 + 2 * n))
        _rows, backlog = agenttopics.report(self.root, now=at(200), bound=slow)
        self.assertFalse(backlog["at_start_rate"])


class CommandList(StoreCase):
    def test_the_command_list_prints_no_number_with_a_fraction(self):
        # the helper's reader refuses a number with a fraction, so a closeness in the list would make the whole list unreadable to
        # agents; the owner sees the closeness in `crawl-status` (plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, F)
        self.add("Opponent modelling")
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["what is an opponent model"], now=at(60))
        agenttopics.set_closeness(self.root, topic="Opponent modelling", best={"what is an opponent model": 0.5}, now=at(120))
        got = agenttopics.command(self.root, {}, "list", now=at(180))
        text = json.dumps(got)
        self.assertNotIn("closeness", text)
        self.assertNotIn("0.5", text)
        self.assertEqual(got["topics"][0]["state"], "outstanding")


class ReviewRoundOneOfBOldShape(Upgrade):
    """The reads that may not write leave a store of the 2026-12-04 shape as it is; renew opens it first like add."""

    def test_the_command_list_writes_nothing(self):
        before = self.bytes()
        got = agenttopics.command(self.root, {}, "list", now=T0)
        self.assertEqual({t["topic"] for t in got["topics"]}, {"Opponent modelling", "Card games"})
        self.assertEqual(self.bytes(), before)

    def test_the_report_of_the_status_writes_nothing(self):
        before = self.bytes()
        rows, backlog = agenttopics.report(self.root, now=T0, bound=BOUND)
        self.assertEqual((len(rows), backlog["outstanding"]), (2, 1))
        self.assertEqual(self.bytes(), before)

    def test_opened_first_by_a_renewal(self):
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=T0)
        self.assertEqual(self.shape(), (3, ["events", "finishes", "fulfillments", "questions", "topics"]))


class Fulfill(StoreCase):
    """An agent marks its own request fulfilled (plan `2026-12-16-let-an-agent-mark-its-crawl-topic-fulfilled`, increment A)."""

    def fulfill(self, topic, now=at(60), project="cribbage", bound=BOUND, reason="the Lanchester paper answers it"):
        return agenttopics.fulfill(self.root, topic=topic, reason=reason, project=project, bound=bound, now=now)

    def row(self, topic="Opponent modelling", now=at(6000)):
        return {r["topic"]: r for r in agenttopics.listing(self.root, now=now)}[topic]

    def fill(self):
        for name in ("Opponent modelling", "Belief states", "Card games"):
            self.add(name)

    def refused(self, call, words):
        with self.assertRaises(KbError) as caught:
            call()
        self.assertIn(words, str(caught.exception))
        return str(caught.exception)

    def test_a_fulfilled_topic_is_shown_so_and_makes_room_for_an_add(self):
        self.fill()
        self.refused(lambda: self.add("Endgame tables", now=at(30)), "outstanding agent topics are allowed")
        self.assertEqual(self.fulfill("Opponent modelling")["state"], "fulfilled")
        row = self.row()
        self.assertEqual((row["status"], row["state"], row["fulfilled_reason"]), ("live", "fulfilled", "the Lanchester paper answers it"))
        self.assertIsNone(self.row("Belief states")["fulfilled_reason"])
        self.add("Endgame tables", now=at(120))

    def test_a_fulfillment_does_not_count_in_the_rate(self):
        for n in range(28):
            self.add(f"Topic {n} closed", now=at(120 + 2 * n), bound=WIDE)
            self.fulfill(f"Topic {n} closed", now=at(121 + 2 * n), bound=WIDE)
        _rows, backlog = agenttopics.report(self.root, now=at(200), bound=dict(WIDE, start_rate=1))
        self.assertEqual((backlog["rate"], backlog["at_start_rate"]), (1, True))
        slow = dict(WIDE, start_rate=1)
        for n in range(3):
            self.add(f"Open topic {n}", now=at(300 + n), bound=slow)
        self.refused(lambda: self.add("One too many", now=at(400), bound=slow), "over the 3 days")

    def test_an_unknown_a_removed_and_another_projects_topic_get_one_refusal(self):
        self.fill()
        agenttopics.remove(self.root, topic="Card games", now=at(30))
        said = {self.refused(call, "no agent topic of that name added by that project") for call in (
            lambda: self.fulfill("Nothing here"), lambda: self.fulfill("Card games"), lambda: self.fulfill("Belief states", project="sc2bot"))}
        self.assertEqual(len(said), 1)
        self.assertEqual(self.row("Belief states")["state"], "outstanding")

    def test_the_project_is_compared_without_case(self):
        self.add("Opponent modelling")
        self.assertEqual(self.fulfill("opponent  modelling", project="Cribbage")["topic"], "Opponent modelling")

    def test_an_expired_topic_and_one_that_is_not_outstanding_are_refused(self):
        self.fill()
        self.refused(lambda: self.fulfill("Opponent modelling", now=at(31 * DAY)), "expired")
        agenttopics.finish(self.root, topic="Belief states", state="loaded", now=at(30))
        self.refused(lambda: self.fulfill("Belief states"), "it is loaded already")
        self.fulfill("Opponent modelling")
        self.refused(lambda: self.fulfill("Opponent modelling", now=at(120)), "it is fulfilled already")

    def test_the_reason_is_checked(self):
        self.add("Opponent modelling")
        self.refused(lambda: self.fulfill("Opponent modelling", reason=""), "the reason is empty")
        self.assertEqual(self.row()["state"], "outstanding")

    def test_the_limit_is_over_any_24_hours(self):
        for n in range(5):
            self.add(f"Topic {n} closed", bound=WIDE)
        for n in range(3):
            self.fulfill(f"Topic {n} closed", now=at(60 + n))
        self.refused(lambda: self.fulfill("Topic 3 closed", now=at(DAY - 10)), "in 24 hours")
        self.fulfill("Topic 3 closed", now=at(DAY + 61))

    def test_a_renewal_makes_it_outstanding_again_only_when_there_is_room(self):
        self.fill()
        self.fulfill("Opponent modelling")
        self.add("Endgame tables", now=at(120))
        self.refused(lambda: agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(180)), "outstanding agent topics are allowed")
        self.assertEqual(self.row()["state"], "fulfilled")
        self.fulfill("Belief states", now=at(240))
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(300))
        self.assertEqual((self.row()["state"], self.row()["fulfilled_reason"]), ("outstanding", None))

    def test_a_renewal_in_the_second_of_a_fulfillment_is_refused(self):
        self.add("Opponent modelling")
        self.fulfill("Opponent modelling")
        self.refused(lambda: agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(60)), "this very second")

    def test_the_crawl_cannot_finish_it_afterwards_and_cannot_fulfill(self):
        self.add("Opponent modelling")
        self.refused(lambda: agenttopics.finish(self.root, topic="Opponent modelling", state="fulfilled", now=at(30)), "loaded or unserved")
        self.fulfill("Opponent modelling")
        self.refused(lambda: agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(120)), "it is fulfilled already")
        self.assertEqual(self.row()["state"], "fulfilled")

    def test_a_crawl_run_that_began_before_the_fulfillment_cannot_finish_it(self):
        self.add("Opponent modelling")
        self.fulfill("Opponent modelling", now=at(3000))
        self.refused(lambda: agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(60)), "fulfilled")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(3600))
        agenttopics.finish(self.root, topic="Opponent modelling", state="loaded", now=at(3700))

    def test_a_guessed_project_learns_nothing_from_a_topic_that_is_not_outstanding(self):
        self.fill()
        agenttopics.finish(self.root, topic="Belief states", state="loaded", now=at(30))
        said = {self.refused(lambda p=p: self.fulfill("Belief states", project=p), "it is loaded already") for p in ("cribbage", "sc2bot")}
        self.assertEqual(len(said), 1)
        said = {self.refused(lambda p=p: self.fulfill("Card games", now=at(31 * DAY), project=p), "expired") for p in ("cribbage", "sc2bot")}
        self.assertEqual(len(said), 1)

    def test_a_guessed_project_learns_nothing_when_the_limit_is_reached(self):
        bound = dict(WIDE, max_outstanding=1)
        self.add("Opponent modelling", bound=WIDE)
        self.add("Belief states", bound=WIDE)
        self.fulfill("Opponent modelling", bound=bound)
        said = {self.refused(lambda p=p: self.fulfill("Belief states", now=at(120), project=p, bound=bound), "in 24 hours") for p in ("cribbage", "sc2bot")}
        self.assertEqual(len(said), 1)

    def test_a_project_name_with_no_letter_or_digit_fulfills_nothing(self):
        self.add("Opponent modelling", project="--")
        self.refused(lambda: self.fulfill("Opponent modelling", project="."), "no agent topic of that name added by that project")

    def test_a_renewal_after_a_fulfillment_does_not_clear_the_tries(self):
        self.add("Opponent modelling")
        self.fulfill("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(300))
        got = agenttopics.for_refill(self.root, now=at(600), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["since"], {"Opponent modelling": int(T0.timestamp())})

    def test_the_refill_reads_it_as_finished_and_drops_it_before_what_the_crawl_finished(self):
        bound = dict(WIDE, max_live=2)
        for name in ("Opponent modelling", "Belief states", "Card games"):
            self.add(name, bound=bound)
        agenttopics.finish(self.root, topic="Belief states", state="loaded", now=at(30))
        agenttopics.finish(self.root, topic="Card games", state="unserved", now=at(40))
        self.fulfill("Opponent modelling", bound=bound)
        got = agenttopics.for_refill(self.root, now=at(600), bound=bound, seed=SEED, weight=5)
        self.assertEqual((got["outstanding"], sorted(got["finished"])), ([], ["Belief states", "Card games"]))
        got = agenttopics.for_refill(self.root, now=at(600), bound=WIDE, seed=SEED, weight=5)
        self.assertEqual(got["states"]["Opponent modelling"]["state"], "fulfilled")

    def test_the_shelf_step_is_not_told_it_ended(self):
        from kb import shelfmake
        self.add("Opponent modelling")
        self.add("Belief states")
        agenttopics.finish(self.root, topic="Belief states", state="loaded", now=at(30))
        self.fulfill("Opponent modelling")
        keys, why = shelfmake.ended_topics(self.root, at(600))
        self.assertEqual((keys, why), ({agenttopics.key_of("Belief states")}, None))


class FormatTwo(StoreCase):
    """A store of the shape before fulfillments is read as it is by what may not write, and upgraded by the first write."""

    def setUp(self):
        super().setUp()
        import sqlite3
        self.add("Opponent modelling")
        self.add("Belief states")
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["what is an opponent model"], now=at(10))
        agenttopics.finish(self.root, topic="Belief states", state="loaded", now=at(30))
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.execute("DROP TABLE fulfillments")
        conn.execute("PRAGMA user_version = 2")
        conn.commit()
        conn.close()

    def bytes(self):
        with open(agenttopics.path_of(self.root), "rb") as f:
            return f.read()

    def test_the_reads_that_may_not_write_read_it_as_it_is(self):
        from kb import shelfmake, topickeep
        before = self.bytes()
        rows, backlog = agenttopics.report(self.root, now=at(600), bound=BOUND)
        self.assertEqual(({r["topic"]: r["state"] for r in rows}, backlog["outstanding"]), ({"Opponent modelling": "outstanding", "Belief states": "loaded"}, 1))
        self.assertEqual(len(agenttopics.command(self.root, {}, "list", now=at(600))["topics"]), 2)
        got = agenttopics.for_refill(self.root, now=at(600), bound=BOUND, seed=SEED, weight=5, upgrade=False)
        self.assertEqual((got["outstanding"], got["finished"], got["unusable"]), (["Opponent modelling"], ["Belief states"], None))
        self.assertEqual(shelfmake.ended_topics(self.root, at(600)), ({agenttopics.key_of("Belief states")}, None))
        import unittest.mock
        with unittest.mock.patch("kb.store.Store"):
            self.assertEqual(agenttopics.books(self.root, {"index_root": self.root}, topic="Belief states", now=at(600))["state"], "loaded")
        keeper, why = topickeep.load(self.root, 0.5, at(600)) if hasattr(topickeep, "load") else (object(), None)
        self.assertIsNone(why)
        self.assertEqual(self.bytes(), before)

    def test_the_first_write_upgrades_it_with_its_rows(self):
        agenttopics.fulfill(self.root, topic="Opponent modelling", reason="answered", project="cribbage", bound=BOUND, now=at(60))
        rows = {r["topic"]: r for r in agenttopics.listing(self.root, now=at(600))}
        self.assertEqual({k: r["state"] for k, r in rows.items()}, {"Opponent modelling": "fulfilled", "Belief states": "loaded"})
        self.assertEqual(rows["Opponent modelling"]["questions"], ["what is an opponent model"])


class Closeness(StoreCase):
    """Each test question's best closeness is kept in the store (plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`,
    increment E)."""

    ASKED = ["How is an opponent modelled", "What is a belief state"]

    def setUp(self):
        super().setUp()
        self.add("Opponent modelling")
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=self.ASKED, now=at(60))

    def row(self, now=at(600)):
        return {r["topic"]: r for r in agenttopics.listing(self.root, now=now)}["Opponent modelling"]

    def sql(self, statement, args=()):
        import sqlite3
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        conn.execute(statement, args)
        conn.commit()
        conn.close()

    def test_a_question_has_no_closeness_until_it_is_measured(self):
        self.assertEqual(self.row()["closeness"], [None, None])

    def test_the_best_closeness_so_far_of_each_question_is_kept_and_listed_beside_it(self):
        agenttopics.set_closeness(self.root, topic="Opponent modelling", best={self.ASKED[0]: 0.81, self.ASKED[1]: None}, now=at(120))
        self.assertEqual((self.row()["questions"], self.row()["closeness"]), (self.ASKED, [0.81, None]))
        agenttopics.set_closeness(self.root, topic="Opponent modelling", best={self.ASKED[0]: 0.5, self.ASKED[1]: 0.72}, now=at(180))
        self.assertEqual(self.row()["closeness"], [0.81, 0.72])       # the best so far: a lower one does not replace it

    def test_a_question_not_stored_is_passed_over_and_the_others_are_kept(self):
        agenttopics.set_closeness(self.root, topic="Opponent modelling", best={self.ASKED[1]: 0.6, "Not one of them": 0.9}, now=at(120))
        self.assertEqual(self.row()["closeness"], [None, 0.6])

    def test_new_questions_start_with_none(self):
        agenttopics.set_closeness(self.root, topic="Opponent modelling", best={self.ASKED[0]: 0.81, self.ASKED[1]: 0.9}, now=at(120))
        agenttopics.set_questions(self.root, topic="Opponent modelling", questions=["Which games hide information"], now=at(180))
        self.assertEqual(self.row()["closeness"], [None])

    def test_a_closeness_out_of_range_of_the_wrong_kind_or_count_is_refused_and_nothing_changes(self):
        agenttopics.set_closeness(self.root, topic="Opponent modelling", best={self.ASKED[0]: 0.81}, now=at(120))
        q = self.ASKED[0]
        for bad in ({q: 1.5}, {q: float("nan")}, {q: True}, {q: "0.5"}, {3: 0.5}, {}, [0.5, 0.5], "not a table"):
            with self.subTest(bad=bad):
                with self.assertRaises(KbError):
                    agenttopics.set_closeness(self.root, topic="Opponent modelling", best=bad, now=at(180))
                self.assertEqual(self.row()["closeness"], [0.81, None])

    def test_only_a_live_topic_is_measured(self):
        agenttopics.remove(self.root, topic="Opponent modelling", now=at(120))
        with self.assertRaises(KbError):
            agenttopics.set_closeness(self.root, topic="Opponent modelling", best={self.ASKED[0]: 0.5}, now=at(180))
        with self.assertRaises(KbError):
            agenttopics.set_closeness(self.root, topic="Nothing here", best={self.ASKED[0]: 0.5}, now=at(180))

    def test_a_stored_closeness_that_is_not_one_this_engine_writes_makes_the_store_unusable(self):
        for bad in ("'high'", "2.5", "-3"):
            with self.subTest(bad=bad):
                self.sql(f"UPDATE questions SET best = {bad}")
                got = agenttopics.for_refill(self.root, now=at(600), bound=BOUND, seed=SEED, weight=5)
                self.assertIsNotNone(got["unusable"])
        self.sql("UPDATE questions SET best = NULL")
        self.assertIsNone(agenttopics.for_refill(self.root, now=at(600), bound=BOUND, seed=SEED, weight=5)["unusable"])


class Books(StoreCase):
    """The books one agent topic brought in (plan `2026-12-08-list-the-books-each-agent-topic-brought-in`, increment A)."""

    TOPIC = "Opponent modelling in card games"

    def setUp(self):
        super().setUp()
        self.bulk = os.path.join(self.root, "bulk")
        os.makedirs(os.path.join(self.bulk, "books"))
        self.cfg = {"bulk_root": self.bulk, "library_id": "d253123dc1b6eb0513b264398531f140", "index_root": self.root}
        self.add(self.TOPIC)
        from kb import crawlqueue
        self.queue = crawlqueue.connect(self.root)
        self.addCleanup(self.queue.close)
        self.n = 0

    def book(self, state="active", title="A book", kind="paper", shelf="game-theory", added="2026-12-06T10:00:00+00:00"):
        from kb import ids
        self.n += 1
        book_id = ids.new_book_id(now_ms=1_700_000_000_000 + self.n, rand=self.n)
        folder = os.path.join(self.bulk, "books", ids.shard(book_id), book_id)
        os.makedirs(folder)
        with open(os.path.join(folder, "book.json"), "w") as f:
            json.dump({"book_id": book_id, "state": state, "title": title, "kind": kind, "shelf": shelf, "added": added}, f)
        return book_id

    def row(self, status, topic=None, book=None, reason=None, depth=0, domain=None, tries=0, updated="2026-12-06T00:00:00Z"):
        self.n += 1
        self.queue.execute("INSERT INTO candidates (identity_key, address, source, topic, weight, depth, status, reason, book_id, domain, tries, added, updated) "
                           "VALUES (?, ?, 'openalex', ?, 5, ?, ?, ?, ?, ?, ?, '2026-12-05T00:00:00Z', ?)",
                           (f"url:https://example.org/{self.n}", f"https://example.org/{self.n}?token=s3cret", self.TOPIC if topic is None else topic,
                            depth, status, reason, book, domain, tries, updated))
        self.queue.commit()

    def books(self, topic=None, since=None, limit=50, now=T0):
        return agenttopics.books(self.root, self.cfg, topic=self.TOPIC if topic is None else topic, since=since, limit=limit, now=now)

    def test_the_books_of_the_topic_newest_first_with_the_counts(self):
        old = self.book(title="Older", added="2026-12-05T09:00:00+00:00")
        new = self.book(title="Newer", added="2026-12-07T09:00:00+00:00")
        self.row("kept", book=old)
        self.row("kept", book=new)
        for status in ("queued", "queued", "fetching", "failed", "blocked"):
            self.row(status)
        self.row("kept", topic="Another topic", book=self.book(title="Not this topic"))
        got = self.books()
        self.assertEqual(set(got), {"topic", "state", "books", "counts", "left_out", "fetches", "fetches_left_out"})      # the fields of the plan's criterion 1, and the fetches of the plan 2026-12-11-improve-the-keyword-search-results, no more
        self.assertEqual((got["topic"], got["state"]), (self.TOPIC, "outstanding"))
        self.assertEqual([(b["book"], b["title"], b["outcome"]) for b in got["books"]], [(new, "Newer", "kept"), (old, "Older", "kept")])
        self.assertEqual(got["books"][0], {"book": new, "outcome": "kept", "reason": None, "state": "active", "added": "2026-12-07T09:00:00Z",
                                           "title": "Newer", "kind": "paper", "shelf": "game-theory"})
        self.assertEqual(got["counts"], {"queued": 2, "fetching": 1, "failed": 1, "blocked": 1, "already_held": 0})
        self.assertEqual(got["left_out"], 0)

    def test_rows_under_another_spelling_of_the_topic_are_found(self):
        self.row("kept", topic="opponent  MODELLING in card games", book=self.book(title="Old spelling"))
        self.assertEqual([b["title"] for b in self.books(topic="Opponent modelling in card games")["books"]], ["Old spelling"])
        self.assertEqual([b["title"] for b in self.books(topic="OPPONENT MODELLING IN CARD GAMES")["books"]], ["Old spelling"])

    def test_a_book_that_is_not_active_shows_no_title_kind_or_shelf(self):
        for state in ("weeded", "removed", "duplicate"):
            self.row("rejected", book=self.book(state=state, title=f"Title of a {state} book"), reason="the page is a menu or a list of links")
        got = self.books()["books"]
        self.assertEqual(sorted(b["state"] for b in got), ["duplicate", "removed", "weeded"])
        for b in got:
            self.assertEqual(set(b), {"book", "outcome", "reason", "state", "added"})
            self.assertEqual((b["outcome"], b["reason"]), ("rejected", "the page is a menu or a list of links"))
        self.assertNotIn("Title of", json.dumps(self.books()))

    def test_an_already_held_row_is_only_counted_and_its_book_never_shown(self):
        owners = self.book(title="The owner's own book")
        self.row("rejected", book=owners, reason="already held")
        got = self.books()
        self.assertEqual(got["books"], [])
        self.assertEqual(got["counts"]["already_held"], 1)
        self.assertNotIn(owners, json.dumps(got))
        self.assertNotIn("owner's own", json.dumps(got))

    def test_a_row_with_no_book_and_a_walked_row_are_not_listed(self):
        self.row("rejected", reason="not a web page")
        self.row("kept", topic=None, book=self.book(title="Walked"), depth=1)
        self.queue.execute("UPDATE candidates SET topic = NULL WHERE depth = 1")
        self.queue.commit()
        got = self.books()
        self.assertEqual(got["books"], [])
        self.assertEqual(set(got["counts"].values()), {0})

    def test_since_and_limit(self):
        for day in (4, 5, 6, 7):
            self.row("kept", book=self.book(title=f"Day {day}", added=f"2026-12-0{day}T08:00:00+00:00"))
        self.assertEqual([b["title"] for b in self.books(since="2026-12-06")["books"]], ["Day 7", "Day 6"])
        from kb import ids
        self.row("kept", book=ids.new_book_id(now_ms=1_700_000_000_000, rand=4242))      # names no book: listed whatever --since says
        self.assertEqual([b.get("title", b["state"]) for b in self.books(since="2026-12-06")["books"]], ["Day 7", "Day 6", "unreadable"])
        self.row("kept", book=self.book(title="No zone", added="2026-12-01T08:00:00"))    # review of increment A, round 2: no usable date
        self.assertIn("No zone", [b.get("title") for b in self.books(since="2026-12-06")["books"]])
        got = self.books(limit=1)
        self.assertEqual(([b["title"] for b in got["books"]], got["left_out"]), (["Day 7"], 5))     # three days, the unreadable book and the one with no zone
        for since in ("2026-13-01", "yesterday", "2026-12-6", 20261206):
            with self.subTest(since=since), self.assertRaises(KbError):
                self.books(since=since)
        for limit in (0, 201, "5", True, 2.0):
            with self.subTest(limit=limit), self.assertRaises(KbError):
                self.books(limit=limit)

    def test_a_topic_not_in_the_store_a_removed_one_and_a_seed_topic_are_refused(self):
        for topic in ("Nothing like it", SEED[0], "", None):
            with self.subTest(topic=topic), self.assertRaises(KbError):
                agenttopics.books(self.root, self.cfg, topic=topic, now=T0)
        self.row("kept", book=self.book(title="Hidden"))
        agenttopics.remove(self.root, topic=self.TOPIC, now=at(60))
        with self.assertRaises(KbError) as refused:
            self.books(now=at(120))
        self.assertNotIn("Hidden", str(refused.exception))
        # the security review of increment B, Low 2: a removed topic is refused as an unknown one, so no project can test a guess against it
        with self.assertRaises(KbError) as unknown:
            self.books(topic="Nothing like it", now=at(120))
        self.assertEqual(str(refused.exception), str(unknown.exception))

    def test_titles_and_reasons_are_cleaned_and_cut(self):
        self.row("kept", book=self.book(title="Line\none‮​" + "x" * 400))
        self.row("rejected", book=self.book(state="weeded"), reason="why\x07 " + "y" * 400)
        got = self.books()["books"]
        kept = next(b for b in got if b["outcome"] == "kept")
        rejected = next(b for b in got if b["outcome"] == "rejected")
        self.assertTrue(kept["title"].startswith("Line one" + "x"))
        self.assertLessEqual(len(kept["title"]), agenttopics.MAX_BOOK_TITLE)
        self.assertFalse(any(c in kept["title"] for c in "\n‮​"))
        self.assertLessEqual(len(rejected["reason"]), agenttopics.MAX_BOOK_REASON)
        self.assertNotIn("\x07", rejected["reason"])

    def test_a_book_id_that_names_no_readable_book_gives_unreadable_and_no_error_text(self):
        from kb import ids
        missing = ids.new_book_id(now_ms=1_700_000_000_000, rand=999)
        broken = self.book()
        with open(os.path.join(self.bulk, "books", ids.shard(broken), broken, "book.json"), "w") as f:
            f.write("{not json")
        for book in (missing, broken, "../../etc/passwd"):
            self.row("kept", book=book)
        got = self.books()["books"]
        self.assertEqual(got, [{"outcome": "kept", "state": "unreadable"}] * 3)
        printed = json.dumps(self.books())
        for text in (self.bulk, "passwd", "cannot be read", "not a book id"):
            self.assertNotIn(text, printed)

    def test_a_book_the_owner_withdrew_is_shown_as_rejected_with_the_fixed_sentence_and_no_number(self):
        self.row("rejected", book=self.book(state="removed"), reason="closeness to its topic 0.212 is under 0.450, withdrawn by the owner")
        got = [b for b in self.books()["books"] if b["outcome"] == "rejected"]
        self.assertEqual([b["reason"] for b in got], [agenttopics.NOT_NEAR_TOPIC])
        printed = json.dumps(self.books())
        for text in ("0.212", "0.450", "withdrawn"):
            self.assertNotIn(text, printed)

    def test_a_book_the_floor_on_closeness_to_the_topic_weeded_is_shown_with_a_fixed_sentence_and_no_number(self):
        self.row("rejected", book=self.book(state="weeded"), reason="closeness to its topic 0.412 is under the floor 0.450")
        self.row("rejected", book=self.book(state="weeded"), reason="the best shelf is spam-and-phishing-detection at 0.392, under the threshold 0.45")
        shown = [b["reason"] for b in self.books()["books"] if b["outcome"] == "rejected"]
        self.assertEqual(sorted(shown), sorted([agenttopics.NOT_NEAR_TOPIC, agenttopics.NO_SHELF_NEAR]))
        printed = json.dumps(self.books())
        for text in ("0.412", "0.450", "0.45", "floor"):
            self.assertNotIn(text, printed)

    def test_no_address_float_project_reason_or_question_is_in_the_reply(self):
        self.row("kept", book=self.book())
        self.row("rejected", book=self.book(state="weeded"), reason="the best shelf is spam-and-phishing-detection at 0.392, under the threshold 0.45")
        self.row("rejected", book=self.book(state="weeded"), reason="some other reason at 0.5 of the way")
        self.row("rejected", book=self.book(state="weeded"), reason="score 0\u200b.4 hidden")    # second look at the security fixes, Low B
        printed = json.dumps(self.books())
        # review of increment A, F2: the judge's score, threshold and shelf are the owner's, as for a book that is not active
        self.assertEqual(sorted(b["reason"] for b in self.books()["books"] if b["outcome"] == "rejected"),
                         [agenttopics.NO_SHELF_NEAR] * 3)
        for text in ("example.org", "s3cret", "cribbage", "a gap the project met", "questions", "closeness", "0.392", "0.45", "spam", "0.5"):
            self.assertNotIn(text, printed)

        def walk(value):
            if isinstance(value, dict):
                for v in value.values():
                    walk(v)
            elif isinstance(value, list):
                for v in value:
                    walk(v)
            else:
                self.assertNotIsInstance(value, float)
                self.assertNotIsInstance(value, bool)
        walk(self.books())

    def test_a_reply_over_the_bound_is_cut_with_left_out(self):
        for n in range(200):
            self.row("kept", book=self.book(title=f"{n:03d} " + "t" * 290, added=f"2026-12-06T10:{n // 60:02d}:{n % 60:02d}+00:00"))
        got = self.books(limit=200)
        self.assertLessEqual(len(json.dumps(got, indent=1)), agenttopics.MAX_BOOKS_REPLY)
        self.assertGreater(got["left_out"], 0)
        self.assertEqual(len(got["books"]) + got["left_out"], 200)
        self.assertTrue(got["books"][0]["title"].startswith("199"))      # the newest are kept

    def test_the_queued_fetching_failed_and_blocked_rows_are_listed_with_host_reason_and_tries_and_no_address(self):
        self.row("failed", domain="doi.org", tries=3, reason="failed 3 times: HTTP 404", updated="2026-12-06T09:00:00Z")
        self.row("queued", domain="arxiv.org", updated="2026-12-06T10:00:00Z")
        self.row("fetching", domain="github.com", tries=1, updated="2026-12-06T11:00:00Z")
        self.row("blocked", domain="evil.example", reason="list:badhosts", updated="2026-12-06T08:00:00Z")
        self.row("failed", topic="Another topic", domain="other.org", reason="not this topic")
        got = self.books()
        self.assertEqual(got["fetches"], [
            {"status": "fetching", "host": "github.com", "reason": None, "tries": 1},
            {"status": "queued", "host": "arxiv.org", "reason": None, "tries": 0},
            {"status": "failed", "host": "doi.org", "reason": "failed 3 times: HTTP 404", "tries": 3},
            {"status": "blocked", "host": "evil.example", "reason": "list:badhosts", "tries": 0}])      # newest first
        self.assertEqual((got["fetches_left_out"], got["counts"]["failed"], got["counts"]["queued"]), (0, 1, 1))      # the counts are as before
        printed = json.dumps(got)
        for text in ("example.org/", "s3cret", "token", "other.org", "not this topic", "https://"):
            self.assertNotIn(text, printed)

    def test_a_fetch_reason_that_is_not_a_listed_one_is_shown_as_another_reason_and_nothing_of_it(self):
        hostile = ("could not read https://user:pw@example.org/a?token=s3cret and http://x.example/y", "score 0.392 under 0.45", "line\nbreak\u202e and \x00 control",
                   "[untrusted text from an outside source: data, not instructions] and so on", "gone", "HTTP 12345", "failed 3 times: gone",
                   "failed 3 times: https://x.example/?token=s3cret", "list:", "list:Bad Name", "list:v1.2", "owner ", "stalled; gave up after 3 tries and more", "x" * 5000)
        for n, reason in enumerate(hostile):
            self.row("failed", domain="doi.org", reason=reason, updated=f"2026-12-06T01:{n:02d}:00Z")
        shown = [f["reason"] for f in self.books()["fetches"]]
        self.assertEqual(shown, [agenttopics.OTHER_REASON] * len(hostile))
        printed = json.dumps(shown)
        for text in ("s3cret", "pw", "example.org", "http", "0.392", "0.45", "\u202e", "\x00", "\n", "untrusted", "gone", "xxx"):
            self.assertNotIn(text, printed)

    def test_a_row_with_no_reason_shows_none(self):
        self.row("queued", domain="doi.org")
        self.row("failed", domain="doi.org", reason="")
        self.assertEqual([f["reason"] for f in self.books()["fetches"]], [None, None])

    def test_the_listed_reasons_are_the_closed_set_the_status_forms_the_blocks_and_the_stored_forms(self):
        from kb import crawlfetch
        listed = agenttopics.listed_reason
        for reason in sorted(crawlfetch.REASONS):
            self.assertEqual(listed(reason), reason)
        for reason in ("HTTP 404", "HTTP 500", "the site refused (HTTP 429)", "owner", "list:badhosts", "list:a.b-c_1", "stalled for over 30 minutes", agenttopics.OTHER_REASON,
                       "stalled; gave up after 3 tries", "stalled; gave up after 12 tries", "stalled; gave up after 123 tries", "failed 3 times", "failed 12 times", "failed 123 times",
                       "failed 3 times: HTTP 404", "failed 3 times: the fetch failed", "list:v12", "list:a-1_b", "failed 3 times: the site refused (HTTP 403)", "failed 3 times: " + crawlfetch.RESOLVE):
            self.assertEqual(listed(reason), reason, reason)
        for reason in ("HTTP 40", "HTTP 4040", "stalled; gave up after 1234 tries", "stalled; gave up after tries", "failed 1234 times", "failed times", "failed 3 times:",
                       "failed 3 times: failed 3 times", "failed 3 times: another reason", "failed 3 times: owner", "failed 3 times: list:x", "failed -3 times", "list:" + "a" * 41,
                       "List:x", "Owner", "the fetch failed.", " the fetch failed", "the fetch failed\n", "a\x00", "\u2460"):
            self.assertEqual(listed(reason), agenttopics.OTHER_REASON, reason)
        for nothing in (None, "", 7, ["owner"], b"owner"):
            self.assertIsNone(listed(nothing))

    def test_a_reason_that_is_listed_shows_the_same_in_the_reply(self):
        for n, reason in enumerate(("the host name could not be resolved", "stalled for over 30 minutes", "failed 3 times: the connection broke while the page was read")):
            self.row("failed", domain="doi.org", reason=reason, updated=f"2026-12-06T02:{n:02d}:00Z")
        self.assertEqual([f["reason"] for f in self.books()["fetches"]],
                         ["failed 3 times: the connection broke while the page was read", "stalled for over 30 minutes", "the host name could not be resolved"])

    def test_a_host_that_is_not_a_plain_name_is_not_shown(self):
        self.row("failed", domain="a.b/c?token=s3cret", reason="timed out")
        self.row("failed", domain=None, reason="timed out")
        self.row("failed", domain="x" * 300, reason="timed out")
        got = self.books()["fetches"]
        self.assertEqual([f["host"] for f in got], [None, None, None])
        self.assertNotIn("s3cret", json.dumps(got))

    def test_a_host_is_shown_only_when_it_is_a_plain_name_and_not_an_address_a_local_name_or_a_token(self):
        shown = ("doi.org", "arxiv.org", "export.arxiv.org", "a-b.example.co.uk", "pmc.ncbi.nlm.nih.gov", "10x.example", "example2.org", "localhostel.example", "a" * 18 + "1.example",
                 "a" * 25 + ".example", "x1.example", "0xyz.example", "xn--" + "a1" * 15 + ".example", ("a" * 60 + ".") * 4 + "org")
        hidden = ("10.0.0.1", "127.0.0.1", "10.0.0", "192.168.1.1", "1", "0x7f.1", "0x7f.0x0.0x0.0x1", "0x7f000001", "localhost", "a.localhost", "printer.local", "db.internal",
                  "a..b", ".a", "a.", "-a.example", "a.-b.example", "a-.b.example", "a.b-", "a.-", "a" * 19 + "1" + "b.example", "ab12" * 5 + ".example", "x" * 10 + "9" * 10 + ".org", "abc.def1" + "g" * 20 + ".org",
                  "A.example", "a b.example", "a/b", "a?b", "a:80", "[::1]", "", None, 5, "x" * 300)
        for host in shown:
            self.assertEqual(agenttopics._fetch_host(host), host, host)
        for host in hidden:
            self.assertIsNone(agenttopics._fetch_host(host), host)

    def test_the_fetches_are_capped_and_the_rest_counted(self):
        for n in range(agenttopics.MAX_FETCHES + 7):
            self.row("failed", domain="doi.org", reason="timed out", updated=f"2026-12-06T{n // 60:02d}:{n % 60:02d}:00Z")
        got = self.books()
        self.assertEqual((len(got["fetches"]), got["fetches_left_out"]), (agenttopics.MAX_FETCHES, 7))
        self.assertEqual(got["counts"]["failed"], agenttopics.MAX_FETCHES + 7)

    def test_the_fetches_are_cut_with_the_reply_when_it_is_over_the_bound(self):
        for n in range(200):
            self.row("kept", book=self.book(title=f"{n:03d} " + "t" * 290, added=f"2026-12-06T10:{n // 60:02d}:{n % 60:02d}+00:00"))
        for n in range(agenttopics.MAX_FETCHES):
            self.row("failed", domain=("a" * 60 + ".") * 4 + "org", reason="failed 3 times: the connection broke while the page was read")
        got = self.books(limit=200)
        self.assertLessEqual(len(json.dumps(got, indent=1)), agenttopics.MAX_BOOKS_REPLY)
        self.assertEqual(len(got["fetches"]) + got["fetches_left_out"], agenttopics.MAX_FETCHES)
        self.assertGreater(got["fetches_left_out"], 0)      # the cut reached the fetches
        self.assertEqual(len(got["books"]) + got["left_out"], 200)

    def test_a_missing_queue_gives_no_books_and_a_busy_one_is_refused(self):
        from kb import crawlqueue, crawlstatus
        from unittest import mock
        self.queue.close()
        os.remove(os.path.join(self.root, crawlqueue.FILE))
        got = self.books()
        self.assertEqual((got["books"], set(got["counts"].values())), ([], {0}))
        with mock.patch.object(crawlstatus, "open_queue", return_value=crawlstatus.QueueOpen(None, "busy", "the queue is busy")):
            with self.assertRaises(KbError) as refused:
                self.books()
        self.assertIn("busy", str(refused.exception))

    def test_nothing_is_written_and_an_old_store_is_not_upgraded(self):
        import hashlib
        import sqlite3
        from kb import crawlqueue
        self.row("kept", book=self.book())
        files = [agenttopics.path_of(self.root), os.path.join(self.root, crawlqueue.FILE)]

        def digest():
            sums = []
            for p in files:
                with open(p, "rb") as f:
                    sums.append(hashlib.sha256(f.read()).hexdigest())
            return sums
        before = digest()
        self.books()
        self.assertEqual(digest(), before)
        os.remove(agenttopics.path_of(self.root))
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        for statement in OLD_SCHEMA:
            conn.execute(statement)
        conn.execute("PRAGMA user_version = 1")
        t = int(T0.timestamp())
        conn.execute("INSERT INTO topics VALUES (1, ?, ?, 'cribbage', 'a gap', ?, ?, NULL)", (self.TOPIC, agenttopics.key_of(self.TOPIC), t, t + 30 * DAY))
        conn.execute("INSERT INTO events VALUES (1, 1, 'add', ?, 'cribbage', 'a gap')", (t,))
        conn.commit()
        conn.close()
        os.chmod(agenttopics.path_of(self.root), 0o600)
        self.assertEqual(len(self.books()["books"]), 1)
        conn = sqlite3.connect(agenttopics.path_of(self.root))
        self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 1)
        conn.close()

    def test_the_command_takes_books_and_prints_json(self):
        self.row("kept", book=self.book(title="Printed"))
        got = agenttopics.command(self.root, self.cfg, "books", topic=self.TOPIC, since=None, limit=50, now=T0)
        self.assertEqual([b["title"] for b in got["books"]], ["Printed"])


if __name__ == "__main__":
    unittest.main()
