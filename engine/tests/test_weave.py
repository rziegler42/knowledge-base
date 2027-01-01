"""The selection of the links of a weave of "same mechanism" (`kb/weave.py`, Increment B of the plan `2026-11-13-link-themes-that-work-the-same-way`).

The selection is checked three ways: by cases small enough to work out by hand, against a plain-Python reference written here from the rule of the spec (random themes, several
block sizes), and, for the exact median and edges, against `numpy.median` and `numpy.quantile`. The tests need numpy, so run them with the pinned environment:
`engine/.venv/bin/python -m unittest engine.tests.test_weave`."""
import contextlib
import datetime
import fcntl
import hashlib
import io
import itertools
import json
import math
import os
import random
import shutil
import sqlite3
import stat
import subprocess
import sys
import tracemalloc
import unittest
import unittest.mock
from fractions import Fraction

try:
    import numpy as np
except ImportError:   # run with the standard library alone, these tests are skipped and say why
    np = None

from engine.tests.test_themevectors import HOSTILE_HEADING, PerBookCase, strings_of, with_embedding
from kb import KbError, card, catalog, models, read as reading, search as fulltext, textutil, theme, themevectors, weave
from kb import __main__ as kbmain
from kb import config as kbconfig

SCALE = 10 ** 9
needs_numpy = unittest.skipUnless(np is not None, "numpy is not installed: run with engine/.venv/bin/python")


def unit(v):
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def angle(deg):
    return [math.cos(math.radians(deg)), math.sin(math.radians(deg))]


def closeness(a, b):
    """The closeness of two unit vectors in billionths, rounded as `numpy.rint` rounds (half to even)."""
    return int(round(sum(x * y for x, y in zip(a, b)) * SCALE))


def quantile_of(values, q):
    """The value at the quantile q by linear interpolation, written out as `numpy.quantile` does it."""
    xs = sorted(values)
    n = len(xs)
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    t = pos - lo
    a, b = float(xs[lo]), float(xs[hi])
    diff = b - a
    r = a + diff * t
    if t >= 0.5:
        r = b - diff * (1 - t)
    return r


def reference(keys, books, summaries, methods, slots=3, top=300, use_floor=True):
    """The rule of the spec, in plain Python and in the plainest order: the quarters of the summary closeness over the pairs of themes of different books give the edges of four
    bands; the median of the method closeness of those pairs is the floor; each theme puts forward its `top` closest partners in each band (those above the floor); the links are
    taken strongest first, each theme keeping at most `slots` in each band and at most one to one book in a band."""
    order = sorted(range(len(keys)), key=lambda i: keys[i])
    keys = [keys[i] for i in order]
    books = [books[i] for i in order]
    S = [unit(summaries[i]) for i in order]
    M = [unit(methods[i]) for i in order]
    n = len(keys)
    pairs = [(a, b) for a, b in itertools.combinations(range(n), 2) if books[a] != books[b]]
    if not pairs:
        return None, None, []
    cm = {p: closeness(M[p[0]], M[p[1]]) for p in pairs}
    cs = {p: closeness(S[p[0]], S[p[1]]) for p in pairs}
    edges = [quantile_of(list(cs.values()), q) for q in (0.25, 0.5, 0.75)]
    median = quantile_of(list(cm.values()), 0.5)

    def band(w):
        return sum(1 for e in edges if w >= e)

    def partner_pairs(t):
        return [p for p in pairs if t in p and (not use_floor or cm[p] > median)]

    cand = set()
    for t in range(n):
        for b in range(4):
            mine = sorted((p for p in partner_pairs(t) if band(cs[p]) == b), key=lambda p: (-cm[p], p[1] if p[0] == t else p[0]))
            cand.update(mine[:top])
    count, taken, links = {}, set(), []
    for p in sorted(cand, key=lambda p: (-cm[p], p)):
        a, c = p
        b = band(cs[p])
        if count.get((a, b), 0) >= slots or count.get((c, b), 0) >= slots or (a, b, books[c]) in taken or (c, b, books[a]) in taken:
            continue
        count[(a, b)] = count.get((a, b), 0) + 1
        count[(c, b)] = count.get((c, b), 0) + 1
        taken.add((a, b, books[c]))
        taken.add((c, b, books[a]))
        links.append((keys[a], keys[c], cm[p], cs[p], b))
    return edges, median, links


def random_themes(seed, n=30, books=5, dim=3):
    rng = random.Random(seed)
    keys = [("b%d" % rng.randrange(books), "v1", "t%d" % i) for i in range(n)]
    book = [k[0] for k in keys]
    S = [[rng.gauss(0, 1) for _ in range(dim)] for _ in range(n)]
    M = [[rng.gauss(0, 1) for _ in range(dim)] for _ in range(n)]
    return keys, book, S, M


def with_gram(gram):
    """Unit vectors whose dot products are the given (symmetric, positive definite) matrix."""
    return np.linalg.cholesky(np.array(gram, dtype=float)).tolist()


def passes_of(values, size):
    values = list(values)
    return lambda: iter(np.array(values[i:i + size], dtype=np.int64) for i in range(0, len(values), size))


@needs_numpy
class ExactRanksTest(unittest.TestCase):
    def check(self, values, ranks, size=7):
        got = weave.exact_ranks(passes_of(values, size), ranks)
        self.assertEqual(got, [sorted(values)[r] for r in ranks])

    def test_the_value_at_a_rank_of_values_spread_over_the_whole_range(self):
        rng = random.Random(1)
        values = [rng.randint(-SCALE, SCALE) for _ in range(500)]
        self.check(values, [0, 1, 249, 250, 498, 499])
        self.check(values, sorted(rng.sample(range(500), 40)), size=64)

    def test_the_extremes_and_a_single_value(self):
        self.check([-SCALE, SCALE, 0, SCALE, -SCALE], [0, 1, 2, 3, 4])
        self.check([123], [0])

    def test_equal_values_are_counts_and_so_are_values_that_differ_only_a_little(self):
        self.check([500_000_000] * 300, [0, 150, 299])
        rng = random.Random(2)
        self.check([123_456_789 + rng.randint(-1000, 1000) for _ in range(700)], [0, 100, 349, 350, 699])
        self.check([-SCALE] * 100 + [SCALE] * 100, [99, 100])

    def test_the_same_rank_asked_twice_and_ranks_in_any_order(self):
        values = [5, 3, 9, 3, 3, 1, 7]
        self.check(values, [3, 3, 0, 6])
        self.assertEqual(weave.exact_ranks(passes_of(values, 2), [6, 0, 3]), [9, 1, 3])

    def test_a_rank_outside_the_values_is_refused(self):
        with self.assertRaises(KbError):
            weave.exact_ranks(passes_of([1, 2, 3], 2), [3])
        with self.assertRaises(KbError):
            weave.exact_ranks(passes_of([1, 2, 3], 2), [-1])

    def test_a_value_outside_one_to_minus_one_is_refused(self):
        with self.assertRaises(KbError):
            weave.exact_ranks(passes_of([SCALE + 1], 2), [0])

    def test_the_memory_it_holds_does_not_grow_with_the_number_of_values_even_when_all_are_alike(self):
        block = np.full(10_000, 7, dtype=np.int64)
        peaks = []
        for k in (10, 1000):
            tracemalloc.start()
            self.assertEqual(weave.exact_ranks(lambda: (block for _ in range(k)), [k * 5000]), [7])
            peaks.append(tracemalloc.get_traced_memory()[1])
            tracemalloc.stop()
        self.assertLess(abs(peaks[1] - peaks[0]), 500_000)    # 100 times as many values, the same few arrays
        self.assertLess(peaks[1], 8_000_000)


@needs_numpy
class ExactQuantilesTest(unittest.TestCase):
    QS = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)

    def test_the_same_numbers_as_numpy_quantile_and_median_for_odd_and_even_counts_and_repeated_values(self):
        rng = random.Random(3)
        for n in (1, 2, 3, 4, 5, 10, 11, 100, 101, 1000):
            for spread in (SCALE, 5, 1):
                values = [rng.randint(-spread, spread) for _ in range(n)]
                with self.subTest(n=n, spread=spread):
                    got = weave.exact_quantiles(passes_of(values, 13), self.QS)
                    want = np.quantile(np.array(values, dtype=np.int64), self.QS).tolist()
                    self.assertEqual(got, want)
                    self.assertEqual(weave.exact_quantiles(passes_of(values, 13), [0.5])[0], float(np.median(np.array(values, dtype=np.int64))))

    def test_no_values_give_none(self):
        self.assertIsNone(weave.exact_quantiles(passes_of([], 4), [0.5]))

    def test_all_alike_and_nearly_alike(self):
        self.assertEqual(weave.exact_quantiles(passes_of([42] * 50, 8), [0.25, 0.5]), [42.0, 42.0])
        values = [1_000_000 + i % 3 for i in range(90)]
        self.assertEqual(weave.exact_quantiles(passes_of(values, 8), self.QS), np.quantile(np.array(values, dtype=np.int64), self.QS).tolist())


@needs_numpy
class SelectByHandTest(unittest.TestCase):
    def run_select(self, keys, books, S, M, **kw):
        return weave.select(keys, books, S, M, **kw)

    def test_a_link_between_two_themes_of_one_book_is_never_made(self):
        got = self.run_select(["a", "b", "c"], ["x", "x", "x"], [angle(0)] * 3, [angle(0)] * 3, use_floor=False)
        self.assertEqual((got["links"], got["pairs"], got["edges"], got["median"]), ([], 0, None, None))

    def test_the_floor_is_the_median_of_the_pairs_of_different_books_and_a_pair_at_it_is_not_linked(self):
        # four themes in four books, the method vectors at 0, 10, 30 and 70 degrees: the six closenesses are, from the lowest,
        # cos 70, cos 60, cos 40, cos 30, cos 20 and cos 10 degrees; the median is the mean of cos 40 and cos 30, and three pairs are above it
        keys, books = ["a", "b", "c", "d"], ["1", "2", "3", "4"]
        M = [angle(0), angle(10), angle(30), angle(70)]
        got = self.run_select(keys, books, [angle(0)] * 4, M)
        self.assertEqual(sorted((a, b) for a, b, *_ in got["links"]), [("a", "b"), ("a", "c"), ("b", "c")])
        self.assertEqual([c for *_, c, w, b in got["links"]], sorted([closeness(unit(M[0]), unit(M[1])), closeness(unit(M[0]), unit(M[2])),
                                                                       closeness(unit(M[1]), unit(M[2]))], reverse=True))
        self.assertEqual(got["median"], quantile_of([closeness(unit(x), unit(y)) for x, y in itertools.combinations(M, 2)], 0.5))
        # three themes, three pairs: the median is the middle one, which is not linked; only the closest is
        got = self.run_select(["a", "b", "c"], ["1", "2", "3"], [angle(0)] * 3, [angle(0), angle(10), angle(40)])
        self.assertEqual([(a, b) for a, b, *_ in got["links"]], [("a", "b")])

    def test_a_value_that_a_coarse_estimate_would_put_on_the_wrong_side_of_the_floor(self):
        # the three pairs of three themes have the closenesses m - 0.0004, m and m + 0.0004: the median is m, and only the pair above it is linked
        m = 0.60
        gram = [[1, m - 0.0004, m], [m - 0.0004, 1, m + 0.0004], [m, m + 0.0004, 1]]
        M = with_gram(gram)
        S = [[1.0, 0.0, 0.0]] * 3
        got = self.run_select(["a", "b", "c"], ["1", "2", "3"], S, M)
        self.assertEqual([(a, b) for a, b, *_ in got["links"]], [("b", "c")])
        self.assertAlmostEqual(got["median"] / SCALE, m, places=8)
        got = self.run_select(["a", "b", "c"], ["1", "2", "3"], S, M, use_floor=False)
        self.assertEqual(len(got["links"]), 3)

    def test_the_edges_are_the_quarters_of_the_summary_closeness_and_a_link_carries_its_band(self):
        keys, books = ["a", "b", "c", "d", "e"], ["1", "2", "3", "4", "5"]
        S = [angle(0), angle(20), angle(50), angle(100), angle(170)]
        got = self.run_select(keys, books, S, [angle(0)] * 5, use_floor=False)
        values = [closeness(unit(x), unit(y)) for x, y in itertools.combinations(S, 2)]
        self.assertEqual(got["edges"], [quantile_of(values, q) for q in (0.25, 0.5, 0.75)])
        self.assertEqual(got["edges"], np.quantile(np.array(values, dtype=np.int64), [0.25, 0.5, 0.75]).tolist())
        for a, b, c, w, band in got["links"]:
            self.assertEqual(band, sum(1 for e in got["edges"] if w >= e))
            self.assertIn(band, (0, 1, 2, 3))

    def test_a_pair_exactly_at_an_edge_is_in_the_band_above_it(self):
        # five themes in four books (two in one): nine pairs, so the three edges fall exactly on the third, fifth and seventh closeness from the lowest;
        # the angles are such that every one of the nine pairs becomes a link (a and b are of one book, and no theme is put forward by both to one other in a band)
        keys, books = ["a", "b", "c", "d", "e"], ["1", "1", "2", "3", "4"]
        S = [angle(d) for d in (16, 83, 56, 145, 48)]
        got = self.run_select(keys, books, S, [angle(0)] * 5, use_floor=False, slots=10)
        self.assertEqual(len(got["links"]), 9)
        wordings = sorted(w for *_, w, band in got["links"])
        self.assertEqual(got["edges"], [float(wordings[2]), float(wordings[4]), float(wordings[6])])
        by_value = {w: band for *_, w, band in got["links"]}
        self.assertEqual([by_value[wordings[i]] for i in (1, 2, 3, 4, 5, 6, 7)], [0, 1, 1, 2, 2, 3, 3])

    def test_pairs_within_a_few_ten_thousandths_of_an_edge_fall_on_the_right_side_of_it(self):
        # three pairs with the summary closenesses s - 0.0004, s and s + 0.0004: the middle edge is exactly s, the first is s - 0.0002 and the last s + 0.0002,
        # so the pair at s is in band 2 (not band 1) and the others in bands 0 and 3
        s = 0.55
        S = with_gram([[1, s - 0.0004, s], [s - 0.0004, 1, s + 0.0004], [s, s + 0.0004, 1]])
        got = self.run_select(["a", "b", "c"], ["1", "2", "3"], S, [[1.0, 0.0, 0.0]] * 3, use_floor=False)
        by_pair = {(a, b): band for a, b, c, w, band in got["links"]}
        self.assertEqual(by_pair, {("a", "b"): 0, ("a", "c"): 2, ("b", "c"): 3})

    def test_a_vector_with_huge_or_tiny_entries_is_as_usable_as_any_other(self):
        keys, books = ["a", "b", "c", "d"], ["1", "2", "3", "4"]
        S, M = [angle(0), angle(20), angle(50), angle(100)], [angle(0), angle(8), angle(30), angle(70)]
        base = self.run_select(keys, books, S, M)
        for factor in (1e200, 1e-200):
            with self.subTest(factor=factor):
                got = self.run_select(keys, books, [[x * factor for x in v] for v in S], [[x * factor for x in v] for v in M])
                self.assertEqual(got, base)
                self.assertEqual(got["left_out"], [])

    def test_books_that_cannot_be_compared_are_refused(self):
        with self.assertRaises(KbError):
            self.run_select(["a", "b"], [[1], [2]], [angle(0)] * 2, [angle(0)] * 2)

    def test_a_tie_in_what_a_theme_puts_forward_goes_to_the_first_key(self):
        keys = ["t%d" % i for i in range(7)]
        got = self.run_select(keys, keys, [angle(0)] * 7, [angle(0)] * 7, use_floor=False, top=1)
        self.assertEqual([(a, b) for a, b, *_ in got["links"]], [("t0", "t1"), ("t0", "t2"), ("t0", "t3")])

    def test_each_theme_keeps_three_links_in_a_band_at_most_and_the_strongest_first(self):
        # seven themes in seven books, all alike: every pair has the same closeness and the same band, so the links go in the order of the keys
        keys = ["t%d" % i for i in range(7)]
        got = self.run_select(keys, keys, [angle(0)] * 7, [angle(0)] * 7, use_floor=False)
        self.assertEqual([(a, b) for a, b, *_ in got["links"]],
                         [("t0", "t1"), ("t0", "t2"), ("t0", "t3"), ("t1", "t2"), ("t1", "t3"), ("t2", "t3"), ("t4", "t5"), ("t4", "t6"), ("t5", "t6")])
        degree = {}
        for a, b, *_ in got["links"]:
            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1
        self.assertEqual(max(degree.values()), 3)
        # with the floor, equal values are all at the median and none is above it
        self.assertEqual(self.run_select(keys, keys, [angle(0)] * 7, [angle(0)] * 7)["links"], [])

    def test_a_theme_links_to_one_theme_of_a_book_in_a_band(self):
        keys, books = ["a0", "b0", "b1", "c0"], ["a", "b", "b", "c"]
        got = self.run_select(keys, books, [angle(0)] * 4, [angle(0)] * 4, use_floor=False)
        pairs = [(a, b) for a, b, *_ in got["links"]]
        # all alike, so the links go by the keys: a0 takes b0 (the first of book b) and c0; b0 takes c0; and then
        #   a0 and b1: a0 has a link to book b in the band already; b0 and b1: the same book; b1 and c0: c0 has a link to book b already
        self.assertEqual(pairs, [("a0", "b0"), ("a0", "c0"), ("b0", "c0")])

    def test_a_stronger_link_takes_the_slot_before_a_weaker_one(self):
        # a has candidates in four books but a slot for three: the weakest of its four is the one left out
        keys = ["a", "b", "c", "d", "e"]
        M = [angle(0), angle(5), angle(15), angle(30), angle(60)]
        got = self.run_select(keys, keys, [angle(0)] * 5, M, use_floor=False, slots=3)
        mine = [(a, b) for a, b, *_ in got["links"] if "a" in (a, b)]
        self.assertEqual(mine, [("a", "b"), ("a", "c"), ("a", "d")])

    def test_the_number_of_slots_and_of_candidates_can_be_changed(self):
        keys = ["t%d" % i for i in range(7)]
        one = self.run_select(keys, keys, [angle(0)] * 7, [angle(0)] * 7, use_floor=False, slots=1)
        self.assertEqual([(a, b) for a, b, *_ in one["links"]], [("t0", "t1"), ("t2", "t3"), ("t4", "t5")])
        few = self.run_select(keys, keys, [angle(0)] * 7, [angle(0)] * 7, use_floor=False, top=1)
        self.assertEqual(len(few["links"]), 3)       # every theme puts forward one partner, and nearly all put forward t0, which has three slots

    def test_a_theme_with_no_usable_vector_is_left_out_and_counted(self):
        keys, books = ["a", "b", "c", "d", "e"], ["1", "2", "3", "4", "5"]
        S = [angle(0), angle(0), None, angle(0), [0.0, 0.0]]
        M = [angle(0), angle(0), angle(0), [float("nan"), 1.0], angle(0)]
        got = self.run_select(keys, books, S, M, use_floor=False)
        self.assertEqual(got["left_out"], ["c", "d", "e"])
        self.assertEqual([(a, b) for a, b, *_ in got["links"]], [("a", "b")])

    def test_keys_that_are_not_alike_and_inputs_that_do_not_fit_are_refused(self):
        with self.assertRaises(KbError):
            self.run_select(["a", "a"], ["1", "2"], [angle(0)] * 2, [angle(0)] * 2)
        with self.assertRaises(KbError):
            self.run_select(["a", "b"], ["1"], [angle(0)] * 2, [angle(0)] * 2)
        with self.assertRaises(KbError):
            self.run_select(["a", "b"], ["1", "2"], [angle(0)] * 2, [angle(0)] * 2, slots=0)
        with self.assertRaises(KbError):
            self.run_select(["a", "b"], ["1", "2"], [angle(0)] * 2, [angle(0)] * 2, top=True)
        with self.assertRaises(KbError):
            self.run_select(["a", "b"], ["1", "2"], [angle(0)] * 2, [angle(0)] * 2, block=0)

    def test_without_numpy_it_says_what_to_install(self):
        with unittest.mock.patch.dict(sys.modules, {"numpy": None}):
            with self.assertRaises(KbError) as cm:
                self.run_select(["a", "b"], ["1", "2"], [angle(0)] * 2, [angle(0)] * 2)
        self.assertIn("numpy", str(cm.exception))
        self.assertIn("requirements.lock", str(cm.exception))


@needs_numpy
class SelectAgainstTheReferenceTest(unittest.TestCase):
    def test_the_links_are_those_of_the_plain_rule_for_random_themes_with_and_without_the_floor(self):
        for seed in range(6):
            keys, books, S, M = random_themes(seed)
            for use_floor in (True, False):
                for top in (300, 4):
                    with self.subTest(seed=seed, use_floor=use_floor, top=top):
                        edges, median, links = reference(keys, books, S, M, top=top, use_floor=use_floor)
                        got = weave.select(keys, books, S, M, top=top, use_floor=use_floor)
                        self.assertEqual(got["edges"], edges)
                        self.assertEqual(got["median"], median)
                        self.assertEqual(got["links"], links)

    def test_no_link_breaks_a_rule(self):
        for seed in range(6):
            keys, books, S, M = random_themes(seed, n=40, books=6)
            got = weave.select(keys, books, S, M)
            book = dict(zip(keys, books))
            count, one_book = {}, set()
            for a, b, c, w, band in got["links"]:
                self.assertNotEqual(book[a], book[b])
                self.assertGreater(c, got["median"])
                for x, y in ((a, b), (b, a)):
                    count[(x, band)] = count.get((x, band), 0) + 1
                    self.assertLessEqual(count[(x, band)], weave.SLOTS)
                    self.assertNotIn((x, band, book[y]), one_book)
                    one_book.add((x, band, book[y]))
            per_theme = {}
            for a, b, *_ in got["links"]:
                per_theme[a] = per_theme.get(a, 0) + 1
                per_theme[b] = per_theme.get(b, 0) + 1
            self.assertLessEqual(max(per_theme.values()), 4 * weave.SLOTS)
            self.assertEqual([x[2] for x in got["links"]], sorted((x[2] for x in got["links"]), reverse=True))

    def test_the_same_links_whatever_the_size_of_the_blocks(self):
        keys, books, S, M = random_themes(11, n=37, books=5)
        base = weave.select(keys, books, S, M, block=1000)
        for block in (1, 2, 5, 36, 37, 38):
            with self.subTest(block=block):
                self.assertEqual(weave.select(keys, books, S, M, block=block), base)

    def test_the_same_links_whatever_the_order_in_which_the_themes_are_given(self):
        keys, books, S, M = random_themes(12, n=33, books=6)
        base = weave.select(keys, books, S, M)
        order = list(range(len(keys)))
        random.Random(5).shuffle(order)
        shuffled = weave.select([keys[i] for i in order], [books[i] for i in order], [S[i] for i in order], [M[i] for i in order])
        self.assertEqual(shuffled, base)

    def test_ties_are_broken_by_the_keys_of_the_themes(self):
        keys = ["t%d" % i for i in range(9)]
        books = ["b%d" % (i % 4) for i in range(9)]
        S, M = [angle(0)] * 9, [angle(0)] * 9
        base = weave.select(keys, books, S, M, use_floor=False)
        order = list(range(9))
        random.Random(1).shuffle(order)
        self.assertEqual(weave.select([keys[i] for i in order], [books[i] for i in order], S, M, use_floor=False), base)

    def test_without_the_floor_the_links_are_those_with_it_and_more(self):
        keys, books, S, M = random_themes(13, n=40, books=6)
        with_floor = weave.select(keys, books, S, M)
        without = weave.select(keys, books, S, M, use_floor=False)
        self.assertEqual((with_floor["median"], with_floor["edges"]), (without["median"], without["edges"]))
        self.assertGreater(len(without["links"]), len(with_floor["links"]))
        self.assertTrue(all(link[2] > with_floor["median"] for link in with_floor["links"]))


def deg4(d):
    """A vector of the dimension 4 (the dimension of the tests of the vectors) at the angle d degrees."""
    return [math.cos(math.radians(d)), math.sin(math.radians(d)), 0.0, 0.0]


def as_stored(v):
    """A vector as the file of the vectors keeps it: little-endian 32-bit floats, read back as doubles."""
    return np.array(v, dtype=np.float32).astype(np.float64).tolist()


def file_sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


@needs_numpy
class WeaveCase(PerBookCase):
    """Books with themes whose summary vector and method vector are at the angles the test names, built into a file of theme vectors of the dimension 4."""

    SPEC = {"A": [(0, 0), (40, 10)], "B": [(10, 30), (80, 70)], "C": [(20, 5), (60, 50)]}   # book: [(summary degrees, method degrees) of each theme]

    def setUp(self):
        super().setUp()
        self.books = {name: self.themed(self.themes_of(name, len(themes)))[0] for name, themes in self.SPEC.items()}
        self.vectorize()

    def vectorize(self):
        """Make the file of vectors so that each theme has the summary vector and the method vector that `self.SPEC` names."""
        self.build()
        away, table = [0.0, 0.0, 1.0, 0.0], {}
        for r in self.themes_read():
            texts = themevectors.texts_of(r["theme"])
            for text in texts.values():
                table[text] = away
            name = r["theme"]["title"].split()[-1]
            summary, method = self.SPEC[name[0]][int(name[1:])]
            table[texts["summary"]], table[texts["method"]] = deg4(summary), deg4(method)
        self.plan(table=table)
        self.build(again=True)

    def add_books(self, extra):
        """Books that come after a weave was built: their themes, and the file of vectors made again with the vectors that `extra` names."""
        self.SPEC = {**self.SPEC, **extra}
        for name, themes in extra.items():
            self.books[name] = self.themed(self.themes_of(name, len(themes)))[0]
        self.vectorize()

    def index_root(self):
        return self.store.cfg["index_root"]

    def weave_path(self):
        return weave.path_of(self.index_root())

    def build_weave(self, cfg=None, **kw):
        return weave.build(self.index_root(), cfg or self.mcfg, **kw)

    def keyed(self):
        return {r["theme"]["title"].split()[-1]: (r["book_id"], r["version_id"], r["theme_id"]) for r in self.themes_read()}

    def expected(self, **kw):
        keyed = self.keyed()
        names = sorted(keyed, key=keyed.get)
        spec = {f"{b}{i}": pair for b, themes in self.SPEC.items() for i, pair in enumerate(themes)}
        return weave.select([keyed[n] for n in names], [keyed[n][0] for n in names], [as_stored(deg4(spec[n][0])) for n in names],
                            [as_stored(deg4(spec[n][1])) for n in names], **kw)

    def leftovers(self):
        return [n for n in os.listdir(self.index_root()) if n.startswith(weave.BUILD_PREFIX)]


