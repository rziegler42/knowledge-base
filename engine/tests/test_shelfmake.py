"""The groups of the books on `holding` and the three triggers (`kb/shelfmake.py`, Increment F of the plan `2026-12-06-keep-agent-topic-books-by-topic-and-make-shelves-automatically`).

The planning function is pure and every test here gives it fixed vectors. Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_shelfmake`."""
import math
import random
import unittest

from engine.tests import ENGINE_DIR  # noqa: F401

from kb import KbError, shelfmake

PARAMS = {"group_min": 3, "wait_days": 30, "near": 0.45, "group_closeness": 0.6}


def axis(n, dim=6):
    return [1.0 if i == n else 0.0 for i in range(dim)]


def near(n, other, closeness, dim=6):
    """A unit vector with the cosine `closeness` to the axis `n` and the rest on axis `other`."""
    v = [0.0] * dim
    v[n], v[other] = closeness, math.sqrt(1 - closeness * closeness)
    return v


def book(ident, vector, topic="cribbage", days=1.0):
    return {"id": ident, "topic": topic, "vector": vector, "waited_days": days}


def plan(books, shelves=None, ended=(), **over):
    params = dict(PARAMS)
    params.update(over)
    return shelfmake.plan(books, shelves or {}, set(ended), **params)


def make_of(got):
    return [(m["trigger"], sorted(m["books"])) for m in got["make"]]


class Groups(unittest.TestCase):
    def test_three_close_books_of_one_topic_make_a_group(self):
        books = [book(f"b{i}", near(0, 1 + i % 3, 0.9)) for i in range(3)]
        got = plan(books)
        self.assertEqual((make_of(got), got["assign"], got["wait"]), ([("group", ["b0", "b1", "b2"])], [], []))
        self.assertEqual(got["make"][0]["topic"], "cribbage")
        self.assertAlmostEqual(math.sqrt(sum(x * x for x in got["make"][0]["vector"])), 1.0, places=9)

    def test_two_close_books_do_not_and_they_wait(self):
        got = plan([book("b0", axis(0)), book("b1", axis(0))])
        self.assertEqual((got["make"], got["assign"], sorted(got["wait"])), ([], [], ["b0", "b1"]))

    def test_the_group_size_is_the_plans(self):
        two = [book("b0", axis(0)), book("b1", axis(0))]
        self.assertEqual(make_of(plan(two, group_min=2)), [("group", ["b0", "b1"])])
        three = two + [book("b2", axis(0))]
        self.assertEqual(plan(three, group_min=4)["make"], [])

    def test_books_of_a_topic_that_are_not_close_to_one_another_make_no_group(self):
        got = plan([book("b0", axis(0)), book("b1", axis(1)), book("b2", axis(2))])
        self.assertEqual((got["make"], sorted(got["wait"])), ([], ["b0", "b1", "b2"]))

    def test_two_topics_never_share_a_group(self):
        books = [book(f"a{i}", axis(0), topic="alpha") for i in range(2)] + [book(f"b{i}", axis(0), topic="beta") for i in range(2)]
        got = plan(books)
        self.assertEqual((got["make"], sorted(got["wait"])), ([], ["a0", "a1", "b0", "b1"]))
        books += [book("a2", axis(0), topic="alpha"), book("b2", axis(0), topic="beta")]
        self.assertEqual(sorted(make_of(plan(books))), [("group", ["a0", "a1", "a2"]), ("group", ["b0", "b1", "b2"])])

    def test_a_far_book_does_not_join_the_group_of_close_ones(self):
        books = [book(f"b{i}", axis(0)) for i in range(3)] + [book("far", axis(3))]
        got = plan(books)
        self.assertEqual((make_of(got), got["wait"]), ([("group", ["b0", "b1", "b2"])], ["far"]))

    def test_the_result_does_not_depend_on_the_order_of_the_books(self):
        books = [book(f"b{i}", near(0, 1 + i % 3, 0.9), days=i) for i in range(7)] + [book("x", axis(4), topic="other")]
        first = plan(books)
        for seed in range(5):
            shuffled = list(books)
            random.Random(seed).shuffle(shuffled)
            self.assertEqual(plan(shuffled), first)


