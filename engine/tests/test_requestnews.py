"""What a project learns of its requests (`kb/requestnews.py`; `docs/specs/crawl-topics.md`, "What a project learns of its requests";
plan `2026-12-21-tell-a-project-what-became-of-its-requests`, increment A). Every store here is made in a temporary folder."""

import datetime
import json
import os
import sqlite3
import stat
import tempfile
import unittest
from contextlib import closing
from unittest import mock

from kb import KbError, agenttopics, agentworks, ids, requestnews

T0 = datetime.datetime(2026, 12, 21, 12, 0, 0, tzinfo=datetime.timezone.utc)
DAY = 86400
TOPICS = {"expiry_days": 30, "backlog_days": 3, "start_rate": 100, "rate_window_days": 14, "max_outstanding": 100, "max_per_project": 100,
          "max_live": 100}
WORKS = {"requests_per_day": 100, "request_lookups_per_day": 100, "requests_open": 100}
SEED = ["Control theory"]


def at(seconds):
    return T0 + datetime.timedelta(seconds=seconds)


def stamp(seconds):
    return at(seconds).strftime("%Y-%m-%dT%H:%M:%SZ")


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, "crawl"))
        self.bulk = os.path.join(self.root, "bulk")
        os.makedirs(os.path.join(self.bulk, "books"))
        self.cfg = {"bulk_root": self.bulk, "library_id": "d253123dc1b6eb0513b264398531f140", "index_root": self.root}
        self.n = 0
        self.queue = None

    # the two request stores, written through their own functions
    def topic(self, text, t, project="cribbage"):
        agenttopics.add(self.root, topic=text, reason="a gap", project=project, seed=SEED, bound=TOPICS, now=at(t))

    def finish(self, text, state, t):
        agenttopics.finish(self.root, topic=text, state=state, now=at(t))

    def paper(self, value, t, project="cribbage", kind="arxiv"):
        return agentworks.add(self.root, kind=kind, value=value, reason="the method", project=project, bound=WORKS, now=at(t))["id"]

    def end(self, ident, t, reason=None, book=None):
        agentworks.finish(self.root, request=ident, now=at(t), reason=reason, book=book)

    # books a topic brought in: a book folder and a queue row
    def book(self, text, added, state="active", outcome="kept"):
        from kb import crawlqueue
        if self.queue is None:
            self.queue = crawlqueue.connect(self.root)
            self.addCleanup(self.queue.close)
        self.n += 1
        book_id = ids.new_book_id(now_ms=1_700_000_000_000 + self.n, rand=self.n)
        folder = os.path.join(self.bulk, "books", ids.shard(book_id), book_id)
        os.makedirs(folder)
        with open(os.path.join(folder, "book.json"), "w") as f:
            json.dump({"book_id": book_id, "state": state, "title": f"Book {self.n}", "kind": "paper", "shelf": "games",
                       "added": added}, f)
        self.queue.execute("INSERT INTO candidates (identity_key, address, source, topic, weight, depth, status, reason, book_id, domain, tries, added, updated) "
                           "VALUES (?, ?, 'openalex', ?, 5, 0, ?, NULL, ?, NULL, 0, '2026-12-05T00:00:00Z', '2026-12-05T00:00:00Z')",
                           (f"url:https://example.org/{self.n}", f"https://example.org/{self.n}", text, outcome, book_id))
        self.queue.commit()
        return book_id

    def news(self, t, project="cribbage"):
        return requestnews.news(self.root, self.cfg, project=project, now=at(t))

    def seen(self, cursor, t, project="cribbage"):
        return requestnews.seen(self.root, project=project, cursor=cursor, now=at(t))

    def all_pages(self, t, project="cribbage"):
        """Every change, paging by the cursor, and the last reply."""
        got = []
        for _ in range(200):
            reply = self.news(t, project)
            got.extend(reply["changes"])
            self.seen(reply["cursor"], t, project)
            if not reply["more"]:
                return got, reply
        self.fail("the pages did not end")