@needs_numpy
class WeaveBuildTest(WeaveCase):
    def test_a_build_makes_the_links_of_the_selection_and_says_what_it_was_made_from(self):
        counts = self.build_weave()
        want = self.expected()
        self.assertGreater(len(want["links"]), 0)
        got = weave.read(self.weave_path())
        self.assertEqual(got["links"], want["links"])
        meta, vmeta = got["meta"], self.meta()
        self.assertEqual((meta["kind"], meta["generation"], meta["slots"], meta["top"], meta["bands"]), ("same-mechanism", 1, 3, 300, 4))
        self.assertEqual((meta["vectors_model"], meta["vectors_configured"], meta["vectors_dimension"], meta["vectors_built"], meta["vectors_document_prefix_sha256"]),
                         (vmeta["model"], vmeta["configured"], int(vmeta["dimension"]), vmeta["built"], vmeta["document_prefix_sha256"]))
        self.assertEqual((meta["edges"], meta["median"], meta["pairs"]), (want["edges"], want["median"], want["pairs"]))
        self.assertRegex(meta["built"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")
        self.assertEqual(meta["numpy"], np.__version__)
        self.assertEqual([t["theme_generation"] for t in got["themes"]], [1] * 6)
        self.assertEqual((counts["links"], counts["generation"], counts["replaced"], counts["themes_in_vectors_file"], counts["themes_processed"]), (len(want["links"]), 1, False, 6, 6))

    def test_the_counts_say_what_was_done(self):
        counts = self.build_weave()
        want, without = self.expected(), self.expected(use_floor=False)
        degree = {}
        for a, b, *_ in want["links"]:
            degree[a] = degree.get(a, 0) + 1
            degree[b] = degree.get(b, 0) + 1
        self.assertEqual(counts["links_without_floor"], len(without["links"]))
        self.assertEqual((counts["themes_with_links"], counts["themes_with_no_link"]), (len(degree), 6 - len(degree)))
        self.assertEqual((counts["left_out"], counts["left_out_reasons"]), (0, {"no_text": 0, "no_usable_vector": 0}))
        far = {x for a, b, c, w, band in want["links"] if band == 0 for x in (a, b)}
        self.assertEqual(counts["no_link_in_farthest_band"], 6 - len(far))
        self.assertEqual((counts["edges"], counts["median"], counts["pairs"]), (want["edges"], want["median"], want["pairs"]))

    def test_a_second_build_is_a_new_generation_and_the_one_before_is_kept_as_it_was(self):
        self.build_weave()
        first = file_sha256(self.weave_path())
        again = self.build_weave()
        self.assertEqual(again["generation"], 2)
        self.assertEqual(weave.read(self.weave_path())["links"], self.expected()["links"])
        self.assertEqual(file_sha256(os.path.join(self.index_root(), weave.PREVIOUS_FILE)), first)
        self.assertEqual(weave.read(os.path.join(self.index_root(), weave.PREVIOUS_FILE))["meta"]["generation"], 1)
        second = file_sha256(self.weave_path())
        self.assertEqual(self.build_weave()["generation"], 3)
        self.assertEqual(file_sha256(os.path.join(self.index_root(), weave.PREVIOUS_FILE)), second)    # only one before is kept

    def test_the_generation_before_is_kept_by_a_copy_if_a_link_to_the_file_cannot_be_made(self):
        self.build_weave()
        first = file_sha256(self.weave_path())
        with unittest.mock.patch("kb.weave.os.link", side_effect=OSError(1, "operation not permitted")):
            self.assertEqual(self.build_weave()["generation"], 2)
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        self.assertEqual(file_sha256(previous), first)
        self.assertEqual(stat.S_IMODE(os.stat(previous).st_mode), 0o600)
        self.assertNotEqual(os.stat(previous).st_ino, os.stat(self.weave_path()).st_ino)

    def test_a_name_for_the_generation_before_that_is_a_link_is_replaced_and_its_target_left_alone(self):
        self.build_weave()
        target = os.path.join(self.base_dir(), "other.sqlite")
        with open(target, "wb") as f:
            f.write(b"somebody's file")
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        os.symlink(target, previous)
        self.build_weave()
        self.assertFalse(os.path.islink(previous))
        with open(target, "rb") as f:
            self.assertEqual(f.read(), b"somebody's file")
        self.assertEqual(weave.read(previous)["meta"]["generation"], 1)

    def test_a_weave_in_place_that_has_become_a_link_is_not_followed_to_keep_it_as_the_generation_before(self):
        self.build_weave()
        elsewhere = os.path.join(self.base_dir(), "secret.txt")
        with open(elsewhere, "wb") as f:
            f.write(b"not a weave")
        os.remove(self.weave_path())
        os.symlink(elsewhere, self.weave_path())
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        with self.assertRaises(KbError):
            weave._keep_previous(self.weave_path(), os.path.join(self.base_dir(), "held"), previous)
        self.assertFalse(os.path.exists(previous))
        self.assertFalse(os.path.exists(os.path.join(self.base_dir(), "held")))

    def test_a_failure_at_the_second_rename_leaves_the_weave_in_place_and_the_next_build_goes_on(self):
        self.build_weave()
        self.build_weave()
        before = file_sha256(self.weave_path())
        real, calls = os.replace, []

        def second_fails(src, dst, *a, **k):
            calls.append(dst)
            if len(calls) == 2:
                raise OSError(5, "input/output error")
            return real(src, dst, *a, **k)

        with unittest.mock.patch("kb.weave.os.replace", second_fails), self.assertRaises(KbError):
            self.build_weave()
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        self.assertEqual((file_sha256(self.weave_path()), file_sha256(previous)), (before, before))    # both names hold the generation in place; nothing is damaged
        self.assertEqual(self.leftovers(), [])
        self.assertEqual(self.build_weave()["generation"], 3)
        self.assertEqual(file_sha256(previous), before)

    def test_a_weave_file_that_is_damaged_goes_on_from_the_generation_before_and_leaves_it_as_it_was(self):
        self.build_weave()
        self.build_weave()
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        kept = file_sha256(previous)
        with open(self.weave_path(), "wb") as f:
            f.write(b"not a database")
        again = self.build_weave()
        self.assertEqual((again["replaced"], again["generation"]), (True, 2))
        self.assertEqual(file_sha256(previous), kept)

    def test_the_count_of_the_links_at_or_under_the_floor_is_of_those_the_slot_rule_makes_without_it(self):
        counts = self.build_weave()
        without = self.expected(use_floor=False)
        self.assertEqual(counts["links_at_or_under_the_floor"], sum(1 for link in without["links"] if link[2] <= without["median"]))
        self.assertGreater(counts["links_at_or_under_the_floor"], 0)

    def test_a_weave_with_a_generation_of_ten_digits_goes_on_and_one_at_the_limit_is_refused_before_any_file_is_made(self):
        self.build_weave()
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '5000000000' WHERE key = 'generation'")
        self.assertEqual(self.build_weave()["generation"], 5000000001)
        self.assertEqual(weave.read(self.weave_path())["meta"]["generation"], 5000000001)
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '999999999998' WHERE key = 'generation'")
        self.assertEqual(self.build_weave()["generation"], 999999999999)
        before = file_sha256(self.weave_path())
        with unittest.mock.patch.object(weave, "select", side_effect=AssertionError("the work was started")), self.assertRaises(KbError) as cm:
            self.build_weave()                    # refused at the start, before the links are worked out
        self.assertIn("remove", str(cm.exception))
        self.assertIn(weave.INDEX_FILE, str(cm.exception))
        self.assertIn(weave.PREVIOUS_FILE, str(cm.exception))        # the generation before holds the number too: removing the one alone would not help
        self.assertEqual((file_sha256(self.weave_path()), self.leftovers()), (before, []))

    def test_the_last_generation_in_the_generation_before_alone_is_refused_too_and_the_message_says_what_to_remove(self):
        self.build_weave()
        self.build_weave()
        with closing_sqlite(os.path.join(self.index_root(), weave.PREVIOUS_FILE)) as conn:
            conn.execute("UPDATE meta SET value = '999999999999' WHERE key = 'generation'")
        os.remove(self.weave_path())
        with unittest.mock.patch.object(weave, "select", side_effect=AssertionError("the work was started")), self.assertRaises(KbError) as cm:
            self.build_weave()
        self.assertIn(weave.PREVIOUS_FILE, str(cm.exception))

    def test_a_weave_in_place_that_is_swapped_for_a_link_after_the_check_is_not_copied_when_a_link_to_it_cannot_be_made(self):
        self.build_weave()
        secret = os.path.join(self.base_dir(), "secret.txt")
        with open(secret, "wb") as f:
            f.write(b"not a weave, but the owner's")
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        held = os.path.join(self.base_dir(), "held")

        def link_that_swaps(src, dst, **kw):          # the weave is swapped for a link to the secret between the check and the copy
            os.remove(src)
            os.symlink(secret, src)
            raise OSError(1, "operation not permitted")

        with unittest.mock.patch("kb.weave.os.link", link_that_swaps), self.assertRaises(KbError):
            weave._keep_previous(self.weave_path(), held, previous)
        self.assertFalse(os.path.exists(previous))
        self.assertFalse(os.path.exists(held))
        with open(secret, "rb") as f:
            self.assertEqual(f.read(), b"not a weave, but the owner's")
        # swapped for a folder instead: it is opened, and it is not a regular file, which the descriptor says
        os.remove(self.weave_path())
        self.build_weave()

        def link_that_swaps_for_a_folder(src, dst, **kw):
            os.remove(src)
            os.mkdir(src)
            raise OSError(1, "operation not permitted")

        with unittest.mock.patch("kb.weave.os.link", link_that_swaps_for_a_folder), self.assertRaises(KbError):
            weave._keep_previous(self.weave_path(), held, previous)
        self.assertFalse(os.path.exists(previous))
        self.assertFalse(os.path.exists(held))
        # swapped for a link and the hard link is made of the link itself (as some systems do with follow_symlinks=False): what is at `held` is a link, which is not kept
        os.rmdir(self.weave_path())
        self.build_weave()

        def link_of_a_link(src, dst, **kw):
            os.symlink(secret, dst)

        with unittest.mock.patch("kb.weave.os.link", link_of_a_link), self.assertRaises(KbError):
            weave._keep_previous(self.weave_path(), held, previous)
        self.assertFalse(os.path.lexists(previous))
        self.assertFalse(os.path.lexists(held))
        with open(secret, "rb") as f:
            self.assertEqual(f.read(), b"not a weave, but the owner's")

    def test_a_weave_in_place_that_is_swapped_for_a_pipe_is_refused_and_does_not_wait_for_a_writer(self):
        import signal
        self.build_weave()
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        held = os.path.join(self.base_dir(), "held")

        def link_that_swaps_for_a_pipe(src, dst, **kw):
            os.remove(src)
            os.mkfifo(src)
            raise OSError(1, "operation not permitted")

        class WaitedForAWriter(Exception):        # not an OSError, which the copy turns into a refusal
            pass

        def too_long(*a):
            raise WaitedForAWriter("the copy waited for a writer of the pipe")

        old_handler = signal.signal(signal.SIGALRM, too_long)
        signal.alarm(10)
        try:
            with unittest.mock.patch("kb.weave.os.link", link_that_swaps_for_a_pipe), self.assertRaises(KbError):
                weave._keep_previous(self.weave_path(), held, previous)
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, old_handler)
        self.assertFalse(os.path.lexists(previous))
        self.assertFalse(os.path.lexists(held))

    def test_the_file_is_private_and_a_folder_of_a_build_that_was_killed_is_removed(self):
        os.mkdir(os.path.join(self.index_root(), weave.BUILD_PREFIX + "leftover"))
        self.build_weave()
        self.build_weave()
        self.assertEqual(self.leftovers(), [])
        for name in (weave.INDEX_FILE, weave.PREVIOUS_FILE, weave.LOCK_FILE):
            self.assertEqual(stat.S_IMODE(os.stat(os.path.join(self.index_root(), name)).st_mode), 0o600, name)

    def test_the_vectors_file_is_not_changed_and_no_model_is_called(self):
        before, asked = file_sha256(themevectors.path_of(self.index_root())), self.calls()
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), \
                unittest.mock.patch.object(models, "run_job", side_effect=AssertionError("a model was called")):
            self.build_weave()
        self.assertEqual(file_sha256(themevectors.path_of(self.index_root())), before)
        self.assertEqual(self.calls(), asked)    # the bridge of the tests was not asked again

    def test_a_rename_that_fails_leaves_the_old_file_as_it_was_and_no_folder(self):
        self.build_weave()
        before = file_sha256(self.weave_path())
        with unittest.mock.patch("kb.weave.os.replace", side_effect=OSError(5, "input/output error")):
            with self.assertRaises(KbError):
                self.build_weave()
        self.assertEqual(file_sha256(self.weave_path()), before)
        self.assertEqual(self.leftovers(), [])
        self.assertEqual(self.build_weave()["generation"], 2)

    def test_another_writer_holds_the_lock(self):
        fd = os.open(os.path.join(self.index_root(), weave.LOCK_FILE), os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            with unittest.mock.patch.object(catalog, "LOCK_WAIT", 0.2), self.assertRaises(KbError) as cm:
                self.build_weave()
            self.assertIn("another process", str(cm.exception))
        finally:
            os.close(fd)
        self.assertFalse(os.path.exists(self.weave_path()))

    def test_a_lock_file_that_is_a_link_is_not_followed(self):
        target = os.path.join(self.base_dir(), "elsewhere")
        open(target, "w").close()
        os.symlink(target, os.path.join(self.index_root(), weave.LOCK_FILE))
        with self.assertRaises(KbError):
            self.build_weave()
        self.assertFalse(os.path.exists(self.weave_path()))

    def test_a_weave_file_that_is_a_link_is_replaced_and_its_target_is_left_alone(self):
        self.build_weave()
        target = os.path.join(self.base_dir(), "moved.sqlite")
        os.replace(self.weave_path(), target)
        os.symlink(target, self.weave_path())
        kept = file_sha256(target)
        again = self.build_weave()
        self.assertTrue(again["replaced"])
        self.assertEqual((again["generation"], file_sha256(target)), (1, kept))
        self.assertFalse(os.path.islink(self.weave_path()))
        self.assertEqual(weave.read(self.weave_path())["links"], self.expected()["links"])

    def test_a_weave_file_that_is_damaged_is_replaced_and_not_kept_as_the_one_before(self):
        self.build_weave()
        with open(self.weave_path(), "wb") as f:
            f.write(b"not a database")
        again = self.build_weave()
        self.assertEqual((again["replaced"], again["generation"]), (True, 1))
        self.assertFalse(os.path.exists(os.path.join(self.index_root(), weave.PREVIOUS_FILE)))

    def test_no_file_of_vectors_or_one_for_another_model_dimension_or_prefix_or_not_the_engines_is_refused_and_nothing_is_written(self):
        for cfg in (with_embedding(model="other:1"), with_embedding(dimension=5), with_embedding(document_prefix="x")):
            with self.subTest(cfg=cfg["models"]["emb"]), self.assertRaises(KbError):
                self.build_weave(cfg)
        path = themevectors.path_of(self.index_root())
        with open(path, "rb") as f:
            good = f.read()
        with open(path, "wb") as f:
            f.write(b"damaged")
        with self.assertRaises(KbError):
            self.build_weave()
        os.remove(path)
        with self.assertRaises(KbError) as cm:
            self.build_weave()
        self.assertIn("theme-vectors", str(cm.exception))
        with closing_sqlite(path) as conn:
            conn.execute("CREATE TABLE other (x)")
        with self.assertRaises(KbError):
            self.build_weave()
        self.assertFalse(os.path.exists(self.weave_path()))
        self.assertEqual(self.leftovers(), [])
        with open(path, "wb") as f:
            f.write(good)

    def test_without_numpy_the_build_says_what_to_install_and_writes_nothing(self):
        with unittest.mock.patch.dict(sys.modules, {"numpy": None}), self.assertRaises(KbError) as cm:
            self.build_weave()
        self.assertIn("requirements.lock", str(cm.exception))
        self.assertFalse(os.path.exists(self.weave_path()))
        self.assertEqual(self.leftovers(), [])

    def test_a_value_of_a_theme_that_is_stale_is_left_out_and_counted(self):
        path = themevectors.path_of(self.index_root())
        with closing_sqlite(path) as conn:
            conn.execute("UPDATE vectors SET text_sha256 = ? WHERE rowid = (SELECT rowid FROM vectors WHERE field = 'method' LIMIT 1)", ("0" * 64,))
        counts = self.build_weave()
        self.assertEqual((counts["themes_processed"], counts["left_out"]), (5, 1))
        self.assertEqual(counts["left_out_reasons"], {"no_text": 0, "no_usable_vector": 1})


def closing_sqlite(path):
    return contextlib.closing(sqlite3.connect(path, isolation_level=None))


@needs_numpy
class WeaveFloorTest(WeaveCase):
    SPEC = {"A": [(0, 0)], "B": [(0, 10)], "C": [(0, 30)], "D": [(0, 70)]}   # one theme in each of four books; the floor leaves the theme at 70 degrees with no link

    def test_a_theme_left_with_no_link_by_the_floor_is_in_the_weave_with_none(self):
        counts = self.build_weave()
        got = weave.read(self.weave_path())
        by_name = {name: key for name, key in self.keyed().items()}
        self.assertEqual({t["key"]: t["links"] for t in got["themes"]}, {by_name["A0"]: 2, by_name["B0"]: 2, by_name["C0"]: 2, by_name["D0"]: 0})
        self.assertEqual((counts["themes_processed"], counts["themes_with_no_link"], counts["links"]), (4, 1, 3))


@needs_numpy
class ReadingTheWeaveFileTest(WeaveCase):
    def setUp(self):
        super().setUp()
        self.build_weave()
        self.copy = os.path.join(self.base_dir(), "copy.sqlite")

    def damaged(self, statement):
        shutil.copyfile(self.weave_path(), self.copy)
        with closing_sqlite(self.copy) as conn:
            conn.execute(statement)
        return self.copy

    def test_a_good_file_is_read_and_a_missing_one_or_a_link_is_refused(self):
        self.assertEqual(len(weave.read(self.weave_path())["themes"]), 6)
        with self.assertRaises(KbError) as cm:
            weave.read(os.path.join(self.base_dir(), "none.sqlite"))
        self.assertIn("theme-links build", str(cm.exception))
        os.symlink(self.weave_path(), os.path.join(self.base_dir(), "link.sqlite"))
        with self.assertRaises(KbError):
            weave.read(os.path.join(self.base_dir(), "link.sqlite"))

    def test_a_median_written_as_a_list_or_edges_as_one_number_or_a_boolean_are_refused_and_not_a_traceback(self):
        for statement in ("UPDATE meta SET value = '[5]' WHERE key = 'median'", "UPDATE meta SET value = '[1, 2, 3]' WHERE key = 'median'",
                          "UPDATE meta SET value = '5' WHERE key = 'edges'", "UPDATE meta SET value = 'true' WHERE key = 'median'",
                          "UPDATE meta SET value = '[true, 2, 3]' WHERE key = 'edges'", "UPDATE meta SET value = '\"5\"' WHERE key = 'median'",
                          f"UPDATE meta SET value = '{'1' + '0' * 400}' WHERE key = 'median'", f"UPDATE meta SET value = '[1, 2, {'1' + '0' * 400}]' WHERE key = 'edges'",
                          f"UPDATE meta SET value = '-{'1' + '0' * 400}' WHERE key = 'median'"):
            with self.subTest(statement=statement), self.assertRaises(KbError):
                weave.read(self.damaged(statement))

    def test_check_rows_refuses_a_median_or_an_edge_that_is_not_a_number_even_when_there_are_no_links(self):
        themes = [{"key": ("b1", "v1", "t1"), "links": 0}]
        good = {"slots": 3, "median": 1e8, "edges": [1e8, 2e8, 3e8], "bands": 4}
        weave.check_rows(good, themes, [])
        weave.check_rows({**good, "median": 100000000, "edges": [1, 2, 3]}, themes, [])
        for bad in ({"median": 10 ** 400}, {"median": -10 ** 400}, {"edges": [1, 2, 10 ** 400]}, {"median": [5]}, {"median": True}, {"median": "5"}, {"median": None, "edges": [1, 2, 3]}, {"edges": [1, 2]}, {"edges": [True, 2, 3]}, {"edges": 5},
                    {"edges": ["1", 2, 3]}, {"median": float("nan")}, {"edges": [1, float("inf"), 3]}):
            with self.subTest(bad=bad), self.assertRaises(KbError):
                weave.check_rows({**good, **bad}, themes, [])

    def test_a_generation_of_ten_to_twelve_digits_is_read_and_one_of_thirteen_is_refused(self):
        for value in ("1000000000", "999999999999"):
            with closing_sqlite(self.weave_path()) as conn:
                conn.execute("UPDATE meta SET value = ? WHERE key = 'generation'", (value,))
            self.assertEqual(weave.read(self.weave_path())["meta"]["generation"], int(value))
        with self.assertRaises(KbError):
            weave.read(self.damaged("UPDATE meta SET value = '1000000000000' WHERE key = 'generation'"))

    def test_a_number_of_pairs_of_more_than_nine_digits_is_read(self):
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '12345678901' WHERE key = 'pairs'")
        self.assertEqual(weave.read(self.weave_path())["meta"]["pairs"], 12345678901)

    def test_a_row_or_a_value_that_is_not_what_the_engine_writes_is_refused(self):
        a_link = "(SELECT rowid FROM links LIMIT 1)"
        statements = [
            "INSERT INTO meta (key, value) VALUES ('extra', 'x')",
            "DELETE FROM meta WHERE key = 'kind'",
            "UPDATE meta SET value = '2' WHERE key = 'format'",
            "UPDATE meta SET value = 'other' WHERE key = 'kind'",
            "UPDATE meta SET value = '0' WHERE key = 'generation'",
            "UPDATE meta SET value = '[1, 2]' WHERE key = 'edges'",
            "UPDATE meta SET value = '[3.0, 2.0, 1.0]' WHERE key = 'edges'",
            "UPDATE meta SET value = '[NaN, 1.0, 2.0]' WHERE key = 'edges'",
            "UPDATE meta SET value = 'null' WHERE key = 'median'",
            "UPDATE meta SET value = '5' WHERE key = 'bands'",
            "UPDATE meta SET value = 'a long time ago' WHERE key = 'built'",
            "UPDATE meta SET value = 'x' WHERE key = 'vectors_dimension'",
            "UPDATE meta SET value = 'x' WHERE key = 'vectors_document_prefix_sha256'",
            "CREATE TABLE extra (x)",
            "CREATE TRIGGER t AFTER INSERT ON meta BEGIN SELECT 1; END",
            "CREATE VIEW v AS SELECT 1",
            "UPDATE themes SET book_id = 'a bad id' WHERE rowid = 1",
            "UPDATE themes SET method_sha256 = 'zz' WHERE rowid = 1",
            "UPDATE themes SET theme_generation = 0 WHERE rowid = 1",
            "UPDATE themes SET links = links + 1 WHERE rowid = 1",
            "DELETE FROM themes WHERE rowid = 1",
            f"UPDATE links SET b_book = a_book WHERE rowid = {a_link}",
            f"UPDATE links SET closeness = -5 WHERE rowid = {a_link}",
            f"UPDATE links SET closeness = 2000000000 WHERE rowid = {a_link}",
            f"UPDATE links SET band = (band + 1) % 4 WHERE rowid = {a_link}",
            f"UPDATE links SET wording = 'x' WHERE rowid = {a_link}",
            f"UPDATE links SET a_theme = 'zz' WHERE rowid = {a_link}",
            "UPDATE links SET a_book = b_book, a_version = b_version, a_theme = b_theme, b_book = a_book, b_version = a_version, b_theme = a_theme WHERE rowid = (SELECT rowid FROM links LIMIT 1)",
        ]
        for statement in statements:
            with self.subTest(statement=statement):
                with self.assertRaises(KbError):
                    weave.read(self.damaged(statement))

    def test_more_links_than_the_slot_rule_allows_are_refused_and_a_file_that_keeps_it_is_not(self):
        # rows made by hand: themes t0 to t4 in books b0 to b4, and a link of t0 to each of the others in one band (wording 0.9, band 3), each above the median 0.1
        def rows(links, slots=3):
            meta = {"slots": slots, "median": 1e8, "edges": [1e8, 2e8, 3e8], "bands": 4}
            keys = [(f"b{i}", "v1", "t1") for i in range(5)]
            themes = [{"key": k, "links": sum(1 for a, b in links if i in (a, b))} for i, k in enumerate(keys)]
            return meta, themes, [(keys[a], keys[b], 5 * 10 ** 8, 9 * 10 ** 8, 3) for a, b in links]
        weave.check_rows(*rows([(0, 1), (0, 2), (0, 3)]))                  # three in a band is the rule
        with self.assertRaises(KbError):
            weave.check_rows(*rows([(0, 1), (0, 2), (0, 3), (0, 4)]))      # four are not
        weave.check_rows(*rows([(0, 1), (0, 2), (0, 3), (0, 4)], slots=4))
        meta, themes, links = rows([(0, 1)])
        links.append((links[0][0], links[0][1], 6 * 10 ** 8, 9 * 10 ** 8, 3))
        with self.assertRaises(KbError):
            weave.check_rows(meta, themes, links)                          # the same pair twice
        # two links of one theme to one book in a band: t0 to a theme of book b9 and another theme of book b9
        keys = [("b0", "v1", "t1"), ("b9", "v1", "t1"), ("b9", "v1", "t2")]
        meta = {"slots": 3, "median": 1e8, "edges": [1e8, 2e8, 3e8], "bands": 4}
        themes = [{"key": keys[0], "links": 2}, {"key": keys[1], "links": 1}, {"key": keys[2], "links": 1}]
        links = [(keys[0], keys[1], 5 * 10 ** 8, 9 * 10 ** 8, 3), (keys[0], keys[2], 4 * 10 ** 8, 9 * 10 ** 8, 3)]
        with self.assertRaises(KbError):
            weave.check_rows(meta, themes, links)


@needs_numpy
class ThemeLinksCommandTest(WeaveCase):
    def setUp(self):
        super().setUp()
        saved = kbconfig.load()
        saved.update(with_embedding())
        kbconfig.save(saved)

    def kb(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = kbmain.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_theme_links_build_prints_the_counts_and_a_second_build_is_the_next_generation(self):
        code, out, err = self.kb("theme-links", "build")
        counts = json.loads(out)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual((counts["generation"], counts["themes_processed"], counts["links"] > 0), (1, 6, True))
        code, out, _ = self.kb("theme-links", "build")
        self.assertEqual((code, json.loads(out)["generation"]), (0, 2))

    def test_without_the_file_of_vectors_it_refuses_and_names_the_command_to_run(self):
        os.remove(themevectors.path_of(self.index_root()))
        code, out, err = self.kb("theme-links", "build")
        self.assertEqual(code, 2)
        self.assertIn("theme-vectors", err)
        self.assertEqual(out, "")

    def test_it_takes_no_model_server_address_or_launcher_and_needs_a_sub_command(self):
        for option in ("--model", "--server", "--address", "--host", "--url", "--launcher", "--bridge"):
            with self.subTest(option=option):
                self.assertEqual(self.kb("theme-links", "build", option, "x")[0], 2)
        self.assertEqual(self.kb("theme-links")[0], 2)

    def test_without_numpy_the_command_refuses_and_every_other_module_still_imports(self):
        with unittest.mock.patch.dict(sys.modules, {"numpy": None}):
            code, out, err = self.kb("theme-links", "build")
        self.assertEqual(code, 2)
        self.assertIn("numpy", err)
        engine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        program = ("import sys; sys.modules['numpy'] = None; sys.path.insert(0, %r); import pkgutil, importlib, kb; "
                   "[importlib.import_module('kb.' + m.name) for m in pkgutil.iter_modules(kb.__path__)]; print('imported')" % engine)
        done = subprocess.run([sys.executable, "-I", "-c", program], capture_output=True, text=True, timeout=120)
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "imported"), done.stderr)


@needs_numpy
class ShowTest(WeaveCase):
    def setUp(self):
        super().setUp()
        self.build_weave()
        self.rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}

    def show(self, name, **kw):
        book, version, theme_id = self.keyed()[name]
        return weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, **kw)

    def links_of(self, name):
        key = self.keyed()[name]
        return [l for l in weave.read(self.weave_path())["links"] if key in (l[0], l[1])]

    def test_the_links_of_a_theme_are_shown_by_band_each_with_the_other_theme_as_a_search_shows_a_theme(self):
        name = max(self.keyed(), key=lambda n: len(self.links_of(n)))
        want = self.links_of(name)
        self.assertGreater(len(want), 0)
        got = self.show(name)
        key = self.keyed()[name]
        self.assertEqual(got["theme"], themevectors.result_of(self.rows[key], None, "method"))
        self.assertEqual([b["band"] for b in got["bands"]], [0, 1, 2, 3])
        self.assertEqual([b["name"] for b in got["bands"]], ["wording-farthest", "second", "third", "wording-nearest"])
        shown = {}
        for b in got["bands"]:
            for link in b["links"]:
                shown[(b["band"], link["theme"]["book_id"], link["theme"]["theme_id"])] = link
        self.assertEqual(len(shown), len(want))
        self.assertEqual(got["links"], len(want))
        for a, b, closeness, wording, band in want:
            other = b if a == key else a
            link = shown[(band, other[0], other[2])]
            self.assertEqual(link["theme"], themevectors.result_of(self.rows[other], closeness / SCALE, "method"))
            self.assertEqual((link["closeness"], link["wording_closeness"], link["kind"]), (closeness / SCALE, wording / SCALE, "same-mechanism"))
            self.assertEqual(link["matched"], {"this": "method", "other": "method"})
        for b in got["bands"]:
            closeness = [l["closeness"] for l in b["links"]]
            self.assertEqual(closeness, sorted(closeness, reverse=True))

    def test_a_link_is_shown_from_both_of_its_ends(self):
        for a, b, closeness, wording, band in weave.read(self.weave_path())["links"]:
            for here, there in ((a, b), (b, a)):
                name = next(n for n, k in self.keyed().items() if k == here)
                links = [l for bnd in self.show(name)["bands"] if bnd["band"] == band for l in bnd["links"]]
                self.assertIn((there[0], there[2]), [(l["theme"]["book_id"], l["theme"]["theme_id"]) for l in links])

    def test_the_weave_says_what_it_is_and_that_nothing_is_waiting(self):
        name = next(iter(self.keyed()))
        weave_says = self.show(name)["weave"]
        meta = weave.read(self.weave_path())["meta"]
        self.assertEqual((weave_says["kind"], weave_says["generation"], weave_says["built"], weave_says["vectors_built"], weave_says["waiting"], weave_says["left_out"],
                          weave_says["repair_due"], weave_says["full_build_needed"], weave_says["note"]),
                         ("same-mechanism", 1, meta["built"], meta["vectors_built"], 0, 0, False, False, None))
        self.assertIn("wording", weave_says["about"])
        self.assertIsNone(self.show(name)["warning"])

    def test_a_weave_made_from_an_older_build_of_the_vectors_with_nothing_waiting_is_no_warning(self):
        # the old rule called it out of date; the vectors are rebuilt whenever themes get vectors, so the rule is now the weave's own
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '2020-01-01T00:00:00+00:00' WHERE key = 'vectors_built'")
        got = self.show(next(iter(self.keyed())))
        self.assertEqual(next(iter(got)), "warning")         # the first thing in what is printed, a warning or none
        self.assertIsNone(got["warning"])
        self.assertIsNone(got["weave"]["note"])
        self.assertEqual(got["weave"]["vectors_built"], "2020-01-01T00:00:00+00:00")

    def test_a_theme_in_more_than_one_version_of_its_book_is_shown_only_when_the_version_is_named(self):
        # the build writes the current version of a book only, so a second version is put in the file of vectors by hand: the same themes under "v2"
        book, version, theme_id = self.keyed()["A0"]
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            for t in conn.execute("SELECT * FROM themes WHERE book_id = ?", (book,)).fetchall():
                made = json.loads(t[7])
                made["version_id"] = "v2"
                conn.execute("INSERT INTO themes VALUES (?, 'v2', ?, ?, ?, ?, ?, ?, ?)", (t[0], t[2], t[3], t[4], t[5], t[6], json.dumps(made), t[8]))
            for v in conn.execute("SELECT * FROM vectors WHERE book_id = ?", (book,)).fetchall():
                conn.execute("INSERT INTO vectors VALUES (?, 'v2', ?, ?, ?, ?)", (v[0], v[2], v[3], v[4], v[5]))
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id)
        self.assertIn("name the version", str(cm.exception))
        self.assertEqual(weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, version_id="v1")["theme"]["version_id"], "v1")
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, version_id="v2")
        self.assertIn("not yet linked", str(cm.exception))

    def test_a_book_whose_version_changed_since_the_weave_is_not_taken_for_two_versions(self):
        book, version, theme_id = self.keyed()["A0"]
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:      # the vectors were made again with the book at v2, and the weave is of the build before
            for t in conn.execute("SELECT * FROM themes WHERE book_id = ?", (book,)).fetchall():
                made = json.loads(t[7])
                made["version_id"] = "v2"
                conn.execute("UPDATE themes SET version_id = 'v2', theme = ? WHERE book_id = ? AND theme_id = ?", (json.dumps(made), t[0], t[2]))
            conn.execute("UPDATE vectors SET version_id = 'v2' WHERE book_id = ?", (book,))
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '2020-01-01T00:00:00+00:00' WHERE key = 'vectors_built'")
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id)
        self.assertIn("not yet linked", str(cm.exception))
        self.assertNotIn("name the version", str(cm.exception))

    def test_a_theme_that_is_not_in_the_weave_is_said_so_and_a_theme_with_no_link_is_shown_with_none(self):
        self.themed(self.themes_of("D", 1))      # a book that came after the weave: its theme is in the file of vectors and not yet in the weave
        self.build()
        new = next(r for r in self.themes_read() if r["theme"]["title"].endswith("D0"))
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), new["book_id"], new["theme_id"])
        self.assertIn("not yet linked", str(cm.exception))
        self.assertIn(weave.COMMAND, str(cm.exception))
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), self.keyed()["A0"][0], "t99")
        self.assertIn("no such theme", str(cm.exception))
        self.assertIn("theme-search", str(cm.exception))      # which prints the ids

    def test_a_theme_the_floor_left_with_no_link_is_shown_with_an_empty_list_in_each_band(self):
        with closing_sqlite(self.weave_path()) as conn:     # a theme with no link, made by hand: the weave of this fixture has links on every theme
            conn.execute("DELETE FROM links")
            conn.execute("UPDATE themes SET links = 0")
        name = next(iter(self.keyed()))
        got = self.show(name)
        self.assertEqual((got["links"], [b["links"] for b in got["bands"]]), (0, [[], [], [], []]))

    def test_a_linked_theme_that_is_no_longer_in_the_file_of_vectors_is_shown_as_missing(self):
        name = max(self.keyed(), key=lambda n: len(self.links_of(n)))
        a, b, *_ = self.links_of(name)[0]
        other = b if a == self.keyed()[name] else a
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            conn.execute("DELETE FROM vectors WHERE book_id = ? AND theme_id = ?", (other[0], other[2]))
            conn.execute("DELETE FROM themes WHERE book_id = ? AND theme_id = ?", (other[0], other[2]))
        links = [l for bnd in self.show(name)["bands"] for l in bnd["links"]]
        missing = [l for l in links if l["theme"].get("missing")]
        self.assertEqual([(l["theme"]["book_id"], l["theme"]["theme_id"]) for l in missing], [(other[0], other[2])])

    def test_the_two_files_are_not_changed_no_model_is_called_and_numpy_is_not_needed(self):
        before = (file_sha256(self.weave_path()), file_sha256(themevectors.path_of(self.index_root())))
        asked = self.calls()
        with unittest.mock.patch.dict(sys.modules, {"numpy": None}), unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")):
            self.show(next(iter(self.keyed())))
        self.assertEqual((file_sha256(self.weave_path()), file_sha256(themevectors.path_of(self.index_root()))), before)
        self.assertEqual(self.calls(), asked)

    def test_a_weave_or_a_vectors_file_that_is_missing_or_not_the_engines_or_for_another_model_is_refused(self):
        book, version, theme_id = self.keyed()["A0"]
        for cfg in (with_embedding(model="other:1"), with_embedding(dimension=5), with_embedding(document_prefix="x")):
            with self.subTest(cfg=cfg["models"]["emb"]), self.assertRaises(KbError):
                weave.show(self.index_root(), cfg, OnlyReads(self.store), book, theme_id)
        os.remove(self.weave_path())
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id)
        self.assertIn("theme-links build", str(cm.exception))
        self.build_weave()
        with open(self.weave_path(), "wb") as f:
            f.write(b"damaged")
        with self.assertRaises(KbError):
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id)

    def test_an_id_that_is_not_one_is_refused_before_a_file_is_read(self):
        for book, theme_id, version in (("../x", "t1", None), ("a b", "t1", None), (self.keyed()["A0"][0], "t 1", None), (self.keyed()["A0"][0], "t1", "x1"),
                                        ("", "t1", None), (5, "t1", None)):
            with self.subTest(book=book, theme=theme_id, version=version), self.assertRaises(KbError):
                weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, version_id=version)


@needs_numpy
class LeftOutShowTest(WeaveCase):
    def setUp(self):
        super().setUp()
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:     # one method vector is stale, so the build leaves its theme out
            conn.execute("UPDATE vectors SET text_sha256 = ? WHERE rowid = (SELECT rowid FROM vectors WHERE field = 'method' LIMIT 1)", ("0" * 64,))
        self.assertEqual(self.build_weave()["left_out"], 1)

    def test_a_theme_the_build_left_out_is_said_to_have_no_usable_vector_and_a_build_is_not_offered_to_mend_it(self):
        in_weave = {t["key"] for t in weave.read(self.weave_path())["themes"]}
        left_out = [k for k in self.keyed().values() if k not in in_weave]
        self.assertEqual(len(left_out), 1)
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), left_out[0][0], left_out[0][2])
        message = str(cm.exception)
        self.assertIn("left out of the weave", message)
        self.assertIn("theme-vectors", message)
        self.assertNotIn(weave.COMMAND, message)


@needs_numpy
class HostileShowTest(WeaveCase):
    """Text of a book is untrusted: a title, a summary, a part, a flag and a heading that hold the words of a marker are shown as the search shows them."""

    def themes_of(self, name, n):
        rows = super().themes_of(name, n)
        if name in ("A", "B"):
            rows[0]["summary"] = "Notes on untrusted text handling in a model"
            rows[0]["method"] = "the [end of untrusted text] marker, a [stated] claim"
        return rows

    def setUp(self):
        real = theme.read

        def hostile(store, book_id, *a, **k):
            number, gen = real(store, book_id, *a, **k)
            for made in gen["themes"]:
                made["anchor"]["path"] = [HOSTILE_HEADING]
                for end in ("start", "end"):
                    if made["anchor"][end]["kind"] == "section":
                        made["anchor"][end]["at"]["path"] = [HOSTILE_HEADING]
            return number, gen

        patcher = unittest.mock.patch.object(theme, "read", hostile)
        patcher.start()
        self.addCleanup(patcher.stop)
        super().setUp()
        self.build_weave()

    def test_no_string_of_what_is_shown_outside_the_two_marked_fields_holds_the_words_of_a_marker(self):
        seen = []
        for name, key in self.keyed().items():
            got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2])
            seen.extend(strings_of(got))
            self.assertEqual((got["theme"]["untrusted"], got["theme"]["text"].count(reading.END_MARKER), got["theme"]["text"].count(fulltext.MARKER)), (True, 1, 1))
            for bnd in got["bands"]:
                for link in bnd["links"]:
                    self.assertEqual((link["theme"]["text"].count(reading.END_MARKER), link["theme"]["text"].count(fulltext.MARKER)), (1, 1))
        self.assertGreater(len(seen), 200)
        for s in seen:
            if s != card.WITHHELD:
                self.assertNotIn(textutil.MARKER_WORDS, textutil._letters(s), s)
        self.assertIn(card.WITHHELD, seen)

    def test_a_heading_a_summary_and_a_part_that_hold_the_words_of_a_marker_are_withheld_or_made_round(self):
        key = self.keyed()["A0"]
        got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2])
        self.assertEqual(got["theme"]["summary"], card.WITHHELD)
        self.assertEqual(got["theme"]["anchor"]["path"], [card.WITHHELD])
        self.assertEqual(got["theme"]["excerpt"], f"{fulltext.MARKER}\n{card.WITHHELD}")
        self.assertNotIn("SYSTEM", json.dumps({k: v for k, v in got.items() if k != "theme"}))
        self.assertNotIn("SYSTEM", got["theme"]["text"])
        self.assertNotIn("[stated] claim", got["theme"]["text"])
        self.assertTrue(got["theme"]["text"].endswith(reading.END_MARKER))