class Triggers(unittest.TestCase):
    def test_a_topic_that_has_ended_makes_a_group_of_whatever_waits_however_few_and_far(self):
        got = plan([book("b0", axis(0)), book("b1", axis(3))], ended={"cribbage"})
        self.assertEqual(make_of(got), [("topic_ended", ["b0", "b1"])])
        self.assertEqual(plan([book("b0", axis(0))], ended={"cribbage"})["make"][0]["trigger"], "topic_ended")

    def test_a_topic_still_outstanding_or_not_in_the_store_does_not_trigger(self):
        books = [book("b0", axis(0)), book("b1", axis(3))]
        self.assertEqual(plan(books, ended={"another topic"})["make"], [])
        self.assertEqual(plan([book("b0", axis(0), topic=None)], ended={"cribbage"})["make"], [])

    def test_only_the_books_of_the_ended_topic_are_taken(self):
        got = plan([book("a", axis(0), topic="alpha"), book("b", axis(1), topic="beta")], ended={"alpha"})
        self.assertEqual((make_of(got), got["wait"]), ([("topic_ended", ["a"])], ["b"]))

    def test_a_book_that_has_waited_30_days_makes_a_group_of_itself(self):
        got = plan([book("old", axis(0), days=30), book("young", axis(1), days=29.9)])
        self.assertEqual((make_of(got), got["wait"]), ([("waited", ["old"])], ["young"]))

    def test_a_book_that_has_waited_takes_its_close_companions_with_it_so_that_no_second_shelf_follows(self):
        got = plan([book("old", axis(0), days=31), book("young", axis(0), days=2), book("far", axis(3), days=2)])
        self.assertEqual((make_of(got), got["wait"]), ([("waited", ["old", "young"])], ["far"]))

    def test_a_cluster_that_reached_the_size_is_a_group_and_not_a_waited_one_even_if_a_book_in_it_waited(self):
        got = plan([book("old", axis(0), days=31), book("b1", axis(0)), book("b2", axis(0))])
        self.assertEqual(make_of(got), [("group", ["b1", "b2", "old"])])

    def test_the_wait_is_the_plans(self):
        self.assertEqual(make_of(plan([book("b", axis(0), days=10)], wait_days=10)), [("waited", ["b"])])

    def test_a_book_is_in_one_group_only_and_the_first_trigger_that_takes_it_wins(self):
        books = [book(f"b{i}", axis(0), days=40) for i in range(3)]
        got = plan(books)
        self.assertEqual(make_of(got), [("group", ["b0", "b1", "b2"])])
        got = plan(books, ended={"cribbage"})
        self.assertEqual(make_of(got), [("topic_ended", ["b0", "b1", "b2"])])


