"""The store of crawl topics added by agents (`kb/agenttopics.py`; `docs/specs/crawl-topics.md`, plan
`2026-12-04-let-a-project-agent-add-crawl-topics-within-a-bound`, increment B). Every store here is made in a temporary folder."""

import datetime
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

from kb import KbError, agenttopics

DAY = 86400
T0 = datetime.datetime(2026, 12, 5, 12, 0, 0, tzinfo=datetime.timezone.utc)
BOUND = {"per_period": 3, "period_days": 7, "expiry_days": 30}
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
        wide = dict(BOUND, per_period=10)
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


class Limit(StoreCase):
    def test_an_add_over_the_limit_is_refused_with_the_next_allowed_time(self):
        for i in range(3):
            self.add(f"Topic number {i}", now=at(i * 3600))
        with self.assertRaises(KbError) as caught:
            self.add("One too many", now=at(4 * 3600))
        self.assertIn("2026-12-12T12:00:00Z", str(caught.exception))  # the first add plus seven days
        self.assertEqual(len(self.live(at(4 * 3600))), 3)

    def test_the_rolling_period_at_its_edge(self):
        for i in range(3):
            self.add(f"Topic number {i}")
        with self.assertRaises(KbError):
            self.add("Just inside", now=at(7 * DAY - 1))
        self.add("Exactly at the edge", now=at(7 * DAY))  # an add exactly a period old no longer counts
        self.assertIn("Exactly at the edge", self.live(at(7 * DAY)))

    def test_a_removal_frees_no_slot(self):
        for i in range(3):
            self.add(f"Topic number {i}")
        agenttopics.remove(self.root, topic="Topic number 0", now=at(60))
        with self.assertRaises(KbError):
            self.add("Another", now=at(120))

    def test_two_threads_racing_for_the_last_slot(self):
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


class Renew(StoreCase):
    def test_a_renew_counts_against_the_limit_and_moves_the_expiry(self):
        self.add("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(20 * DAY))
        self.assertIn("Opponent modelling", self.live(at(31 * DAY)))  # past the first expiry
        self.assertNotIn("Opponent modelling", self.live(at(50 * DAY)))  # past the new one (20 + 30 days)
        self.add("Second", now=at(20 * DAY))
        self.add("Third", now=at(20 * DAY + 60))  # the add of day 0 has left the period; the renew, Second and Third fill three slots
        with self.assertRaises(KbError):
            self.add("Fourth", now=at(20 * DAY + 120))

    def test_a_renew_takes_a_slot(self):
        self.add("A")
        self.add("B")
        agenttopics.renew(self.root, topic="A", bound=BOUND, now=at(60))
        with self.assertRaises(KbError):
            self.add("C", now=at(120))

    def test_a_second_renew_in_one_period_is_refused(self):
        self.add("Opponent modelling")
        agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(8 * DAY))
        with self.assertRaises(KbError) as caught:
            agenttopics.renew(self.root, topic="Opponent modelling", bound=BOUND, now=at(10 * DAY))
        self.assertIn("once a period", str(caught.exception))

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
                "bound = {'per_period': 100, 'period_days': 7, 'expiry_days': 30}\n"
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
        wide = dict(BOUND, per_period=20)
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
        self.add("A", now=at(31 * DAY + 60))  # expired; added again, which counts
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
                "bound = {'per_period': 3, 'period_days': 7, 'expiry_days': 30}\n"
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