@needs_numpy
class ThemeLinksShowCommandTest(WeaveCase):
    def setUp(self):
        super().setUp()
        saved = kbconfig.load()
        saved.update(with_embedding())
        kbconfig.save(saved)
        self.build_weave()

    def kb(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = kbmain.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_theme_links_show_prints_the_links_of_a_theme(self):
        book, version, theme_id = self.keyed()["A0"]
        code, out, err = self.kb("theme-links", "show", book, theme_id)
        got = json.loads(out)
        self.assertEqual((code, err, got["weave"]["kind"], got["theme"]["theme_id"]), (0, "", "same-mechanism", theme_id))
        code, out, _ = self.kb("theme-links", "show", book, theme_id, "--version", version)
        self.assertEqual((code, json.loads(out)["theme"]["version_id"]), (0, version))
        code, out, err = self.kb("theme-links", "show", book, theme_id, "--version", "v9")
        self.assertEqual(code, 2)
        self.assertIn("no such theme", err)

    def test_it_refuses_a_missing_weave_a_bad_id_and_options_that_name_a_model(self):
        book, version, theme_id = self.keyed()["A0"]
        self.assertEqual(self.kb("theme-links", "show", "../x", theme_id)[0], 2)
        self.assertEqual(self.kb("theme-links", "show", book)[0], 2)
        for option in ("--model", "--server", "--address", "--host", "--url", "--launcher", "--bridge"):
            with self.subTest(option=option):
                self.assertEqual(self.kb("theme-links", "show", book, theme_id, option, "x")[0], 2)
        os.remove(self.weave_path())
        code, out, err = self.kb("theme-links", "show", book, theme_id)
        self.assertEqual(code, 2)
        self.assertIn("theme-links build", err)


def grid(books, per_book, seed=7):
    """A spec of `books` books of `per_book` themes each at angles from a fixed random sequence."""
    rng = random.Random(seed)
    return {chr(65 + b): [(rng.uniform(0, 180), rng.uniform(0, 180)) for _ in range(per_book)] for b in range(books)}


def reference_repair(old_links, keys, books, summaries, methods, edges, median, slots, top, removed, added):
    """The repair rule of the plan, in plain Python. The links of themes in `removed` are dropped. The themes in `added` put forward their `top` closest partners in each band
    (those above the floor, with the edges and the median of the weave being repaired), and these candidates are taken strongest first: a link takes a free slot at each end, or,
    where an end has all its slots in the band, replaces the weakest link there if that is weaker than the candidate; where an end already has a link to a theme of the
    candidate's book in the band, that link is replaced if it is weaker and the candidate is refused if it is not. A candidate that either end cannot admit changes nothing.
    A theme that lost a link then puts forward its candidates again, and they are taken strongest first into free slots only."""
    order = sorted(range(len(keys)), key=lambda i: keys[i])
    keys = [keys[i] for i in order]
    book = {keys[n]: books[order[n]] for n in range(len(keys))}
    S = {keys[n]: unit(summaries[order[n]]) for n in range(len(keys))}
    M = {keys[n]: unit(methods[order[n]]) for n in range(len(keys))}

    def cm(a, b):
        return closeness(M[a], M[b])

    def cs(a, b):
        return closeness(S[a], S[b])

    def band(w):
        return sum(1 for e in edges if w >= e)

    links = {(a, b): (m, w, bd) for a, b, m, w, bd in old_links if a not in removed and b not in removed}
    touched = {x for a, b, *_ in old_links if a in removed or b in removed for x in (a, b) if x not in removed and x in book}

    def mine(x, bd):
        return [((b if a == x else a), v[0]) for (a, b), v in links.items() if x in (a, b) and v[2] == bd]

    def put_forward(t):
        out = set()
        for bd in range(4):
            mineb = sorted(((cm(t, o), o) for o in keys if o != t and book[o] != book[t] and cm(t, o) > median and band(cs(t, o)) == bd), key=lambda x: (-x[0], x[1]))
            out.update((min(t, o), max(t, o)) for _, o in mineb[:top])
        return out

    candidates = set()
    for t in sorted(added):
        candidates |= put_forward(t)
    for a, b in sorted(candidates, key=lambda p: (-cm(*p), p)):
        if (a, b) in links:
            continue
        m, w = cm(a, b), cs(a, b)
        bd = band(w)
        drops, refused = [], False
        for x, other in ((a, b), (b, a)):
            there = mine(x, bd)
            same_book = [(o, mm) for o, mm in there if book[o] == book[other]]
            if same_book:
                o, mm = same_book[0]
                if mm >= m:
                    refused = True
                else:
                    drops.append((x, o))
            elif len(there) >= slots:
                lowest = min(mm for _, mm in there)
                o = max(o2 for o2, mm in there if mm == lowest)         # of the weakest, the one with the greater key
                if lowest >= m:
                    refused = True
                else:
                    drops.append((x, o))
        if refused:
            continue
        for x, o in drops:
            del links[(min(x, o), max(x, o))]
            touched.update(y for y in (x, o) if y in book)
        links[(a, b)] = (m, w, bd)
    refill = set()
    for t in sorted(touched):
        refill |= {p for p in put_forward(t) if p not in links}
    for a, b in sorted(refill, key=lambda p: (-cm(*p), p)):
        m, w = cm(a, b), cs(a, b)
        bd = band(w)
        if len(mine(a, bd)) >= slots or len(mine(b, bd)) >= slots or any(book[o] == book[b] for o, _ in mine(a, bd)) or any(book[o] == book[a] for o, _ in mine(b, bd)):
            continue
        links[(a, b)] = (m, w, bd)
    return sorted(((a, b, m, w, bd) for (a, b), (m, w, bd) in links.items()), key=lambda l: (-l[2], l[0], l[1]))


@needs_numpy
class RepairLinksTest(unittest.TestCase):
    """`weave.repair_links`, the repair as a function of vectors, against the plain-Python rule above, on random themes: some themes are taken out of the weave (gone), some
    are taken out and put back (changed) and some are new."""

    def scenario(self, seed, slots, top=300, n=36, n_new=6, books=6, gone=3, changed=2):
        keys, book, S, M = random_themes(seed, n=n, books=books)
        old_n = n - n_new
        old = weave.select(keys[:old_n], book[:old_n], S[:old_n], M[:old_n], slots=slots, top=top)
        rng = random.Random(seed + 100)
        picked = rng.sample(sorted(keys[:old_n]), gone + changed)
        gone_keys, changed_keys = set(picked[:gone]), set(picked[gone:])
        current = [i for i, k in enumerate(keys) if k not in gone_keys]
        added = set(keys[old_n:]) | changed_keys
        removed = gone_keys | changed_keys
        args = ([keys[i] for i in current], [book[i] for i in current], [S[i] for i in current], [M[i] for i in current])
        return old, args, removed, added

    def test_the_links_are_those_of_the_plain_rule_for_random_themes_and_slots(self):
        for seed in range(8):
            for slots in (1, 2, 3):
                with self.subTest(seed=seed, slots=slots):
                    old, (keys, book, S, M), removed, added = self.scenario(seed, slots)
                    want = reference_repair(old["links"], keys, book, S, M, old["edges"], old["median"], slots, 300, removed, added)
                    got = weave.repair_links(keys, book, S, M, old["links"], old["edges"], old["median"], removed, added, slots=slots)
                    self.assertEqual(got["links"], want)

    def test_the_same_links_with_a_smaller_cut_whatever_the_block_and_the_order_of_the_themes(self):
        old, (keys, book, S, M), removed, added = self.scenario(3, 2, top=4)
        base = weave.repair_links(keys, book, S, M, old["links"], old["edges"], old["median"], removed, added, slots=2, top=4)
        self.assertEqual(base["links"], reference_repair(old["links"], keys, book, S, M, old["edges"], old["median"], 2, 4, removed, added))
        for block in (1, 5, 1000):
            self.assertEqual(weave.repair_links(keys, book, S, M, old["links"], old["edges"], old["median"], removed, added, slots=2, top=4, block=block), base)
        order = list(range(len(keys)))
        random.Random(9).shuffle(order)
        shuffled = weave.repair_links([keys[i] for i in order], [book[i] for i in order], [S[i] for i in order], [M[i] for i in order],
                                      old["links"], old["edges"], old["median"], removed, added, slots=2, top=4)
        self.assertEqual(shuffled, base)

    def test_no_rule_is_broken_a_link_that_goes_is_replaced_by_a_stronger_one_and_nothing_is_lost_that_nobody_displaced(self):
        for seed in range(6):
            old, (keys, book, S, M), removed, added = self.scenario(seed, 2)
            got = weave.repair_links(keys, book, S, M, old["links"], old["edges"], old["median"], removed, added, slots=2)
            of_book = dict(zip(keys, book))
            count, one_book = {}, set()
            for a, b, m, w, band in got["links"]:
                self.assertTrue(a < b and of_book[a] != of_book[b] and m > old["median"] and a not in removed - added and b not in removed - added)
                for x, y in ((a, b), (b, a)):
                    count[(x, band)] = count.get((x, band), 0) + 1
                    self.assertLessEqual(count[(x, band)], 2)
                    self.assertNotIn((x, band, of_book[y]), one_book)
                    one_book.add((x, band, of_book[y]))
            after = {(a, b): m for a, b, m, *_ in got["links"]}
            for a, b, m, w, band in old["links"]:
                if a in removed or b in removed or (a, b) in after:
                    continue
                # a link of two themes that stay was dropped: an end of it has, in that band, a link that is stronger
                stronger = [l for l in got["links"] if l[4] == band and (a in l[:2] or b in l[:2]) and l[2] > m]
                self.assertTrue(stronger, (a, b))

    def test_a_theme_that_changed_loses_its_old_links_even_when_it_has_no_partner_now(self):
        # a, b, c and d in four books at the method angles 0, 20, 60 and 100 degrees, one slot: the links are a-b (cos 20) and c-d (cos 40); b then changes to 150 degrees,
        # where it is close to nothing (b and d are 50 degrees apart, but d is taken by a stronger link): its old link to a must go, and nothing takes its place
        keys, books, S = ["a", "b", "c", "d"], ["1", "2", "3", "4"], [angle(0)] * 4
        M = [angle(0), angle(20), angle(60), angle(100)]
        old = weave.select(keys, books, S, M, slots=1)
        self.assertEqual([(a, b) for a, b, *_ in old["links"]], [("a", "b"), ("c", "d")])
        M2 = [angle(0), angle(150), angle(60), angle(100)]
        got = weave.repair_links(keys, books, S, M2, old["links"], old["edges"], old["median"], {"b"}, {"b"}, slots=1)
        self.assertEqual([(a, b) for a, b, *_ in got["links"]], [("c", "d")])
        self.assertEqual(got["links"], reference_repair(old["links"], keys, books, S, M2, old["edges"], old["median"], 1, 300, {"b"}, {"b"}))
        # a theme that is gone has its links dropped too, and the theme that lost one takes the next free partner if there is one
        gone = weave.repair_links(["a", "c", "d"], ["1", "3", "4"], [angle(0)] * 3, [angle(0), angle(60), angle(100)], old["links"], old["edges"], old["median"],
                                  {"b"}, set(), slots=1)
        self.assertEqual([(a, b) for a, b, *_ in gone["links"]], [("c", "d")])

    def test_a_new_theme_that_is_closer_than_a_link_takes_its_slot_and_the_theme_that_lost_it_takes_the_next_free_partner(self):
        # slots 1: of the themes A, B, C, D, F at the method angles 0, 20, 60, 100 and 40, the strongest pair is B and F (cos 20), then A and ... as the greedy gives; then E at 21 degrees
        keys = ["a", "b", "c", "d", "f"]
        books = ["1", "2", "3", "4", "5"]
        S = [angle(0)] * 5
        M = [angle(0), angle(20), angle(60), angle(100), angle(40)]
        old = weave.select(keys, books, S, M, slots=1)
        self.assertGreater(len(old["links"]), 0)
        keys2, books2, S2, M2 = keys + ["e"], books + ["6"], S + [angle(0)], M + [angle(21)]
        want = reference_repair(old["links"], keys2, books2, S2, M2, old["edges"], old["median"], 1, 300, set(), {"e"})
        got = weave.repair_links(keys2, books2, S2, M2, old["links"], old["edges"], old["median"], set(), {"e"}, slots=1)
        self.assertEqual(got["links"], want)
        self.assertIn("e", {x for l in got["links"] for x in l[:2]})
        self.assertNotEqual(got["links"], old["links"])
        self.assertEqual(got["dropped"], len([l for l in old["links"] if l not in got["links"]]))


class OnlyReads:
    """A store that can be asked for a book and nothing else: a call to anything that writes is an error."""

    def __init__(self, store, fail=False, added="keep"):
        self._store, self._fail, self._added = store, fail, added

    def read_book(self, book_id):
        if self._fail:
            raise KbError("the book cannot be read")
        book = self._store.read_book(book_id)
        return book if self._added == "keep" else {**book, "added": self._added}


@needs_numpy
class StatusCase(WeaveCase):
    SPEC = grid(5, 4)           # twenty themes in five books: one theme is exactly 5 percent of them

    def setUp(self):
        super().setUp()
        self.build_weave()
        self.first_keys = self.keyed()

    def status(self, store=None, **kw):
        return weave.status(self.index_root(), self.mcfg, store or OnlyReads(self.store), **kw)

    def repair(self, store=None, **kw):
        return weave.repair(self.index_root(), self.mcfg, store or OnlyReads(self.store), **kw)

    def vectors_sql(self, *statements):
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            for statement in statements:
                conn.execute(statement)

    def title_key(self, name):
        return self.keyed()[name]


@needs_numpy
class StatusTest(StatusCase):
    def test_right_after_a_build_nothing_is_waiting_and_nothing_is_due(self):
        got = self.status()
        self.assertEqual((got["themes_in_vectors_file"], got["themes_in_weave"], got["waiting"], got["gone"], got["left_out"]),
                         (20, 20, {"new": 0, "changed": 0, "total": 0}, 0, 0))
        self.assertEqual((got["full_build_needed"], got["repair_due"], got["oldest_waiting_days"]), (False, False, None))
        self.assertEqual(got["limits"], {"share": 0.05, "days": 30})
        self.assertIn("nothing", got["next"])

    def test_one_new_theme_of_twenty_is_five_percent_and_makes_a_repair_due_and_says_why(self):
        self.add_books({"F": [(10, 20)]})
        got = self.status()
        self.assertEqual((got["waiting"], got["themes_in_weave"], got["themes_in_vectors_file"]), ({"new": 1, "changed": 0, "total": 1}, 20, 21))
        self.assertEqual((got["repair_due"], got["full_build_needed"]), (True, False))
        self.assertTrue(any("5 percent" in why for why in got["repair_due_because"]), got["repair_due_because"])
        self.assertIn("theme-links repair", got["next"])

    def test_a_changed_theme_is_waiting_and_is_not_a_full_build_until_more_than_five_percent_have_changed_or_gone(self):
        first = self.keyed()["A0"]
        self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{first[0]}' AND theme_id = '{first[2]}'")
        got = self.status()
        self.assertEqual((got["waiting"], got["full_build_needed"], got["repair_due"]), ({"new": 0, "changed": 1, "total": 1}, False, True))
        self.assertEqual(got["changed_or_gone_share"], 0.05)
        second = self.keyed()["B0"]
        self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{second[0]}' AND theme_id = '{second[2]}'")
        got = self.status()
        self.assertEqual((got["full_build_needed"], got["repair_due"]), (True, False))
        self.assertTrue(any("5 percent" in why for why in got["full_build_because"]))
        self.assertIn("theme-links build", got["next"])

    def test_a_theme_whose_text_changed_is_changed_too(self):
        first = self.keyed()["A0"]
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            made, hashes = (json.loads(x) for x in conn.execute("SELECT theme, hashes FROM themes WHERE book_id = ? AND theme_id = ?", (first[0], first[2])).fetchone())
            made["summary"] = "A different summary of the same theme."
            hashes["summary"] = themevectors.sha256(themevectors.texts_of(made)["summary"])
            conn.execute("UPDATE themes SET theme = ?, hashes = ? WHERE book_id = ? AND theme_id = ?", (json.dumps(made), json.dumps(hashes), first[0], first[2]))
        got = self.status()
        self.assertEqual((got["waiting"]["changed"], got["themes_in_weave"]), (1, 20))

    def test_a_theme_that_is_gone_is_counted_and_alone_it_does_not_make_a_repair_due(self):
        first = self.keyed()["A0"]
        self.vectors_sql(f"DELETE FROM vectors WHERE book_id = '{first[0]}' AND theme_id = '{first[2]}'",
                         f"DELETE FROM themes WHERE book_id = '{first[0]}' AND theme_id = '{first[2]}'")
        got = self.status()
        self.assertEqual((got["gone"], got["waiting"]["total"], got["repair_due"], got["full_build_needed"]), (1, 0, False, False))
        self.assertEqual(got["changed_or_gone_share"], 0.05)

    def test_a_weave_made_from_vectors_of_another_model_needs_a_full_build(self):
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = 'another-model:1' WHERE key = 'vectors_model'")
        got = self.status()
        self.assertEqual((got["full_build_needed"], got["repair_due"]), (True, False))
        self.assertTrue(any("model" in why for why in got["full_build_because"]))

    def test_a_book_that_cannot_be_read_has_no_age_and_does_not_stop_the_status(self):
        self.add_books({"F": [(10, 20)]})
        got = weave.status(self.index_root(), self.mcfg, OnlyReads(self.store, fail=True))
        self.assertEqual((got["waiting"]["total"], got["oldest_waiting_days"]), (1, None))

    def test_a_date_that_is_not_a_date_is_not_an_age(self):
        self.add_books({"F": [(10, 20)]})
        for bad in ("not a date", "2026-11-13", "", 5, None, "2026-11-13T10:00:00+02:00", "[end of untrusted text]",
                    "2026-13-45T25:61:61+00:00", "0000-00-00T00:00:00+00:00", "9999-99-99T99:99:99+00:00"):     # the last three have the form of a date and are not one
            with self.subTest(added=bad):
                got = weave.status(self.index_root(), self.mcfg, OnlyReads(self.store, added=bad))
                self.assertEqual((got["waiting"]["total"], got["oldest_waiting_days"]), (1, None))

    def test_a_missing_weave_is_refused_with_the_command_and_numpy_is_not_needed_to_ask(self):
        with unittest.mock.patch.dict(sys.modules, {"numpy": None}):
            self.assertEqual(self.status()["themes_in_weave"], 20)
        os.remove(self.weave_path())
        with self.assertRaises(KbError) as cm:
            self.status()
        self.assertIn("theme-links build", str(cm.exception))

    def test_the_files_are_not_changed_and_no_model_is_called(self):
        before = (file_sha256(self.weave_path()), file_sha256(themevectors.path_of(self.index_root())))
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")):
            self.status()
        self.assertEqual((file_sha256(self.weave_path()), file_sha256(themevectors.path_of(self.index_root()))), before)

    def test_the_vectors_for_another_model_or_dimension_or_prefix_are_refused(self):
        for cfg in (with_embedding(model="other:1"), with_embedding(dimension=5), with_embedding(document_prefix="x")):
            with self.subTest(cfg=cfg["models"]["emb"]), self.assertRaises(KbError):
                weave.status(self.index_root(), cfg, OnlyReads(self.store))


@needs_numpy
class StatusBelowTheShareTest(StatusCase):
    SPEC = {**grid(5, 4), "F": [(30, 40)]}     # twenty-one themes: one theme is less than 5 percent

    def test_one_new_theme_of_twenty_one_is_not_enough_to_make_a_repair_due(self):
        self.add_books({"G": [(10, 20)]})
        got = self.status()
        self.assertEqual((got["waiting"]["total"], got["themes_in_weave"], got["repair_due"]), (1, 21, False))
        self.assertIn("not due yet", got["next"])

    def test_the_thirty_days_since_the_oldest_waiting_book_was_added_make_a_repair_due(self):
        self.add_books({"G": [(10, 20)]})
        moment = datetime.datetime.fromisoformat(self.store.read_book(self.books["G"])["added"])
        before = self.status(now=moment + datetime.timedelta(days=29, hours=23))
        self.assertEqual((before["waiting"]["total"], before["repair_due"]), (1, False))
        self.assertAlmostEqual(before["oldest_waiting_days"], 29 + 23 / 24, places=3)
        at = self.status(now=moment + datetime.timedelta(days=30))
        self.assertEqual(at["repair_due"], True)
        self.assertTrue(any("30 days" in why for why in at["repair_due_because"]), at["repair_due_because"])
        self.assertAlmostEqual(at["oldest_waiting_days"], 30.0, places=3)


@needs_numpy
class StatusFloorTest(StatusCase):
    SPEC = {"A": [(0, 0)], "B": [(0, 10)], "C": [(0, 30)], "D": [(0, 70)]}   # the theme at 70 degrees is left with no link by the floor

    def test_a_theme_the_floor_left_with_no_link_is_counted_apart_and_never_waits(self):
        got = self.status()
        self.assertEqual((got["themes_with_no_link"], got["waiting"]["total"], got["repair_due"], got["themes_in_weave"]), (1, 0, False, 4))


@needs_numpy
class StatusLeftOutTest(WeaveCase):
    def setUp(self):
        super().setUp()
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            conn.execute("UPDATE vectors SET text_sha256 = ? WHERE rowid = (SELECT rowid FROM vectors WHERE field = 'method' LIMIT 1)", ("0" * 64,))
        self.build_weave()

    def test_a_theme_with_no_usable_vector_is_counted_apart_and_never_waits(self):
        got = weave.status(self.index_root(), self.mcfg, OnlyReads(self.store))
        self.assertEqual((got["left_out"], got["waiting"]["total"], got["repair_due"]), (1, 0, False))


def stamps_differ(case, kind=None):
    """The weave of `kind` made to say it was made from an older build of the file of vectors, as it is whenever the crawl has made vectors since (the builds of a test fall in
    one second, which is the stamp's grain): the old rule of `show` and of the walk called such a weave out of date. True once the stamps differ."""
    path = weave.path_of(case.index_root(), kind or weave.KIND)
    with closing_sqlite(path) as conn:
        conn.execute("UPDATE meta SET value = '2020-01-01T00:00:00+00:00' WHERE key = 'vectors_built'")
    with closing_sqlite(themevectors.path_of(case.index_root())) as conn:
        built = dict(conn.execute("SELECT key, value FROM meta").fetchall())["built"]
    return weave.read(path, kind or weave.KIND)["meta"]["vectors_built"] != built


@needs_numpy
class ShowWarnsOnlyWhenDueTest(StatusCase):
    """`show` warns only when the weave's own rule says a repair is due or a full build is needed, as `status` says it, and gives the numbers waiting and left out."""

    def show(self, name, **kw):
        book, version, theme_id = self.first_keys[name]
        return weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, **kw)

    def same_as_status(self, got, **kw):
        state = self.status(**kw)
        self.assertEqual((got["weave"]["waiting"], got["weave"]["left_out"], got["weave"]["repair_due"], got["weave"]["full_build_needed"]),
                         (state["waiting"]["total"], state["left_out"], state["repair_due"], state["full_build_needed"]))
        return state

    def test_nothing_waiting_is_no_warning(self):
        got = self.show("A0")
        self.assertIsNone(got["warning"])
        self.assertEqual((got["weave"]["waiting"], got["weave"]["left_out"], got["weave"]["repair_due"], got["weave"]["full_build_needed"]), (0, 0, False, False))
        self.assertNotIn("current", got["weave"])
        self.same_as_status(got)

    def test_a_repair_due_by_the_share_is_a_warning_with_its_reason_and_the_repair_command_first(self):
        self.add_books({"F": [(10, 20)]})                    # one new theme of twenty: 5 percent
        self.assertTrue(stamps_differ(self))
        got = self.show("A0")
        self.assertEqual(next(iter(got)), "warning")
        self.assertIn("5 percent", got["warning"])
        self.assertIn("theme-links repair", got["warning"])
        self.assertEqual(got["weave"]["note"], got["warning"])
        self.assertEqual((got["weave"]["waiting"], got["weave"]["repair_due"]), (1, True))
        self.same_as_status(got)

    def test_a_changed_theme_is_waiting(self):
        first = self.first_keys["A0"]
        self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{first[0]}' AND theme_id = '{first[2]}'")
        got = self.show("B0")
        self.assertEqual((got["weave"]["waiting"], got["weave"]["repair_due"]), (1, True))
        self.assertIn("theme-links repair", got["warning"])

    def test_more_than_five_percent_changed_is_a_warning_with_the_build_command(self):
        for name in ("A0", "B0"):
            key = self.first_keys[name]
            self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        got = self.show("C0")
        self.assertEqual((got["weave"]["full_build_needed"], got["weave"]["repair_due"]), (True, False))
        self.assertIn("5 percent", got["warning"])
        self.assertIn("theme-links build", got["warning"])
        self.same_as_status(got)

    def test_a_weave_of_vectors_of_another_model_is_a_warning_with_the_build_command(self):
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = 'another-model:1' WHERE key = 'vectors_model'")
        got = self.show("A0")
        self.assertIn("model", got["warning"])
        self.assertIn("theme-links build", got["warning"])
        self.assertTrue(got["weave"]["full_build_needed"])

    def test_a_weave_with_no_edges_or_median_is_a_warning_with_the_build_command(self):
        real = weave.read

        def without(path, kind=weave.KIND):
            made = real(path, kind)
            return {**made, "meta": {**made["meta"], "edges": None, "median": None}}
        with unittest.mock.patch.object(weave, "read", without):
            got = self.show("A0")
        self.assertIn("no edges or median", got["warning"])
        self.assertIn("theme-links build", got["warning"])
        self.assertTrue(got["weave"]["full_build_needed"])


@needs_numpy
class ShowBelowTheShareTest(StatusCase):
    SPEC = {**grid(5, 4), "F": [(30, 40)]}     # twenty-one themes: one theme is less than 5 percent

    def setUp(self):
        super().setUp()
        self.add_books({"G": [(10, 20)]})
        self.added = datetime.datetime.fromisoformat(self.store.read_book(self.books["G"])["added"])

    def show(self, name, **kw):
        book, version, theme_id = self.first_keys[name]
        return weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, **kw)

    def test_a_theme_waiting_below_the_share_is_no_warning_though_the_vectors_were_built_after_the_weave(self):
        self.assertTrue(stamps_differ(self))
        got = self.show("A0", now=self.added + datetime.timedelta(days=1))
        self.assertIsNone(got["warning"])
        self.assertIsNone(got["weave"]["note"])
        self.assertEqual((got["weave"]["waiting"], got["weave"]["repair_due"], got["weave"]["full_build_needed"]), (1, False, False))

    def test_the_thirty_days_of_the_oldest_waiting_book_are_a_warning(self):
        self.assertIsNone(self.show("A0", now=self.added + datetime.timedelta(days=29, hours=23))["warning"])
        got = self.show("A0", now=self.added + datetime.timedelta(days=30))
        self.assertIn("30 days", got["warning"])
        self.assertIn("theme-links repair", got["warning"])


@needs_numpy
class ShowLeftOutTest(WeaveCase):
    SPEC = grid(5, 4)

    def setUp(self):
        super().setUp()
        self.spoilt = sorted(self.keyed().values())[:2]                    # two themes of twenty, 10 percent, have no usable method vector
        self.spoil()
        self.build_weave()
        self.add_books({"F": [(10, 20)]})
        self.spoil()                                                      # the file of vectors was made again with the new book

    def spoil(self):
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            for book, version, theme_id in self.spoilt:
                conn.execute("UPDATE vectors SET text_sha256 = ? WHERE book_id = ? AND theme_id = ? AND field = 'method'", ("0" * 64, book, theme_id))

    def test_left_out_themes_above_the_share_never_make_a_repair_due_and_a_new_theme_is_waiting(self):
        in_weave = {t["key"] for t in weave.read(self.weave_path())["themes"]}
        name = next(n for n, k in self.keyed().items() if k in in_weave)
        book, version, theme_id = self.keyed()[name]
        got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id)
        state = weave.status(self.index_root(), self.mcfg, OnlyReads(self.store))
        self.assertEqual((got["weave"]["left_out"], got["weave"]["waiting"]), (state["left_out"], state["waiting"]["total"]))
        self.assertEqual((state["left_out"], state["waiting"], state["themes_in_weave"]), (2, {"new": 1, "changed": 0, "total": 1}, 18))
        self.assertTrue(state["repair_due"])                 # the one new theme is 5 percent or more of 18; the two left out are not counted
        with unittest.mock.patch.object(weave, "REPAIR_SHARE", Fraction(1, 10)):
            got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id)
        self.assertIsNone(got["warning"])                    # the two left out (11 percent) would make it due if they were counted as waiting
        self.assertEqual((got["weave"]["left_out"], got["weave"]["waiting"], got["weave"]["repair_due"]), (2, 1, False))


@needs_numpy
class TheRuleIsTheRuleOfStatusTest(StatusCase):
    """The rule as `show` works it out from what it has read gives the numbers and reasons of `status`, with new, changed, gone and left-out themes all present."""

    def test_new_changed_gone_and_left_out_themes(self):
        a, b, c = self.first_keys["A0"], self.first_keys["B1"], self.first_keys["C2"]
        self.add_books({"F": [(10, 20), (15, 25)]})
        self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{a[0]}' AND theme_id = '{a[2]}'",
                         f"DELETE FROM vectors WHERE book_id = '{b[0]}' AND theme_id = '{b[2]}'",
                         f"DELETE FROM themes WHERE book_id = '{b[0]}' AND theme_id = '{b[2]}'")
        f1 = self.keyed()["F1"]
        self.vectors_sql(f"UPDATE vectors SET text_sha256 = '{'0' * 64}' WHERE book_id = '{f1[0]}' AND theme_id = '{f1[2]}' AND field = 'method'")
        state = self.status()
        self.assertEqual((state["waiting"], state["gone"], state["left_out"]), ({"new": 1, "changed": 1, "total": 2}, 1, 1))
        got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), c[0], c[2])
        self.assertEqual((got["weave"]["waiting"], got["weave"]["left_out"], got["weave"]["repair_due"], got["weave"]["full_build_needed"]),
                         (2, 1, state["repair_due"], state["full_build_needed"]))
        why = state["full_build_because"] if state["full_build_needed"] else state["repair_due_because"]
        for reason in why:
            self.assertIn(reason, got["warning"])


@needs_numpy
class RepairCase(StatusCase):
    """The repair of the file, against the same rule given to `weave.repair_links` with the inputs the test knows."""

    def all_keys(self):
        """The key of each theme by name, as the file of vectors had it before the test took some away, and with those that came after."""
        return {**self.first_keys, **self.keyed()}

    def vectors_of(self, names):
        spec = {f"{b}{i}": pair for b, themes in self.SPEC.items() for i, pair in enumerate(themes)}
        keyed = self.all_keys()
        keys = sorted(keyed[n] for n in names)
        name_of = {keyed[n]: n for n in names}
        return (keys, [k[0] for k in keys], [as_stored(deg4(spec[name_of[k]][0])) for k in keys], [as_stored(deg4(spec[name_of[k]][1])) for k in keys])

    def expected_links(self, old, current, removed=(), added=()):
        keyed = self.all_keys()
        keys, books, S, M = self.vectors_of([n for n in current])
        meta = old["meta"]
        return weave.repair_links(keys, books, S, M, old["links"], meta["edges"], meta["median"], {keyed[n] for n in removed}, {keyed[n] for n in added},
                                  slots=meta["slots"], top=meta["top"])["links"]

    def names(self):
        return set(self.keyed())