class NearShelves(unittest.TestCase):
    SHELVES = {"schema-shelf": axis(0), "made-shelf": axis(1)}

    def test_books_near_a_shelf_of_the_schema_are_assigned_and_make_no_shelf(self):
        books = [book(f"b{i}", near(2, 0, 0.8)) for i in range(3)]
        got = plan(books, self.SHELVES, near=0.5)
        self.assertEqual((got["make"], got["wait"]), ([], []))
        (assigned,) = got["assign"]
        self.assertEqual((assigned["shelf"], sorted(assigned["books"]), assigned["via"]), ("schema-shelf", ["b0", "b1", "b2"], "book"))
        self.assertAlmostEqual(assigned["score"], 0.6, places=6)

    def test_books_near_a_shelf_the_system_made_are_assigned_to_it(self):
        books = [book(f"b{i}", axis(1)) for i in range(3)]
        (assigned,) = plan(books, self.SHELVES)["assign"]
        self.assertEqual((assigned["shelf"], assigned["via"]), ("made-shelf", "book"))

    def test_a_group_under_the_number_makes_a_shelf(self):
        books = [book(f"b{i}", near(2, 0, 0.9)) for i in range(3)]               # cosine with the shelf: 0.436
        self.assertEqual(len(plan(books, self.SHELVES, near=0.45)["make"]), 1)
        self.assertEqual(len(plan(books, self.SHELVES, near=0.43)["make"]), 0)

    def test_a_book_near_a_shelf_is_assigned_alone_whatever_the_triggers(self):
        got = plan([book("near", near(2, 0, 0.5)), book("far", axis(3))], self.SHELVES, near=0.8)
        self.assertEqual([(a["shelf"], a["books"], a["via"]) for a in got["assign"]], [("schema-shelf", ["near"], "book")])
        self.assertEqual(got["wait"], ["far"])

    def test_a_book_near_a_shelf_is_not_counted_toward_a_group(self):
        books = [book("b0", axis(2)), book("b1", axis(2)), book("near", axis(0))]
        got = plan(books, {"s": axis(0)})
        self.assertEqual((got["make"], sorted(got["wait"]), got["assign"][0]["books"]), ([], ["b0", "b1"], ["near"]))

    def test_a_group_whose_mean_is_on_a_shelf_that_no_book_is_near_makes_its_own(self):
        half = math.sqrt(0.5)
        p, q = [half, half, 0, 0, 0, 0], [half, -half, 0, 0, 0, 0]                  # each is 0.707 from the shelf; their mean is on it
        got = plan([book("p", p), book("q", q)], {"s": axis(0)}, ended={"cribbage"}, near=0.9)
        self.assertEqual((make_of(got), got["assign"]), ([("topic_ended", ["p", "q"])], []))

    def test_three_close_books_each_under_the_number_with_a_mean_over_it_make_their_own_shelf(self):
        """The case of the first live run (2026-12-07): three books of one topic, each from 0.41 to 0.449 from a shelf of the schema, whose mean reached 0.45."""
        half = math.sqrt(0.5)
        books = [book("p", [half, half, 0, 0, 0, 0]), book("q", [half, 0.5, -0.5, 0, 0, 0]), book("r", [half, 0.5, 0.5, 0, 0, 0])]
        got = plan(books, {"s": axis(0)}, near=0.75, group_closeness=0.5)
        self.assertEqual((make_of(got), got["assign"]), ([("group", ["p", "q", "r"])], []))

    def test_books_of_no_topic_make_a_group_among_themselves_and_never_with_a_topic(self):
        books = [book(f"n{i}", axis(0), topic=None) for i in range(3)] + [book("t0", axis(0)), book("t1", axis(0))]
        got = plan(books)
        self.assertEqual((make_of(got), sorted(got["wait"])), ([("group", ["n0", "n1", "n2"])], ["t0", "t1"]))
        self.assertIsNone(got["make"][0]["topic"])

    def test_books_that_cancel_each_other_still_make_a_group_with_a_unit_vector(self):
        got = plan([book("p", axis(0)), book("q", [-1.0, 0, 0, 0, 0, 0])], ended={"cribbage"})
        (made,) = got["make"]
        self.assertEqual(made["books"], ["p", "q"])
        self.assertAlmostEqual(math.sqrt(sum(x * x for x in made["vector"])), 1.0, places=9)

    def test_a_large_group_is_planned_in_a_reasonable_time(self):
        import time
        books = [book(f"b{i:04d}", near(0, 1 + i % 5, 0.9)) for i in range(500)]
        started = time.monotonic()
        got = plan(books)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(sum(len(m["books"]) for m in got["make"]) + len(got["wait"]), 500)

    def test_the_nearest_shelf_wins_and_a_tie_goes_to_the_name_that_sorts_first(self):
        got = plan([book("b", axis(0))], {"zeta": axis(0), "alpha": axis(0), "weak": near(0, 1, 0.6)})
        self.assertEqual(got["assign"][0]["shelf"], "alpha")
        got = plan([book("b", axis(0))], {"alphabet": axis(0), "alpha": axis(0)})
        self.assertEqual(got["assign"][0]["shelf"], "alpha")