class Window(Case):
    def test_a_finish_inside_the_window_is_listed_and_the_reply_says_its_window(self):
        self.topic("Opponent modelling", 0)
        self.finish("Opponent modelling", "loaded", 100)
        reply = self.news(1000)
        self.assertEqual(reply["read_to"], stamp(700))
        self.assertEqual(reply["from"], stamp(1000 - 300 - 30 * DAY))
        self.assertEqual([(c["kind"], c["topic"], c["state"], c["at"]) for c in reply["changes"]],
                         [("topic", "Opponent modelling", "loaded", stamp(100))])
        self.assertFalse(reply["more"])
        self.assertEqual(reply["cursor"], stamp(700))

    def test_the_edges_of_the_window(self):
        self.topic("At the look", 0)
        self.topic("At read to", 0)
        self.finish("At the look", "loaded", 50)
        self.seen(stamp(50), 400)                               # the look is the second of the first finish
        self.finish("At read to", "unserved", 100)
        reply = self.news(400)                                  # read_to is 100 exactly
        self.assertEqual(reply["read_to"], stamp(100))
        self.assertEqual([c["topic"] for c in reply["changes"]], ["At read to"])

    def test_an_expiry_inside_the_window_is_listed(self):
        self.topic("Short lived", 0)
        expires = 30 * DAY
        reply = self.news(expires + 1000)
        self.assertIn(("Short lived", "expired", stamp(expires)), [(c["topic"], c["state"], c["at"]) for c in reply["changes"]])

    def test_an_event_of_the_last_five_minutes_waits_for_a_later_reply(self):
        self.topic("Late", 0)
        self.finish("Late", "loaded", 900)
        self.assertEqual(self.news(1000)["changes"], [])        # 900 is after read_to, 700
        self.assertEqual([c["topic"] for c in self.news(1300)["changes"]], ["Late"])

    def test_an_event_written_while_the_stores_are_read_comes_in_the_next_reply(self):
        ident = self.paper("2101.00001", 0)
        real = agentworks.listing

        def finish_during_the_read(*args, **kwargs):
            if not finish_during_the_read.done:
                finish_during_the_read.done = True
                self.end(ident, 1000, reason="no open copy")    # stamped at the clock of the read, the second read_to was fixed in
            return real(*args, **kwargs)
        finish_during_the_read.done = False
        with mock.patch.object(agentworks, "listing", finish_during_the_read):
            first = self.news(1000)
        self.assertEqual(first["changes"], [])
        self.seen(first["cursor"], 1000)
        second = self.news(1400)
        self.assertEqual([(c["kind"], c["state"], c["why"]) for c in second["changes"]], [("paper", "ended", "no open copy")])

    def test_a_request_that_finishes_after_its_store_was_read_comes_later(self):
        ident = self.paper("2101.00011", 0)
        real = agentworks.listing

        def finish_after_the_read(*args, **kwargs):
            got = real(*args, **kwargs)
            if not finish_after_the_read.done:
                finish_after_the_read.done = True
                self.end(ident, 1000, book="01M8DYG0C1NWWRWG5VZNPX8Z4E")   # in the second of the clock when read_to was fixed
            return got
        finish_after_the_read.done = False
        with mock.patch.object(agentworks, "listing", finish_after_the_read):
            first = self.news(1000)
        self.assertEqual(first["changes"], [])
        self.seen(first["cursor"], 1000)
        self.assertEqual([c["state"] for c in self.news(1300)["changes"]], ["available"])

    def test_a_project_with_no_look_and_one_with_an_old_look_see_thirty_days(self):
        self.topic("Old", 0)
        self.finish("Old", "loaded", 10)
        self.assertEqual(len(self.news(1000)["changes"]), 1)
        self.assertEqual([c["state"] for c in self.news(31 * DAY)["changes"]], ["expired"])   # the finish, at 10, is too old
        self.seen(stamp(500), 1000)
        reply = self.news(181 * DAY + 2000)                                 # the look is more than 180 days old
        self.assertEqual(reply["from"], stamp(181 * DAY + 2000 - 300 - 30 * DAY))