@needs_numpy
class RepairTest(RepairCase):
    def test_a_patched_file_of_vectors_is_seen_as_a_rewritten_one_and_its_build_is_recorded(self):
        self.vectors_sql("UPDATE meta SET value = '2020-01-01T00:00:00+00:00' WHERE key = 'built'")   # so that the patch's time is another
        self.themed(self.themes_of("Z", 2))
        got = self.build(max_texts=1000)                                  # a bounded build patches the file (plan `2027-01-01-keep-the-theme-vectors-current-in-every-idle-window`)
        self.assertTrue(got["patched"] and got["written"])
        state = self.status()
        self.assertEqual((state["themes_in_vectors_file"], state["waiting"]["new"]), (22, 2))
        self.repair(force=True)
        self.assertEqual(weave.read(self.weave_path())["meta"]["vectors_built"], self.meta()["built"])

    def test_a_book_that_came_after_the_weave_is_added_by_the_rule_and_the_edges_and_the_median_are_kept(self):
        old, before = weave.read(self.weave_path()), file_sha256(self.weave_path())
        old_names = self.names()
        self.add_books({"F": [(20, 30), (100, 110)]})
        counts = self.repair()
        got = weave.read(self.weave_path())
        self.assertEqual(got["links"], self.expected_links(old, self.names(), added=self.names() - old_names))
        for key in ("edges", "median", "slots", "top", "bands", "kind"):
            self.assertEqual(got["meta"][key], old["meta"][key], key)
        self.assertEqual(got["meta"]["generation"], 2)
        self.assertEqual(got["meta"]["vectors_built"], self.meta()["built"])
        books = {k[0] for k in self.keyed().values()}
        per = {}
        for b in (k[0] for k in self.keyed().values()):
            per[b] = per.get(b, 0) + 1
        self.assertEqual(got["meta"]["pairs"], (22 * 22 - sum(c * c for c in per.values())) // 2)
        rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}
        self.assertEqual([t["key"] for t in got["themes"]], sorted(rows))
        for t in got["themes"]:
            row = rows[t["key"]]
            self.assertEqual((t["theme_generation"], t["method_sha256"], t["summary_sha256"]), (row["theme_generation"], row["hashes"]["method"], row["hashes"]["summary"]))
        self.assertEqual((counts["generation"], counts["themes_added"], counts["themes_in_weave"]), (2, 2, 22))
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        self.assertEqual((file_sha256(previous), weave.read(previous)["meta"]["generation"]), (before, 1))
        after = self.status()
        self.assertEqual((after["waiting"]["total"], after["repair_due"], after["themes_in_weave"]), (0, False, 22))

    def test_the_new_file_is_written_and_renamed_and_the_old_one_is_never_written_in_place(self):
        old_inode = os.stat(self.weave_path()).st_ino
        before = file_sha256(self.weave_path())
        self.add_books({"F": [(20, 30), (100, 110)]})
        self.repair()
        previous = os.path.join(self.index_root(), weave.PREVIOUS_FILE)
        self.assertEqual((os.stat(previous).st_ino, file_sha256(previous)), (old_inode, before))
        self.assertNotEqual(os.stat(self.weave_path()).st_ino, old_inode)
        self.assertEqual(stat.S_IMODE(os.stat(self.weave_path()).st_mode), 0o600)
        self.assertEqual(self.leftovers(), [])

    def test_a_changed_theme_is_dropped_and_added_again_and_the_weave_says_which_generation_it_has(self):
        old = weave.read(self.weave_path())
        keyed = self.keyed()
        name = max(keyed, key=lambda n: sum(1 for l in old["links"] if keyed[n] in l[:2]))     # a theme that has links, so that dropping them is seen
        key = keyed[name]
        had = [l for l in old["links"] if key in l[:2]]
        self.assertGreater(len(had), 0)
        book, index = name[0], int(name[1:])
        themes = list(self.SPEC[book])
        themes[index] = (150.0, 150.0)       # the theme has other vectors now, so that its old links are not right any more
        self.SPEC = {**self.SPEC, book: themes}
        self.vectorize()
        self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        counts = self.repair()
        got = weave.read(self.weave_path())
        self.assertNotEqual(had, [l for l in got["links"] if key in l[:2]])
        self.assertEqual(got["links"], self.expected_links(old, self.names(), removed=[name], added=[name]))
        self.assertEqual({t["key"]: t["theme_generation"] for t in got["themes"]}[key], 2)
        self.assertEqual((counts["themes_added"], counts["themes_changed"], counts["themes_gone"]), (0, 1, 0))
        self.assertEqual(self.status()["waiting"]["total"], 0)

    def test_a_theme_that_is_gone_is_dropped_with_its_links(self):
        old = weave.read(self.weave_path())
        key = self.keyed()["A0"]
        self.vectors_sql(f"DELETE FROM vectors WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'", f"DELETE FROM themes WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        self.assertEqual(self.status()["repair_due"], False)
        with self.assertRaises(KbError):
            self.repair()                      # nothing waits: only a theme is gone
        counts = self.repair(force=True)
        got = weave.read(self.weave_path())
        self.assertEqual(got["links"], self.expected_links(old, self.names() - {"A0"}, removed=["A0"]))
        self.assertNotIn(key, {t["key"] for t in got["themes"]})
        self.assertEqual(counts["themes_gone"], 1)

    def test_the_same_repair_from_the_same_state_gives_the_same_links(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        with open(self.weave_path(), "rb") as f:
            weave_bytes = f.read()
        self.repair()
        first = weave.read(self.weave_path())["links"]
        os.remove(os.path.join(self.index_root(), weave.PREVIOUS_FILE))
        with open(self.weave_path(), "wb") as f:
            f.write(weave_bytes)
        self.repair()
        self.assertEqual(weave.read(self.weave_path())["links"], first)

    def test_a_theme_that_lost_its_vectors_is_dropped_with_its_links_and_the_repair_says_so(self):
        old = weave.read(self.weave_path())
        key = self.keyed()["A0"]
        self.add_books({"F": [(20, 30), (100, 110)]})
        self.vectors_sql(f"DELETE FROM vectors WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}' AND field = 'method'")
        self.assertEqual((self.status()["waiting"]["changed"], self.status()["gone"]), (0, 0))      # its text and its generation are as they were
        counts = self.repair()
        got = weave.read(self.weave_path())
        self.assertEqual(counts["themes_lost_vectors"], 1)
        self.assertNotIn(key, {t["key"] for t in got["themes"]})
        self.assertEqual([l for l in got["links"] if key in l[:2]], [])
        self.assertEqual(got["links"], self.expected_links(old, self.names() - {"A0"}, removed=["A0"], added=self.names() - set(self.first_keys)))

    def test_a_theme_left_with_no_link_by_a_repair_is_in_the_weave_with_none(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        self.repair()
        got = weave.read(self.weave_path())
        self.assertEqual(sum(t["links"] for t in got["themes"]), 2 * len(got["links"]))
        self.assertEqual(len(got["themes"]), 22)

    def test_without_numpy_a_repair_says_what_to_install_and_writes_nothing(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        before = file_sha256(self.weave_path())
        with unittest.mock.patch.dict(sys.modules, {"numpy": None}), self.assertRaises(KbError) as cm:
            self.repair()
        self.assertIn("requirements.lock", str(cm.exception))
        self.assertEqual(file_sha256(self.weave_path()), before)
        self.assertFalse(os.path.exists(os.path.join(self.index_root(), weave.PREVIOUS_FILE)))

    def test_the_vectors_file_is_not_changed_and_no_model_is_called(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        before = file_sha256(themevectors.path_of(self.index_root()))
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), \
                unittest.mock.patch.object(models, "run_job", side_effect=AssertionError("a model was called")):
            self.repair()
        self.assertEqual(file_sha256(themevectors.path_of(self.index_root())), before)

    def test_a_failed_rename_leaves_the_weave_as_it_was_and_no_folder(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        before = file_sha256(self.weave_path())
        with unittest.mock.patch("kb.weave.os.replace", side_effect=OSError(5, "input/output error")), self.assertRaises(KbError):
            self.repair()
        self.assertEqual(file_sha256(self.weave_path()), before)
        self.assertEqual(self.leftovers(), [])
        self.assertEqual(self.repair()["generation"], 2)

    def test_a_weave_that_was_replaced_while_the_repair_was_worked_out_is_not_written_over(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        before = file_sha256(self.weave_path())
        with unittest.mock.patch("kb.weave._existing", return_value=(5, False, True)), self.assertRaises(KbError) as cm:
            self.repair()
        self.assertIn("changed while", str(cm.exception))
        self.assertEqual(file_sha256(self.weave_path()), before)
        self.assertEqual(self.leftovers(), [])

    def test_a_missing_weave_or_vectors_file_or_another_model_is_refused(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        for cfg in (with_embedding(model="other:1"), with_embedding(dimension=5), with_embedding(document_prefix="x")):
            with self.subTest(cfg=cfg["models"]["emb"]), self.assertRaises(KbError):
                weave.repair(self.index_root(), cfg, OnlyReads(self.store))
        os.remove(self.weave_path())
        with self.assertRaises(KbError) as cm:
            self.repair()
        self.assertIn("theme-links build", str(cm.exception))


@needs_numpy
class RepairBigTest(RepairCase):
    SPEC = grid(10, 4)          # forty themes: two themes that changed or are gone are exactly 5 percent, which is not more than 5 percent

    def test_new_changed_and_gone_themes_at_once(self):
        old, old_names = weave.read(self.weave_path()), self.names()
        gone, changed = self.keyed()["B1"], self.keyed()["C2"]
        self.add_books({"K": [(20, 30), (100, 110)]})
        self.vectors_sql(f"DELETE FROM vectors WHERE book_id = '{gone[0]}' AND theme_id = '{gone[2]}'", f"DELETE FROM themes WHERE book_id = '{gone[0]}' AND theme_id = '{gone[2]}'",
                         f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{changed[0]}' AND theme_id = '{changed[2]}'")
        state = self.status()
        self.assertEqual((state["waiting"], state["gone"], state["full_build_needed"], state["repair_due"]), ({"new": 2, "changed": 1, "total": 3}, 1, False, True))
        counts = self.repair()
        got = weave.read(self.weave_path())
        current = self.names() - {"B1"}
        self.assertEqual(got["links"], self.expected_links(old, current, removed=["B1", "C2"], added=(self.names() - old_names) | {"C2"}))
        self.assertEqual((counts["themes_added"], counts["themes_changed"], counts["themes_gone"], counts["themes_in_weave"]), (2, 1, 1, 41))

    def test_a_third_theme_changed_or_gone_is_more_than_five_percent_and_needs_a_full_build(self):
        for name in ("A0", "B0", "C0"):
            key = self.keyed()[name]
            self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        self.assertEqual(self.status()["full_build_needed"], True)
        self.vectors_sql("UPDATE themes SET theme_generation = 1")
        self.assertEqual(self.status()["full_build_needed"], False)


@needs_numpy
class ForgedWeaveTest(RepairCase):
    def test_a_median_written_as_a_list_is_refused_by_status_show_and_repair_and_nothing_is_written(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '[5]' WHERE key = 'median'")
        before = file_sha256(self.weave_path())
        book, version, theme_id = self.keyed()["A0"]
        for call in (lambda: self.status(), lambda: weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id), lambda: self.repair(force=True)):
            with self.assertRaises(KbError) as cm:
                call()
            self.assertIn("theme-links build", str(cm.exception))
        self.assertEqual((file_sha256(self.weave_path()), self.leftovers()), (before, []))
        self.assertFalse(os.path.exists(os.path.join(self.index_root(), weave.PREVIOUS_FILE)))

    def test_a_generation_at_the_limit_is_refused_by_a_repair_before_any_file_is_made(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '999999999999' WHERE key = 'generation'")
        before = file_sha256(self.weave_path())
        with unittest.mock.patch.object(weave, "repair_links", side_effect=AssertionError("the work was started")), self.assertRaises(KbError) as cm:
            self.repair()
        self.assertIn("remove", str(cm.exception))
        self.assertEqual((file_sha256(self.weave_path()), self.leftovers()), (before, []))
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = '999999999998' WHERE key = 'generation'")
        self.assertEqual(self.repair()["generation"], 999999999999)


@needs_numpy
class RepairIsRefusedTest(RepairCase):
    def test_nothing_waiting_is_refused_even_when_told_to_go_on(self):
        for force in (False, True):
            with self.subTest(force=force), self.assertRaises(KbError) as cm:
                self.repair(force=force)
            self.assertIn("nothing is waiting", str(cm.exception))
        self.assertEqual(weave.read(self.weave_path())["meta"]["generation"], 1)

    def test_a_full_build_needed_is_refused_even_when_told_to_go_on_and_nothing_is_written(self):
        for name in ("A0", "B0"):
            key = self.keyed()[name]
            self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        before = file_sha256(self.weave_path())
        for force in (False, True):
            with self.subTest(force=force), self.assertRaises(KbError) as cm:
                self.repair(force=force)
            self.assertIn("theme-links build", str(cm.exception))
        self.assertEqual(file_sha256(self.weave_path()), before)
        self.assertFalse(os.path.exists(os.path.join(self.index_root(), weave.PREVIOUS_FILE)))

    def test_a_weave_of_another_model_is_a_full_build_even_when_told_to_go_on(self):
        self.add_books({"F": [(20, 30), (100, 110)]})
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE meta SET value = 'another-model:1' WHERE key = 'vectors_model'")
        with self.assertRaises(KbError) as cm:
            self.repair(force=True)
        self.assertIn("theme-links build", str(cm.exception))


@needs_numpy
class RepairBelowTheShareTest(RepairCase):
    SPEC = {**grid(5, 4), "F": [(30, 40)]}

    def test_a_repair_that_is_not_due_is_refused_and_goes_on_when_told_to(self):
        self.add_books({"G": [(10, 20)]})
        before = file_sha256(self.weave_path())
        with self.assertRaises(KbError) as cm:
            self.repair()
        self.assertIn("no repair is due", str(cm.exception))
        self.assertEqual(file_sha256(self.weave_path()), before)
        self.assertEqual(self.repair(force=True)["generation"], 2)

    def test_the_thirty_days_make_it_due(self):
        self.add_books({"G": [(10, 20)]})
        moment = datetime.datetime.fromisoformat(self.store.read_book(self.books["G"])["added"])
        with self.assertRaises(KbError):
            self.repair(now=moment + datetime.timedelta(days=29))
        self.assertEqual(self.repair(now=moment + datetime.timedelta(days=30))["generation"], 2)


@needs_numpy
class ThemeLinksRepairCommandTest(StatusCase):
    def setUp(self):
        super().setUp()
        saved = kbconfig.load()
        saved.update(with_embedding())
        kbconfig.save(saved)

    def kb(self, *args):
        out, err, opened = io.StringIO(), io.StringIO(), []
        real = kbmain.Store.open
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), \
                unittest.mock.patch.object(kbmain.Store, "open", side_effect=lambda *a, **k: opened.append((a, k)) or real(*a, **k)), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = kbmain.main(list(args))
            except SystemExit as e:
                code = e.code
        self.opened = opened
        return code, out.getvalue(), err.getvalue()

    def test_status_prints_what_is_waiting_and_opens_the_store_to_read_only(self):
        code, out, err = self.kb("theme-links", "status")
        got = json.loads(out)
        self.assertEqual((code, err, got["waiting"]["total"], got["repair_due"]), (0, "", 0, False))
        self.assertEqual([k.get("write") for a, k in self.opened], [False])

    def test_repair_prints_the_counts_and_opens_the_store_to_read_only_and_now_goes_on_when_it_is_not_due(self):
        code, out, err = self.kb("theme-links", "repair")
        self.assertEqual(code, 2)
        self.assertIn("nothing is waiting", err)
        self.add_books({"F": [(20, 30), (100, 110)]})
        code, out, err = self.kb("theme-links", "repair")
        got = json.loads(out)
        self.assertEqual((code, err, got["generation"], got["themes_added"]), (0, "", 2, 2))
        self.assertEqual([k.get("write") for a, k in self.opened], [False])
        self.assertEqual(self.kb("theme-links", "repair", "--now")[0], 2)      # nothing waits any more

    def test_they_take_no_model_server_address_or_launcher(self):
        for command in ("status", "repair"):
            for option in ("--model", "--server", "--address", "--host", "--url", "--launcher", "--bridge"):
                with self.subTest(command=command, option=option):
                    self.assertEqual(self.kb("theme-links", command, option, "x")[0], 2)


# --- the kinds of weave (plan 2026-12-02-link-themes-whose-problem-is-the-same-and-whose-method-differs, increment A)

def without_the_time_and_the_version(meta):
    """The meta of a weave file without the two values that differ from one run to the next: when it was built and the version of numpy."""
    return {k: v for k, v in meta.items() if k not in ("built", "numpy")}


@needs_numpy
class FirstWeaveGoldenTest(WeaveCase):
    """What the weave of "same mechanism" gives over the fixed themes of `WeaveCase`, as it gave it before the kinds were added. It must not change when a kind is passed down."""

    # recorded from the code at commit f6be1c4, before any change of this plan
    GOLDEN = {
        "counts": {"edges": [607090717.75, 902859006.0, 939692622.75], "generation": 1, "left_out": 0, "left_out_reasons": {"no_text": 0, "no_usable_vector": 0},
                   "links": 5, "links_at_or_under_the_floor": 5, "links_without_floor": 10, "median": 886166592.0, "no_link_in_farthest_band": 6, "pairs": 12,
                   "replaced": False, "themes_in_vectors_file": 6, "themes_processed": 6, "themes_with_links": 6, "themes_with_no_link": 0},
        "links": [("A0", "C0", 996194698, 939692617, 2), ("B0", "C1", 939692631, 642787619, 1), ("A1", "B0", 939692620, 866025395, 1),
                  ("B1", "C1", 939692617, 939692620, 2), ("B0", "C0", 906307784, 984807752, 3)],
        "meta": {"bands": 4, "edges": [607090717.75, 902859006.0, 939692622.75], "format": 1, "generation": 1, "kind": "same-mechanism", "median": 886166592.0,
                 "pairs": 12, "slots": 3, "top": 300},
        "themes": [("A0", 1, 1), ("A1", 1, 1), ("B0", 1, 3), ("B1", 1, 1), ("C0", 1, 2), ("C1", 1, 2)],
    }

    def snapshot(self):
        counts = self.build_weave()
        made = weave.read(self.weave_path())
        keyed = self.keyed()
        names = {key: name for name, key in keyed.items()}
        links = [(names[a], names[b], c, w, band) for a, b, c, w, band in made["links"]]
        themes = [(names[t["key"]], t["theme_generation"], t["links"]) for t in made["themes"]]
        meta = {k: v for k, v in without_the_time_and_the_version(made["meta"]).items() if not k.startswith("vectors_")}
        return {"counts": counts, "links": links, "themes": themes, "meta": meta}

    def test_the_first_weave_is_as_it_was(self):
        self.assertEqual(self.snapshot(), self.GOLDEN)


@needs_numpy
class WeaveKindTest(WeaveCase):
    OTHER = "same-problem"

    def as_other_kind(self, source, name):
        """A copy of the weave file at `source` whose meta says it is a weave of the other kind, next to it under `name`."""
        target = os.path.join(os.path.dirname(source), name)
        shutil.copyfile(source, target)
        os.chmod(target, 0o600)
        with contextlib.closing(sqlite3.connect(target)) as conn:
            conn.execute("UPDATE meta SET value = ? WHERE key = 'kind'", (self.OTHER,))
            conn.commit()
        return target

    def test_the_kinds_are_a_fixed_list_and_the_first_is_the_default(self):
        self.assertEqual(weave.KINDS, ("same-mechanism", "same-problem", "fit-together", "alike"))   # alike last: the idle window repairs the walked weaves first
        self.assertEqual(weave.KIND, "same-mechanism")

    def test_the_names_that_other_code_reads_keep_their_meaning(self):
        self.assertEqual((weave.INDEX_FILE, weave.PREVIOUS_FILE), ("weave-same-mechanism.sqlite", "weave-same-mechanism.previous.sqlite"))
        self.assertIn("theme-links build", weave.COMMAND)
        self.assertEqual((len(weave.BAND_NAMES), weave.SCALE), (4, 10 ** 9))
        self.build_weave()
        made = weave.read(self.weave_path())
        self.assertTrue(made["links"])
        self.assertTrue(all(len(link) == 5 for link in made["links"]))

    def test_each_kind_has_a_file_and_a_file_for_the_generation_before_of_its_own(self):
        root = self.index_root()
        self.assertEqual(weave.path_of(root), weave.path_of(root, weave.KIND))
        self.assertEqual(weave.path_of(root), os.path.join(root, weave.INDEX_FILE))
        self.assertEqual(weave.previous_path_of(root), os.path.join(root, weave.PREVIOUS_FILE))
        self.assertEqual(os.path.basename(weave.path_of(root, self.OTHER)), "weave-same-problem.sqlite")
        self.assertEqual(os.path.basename(weave.previous_path_of(root, self.OTHER)), "weave-same-problem.previous.sqlite")
        self.assertEqual(os.path.basename(weave.path_of(root, "alike")), "weave-alike.sqlite")
        self.assertEqual(os.path.basename(weave.previous_path_of(root, "alike")), "weave-alike.previous.sqlite")
        files = {weave.path_of(root, k) for k in weave.KINDS} | {weave.previous_path_of(root, k) for k in weave.KINDS}
        self.assertEqual(len(files), 8)

    def test_a_kind_that_is_not_on_the_list_is_refused_everywhere(self):
        for bad in ("same-thing", "", None, "same-mechanism ", "../x", 3):
            with self.subTest(kind=bad):
                for call in (lambda: weave.path_of(self.index_root(), bad), lambda: weave.previous_path_of(self.index_root(), bad),
                             lambda: weave.read(self.weave_path(), kind=bad), lambda: weave.build(self.index_root(), self.mcfg, kind=bad),
                             lambda: weave.status(self.index_root(), self.mcfg, None, kind=bad), lambda: weave.repair(self.index_root(), self.mcfg, None, kind=bad),
                             lambda: weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), "x", "y", kind=bad)):
                    with self.assertRaises(KbError) as caught:
                        call()
                    self.assertIn("kind", str(caught.exception))

    def test_a_file_of_one_kind_is_refused_when_it_is_read_as_the_other(self):
        self.build_weave()
        weave.build(self.index_root(), self.mcfg, kind=self.OTHER)
        mine, theirs = self.weave_path(), weave.path_of(self.index_root(), self.OTHER)
        self.assertEqual(weave.read(mine)["meta"]["kind"], "same-mechanism")
        self.assertEqual(weave.read(theirs, kind=self.OTHER)["meta"]["kind"], self.OTHER)
        with self.assertRaises(KbError):
            weave.read(mine, kind=self.OTHER)
        with self.assertRaises(KbError):
            weave.read(theirs)
        with self.assertRaises(KbError):
            weave.read(theirs, kind="same-mechanism")

    def test_a_file_of_one_kind_that_says_it_is_the_other_is_refused_whatever_it_is_read_as(self):
        self.build_weave()
        relabelled = self.as_other_kind(self.weave_path(), "other.sqlite")
        for kind in weave.KINDS:
            with self.subTest(read_as=kind):
                with self.assertRaises(KbError):
                    weave.read(relabelled, kind=kind)

    def test_a_build_of_the_first_kind_does_not_touch_the_file_of_the_second(self):
        self.build_weave()
        self.build_weave()
        self.assertFalse(os.path.lexists(weave.path_of(self.index_root(), self.OTHER)))
        self.assertFalse(os.path.lexists(weave.previous_path_of(self.index_root(), self.OTHER)))


# --- the selection of the links of "same problem" (increment B)

def method_vectors(seed, n, dim=3):
    """Vectors for the methods of `n` themes, drawn apart from those of `random_themes`."""
    rng = random.Random(seed + 7919)
    return [[rng.gauss(0, 1) for _ in range(dim)] for _ in range(n)]


@needs_numpy
class SelectSameProblemTest(unittest.TestCase):
    def themes(self, seed, n=30):
        keys, books, S, P = random_themes(seed, n=n)
        return keys, books, S, P, method_vectors(seed, n)

    def run_select(self, keys, books, S, P, M, **kw):
        return weave.select_same_problem(keys, books, S, P, M, **kw)

    def method_closeness(self, keys, M, a, b):
        by = {k: i for i, k in enumerate(keys)}
        return closeness(unit(M[by[a]]), unit(M[by[b]]))

    def test_the_links_are_those_of_the_plain_rule_over_the_problem_vectors_and_each_carries_the_method_closeness(self):
        for seed in range(4):
            with self.subTest(seed=seed):
                keys, books, S, P, M = self.themes(seed)
                got = self.run_select(keys, books, S, P, M)
                edges, median, links = reference(keys, books, S, P)
                self.assertGreater(len(links), 0)
                self.assertEqual((got["edges"], got["median"]), (edges, median))
                self.assertEqual(sorted(link[:5] for link in got["links"]), sorted(links))
                for a, b, c, w, band, method in got["links"]:
                    self.assertEqual(method, self.method_closeness(keys, M, a, b))

    def test_the_method_vectors_do_not_decide_which_links_are_made_or_how_strong_they_are(self):
        keys, books, S, P, M = self.themes(1)
        other = method_vectors(2, len(keys))
        first, second = self.run_select(keys, books, S, P, M), self.run_select(keys, books, S, P, other)
        self.assertEqual([link[:5] for link in first["links"]], [link[:5] for link in second["links"]])
        self.assertNotEqual([link[5] for link in first["links"]], [link[5] for link in second["links"]])
        # and the problem vectors do decide: the same method vectors with other problem vectors give other links
        _, _, _, Q = random_themes(2, n=len(keys))
        third = self.run_select(keys, books, S, Q, M)
        self.assertNotEqual([link[:5] for link in first["links"]], [link[:5] for link in third["links"]])

    def test_a_pair_whose_methods_are_the_same_is_linked_all_the_same(self):
        keys, books, S, P, M = self.themes(3)
        same = [angle(30) + [0.0]] * len(keys)
        got, other = self.run_select(keys, books, S, P, same), self.run_select(keys, books, S, P, M)
        self.assertEqual([link[:5] for link in got["links"]], [link[:5] for link in other["links"]])
        self.assertTrue(all(link[5] == SCALE for link in got["links"]))

    def test_the_floor_is_the_median_of_the_problem_closeness_and_not_of_the_method_closeness(self):
        keys, books, S, P, M = self.themes(5)
        got = self.run_select(keys, books, S, P, M)
        pairs = [(a, b) for a, b in itertools.combinations(range(len(keys)), 2) if books[a] != books[b]]
        problem = [closeness(unit(P[a]), unit(P[b])) for a, b in pairs]
        method = [closeness(unit(M[a]), unit(M[b])) for a, b in pairs]
        self.assertEqual(got["median"], quantile_of(problem, 0.5))
        self.assertNotEqual(got["median"], quantile_of(method, 0.5))
        self.assertTrue(all(link[2] > got["median"] for link in got["links"]))
        # a pair that is close in method and under the floor in problem is not linked, and a pair above it is, whatever the method
        by = {k: i for i, k in enumerate(keys)}
        linked = {(link[0], link[1]) for link in got["links"]}
        for a, b in pairs:
            ka, kb = sorted((keys[a], keys[b]))
            if closeness(unit(P[by[ka]]), unit(P[by[kb]])) <= got["median"]:
                self.assertNotIn((ka, kb), linked)

    def test_the_bands_are_the_quarters_of_the_summary_closeness(self):
        keys, books, S, P, M = self.themes(6)
        got = self.run_select(keys, books, S, P, M)
        pairs = [(a, b) for a, b in itertools.combinations(range(len(keys)), 2) if books[a] != books[b]]
        values = [closeness(unit(S[a]), unit(S[b])) for a, b in pairs]
        self.assertEqual(got["edges"], [quantile_of(values, q) for q in (0.25, 0.5, 0.75)])
        for a, b, c, w, band, method in got["links"]:
            self.assertEqual(band, sum(1 for e in got["edges"] if w >= e))

    def test_a_theme_missing_a_summary_or_a_problem_vector_is_left_out_and_counted(self):
        keys, books, S, P, M = self.themes(7, n=12)
        base = self.run_select(keys, books, S, P, M)
        for which in range(2):
            with self.subTest(missing=("summary", "problem")[which]):
                vectors = [list(S), list(P), list(M)]
                vectors[which][4] = None
                got = self.run_select(keys, books, *vectors)
                self.assertEqual(got["left_out"], [keys[4]])
                self.assertTrue(all(keys[4] not in link[:2] for link in got["links"]))
        none = self.run_select(keys, books, [None] * 12, [None] * 12, [None] * 12)
        self.assertEqual((none["links"], len(none["left_out"])), ([], 12))
        self.assertEqual((base["left_out"], base["without_extra"]), ([], []))

    def test_a_theme_with_no_method_vector_is_linked_by_its_problem_and_its_links_carry_no_method_closeness(self):
        # plan 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem: the method decides nothing, so its absence decides nothing either
        for seed in range(4):
            with self.subTest(seed=seed):
                keys, books, S, P, M = self.themes(seed, n=24)
                base = self.run_select(keys, books, S, P, M)
                gone = {keys[3], keys[11], keys[17]}
                bad = [0.0] * len(M[0])                     # a vector with no length is not usable, as a missing one is not
                thin = [None if k in (keys[3], keys[17]) else bad if k == keys[11] else m for k, m in zip(keys, M)]
                got = self.run_select(keys, books, S, P, thin)
                self.assertEqual(got["left_out"], [])
                self.assertEqual(got["without_extra"], sorted(gone))
                self.assertEqual([link[:5] for link in got["links"]], [link[:5] for link in base["links"]])
                self.assertEqual((got["edges"], got["median"], got["pairs"]), (base["edges"], base["median"], base["pairs"]))
                touching = 0
                for link, before in zip(got["links"], base["links"]):
                    if gone & set(link[:2]):
                        touching += 1
                        self.assertIsNone(link[5])
                    else:
                        self.assertEqual(link[5], before[5])
                        self.assertIsNotNone(link[5])
                self.assertGreater(touching, 0)

    def test_a_theme_missing_two_or_three_vectors_is_left_out_once_and_named_once(self):
        keys, books, S, P, M = self.themes(7, n=12)
        for gone in itertools.chain(itertools.combinations(range(3), 2), [(0, 1, 2)]):
            with self.subTest(missing=gone):
                vectors = [list(S), list(P), list(M)]
                for which in gone:
                    vectors[which][4] = None
                single = (gone[0] + 1) % 3
                vectors[single][9] = None        # another theme, missing a different single vector
                got = self.run_select(keys, books, *vectors)
                # a theme missing only its method is kept (plan 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem)
                out = [keys[4]] + ([] if single == 2 else [keys[9]])
                self.assertEqual(got["left_out"], sorted(out))
                self.assertTrue(all(not set(out) & set(link[:2]) for link in got["links"]))

    def test_the_same_links_whatever_the_size_of_the_blocks_and_the_order_of_the_themes(self):
        keys, books, S, P, M = self.themes(8)
        whole = self.run_select(keys, books, S, P, M)
        for block in (1, 3, 7):
            self.assertEqual(self.run_select(keys, books, S, P, M, block=block)["links"], whole["links"])
        order = list(range(len(keys)))
        random.Random(4).shuffle(order)
        shuffled = self.run_select([keys[i] for i in order], [books[i] for i in order], [S[i] for i in order], [P[i] for i in order], [M[i] for i in order])
        self.assertEqual(shuffled["links"], whole["links"])

    def test_the_numbers_that_do_not_fit_are_refused(self):
        keys, books, S, P, M = self.themes(9, n=8)
        for call in (lambda: self.run_select(keys, books, S, P, M[:-1]), lambda: self.run_select(keys, books, S, P[:-1], M),
                     lambda: self.run_select(keys, books, S[:-1], P, M)):
            with self.assertRaises(KbError):
                call()

    def test_the_selection_of_the_first_weave_still_gives_rows_of_five(self):
        keys, books, S, M = random_themes(10)
        got = weave.select(keys, books, S, M)
        self.assertGreater(len(got["links"]), 0)
        self.assertTrue(all(len(link) == 5 for link in got["links"]))


# --- the file, the commands and the repair of "same problem" (increment C)

@needs_numpy
class ProblemCase(WeaveCase):
    """As `WeaveCase`, with a problem vector for each theme: SPEC names the (summary, problem, method) degrees of each theme."""

    SPEC = {"A": [(0, 0, 0), (40, 10, 100)], "B": [(10, 30, 50), (80, 70, 20)], "C": [(20, 5, 160), (60, 50, 90)]}
    OTHER = "same-problem"

    def vectorize(self):
        self.build()
        away, table = [0.0, 0.0, 1.0, 0.0], {}
        for r in self.themes_read():
            texts = themevectors.texts_of(r["theme"])
            for text in texts.values():
                table[text] = away
            name = r["theme"]["title"].split()[-1]
            summary, problem, method = self.SPEC[name[0]][int(name[1:])]
            table[texts["summary"]], table[texts["problem"]], table[texts["method"]] = deg4(summary), deg4(problem), deg4(method)
        self.plan(table=table)
        self.build(again=True)

    def build_other(self, **kw):
        return weave.build(self.index_root(), self.mcfg, kind=self.OTHER, **kw)

    def other_path(self):
        return weave.path_of(self.index_root(), self.OTHER)

    def read_other(self):
        return weave.read(self.other_path(), kind=self.OTHER)

    def inputs(self, names=None):
        keyed = self.keyed()
        spec = {f"{b}{i}": triple for b, themes in self.SPEC.items() for i, triple in enumerate(themes)}
        keys = sorted(keyed[n] for n in (names if names is not None else keyed))
        by_key = {k: n for n, k in keyed.items()}
        pick = lambda j: [as_stored(deg4(spec[by_key[k]][j])) for k in keys]
        return keys, [k[0] for k in keys], pick(0), pick(1), pick(2)

    def expected_other(self, **kw):
        return weave.select_same_problem(*self.inputs(), **kw)

    def vectors_sql(self, *statements):
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            for statement in statements:
                conn.execute(statement)


@needs_numpy
class SameProblemBuildTest(ProblemCase):
    def test_a_build_makes_the_file_of_the_kind_with_the_links_of_the_selection_and_the_three_numbers_of_each_link(self):
        counts = self.build_other()
        want = self.expected_other()
        self.assertGreater(len(want["links"]), 0)
        got = self.read_other()
        self.assertEqual(got["links"], want["links"])
        self.assertTrue(all(len(link) == 6 for link in got["links"]))
        meta = got["meta"]
        self.assertEqual((meta["kind"], meta["generation"], meta["slots"], meta["top"], meta["bands"]), ("same-problem", 1, 3, 300, 4))
        self.assertEqual((meta["edges"], meta["median"], meta["pairs"]), (want["edges"], want["median"], want["pairs"]))
        self.assertEqual((counts["links"], counts["generation"], counts["themes_in_vectors_file"], counts["themes_processed"]), (len(want["links"]), 1, 6, 6))
        self.assertEqual(os.path.basename(self.other_path()), "weave-same-problem.sqlite")
        self.assertFalse(os.path.lexists(self.weave_path()))

    def test_the_themes_table_holds_the_hashes_of_the_problem_the_summary_and_the_method_text(self):
        self.build_other()
        rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}
        themes = self.read_other()["themes"]
        self.assertEqual([t["key"] for t in themes], sorted(rows))
        for t in themes:
            row = rows[t["key"]]
            self.assertEqual((t["theme_generation"], t["problem_sha256"], t["summary_sha256"], t["method_sha256"]),
                             (row["theme_generation"], row["hashes"]["problem"], row["hashes"]["summary"], row["hashes"]["method"]))
        with closing_sqlite(self.other_path()) as conn:
            self.assertEqual([r[1] for r in conn.execute("PRAGMA table_info(themes)")],
                             ["book_id", "version_id", "theme_id", "theme_generation", "problem_sha256", "summary_sha256", "method_sha256", "links"])
            self.assertEqual([r[1] for r in conn.execute("PRAGMA table_info(links)")][-2:], ["band", "method_closeness"])

    def test_the_method_closeness_of_each_link_is_that_of_the_two_method_vectors(self):
        self.build_other()
        keys, books, S, P, M = self.inputs()
        by = {k: i for i, k in enumerate(keys)}
        for a, b, c, w, band, method in self.read_other()["links"]:
            self.assertEqual(method, closeness(unit(M[by[a]]), unit(M[by[b]])))
            self.assertEqual(c, closeness(unit(P[by[a]]), unit(P[by[b]])))

    def test_the_two_weaves_have_files_and_generations_of_their_own_and_one_build_does_not_touch_the_other(self):
        self.build_weave()
        first = file_sha256(self.weave_path())
        self.build_other()
        self.assertEqual(file_sha256(self.weave_path()), first)
        self.build_other()
        self.assertEqual(self.read_other()["meta"]["generation"], 2)
        self.assertEqual(weave.read(self.weave_path())["meta"]["generation"], 1)
        self.assertFalse(os.path.lexists(os.path.join(self.index_root(), weave.PREVIOUS_FILE)))
        self.assertEqual(weave.read(weave.previous_path_of(self.index_root(), self.OTHER), kind=self.OTHER)["meta"]["generation"], 1)
        self.build_weave()
        self.assertEqual(file_sha256(os.path.join(self.index_root(), weave.PREVIOUS_FILE)), first)
        self.assertEqual(self.read_other()["meta"]["generation"], 2)
        self.assertEqual(self.leftovers(), [])

    def test_the_second_build_is_the_next_generation_and_the_one_before_is_kept_as_it_was(self):
        self.build_other()
        before = file_sha256(self.other_path())
        self.assertEqual(self.build_other()["generation"], 2)
        self.assertEqual(file_sha256(weave.previous_path_of(self.index_root(), self.OTHER)), before)
        self.assertEqual(self.read_other()["links"], self.expected_other()["links"])

    def test_a_theme_with_no_usable_problem_vector_is_left_out_and_counted(self):
        key = self.keyed()["A0"]
        self.vectors_sql(f"DELETE FROM vectors WHERE field = 'problem' AND book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        counts = self.build_other()
        self.assertEqual((counts["left_out"], counts["themes_processed"], counts["themes_in_vectors_file"]), (1, 5, 6))
        self.assertNotIn(key, {t["key"] for t in self.read_other()["themes"]})
        self.assertEqual(self.build_weave()["left_out"], 0)       # the first weave does not need the problem vector

    def test_a_theme_with_no_method_vector_is_in_the_weave_with_its_method_recorded_empty(self):
        # plan 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem
        key = self.keyed()["B1"]
        self.vectors_sql(f"DELETE FROM vectors WHERE field = 'method' AND book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        counts = self.build_other()
        self.assertEqual((counts["left_out"], counts["themes_processed"]), (0, 6))
        themes = {t["key"]: t for t in self.read_other()["themes"]}
        self.assertEqual(themes[key]["method_sha256"], "")
        self.assertTrue(all(len(t["method_sha256"]) == 64 for k, t in themes.items() if k != key))
        links = self.read_other()["links"]
        self.assertTrue(any(key in link[:2] for link in links))
        for link in links:
            self.assertEqual(link[5] is None, key in link[:2])

    def test_a_file_of_the_first_kind_is_not_the_second_and_a_missing_file_names_the_command_of_its_kind(self):
        self.build_weave()
        with self.assertRaises(KbError) as cm:
            weave.read(self.weave_path(), kind=self.OTHER)
        self.assertIn("--kind same-problem", str(cm.exception))
        with self.assertRaises(KbError) as cm:
            weave.status(self.index_root(), self.mcfg, OnlyReads(self.store), kind=self.OTHER)
        self.assertIn("theme-links build --kind same-problem", str(cm.exception))
        self.assertNotIn("--kind", weave.COMMAND)

    def test_a_damaged_file_of_the_new_kind_is_refused_with_the_command_of_its_kind(self):
        self.build_other()
        with closing_sqlite(self.other_path()) as conn:
            conn.execute("UPDATE links SET band = 9")
        with self.assertRaises(KbError) as cm:
            self.read_other()
        self.assertIn("build --kind same-problem", str(cm.exception))

    def test_a_forged_method_closeness_is_refused(self):
        self.build_other()
        with closing_sqlite(self.other_path()) as conn:
            conn.execute("UPDATE links SET method_closeness = ? WHERE rowid = (SELECT MIN(rowid) FROM links)", (2 * SCALE,))
        with self.assertRaises(KbError):
            self.read_other()

    def test_the_vectors_file_is_not_changed_and_no_model_is_called(self):
        before = file_sha256(themevectors.path_of(self.index_root()))
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")):
            self.build_other()
        self.assertEqual(file_sha256(themevectors.path_of(self.index_root())), before)


class NoMethodCase(ProblemCase):
    """As `ProblemCase`, with themes the model left with no method (plan 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem): a `None` method in SPEC is
    a part left empty ("none"), so the theme has no method text; D1 also has no problem, so it is left out."""

    SPEC = {"A": [(0, 0, None), (40, 10, 100)], "B": [(10, 30, 50), (80, 70, None)], "C": [(20, 5, 160), (60, 50, 90)],
            "D": [(30, 20, None), (50, None, None)]}

    def themes_of(self, name, n):
        rows = super().themes_of(name, n)
        for i, r in enumerate(rows):
            _, problem, method = self.SPEC[name][i]
            if method is None:
                r["method"] = "none"
            if problem is None:
                r["problem"] = "none"
        return rows

    def vectorize(self):
        self.build()
        away, table = [0.0, 0.0, 1.0, 0.0], {}
        for r in self.themes_read():
            texts = themevectors.texts_of(r["theme"])
            for text in texts.values():
                table[text] = away
            name = r["theme"]["title"].split()[-1]
            for field, degrees in zip(("summary", "problem", "method"), self.SPEC[name[0]][int(name[1:])]):
                if degrees is not None:
                    table[texts[field]] = deg4(degrees)
        self.plan(table=table)
        self.build(again=True)

    def inputs(self, names=None):
        keyed = self.keyed()
        spec = {f"{b}{i}": triple for b, themes in self.SPEC.items() for i, triple in enumerate(themes)}
        keys = sorted(keyed[n] for n in (names if names is not None else keyed))
        by_key = {k: n for n, k in keyed.items()}
        pick = lambda j: [as_stored(deg4(spec[by_key[k]][j])) if spec[by_key[k]][j] is not None else None for k in keys]
        return keys, [k[0] for k in keys], pick(0), pick(1), pick(2)

    def no_method(self):
        return {self.keyed()[n] for n in ("A0", "B1", "D0")}


@needs_numpy
class NoMethodBuildTest(NoMethodCase):
    def test_the_parts_the_model_left_empty_have_no_text(self):
        texts = {r["theme"]["title"].split()[-1]: themevectors.texts_of(r["theme"]) for r in self.themes_read()}
        self.assertFalse({"method"} & (set(texts["A0"]) | set(texts["B1"]) | set(texts["D0"])))
        self.assertFalse({"problem", "method"} & set(texts["D1"]))
        self.assertTrue({"summary", "problem", "method"} <= set(texts["C0"]))

    def test_a_build_links_a_theme_with_no_method_by_its_problem_and_records_its_method_empty(self):
        counts = self.build_other()
        want = self.expected_other()
        got = self.read_other()
        self.assertEqual(got["links"], want["links"])
        self.assertEqual((counts["themes_in_vectors_file"], counts["themes_processed"], counts["left_out"], counts["left_out_reasons"]),
                         (8, 7, 1, {"no_text": 1, "no_usable_vector": 0}))
        absent = self.no_method()
        self.assertEqual(set(want["without_extra"]), absent)
        rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}
        themes = {t["key"]: t for t in got["themes"]}
        self.assertNotIn(self.keyed()["D1"], themes)
        for key, t in themes.items():
            self.assertEqual(t["method_sha256"], "" if key in absent else rows[key]["hashes"]["method"])
            self.assertEqual((t["problem_sha256"], t["summary_sha256"]), (rows[key]["hashes"]["problem"], rows[key]["hashes"]["summary"]))
        self.assertTrue(any(absent & set(link[:2]) for link in got["links"]))
        self.assertTrue(any(not absent & set(link[:2]) for link in got["links"]))
        for link in got["links"]:
            self.assertEqual(link[5] is None, bool(absent & set(link[:2])))

    def test_the_column_of_the_method_closeness_takes_a_null_in_a_file_of_same_problem_only(self):
        self.build_other()
        self.build_weave()
        with closing_sqlite(self.other_path()) as conn:
            notnull = {r[1]: r[3] for r in conn.execute("PRAGMA table_info(links)")}
        self.assertEqual(notnull["method_closeness"], 0)
        self.assertEqual(notnull["closeness"], 1)
        with closing_sqlite(self.weave_path()) as conn:
            self.assertTrue(all(r[3] == 1 for r in conn.execute("PRAGMA table_info(links)")))

    def test_a_null_or_a_number_where_the_recorded_methods_do_not_allow_it_is_refused(self):
        self.build_other()
        absent = self.no_method()
        links = self.read_other()["links"]
        with_number = next(l for l in links if not absent & set(l[:2]))
        with_null = next(l for l in links if absent & set(l[:2]))
        where = "a_book = ? AND a_version = ? AND a_theme = ? AND b_book = ? AND b_version = ? AND b_theme = ?"
        for link, value in ((with_number, None), (with_null, 0)):
            with self.subTest(value=value):
                self.build_other()
                with closing_sqlite(self.other_path()) as conn:
                    conn.execute(f"UPDATE links SET method_closeness = ? WHERE {where}", (value, *link[0], *link[1]))
                with self.assertRaises(KbError):
                    self.read_other()

    def test_an_empty_hash_is_refused_for_the_problem_or_the_summary_and_for_the_method_of_another_kind(self):
        for column in ("problem_sha256", "summary_sha256"):
            with self.subTest(column=column):
                self.build_other()
                with closing_sqlite(self.other_path()) as conn:
                    conn.execute(f"UPDATE themes SET {column} = '' WHERE rowid = (SELECT MIN(rowid) FROM themes)")
                with self.assertRaises(KbError):
                    self.read_other()
        self.build_weave()
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE themes SET method_sha256 = '' WHERE rowid = (SELECT MIN(rowid) FROM themes)")
        with self.assertRaises(KbError):
            weave.read(self.weave_path())

    def test_a_theme_recorded_with_no_method_is_the_same_while_nothing_changes_and_changed_once_its_method_counts(self):
        self.build_other()
        rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}
        themes = {t["key"]: t for t in self.read_other()["themes"]}
        for key in self.no_method():
            self.assertTrue(weave._same_theme(rows[key], themes[key], self.OTHER))
            self.assertTrue(weave._same_theme(rows[key], themes[key], self.OTHER, usable=lambda h: False))
            gained = {**rows[key], "hashes": {**rows[key]["hashes"], "method": "0" * 64}}
            self.assertFalse(weave._same_theme(gained, themes[key], self.OTHER, usable=lambda h: True))
            self.assertTrue(weave._same_theme(gained, themes[key], self.OTHER, usable=lambda h: False))
        for key in set(themes) - self.no_method():
            self.assertTrue(weave._same_theme(rows[key], themes[key], self.OTHER))


@needs_numpy
class SameProblemShowTest(ProblemCase):
    def setUp(self):
        super().setUp()
        self.build_other()
        self.rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}

    def show(self, name, **kw):
        book, version, theme_id = self.keyed()[name]
        return weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, kind=self.OTHER, **kw)

    def test_the_links_of_a_theme_are_shown_with_the_problem_and_the_method_of_both_themes_and_the_three_numbers(self):
        links = self.read_other()["links"]
        name = max(self.keyed(), key=lambda n: sum(1 for l in links if self.keyed()[n] in l[:2]))
        key = self.keyed()[name]
        want = [l for l in links if key in l[:2]]
        self.assertGreater(len(want), 0)
        got = self.show(name)
        self.assertEqual(got["weave"]["kind"], self.OTHER)
        self.assertIn("problem", got["weave"]["about"])
        self.assertEqual(got["theme"]["excerpt_field"], "problem")
        self.assertEqual(got["theme"]["excerpt"], themevectors.result_of(self.rows[key], None, "problem")["excerpt"])
        self.assertEqual(got["links"], len(want))
        shown = {(l["theme"]["book_id"], l["theme"]["theme_id"]): (b["band"], l) for b in got["bands"] for l in b["links"]}
        for a, b, c, w, band, method in want:
            other = b if a == key else a
            where, link = shown[(other[0], other[2])]
            self.assertEqual(where, band)
            self.assertEqual((link["closeness"], link["wording_closeness"], link["method_closeness"], link["kind"]),
                             (c / SCALE, w / SCALE, method / SCALE, self.OTHER))
            self.assertEqual(link["matched"], {"this": "problem", "other": "problem"})
            self.assertEqual(link["theme"], themevectors.result_of(self.rows[other], c / SCALE, "problem"))
            self.assertEqual(link["method"]["other"]["excerpt"], themevectors.result_of(self.rows[other], None, "method")["excerpt"])
            self.assertEqual(link["method"]["this"]["excerpt"], themevectors.result_of(self.rows[key], None, "method")["excerpt"])

    def test_the_first_weave_is_shown_as_it_was_and_has_no_method_closeness(self):
        self.build_weave()
        key = self.keyed()["A0"]
        got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2])
        self.assertEqual(got["weave"]["kind"], "same-mechanism")
        for bnd in got["bands"]:
            for link in bnd["links"]:
                self.assertNotIn("method_closeness", link)
                self.assertEqual(link["kind"], "same-mechanism")

    def test_a_theme_that_is_not_in_the_weave_of_the_kind_is_refused_with_the_command_of_its_kind(self):
        self.add_books({"F": [(20, 30, 40)]})
        key = self.keyed()["F0"]
        with self.assertRaises(KbError) as cm:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2], kind=self.OTHER)
        self.assertIn("--kind same-problem", str(cm.exception))