class TopicShelves(unittest.TestCase):
    """A topic that has a shelf the system made keeps it: its later books go there whatever their closeness (the owner's choice of 2026-12-07)."""
    SHELVES = {"cribbage-shelf": axis(0), "poker-shelf": axis(1), "schema-shelf": axis(2)}
    TOPICS = {"cribbage-shelf": "cribbage", "poker-shelf": "poker"}

    def test_a_book_of_a_topic_with_a_made_shelf_goes_to_it_however_far(self):
        got = plan([book("b", axis(4))], self.SHELVES, topics=self.TOPICS)
        self.assertEqual([(a["shelf"], a["books"], a["via"]) for a in got["assign"]], [("cribbage-shelf", ["b"], "topic")])
        self.assertEqual((got["make"], got["wait"]), ([], []))

    def test_a_group_of_a_topic_with_a_made_shelf_makes_no_second_shelf(self):
        books = [book(f"b{i}", axis(4)) for i in range(4)] + [book("old", axis(5), days=40)]
        got = plan(books, self.SHELVES, topics=self.TOPICS, ended={"cribbage"})
        self.assertEqual(got["make"], [])
        self.assertEqual([(a["shelf"], a["books"]) for a in got["assign"]], [("cribbage-shelf", ["b0", "b1", "b2", "b3", "old"])])

    def test_the_topic_shelf_wins_over_a_shelf_the_book_is_near(self):
        got = plan([book("b", axis(2))], self.SHELVES, topics=self.TOPICS)
        self.assertEqual([(a["shelf"], a["via"]) for a in got["assign"]], [("cribbage-shelf", "topic")])

    def test_with_two_shelves_of_one_topic_the_nearest_wins(self):
        topics = {"cribbage-shelf": "cribbage", "cribbage-two": "cribbage"}
        shelves = {"cribbage-shelf": axis(0), "cribbage-two": axis(1)}
        got = plan([book("a", near(0, 3, 0.4)), book("b", near(1, 3, 0.3))], shelves, topics=topics)
        self.assertEqual(sorted((a["shelf"], a["books"][0]) for a in got["assign"]), [("cribbage-shelf", "a"), ("cribbage-two", "b")])

    def test_a_book_with_no_topic_and_a_row_with_no_topic_match_nothing(self):
        shelves = {"none-shelf": axis(0)}
        got = plan([book("n", axis(4), topic=None)], shelves, topics={"none-shelf": shelfmake.NO_TOPIC})
        self.assertEqual((got["assign"], got["wait"]), ([], ["n"]))
        got = plan([book("t", axis(4), topic=shelfmake.NO_TOPIC)], shelves, topics={"none-shelf": shelfmake.NO_TOPIC})
        self.assertEqual((got["assign"], got["wait"]), ([], ["t"]))

    def test_a_long_topic_matches_its_own_row(self):
        long_key = "k" * 300
        got = plan([book("b", axis(4), topic=long_key)], {"long-shelf": axis(0)}, topics={"long-shelf": "k" * 200})
        self.assertEqual([(a["shelf"], a["via"]) for a in got["assign"]], [("long-shelf", "topic")])

    def test_a_group_whose_mean_is_near_a_made_shelf_of_another_topic_makes_its_own(self):
        half = math.sqrt(0.5)
        books = [book("p", [0, half, half, 0, 0, 0], topic="chess"), book("q", [0, half, -half, 0, 0, 0], topic="chess")]
        got = plan(books, {"poker-shelf": axis(1)}, topics={"poker-shelf": "poker"}, ended={"chess"}, near=0.9)
        self.assertEqual((make_of(got), got["assign"]), ([("topic_ended", ["p", "q"])], []))

    def test_a_book_near_a_made_shelf_of_another_topic_alone_goes_to_it(self):
        got = plan([book("b", axis(1), topic="chess")], {"poker-shelf": axis(1)}, topics={"poker-shelf": "poker"})
        self.assertEqual([(a["shelf"], a["via"]) for a in got["assign"]], [("poker-shelf", "book")])

    def test_topics_that_are_not_a_map_of_text_are_refused(self):
        for bad in ([], {"s": 7}, {7: "t"}):
            with self.assertRaises(KbError):
                plan([book("b", axis(0))], {"s": axis(0)}, topics=bad)


class JudgedShelves(unittest.TestCase):
    """A book the judge kept by a made shelf (the plan `2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf`) goes to that shelf with no new score, after its topic's own shelf; it is never grouped."""
    SHELVES = {"brand-new": axis(0), "cribbage-shelf": axis(1), "schema-shelf": axis(2)}
    TOPICS = {"brand-new": "poker", "cribbage-shelf": "cribbage"}

    def held(self, ident, topic="chess", vector=None, days=1.0, judged="brand-new"):
        return dict(book(ident, vector or axis(4), topic=topic, days=days), judged=judged)

    def test_a_book_kept_by_a_made_shelf_goes_to_it_whatever_its_new_score(self):
        for topic in ("chess", "A seed topic", None):
            got = plan([self.held("b", topic=topic)], self.SHELVES, topics=self.TOPICS)
            self.assertEqual([(a["shelf"], a["books"], a["via"]) for a in got["assign"]], [("brand-new", ["b"], "judged")], repr(topic))
            self.assertEqual((got["make"], got["wait"]), ([], []))

    def test_its_agent_topics_own_shelf_comes_first(self):
        got = plan([self.held("b", topic="cribbage")], self.SHELVES, topics=self.TOPICS)
        self.assertEqual([(a["shelf"], a["via"]) for a in got["assign"]], [("cribbage-shelf", "topic")])

    def test_a_book_whose_judged_shelf_is_gone_waits_and_is_never_grouped_or_made_a_shelf(self):
        books = [self.held(f"b{i}", judged="gone-shelf", days=40) for i in range(3)]
        got = plan(books, self.SHELVES, topics=self.TOPICS, ended={"chess"})
        self.assertEqual((got["assign"], got["make"], got["wait"]), ([], [], ["b0", "b1", "b2"]))

    def test_a_judged_shelf_of_the_schema_is_not_one_a_book_is_sent_to_by_its_verdict(self):
        got = plan([self.held("b", judged="schema-shelf", days=40)], self.SHELVES, topics=self.TOPICS)
        self.assertEqual((got["assign"], got["make"], got["wait"]), ([], [], ["b"]))

    def test_books_with_no_judged_shelf_are_grouped_as_before(self):
        books = [book(f"a{i}", axis(5), topic="go") for i in range(3)]
        self.assertEqual(make_of(plan(books, self.SHELVES, topics=self.TOPICS)), [("group", ["a0", "a1", "a2"])])

    def test_a_judged_shelf_that_is_not_text_is_refused(self):
        with self.assertRaises(KbError):
            plan([self.held("b", judged=7)], self.SHELVES, topics=self.TOPICS)