class WhatIsListed(Case):
    def test_a_paper_that_arrived_and_one_that_ended(self):
        got = self.paper("2101.00001", 0)
        lost = self.paper("2101.00002", 0)
        self.end(got, 100, book="01M8DYG0C1NWWRWG5VZNPX8Z4E")
        self.end(lost, 200, reason="no open copy")
        changes = self.news(1000)["changes"]
        self.assertEqual([(c["kind"], c["by"], c["asked"], c["state"], c.get("book"), c.get("why")) for c in changes],
                         [("paper", "arxiv", "2101.00001", "available", "01M8DYG0C1NWWRWG5VZNPX8Z4E", None),
                          ("paper", "arxiv", "2101.00002", "ended", None, "no open copy")])

    def test_a_request_the_owner_linked_after_it_ended_is_news_again(self):
        # plan 2026-12-28-let-the-owner-link-a-paper-filed-by-hand-to-its-request, Increment A
        from engine.tests.test_agentworks import Library
        lost = self.paper("2101.00002", 0)
        self.end(lost, 200, reason="the file could not be used")
        reply = self.news(1000)
        self.assertEqual([(c["state"], c.get("why")) for c in reply["changes"]], [("ended", "the file could not be used")])
        self.seen(reply["cursor"], 1000)
        library = Library(os.path.join(self.root, "library"))
        book = library.put("01MAWK9JN5PGKGWCCZC9WPKNKN")
        agentworks.link(self.root, request=lost, book=book, now=at(2000), store=library)
        self.assertEqual(self.news(2000 + 299)["changes"], [])            # within the five minutes before the clock: not yet
        changes = self.news(2000 + 300)["changes"]
        self.assertEqual([(c["kind"], c["asked"], c["state"], c.get("book"), c.get("why")) for c in changes],
                         [("paper", "2101.00002", "available", book, None)])

    def test_what_the_owner_removed_is_not_listed_and_its_text_never_shown(self):
        ident = self.paper("2101.00003", 0)
        self.end(ident, 100, reason="no open copy")
        agentworks.remove(self.root, request=ident, now=at(150))
        self.topic("Something private", 0)
        self.finish("Something private", "loaded", 100)
        agenttopics.remove(self.root, topic="Something private", now=at(150))
        reply = self.news(1000)
        self.assertEqual(reply["changes"], [])
        self.assertNotIn("Something private", json.dumps(reply))
        self.assertNotIn("2101.00003", json.dumps(reply))

    def test_a_fulfilled_topic_is_not_listed(self):
        self.topic("Done by the agent", 0)
        agenttopics.fulfill(self.root, topic="Done by the agent", reason="found it", project="cribbage", bound=TOPICS, now=at(100))
        self.assertEqual(self.news(1000)["changes"], [])
        self.assertEqual(self.news(30 * DAY + 1000)["changes"], [])        # nor its expiry

    def test_open_requests_and_outstanding_topics_are_counted_not_listed(self):
        self.topic("Still waiting", 0)
        self.paper("2101.00004", 0)
        reply = self.news(1000)
        self.assertEqual(reply["changes"], [])
        self.assertEqual(reply["open"], {"topics": 1, "papers": 1})

    def test_another_projects_requests_never_appear(self):
        self.topic("Theirs", 0, project="sc2bot")
        self.finish("Theirs", "loaded", 100)
        self.end(self.paper("2101.00005", 0, project="sc2bot"), 100, reason="no open copy")
        reply = self.news(1000)
        self.assertEqual(reply["changes"], [])
        self.assertEqual(reply["open"], {"topics": 0, "papers": 0})
        self.assertNotIn("Theirs", json.dumps(reply))
        self.assertEqual(len(self.news(1000, project="SC2 Bot")["changes"]), 2)    # one project in any spelling