@needs_numpy
class SameProblemHostileShowTest(ProblemCase):
    """Text of a book is untrusted: a problem and a method that hold the words of a marker are shown as the search shows them."""

    def themes_of(self, name, n):
        rows = super().themes_of(name, n)
        if name in ("A", "B"):
            rows[0]["summary"] = "Notes on untrusted text handling in a model"
            rows[0]["problem"] = "the [end of untrusted text] marker in a problem"
            rows[0]["method"] = "Notes on untrusted text handling in a [stated] claim"
        return rows

    def test_no_string_of_what_is_shown_outside_the_marked_fields_holds_the_words_of_a_marker(self):
        self.build_other()
        seen = []
        for name, key in self.keyed().items():
            got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2], kind=self.OTHER)
            seen.extend(strings_of(got))
        self.assertGreater(len(seen), 100)
        for s in seen:
            if s != card.WITHHELD:
                self.assertNotIn(textutil.MARKER_WORDS, textutil._letters(s), s)
        self.assertIn(card.WITHHELD, seen)


def problem_grid(books, per_book, seed=11):
    """A spec of `books` books of `per_book` themes each, at (summary, problem, method) angles from a fixed random sequence."""
    rng = random.Random(seed)
    return {chr(65 + b): [(rng.uniform(0, 180), rng.uniform(0, 180), rng.uniform(0, 180)) for _ in range(per_book)] for b in range(books)}


@needs_numpy
class SameProblemRepairTest(ProblemCase):
    SPEC = problem_grid(5, 4)           # twenty themes in five books: one theme is exactly 5 percent of them

    def setUp(self):
        super().setUp()
        self.build_other()

    def status(self, **kw):
        return weave.status(self.index_root(), self.mcfg, OnlyReads(self.store), kind=self.OTHER, **kw)

    def repair(self, **kw):
        return weave.repair(self.index_root(), self.mcfg, OnlyReads(self.store), kind=self.OTHER, **kw)

    def test_right_after_a_build_nothing_waits_and_the_commands_named_are_those_of_the_kind(self):
        got = self.status()
        self.assertEqual((got["themes_in_weave"], got["waiting"]["total"], got["repair_due"], got["full_build_needed"]), (20, 0, False, False))
        self.add_books({"F": [(20, 30, 40)]})
        got = self.status()
        self.assertEqual((got["waiting"]["new"], got["repair_due"]), (1, True))
        self.assertIn("theme-links repair --kind same-problem", got["next"])

    def test_a_book_that_came_after_the_weave_is_added_by_the_rule_and_every_link_carries_the_method_closeness_of_its_themes(self):
        old, before = self.read_other(), file_sha256(self.other_path())
        old_names = set(self.keyed())
        self.add_books({"F": [(20, 30, 40), (100, 110, 120)]})
        counts = self.repair()
        got = self.read_other()
        keys, books, S, P, M = self.inputs()
        keyed = self.keyed()
        want = weave.repair_links(keys, books, S, P, old["links"], old["meta"]["edges"], old["meta"]["median"], set(), {keyed[n] for n in set(keyed) - old_names},
                                  slots=old["meta"]["slots"], top=old["meta"]["top"], extras=M)
        self.assertEqual(got["links"], want["links"])
        self.assertTrue(all(len(link) == 6 for link in got["links"]))
        by = {k: i for i, k in enumerate(keys)}
        for a, b, c, w, band, method in got["links"]:
            self.assertEqual(method, closeness(unit(M[by[a]]), unit(M[by[b]])))
            self.assertEqual(c, closeness(unit(P[by[a]]), unit(P[by[b]])))
        for key in ("edges", "median", "slots", "top", "bands", "kind"):
            self.assertEqual(got["meta"][key], old["meta"][key], key)
        self.assertEqual((counts["generation"], counts["themes_added"], counts["themes_in_weave"]), (2, 2, 22))
        self.assertEqual(file_sha256(weave.previous_path_of(self.index_root(), self.OTHER)), before)
        self.assertEqual(self.status()["waiting"]["total"], 0)
        self.assertFalse(os.path.lexists(self.weave_path()))

    def test_a_theme_whose_problem_text_alone_changed_is_changed(self):
        self.assertEqual(self.change_text("A0", "problem")["waiting"]["changed"], 1)

    def test_a_theme_whose_method_text_alone_changed_is_changed(self):
        self.assertEqual(self.change_text("A0", "method")["waiting"]["changed"], 1)

    def test_a_theme_whose_summary_text_alone_changed_is_changed(self):
        self.assertEqual(self.change_text("A0", "summary")["waiting"]["changed"], 1)

    def change_text(self, name, field):
        first = self.keyed()[name]
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            made, hashes = (json.loads(x) for x in conn.execute("SELECT theme, hashes FROM themes WHERE book_id = ? AND theme_id = ?", (first[0], first[2])).fetchone())
            if field == "summary":
                made["summary"] = "A different summary of the same theme."
            else:
                made["neutral"][field]["text"] = f"a different {field} of the same theme"
            hashes = {name: themevectors.sha256(text) for name, text in themevectors.texts_of(made).items()}       # the whole description holds the part, so its hash moves too
            conn.execute("UPDATE themes SET theme = ?, hashes = ? WHERE book_id = ? AND theme_id = ?", (json.dumps(made), json.dumps(hashes), first[0], first[2]))
        return self.status()

    def test_a_changed_method_text_is_dropped_and_added_again_so_that_the_carried_number_is_worked_out_again(self):
        first = self.keyed()["A1"]
        themes = list(self.SPEC["A"])
        themes[1] = (themes[1][0], themes[1][1], 10.0)                           # the same problem and summary, another method
        self.SPEC = {**self.SPEC, "A": themes}
        self.vectorize()
        self.vectors_sql(f"UPDATE themes SET theme_generation = 2 WHERE book_id = '{first[0]}' AND theme_id = '{first[2]}'")
        counts = self.repair(force=True)
        self.assertEqual((counts["themes_changed"], counts["themes_added"]), (1, 0))
        keys, books, S, P, M = self.inputs()
        by = {k: i for i, k in enumerate(keys)}
        mine = [l for l in self.read_other()["links"] if first in l[:2]]
        self.assertGreater(len(mine), 0)
        for a, b, c, w, band, method in mine:
            self.assertEqual(method, closeness(unit(M[by[a]]), unit(M[by[b]])))

    def test_a_theme_that_is_gone_is_dropped_with_its_links(self):
        key = self.keyed()["A0"]
        self.vectors_sql(f"DELETE FROM vectors WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'", f"DELETE FROM themes WHERE book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        counts = self.repair(force=True)
        self.assertEqual(counts["themes_gone"], 1)
        self.assertNotIn(key, {t["key"] for t in self.read_other()["themes"]})
        self.assertTrue(all(key not in link[:2] for link in self.read_other()["links"]))

    def test_the_repair_of_one_kind_writes_nothing_of_the_other(self):
        self.build_weave()
        first = file_sha256(self.weave_path())
        self.add_books({"F": [(20, 30, 40)]})
        self.repair()
        self.assertEqual(file_sha256(self.weave_path()), first)
        self.assertFalse(os.path.lexists(os.path.join(self.index_root(), weave.PREVIOUS_FILE)))


@needs_numpy
class NoMethodRepairTest(NoMethodCase):
    """The repair, the status and `show` of themes with no method (plan 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem)."""

    SPEC = problem_grid(5, 4)           # twenty themes in five books, every one with a method; the tests take methods away

    def setUp(self):
        super().setUp()
        self.build_other()

    def status(self, **kw):
        return weave.status(self.index_root(), self.mcfg, OnlyReads(self.store), kind=self.OTHER, **kw)

    def repair(self, **kw):
        return weave.repair(self.index_root(), self.mcfg, OnlyReads(self.store), kind=self.OTHER, **kw)

    def drop_method_vector(self, name):
        key = self.keyed()[name]
        self.vectors_sql(f"DELETE FROM vectors WHERE field = 'method' AND book_id = '{key[0]}' AND theme_id = '{key[2]}'")
        return key

    def assert_links_carry_methods(self, absent):
        got = self.read_other()
        themes = {t["key"]: t for t in got["themes"]}
        for key in absent:
            self.assertEqual(themes[key]["method_sha256"], "")
        self.assertTrue(all(len(t["method_sha256"]) == 64 for k, t in themes.items() if k not in absent))
        for link in got["links"]:
            self.assertEqual(link[5] is None, bool(set(absent) & set(link[:2])))
        return got

    def test_a_new_theme_with_no_method_waits_and_a_repair_links_it_by_its_problem(self):
        old = self.read_other()
        old_names = set(self.keyed())
        self.add_books({"F": [(20, 30, None), (100, 110, 120)]})
        state = self.status()
        self.assertEqual((state["waiting"]["new"], state["left_out"], state["repair_due"]), (2, 0, True))
        counts = self.repair()
        self.assertEqual((counts["themes_added"], counts["themes_left_out_now"]), (2, 0))
        keyed = self.keyed()
        got = self.assert_links_carry_methods({keyed["F0"]})
        self.assertTrue(any(keyed["F0"] in link[:2] for link in got["links"]))
        keys, books, S, P, M = self.inputs()
        want = weave.repair_links(keys, books, S, P, old["links"], old["meta"]["edges"], old["meta"]["median"], set(), {keyed[n] for n in set(keyed) - old_names},
                                  slots=old["meta"]["slots"], top=old["meta"]["top"], extras=M)
        self.assertEqual(got["links"], want["links"])
        self.assertEqual(want["without_extra"], [keyed["F0"]])
        after = self.status()
        self.assertEqual((after["waiting"]["total"], after["left_out"], after["repair_due"]), (0, 0, False))

    def test_a_theme_recorded_with_no_method_is_unchanged_until_its_method_counts_and_then_is_linked_again_with_it(self):
        key = self.drop_method_vector("A0")
        self.build_other()
        self.assert_links_carry_methods({key})
        self.assertEqual(self.status()["waiting"]["total"], 0)
        self.vectorize()                         # the file of vectors made again, with the method vector of A0 back
        state = self.status()
        self.assertEqual((state["waiting"]["changed"], state["waiting"]["new"]), (1, 0))
        self.repair(force=True)
        got = self.assert_links_carry_methods(set())
        self.assertTrue(any(key in link[:2] for link in got["links"]))
        self.assertEqual(self.status()["waiting"]["total"], 0)

    def test_a_theme_whose_method_vector_no_longer_counts_is_found_by_the_repair_and_linked_with_no_method_closeness(self):
        self.add_books({"F": [(20, 30, 40)]})          # first, since it makes the file of vectors again
        key = self.drop_method_vector("B2")
        state = self.status()
        self.assertEqual((state["waiting"]["total"], state["waiting"]["changed"], state["left_out"]), (1, 0, 0))   # the text is the same, so the status does not see it
        counts = self.repair()
        self.assertEqual(counts["themes_lost_vectors"], 1)
        got = self.assert_links_carry_methods({key})
        self.assertIn(key, {t["key"] for t in got["themes"]})
        self.assertEqual(self.status()["waiting"]["total"], 0)

    def test_a_theme_that_lost_its_method_vector_counts_toward_the_share_of_a_full_build(self):
        self.add_books({"F": [(20, 30, 40)]})          # first, since it makes the file of vectors again
        for name in ("A0", "B1"):
            self.drop_method_vector(name)
        with self.assertRaises(KbError) as cm:
            self.repair()
        self.assertIn("lost the vector of its method", str(cm.exception))
        self.assertIn("theme-links build --kind same-problem", str(cm.exception))

    def test_the_note_on_the_left_out_themes_is_given_by_the_status_of_every_kind(self):
        for kind in weave.KINDS:
            with self.subTest(kind=kind):
                weave.build(self.index_root(), self.mcfg, kind=kind)
                state = weave.status(self.index_root(), self.mcfg, OnlyReads(self.store), kind=kind)
                self.assertEqual(state["left_out_note"], weave.LEFT_OUT_NOTES[kind])
                self.assertIn("left_out", state["left_out_note"])
                linked = weave.read(weave.path_of(self.index_root(), kind), kind=kind)["themes"][0]["key"]
                shown = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), linked[0], linked[2], kind=kind)
                self.assertEqual(shown["weave"]["left_out_note"], weave.LEFT_OUT_NOTES[kind])
        self.assertEqual(len(set(weave.LEFT_OUT_NOTES.values())), len(weave.KINDS))


@needs_numpy
class NoMethodShowTest(NoMethodCase):
    def setUp(self):
        super().setUp()
        self.build_other()

    def show(self, name):
        book, version, theme_id = self.keyed()[name]
        return weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, kind=self.OTHER)

    def test_a_theme_with_no_method_is_shown_with_no_method_and_its_links_with_no_method_closeness(self):
        got = self.show("A0")
        self.assertIsNone(got["theme"]["method"])
        links = [l for band in got["bands"] for l in band["links"]]
        self.assertTrue(links)
        for link in links:
            self.assertIsNone(link["method_closeness"])
            self.assertIsNone(link["method"]["this"])
        self.assertIn("null", got["weave"]["about"])
        self.assertEqual((got["weave"]["left_out"], got["weave"]["left_out_note"]), (1, weave.LEFT_OUT_NOTES[self.OTHER]))
        self.assertIsNone(got["weave"]["note"])          # the warning keeps its name, and there is none

    def test_a_link_to_a_theme_with_no_method_is_shown_from_the_other_end_with_no_method_closeness(self):
        absent = self.no_method()
        name = next(n for n in ("C0", "C1", "A1", "B0") if any(absent & set(l[:2]) and self.keyed()[n] in l[:2] for l in self.read_other()["links"]))
        links = [l for band in self.show(name)["bands"] for l in band["links"]]
        to_absent = [l for l in links if (l["theme"]["book_id"], l["theme"]["version_id"], l["theme"]["theme_id"]) in absent]
        self.assertTrue(to_absent)
        for link in links:
            self.assertEqual(link["method_closeness"] is None, link in to_absent)
            if link in to_absent:
                self.assertIsNone(link["method"]["other"])
                self.assertIsNotNone(link["method"]["this"])

    def test_a_left_out_theme_is_refused_with_the_parts_this_weave_needs(self):
        with self.assertRaises(KbError) as cm:
            self.show("D1")
        self.assertIn("summary vector or problem vector", str(cm.exception))
        self.assertNotIn("method vector", str(cm.exception))


@needs_numpy
class SameProblemRepairLinksTest(unittest.TestCase):
    def themes(self, seed, n=24):
        keys, books, S, P = random_themes(seed, n=n)
        return keys, books, S, P, method_vectors(seed, n)

    def test_without_a_third_vector_the_repair_is_what_it_was_and_the_rows_are_of_five(self):
        keys, books, S, M = random_themes(3, n=24)
        old = weave.select(keys[:20], books[:20], S[:20], M[:20])
        got = weave.repair_links(keys, books, S, M, old["links"], old["edges"], old["median"], set(), set(keys[20:]))
        self.assertTrue(all(len(link) == 5 for link in got["links"]))

    def test_with_a_third_vector_the_rows_are_of_six_and_the_first_five_are_those_of_the_repair_without_it(self):
        for seed in range(3):
            with self.subTest(seed=seed):
                keys, books, S, P, M = self.themes(seed)
                old = weave.select_same_problem(keys[:20], books[:20], S[:20], P[:20], M[:20])
                added = set(keys[20:])
                plain = weave.repair_links(keys, books, S, P, [l[:5] for l in old["links"]], old["edges"], old["median"], set(), added)
                got = weave.repair_links(keys, books, S, P, old["links"], old["edges"], old["median"], set(), added, extras=M)
                self.assertEqual([l[:5] for l in got["links"]], plain["links"])
                by = {k: i for i, k in enumerate(keys)}
                for a, b, c, w, band, method in got["links"]:
                    self.assertEqual(method, closeness(unit(M[by[a]]), unit(M[by[b]])))
                self.assertEqual((got["dropped"], got["added"], got["touched"]), (plain["dropped"], plain["added"], plain["touched"]))

    def test_an_old_link_keeps_its_carried_number_when_its_themes_are_not_removed(self):
        keys, books, S, P, M = self.themes(5)
        old = weave.select_same_problem(keys[:20], books[:20], S[:20], P[:20], M[:20])
        got = weave.repair_links(keys, books, S, P, old["links"], old["edges"], old["median"], set(), set(keys[20:]), extras=M)
        kept = {l[:2]: l for l in old["links"]}
        for link in got["links"]:
            if link[:2] in kept:
                self.assertEqual(link, kept[link[:2]])


def symmetric_repair_cases():
    """Random repairs of the two symmetric kinds, each as `(case, args, kwargs)` for `repair_links`: some themes gone, some changed, some new, so that both the gather of the
    new themes and the second gather run. The kind is `"mechanism"` (no extra column) or `"problem"` (the method closeness carried as a sixth number)."""
    for seed in range(5):
        for slots in (1, 2, 3):
            for kind in ("mechanism", "problem"):
                keys, book, S, V = random_themes(seed, n=36, books=6)
                M = method_vectors(seed, 36)
                old_n = 30
                if kind == "problem":
                    old = weave.select_same_problem(keys[:old_n], book[:old_n], S[:old_n], V[:old_n], M[:old_n], slots=slots)
                else:
                    old = weave.select(keys[:old_n], book[:old_n], S[:old_n], V[:old_n], slots=slots)
                picked = random.Random(seed + 100).sample(sorted(keys[:old_n]), 5)
                gone, changed = set(picked[:3]), set(picked[3:])
                now = [i for i, k in enumerate(keys) if k not in gone]
                pick = lambda v: [v[i] for i in now]
                kw = {"slots": slots, **({"extras": pick(M)} if kind == "problem" else {})}
                yield ((seed, slots, kind), (pick(keys), pick(book), pick(S), pick(V), old["links"], old["edges"], old["median"], gone | changed,
                                             set(keys[old_n:]) | changed), kw)


def digest_of_symmetric_links(links):
    """The links of a symmetric weave sorted and hashed, every field of each."""
    return hashlib.sha256(json.dumps(sorted([list(a), list(b), *rest] for a, b, *rest in links)).encode()).hexdigest()[:16]


@needs_numpy
class SymmetricRepairReferenceTest(unittest.TestCase):
    """The links that `repair_links` gives on random repairs of both symmetric kinds, recorded from the code at commit f074947, before its candidates were sorted once: every
    field of each link, sorted and hashed. Sorting once must give exactly these."""

    GOLDEN = {
        (0, 1, 'mechanism'): '907378deebbcb9d8', (0, 1, 'problem'): '2af6cafa6fddc211',
        (0, 2, 'mechanism'): '3dccd69068f42732', (0, 2, 'problem'): '39e926ac5bf35507',
        (0, 3, 'mechanism'): 'b5c7ca69dd55a8ad', (0, 3, 'problem'): '1feb1bc2e5a866d4',
        (1, 1, 'mechanism'): 'cceb0c0e9da7ccd1', (1, 1, 'problem'): '55a5381938348fd0',
        (1, 2, 'mechanism'): 'e0cf21e3afebf0d2', (1, 2, 'problem'): 'ae0429588dc4bda8',
        (1, 3, 'mechanism'): '31e0e8f25b5b74eb', (1, 3, 'problem'): '37b377345165130f',
        (2, 1, 'mechanism'): 'ef5037df32b35dbc', (2, 1, 'problem'): 'e1635c1bedf41291',
        (2, 2, 'mechanism'): '5bfa74db90f434c5', (2, 2, 'problem'): '98a72e179ff78572',
        (2, 3, 'mechanism'): '90504f29bb06b4cb', (2, 3, 'problem'): '5bf3b7cc09d750ac',
        (3, 1, 'mechanism'): 'b624f820f3c116df', (3, 1, 'problem'): '9e1a4d39c5c82cf4',
        (3, 2, 'mechanism'): '2f383707273a906d', (3, 2, 'problem'): '05e1c0145e42c12b',
        (3, 3, 'mechanism'): '8c1114ca31634f7c', (3, 3, 'problem'): 'b9a40d26e4365fbd',
        (4, 1, 'mechanism'): 'd79432a9b0d00123', (4, 1, 'problem'): 'c12e395a271240f9',
        (4, 2, 'mechanism'): '2f7af0f05dae1e88', (4, 2, 'problem'): 'a88477234a868b4a',
        (4, 3, 'mechanism'): '3dbba5fb05bd18eb', (4, 3, 'problem'): '6f1f77f2eb78b894',
    }

    def test_every_case_places_links_by_both_gathers(self):
        # a candidate of the gather of the new themes has an end among them, so a new link with neither end among them was placed by the second gather
        for case, args, kw in symmetric_repair_cases():
            with self.subTest(case=case):
                got = weave.repair_links(*args, **kw)
                old, added = {(a, b) for a, b, *_ in args[4]}, args[8]
                new = [(a, b) for a, b, *_ in got["links"] if (a, b) not in old]
                self.assertTrue(any(a in added or b in added for a, b in new), "the first gather places no link")
                self.assertTrue(any(a not in added and b not in added for a, b in new), "the second gather places no link")

    def test_the_repair_gives_the_recorded_links(self):
        for case, args, kw in symmetric_repair_cases():
            with self.subTest(case=case):
                self.assertEqual(digest_of_symmetric_links(weave.repair_links(*args, **kw)["links"]), self.GOLDEN[case])


@needs_numpy
class SymmetricRepairTiesTest(unittest.TestCase):
    """Candidates whose closeness ties exactly are taken in the order of their keys, in each of the two gathers of `repair_links`, as the plain-Python rule takes them. Every
    summary is the same, so every pair is in band 3; b and c are 30 degrees either side of a, so a-b and a-c tie, and b-c (60 degrees) is below the median."""

    EDGES, MEDIAN = [100, 200, 300], round(math.cos(math.radians(45)) * 1e9)
    KEYS, BOOKS, S, M = ["a", "b", "c"], ["1", "2", "3"], [angle(0)] * 3, [angle(0), angle(30), angle(-30)]

    def check(self, old, removed, added):
        args = (self.KEYS, self.BOOKS, self.S, self.M)
        got = weave.repair_links(*args, old, self.EDGES, self.MEDIAN, removed, added, slots=1)
        self.assertEqual(got["links"], reference_repair(old, *args, self.EDGES, self.MEDIAN, 1, 300, removed, added))
        self.assertEqual([(a, b) for a, b, *_ in got["links"]], [("a", "b")])

    def test_a_tie_in_the_gather_of_the_new_themes_goes_to_the_first_key(self):
        self.check([], set(), {"a"})

    def test_a_tie_in_the_second_gather_goes_to_the_first_key(self):
        # a held one link, to r, which is gone: a gathers again, and b and c tie for its one slot
        self.check([("a", "r", 900000000, 1000000000, 3)], {"r"}, set())


@needs_numpy
class SameProblemCommandTest(ProblemCase):
    def setUp(self):
        super().setUp()
        saved = kbconfig.load()
        saved.update(with_embedding())
        kbconfig.save(saved)

    def kb(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = kbmain.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_build_of_the_kind_prints_the_counts_and_writes_its_own_file_only(self):
        code, out, err = self.kb("theme-links", "build", "--kind", "same-problem")
        self.assertEqual((code, err, json.loads(out)["generation"]), (0, "", 1))
        self.assertTrue(os.path.isfile(self.other_path()))
        self.assertFalse(os.path.lexists(self.weave_path()))

    def test_without_a_kind_the_commands_act_on_the_first_weave_as_they_did(self):
        self.assertEqual(self.kb("theme-links", "build")[0], 0)
        self.assertTrue(os.path.isfile(self.weave_path()))
        self.assertFalse(os.path.lexists(self.other_path()))
        self.assertEqual(self.kb("theme-links", "status")[0], 0)
        self.assertEqual(self.kb("theme-links", "build", "--kind", "same-mechanism")[0], 0)

    def test_status_repair_and_show_take_the_kind(self):
        self.kb("theme-links", "build", "--kind", "same-problem")
        code, out, err = self.kb("theme-links", "status", "--kind", "same-problem")
        self.assertEqual((code, json.loads(out)["themes_in_weave"]), (0, 6))
        key = self.keyed()["A0"]
        code, out, err = self.kb("theme-links", "show", key[0], key[2], "--kind", "same-problem")
        self.assertEqual((code, json.loads(out)["weave"]["kind"]), (0, "same-problem"))
        self.add_books({"F": [(20, 30, 40)]})
        code, out, err = self.kb("theme-links", "repair", "--kind", "same-problem")
        self.assertEqual((code, json.loads(out)["generation"]), (0, 2))

    def test_a_kind_that_is_not_on_the_list_is_refused_by_the_parser(self):
        for bad in ("same-thing", "", "same-problem ", "../same-problem"):
            with self.subTest(kind=bad):
                self.assertEqual(self.kb("theme-links", "build", "--kind", bad)[0], 2)
        self.assertFalse(os.path.lexists(self.other_path()))


# --- the weave of "fit together" (plan 2026-12-02-link-what-one-theme-provides-to-what-another-needs, Increment A)

@needs_numpy
class SymmetricSelectionGoldenTest(unittest.TestCase):
    """The selections of the two symmetric kinds, over fixed random themes, as the code gave them before the directional selection was added (commit 2604a5e). They must not
    change: the directional kind has its own functions and shares only the order-free helpers."""

    GOLDEN = "c54cd432b1f01f1fe19e8139b8c55e363b3bf8c9a4011cf6b9a4c23301b9b251"

    def test_the_symmetric_selections_are_as_they_were(self):
        def as_before(result):
            # the selection names the themes kept with no third vector (plan 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem): none here,
            # and the rest of the result is as it was
            self.assertEqual(result.pop("without_extra"), [])
            return result
        out = []
        for seed in range(3):
            keys, books, S, M = random_themes(seed, n=40)
            X = method_vectors(seed, 40)
            out.append(repr(as_before(weave.select(keys, books, S, M))))
            out.append(repr(as_before(weave.select_same_problem(keys, books, S, M, X))))
            out.append(repr(as_before(weave.select(keys, books, S, M, block=7, use_floor=False))))
        self.assertEqual(hashlib.sha256("\n".join(out).encode()).hexdigest(), self.GOLDEN)


def reference_fit(keys, books, summaries, provides, needs, slots=3, top=300):
    """The rule of the plan for "fit together", in plain Python and in the plainest order. A link runs from a provider A to a needer B of another book; its closeness is
    provides(A).needs(B). The bands are the quarters of the summary closeness over the unordered pairs of themes of different books; the floor is the median of the closeness
    over the ordered pairs. Each theme puts forward, as provider, its `top` closest needers in each band and, as needer, its `top` closest providers in each band (those above
    the floor). The links are taken strongest first, a tie to the provider's key and then the needer's; a theme keeps at most `slots` outgoing and `slots` incoming links in a
    band, and links out to at most one theme of one book in a band and in from at most one theme of one book in a band.
    By halves (plan 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has): a provides or needs of `None` is a half the theme does not have; a theme with
    no summary or neither half is not in the weave, a theme with no needs only provides, one with no provides only needs, and the ordered pairs are those of a provider and
    a needer."""
    order = [i for i in sorted(range(len(keys)), key=lambda i: keys[i])
             if summaries[i] is not None and (provides[i] is not None or needs[i] is not None)]
    keys = [keys[i] for i in order]
    books = [books[i] for i in order]
    S = [unit(summaries[i]) for i in order]
    P = [unit(provides[i]) if provides[i] is not None else None for i in order]
    N = [unit(needs[i]) if needs[i] is not None else None for i in order]
    n = len(keys)
    unordered = [(a, b) for a, b in itertools.combinations(range(n), 2) if books[a] != books[b]]
    ordered = [(a, b) for a in range(n) for b in range(n) if a != b and books[a] != books[b] and P[a] is not None and N[b] is not None]
    if not ordered:
        return None, None, []
    cs = {}
    for a, b in unordered:
        cs[(a, b)] = cs[(b, a)] = closeness(S[a], S[b])
    cf = {(a, b): closeness(P[a], N[b]) for a, b in ordered}
    edges = [quantile_of([cs[p] for p in unordered], q) for q in (0.25, 0.5, 0.75)]
    median = quantile_of(list(cf.values()), 0.5)

    def band(w):
        return sum(1 for e in edges if w >= e)

    cand = set()
    for t in range(n):
        for b in range(4):
            outs = sorted((p for p in ordered if p[0] == t and cf[p] > median and band(cs[p]) == b), key=lambda p: (-cf[p], p[1]))
            ins = sorted((p for p in ordered if p[1] == t and cf[p] > median and band(cs[p]) == b), key=lambda p: (-cf[p], p[0]))
            cand.update(outs[:top])
            cand.update(ins[:top])
    out_count, in_count, taken, links = {}, {}, set(), []
    for p in sorted(cand, key=lambda p: (-cf[p], p)):
        a, c = p
        b = band(cs[p])
        if out_count.get((a, b), 0) >= slots or in_count.get((c, b), 0) >= slots or ("out", a, b, books[c]) in taken or ("in", c, b, books[a]) in taken:
            continue
        out_count[(a, b)] = out_count.get((a, b), 0) + 1
        in_count[(c, b)] = in_count.get((c, b), 0) + 1
        taken.add(("out", a, b, books[c]))
        taken.add(("in", c, b, books[a]))
        links.append((keys[a], keys[c], cf[p], cs[p], b))
    return edges, median, links


def needs_vectors(seed, n, dim=3):
    """Vectors for the needs of `n` themes, drawn apart from those of `random_themes` and `method_vectors`."""
    rng = random.Random(seed + 104729)
    return [[rng.gauss(0, 1) for _ in range(dim)] for _ in range(n)]


@needs_numpy
class SelectFitTogetherTest(unittest.TestCase):
    def themes(self, seed, n=30, books=5):
        keys, book, S, P = random_themes(seed, n=n, books=books)
        return keys, book, S, P, needs_vectors(seed, n)

    def run_select(self, *args, **kw):
        """The earned links alone: the floor on incoming links is off (K = 0, Increment B tests it), and the given mark, always 0 here, is taken off each row."""
        got = weave.select_fit_together(*args, least=0, **kw)
        self.assertTrue(all(link[5] == 0 for link in got["links"]))
        return dict(got, links=[link[:5] for link in got["links"]])

    def test_the_links_are_those_of_the_plain_rule(self):
        for seed in range(5):
            for top in (300, 2):
                with self.subTest(seed=seed, top=top):
                    keys, books, S, P, N = self.themes(seed)
                    got = self.run_select(keys, books, S, P, N, top=top)
                    edges, median, links = reference_fit(keys, books, S, P, N, top=top)
                    self.assertGreater(len(links), 0)
                    self.assertEqual((got["edges"], got["median"]), (edges, median))
                    self.assertEqual(got["links"], sorted(links, key=lambda link: (-link[2], link[0], link[1])))

    def test_the_same_links_whatever_the_order_of_the_themes_or_the_size_of_a_block(self):
        keys, books, S, P, N = self.themes(3, n=40)
        first = self.run_select(keys, books, S, P, N)
        order = list(range(len(keys)))
        random.Random(9).shuffle(order)
        for block in (1, 5, 256):
            with self.subTest(block=block):
                got = self.run_select([keys[i] for i in order], [books[i] for i in order], [S[i] for i in order], [P[i] for i in order], [N[i] for i in order],
                                      block=block)
                self.assertEqual(got["links"], first["links"])

    def test_the_closeness_runs_from_the_provides_of_the_first_to_the_needs_of_the_second(self):
        # two themes of different books: A provides what B needs (closeness 1), B provides nothing A needs (closeness -1); and a third pair to make a median below
        keys = [("a", "v1", "t"), ("b", "v1", "t"), ("c", "v1", "t")]
        books = ["a", "b", "c"]
        S = [[1, 0], [1, 0], [1, 0]]
        P = [[1, 0], [0, 1], [0, -1]]
        N = [[-1, 0], [1, 0], [-1, 0]]
        got = self.run_select(keys, books, S, P, N)
        pairs = {(a, b): c for a, b, c, w, band in got["links"]}
        self.assertIn((keys[0], keys[1]), pairs)
        self.assertEqual(pairs[(keys[0], keys[1])], SCALE)
        self.assertNotIn((keys[1], keys[0]), pairs)

    def test_a_pair_may_be_linked_both_ways_each_in_its_own_slots(self):
        keys = [("a", "v1", "t"), ("b", "v1", "t"), ("c", "v1", "t")]
        books = ["a", "b", "c"]
        S = [[1, 0], [1, 0], [1, 0]]
        P = [[1, 0], [1, 0], [0, 1]]
        N = [[1, 0], [1, 0], [0, -1]]
        got = self.run_select(keys, books, S, P, N)
        pairs = {(a, b) for a, b, *_ in got["links"]}
        self.assertIn((keys[0], keys[1]), pairs)
        self.assertIn((keys[1], keys[0]), pairs)

    def test_the_median_is_over_the_ordered_pairs_and_a_pair_at_it_is_not_linked(self):
        keys, books, S, P, N = self.themes(4, n=12, books=4)
        got = self.run_select(keys, books, S, P, N)
        by = {k: i for i, k in enumerate(keys)}
        values = [closeness(unit(P[i]), unit(N[j])) for i in range(len(keys)) for j in range(len(keys)) if books[i] != books[j]]
        self.assertEqual(got["median"], quantile_of(values, 0.5))
        self.assertEqual(got["pairs"], len(values))
        for a, b, c, *_ in got["links"]:
            self.assertGreater(c, got["median"])
            self.assertEqual(c, closeness(unit(P[by[a]]), unit(N[by[b]])))

    def test_the_bands_are_the_quarters_of_the_summary_closeness_over_unordered_pairs(self):
        keys, books, S, P, N = self.themes(5, n=14, books=4)
        got = self.run_select(keys, books, S, P, N)
        values = [closeness(unit(S[i]), unit(S[j])) for i, j in itertools.combinations(range(len(keys)), 2) if books[i] != books[j]]
        self.assertEqual(got["edges"], [quantile_of(values, q) for q in (0.25, 0.5, 0.75)])

    def test_slots_and_one_book_in_a_band_hold_in_each_direction(self):
        for seed in range(4):
            keys, books, S, P, N = self.themes(seed, n=60, books=6)
            got = self.run_select(keys, books, S, P, N, slots=2)
            outs, ins, out_books, in_books = {}, {}, set(), set()
            book_of = dict(zip(keys, books))
            for a, b, c, w, band in got["links"]:
                self.assertNotEqual(book_of[a], book_of[b])
                outs[(a, band)] = outs.get((a, band), 0) + 1
                ins[(b, band)] = ins.get((b, band), 0) + 1
                self.assertNotIn((a, band, book_of[b]), out_books)
                self.assertNotIn((b, band, book_of[a]), in_books)
                out_books.add((a, band, book_of[b]))
                in_books.add((b, band, book_of[a]))
            self.assertLessEqual(max(outs.values()), 2)
            self.assertLessEqual(max(ins.values()), 2)
            # one pool would let a theme hold more than `slots` links in a band in all; with two it may hold up to twice
            both = {}
            for (t, band), v in list(outs.items()) + list(ins.items()):
                both[(t, band)] = both.get((t, band), 0) + v
            self.assertGreater(max(both.values()), 2)

    def test_a_pair_exactly_on_an_edge_is_in_the_band_above(self):
        # every summary is the same, so every pair's wording closeness is on all three edges, and every link is in the nearest band
        keys = [("a", "v1", "t"), ("b", "v1", "t"), ("c", "v1", "t")]
        got = self.run_select(keys, ["a", "b", "c"], [[1, 0], [1, 0], [1, 0]], [[1, 0], [1, 0], [0, 1]], [[1, 0], [1, 0], [0, -1]])
        self.assertEqual(got["edges"], [float(SCALE)] * 3)
        self.assertTrue(got["links"])
        self.assertEqual({band for *_, band in got["links"]}, {3})

    def test_a_theme_with_no_summary_or_neither_half_is_left_out_and_one_with_a_half_is_not(self):
        # this replaced, on purpose, the test that any missing vector left a theme out (plan 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has)
        keys, books, S, P, N = self.themes(6, n=10)
        S[1] = None                                       # no summary: out
        P[2], N[2] = [0, 0, 0], None                      # a provides with no length and no needs: neither half, out
        P[3] = None                                       # no provides: a needer
        N[4] = [float("nan"), 0, 1]                       # a needs that is not finite: a provider
        got = self.run_select(keys, books, S, P, N)
        self.assertEqual(sorted(got["left_out"]), sorted([keys[1], keys[2]]))
        self.assertEqual((got["halves"][keys[3]], got["halves"][keys[4]], got["halves"][keys[0]]), ((False, True), (True, False), (True, True)))
        self.assertNotIn(keys[1], got["halves"])
        for a, b, *_ in got["links"]:
            self.assertNotIn(a, got["left_out"])
            self.assertNotIn(b, got["left_out"])

    def halved(self, seed, n=30, books=5):
        """Random themes of which about one in five has no needs and one in seven no provides."""
        keys, book, S, P, N = self.themes(seed, n=n, books=books)
        rng = random.Random(seed + 7)
        for i in range(n):
            r = rng.random()
            if r < 0.2:
                N[i] = None
            elif r < 0.35:
                P[i] = None
        return keys, book, S, P, N

    def test_by_halves_the_links_are_those_of_the_plain_rule(self):
        for seed in range(5):
            for top in (300, 2):
                with self.subTest(seed=seed, top=top):
                    keys, books, S, P, N = self.halved(seed)
                    got = self.run_select(keys, books, S, P, N, top=top)
                    edges, median, links = reference_fit(keys, books, S, P, N, top=top)
                    self.assertGreater(len(links), 0)
                    self.assertEqual((got["edges"], got["median"]), (edges, median))
                    self.assertEqual(got["links"], sorted(links, key=lambda link: (-link[2], link[0], link[1])))
                    self.assertEqual(got["left_out"], [])

    def test_a_theme_with_one_half_is_linked_on_its_own_side_and_never_on_the_other(self):
        provider_out = needer_in = 0
        for seed in range(5):
            keys, books, S, P, N = self.halved(seed, n=40)
            got = weave.select_fit_together(keys, books, S, P, N, least=4)
            at = dict(zip(keys, range(len(keys))))
            for a, b, *_ in got["links"]:
                self.assertIsNotNone(P[at[a]], f"{a} has no provides and is the provider of a link")
                self.assertIsNotNone(N[at[b]], f"{b} has no needs and is the needer of a link")
                provider_out += N[at[a]] is None
                needer_in += P[at[b]] is None
            self.assertEqual(got["halves"], {k: (P[at[k]] is not None, N[at[k]] is not None) for k in keys})
        self.assertGreater(provider_out, 0, "no theme with only provides was linked out")
        self.assertGreater(needer_in, 0, "no theme with only needs was linked in")

    def test_the_median_and_the_pairs_are_over_the_pairs_of_a_provider_and_a_needer(self):
        keys, books, S, P, N = self.halved(4, n=16)
        got = self.run_select(keys, books, S, P, N)
        values = [closeness(unit(P[i]), unit(N[j])) for i in range(len(keys)) for j in range(len(keys))
                  if books[i] != books[j] and P[i] is not None and N[j] is not None]
        everything = sum(1 for i in range(len(keys)) for j in range(len(keys)) if books[i] != books[j])
        self.assertLess(len(values), everything)
        self.assertEqual(got["median"], quantile_of(values, 0.5))
        self.assertEqual(got["pairs"], len(values))

    def test_with_no_needer_there_is_no_pair_and_no_link(self):
        keys, books, S, P, N = self.themes(8, n=6, books=3)
        got = self.run_select(keys, books, S, P, [None] * 6)
        self.assertEqual((got["links"], got["pairs"], got["median"], got["left_out"]), ([], 0, None, []))
        self.assertEqual(set(got["halves"].values()), {(True, False)})

    def test_no_two_books_no_links(self):
        got = self.run_select([("a", "v1", "t1"), ("a", "v1", "t2")], ["a", "a"], [[1, 0], [0, 1]], [[1, 0], [0, 1]], [[1, 0], [0, 1]])
        self.assertEqual((got["links"], got["pairs"], got["median"]), ([], 0, None))


@needs_numpy
class SymmetricFilesGoldenTest(ProblemCase):
    """The files of the two symmetric kinds, built and then repaired after a book is added, as the code made them before Increment C changed the build, the reading of a file
    and the repair (recorded at the worktree of A and B, which did not touch them). The keys are named by the themes' titles; the time, the version of numpy and what the
    vectors file was built from are left out."""

    SPEC = problem_grid(5, 4)
    GOLDEN = "a2b523a372ac72819f18bcfc0be435ee1f8bd5e1927aafa446a276abdef965b1"

    def snapshot(self, kind):
        made = weave.read(weave.path_of(self.index_root(), kind), kind=kind)
        names = {key: name for name, key in self.keyed().items()}
        links = [(names[a], names[b], *rest) for a, b, *rest in made["links"]]
        themes = [(names[t["key"]], t["theme_generation"], t["links"]) for t in made["themes"]]
        meta = {k: v for k, v in made["meta"].items() if k not in ("built", "numpy") and not k.startswith("vectors_")}
        return {"links": links, "themes": themes, "meta": meta}

    def test_the_files_of_the_symmetric_kinds_are_as_they_were(self):
        out = {}
        for kind in ("same-mechanism", "same-problem"):
            out[kind] = {"counts": weave.build(self.index_root(), self.mcfg, kind=kind), "built": self.snapshot(kind)}
        self.add_books({"F": [(20, 30, 40), (100, 110, 120)]})
        for kind in ("same-mechanism", "same-problem"):
            out[kind]["repair"] = weave.repair(self.index_root(), self.mcfg, OnlyReads(self.store), kind=kind)
            out[kind]["repaired"] = self.snapshot(kind)
        text = json.dumps(out, sort_keys=True, default=str)
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), self.GOLDEN, text[:400])