class ForDay(StoreCase):
    """The crawl's strict reading of the store (increment C): the agent topics of a day."""

    MIDNIGHT = datetime.datetime(2026, 12, 6, 0, 0, 0, tzinfo=datetime.timezone.utc)   # the start of the day after T0

    def day(self, now, bound=BOUND, seed=SEED, weight=5):
        return agenttopics.for_day(self.root, now=now, bound=bound, seed=seed, weight=weight)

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
        self.assertEqual((got["topics"], got["dropped"], got["unusable"]), ([], [], None))
        self.assertFalse(os.path.exists(agenttopics.path_of(self.root)))

    def test_a_topic_added_today_is_in_the_list_of_tomorrow_and_not_of_today(self):
        self.add("Opponent modelling")
        self.assertEqual(self.used(at(60)), [])
        self.assertEqual(self.used(self.MIDNIGHT + datetime.timedelta(seconds=1)), ["Opponent modelling"])

    def test_the_list_is_the_same_all_day(self):
        self.add("Opponent modelling")
        tomorrow = self.MIDNIGHT + datetime.timedelta(hours=1)
        first = self.day(tomorrow)
        self.add("Card games", now=tomorrow + datetime.timedelta(minutes=5))
        later = self.day(tomorrow + datetime.timedelta(hours=10))
        self.assertEqual(first["topics"], later["topics"])
        self.assertEqual([t[0] for t in later["topics"]], ["Opponent modelling"])

    def test_the_topics_carry_the_plan_weight_and_the_agent_section(self):
        self.add("Opponent modelling")
        self.assertEqual(self.day(self.MIDNIGHT, weight=7)["topics"], [("Opponent modelling", 7, "agent")])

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

    def test_a_removed_topic_is_gone_from_the_next_day(self):
        self.add("Opponent modelling")
        tomorrow = self.MIDNIGHT + datetime.timedelta(hours=1)
        agenttopics.remove(self.root, topic="Opponent modelling", now=tomorrow)
        self.assertEqual(self.used(tomorrow + datetime.timedelta(minutes=1)), ["Opponent modelling"])   # the day's list stays
        self.assertEqual(self.used(tomorrow + datetime.timedelta(days=1)), [])

    def test_a_row_with_no_add_is_dropped_and_noted(self):
        self.add("Opponent modelling")
        self.sql("INSERT INTO topics (topic, key, project, reason, added, expires, removed) VALUES ('Card games', 'cardgames', 'p', 'r', ?, ?, NULL)",
                 (int(T0.timestamp()), int(T0.timestamp()) + 30 * DAY))
        got = self.day(at(2 * DAY))
        self.assertEqual([t[0] for t in got["topics"]], ["Opponent modelling"])
        self.assertEqual(got["dropped"], [{"id": 2, "reason": "has no add"}])

    def test_a_lower_limit_in_the_plan_drops_topics_added_within_the_old_one(self):
        for n in range(3):
            self.add(f"Topic {n}", now=at(n))
        got = self.day(at(2 * DAY), bound=dict(BOUND, per_period=2))
        self.assertEqual([t[0] for t in got["topics"]], ["Topic 0", "Topic 1"])
        self.assertEqual(len(got["dropped"]), 1)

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

    def test_entries_over_the_limit_are_dropped(self):
        for n in range(3):
            self.add(f"Topic {n}", now=at(n))
        for n in range(3, 5):  # written by other means, past the limit of 3 in 7 days
            self.sql("INSERT INTO topics (topic, key, project, reason, added, expires, removed) VALUES (?, ?, 'p', 'r', ?, ?, NULL)",
                     (f"Topic {n}", agenttopics.key_of(f"Topic {n}"), int(T0.timestamp()) + n, int(T0.timestamp()) + 30 * DAY))
            self.sql("INSERT INTO events (topic_id, kind, at, project, reason) VALUES (?, 'add', ?, 'p', 'r')", (n + 1, int(T0.timestamp()) + n))
        got = self.day(at(2 * DAY))
        self.assertEqual([t[0] for t in got["topics"]], ["Topic 0", "Topic 1", "Topic 2"])
        self.assertEqual(len(got["dropped"]), 2)

    def test_a_renewal_over_the_limit_does_not_extend(self):
        self.add("Opponent modelling")
        self.sql("INSERT INTO events (topic_id, kind, at, project, reason) VALUES (1, 'renew', ?, 'p', 'r')", (int(T0.timestamp()) + DAY,))
        later = at(30 * DAY + DAY // 2)   # a day that starts past the add's expiry and before the renewal's
        self.assertEqual(self.used(later), ["Opponent modelling"])          # 2 in 7 days is within a limit of 3
        got = self.day(later, bound=dict(BOUND, per_period=1))               # at 1 in 7 days the renewal is over it
        self.assertEqual(got["topics"], [])
        self.assertEqual(len(got["dropped"]), 1)

    def test_an_event_after_now_is_dropped(self):
        self.add("Opponent modelling")
        self.sql("UPDATE events SET at = ?", (int(T0.timestamp()) + 400 * DAY,))
        got = self.day(at(2 * DAY))
        self.assertEqual(got["topics"], [])
        self.assertEqual(len(got["dropped"]), 1)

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
        got = agenttopics.for_day(self.root, now=at(2 * DAY), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["topics"], [])
        self.assertIsInstance(got["unusable"], str)

    def test_a_store_others_can_write_is_not_used(self):
        self.add("Opponent modelling")
        os.chmod(agenttopics.path_of(self.root), 0o666)
        got = agenttopics.for_day(self.root, now=at(2 * DAY), bound=BOUND, seed=SEED, weight=5)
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
        got = agenttopics.for_day(self.root, now=at(2 * DAY), bound=BOUND, seed=SEED, weight=5)
        self.assertEqual(got["topics"], [])
        self.assertEqual(got["dropped"], [{"id": 1, "reason": "has no add"}])


if __name__ == "__main__":
    unittest.main()