class Books(Case):
    def test_kept_active_books_inside_the_window_are_counted(self):
        self.topic("Opponent modelling", 0)
        self.book("Opponent modelling", stamp(100).replace("Z", "+00:00"))
        self.book("Opponent modelling", stamp(200).replace("Z", "+00:00"))
        self.book("Opponent modelling", stamp(-40 * DAY).replace("Z", "+00:00"))                        # before the window
        self.book("Opponent modelling", stamp(150).replace("Z", "+00:00"), state="weeded", outcome="rejected")
        self.book("Opponent modelling", "not a date")
        reply = self.news(1000)
        self.assertEqual(reply["live"], [{"topic": "Opponent modelling", "books": 2, "at_least": False, "busy": False, "not_read": False}])
        self.assertEqual(reply["books_not_read"], 0)

    def test_a_kept_book_that_was_weeded_and_an_active_rejected_book_are_not_counted(self):
        self.topic("Opponent modelling", 0)
        self.book("Opponent modelling", stamp(100).replace("Z", "+00:00"), state="weeded", outcome="kept")
        self.book("Opponent modelling", stamp(100).replace("Z", "+00:00"), state="active", outcome="rejected")
        self.assertEqual(self.news(1000)["live"][0]["books"], 0)

    def test_books_are_counted_from_the_look_to_the_second(self):
        self.topic("Opponent modelling", 0)
        self.book("Opponent modelling", stamp(400).replace("Z", "+00:00"))       # the same day as the look, before it
        self.book("Opponent modelling", stamp(500).replace("Z", "+00:00"))       # at it
        self.book("Opponent modelling", stamp(600).replace("Z", "+00:00"))       # after it
        self.seen(stamp(500), 1000)
        self.assertEqual(self.news(1000)["live"][0]["books"], 1)

    def test_a_topic_with_more_books_than_one_read_says_at_least(self):
        self.topic("Opponent modelling", 0)
        with mock.patch.object(agenttopics, "books", return_value={"books": [], "left_out": 3}):
            self.assertTrue(self.news(1000)["live"][0]["at_least"])

    def test_a_topic_with_a_change_is_counted_before_live_topics_with_none(self):
        for i in range(32):
            self.topic(f"Quiet topic {i}", i)
        self.topic("Just loaded", 50)
        self.finish("Just loaded", "loaded", 100)
        with mock.patch.object(agenttopics, "books", return_value={"books": [], "left_out": 0}):
            reply = self.news(1000)
        change = [c for c in reply["changes"] if c["topic"] == "Just loaded"][0]
        self.assertEqual((change["books"], change["not_read"]), (0, False))
        self.assertEqual(reply["books_not_read"], 3)

    def test_a_listed_topic_carries_its_count(self):
        self.topic("Opponent modelling", 0)
        self.book("Opponent modelling", stamp(100).replace("Z", "+00:00"))
        self.finish("Opponent modelling", "loaded", 200)
        change = self.news(1000)["changes"][0]
        self.assertEqual((change["books"], change["at_least"], change["busy"], change["not_read"]), (1, False, False, False))

    def test_a_busy_queue_marks_the_topic_and_the_rest_stands(self):
        self.topic("Opponent modelling", 0)
        self.end(self.paper("2101.00006", 0), 100, reason="no open copy")
        with mock.patch.object(agenttopics, "books", side_effect=KbError("the crawl queue is busy: try again in a minute")):
            reply = self.news(1000)
        self.assertEqual(reply["live"], [{"topic": "Opponent modelling", "books": None, "at_least": False, "busy": True, "not_read": False}])
        self.assertEqual(len(reply["changes"]), 1)

    def test_an_unreadable_queue_marks_that_topic_unavailable_and_the_rest_stands(self):
        self.topic("Opponent modelling", 0)
        self.end(self.paper("2101.00006", 0), 100, reason="no open copy")
        with mock.patch.object(agenttopics, "books", side_effect=KbError("the crawl queue cannot be read")):
            reply = self.news(1000)
        self.assertEqual(reply["live"], [{"topic": "Opponent modelling", "books": "unavailable", "at_least": False, "busy": False, "not_read": False}])
        self.assertEqual(len(reply["changes"]), 1)

    def test_a_topic_removed_during_the_read_is_unavailable_and_the_others_are_counted(self):
        self.topic("Opponent modelling", 0)
        self.topic("Pegging play", 1)

        def books(index_root, cfg, *, topic, **kw):
            if topic == "Opponent modelling":
                raise KbError("there is no agent topic of that name")
            return {"books": [], "left_out": 0}

        with mock.patch.object(agenttopics, "books", side_effect=books):
            reply = self.news(1000)
        got = {t["topic"]: t["books"] for t in reply["live"]}
        self.assertEqual(got, {"Opponent modelling": "unavailable", "Pegging play": 0})

    def test_another_error_of_the_count_still_fails_the_reply(self):
        self.topic("Opponent modelling", 0)
        with mock.patch.object(agenttopics, "books", side_effect=KbError("since is a date, YYYY-MM-DD")), self.assertRaises(KbError):
            self.news(1000)

    def test_past_thirty_topics_the_counts_are_not_read(self):
        for i in range(32):
            self.topic(f"Topic number {i}", i)
        with mock.patch.object(agenttopics, "books", return_value={"books": [], "left_out": 0}) as books:
            reply = self.news(1000)
        self.assertEqual(books.call_count, 30)
        self.assertEqual(sum(1 for t in reply["live"] if t["not_read"]), 2)
        self.assertEqual(reply["books_not_read"], 2)
        self.assertTrue(all(t["books"] is None for t in reply["live"] if t["not_read"]))