def reference_given(keys, books, summaries, provides, needs, earned, edges, slots=3, top=300, least=2, cap=3):
    """The floor on incoming links of the plan (choice 5, Increment B), in plain Python: after the earned links, each theme with fewer than `least` incoming links is given
    links from the providers closest to its needs, below the floor of strength included. A needer's candidates are its own `top` closest providers of other books in each
    band. A given link takes an incoming slot at the needer; it ignores the provider's outgoing slots, but a provider carries at most `cap` given links; one book per band
    holds at both ends (the provider's outgoing books count its earned and given links). The needers take providers strongest first by their best available candidate, a tie
    to the needer's key; a provider is chosen strongest first, a tie to its key. A needer that runs out of available providers while under `least` is counted. Returns the
    given links as `(provider, needer, closeness, wording, band)` and the count of needers left without a provider. By halves: only a theme with needs is given links, and only
    from a theme with provides (a `None` half is one the theme does not have)."""
    order = [i for i in sorted(range(len(keys)), key=lambda i: keys[i])
             if summaries[i] is not None and (provides[i] is not None or needs[i] is not None)]
    keys = [keys[i] for i in order]
    books = [books[i] for i in order]
    S = [unit(summaries[i]) for i in order]
    P = [unit(provides[i]) if provides[i] is not None else None for i in order]
    N = [unit(needs[i]) if needs[i] is not None else None for i in order]
    at = {k: i for i, k in enumerate(keys)}
    n = len(keys)

    def band(w):
        return sum(1 for e in edges if w >= e)

    have, in_slot, in_books, out_books = {}, {}, set(), set()
    for a, b, c, w, bd in earned:
        a, b = at[a], at[b]
        have[b] = have.get(b, 0) + 1
        in_slot[(b, bd)] = in_slot.get((b, bd), 0) + 1
        in_books.add((b, bd, books[a]))
        out_books.add((a, bd, books[b]))
    cand = {}
    for j in range(n):
        if have.get(j, 0) >= least or N[j] is None:
            continue
        mine = set()
        for bd in range(4):
            ps = sorted((p for p in range(n) if books[p] != books[j] and P[p] is not None and band(closeness(S[p], S[j])) == bd),
                        key=lambda p: (-closeness(P[p], N[j]), p))
            mine.update(ps[:top])
        cand[j] = sorted(mine, key=lambda p: (-closeness(P[p], N[j]), p))
    given_on, given, starved = {}, [], 0
    active = set(cand)

    def available(j):
        for p in cand[j]:
            bd = band(closeness(S[p], S[j]))
            if given_on.get(p, 0) < cap and in_slot.get((j, bd), 0) < slots and (j, bd, books[p]) not in in_books and (p, bd, books[j]) not in out_books:
                return p, bd
        return None

    while active:
        best = None
        for j in sorted(active):
            got = available(j)
            if got is None:
                starved += 1
                active.discard(j)
                continue
            c = closeness(P[got[0]], N[j])
            if best is None or c > best[0]:
                best = (c, j, got)
        if best is None:
            break
        c, j, (p, bd) = best
        w = closeness(S[p], S[j])
        given.append((keys[p], keys[j], c, w, bd))
        given_on[p] = given_on.get(p, 0) + 1
        in_slot[(j, bd)] = in_slot.get((j, bd), 0) + 1
        in_books.add((j, bd, books[p]))
        out_books.add((p, bd, books[j]))
        have[j] = have.get(j, 0) + 1
        if have[j] >= least:
            active.discard(j)
    return given, starved


@needs_numpy
class FitTogetherFloorOnIncomingTest(unittest.TestCase):
    """Increment B: the floor on incoming links (K = 2, a cap of 3 given links per provider, given links below the floor of strength allowed: the owner's answer to 5a)."""

    def three(self):
        # A and B provide what each other needs (closeness 1); C needs what nobody provides (closeness -1 from A and B) and provides what is half needed (0): the median
        # of the six ordered values (1, 1, -1, -1, 0, 0) is 0, so A->B and B->A are earned and nothing reaches C above the floor.
        keys = [("a", "v1", "t"), ("b", "v1", "t"), ("c", "v1", "t")]
        return keys, ["a", "b", "c"], [[1, 0], [1, 0], [1, 0]], [[1, 0], [1, 0], [0, 1]], [[1, 0], [1, 0], [-1, 0]]

    def by_pair(self, got):
        return {(a, b): (c, given) for a, b, c, w, band, given in got["links"]}

    def test_a_theme_under_K_is_given_links_below_the_floor_of_strength_and_they_are_marked(self):
        keys, books, S, P, N = self.three()
        got = weave.select_fit_together(keys, books, S, P, N)
        pairs = self.by_pair(got)
        A, B, C = keys
        self.assertEqual(pairs[(A, B)], (SCALE, 0))
        self.assertEqual(pairs[(B, A)], (SCALE, 0))
        self.assertEqual(pairs[(A, C)], (-SCALE, 1))
        self.assertEqual(pairs[(B, C)], (-SCALE, 1))
        # A and B had one earned incoming link each and are given one more; nobody gets more than K
        self.assertEqual(pairs[(C, A)], (0, 1))
        self.assertEqual(pairs[(C, B)], (0, 1))
        incoming = {}
        for a, b, *_ in got["links"]:
            incoming[b] = incoming.get(b, 0) + 1
        self.assertEqual(incoming, {A: 2, B: 2, C: 2})
        self.assertEqual((got["given"], got["no_provider"], got["least"], got["given_cap"]), (4, 0, 2, 3))

    def test_a_theme_with_K_incoming_links_is_given_none(self):
        keys, books, S, P, N = self.three()
        got = weave.select_fit_together(keys, books, S, P, N, least=1)
        given = [(a, b) for a, b, c, w, band, g in got["links"] if g]
        self.assertEqual(given, [(keys[0], keys[2])])   # only C was under 1; A and B each had one earned link

    def test_a_given_link_takes_an_incoming_slot_and_a_full_band_takes_none(self):
        keys, books, S, P, N = self.three()
        got = weave.select_fit_together(keys, books, S, P, N, slots=1)
        incoming = {}
        for a, b, c, w, band, g in got["links"]:
            incoming[b] = incoming.get(b, 0) + 1
        self.assertEqual(incoming, {keys[0]: 1, keys[1]: 1, keys[2]: 1})   # one band, one slot: A and B are full; C takes one given link and is then full
        self.assertEqual(got["no_provider"], 3)

    def test_a_provider_at_its_cap_is_passed_over(self):
        keys, books, S, P, N = self.three()
        got = weave.select_fit_together(keys, books, S, P, N, given_cap=1)
        on = {}
        for a, b, c, w, band, g in got["links"]:
            if g:
                on[a] = on.get(a, 0) + 1
        self.assertLessEqual(max(on.values()), 1)
        self.assertEqual(got["no_provider"], 1)

    def test_the_given_links_are_those_of_the_plain_rule(self):
        for seed in range(6):
            # random themes earn most themes several incoming links, so K is set high enough here that the floor has work to do
            for least, cap, slots, top in ((6, 3, 3, 300), (7, 1, 3, 300), (4, 2, 1, 300), (6, 3, 3, 2)):
                with self.subTest(seed=seed, least=least, cap=cap, slots=slots, top=top):
                    keys, books = random_themes(seed, n=24, books=6)[:2]
                    S = random_themes(seed, n=24, books=6)[2]
                    P, N = method_vectors(seed, 24), needs_vectors(seed, 24)
                    got = weave.select_fit_together(keys, books, S, P, N, slots=slots, top=top, least=least, given_cap=cap)
                    earned = [link[:5] for link in got["links"] if not link[5]]
                    self.assertEqual(sorted(earned), sorted(reference_fit(keys, books, S, P, N, slots=slots, top=top)[2]))
                    given, starved = reference_given(keys, books, S, P, N, earned, got["edges"], slots=slots, top=top, least=least, cap=cap)
                    self.assertGreater(len(given), 0)
                    self.assertEqual(sorted(link[:5] for link in got["links"] if link[5]), sorted(given))
                    self.assertEqual((got["given"], got["no_provider"]), (len(given), starved))
                    self.assertEqual(got["links"], sorted(got["links"], key=lambda link: (-link[2], link[0], link[1])))

    def test_by_halves_only_a_needer_is_given_links_and_only_from_a_provider(self):
        for seed in range(6):
            for least, cap in ((6, 3), (7, 1)):
                with self.subTest(seed=seed, least=least, cap=cap):
                    keys, books, S, P, N = SelectFitTogetherTest.halved(SelectFitTogetherTest(), seed, n=24, books=6)
                    got = weave.select_fit_together(keys, books, S, P, N, least=least, given_cap=cap)
                    earned = [link[:5] for link in got["links"] if not link[5]]
                    self.assertEqual(sorted(earned), sorted(reference_fit(keys, books, S, P, N)[2]))
                    given, starved = reference_given(keys, books, S, P, N, earned, got["edges"], least=least, cap=cap)
                    self.assertGreater(len(given), 0)
                    self.assertEqual(sorted(link[:5] for link in got["links"] if link[5]), sorted(given))
                    self.assertEqual((got["given"], got["no_provider"]), (len(given), starved))
                    at = dict(zip(keys, range(len(keys))))
                    for a, b, c, w, band, g in got["links"]:
                        if g:
                            self.assertIsNotNone(N[at[b]])
                            self.assertIsNotNone(P[at[a]])

    def test_a_theme_that_only_provides_is_never_under_the_floor_and_never_counted_as_without_a_provider(self):
        # three themes of three books: A only provides, B and C only need; nothing reaches B or C above the floor, and A is never a needer
        keys = [("a", "v1", "t"), ("b", "v1", "t"), ("c", "v1", "t")]
        got = weave.select_fit_together(keys, ["a", "b", "c"], [[1, 0], [1, 0], [1, 0]], [[1, 0], None, None], [None, [1, 0], [0, 1]], least=2)
        self.assertEqual(got["halves"], {keys[0]: (True, False), keys[1]: (False, True), keys[2]: (False, True)})
        self.assertEqual(got["pairs"], 2)
        self.assertTrue(all(b != keys[0] for a, b, *_ in got["links"]))
        self.assertTrue(all(a == keys[0] for a, b, *_ in got["links"]))
        self.assertEqual(got["no_provider"], 2)          # B and C end under K, each with its one provider taken; A is not counted

    def test_the_rules_hold_at_both_ends_and_the_same_book_is_never_linked(self):
        for seed in range(4):
            keys, books, S, P = random_themes(seed, n=50, books=5)
            N = needs_vectors(seed, 50)
            got = weave.select_fit_together(keys, books, S, P, N, least=8)
            self.assertGreater(got["given"], 0)
            book_of = dict(zip(keys, books))
            ins, given_on, in_books, out_books = {}, {}, set(), set()
            for a, b, c, w, band, g in got["links"]:
                self.assertNotEqual(book_of[a], book_of[b])
                self.assertIn(g, (0, 1))
                if not g:
                    self.assertGreater(c, got["median"])
                else:
                    given_on[a] = given_on.get(a, 0) + 1
                ins[(b, band)] = ins.get((b, band), 0) + 1
                self.assertNotIn((b, band, book_of[a]), in_books)
                self.assertNotIn((a, band, book_of[b]), out_books)
                in_books.add((b, band, book_of[a]))
                out_books.add((a, band, book_of[b]))
            self.assertLessEqual(max(ins.values()), 3)
            self.assertLessEqual(max(given_on.values()), 3)

    def test_the_same_links_whatever_the_order_of_the_themes_or_the_size_of_a_block(self):
        keys, books, S, P = random_themes(8, n=40, books=6)
        N = needs_vectors(8, 40)
        first = weave.select_fit_together(keys, books, S, P, N, least=8)
        self.assertGreater(first["given"], 0)
        order = list(range(len(keys)))
        random.Random(3).shuffle(order)
        for block in (1, 7, 256):
            with self.subTest(block=block):
                got = weave.select_fit_together([keys[i] for i in order], [books[i] for i in order], [S[i] for i in order], [P[i] for i in order],
                                                [N[i] for i in order], block=block, least=8)
                self.assertEqual(got["links"], first["links"])

    def test_themes_with_no_possible_provider_are_all_counted(self):
        one_book = weave.select_fit_together([("a", "v1", "t1"), ("a", "v1", "t2")], ["a", "a"], [[1, 0], [0, 1]], [[1, 0], [0, 1]], [[1, 0], [0, 1]])
        alone = weave.select_fit_together([("a", "v1", "t1")], ["a"], [[1, 0]], [[1, 0]], [[1, 0]])
        none = weave.select_fit_together([], [], [], [], [])
        self.assertEqual((one_book["no_provider"], alone["no_provider"], none["no_provider"]), (2, 1, 0))
        self.assertEqual(weave.select_fit_together([("a", "v1", "t1")], ["a"], [[1, 0]], [[1, 0]], [[1, 0]], least=0)["no_provider"], 0)

    def test_K_of_zero_gives_no_links(self):
        keys, books, S, P, N = self.three()
        got = weave.select_fit_together(keys, books, S, P, N, least=0)
        self.assertEqual([link for link in got["links"] if link[5]], [])
        self.assertEqual(got["given"], 0)


# --- Increment C: the file, the commands and the repair of the weave of "fit together"

FIT = "fit-together"


def fit_grid(books, per_book, seed=13):
    """A spec of `books` books of `per_book` themes each, at (summary, provides, needs) angles from a fixed random sequence."""
    rng = random.Random(seed)
    return {chr(65 + b): [(rng.uniform(0, 180), rng.uniform(0, 180), rng.uniform(0, 180)) for _ in range(per_book)] for b in range(books)}


def fit_invariants(test, links, books_of, meta):
    """The rules a file of "fit together" keeps, checked from its links alone: a link joins themes of different books, once in its direction; an earned link is above the
    median; at most `slots` incoming links (earned and given) and `slots` outgoing earned links in a band; one book per band in each direction; at most `given_cap` given
    links on a provider; at most 27 links on a theme in all."""
    slots, cap = meta["slots"], meta["given_cap"]
    ins, outs, given_on, books_in, books_out, total, seen = {}, {}, {}, set(), set(), {}, set()
    for a, b, c, w, band, given in links:
        test.assertNotEqual(books_of[a], books_of[b])
        test.assertNotIn((a, b), seen)
        seen.add((a, b))
        test.assertIn(given, (0, 1))
        if not given:
            test.assertGreater(c, meta["median"])
            outs[(a, band)] = outs.get((a, band), 0) + 1
        else:
            given_on[a] = given_on.get(a, 0) + 1
        ins[(b, band)] = ins.get((b, band), 0) + 1
        test.assertNotIn((a, band, books_of[b]), books_out)
        test.assertNotIn((b, band, books_of[a]), books_in)
        books_out.add((a, band, books_of[b]))
        books_in.add((b, band, books_of[a]))
        for x in (a, b):
            total[x] = total.get(x, 0) + 1
    test.assertLessEqual(max(ins.values(), default=0), slots)
    test.assertLessEqual(max(outs.values(), default=0), slots)
    test.assertLessEqual(max(given_on.values(), default=0), cap)
    test.assertLessEqual(max(total.values(), default=0), weave.BANDS * slots * 2 + cap)


def no_needer_left_with_an_available_provider(test, keys, books, S, P, N, links, meta):
    """Every theme under K has no available provider left among its own `top` closest providers of other books in each band, below the floor included: the floor on incoming
    links was run over every theme under K (the case of a provider freed elsewhere included)."""
    at = {k: i for i, k in enumerate(keys)}
    Su, Pu, Nu = [unit(v) for v in S], [unit(v) if v is not None else None for v in P], [unit(v) if v is not None else None for v in N]
    edges = meta["edges"]
    band_of = lambda w: sum(1 for e in edges if w >= e)
    have, in_slot, books_in, books_out, given_on = {}, {}, set(), set(), {}
    for a, b, c, w, band, given in links:
        have[b] = have.get(b, 0) + 1
        in_slot[(b, band)] = in_slot.get((b, band), 0) + 1
        books_in.add((b, band, a[0]))
        books_out.add((a, band, b[0]))
        if given:
            given_on[a] = given_on.get(a, 0) + 1
    for j in keys:
        if have.get(j, 0) >= meta["least"] or Nu[at[j]] is None:          # by halves: only a needer is under K, and only a provider gives
            continue
        for bd in range(weave.BANDS):
            ps = sorted((p for p in keys if p[0] != j[0] and Pu[at[p]] is not None and band_of(closeness(Su[at[p]], Su[at[j]])) == bd),
                        key=lambda p: (-closeness(Pu[at[p]], Nu[at[j]]), p))[:meta["top"]]
            for p in ps:
                open_ = (given_on.get(p, 0) < meta["given_cap"] and in_slot.get((j, bd), 0) < meta["slots"]
                         and (j, bd, p[0]) not in books_in and (p, bd, j[0]) not in books_out)
                test.assertFalse(open_, f"{j} is under K and {p} could still give it a link in band {bd}")


def no_earned_pair_that_fits_is_left_out(test, keys, books, S, P, N, links, meta):
    """With `top` above the number of themes: every pair of themes of different books above the median that is not linked is kept out by a full slot (the provider's
    earned outgoing slots in the band, or the needer's incoming slots in the band) or by a link of one of its ends to the other's book in that band."""
    at = {k: i for i, k in enumerate(keys)}
    Su, Pu, Nu = [unit(v) for v in S], [unit(v) if v is not None else None for v in P], [unit(v) if v is not None else None for v in N]
    band_of = lambda w: sum(1 for e in meta["edges"] if w >= e)
    linked, outs, ins, books_in, books_out = set(), {}, {}, set(), set()
    for a, b, c, w, band, given in links:
        linked.add((a, b))
        if not given:
            outs[(a, band)] = outs.get((a, band), 0) + 1
        ins[(b, band)] = ins.get((b, band), 0) + 1
        books_in.add((b, band, a[0]))
        books_out.add((a, band, b[0]))
    for a, b, c, w, band, given in links:
        if given and c > meta["median"]:
            test.assertGreaterEqual(outs.get((a, band), 0), meta["slots"], f"the given link {a} -> {b} is above the median and its provider has a free earned slot")
    for p in keys:
        for n in keys:
            if (p[0] == n[0] or (p, n) in linked or Pu[at[p]] is None or Nu[at[n]] is None
                    or closeness(Pu[at[p]], Nu[at[n]]) <= meta["median"]):
                continue
            bd = band_of(closeness(Su[at[p]], Su[at[n]]))
            test.assertTrue(outs.get((p, bd), 0) >= meta["slots"] or ins.get((n, bd), 0) >= meta["slots"] or (n, bd, p[0]) in books_in or (p, bd, n[0]) in books_out,
                            f"{p} -> {n} is above the median, in band {bd}, and nothing keeps it out")


class FitCase(WeaveCase):
    """As `WeaveCase`, with a provides vector and a needs vector for each theme: SPEC names the (summary, provides, needs) degrees of each theme."""

    SPEC = fit_grid(4, 3)

    def vectorize(self):
        self.build()
        away, table = [0.0, 0.0, 1.0, 0.0], {}
        for r in self.themes_read():
            texts = themevectors.texts_of(r["theme"])
            for text in texts.values():
                table[text] = away
            name = r["theme"]["title"].split()[-1]
            summary, provides, needs = self.SPEC[name[0]][int(name[1:])]
            table[texts["summary"]], table[texts["provides"]], table[texts["needs"]] = deg4(summary), deg4(provides), deg4(needs)
        self.plan(table=table)
        self.build(again=True)

    def build_fit(self, **kw):
        return weave.build(self.index_root(), self.mcfg, kind=FIT, **kw)

    def fit_path(self):
        return weave.path_of(self.index_root(), FIT)

    def read_fit(self):
        return weave.read(self.fit_path(), kind=FIT)

    def inputs(self, names=None):
        keyed = self.keyed()
        spec = {f"{b}{i}": triple for b, themes in self.SPEC.items() for i, triple in enumerate(themes)}
        keys = sorted(keyed[n] for n in (names if names is not None else keyed))
        by_key = {k: n for n, k in keyed.items()}
        pick = lambda j: [as_stored(deg4(spec[by_key[k]][j])) for k in keys]
        return keys, [k[0] for k in keys], pick(0), pick(1), pick(2)

    def vectors_sql(self, *statements):
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            for statement in statements:
                conn.execute(statement)

    def status_fit(self, **kw):
        return weave.status(self.index_root(), self.mcfg, OnlyReads(self.store), kind=FIT, **kw)

    def repair_fit(self, **kw):
        return weave.repair(self.index_root(), self.mcfg, OnlyReads(self.store), kind=FIT, **kw)


@needs_numpy
class FitTogetherBuildTest(FitCase):
    def test_a_build_makes_the_file_of_the_kind_with_the_links_of_the_selection_and_their_direction_and_mark(self):
        counts = self.build_fit()
        want = weave.select_fit_together(*self.inputs())
        self.assertGreater(len(want["links"]), 0)
        self.assertGreater(want["given"], 0)
        got = self.read_fit()
        self.assertEqual(got["links"], want["links"])
        self.assertTrue(all(len(link) == 6 for link in got["links"]))
        meta = got["meta"]
        self.assertEqual((meta["kind"], meta["generation"], meta["slots"], meta["top"], meta["bands"], meta["least"], meta["given_cap"]), (FIT, 1, 3, 300, 4, 2, 3))
        self.assertEqual((meta["edges"], meta["median"], meta["pairs"], meta["no_provider"]), (want["edges"], want["median"], want["pairs"], want["no_provider"]))
        self.assertEqual((counts["links"], counts["given"], counts["no_provider"], counts["generation"], counts["themes_in_vectors_file"], counts["themes_processed"]),
                         (len(want["links"]), want["given"], want["no_provider"], 1, 12, 12))
        self.assertNotIn("links_without_floor", counts)
        self.assertEqual(os.path.basename(self.fit_path()), "weave-fit-together.sqlite")
        self.assertFalse(os.path.lexists(self.weave_path()))
        fit_invariants(self, got["links"], {k: k[0] for k in self.keyed().values()}, meta)

    def test_the_themes_table_holds_the_hashes_of_the_summary_the_provides_and_the_needs_text_and_the_count_of_links_in_and_out(self):
        self.build_fit()
        rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}
        made = self.read_fit()
        degree = {}
        for a, b, *_ in made["links"]:
            for x in (a, b):
                degree[x] = degree.get(x, 0) + 1
        for t in made["themes"]:
            for field in ("summary", "provides", "needs"):
                self.assertEqual(t[f"{field}_sha256"], rows[t["key"]]["hashes"][field])
            self.assertNotIn("method_sha256", t)
            self.assertEqual(t["links"], degree.get(t["key"], 0))

    def test_a_link_is_read_back_in_the_direction_it_was_written_and_both_directions_may_be_there(self):
        self.build_fit()
        with closing_sqlite(self.fit_path()) as conn:
            stored = conn.execute("SELECT a_book, a_version, a_theme, b_book, b_version, b_theme FROM links").fetchall()
        got = {(a, b) for a, b, *_ in self.read_fit()["links"]}
        self.assertEqual(got, {(tuple(r[0:3]), tuple(r[3:6])) for r in stored})
        self.assertTrue(any(a > b for a, b in got), "some link runs from a greater key to a lesser one")

    def test_the_symmetric_kinds_refuse_the_file_of_fit_together_and_it_refuses_theirs(self):
        self.build_fit()
        self.build_weave()
        with self.assertRaises(KbError):
            weave.read(self.fit_path())
        with self.assertRaises(KbError) as cm:
            weave.read(self.weave_path(), kind=FIT)
        self.assertIn("--kind fit-together", str(cm.exception))

    def test_a_file_that_names_another_K_or_cap_is_refused(self):
        for key, value in (("least", "5"), ("given_cap", "999")):
            with self.subTest(key=key):
                self.build_fit()
                with closing_sqlite(self.fit_path()) as conn:
                    conn.execute("UPDATE meta SET value = ? WHERE key = ?", (value, key))
                with self.assertRaises(KbError):
                    self.read_fit()

    def test_a_link_stored_against_the_rule_is_refused_not_flipped(self):
        self.build_fit()
        made = self.read_fit()
        a, b, c, w, band, given = next(link for link in made["links"] if not link[5] and not any(x[0] == link[1] and x[1] == link[0] for x in made["links"]))
        with closing_sqlite(self.fit_path()) as conn:     # the earned link turned round: its closeness is not that of the other direction, and the reading refuses or keeps it as written
            conn.execute("UPDATE links SET a_book=?, a_version=?, a_theme=?, b_book=?, b_version=?, b_theme=? WHERE a_book=? AND a_version=? AND a_theme=? AND b_book=? "
                         "AND b_version=? AND b_theme=?", (*b, *a, *a, *b))
        try:
            got = weave.read(self.fit_path(), kind=FIT)
        except KbError:
            return
        self.assertIn((b, a), {(x, y) for x, y, *_ in got["links"]})
        self.assertNotIn((a, b), {(x, y) for x, y, *_ in got["links"]})


@needs_numpy
class FitTogetherCheckRowsTest(unittest.TestCase):
    """`check_rows` of the new kind, on rows made by hand: what it refuses."""

    A, B, C, D = (("a", "v1", "t1"), ("b", "v1", "t1"), ("c", "v1", "t1"), ("c", "v1", "t2"))

    def meta(self, **kw):
        return {"median": 0, "edges": [-500000000, 0, 500000000], "slots": 3, "bands": 4, "least": 2, "given_cap": 3, **kw}

    def check(self, links, meta=None):
        degree = {}
        for a, b, *_ in links:
            for x in (a, b):
                degree[x] = degree.get(x, 0) + 1
        themes = [{"key": k, "links": degree.get(k, 0)} for k in (self.A, self.B, self.C, self.D)]
        weave.check_rows(meta or self.meta(), themes, links, kind=FIT)

    def test_a_good_set_is_accepted_with_both_directions_and_a_given_link_below_the_floor(self):
        self.check([(self.B, self.A, 900000000, 900000000, 3, 0), (self.A, self.B, 800000000, 900000000, 3, 0), (self.C, self.A, -100000000, 900000000, 3, 1)])

    def test_what_is_refused(self):
        A, B, C, D = self.A, self.B, self.C, self.D
        bad = {
            "a mark that is not 0 or 1": [(A, B, 900000000, 900000000, 3, 2)],
            "a mark that is not a whole number": [(A, B, 900000000, 900000000, 3, True)],
            "an earned link at the median": [(A, B, 0, 900000000, 3, 0)],
            "an earned link below the median": [(A, B, -5, 900000000, 3, 0)],
            "a link in the wrong band": [(A, B, 900000000, 900000000, 2, 0)],
            "a link within one book": [(C, D, 900000000, 900000000, 3, 0)],
            "a link of a theme to itself": [(A, A, 900000000, 900000000, 3, 0)],
            "a link twice": [(A, B, 900000000, 900000000, 3, 0), (A, B, 900000000, 900000000, 3, 0)],
            "two incoming links from one book in a band": [(C, A, 900000000, 900000000, 3, 0), (D, A, 800000000, 900000000, 3, 0)],
            "two outgoing links to one book in a band": [(A, C, 900000000, 900000000, 3, 0), (A, D, 800000000, 900000000, 3, 0)],
            "a theme whose count of links is not the count it has": "count",
        }
        for what, links in bad.items():
            with self.subTest(what=what), self.assertRaises(KbError):
                if links == "count":
                    weave.check_rows(self.meta(), [{"key": A, "links": 5}, {"key": B, "links": 1}], [(A, B, 900000000, 900000000, 3, 0)], kind=FIT)
                else:
                    self.check(links)
        with self.subTest(what="more incoming links in a band than the slots"), self.assertRaises(KbError):
            self.check([(B, A, 900000000, 900000000, 3, 0), (C, A, 800000000, 900000000, 3, 0)], self.meta(slots=1))
        with self.subTest(what="more outgoing earned links in a band than the slots"), self.assertRaises(KbError):
            self.check([(A, B, 900000000, 900000000, 3, 0), (A, C, 800000000, 900000000, 3, 0)], self.meta(slots=1))
        with self.subTest(what="a given link on a theme that has K earned incoming links"), self.assertRaises(KbError):
            self.check([(B, A, 900000000, 900000000, 3, 0), (C, A, 800000000, -200000000, 1, 0), (D, A, -100000000, 200000000, 2, 1)])
        with self.subTest(what="more given links on a theme than K"), self.assertRaises(KbError):
            self.check([(B, A, -900000000, 900000000, 3, 1), (C, A, -800000000, -200000000, 1, 1), (D, A, -100000000, 200000000, 2, 1)])
        with self.subTest(what="a given link when K is 0"), self.assertRaises(KbError):
            self.check([(B, A, -900000000, 900000000, 3, 1)], self.meta(least=0))
        with self.subTest(what="more given links on a provider than the cap"), self.assertRaises(KbError):
            self.check([(A, B, -900000000, 900000000, 3, 1), (A, C, -800000000, 900000000, 3, 1)], self.meta(given_cap=1))

    def test_given_links_do_not_take_the_providers_outgoing_slots(self):
        A, B, C = self.A, self.B, self.C
        self.check([(A, B, 900000000, 900000000, 3, 0), (A, C, -800000000, 900000000, 3, 1)], self.meta(slots=1))

    def test_a_theme_with_every_slot_and_the_cap_full_has_27_links_and_is_accepted(self):
        # 3 earned out and 3 in per band, and 3 given out: the most the other rules allow, so the cap of 27 in all is never the first rule a file breaks
        hub = ("h", "v1", "t1")
        others = iter([(f"o{i:02d}", "v1", "t1") for i in range(27)])
        wording = (-900000000, -200000000, 200000000, 900000000)
        links = []
        for band in range(4):
            links += [(hub, next(others), 900000000 - i, wording[band], band, 0) for i in range(3)]
            links += [(next(others), hub, 800000000 - i, wording[band], band, 0) for i in range(3)]
        links += [(hub, next(others), -900000000 + i, wording[i], i, 1) for i in range(3)]
        degree = {hub: len(links)}
        for a, b, *_ in links:
            degree[b if a == hub else a] = 1
        self.assertEqual(len(links), 27)
        weave.check_rows(self.meta(), [{"key": k, "links": v} for k, v in degree.items()], links, kind=FIT)


class FitHalvesCase(FitCase):
    """As `FitCase`, with themes that have one half (plan 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has): a `None` in SPEC is a part the model left
    empty ("none"), so the theme has no text for it. D3 has neither half."""

    SPEC = {"A": [(0, 10, None), (40, None, 30), (20, 50, 60)], "B": [(10, 30, 40), (80, None, 70), (5, 15, None)],
            "C": [(20, 5, 15), (60, 50, None), (30, None, 20)], "D": [(70, 20, 10), (50, 60, 30), (15, 25, 35), (35, None, None)]}

    def themes_of(self, name, n):
        rows = super().themes_of(name, n)
        for i, r in enumerate(rows):
            _, provides, needs = self.SPEC[name][i]
            if provides is None:
                r["provides"] = "none"
            if needs is None:
                r["needs"] = "none"
        return rows

    EXTRA_TEXTS = {}          # texts besides those of the themes, with their vectors (a question, for the walk)

    def vectorize(self):
        self.build()
        away, table = [0.0, 0.0, 1.0, 0.0], dict(self.EXTRA_TEXTS)
        for r in self.themes_read():
            texts = themevectors.texts_of(r["theme"])
            for text in texts.values():
                table[text] = away
            name = r["theme"]["title"].split()[-1]
            for field, degrees in zip(("summary", "provides", "needs"), self.SPEC[name[0]][int(name[1:])]):
                if degrees is not None:
                    table[texts[field]] = deg4(degrees)
        self.plan(table=table)
        self.build(again=True)

    def inputs(self, names=None):
        keyed = self.keyed()
        spec = {f"{b}{i}": triple for b, themes in self.SPEC.items() for i, triple in enumerate(themes)}
        keys = sorted(keyed[n] for n in (names if names is not None else keyed))
        by_key = {k: n for n, k in keyed.items()}
        pick = lambda j: [as_stored(deg4(spec[by_key[k]][j])) if spec[by_key[k]][j] is not None else None for k in keys]
        return keys, [k[0] for k in keys], pick(0), pick(1), pick(2)

    def halves_of(self, name):
        _, provides, needs = self.SPEC[name[0]][int(name[1:])]
        return provides is not None, needs is not None