class OneShelfATopic(unittest.TestCase):
    def test_two_clusters_of_one_topic_that_trigger_in_one_pass_make_one_shelf(self):
        books = [book(f"a{i}", axis(0)) for i in range(3)] + [book(f"b{i}", axis(1)) for i in range(3)]
        got = plan(books)
        self.assertEqual(make_of(got), [("group", ["a0", "a1", "a2", "b0", "b1", "b2"])])

    def test_a_group_and_a_waited_book_of_one_topic_make_one_shelf(self):
        books = [book(f"a{i}", axis(0)) for i in range(3)] + [book("old", axis(1), days=40)]
        got = plan(books)
        self.assertEqual(make_of(got), [("group", ["a0", "a1", "a2", "old"])])

    def test_two_topics_still_make_two_shelves(self):
        books = [book(f"a{i}", axis(0)) for i in range(3)] + [book(f"b{i}", axis(0), topic="poker") for i in range(3)]
        self.assertEqual(sorted(m["topic"] for m in plan(books)["make"]), ["cribbage", "poker"])

    def test_clusters_of_no_topic_stay_apart(self):
        books = [book(f"a{i}", axis(0), topic=None) for i in range(3)] + [book(f"b{i}", axis(1), topic=None) for i in range(3)]
        self.assertEqual(len(plan(books)["make"]), 2)


class Checks(unittest.TestCase):
    def test_nothing_in_nothing_out(self):
        self.assertEqual(plan([]), {"assign": [], "make": [], "wait": []})

    def test_a_book_with_no_vector_or_a_vector_of_the_wrong_length_or_a_repeated_id_is_refused(self):
        for bad in (book("a", []), book("a", [0.0] * 6), book("a", [1.0, 0.0]), book("a", [float("nan")] + [0.0] * 5), book("a", "x")):
            with self.assertRaises(KbError, msg=repr(bad)):
                plan([book("ok", axis(0)), bad])
        with self.assertRaises(KbError):
            plan([book("a", axis(0)), book("a", axis(0))])

    def test_a_number_that_is_not_a_number_in_range_is_refused(self):
        for name, bad in (("group_min", 0), ("group_min", True), ("wait_days", 0), ("wait_days", float("nan")), ("near", 1.5), ("near", None), ("group_closeness", -0.1)):
            with self.assertRaises(KbError, msg=f"{name} {bad!r}"):
                plan([book("a", axis(0))], **{name: bad})

    def test_a_book_without_a_good_wait_is_refused(self):
        for days in (-1, float("nan"), None, True, "3"):
            with self.assertRaises(KbError, msg=repr(days)):
                plan([book("a", axis(0), days=days)])

    def test_a_shelf_with_a_vector_of_the_wrong_length_is_refused(self):
        with self.assertRaises(KbError):
            plan([book("a", axis(0))], {"s": [1.0, 0.0]})

    def test_the_inputs_are_not_changed(self):
        books = [book(f"b{i}", axis(0)) for i in range(3)]
        shelves = {"s": axis(3)}
        before = ([dict(b) for b in books], dict(shelves))
        plan(books, shelves, ended={"cribbage"})
        self.assertEqual(([dict(b) for b in books], dict(shelves)), before)


if __name__ == "__main__":
    unittest.main()