class Paging(Case):
    def test_more_than_fifty_changes_are_paged_each_listed_once(self):
        for i in range(120):
            self.end(self.paper(f"2101.{i:05d}", 0), 10 + i // 7, reason="no open copy")    # several in each second
        first = self.news(1000)
        self.assertEqual(len(first["changes"]), 50)
        self.assertTrue(first["more"])
        self.assertIn("/work:", first["cursor"])
        got, last = self.all_pages(1000)
        self.assertEqual(len(got), 120)
        self.assertEqual(len({c["key"] for c in got}), 120)
        self.assertFalse(last["more"])

    def test_the_longest_titles_stay_within_the_budget_and_page_through(self):
        title = "\u00fc" * 245      # near the longest title the engine takes (its search address, `MAX_SEARCH`), and printed escaped, six characters a letter
        for i in range(50):
            self.end(self.paper(f"{title} {i:03d}", 0, kind="title"), 100, reason="no open copy")    # all in one second
        first = self.news(1000)
        self.assertLessEqual(len(json.dumps(first, indent=1)), requestnews.BUDGET)
        self.assertTrue(first["more"])
        self.assertLess(len(first["changes"]), 50)                    # the budget, not the count, cut it
        got, _last = self.all_pages(1000)
        self.assertEqual(len(got), 50)
        self.assertEqual(len({c["key"] for c in got}), 50)

    def test_more_changes_in_one_second_than_a_reply_holds_by_count(self):
        for i in range(120):
            self.end(self.paper(f"2101.2{i:04d}", 0), 100, reason="no open copy")             # all in one second
        first = self.news(1000)
        self.assertEqual((len(first["changes"]), first["more"]), (50, True))
        got, last = self.all_pages(1000)
        self.assertEqual((len(got), len({c["key"] for c in got}), last["more"]), (120, 120, False))

    def test_the_longest_titles_the_engine_takes(self):
        title = "\u00fc" * 248          # with two digits, 1,490 characters percent-encoded: ten under `MAX_SEARCH`, as near as fifty titles go
        with self.assertRaises(KbError):
            self.paper("\u00fc" * 251, 0, kind="title")                                       # one more letter is refused
        for i in range(50):
            self.end(self.paper(f"{title}{i:02d}", 0, kind="title"), 100, reason="no open copy")
        first = self.news(1000)
        self.assertLessEqual(len(json.dumps(first, indent=1)), requestnews.BUDGET)
        got, _last = self.all_pages(1000)
        self.assertEqual(len({c["key"] for c in got}), 50)

    def test_many_long_live_topics_stay_within_the_budget(self):
        for i in range(40):
            self.topic("\u00fc" * 290 + f" {i:02d}", i)                                     # printed escaped: about 1,750 characters each
        reply = self.news(1000)
        self.assertLessEqual(len(json.dumps(reply, indent=1)), requestnews.BUDGET)
        self.assertFalse(reply["more"])
        self.assertGreater(reply["live_left_out"], 0)
        self.assertEqual(len(reply["live"]) + reply["live_left_out"], 40)

    def test_the_keys_of_topic_changes_are_built_from_the_topic_key(self):
        self.topic("Opponent  Modelling, in Cards", 0)
        self.topic("Short lived", 0)
        self.finish("Opponent  Modelling, in Cards", "loaded", 1000)          # inside the window read 30 days on
        keys = {c["key"] for c in self.news(30 * DAY + 1000)["changes"]}
        self.assertEqual(keys, {"topic:loaded:" + agenttopics.key_of("Opponent  Modelling, in Cards"), "expiry:shortlived",
                                "expiry:" + agenttopics.key_of("Opponent  Modelling, in Cards")})

    def test_a_cursor_on_a_topic_with_a_long_key_is_taken(self):
        text = ("\uac03" * 4 + " ") * 60                    # Hangul syllables, each three letters in the key
        self.topic(text.strip(), 0)
        self.finish(text.strip(), "unserved", 100)
        change = self.news(1000)["changes"][0]
        self.assertGreater(len(change["key"]), 600)
        self.assertEqual(self.seen(f"{change['at']}/{change['key']}", 1000)["project"], "cribbage")

    def test_a_topic_whose_key_does_not_fold_to_itself_is_paged_through(self):
        # plan 2026-12-21-tell-a-project-what-became-of-its-requests, increment C: the security look at increment B, M1
        odd = "Game theory \u05b4\u309b search"
        key = agenttopics.key_of(odd)
        self.assertNotEqual(agenttopics.key_of(key), key)          # the case: folding the key again changes it
        self.topic(odd, 0)
        self.finish(odd, "unserved", 100)
        [change] = [c for c in self.news(1000)["changes"] if c["kind"] == "topic"]
        self.assertEqual(change["key"], "topic:unserved:" + key)
        self.seen(f"{change['at']}/{change['key']}", 1000)
        self.assertEqual(self.news(1000)["changes"], [])
        # the cut of a reply falling on such a change: 49 paper ends before it, so it is the 50th, and 10 after it
        for i in range(49):
            self.end(self.paper(f"2101.3{i:04d}", 0), 199, reason="no open copy")
        self.topic(odd + " again", 0)
        self.finish(odd + " again", "loaded", 200)
        for i in range(10):
            self.end(self.paper(f"2101.4{i:04d}", 0), 201, reason="no open copy")
        first = self.news(1000)
        self.assertTrue(first["more"])
        self.assertEqual(first["changes"][-1]["kind"], "topic")
        got, last = self.all_pages(1000)
        self.assertEqual((len(got), len({c["key"] for c in got})), (60, 60))
        self.assertFalse(last["more"])

    def test_a_cherokee_topic_is_paged_through(self):
        # increment C, the second security look: case folding maps Cherokee to its capitals, so a key can hold capital letters
        cherokee = "\u13e3\u13b3\u13a9 syllabary"
        key = agenttopics.key_of(cherokee)
        self.assertTrue(any(c.isupper() for c in key))
        for i in range(49):
            self.end(self.paper(f"2101.5{i:04d}", 0), 199, reason="no open copy")
        self.topic(cherokee, 0)
        self.finish(cherokee, "loaded", 200)
        for i in range(10):
            self.end(self.paper(f"2101.6{i:04d}", 0), 201, reason="no open copy")
        first = self.news(1000)
        self.assertTrue(first["more"])
        self.assertEqual(first["changes"][-1]["key"], "topic:loaded:" + key)
        got, last = self.all_pages(1000)
        self.assertEqual((len(got), len({c["key"] for c in got})), (60, 60))
        self.assertFalse(last["more"])

    def test_every_character_of_a_key_the_engine_makes_passes_the_check(self):
        # every code point, alone and between two marks that folding leaves out of canonical order
        bad = set()
        for o in range(0x110000):
            if 0xD800 <= o <= 0xDFFF:
                continue
            c = chr(o)
            for topic in (c, "x" + c, "x\u05b4" + c + "\u309b"):
                for k in agenttopics.key_of(topic):
                    if not requestnews._key_letter(k):
                        try:
                            agenttopics.check_topic(topic)
                        except KbError:
                            continue
                        bad.add((hex(o), hex(ord(k))))
        self.assertEqual(sorted(bad)[:20], [])

    def test_a_key_with_a_character_no_key_holds_is_refused_at_seen_and_in_the_store(self):
        for rest in ("a b", "a:b", "a/b", "Ab", "e\u0301", "a\u3164b", "a\ufe0fb", "a" * (requestnews.MAX_TOPIC_KEY + 1)):
            with self.subTest(rest=ascii(rest)[:30]):
                self.assertFalse(requestnews._is_key("expiry:" + rest))
                with self.assertRaises(KbError):
                    self.seen(stamp(500) + "/expiry:" + rest, 1000)
        self.seen(stamp(500), 1000)                                      # a store of looks with one row, then one planted with a bad key
        with closing(sqlite3.connect(os.path.join(self.root, "crawl", "request-looks.sqlite"))) as conn:
            conn.execute("UPDATE looks SET after = ?", ("expiry:a b",))
            conn.commit()
        with self.assertRaises(KbError) as caught:
            self.news(1000)
        self.assertIn("not one this engine writes", str(caught.exception))

    def test_changes_of_one_second_order_the_same_on_every_read(self):
        for i in range(5):
            self.end(self.paper(f"2101.1{i:04d}", 0), 100, reason="no open copy")
        keys = [c["key"] for c in self.news(1000)["changes"]]
        self.assertEqual(keys, sorted(keys))
        self.assertEqual(keys, [c["key"] for c in self.news(1000)["changes"]])
        self.assertTrue(all(k.startswith("work:") for k in keys))


class Looks(Case):
    def path(self):
        return os.path.join(self.root, "crawl", "request-looks.sqlite")

    def test_without_seen_nothing_is_made(self):
        self.news(1000)
        self.assertFalse(os.path.lexists(self.path()))

    def test_seen_records_the_look_with_mode_600(self):
        self.topic("Opponent modelling", 0)
        self.finish("Opponent modelling", "loaded", 100)
        self.seen(self.news(1000)["cursor"], 1000)
        self.assertEqual(stat.S_IMODE(os.stat(self.path()).st_mode), 0o600)
        self.assertEqual(self.news(1000)["changes"], [])

    def test_seen_refuses_a_bad_cursor(self):
        self.seen(stamp(500), 1000)
        for cursor, words in ((stamp(900), "not yet shown"), (stamp(400), "already seen"), (stamp(500), "already seen"),
                              ("yesterday", "is a cursor"), (stamp(100) + "/nothing:1", "is a cursor")):
            with self.assertRaises(KbError) as caught:
                self.seen(cursor, 1000)
            self.assertIn(words, str(caught.exception))

    def test_the_store_refuses_a_link(self):
        os.symlink(os.path.join(self.root, "elsewhere"), self.path())
        with self.assertRaises(KbError) as caught:
            self.seen(stamp(500), 1000)
        self.assertIn("link", str(caught.exception))

    def test_a_cursor_older_than_the_keep_is_refused_and_the_store_stays_usable(self):
        self.seen(stamp(500), 1000, project="honest")
        for cursor in ("1969-12-31T23:59:59Z", "0001-01-01T00:00:00Z", stamp(1000 - 181 * DAY)):
            with self.assertRaises(KbError) as caught:
                self.seen(cursor, 1000, project="attacker")
            self.assertIn("older than", str(caught.exception))
        self.assertEqual(self.news(1000, project="honest")["from"], stamp(500))
        self.seen(stamp(600), 1000, project="honest")

    def test_the_reply_of_seen_stays_small_for_the_longest_cursor(self):
        longest = stamp(500) + "/topic:unserved:" + "\U00020000" * requestnews.MAX_TOPIC_KEY
        reply = self.seen(longest, 1000, project="\U00020000" * 80)
        self.assertLessEqual(len(json.dumps(reply, indent=1)), requestnews.BUDGET)
        with self.assertRaises(KbError):
            self.seen(stamp(600) + "/topic:unserved:" + "\U00020000" * (requestnews.MAX_TOPIC_KEY + 1), 1000)

    def test_no_crawl_folder_is_refused_plainly(self):
        os.rmdir(os.path.join(self.root, "crawl"))
        with self.assertRaises(KbError) as caught:
            self.seen(stamp(500), 1000)
        self.assertNotIn(self.root, str(caught.exception))

    def test_the_store_refuses_a_mode_others_can_write(self):
        self.seen(stamp(500), 1000)
        os.chmod(self.path(), 0o666)
        for call in (lambda: self.seen(stamp(600), 1000), lambda: self.news(1000)):
            with self.assertRaises(KbError) as caught:
                call()
            self.assertIn("someone other than its owner", str(caught.exception))

    def test_a_full_store_refuses_a_new_project(self):
        for i in range(requestnews.MAX_ROWS):
            day = i // requestnews.NEW_PER_DAY
            self.seen(stamp(500), 1000 + day * DAY, project=f"project {i}")
        with self.assertRaises(KbError) as caught:
            self.seen(stamp(500), 1000 + 30 * DAY, project="one more")
        self.assertIn("full", str(caught.exception))
        self.seen(stamp(600), 1000 + 30 * DAY, project="project 0")      # a known project still records its look

    def test_one_row_per_project_key(self):
        self.seen(stamp(500), 1000, project="sc2bot")
        self.seen(stamp(600), 1000, project="SC2 Bot")
        import sqlite3
        with closing(sqlite3.connect(self.path())) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM looks").fetchone()[0], 1)

    def test_new_keys_are_limited_a_day_and_the_store_refuses_rather_than_evicts(self):
        for i in range(requestnews.NEW_PER_DAY):
            self.seen(stamp(500), 1000, project=f"project {i}")
        with self.assertRaises(KbError) as caught:
            self.seen(stamp(500), 1000, project="one more")
        self.assertIn("new projects", str(caught.exception))
        self.seen(stamp(600), 1000, project="project 0")                    # a project already known is not limited
        with mock.patch.object(requestnews, "MAX_ROWS", requestnews.NEW_PER_DAY):
            with self.assertRaises(KbError) as caught:
                self.seen(stamp(500), 2 * DAY, project="another")
        self.assertIn("full", str(caught.exception))

    def test_looks_older_than_the_keep_are_dropped_on_a_write(self):
        self.seen(stamp(500), 1000, project="old one")
        self.seen(stamp(181 * DAY), 181 * DAY + 1000, project="new one")
        import sqlite3
        with closing(sqlite3.connect(self.path())) as conn:
            self.assertEqual([r[0] for r in conn.execute("SELECT project FROM looks")], ["new one"])


class Command(Case):
    def run_cli(self, *argv):
        import contextlib
        import io
        from kb import __main__ as cli, config
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.object(config, "load", return_value=self.cfg), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main(["request-news", *argv])
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_the_command_prints_the_reply_and_seen_records_its_cursor(self):
        now = int((datetime.datetime.now(datetime.timezone.utc) - T0).total_seconds())      # the command reads the real clock
        self.end(self.paper("2101.00009", now - 1000), now - 900, reason="no open copy")
        code, out, _err = self.run_cli("--project", "cribbage")
        self.assertEqual(code, 0)
        reply = json.loads(out)
        self.assertEqual(len(reply["changes"]), 1)
        self.assertFalse(os.path.lexists(os.path.join(self.root, "crawl", "request-looks.sqlite")))
        code, out, _err = self.run_cli("--project", "cribbage", "--seen", reply["cursor"])
        self.assertEqual((code, json.loads(out)), (0, {"project": "cribbage", "seen": reply["cursor"]}))
        self.assertEqual(json.loads(self.run_cli("--project", "cribbage")[1])["changes"], [])

    def test_a_refusal_does_not_repeat_the_cursor(self):
        code, out, err = self.run_cli("--project", "cribbage", "--seen", "secret-looking text")
        self.assertNotEqual(code, 0)
        self.assertNotIn("secret-looking", out + err)


class EndedAt(Case):
    def test_the_listing_of_requests_gives_when_one_ended(self):
        ended = self.paper("2101.00007", 0)
        self.paper("2101.00008", 0)
        self.end(ended, 100, reason="no open copy")
        rows = {r["asked"]: r for r in agentworks.listing(self.root)}
        self.assertEqual(rows["2101.00007"]["ended_at"], stamp(100))
        self.assertIsNone(rows["2101.00008"]["ended_at"])
        agentworks.remove(self.root, request=ended, now=at(200))
        rows = {r["asked"]: r for r in agentworks.listing(self.root)}
        self.assertIsNone(rows["2101.00007"]["ended_at"])                   # a removed request shows no end


class Addresses(Case):
    """A request by address (the plan `2026-12-24-let-an-agent-ask-for-a-source-by-its-address`, increment A)."""

    def address(self, value, t):
        return agentworks.add(self.root, kind="address", value=value, reason="the page", project="cribbage", bound=WORKS, now=at(t),
                              admit=lambda address: None)["id"]

    def test_an_address_that_arrived_is_listed_by_its_kind(self):
        ident = self.address("https://blog.example.org/a", 0)
        self.end(ident, 60, book="b1")
        [entry] = [c for c in self.news(1000)["changes"] if c["kind"] == "paper"]
        self.assertEqual((entry["by"], entry["asked"], entry["book"]), ("address", "https://blog.example.org/a", "b1"))

    def test_long_addresses_stay_within_the_budget_and_page_through(self):
        for i in range(60):
            self.end(self.address(f"https://blog.example.org/{i:03d}/" + "a" * 970, 0), 100, reason="the fetch failed")
        first = self.news(1000)
        self.assertLessEqual(len(json.dumps(first, indent=1)), requestnews.BUDGET)
        self.assertTrue(first["more"])
        self.assertTrue(all(len(c["asked"]) > 900 for c in first["changes"]))
        got, _last = self.all_pages(1000)
        self.assertEqual(len(got), 60)


if __name__ == "__main__":
    unittest.main()