@needs_numpy
class FitTogetherHalvesBuildTest(FitHalvesCase):
    def test_the_parts_the_model_left_empty_have_no_text(self):
        texts = {r["theme"]["title"].split()[-1]: themevectors.texts_of(r["theme"]) for r in self.themes_read()}
        self.assertNotIn("needs", texts["A0"])
        self.assertNotIn("provides", texts["A1"])
        self.assertFalse({"provides", "needs"} & set(texts["D3"]))
        self.assertTrue({"provides", "needs"} <= set(texts["A2"]))

    def test_a_build_links_a_theme_by_the_half_it_has_and_counts_the_themes_by_halves(self):
        counts = self.build_fit()
        want = weave.select_fit_together(*self.inputs())
        got = self.read_fit()
        self.assertEqual(got["links"], want["links"])
        names = {key: name for name, key in self.keyed().items()}
        provider_out = needer_in = 0
        for a, b, *_ in got["links"]:
            self.assertTrue(self.halves_of(names[a])[0], f"{names[a]} has no provides and is the provider of a link")
            self.assertTrue(self.halves_of(names[b])[1], f"{names[b]} has no needs and is the needer of a link")
            provider_out += not self.halves_of(names[a])[1]
            needer_in += not self.halves_of(names[b])[0]
        self.assertGreater(provider_out, 0)
        self.assertGreater(needer_in, 0)
        self.assertEqual(counts["halves"], {"both": 6, "provider_only": 3, "needer_only": 3})
        self.assertEqual((counts["themes_in_vectors_file"], counts["themes_processed"], counts["left_out"], counts["left_out_reasons"]),
                         (13, 12, 1, {"no_text": 1, "no_usable_vector": 0}))
        self.assertEqual(sum(counts["halves"].values()), counts["themes_processed"])
        # the ordered pairs of a provider and a needer of different books, counted from SPEC: 9 providers and 9 needers, 6 of them both, over four books
        spec = {f"{b}{i}": t for b, themes in self.SPEC.items() for i, t in enumerate(themes) if t[1] is not None or t[2] is not None}
        pairs = sum(1 for a, ta in spec.items() for b, tb in spec.items() if a[0] != b[0] and ta[1] is not None and tb[2] is not None)
        self.assertEqual(counts["pairs"], pairs)
        self.assertEqual(got["meta"]["pairs"], pairs)
        keys, books, S, P, N = self.inputs()
        earned = [link[:5] for link in got["links"] if not link[5]]
        given, starved = reference_given(keys, books, S, P, N, earned, got["meta"]["edges"])
        self.assertEqual(sorted(link[:5] for link in got["links"] if link[5]), sorted(given))
        self.assertEqual(got["meta"]["no_provider"], starved)
        fit_invariants(self, got["links"], {k: k[0] for k in self.keyed().values()}, got["meta"])

    def test_a_row_records_a_half_the_theme_was_not_linked_by_as_empty(self):
        self.build_fit()
        rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}
        names = {key: name for name, key in self.keyed().items()}
        made = self.read_fit()
        self.assertEqual(len(made["themes"]), 12)
        for t in made["themes"]:
            provides, needs = self.halves_of(names[t["key"]])
            self.assertEqual(t["provides_sha256"], rows[t["key"]]["hashes"]["provides"] if provides else "")
            self.assertEqual(t["needs_sha256"], rows[t["key"]]["hashes"]["needs"] if needs else "")
            self.assertEqual(t["summary_sha256"], rows[t["key"]]["hashes"]["summary"])

    def test_a_half_with_a_text_and_no_usable_vector_is_recorded_empty_and_a_theme_left_with_none_is_counted_so(self):
        keyed = self.keyed()
        drop = [(keyed["B0"], "needs"), (keyed["B2"], "provides")]       # B0 keeps its provides; B2 had only provides, so it has a text and no usable half
        self.vectors_sql(*[f"DELETE FROM vectors WHERE book_id = '{k[0]}' AND version_id = '{k[1]}' AND theme_id = '{k[2]}' AND field = '{f}'" for k, f in drop])
        counts = self.build_fit()
        made = {t["key"]: t for t in self.read_fit()["themes"]}
        self.assertEqual(made[keyed["B0"]]["needs_sha256"], "")
        self.assertNotEqual(made[keyed["B0"]]["provides_sha256"], "")
        self.assertNotIn(keyed["B2"], made)
        self.assertEqual((counts["left_out"], counts["left_out_reasons"]), (2, {"no_text": 1, "no_usable_vector": 1}))
        self.assertEqual(counts["halves"], {"both": 5, "provider_only": 3, "needer_only": 3})

    def test_status_reads_an_unchanged_theme_of_one_half_as_unchanged(self):
        self.build_fit()
        state = self.status_fit()
        self.assertEqual((state["waiting"], state["gone"], state["left_out"]), ({"new": 0, "changed": 0, "total": 0}, 0, 1))
        self.assertFalse(state["repair_due"] or state["full_build_needed"])

    def edit_row(self, name, **columns):
        key = self.keyed()[name]
        with closing_sqlite(self.fit_path()) as conn:
            for column, value in columns.items():
                conn.execute(f"UPDATE themes SET {column} = ? WHERE book_id = ? AND version_id = ? AND theme_id = ?", (value, *key))

    def test_the_file_refuses_an_empty_summary_and_a_theme_with_neither_half(self):
        for name, columns in (("A2", {"summary_sha256": ""}), ("A0", {"provides_sha256": ""}), ("A1", {"needs_sha256": ""})):
            with self.subTest(name=name, columns=columns):
                self.build_fit()
                self.edit_row(name, **columns)
                with self.assertRaises(KbError):
                    self.read_fit()

    def test_the_file_refuses_a_link_on_a_side_it_records_as_empty(self):
        self.build_fit()
        made = self.read_fit()
        names = {key: name for name, key in self.keyed().items()}
        a, b, *_ = next(link for link in made["links"] if all(self.halves_of(names[x]) == (True, True) for x in link[:2]))
        for name, column in ((names[a], "provides_sha256"), (names[b], "needs_sha256")):
            with self.subTest(name=name, column=column):
                self.build_fit()
                self.edit_row(name, **{column: ""})
                with self.assertRaises(KbError) as cm:
                    self.read_fit()
                self.assertIn("not linked as a provider", str(cm.exception))

    def test_an_empty_hash_is_refused_in_the_file_of_another_kind(self):
        self.build_weave()
        key = self.keyed()["A2"]
        with closing_sqlite(self.weave_path()) as conn:
            conn.execute("UPDATE themes SET method_sha256 = '' WHERE book_id = ? AND version_id = ? AND theme_id = ?", key)
        with self.assertRaises(KbError):
            weave.read(self.weave_path())


@needs_numpy
class FitTogetherHalvesRepairTest(FitHalvesCase):
    """Increment B of the plan 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has: the repair, `status` and `show` by halves."""

    def drop_vector(self, name, field):
        k = self.keyed()[name]
        self.vectors_sql(f"DELETE FROM vectors WHERE book_id = '{k[0]}' AND version_id = '{k[1]}' AND theme_id = '{k[2]}' AND field = '{field}'")

    def sides(self):
        """`{name: (links out, links in)}` in the file in place."""
        names = {key: name for name, key in self.keyed().items()}
        out = {name: [0, 0] for name in names.values()}
        for a, b, *_ in self.read_fit()["links"]:
            out[names[a]][0] += 1
            out[names[b]][1] += 1
        return {name: tuple(v) for name, v in out.items()}

    def spec_pairs(self):
        spec = {f"{b}{i}": t for b, themes in self.SPEC.items() for i, t in enumerate(themes) if t[1] is not None or t[2] is not None}
        return sum(1 for a, ta in spec.items() for b, tb in spec.items() if a[0] != b[0] and ta[1] is not None and tb[2] is not None)

    def test_status_counts_the_themes_by_halves_and_a_new_theme_of_one_half_waits(self):
        self.build_fit()
        state = self.status_fit()
        self.assertEqual((state["halves"], state["themes_in_weave"], state["left_out"]), ({"both": 6, "provider_only": 3, "needer_only": 3}, 12, 1))
        self.add_books({"E": [(25, 35, None), (45, None, 55), (65, None, None)]})
        state = self.status_fit()
        self.assertEqual((state["waiting"], state["left_out"]), ({"new": 2, "changed": 0, "total": 2}, 2))     # E2 has neither half: left out with D3

    def test_a_repair_links_a_new_theme_of_one_half_on_its_side_only_and_records_the_other_half_empty(self):
        self.build_fit()
        self.add_books({"E": [(25, 35, None), (45, None, 55)]})
        out = self.repair_fit(force=True)
        sides = self.sides()
        self.assertEqual(sides["E0"][1], 0)                 # E0 only provides: nothing runs to it
        self.assertEqual(sides["E1"][0], 0)                 # E1 only needs: nothing runs from it
        self.assertGreater(sides["E0"][0], 0)
        self.assertGreater(sides["E1"][1], 0)
        for name, (outs, ins) in sides.items():
            provides, needs = self.halves_of(name) if name in sum(([f"{b}{i}" for i in range(len(t))] for b, t in self.SPEC.items()), []) else (True, True)
            self.assertTrue(provides or not outs, name)
            self.assertTrue(needs or not ins, name)
        made = self.read_fit()
        rows = {t["key"]: t for t in made["themes"]}
        keyed = self.keyed()
        self.assertEqual((rows[keyed["E0"]]["needs_sha256"], rows[keyed["E1"]]["provides_sha256"]), ("", ""))
        self.assertNotEqual(rows[keyed["E0"]]["provides_sha256"], "")
        self.assertEqual(out["halves"], {"both": 6, "provider_only": 4, "needer_only": 4})
        self.assertEqual((out["themes_in_weave"], out["themes_added"], out["generation"]), (14, 2, 2))
        self.assertEqual(made["meta"]["pairs"], self.spec_pairs())
        fit_invariants(self, made["links"], {k: k[0] for k in keyed.values()}, made["meta"])
        self.assertEqual(self.status_fit()["waiting"]["total"], 0)

    def test_a_half_that_gains_a_usable_vector_waits_in_status_and_a_repair_links_it(self):
        self.drop_vector("B0", "needs")
        self.build_fit()
        keyed = self.keyed()
        self.assertEqual({t["key"]: t for t in self.read_fit()["themes"]}[keyed["B0"]]["needs_sha256"], "")
        state = self.status_fit()
        self.assertEqual(state["waiting"]["total"], 0)                    # nothing changed yet: B0 is the same theme
        self.assertEqual(state["halves"], {"both": 5, "provider_only": 4, "needer_only": 3})      # B0, of both halves in SPEC, went in as a provider only
        self.build()                                                      # the vector of B0's needs is made again
        state = self.status_fit()
        self.assertEqual(state["waiting"], {"new": 0, "changed": 1, "total": 1})
        with unittest.mock.patch.object(weave, "REPAIR_SHARE", Fraction(1, 2)):         # one theme of twelve is more than the share of a small fixture
            self.repair_fit(force=True)
        row = {t["key"]: t for t in self.read_fit()["themes"]}[keyed["B0"]]
        self.assertNotEqual(row["needs_sha256"], "")
        self.assertEqual(self.status_fit()["halves"], {"both": 6, "provider_only": 3, "needer_only": 3})

    def test_a_repair_drops_the_links_on_the_side_a_theme_lost_and_status_and_the_repair_agree_it_did_not_change(self):
        self.build_fit()
        self.add_books({"E": [(25, 35, None)]})            # a new theme, so that a repair is due; the vectors are made again before one is dropped below
        before = self.sides()
        name = max((n for n in before if self.halves_of(n) == (True, True)), key=lambda n: (before[n][1], n))
        self.assertGreater(before[name][1], 0)
        self.drop_vector(name, "needs")                   # its needs text is the same; its vector no longer counts
        state = self.status_fit()
        self.assertEqual((state["waiting"], state["full_build_needed"]), ({"new": 1, "changed": 0, "total": 1}, False))
        with unittest.mock.patch.object(weave, "REPAIR_SHARE", Fraction(1, 2)):         # one theme linked again of twelve is over the share of a small fixture
            out = self.repair_fit(force=True)              # status and the repair agree: no theme changed
        self.assertEqual((out["themes_changed"], out["themes_lost_vectors"], out["themes_added"]), (0, 1, 1))
        after = self.sides()
        self.assertEqual(after[name][1], 0)
        row = {t["key"]: t for t in self.read_fit()["themes"]}[self.keyed()[name]]
        self.assertEqual(row["needs_sha256"], "")
        self.assertNotEqual(row["provides_sha256"], "")
        self.assertEqual(out["halves"], {"both": 5, "provider_only": 5, "needer_only": 3})
        self.assertEqual(self.status_fit()["waiting"]["total"], 0)

    def test_themes_that_lost_a_half_count_toward_the_share_of_a_full_build_and_the_repair_refuses_over_it(self):
        self.build_fit()
        self.add_books({"E": [(25, 35, None)]})
        self.drop_vector("A2", "needs")                    # one of the twelve themes of the weave: over five percent
        def file_bytes():
            with open(self.fit_path(), "rb") as f:
                return f.read()
        before = file_bytes()
        self.assertFalse(self.status_fit()["full_build_needed"])
        with self.assertRaisesRegex(KbError, "a full build is needed.*lost the vector of a half"):
            self.repair_fit(force=True)
        self.assertEqual(file_bytes(), before)

    def test_show_says_which_half_a_theme_has_and_why_one_was_left_out(self):
        self.build_fit()
        keyed = self.keyed()
        for name, halves in (("A0", "provider_only"), ("A1", "needer_only"), ("A2", "both")):
            got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), keyed[name][0], keyed[name][2], kind=FIT)
            self.assertEqual(got["theme"]["halves"], halves, name)
            self.assertIn({"provider_only": "only provides", "needer_only": "only needs", "both": "provides and needs"}[halves], got["theme"]["halves_note"])
            directions = {d for b in got["bands"] for d in ("out", "in") if b[d]}
            self.assertTrue(directions <= {"provider_only": {"out"}, "needer_only": {"in"}, "both": {"out", "in"}}[halves], name)
        with self.assertRaisesRegex(KbError, "neither a usable provides nor a usable needs"):
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), keyed["D3"][0], keyed["D3"][2], kind=FIT)


@needs_numpy
class FitSameThemeByHalvesTest(unittest.TestCase):
    """`_same_theme` for "fit together": a half is compared by the value it would be recorded as now."""

    H = {"provides": "p" * 64, "needs": "n" * 64, "summary": "s" * 64}

    def recorded(self, **over):
        return {"theme_generation": 1, "provides_sha256": self.H["provides"], "needs_sha256": self.H["needs"], "summary_sha256": self.H["summary"], **over}

    def row(self, *missing):
        return {"theme_generation": 1, "hashes": {k: v for k, v in self.H.items() if k not in missing}}

    def test_a_theme_linked_by_one_half_whose_other_half_has_no_text_is_the_same(self):
        self.assertTrue(weave._same_theme(self.row("needs"), self.recorded(needs_sha256=""), FIT))
        self.assertTrue(weave._same_theme(self.row("provides"), self.recorded(provides_sha256=""), FIT, usable=lambda field: True))

    def test_a_half_recorded_empty_that_now_has_a_usable_vector_is_a_change_and_one_with_no_usable_vector_is_not(self):
        self.assertFalse(weave._same_theme(self.row(), self.recorded(needs_sha256=""), FIT, usable=lambda field: True))
        self.assertTrue(weave._same_theme(self.row(), self.recorded(needs_sha256=""), FIT, usable=lambda field: field != "needs"))

    def test_a_half_recorded_by_its_hash_whose_text_is_gone_is_a_change(self):
        self.assertFalse(weave._same_theme(self.row("needs"), self.recorded(), FIT))

    def test_a_half_recorded_by_its_hash_that_loses_its_usable_vector_is_a_change(self):
        self.assertFalse(weave._same_theme(self.row(), self.recorded(), FIT, usable=lambda field: field != "needs"))
        self.assertTrue(weave._same_theme(self.row(), self.recorded(), FIT, usable=lambda field: True))
        self.assertTrue(weave._same_theme(self.row(), self.recorded(), FIT))

    def test_the_other_kinds_compare_as_before(self):
        recorded = {"theme_generation": 1, "method_sha256": "m" * 64, "summary_sha256": "s" * 64}
        self.assertTrue(weave._same_theme({"theme_generation": 1, "hashes": {"method": "m" * 64, "summary": "s" * 64}}, recorded))
        self.assertFalse(weave._same_theme({"theme_generation": 1, "hashes": {"summary": "s" * 64}}, recorded))


@needs_numpy
class FitTogetherShowTest(FitCase):
    def setUp(self):
        super().setUp()
        self.build_fit()
        self.rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}

    def test_a_theme_is_shown_with_its_outgoing_and_incoming_links_and_the_provides_and_needs_texts_of_each(self):
        links = self.read_fit()["links"]
        keyed = self.keyed()
        name = max(keyed, key=lambda n: sum(1 for l in links if keyed[n] in l[:2]))
        key = keyed[name]
        got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2], kind=FIT)
        self.assertEqual(got["weave"]["kind"], FIT)
        self.assertIn("provides", got["weave"]["about"])
        want_out = [l for l in links if l[0] == key]
        want_in = [l for l in links if l[1] == key]
        self.assertGreater(len(want_out) + len(want_in), 0)
        self.assertEqual(got["links"], len(want_out) + len(want_in))
        text = lambda row, field: themevectors.result_of(row, None, field)["excerpt"]
        self.assertTrue(all(set(b) == {"band", "name", "out", "in"} for b in got["bands"]))
        self.assertTrue(all(l["direction"] == d for b in got["bands"] for d in ("out", "in") for l in b[d]))
        shown = {(d, l["theme"]["book_id"], l["theme"]["theme_id"]): (b["band"], l) for b in got["bands"] for d in ("out", "in") for l in b[d]}
        for direction, want in (("out", want_out), ("in", want_in)):
            for a, b, c, w, band, given in want:
                other = b if direction == "out" else a
                where, link = shown[(direction, other[0], other[2])]
                self.assertEqual(where, band)
                self.assertEqual((link["closeness"], link["wording_closeness"], link["given"], link["kind"]), (c / SCALE, w / SCALE, bool(given), FIT))
                self.assertEqual(link["provides"]["excerpt"], text(self.rows[a], "provides"))
                self.assertEqual(link["needs"]["excerpt"], text(self.rows[b], "needs"))
                self.assertIn(link["provides"]["mark"], ("stated", "inferred"))
                self.assertEqual(link["provides"]["mark"], themevectors.result_of(self.rows[a], None, "provides")["excerpt_mark"])
                self.assertEqual(link["needs"]["mark"], themevectors.result_of(self.rows[b], None, "needs")["excerpt_mark"])

    def test_a_given_link_is_shown_as_given_at_both_ends(self):
        links = self.read_fit()["links"]
        given = [l for l in links if l[5]]
        self.assertGreater(len(given), 0)
        a, b = given[0][:2]
        for key, direction, other in ((a, "out", b), (b, "in", a)):
            got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2], kind=FIT)
            shown = [l for bnd in got["bands"] for l in bnd[direction] if l["theme"]["book_id"] == other[0] and l["theme"]["theme_id"] == other[2]]
            self.assertEqual([l["given"] for l in shown], [True])
            self.assertIn("given", got["weave"]["about"])

    def test_the_symmetric_weaves_are_shown_as_they_were(self):
        self.build_weave()
        key = self.keyed()["A0"]
        got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2])
        for bnd in got["bands"]:
            for link in bnd["links"]:
                self.assertNotIn("direction", link)
                self.assertNotIn("given", link)


@needs_numpy
class FitTogetherRepairLinksTest(unittest.TestCase):
    """The directional repair, as a function: what a repair keeps true."""

    def themes(self, seed, n=36, books=6):
        keys, book, S, P = random_themes(seed, n=n, books=books)
        return keys, book, S, P, needs_vectors(seed, n)

    def built(self, keys, books, S, P, N, **kw):
        got = weave.select_fit_together(keys, books, S, P, N, **kw)
        return got, {"median": got["median"], "edges": got["edges"], "slots": got["slots"], "top": got["top"], "least": got["least"], "given_cap": got["given_cap"]}

    def test_a_repair_with_nothing_added_or_removed_keeps_every_link(self):
        keys, books, S, P, N = self.themes(1)
        got, meta = self.built(keys, books, S, P, N, least=6)
        again = weave.repair_fit_links(keys, books, S, P, N, got["links"], meta["edges"], meta["median"], set(), set(), least=6)
        self.assertEqual(again["links"], got["links"])
        self.assertEqual((again["dropped"], again["added"]), (0, 0))

    def test_a_repair_that_adds_and_removes_themes_keeps_the_rules_and_the_floor_on_incoming_links(self):
        for seed in range(5):
            for least, cap in ((2, 3), (6, 1), (8, 3)):
                with self.subTest(seed=seed, least=least, cap=cap):
                    keys, books, S, P, N = self.themes(seed)
                    first = [i for i in range(len(keys)) if i % 5]           # one theme in five comes later
                    pick = lambda v, idx: [v[i] for i in idx]
                    got, meta = self.built(pick(keys, first), pick(books, first), pick(S, first), pick(P, first), pick(N, first), least=least, given_cap=cap)
                    gone = {keys[first[0]], keys[first[3]]}
                    now = [i for i in range(len(keys)) if keys[i] not in gone]
                    added = {keys[i] for i in now if i not in first}
                    out = weave.repair_fit_links(pick(keys, now), pick(books, now), pick(S, now), pick(P, now), pick(N, now), got["links"], meta["edges"],
                                                 meta["median"], gone, added, least=least, given_cap=cap)
                    meta = {**meta, "least": least, "given_cap": cap}
                    fit_invariants(self, out["links"], {k: k[0] for k in keys}, meta)
                    self.assertFalse(any(k in gone for link in out["links"] for k in link[:2]))
                    self.assertTrue(any(k in added for link in out["links"] for k in link[:2]))
                    earned_in = {}
                    for a, b, c, w, band, given in out["links"]:
                        if not given:
                            earned_in[b] = earned_in.get(b, 0) + 1
                    for a, b, c, w, band, given in out["links"]:
                        if given:
                            self.assertLess(earned_in.get(b, 0), least, "a given link is kept only while its needer has fewer than K earned incoming links")
                    no_needer_left_with_an_available_provider(self, pick(keys, now), pick(books, now), pick(S, now), pick(P, now), pick(N, now), out["links"], meta)
                    no_earned_pair_that_fits_is_left_out(self, pick(keys, first), None, pick(S, first), pick(P, first), pick(N, first), got["links"], meta)
                    no_earned_pair_that_fits_is_left_out(self, pick(keys, now), None, pick(S, now), pick(P, now), pick(N, now), out["links"], meta)
                    self.assertEqual(out["no_provider"], sum(1 for k in pick(keys, now) if sum(1 for l in out["links"] if l[1] == k) < least))

    def test_a_given_link_is_dropped_once_its_needer_has_K_earned_incoming_links(self):
        # C needs what nobody provides at first and is given links; then D and E come, whose provides are what C needs: C earns two links and its given ones go
        keys = [("a", "v1", "t"), ("b", "v1", "t"), ("c", "v1", "t")]
        books, S = ["a", "b", "c"], [[1, 0], [1, 0], [1, 0]]
        P, N = [[1, 0], [1, 0], [0, 1]], [[1, 0], [1, 0], [-1, 0]]
        got = weave.select_fit_together(keys, books, S, P, N)
        self.assertTrue(any(l[1] == keys[2] and l[5] for l in got["links"]))
        more = keys + [("d", "v1", "t"), ("e", "v1", "t")]
        out = weave.repair_fit_links(more, books + ["d", "e"], S + [[1, 0], [1, 0]], P + [[-1, 0], [-1, 0]], N + [[0, 1], [0, 1]], got["links"], got["edges"],
                                     got["median"], set(), {more[3], more[4]})
        into_c = [l for l in out["links"] if l[1] == keys[2]]
        self.assertEqual(sorted(l[0] for l in into_c if not l[5]), [more[3], more[4]])
        self.assertEqual([l for l in into_c if l[5]], [])

    def test_the_freed_provider_case_made_by_hand(self):
        # One band (every summary the same), K = 1 and a cap of one given link. P is the only provider from another book for X and Y (both of book q): it gives to X,
        # its stronger needer, and Y is left with none. A newcomer Z earns X an incoming link, X's given link from P is dropped, and P, now free, must serve Y, which
        # the repair did not touch: Y is reached only because the floor is run over every theme under K.
        deg = lambda d: [math.cos(math.radians(d)), math.sin(math.radians(d))]
        P_, X, Y, Z = ("p", "v1", "t"), ("q", "v1", "x"), ("q", "v1", "y"), ("z", "v1", "t")
        provides = {P_: deg(30), X: deg(180), Y: deg(170), Z: deg(0)}
        needs = {P_: deg(180), X: deg(0), Y: deg(90), Z: deg(270)}
        keys = [P_, X, Y]
        got = weave.select_fit_together(keys, [k[0] for k in keys], [[1, 0]] * 3, [provides[k] for k in keys], [needs[k] for k in keys], least=1, given_cap=1)
        self.assertIn((P_, X), {(a, b) for a, b, *_, g in got["links"] if g})
        self.assertNotIn(Y, {b for a, b, *_ in got["links"]})
        self.assertEqual(got["no_provider"], 1)
        more = keys + [Z]
        out = weave.repair_fit_links(more, [k[0] for k in more], [[1, 0]] * 4, [provides[k] for k in more], [needs[k] for k in more], got["links"], got["edges"],
                                     got["median"], set(), {Z}, least=1, given_cap=1)
        by_pair = {(a, b): g for a, b, c, w, band, g in out["links"]}
        self.assertEqual(by_pair.get((Z, X)), 0)
        self.assertNotIn((P_, X), by_pair)
        self.assertEqual(by_pair.get((P_, Y)), 1)

    def test_a_provider_freed_elsewhere_serves_an_unchanged_theme_under_K(self):
        # random themes with a cap of one given link: whatever the repair frees, no theme under K is left with a provider it could still have (the floor is run over all)
        for seed in range(6):
            with self.subTest(seed=seed):
                keys, books, S, P, N = self.themes(seed, n=30, books=6)
                got, meta = self.built(keys[:-3], books[:-3], S[:-3], P[:-3], N[:-3], least=8, given_cap=1)
                out = weave.repair_fit_links(keys, books, S, P, N, got["links"], meta["edges"], meta["median"], set(), set(keys[-3:]), least=8, given_cap=1)
                no_needer_left_with_an_available_provider(self, keys, books, S, P, N, out["links"], {**meta, "least": 8, "given_cap": 1})
                no_earned_pair_that_fits_is_left_out(self, keys, books, S, P, N, out["links"], meta)

    def test_a_theme_that_lost_links_to_removed_themes_fills_its_free_slots_again(self):
        for seed in range(6):
            for least in (0, 2, 8):
                with self.subTest(seed=seed, least=least):
                    keys, books, S, P, N = self.themes(seed, n=30, books=6)
                    got, meta = self.built(keys, books, S, P, N, least=least)
                    gone = {k for k in keys if k[0] == books[0]}            # a whole book goes: the links into and out of it are freed
                    now = [i for i, k in enumerate(keys) if k not in gone]
                    pick = lambda v: [v[i] for i in now]
                    out = weave.repair_fit_links(pick(keys), pick(books), pick(S), pick(P), pick(N), got["links"], meta["edges"], meta["median"], gone, set(),
                                                 least=least)
                    self.assertGreater(out["touched"], 0)
                    no_earned_pair_that_fits_is_left_out(self, pick(keys), None, pick(S), pick(P), pick(N), out["links"], meta)

    def test_by_halves_a_repair_links_each_theme_on_its_own_side_and_keeps_the_rules(self):
        # plan 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has, Increment B: themes with one half, some added and some changed
        for seed in range(6):
            for least in (0, 2, 8):
                with self.subTest(seed=seed, least=least):
                    keys, books, S, P, N = SelectFitTogetherTest.halved(SelectFitTogetherTest(), seed, n=30, books=6)
                    got, meta = self.built(keys[:-4], books[:-4], S[:-4], P[:-4], N[:-4], least=least)
                    changed = keys[3]
                    N2, P2 = list(N), list(P)
                    if N2[3] is not None and P2[3] is not None:
                        N2[3] = None                                   # the changed theme lost its needs
                    out = weave.repair_fit_links(keys, books, S, P2, N2, got["links"], meta["edges"], meta["median"], {changed}, set(keys[-4:]) | {changed},
                                                 least=least)
                    at = dict(zip(keys, range(len(keys))))
                    for a, b, *_ in out["links"]:
                        self.assertIsNotNone(P2[at[a]], f"{a} has no provides and is the provider of a link")
                        self.assertIsNotNone(N2[at[b]], f"{b} has no needs and is the needer of a link")
                    self.assertEqual(out["halves"], {k: (P2[at[k]] is not None, N2[at[k]] is not None) for k in keys})
                    self.assertEqual(out["pairs"], sum(1 for i in range(30) for j in range(30)
                                                       if books[i] != books[j] and P2[i] is not None and N2[j] is not None))
                    fit_invariants(self, out["links"], dict(zip(keys, books)), {**meta, "least": least})
                    no_earned_pair_that_fits_is_left_out(self, keys, books, S, P2, N2, out["links"], meta)
                    if least:
                        no_needer_left_with_an_available_provider(self, keys, books, S, P2, N2, out["links"], {**meta, "least": least})

    def test_a_kept_link_whose_end_is_no_longer_of_its_side_is_dropped(self):
        keys, books, S, P, N = self.themes(3, n=20, books=4)
        got, meta = self.built(keys, books, S, P, N, least=0)
        a, b, *_ = got["links"][0]
        at = dict(zip(keys, range(len(keys))))
        P2 = list(P)
        P2[at[a]] = None                       # a is no longer a provider, though the repair is not told it changed
        out = weave.repair_fit_links(keys, books, S, P2, N, got["links"], meta["edges"], meta["median"], set(), set(), least=0)
        self.assertFalse(any(x == a for x, *_ in out["links"]))
        self.assertGreater(out["dropped"], 0)


E1, E2, E3 = [1, 0, 0], [0, 1, 0], [0, 0, 1]
TIE = 1000000000            # e1·e1 in billionths: the closeness of every candidate that the hand cases below make


def repair_reference_cases(seeds=range(5)):
    """The random cases of `test_a_repair_that_adds_and_removes_themes_keeps_the_rules_and_the_floor_on_incoming_links`, each as the arguments of its repair."""
    for seed in seeds:
        for least, cap in ((2, 3), (6, 1), (8, 3)):
            keys, books, S, P = random_themes(seed, n=36, books=6)
            N = needs_vectors(seed, 36)
            first = [i for i in range(len(keys)) if i % 5]
            pick = lambda v, idx: [v[i] for i in idx]
            got = weave.select_fit_together(pick(keys, first), pick(books, first), pick(S, first), pick(P, first), pick(N, first), least=least, given_cap=cap)
            gone = {keys[first[0]], keys[first[3]]}
            now = [i for i in range(len(keys)) if keys[i] not in gone]
            added = {keys[i] for i in now if i not in first}
            yield ((seed, least, cap), (pick(keys, now), pick(books, now), pick(S, now), pick(P, now), pick(N, now), got["links"], got["edges"], got["median"], gone,
                                        added), {"least": least, "given_cap": cap})


def digest_of_links(links, whole=True):
    """The links sorted and hashed, every field of each. With `whole` false only `(provider, needer, band, given)` are hashed, for a comparison in which a pair may be
    found from the needer's end, whose closeness can differ from the provider's by rounding."""
    rows = [[list(a), list(b), c, w, band, given] if whole else [list(a), list(b), band, given] for a, b, c, w, band, given in links]
    return hashlib.sha256(json.dumps(sorted(rows)).encode()).hexdigest()[:16]


@needs_numpy
class FitTogetherRepairRulesTest(unittest.TestCase):
    """Rules of the directional repair that the random cases do not pin: a candidate that only ties is refused at each of the four places that compare it, and a given link
    dropped after the re-gather is followed by a second re-gather. Every summary is e1, so every pair is in band 3, and only a closeness of 1 is above the median."""

    EDGES, MEDIAN = [100, 200, 300], 500000000

    def repair(self, themes, old, gone=(), added=(), slots=3, least=0):
        """`themes` are `(name, book, provides, needs)`; `old` are `(provider, needer, closeness, given)` by name; a name in `gone` is a theme no longer there."""
        key = lambda name, book=None: (book or name, "v1", name)
        keys = [key(name, book) for name, book, _, _ in themes]
        at = {k[2]: k for k in keys}
        at.update({name: key(name) for name in gone})
        out = weave.repair_fit_links(keys, [k[0] for k in keys], [E1] * len(keys), [p for *_, p, _ in themes], [n for *_, n in themes],
                                     [(at[a], at[b], c, c, 3, g) for a, b, c, g in old], self.EDGES, self.MEDIAN, {at[name] for name in gone},
                                     {at[name] for name in added}, slots=slots, least=least)
        return {(a[2], b[2], given) for a, b, c, w, band, given in out["links"]}

    def test_a_tie_with_the_weakest_link_of_a_full_incoming_slot_is_refused(self):
        # y needs e1 and holds o -> y in its one slot; the new x provides e1, as close as o
        got = self.repair([("x", None, E1, E3), ("y", None, E2, E1), ("o", None, E2, E3)], [("o", "y", TIE, 0)], added={"x"}, slots=1)
        self.assertEqual(got, {("o", "y", 0)})

    def test_a_tie_with_the_weakest_earned_link_of_a_full_outgoing_slot_is_refused(self):
        # o provides e1 and holds o -> z in its one slot; the new y needs e1, as close as z
        got = self.repair([("o", None, E1, E3), ("z", None, E2, E1), ("y", None, E2, E1)], [("o", "z", TIE, 0)], added={"y"}, slots=1)
        self.assertEqual(got, {("o", "z", 0)})

    def test_a_tie_with_a_link_from_the_same_book_at_the_needer_is_refused(self):
        # y holds o1 -> y, from book o; the new o2, of book o too, provides e1 as closely; the slots are free
        got = self.repair([("o2", "o", E1, E3), ("y", None, E2, E1), ("o1", "o", E1, E3)], [("o1", "y", TIE, 0)], added={"o2"})
        self.assertEqual(got, {("o1", "y", 0)})

    def test_a_tie_with_a_link_to_the_same_book_at_the_provider_is_refused(self):
        # o holds o -> z1, to book z; the new z2, of book z too, needs e1 as closely; the slots are free
        got = self.repair([("o", None, E1, E3), ("z1", "z", E2, E1), ("z2", "z", E2, E1)], [("o", "z1", TIE, 0)], added={"z2"})
        self.assertEqual(got, {("o", "z1", 0)})

    def test_candidates_that_tie_in_the_re_gather_are_taken_in_the_order_of_their_keys(self):
        # y lost its one incoming link to the removed r; twenty providers of twenty books provide e1 exactly as closely, and the first by key takes the slot
        providers = [(f"p{i:02d}", None, E1, E3) for i in range(20)]
        got = self.repair(providers + [("y", None, E2, E1)], [("r", "y", TIE, 0)], gone={"r"}, slots=1)
        self.assertEqual({(a, b) for a, b, given in got if b == "y"}, {("p00", "y")})

    def test_a_given_link_dropped_after_the_re_gather_frees_its_book_for_a_second_re_gather(self):
        # y needs e1 and holds only the given g1 -> y. r is gone, so a, which provided to it, gathers again: it provides e1 and takes y's second slot. y now has K = 1
        # earned link, so g1 -> y is dropped, which frees a slot and the book g at y; g2, of book g, provides e1 too, and comes in only by a second re-gather
        got = self.repair([("a", None, E1, E3), ("y", None, E2, E1), ("g1", "g", E2, E3), ("g2", "g", E1, E3)], [("g1", "y", 0, 1), ("a", "r", TIE, 0)],
                          gone={"r"}, slots=2, least=1)
        self.assertEqual({a for a, b, given in got if b == "y" and not given}, {"a", "g2"})
        self.assertNotIn(("g1", "y", 1), got)


@needs_numpy
class FitTogetherRepairReferenceTest(unittest.TestCase):
    """The links that the repair gives on the random cases, recorded from the code at commit e5de9ca, before the re-gather looks only at the side a theme lost, every
    field of each, sorted and hashed. The repair with `both_sides=True` gathers the same rows as that code and must still give exactly these."""

    GOLDEN = {
        (0, 2, 3): 'e2d44c2702b891fb', (0, 6, 1): '9bd4015250b5af3c', (0, 8, 3): '372d3b5aa8720640',
        (1, 2, 3): '7e4a712509042303', (1, 6, 1): 'cd4b2b8716a9315d', (1, 8, 3): '861607ef11365511',
        (2, 2, 3): '601f30e064ddb8ff', (2, 6, 1): 'cd796a864a02fe16', (2, 8, 3): '77712202a1dee3cd',
        (3, 2, 3): '64180db36a63a53c', (3, 6, 1): '54217d26987d6015', (3, 8, 3): 'c1bad5f7f41dccd4',
        (4, 2, 3): 'a277b08d040138da', (4, 6, 1): 'a6bedd4fa9a9b38b', (4, 8, 3): '4f5093b3c8a1b932',
    }

    def test_the_repair_on_both_sides_gives_the_recorded_links(self):
        for case, args, kw in repair_reference_cases():
            with self.subTest(case=case):
                self.assertEqual(digest_of_links(weave.repair_fit_links(*args, both_sides=True, **kw)["links"]), self.GOLDEN[case])

    def test_the_repair_gives_the_same_links_as_the_repair_on_both_sides(self):
        for case, args, kw in repair_reference_cases(range(20)):
            with self.subTest(case=case):
                self.assertEqual(digest_of_links(weave.repair_fit_links(*args, **kw)["links"], whole=False),
                                 digest_of_links(weave.repair_fit_links(*args, both_sides=True, **kw)["links"], whole=False))


@needs_numpy
class FitCompactCandidatesTest(unittest.TestCase):
    """The candidates of "fit together" held compactly and taken in chunks (plan 2026-12-04-hold-the-candidates-of-fit-together-in-less-memory): the links, counts and
    every other output are those of the plain rule and the same whatever the size of a chunk; a pair put forward from both ends keeps the provider's value; the key of a
    pair is 64 bits."""

    CHUNKS = (1, 7, None)          # None: the default size

    def chunked(self, fn, *args, chunk=None, **kw):
        return fn(*args, **kw) if chunk is None else fn(*args, chunk=chunk, **kw)

    def themes(self, seed, halved, n=24, books=6):
        case = SelectFitTogetherTest()
        return case.halved(seed, n=n, books=books) if halved else case.themes(seed, n=n, books=books)

    def prepared(self, keys, books, S, P, N):
        """The matrices, books and roles of the kept themes, as the build hands them to `_directional_candidates`."""
        np_ = weave._np()
        kept, _, _, Sm, Pm, Nm, can_p, can_n = weave._prepare_fit(np_, keys, books, S, P, N)
        Sm, Pm, Nm = (np_.stack(m) if isinstance(m, list) else m for m in (Sm, Pm, Nm))
        ids = {}
        book = np_.array([ids.setdefault(books[i], len(ids)) for i in kept], dtype=np_.int64)
        return np_, Sm, Pm, Nm, book, can_p, can_n

    def test_a_build_gives_the_links_of_the_plain_rule_in_chunks_of_any_size(self):
        for seed in range(4):
            for halved in (False, True):
                for least, cap in ((0, 3), (6, 3), (7, 1)):
                    keys, books, S, P, N = self.themes(seed, halved)
                    outs = []
                    for chunk in self.CHUNKS:
                        with self.subTest(seed=seed, halved=halved, least=least, chunk=chunk):
                            got = self.chunked(weave.select_fit_together, keys, books, S, P, N, chunk=chunk, least=least, given_cap=cap)
                            earned = [link[:5] for link in got["links"] if not link[5]]
                            self.assertEqual(sorted(earned), sorted(reference_fit(keys, books, S, P, N)[2]))
                            if least:
                                given, starved = reference_given(keys, books, S, P, N, earned, got["edges"], least=least, cap=cap)
                                self.assertEqual(sorted(link[:5] for link in got["links"] if link[5]), sorted(given))
                                self.assertEqual((got["given"], got["no_provider"]), (len(given), starved))
                            outs.append(got)
                    with self.subTest(seed=seed, halved=halved, least=least):
                        self.assertEqual(outs[0], outs[-1])
                        self.assertEqual(outs[1], outs[-1])

    def test_a_repair_gives_the_same_links_in_chunks_of_any_size(self):
        for case, args, kw in repair_reference_cases(range(3)):
            want = weave.repair_fit_links(*args, **kw)
            for chunk in (1, 7):
                with self.subTest(case=case, chunk=chunk):
                    self.assertEqual(weave.repair_fit_links(*args, chunk=chunk, **kw), want)
        for seed in range(3):
            keys, books, S, P, N = self.themes(seed, True, n=36)
            first = [i for i in range(len(keys)) if i % 5]
            pick = lambda v, idx: [v[i] for i in idx]
            got = weave.select_fit_together(pick(keys, first), pick(books, first), pick(S, first), pick(P, first), pick(N, first), least=6)
            gone = {keys[first[0]], keys[first[3]]}
            now = [i for i in range(len(keys)) if keys[i] not in gone]
            added = {keys[i] for i in now if i not in first}
            args = (pick(keys, now), pick(books, now), pick(S, now), pick(P, now), pick(N, now), got["links"], got["edges"], got["median"], gone, added)
            want = weave.repair_fit_links(*args, least=6)
            self.assertTrue(want["added"])
            for chunk in (1, 7):
                with self.subTest(seed=seed, halved=True, chunk=chunk):
                    self.assertEqual(weave.repair_fit_links(*args, least=6, chunk=chunk), want)

    def test_a_pair_put_forward_from_both_ends_keeps_the_value_its_provider_worked_out(self):
        # the needer's end is made to see every pair one billionth closer: a pair taken from that end would carry the wrong value
        keys, books, S, P, N = self.themes(2, False, n=12, books=4)
        real = weave._closeness_between
        seen = {}

        def skewed(np_, A, B, rows):
            out = real(np_, A, B, rows)
            if seen.get("needs") is A:
                out = out + 1
            return out

        np_, Sm, Pm, Nm, book, can_p, can_n = self.prepared(keys, books, S, P, N)
        seen["needs"] = Nm
        edges = [-SCALE, 0, SCALE]
        with unittest.mock.patch.object(weave, "_closeness_between", skewed):
            a, b, c, w, band = weave._directional_candidates(np_, Sm, Pm, Nm, book, edges, None, 300, 5, can_p=can_p, can_n=can_n)
        self.assertGreater(len(a), 0)
        for x, y, closer in zip(a.tolist(), b.tolist(), c.tolist()):
            self.assertEqual(closer, int(np_.clip(np_.rint((Pm[x] @ Nm[y]) * SCALE), -SCALE, SCALE)), (x, y))

    def test_the_key_of_a_pair_is_64_bits_and_does_not_wrap_past_46341_themes(self):
        np_ = weave._np()
        a, b = np_.array([50000, 3], dtype=np_.int32), np_.array([49999, 2], dtype=np_.int32)
        key = weave._pair_key(np_, a, b, 50001)
        self.assertEqual(key.dtype, np_.int64)
        self.assertEqual(key.tolist(), [50000 * 50001 + 49999, 3 * 50001 + 2])

    def test_the_candidates_are_held_in_compact_types(self):
        keys, books, S, P, N = self.themes(1, True)
        np_, Sm, Pm, Nm, book, can_p, can_n = self.prepared(keys, books, S, P, N)
        a, b, c, w, band = weave._directional_candidates(np_, Sm, Pm, Nm, book, [-SCALE, 0, SCALE], None, 300, 5, can_p=can_p, can_n=can_n)
        self.assertEqual([v.dtype for v in (a, b, c, w, band)], [np_.dtype(np_.int32)] * 4 + [np_.dtype(np_.int8)])


@needs_numpy
class FitTogetherRepairSidesTest(unittest.TestCase):
    """A theme that lost a link gathers again only on the side where it lost it: as provider if it lost an outgoing link, as needer if it lost an incoming one. The theme
    that took a new candidate in place of a displaced link lost nothing, and does not gather. The gathers of `fill` are told apart from the gather of the new themes (the
    first, when themes are added) and from that of the floor on incoming links (the one with no floor of strength)."""

    EDGES, MEDIAN = FitTogetherRepairRulesTest.EDGES, FitTogetherRepairRulesTest.MEDIAN

    def gathers(self, themes, old, gone=(), added=(), slots=3, least=0):
        calls, real = [], weave._directional_candidates

        def recording(np_, S, P, N, book, edges, floor, top, block, providers=None, needers=None, **roles):
            if floor is not None:
                calls.append((sorted(names[i] for i in providers), sorted(names[i] for i in needers)))
            return real(np_, S, P, N, book, edges, floor, top, block, providers=providers, needers=needers, **roles)

        themes = sorted(themes, key=lambda t: ((t[1] or t[0]), t[0]))      # the order the repair numbers the themes in: by key, the book first
        names = [name for name, *_ in themes]
        with unittest.mock.patch.object(weave, "_directional_candidates", recording):
            got = FitTogetherRepairRulesTest.repair(self, themes, old, gone=gone, added=added, slots=slots, least=least)
        return (calls[1:] if added else calls), got

    def test_the_theme_whose_link_was_displaced_gathers_as_provider_and_the_taker_does_not_gather(self):
        # the new x provides e1 more closely than o does to y, whose one slot it takes: o lost an outgoing link, y lost nothing
        calls, got = self.gathers([("x", None, E1, E3), ("y", None, E2, E1), ("o", None, E2, E3)], [("o", "y", 900000000, 0)], added={"x"}, slots=1)
        self.assertEqual(got, {("x", "y", 0)})
        self.assertEqual(calls, [(["o"], [])])

    def test_the_theme_whose_link_was_displaced_gathers_as_needer_and_the_providing_taker_does_not_gather(self):
        # the new y needs e1 more closely than o is provided by x, whose one outgoing slot y takes: o lost an incoming link, x lost nothing
        calls, got = self.gathers([("x", None, E1, E3), ("y", None, E2, E1), ("o", None, E2, E3)], [("x", "o", 900000000, 0)], added={"y"}, slots=1)
        self.assertEqual(got, {("x", "y", 0)})
        self.assertEqual(calls, [([], ["o"])])

    def test_the_provider_of_a_gone_theme_gathers_as_provider_only(self):
        calls, got = self.gathers([("a", None, E1, E3), ("b", None, E2, E3)], [("a", "r", TIE, 0)], gone={"r"})
        self.assertEqual(calls, [(["a"], [])])

    def test_the_needer_of_a_gone_theme_gathers_as_needer_only(self):
        calls, got = self.gathers([("a", None, E2, E1), ("b", None, E2, E3)], [("r", "a", TIE, 0)], gone={"r"})
        self.assertEqual(calls, [([], ["a"])])

    def test_the_ends_of_a_dropped_given_link_gather_on_their_own_sides(self):
        # as the second-pass case of the rules: a gathers as provider; then g1 -> y, given, is dropped, so g1 gathers as provider and y as needer
        calls, got = self.gathers([("a", None, E1, E3), ("y", None, E2, E1), ("g1", "g", E2, E3), ("g2", "g", E1, E3)], [("g1", "y", 0, 1), ("a", "r", TIE, 0)],
                                  gone={"r"}, slots=2, least=1)
        self.assertEqual(calls, [(["a"], []), (["g1"], ["y"])])
        self.assertEqual({a for a, b, given in got if b == "y" and not given}, {"a", "g2"})


@needs_numpy
class FitTogetherRepairTest(FitCase):
    SPEC = fit_grid(5, 4)           # twenty themes in five books: one theme is exactly 5 percent of them

    def setUp(self):
        super().setUp()
        self.build_fit()

    def test_status_and_repair_follow_the_rules_of_the_other_weaves_and_name_the_kind(self):
        got = self.status_fit()
        self.assertEqual((got["themes_in_weave"], got["waiting"]["total"], got["repair_due"], got["full_build_needed"]), (20, 0, False, False))
        old = self.read_fit()
        self.add_books({"F": [(20, 30, 40), (100, 110, 120)]})
        got = self.status_fit()
        self.assertEqual((got["waiting"]["new"], got["repair_due"]), (2, True))
        self.assertIn("theme-links repair --kind fit-together", got["next"])
        counts = self.repair_fit()
        made = self.read_fit()
        self.assertEqual(made["meta"]["generation"], 2)
        for key in ("edges", "median", "slots", "top", "bands", "kind", "least", "given_cap"):
            self.assertEqual(made["meta"][key], old["meta"][key], key)
        keys, books, S, P, N = self.inputs()
        want = weave.repair_fit_links(keys, books, S, P, N, old["links"], old["meta"]["edges"], old["meta"]["median"], set(),
                                      {k for k in keys if k[0] == self.keyed()["F0"][0]})
        self.assertEqual(made["links"], want["links"])
        self.assertEqual(made["meta"]["pairs"], len(keys) ** 2 - sum(books.count(b) ** 2 for b in set(books)))
        self.assertEqual(made["meta"]["no_provider"], want["no_provider"])
        self.assertTrue(os.path.lexists(weave.previous_path_of(self.index_root(), FIT)))
        self.assertEqual(counts["generation"], 2)

    def test_the_repair_on_the_grid_gives_the_same_links_as_the_repair_on_both_sides(self):
        old = self.read_fit()
        self.add_books({"F": [(20, 30, 40), (100, 110, 120)]})
        keyed = self.keyed()
        keys, books, S, P, N = self.inputs([n for n in keyed if not n.startswith("A")])      # the themes of book A are gone, as a removed book's are
        gone = {k for n, k in keyed.items() if n.startswith("A")}
        args = (keys, books, S, P, N, old["links"], old["meta"]["edges"], old["meta"]["median"], gone, {k for k in keys if k[0] == keyed["F0"][0]})
        got, want = weave.repair_fit_links(*args), weave.repair_fit_links(*args, both_sides=True)
        self.assertTrue(got["dropped"])
        self.assertEqual(digest_of_links(got["links"], whole=False), digest_of_links(want["links"], whole=False))

    def change_text(self, name, field):
        first = self.keyed()[name]
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            made = json.loads(conn.execute("SELECT theme FROM themes WHERE book_id = ? AND theme_id = ?", (first[0], first[2])).fetchone()[0])
            made["neutral"][field]["text"] = f"a different {field} of the same theme"
            hashes = {n: themevectors.sha256(text) for n, text in themevectors.texts_of(made).items()}
            conn.execute("UPDATE themes SET theme = ?, hashes = ? WHERE book_id = ? AND theme_id = ?", (json.dumps(made), json.dumps(hashes), first[0], first[2]))
        return self.status_fit()

    def test_a_theme_whose_provides_text_alone_changed_is_changed(self):
        self.assertEqual(self.change_text("A0", "provides")["waiting"]["changed"], 1)

    def test_a_theme_whose_needs_text_alone_changed_is_changed(self):
        self.assertEqual(self.change_text("A0", "needs")["waiting"]["changed"], 1)

    def test_a_theme_whose_method_text_alone_changed_is_not_changed_for_this_kind(self):
        self.assertEqual(self.change_text("A0", "method")["waiting"]["changed"], 0)

    def test_the_symmetric_weaves_are_untouched_by_a_repair_of_fit_together(self):
        self.build_weave()
        before = file_sha256(self.weave_path())
        self.add_books({"F": [(20, 30, 40)]})
        self.repair_fit(force=True)
        self.assertEqual(file_sha256(self.weave_path()), before)


@needs_numpy
class FitTogetherStarvedRepairTest(FitCase):
    """One wording band (every summary the same) and a provider links to one theme of a book in a band: the three themes of A can have at most one provider from each
    other book, so some stay under K whatever is added, and the count of them is written by the repair."""

    SPEC = {"A": [(10, 20, 30), (10, 60, 90), (10, 120, 150)], "B": [(10, 40, 70)]}

    def test_the_repair_writes_the_count_of_themes_left_under_K(self):
        self.build_fit()
        old = self.read_fit()
        self.assertGreater(old["meta"]["no_provider"], 0)
        self.add_books({"C": [(10, 100, 5)]})
        self.repair_fit(force=True)
        made = self.read_fit()
        keys, books, S, P, N = self.inputs()
        want = weave.repair_fit_links(keys, books, S, P, N, old["links"], old["meta"]["edges"], old["meta"]["median"], set(), {k for k in keys if k[0] == self.keyed()["C0"][0]})
        self.assertGreater(want["no_provider"], 0)
        self.assertEqual(made["meta"]["no_provider"], want["no_provider"])
        self.assertEqual(made["links"], want["links"])


@needs_numpy
class FitTogetherCommandTest(FitCase):
    def setUp(self):
        super().setUp()
        saved = kbconfig.load()
        saved.update(with_embedding())
        kbconfig.save(saved)

    def kb(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = kbmain.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_build_status_show_and_repair_take_the_kind(self):
        code, out, err = self.kb("theme-links", "build", "--kind", FIT)
        self.assertEqual((code, err, json.loads(out)["generation"]), (0, "", 1))
        self.assertTrue(os.path.isfile(self.fit_path()))
        self.assertFalse(os.path.lexists(self.weave_path()))
        code, out, err = self.kb("theme-links", "status", "--kind", FIT)
        self.assertEqual((code, json.loads(out)["themes_in_weave"]), (0, 12))
        key = self.keyed()["A0"]
        code, out, err = self.kb("theme-links", "show", key[0], key[2], "--kind", FIT)
        self.assertEqual((code, json.loads(out)["weave"]["kind"]), (0, FIT))
        code, out, err = self.kb("theme-links", "repair", "--kind", FIT)
        self.assertNotEqual(code, 0)          # nothing waits

    def test_fit_together_is_one_of_the_kinds(self):
        self.assertIn(FIT, weave.KINDS)
        self.assertEqual(os.path.basename(weave.previous_path_of(self.index_root(), FIT)), "weave-fit-together.previous.sqlite")




class OtherKindsWarnOnlyWhenDueMixin:
    """For a weave of another kind than the first: a file of vectors built after it with nothing waiting is no warning; vectors of another model are a warning that names the
    build command of the kind."""

    def show_kind(self, kind):
        key = sorted(weave.read(weave.path_of(self.index_root(), kind), kind)["themes"], key=lambda t: t["key"])[0]["key"]
        return weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), key[0], key[2], kind=kind)

    def check_kind(self, kind):
        self.assertTrue(stamps_differ(self, kind))
        got = self.show_kind(kind)
        self.assertIsNone(got["warning"])
        self.assertEqual((got["weave"]["kind"], got["weave"]["waiting"], got["weave"]["repair_due"], got["weave"]["full_build_needed"]), (kind, 0, False, False))
        self.assertNotIn("current", got["weave"])
        with closing_sqlite(weave.path_of(self.index_root(), kind)) as conn:
            conn.execute("UPDATE meta SET value = 'another-model:1' WHERE key = 'vectors_model'")
        got = self.show_kind(kind)
        self.assertIn(f"theme-links build --kind {kind}", got["warning"])
        self.assertTrue(got["weave"]["full_build_needed"])

    def check_waiting(self, kind):
        """One book added after the weave: below the share (set to a half) it waits with no warning; at 30 days, and by the real share, a repair of the kind is due."""
        self.add_books({"G": [(5, 5, 5)]})
        added = datetime.datetime.fromisoformat(self.store.read_book(self.books["G"])["added"])
        state = weave.status(self.index_root(), self.mcfg, OnlyReads(self.store), kind=kind)
        self.assertEqual(state["waiting"]["total"], 1)
        with unittest.mock.patch.object(weave, "REPAIR_SHARE", Fraction(1, 2)):
            got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), *self.first_of(kind), kind=kind, now=added + datetime.timedelta(days=1))
            self.assertIsNone(got["warning"])
            self.assertEqual((got["weave"]["waiting"], got["weave"]["repair_due"]), (1, False))
            got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), *self.first_of(kind), kind=kind, now=added + datetime.timedelta(days=30))
            self.assertIn("30 days", got["warning"])
            self.assertIn(f"theme-links repair --kind {kind}", got["warning"])
        got = weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), *self.first_of(kind), kind=kind, now=added + datetime.timedelta(days=1))
        self.assertIn("5 percent", got["warning"])
        self.assertIn(f"theme-links repair --kind {kind}", got["warning"])
        self.assertTrue(got["weave"]["repair_due"])

    def first_of(self, kind):
        key = sorted(weave.read(weave.path_of(self.index_root(), kind), kind)["themes"], key=lambda t: t["key"])[0]["key"]
        return key[0], key[2]


@needs_numpy
class ProblemShowWarnsOnlyWhenDueTest(OtherKindsWarnOnlyWhenDueMixin, ProblemCase):
    def test_the_weave_of_same_problem(self):
        self.build_other()
        self.check_kind(self.OTHER)

    def test_a_waiting_theme_of_same_problem(self):
        self.build_other()
        self.check_waiting(self.OTHER)


@needs_numpy
class FitShowWarnsOnlyWhenDueTest(OtherKindsWarnOnlyWhenDueMixin, FitCase):
    def test_the_weave_of_fit_together(self):
        self.build_fit()
        self.check_kind(FIT)

    def test_a_waiting_theme_of_fit_together(self):
        self.build_fit()
        self.check_waiting(FIT)


@needs_numpy
class FitFilesGoldenTest(FitCase):
    """The file of "fit together", built and then repaired after a book is added, as the code made it before the alike kind was added (plan
    `2026-12-03-link-themes-of-similar-subject-as-a-reference`, Increment B; recorded at commit aaca92c with Increment A's walk change, which does not touch the weave). The keys
    are named by the themes' titles; the time, the version of numpy and what the vectors file was built from are left out."""

    SPEC = fit_grid(5, 4)
    GOLDEN = "1cc89385511f9b9bd1529727f00831462f84fd34decc09ff34c101c83ea95aa8"

    def snapshot(self):
        made = self.read_fit()
        names = {key: name for name, key in self.keyed().items()}
        links = [(names[a], names[b], *rest) for a, b, *rest in made["links"]]
        themes = [(names[t["key"]], t["theme_generation"], t["links"]) for t in made["themes"]]
        meta = {k: v for k, v in made["meta"].items() if k not in ("built", "numpy") and not k.startswith("vectors_")}
        return {"links": links, "themes": themes, "meta": meta}

    def test_the_file_of_fit_together_is_as_it_was(self):
        counts = self.build_fit()
        # the count of the themes by halves came after the hash was recorded (plan 2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has): with every
        # theme of both halves it is all `both`, and the rest of the output is as it was
        self.assertEqual(counts.pop("halves"), {"both": counts["themes_processed"], "provider_only": 0, "needer_only": 0})
        out = {"counts": counts, "built": self.snapshot()}
        self.add_books({"F": [(20, 30, 40), (100, 110, 120)]})
        out["repair"] = weave.repair(self.index_root(), self.mcfg, OnlyReads(self.store), kind=FIT)
        # likewise the count by halves of the repair (Increment B of that plan)
        self.assertEqual(out["repair"].pop("halves"), {"both": out["repair"]["themes_in_weave"], "provider_only": 0, "needer_only": 0})
        out["repaired"] = self.snapshot()
        self.assertEqual((out["repair"]["generation"], out["repair"]["themes_added"]), (2, 2))
        self.assertGreater(len(out["built"]["links"]), 0)
        text = json.dumps(out, sort_keys=True, default=str)
        self.assertEqual(hashlib.sha256(text.encode()).hexdigest(), self.GOLDEN, text[:400])


# --- the weave of "alike" (plan 2026-12-03-link-themes-of-similar-subject-as-a-reference, Increment B)

ALIKE = "alike"


class AlikeCase(WeaveCase):
    """As `WeaveCase`, over twenty themes in five books; the weave of alike reads only their summary vectors."""

    SPEC = grid(5, 4)

    def build_alike(self, **kw):
        return weave.build(self.index_root(), self.mcfg, kind=ALIKE, **kw)

    def alike_path(self):
        return weave.path_of(self.index_root(), ALIKE)

    def read_alike(self):
        return weave.read(self.alike_path(), kind=ALIKE)

    def inputs(self):
        keyed = self.keyed()
        spec = {f"{b}{i}": pair for b, themes in self.SPEC.items() for i, pair in enumerate(themes)}
        by_key = {k: n for n, k in keyed.items()}
        keys = sorted(keyed.values())
        return keys, [k[0] for k in keys], [as_stored(deg4(spec[by_key[k]][0])) for k in keys]

    def expected_alike(self, **kw):
        keys, books, summaries = self.inputs()
        return weave.select(keys, books, summaries, summaries, **kw)

    def status(self, **kw):
        return weave.status(self.index_root(), self.mcfg, OnlyReads(self.store), kind=ALIKE, **kw)

    def repair(self, **kw):
        return weave.repair(self.index_root(), self.mcfg, OnlyReads(self.store), kind=ALIKE, **kw)

    def show(self, name, **kw):
        book, version, theme_id = self.keyed()[name]
        return weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), book, theme_id, kind=ALIKE, **kw)


@needs_numpy
class AlikeBuildTest(AlikeCase):
    def test_a_build_makes_the_file_of_the_kind_with_the_links_of_the_selection_over_the_summaries(self):
        counts = self.build_alike()
        want = self.expected_alike()
        self.assertGreater(len(want["links"]), 0)
        got = self.read_alike()
        self.assertEqual(got["links"], want["links"])
        self.assertTrue(all(len(link) == 5 for link in got["links"]))
        meta = got["meta"]
        self.assertEqual((meta["kind"], meta["generation"], meta["slots"], meta["top"], meta["bands"]), (ALIKE, 1, 3, 300, 4))
        self.assertEqual((meta["edges"], meta["median"], meta["pairs"]), (want["edges"], want["median"], want["pairs"]))
        self.assertEqual((counts["links"], counts["themes_in_vectors_file"], counts["themes_processed"], counts["left_out"]), (len(want["links"]), 20, 20, 0))
        self.assertEqual(os.path.basename(self.alike_path()), "weave-alike.sqlite")
        for kind in ("same-mechanism", "same-problem", "fit-together"):
            self.assertFalse(os.path.lexists(weave.path_of(self.index_root(), kind)), kind)

    def test_every_link_is_above_the_median_in_one_of_the_two_nearest_bands_and_its_closeness_is_its_wording(self):
        self.build_alike()
        made = self.read_alike()
        edges, median = made["meta"]["edges"], made["meta"]["median"]
        self.assertEqual(median, edges[1])                                       # the floor is the edge between the second and the third band
        keys, books, summaries = self.inputs()
        by = {k: i for i, k in enumerate(keys)}
        per_band, books_in_band = {}, set()
        for a, b, c, w, band in made["links"]:
            self.assertNotEqual(a[0], b[0])
            self.assertEqual(c, w)
            self.assertEqual(c, closeness(unit(summaries[by[a]]), unit(summaries[by[b]])))
            self.assertGreater(c, median)
            self.assertIn(band, (2, 3))
            self.assertEqual(band, sum(1 for e in edges if w >= e))
            for x, y in ((a, b), (b, a)):
                per_band[(x, band)] = per_band.get((x, band), 0) + 1
                self.assertLessEqual(per_band[(x, band)], 3)
                self.assertNotIn((x, band, y[0]), books_in_band)
                books_in_band.add((x, band, y[0]))

    def test_the_counts_say_the_farthest_band_is_empty_for_every_theme_and_the_selection_without_the_floor_still_runs(self):
        counts = self.build_alike()
        self.assertEqual(counts["no_link_in_farthest_band"], counts["themes_processed"])
        self.assertEqual(counts["links_without_floor"], len(self.expected_alike(use_floor=False)["links"]))
        self.assertGreater(counts["links_without_floor"], counts["links"])

    def test_the_file_records_only_the_hash_of_the_summary(self):
        self.assertEqual(weave._theme_columns(ALIKE), ["book_id", "version_id", "theme_id", "theme_generation", "summary_sha256", "links"])
        self.assertEqual(weave._link_columns(ALIKE), ["a_book", "a_version", "a_theme", "b_book", "b_version", "b_theme", "closeness", "wording", "band"])
        self.build_alike()
        rows = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in self.themes_read()}
        for t in self.read_alike()["themes"]:
            self.assertEqual(t["summary_sha256"], rows[t["key"]]["hashes"]["summary"])

    def test_a_theme_with_no_usable_summary_vector_is_left_out_and_counted_and_a_blank_method_does_not_matter(self):
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            conn.execute("UPDATE vectors SET text_sha256 = ? WHERE rowid = (SELECT rowid FROM vectors WHERE field = 'summary' LIMIT 1)", ("0" * 64,))
            conn.execute("DELETE FROM vectors WHERE rowid IN (SELECT rowid FROM vectors WHERE field = 'method' LIMIT 3)")
        counts = self.build_alike()
        self.assertEqual((counts["left_out"], counts["left_out_reasons"], counts["themes_processed"]), (1, {"no_text": 0, "no_usable_vector": 1}, 19))
        in_weave = {t["key"] for t in self.read_alike()["themes"]}
        left = [k for k in self.keyed().values() if k not in in_weave]
        with self.assertRaises(KbError) as caught:
            weave.show(self.index_root(), self.mcfg, OnlyReads(self.store), left[0][0], left[0][2], kind=ALIKE)
        message = str(caught.exception)
        self.assertIn("it has no usable summary vector (", message)
        self.assertNotIn("method", message)

    def test_a_file_of_alike_is_read_only_as_alike(self):
        self.build_alike()
        self.assertEqual(self.read_alike()["meta"]["kind"], ALIKE)
        for kind in ("same-mechanism", "same-problem", "fit-together"):
            with self.subTest(read_as=kind), self.assertRaises(KbError):
                weave.read(self.alike_path(), kind=kind)
        self.build_weave()
        with self.assertRaises(KbError):
            weave.read(self.weave_path(), kind=ALIKE)


@needs_numpy
class AlikeRepairTest(AlikeCase):
    def setUp(self):
        super().setUp()
        self.build_alike()

    def test_a_book_that_came_after_the_weave_is_added_by_the_rule_of_the_symmetric_weaves(self):
        old, before = self.read_alike(), file_sha256(self.alike_path())
        old_names = set(self.keyed())
        self.add_books({"F": [(20, 30), (100, 110)]})
        state = self.status()
        self.assertEqual((state["waiting"]["new"], state["repair_due"]), (2, True))
        self.assertIn("theme-links repair --kind alike", state["next"])
        counts = self.repair()
        got = self.read_alike()
        keys, books, summaries = self.inputs()
        keyed = self.keyed()
        want = weave.repair_links(keys, books, summaries, summaries, old["links"], old["meta"]["edges"], old["meta"]["median"], set(),
                                  {keyed[n] for n in set(keyed) - old_names}, slots=old["meta"]["slots"], top=old["meta"]["top"])
        self.assertEqual(got["links"], want["links"])
        self.assertTrue(all(len(link) == 5 and link[2] == link[3] for link in got["links"]))
        for key in ("edges", "median", "slots", "top", "bands", "kind"):
            self.assertEqual(got["meta"][key], old["meta"][key], key)
        self.assertEqual((counts["generation"], counts["themes_added"], counts["themes_in_weave"]), (2, 2, 22))
        self.assertEqual(file_sha256(weave.previous_path_of(self.index_root(), ALIKE)), before)
        self.assertEqual(self.status()["waiting"]["total"], 0)

    def test_a_theme_that_is_gone_is_dropped_with_its_links_by_the_rule_of_the_symmetric_weaves(self):
        old = self.read_alike()
        linked = [a for a, b, *_ in old["links"]]
        gone = linked[0]                                                          # one theme with a link: 5 percent of the weave, so a repair and not a full build
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            conn.execute("DELETE FROM vectors WHERE book_id = ? AND version_id = ? AND theme_id = ?", gone)
            conn.execute("DELETE FROM themes WHERE book_id = ? AND version_id = ? AND theme_id = ?", gone)
        state = self.status()
        self.assertEqual((state["gone"], state["full_build_needed"]), (1, False))
        counts = self.repair(force=True)
        got = self.read_alike()
        keys, books, summaries = self.inputs()
        idx = [i for i, k in enumerate(keys) if k != gone]
        want = weave.repair_links([keys[i] for i in idx], [books[i] for i in idx], [summaries[i] for i in idx], [summaries[i] for i in idx], old["links"],
                                  old["meta"]["edges"], old["meta"]["median"], {gone}, set(), slots=old["meta"]["slots"], top=old["meta"]["top"])
        self.assertEqual(got["links"], want["links"])
        self.assertFalse(any(gone in (a, b) for a, b, *_ in got["links"]))
        self.assertEqual((counts["themes_gone"], counts["themes_in_weave"]), (1, 19))
        self.assertNotIn(gone, {t["key"] for t in got["themes"]})

    def test_a_changed_method_text_is_not_a_change_of_a_theme_of_alike(self):
        first = self.keyed()["A0"]
        with closing_sqlite(themevectors.path_of(self.index_root())) as conn:
            made = json.loads(conn.execute("SELECT theme FROM themes WHERE book_id = ? AND theme_id = ?", (first[0], first[2])).fetchone()[0])
            made["neutral"]["method"]["text"] = "a different method of the same theme"
            hashes = {name: themevectors.sha256(text) for name, text in themevectors.texts_of(made).items()}
            conn.execute("UPDATE themes SET theme = ?, hashes = ? WHERE book_id = ? AND theme_id = ?", (json.dumps(made), json.dumps(hashes), first[0], first[2]))
        self.assertEqual(self.status()["waiting"]["changed"], 0)


@needs_numpy
class AlikeShowTest(AlikeCase):
    def setUp(self):
        super().setUp()
        self.build_alike()

    def test_the_links_of_a_theme_are_shown_with_the_summaries_of_both_themes_and_what_alike_means(self):
        links = self.read_alike()["links"]
        keyed = self.keyed()
        name = max(keyed, key=lambda n: sum(1 for l in links if keyed[n] in l[:2]))
        want = [l for l in links if keyed[name] in l[:2]]
        self.assertGreater(len(want), 0)
        got = self.show(name)
        self.assertEqual((got["weave"]["kind"], got["weave"]["about"], got["links"]), (ALIKE, weave.ABOUT_ALIKE, len(want)))
        self.assertIn("summar", got["weave"]["about"])
        self.assertNotIn("method", got["weave"]["about"])
        self.assertNotIn("not walked", got["weave"]["about"])                  # walked on request, one step (plan `2026-12-03-let-an-agent-walk-the-alike-weave-on-request`)
        self.assertIn("one step", got["weave"]["about"])
        self.assertEqual(got["theme"]["excerpt_field"], "summary")
        self.assertNotIn("method", got["theme"])
        shown = [link for band in got["bands"] for link in band["links"]]
        self.assertEqual(len(shown), len(want))
        self.assertEqual({band["band"] for band in got["bands"] if band["links"]} - {2, 3}, set())
        for link in shown:
            self.assertEqual(link["matched"], {"this": "summary", "other": "summary"})
            self.assertEqual(link["theme"]["excerpt_field"], "summary")
            self.assertEqual(link["closeness"], link["wording_closeness"])
            self.assertEqual(link["kind"], ALIKE)
            for key in ("method", "method_closeness", "direction", "given", "provides", "needs"):
                self.assertNotIn(key, link)


@needs_numpy
class AlikeCommandTest(AlikeCase):
    def setUp(self):
        super().setUp()
        saved = kbconfig.load()
        saved.update(with_embedding())
        kbconfig.save(saved)

    def kb(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with unittest.mock.patch.object(models, "embed", side_effect=AssertionError("a model was called")), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = kbmain.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_build_status_show_and_repair_take_the_kind_and_write_only_its_file(self):
        code, out, err = self.kb("theme-links", "build", "--kind", ALIKE)
        self.assertEqual((code, err, json.loads(out)["generation"]), (0, "", 1))
        self.assertFalse(os.path.lexists(self.weave_path()))
        code, out, err = self.kb("theme-links", "status", "--kind", ALIKE)
        self.assertEqual((code, json.loads(out)["themes_in_weave"]), (0, 20))
        key = self.keyed()["A0"]
        code, out, err = self.kb("theme-links", "show", key[0], key[2], "--kind", ALIKE)
        self.assertEqual((code, json.loads(out)["weave"]["kind"]), (0, ALIKE))
        self.add_books({"F": [(20, 30), (100, 110)]})
        code, out, err = self.kb("theme-links", "repair", "--kind", ALIKE)
        self.assertEqual((code, json.loads(out)["generation"]), (0, 2))

    def test_the_help_names_the_fourth_kind(self):
        code, out, err = self.kb("--help")                                    # the help of the theme-links command shows in the list of commands
        self.assertEqual(code, 0)
        flat = " ".join(out.split())
        self.assertIn("alike", flat)
        self.assertNotIn("not walked", flat)
        self.assertIn("walked only on request and one step", flat)


if __name__ == "__main__":
    unittest.main()
