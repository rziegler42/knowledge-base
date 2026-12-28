"""The links of a weave of "same mechanism": which links a theme keeps (`docs/specs/weave.md`, "Keeping the graph sparse without losing novelty"; the plan
`2026-11-13-link-themes-that-work-the-same-way`). The selection (`select`, `exact_ranks`, `exact_quantiles`) is pure functions of vectors and reads no file;
the file of the weave, its checked reading and its build (`build`, `read`) follow it. There are four kinds of weave (`KINDS`): the three that are walked
across fields (same mechanism, same problem, fit together) and alike, the reference of similar subject; the idle window repairs the three walked weaves before alike.

The rule, as the owner agreed it:

  * A link joins two themes of different books. Links are two-way and counted once.
  * The closeness of two themes is the dot product of their unit vectors, worked out in double precision and kept as an integer in billionths (rounded half to even), so
    that the same pair gives the same number whatever the block it was worked out in (a product within about 1e-16 of a half billionth is the one case where it could not).
  * Every pair of themes of different books falls in one of four bands of wording distance: the quarters of the closeness of their summary vectors, with the edges at the
    25th, 50th and 75th percentile of all such pairs (band 0 is the farthest in wording, band 3 the nearest).
  * The floor: a link is kept only if the closeness of the method vectors is greater than the median of all such pairs. A pair exactly at the median is not linked.
  * The slot rule: each theme has `slots` (3) in each band, so at most 12 links; a link takes one slot at each end; a theme links to at most one theme of one book in a band;
    links are taken from the strongest closeness down, a tie going to the keys of the themes. A pair exactly on an edge is in the band above it.
  * A bound that the plan and the spec do not state: each theme puts forward only its `top` (300) closest partners in each band, so that memory grows with the number of
    themes and not with its square. A theme whose candidates in a band are all taken, or all of books it already links to in that band, gets no further link there even if
    other partners are free. The rule without the cut is `top` at least the number of themes. How often the cut changes a result is for the real library to say.

The median and the edges are exact (the value at the rank, by linear interpolation between the two nearest values, as `numpy.median` and `numpy.quantile` give it), found in
memory that does not depend on how the values are spread: a radix selection over the blocks. One pass counts the values in 65,536 bins of the top 16 of their 31 bits, and a
second counts the next 15 bits of the bins that hold the ranks, so a rank is pinned to one integer in two passes and equal values are only counts.

numpy is imported where it is needed and not at the top, so that the commands that do not build a weave run without it."""
import fcntl
import json
import math
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import time
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path

from . import KbError, catalog, ids, models, themevectors, vectors

INDEX_FILE = "weave-same-mechanism.sqlite"
PREVIOUS_FILE = "weave-same-mechanism.previous.sqlite"   # the generation before, kept as it was
LOCK_FILE = "weave.lock"
BUILD_PREFIX = ".weave-build-"       # the folders in which a build is made; a killed build leaves one, and the next removes it
FORMAT = 1
KIND = "same-mechanism"          # the kind that every caller gets when it names none
KINDS = ("same-mechanism", "same-problem", "fit-together", "alike")   # the kinds of weave, a fixed list: the name of a kind never comes from outside it. Alike is last,
                                 # so that the idle window, which repairs the kinds in this order, repairs the walked weaves first
PROBLEM = "same-problem"
FIT = "fit-together"             # the one kind whose links have a direction: from the theme that provides to the theme that needs
ALIKE = "alike"                  # the reference weave of similar subject: its closeness is the summary closeness, which is also the wording that cuts the bands; walked only on request, one step
_FILES = {"same-mechanism": (INDEX_FILE, PREVIOUS_FILE),
          "same-problem": ("weave-same-problem.sqlite", "weave-same-problem.previous.sqlite"),
          "fit-together": ("weave-fit-together.sqlite", "weave-fit-together.previous.sqlite"),
          "alike": ("weave-alike.sqlite", "weave-alike.previous.sqlite")}
COMMAND = "python3 -m kb theme-links build"
BANDS = 4
SLOTS = 3
TOP = 300
BLOCK = 256
CHUNK = 1 << 16          # the candidates of "fit together" turned into Python values at a time, not all at once (plan 2026-12-04-hold-the-candidates-of-fit-together-in-less-memory)
SCALE = 10 ** 9          # a closeness is an integer in billionths
_LOW_BITS = 15           # a value is shifted to 0 to 2e9, which is below 2**31: 16 top bits and 15 low bits
_TOP_BINS = 1 << 16
_LOW_BINS = 1 << _LOW_BITS
_INSTALL = ("numpy is needed to build a weave and it is not installed here: install it from the pinned list with "
            "`engine/.venv/bin/python -m pip install --require-hashes --no-deps -r engine/requirements.lock` and run the command with `engine/.venv/bin/python`")


def _np():
    try:
        import numpy
    except ImportError:
        raise KbError(_INSTALL) from None
    return numpy


def _unsigned(np, values):
    """The values of one block (integers in billionths from -1e9 to 1e9) shifted to 0 to 2e9, or a refusal."""
    arr = np.asarray(values)
    if arr.dtype.kind not in "iu":
        raise KbError("the values to select from are not integers")
    if arr.size and (int(arr.min()) < -SCALE or int(arr.max()) > SCALE):
        raise KbError("a value is outside the closeness of two unit vectors")
    return arr.astype(np.int64) + SCALE


def _first_pass(np, passes):
    counts = np.zeros(_TOP_BINS, dtype=np.int64)
    for block in passes():
        counts += np.bincount(_unsigned(np, block) >> _LOW_BITS, minlength=_TOP_BINS)
    return counts


def _second_pass(np, passes, counts, ranks):
    cum = np.cumsum(counts)
    total = int(cum[-1])
    where = []
    for r in ranks:
        if type(r) is not int or not 0 <= r < total:
            raise KbError(f"a rank must be a whole number from 0 to {total - 1}")
        top = int(np.searchsorted(cum, r, side="right"))
        where.append((top, r - int(cum[top] - counts[top])))
    needed = sorted({top for top, _ in where})
    lut = np.full(_TOP_BINS, -1, dtype=np.int64)
    lut[needed] = np.arange(len(needed))
    acc = np.zeros(len(needed) * _LOW_BINS, dtype=np.int64)
    for block in passes():
        u = _unsigned(np, block)
        slot = lut[u >> _LOW_BITS]
        hit = slot >= 0
        if hit.any():
            acc += np.bincount(slot[hit] * _LOW_BINS + (u[hit] & (_LOW_BINS - 1)), minlength=len(acc))
    out = []
    for top, inner in where:
        row = np.cumsum(acc[needed.index(top) * _LOW_BINS:(needed.index(top) + 1) * _LOW_BINS])
        low = int(np.searchsorted(row, inner, side="right"))
        out.append(((top << _LOW_BITS) | low) - SCALE)
    return out


def exact_ranks(passes, ranks):
    """The values at the given ranks (0 is the least) of all the values that `passes()` yields, a block at a time, each pass the same blocks in the same order. The values are
    integers in billionths from -1e9 to 1e9. Two passes, and memory fixed by the bins whatever the values are."""
    np = _np()
    ranks = list(ranks)
    return _second_pass(np, passes, _first_pass(np, passes), ranks)


def _lerp(a, b, t):
    """numpy's linear interpolation, in its own arithmetic."""
    diff = b - a
    result = a + diff * t
    if t >= 0.5:
        result = b - diff * (1 - t)
    return result


def exact_quantiles(passes, qs):
    """The values at the quantiles qs (0 to 1) of all the values that `passes()` yields, by linear interpolation between the two nearest, as `numpy.quantile` gives them (a list
    of floats in billionths), or `None` when there are no values."""
    np = _np()
    qs = list(qs)
    for q in qs:
        if isinstance(q, bool) or not isinstance(q, (int, float)) or not 0 <= q <= 1:
            raise KbError("a quantile must be a number from 0 to 1")
    counts = _first_pass(np, passes)
    total = int(counts.sum())
    if total == 0:
        return None
    spots = []
    for q in qs:
        pos = (total - 1) * q
        lo = int(math.floor(pos))
        hi = min(lo + 1, total - 1)
        if lo >= total - 1:
            lo = hi = total - 1
        spots.append((lo, hi, pos - lo))
    wanted = sorted({r for lo, hi, _ in spots for r in (lo, hi)})
    value = dict(zip(wanted, _second_pass(np, passes, counts, wanted)))
    return [float(_lerp(np.float64(value[lo]), np.float64(value[hi]), t)) for lo, hi, t in spots]


def _whole(value, name, least=1):
    if type(value) is not int or value < least:
        raise KbError(f"{name} must be a whole number of at least {least}")
    return value


def _prepare(np, keys, books, summaries, methods, extras=None):
    """The usable themes in the order of their keys, as unit vectors, and the keys of those left out (no vector, a vector that has no length or is not finite). With `extras`
    (a third vector for each theme, which a link carries and which decides nothing) `rows_x` holds the third of each usable theme, or `None` for a theme whose third is
    missing or not usable: such a theme is not left out for it (plan `2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem`); without `extras` `rows_x`
    is empty."""
    if not (len(keys) == len(books) == len(summaries) == len(methods)) or (extras is not None and len(extras) != len(keys)):
        raise KbError("the keys, the books and the vectors must be of the same number")
    try:
        if len(set(keys)) != len(keys):
            raise KbError("two themes have the same key")
        order = sorted(range(len(keys)), key=lambda i: keys[i])
    except TypeError:
        raise KbError("the keys of the themes cannot be put in an order") from None
    kept, left_out, rows_s, rows_m, rows_x = [], [], [], [], []
    for i in order:
        pair = []
        for vector in (summaries[i], methods[i]):
            if vector is None:
                pair = None
                break
            try:
                arr = np.asarray(vector, dtype=np.float64)
            except (TypeError, ValueError):
                pair = None
                break
            if arr.ndim != 1 or not arr.size or not np.isfinite(arr).all():
                pair = None
                break
            largest = float(np.abs(arr).max())       # scaled by it first, so that entries near 1e200 or 1e-200 do not overflow or vanish in the length
            if not largest > 0:
                pair = None
                break
            scaled = arr / largest
            pair.append(scaled / float(np.sqrt((scaled * scaled).sum())))
        if pair is None:
            left_out.append(keys[i])
        else:
            kept.append(i)
            rows_s.append(pair[0])
            rows_m.append(pair[1])
            if extras is not None:
                rows_x.append(_unit(np, extras[i]))
    if len({len(r) for r in rows_s} | {len(r) for r in rows_m} | {len(r) for r in rows_x if r is not None}) > 1:
        raise KbError("the vectors are not all of one length")
    return kept, order, left_out, rows_s, rows_m, rows_x


NO_THIRD = 10 * SCALE    # what `_candidates` gives for the third closeness of a pair with an end that has no third vector: outside every closeness, and made `None` in a link


def _thirds(np, rows_x, width):
    """The third vectors as a matrix, a row of zeros for a theme that has none, and a mask of the themes that have one."""
    has = np.array([r is not None for r in rows_x], dtype=bool)
    return np.stack([r if r is not None else np.zeros(width) for r in rows_x]), has


def _third_of(value):
    """The third closeness of a link as a link carries it: `None` where an end has no third vector."""
    return None if value == NO_THIRD else value


def _unit(np, vector):
    """`vector` as a unit vector in double precision, or `None` if it is missing, not a flat list of numbers, has no length or is not finite (as `_prepare` takes a vector)."""
    if vector is None:
        return None
    try:
        arr = np.asarray(vector, dtype=np.float64)
    except (TypeError, ValueError):
        return None
    if arr.ndim != 1 or not arr.size or not np.isfinite(arr).all():
        return None
    largest = float(np.abs(arr).max())
    if not largest > 0:
        return None
    scaled = arr / largest
    return scaled / float(np.sqrt((scaled * scaled).sum()))


def _prepare_fit(np, keys, books, summaries, provides, needs):
    """`_prepare` for "fit together", by halves (the plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`): a theme with a usable summary and a
    usable provides vector is a provider, one with a usable summary and a usable needs vector a needer, one with both is both; a theme with no usable summary, or with neither
    half, is left out. The half a theme does not have is a row of zeros, which no link reads: `can_p` and `can_n` (arrays of booleans, one for each kept theme) say which
    themes may provide and which may need. Returns `(kept, order, left_out, S, P, N, can_p, can_n)`, `S`, `P` and `N` the matrices of the kept themes' summary, provides
    and needs rows (the vectors are held once: no list of rows is kept beside them)."""
    if not (len(keys) == len(books) == len(summaries) == len(provides) == len(needs)):
        raise KbError("the keys, the books and the vectors must be of the same number")
    try:
        if len(set(keys)) != len(keys):
            raise KbError("two themes have the same key")
        order = sorted(range(len(keys)), key=lambda i: keys[i])
    except TypeError:
        raise KbError("the keys of the themes cannot be put in an order") from None
    kept, left_out, rows_s, halves, roles = [], [], [], [], []
    for i in order:
        s, p, n = _unit(np, summaries[i]), _unit(np, provides[i]), _unit(np, needs[i])
        if s is None or (p is None and n is None):
            left_out.append(keys[i])
            continue
        kept.append(i)
        rows_s.append(s)
        halves.append((p, n))
        roles.append((p is not None, n is not None))
    lengths = {len(r) for r in rows_s} | {len(h) for pair in halves for h in pair if h is not None}
    if len(lengths) > 1:
        raise KbError("the vectors are not all of one length")
    width = lengths.pop() if lengths else 0
    S, P, N = (np.zeros((len(kept), width), dtype=np.float64) for _ in range(3))
    for i in range(len(kept)):          # each row copied into its matrix and let go at once, so that the vectors are not held twice
        S[i] = rows_s[i]
        p, n = halves[i]
        if p is not None:
            P[i] = p
        if n is not None:
            N[i] = n
        rows_s[i] = halves[i] = None
    can_p = np.array([r[0] for r in roles], dtype=bool)
    can_n = np.array([r[1] for r in roles], dtype=bool)
    return kept, order, left_out, S, P, N, can_p, can_n


def _fit_pairs(np, book, can_p, can_n):
    """The number of ordered pairs of a provider and a needer of different books (a theme of both halves counts on each side): the pairs the floor of strength is taken over."""
    if not len(book):
        return 0
    providers = np.bincount(book[can_p], minlength=int(book.max()) + 1)
    needers = np.bincount(book[can_n], minlength=int(book.max()) + 1)
    return int(providers.sum()) * int(needers.sum()) - int((providers * needers).sum())



def _closeness_of_rows(np, A, rows):
    """The closeness, in billionths, of each theme of `rows` (indexes) to every theme."""
    return np.clip(np.rint((A[rows] @ A.T) * SCALE), -SCALE, SCALE).astype(np.int64)


def _candidates(np, S, M, book, sources, edges, floor, top, block, X=None, HX=None):
    """The pairs that the themes `sources` (indexes, in order) put forward: each puts forward its `top` closest partners in each band, of other books and, if `floor` is
    not `None`, above it, the closest first and a tie to the lower index. Returns `(a, b, closeness, wording, band)` as arrays, a pair once, a before b. With `X` (the third
    vectors, and `HX` the mask of the themes that have one) it returns a sixth array, the closeness of the third vectors of each pair, which decides nothing, and `NO_THIRD`
    for a pair with an end that has no third vector."""
    found = ([], [], [], [], [], [])
    with_x = X is not None
    n = len(book)
    sources = np.asarray(sources, dtype=np.int64)
    for start in range(0, len(sources), block):
        rows = sources[start:start + block]
        cm, cs = _closeness_of_rows(np, M, rows), _closeness_of_rows(np, S, rows)
        band = np.digitize(cs, edges)
        for r, i in enumerate(rows.tolist()):
            row_cm = cm[r]
            allowed = book != book[i]
            if floor is not None:
                allowed = allowed & (row_cm > floor)
            for b in range(BANDS):
                idx = np.nonzero(allowed & (band[r] == b))[0]
                if not len(idx):
                    continue
                idx = idx[np.lexsort((idx, -row_cm[idx]))[:top]]
                found[0].append(np.minimum(idx, i))
                found[1].append(np.maximum(idx, i))
                found[2].append(row_cm[idx])
                found[3].append(cs[r][idx])
                found[4].append(np.full(len(idx), b, dtype=np.int64))
                if with_x:
                    third = np.clip(np.rint((X[idx] @ X[i]) * SCALE), -SCALE, SCALE).astype(np.int64)
                    if HX is not None:
                        third = np.where(HX[idx] & HX[i], third, NO_THIRD)
                    found[5].append(third)
    if not found[0]:
        empty = np.zeros(0, dtype=np.int64)
        return (empty,) * (6 if with_x else 5)
    a, b = np.concatenate(found[0]), np.concatenate(found[1])
    m, s, bd = np.concatenate(found[2]), np.concatenate(found[3]), np.concatenate(found[4])
    _, first = np.unique(a * n + b, return_index=True)      # a pair put forward from both ends is one
    if with_x:
        return a[first], b[first], m[first], s[first], bd[first], np.concatenate(found[5])[first]
    return a[first], b[first], m[first], s[first], bd[first]


def select(keys, books, summaries, methods, slots=SLOTS, top=TOP, block=BLOCK, use_floor=True, extras=None):
    """The links of the weave of "same mechanism" for the themes `keys` (each theme has a key that can be put in an order, a book, a summary vector and a method vector; a
    theme with a missing, zero or not finite vector is left out and named). Returns `{"links", "edges", "median", "pairs", "left_out", "slots", "top"}`: `links` is a list of
    `(key_a, key_b, closeness, wording, band)`, key_a before key_b, strongest first and then by the keys, the closeness of the method vectors and the wording distance (the
    closeness of the summary vectors) in billionths, `edges` the three edges of the bands and `median` the floor (both `None` when no two themes of different books are left),
    `pairs` the number of pairs of themes of different books. With `use_floor` false the floor is not applied, for the comparison of what it removes.
    **`methods` is the vector that decides the closeness of a link, whatever the weave calls it** (`select_same_problem` gives the problem vectors there). With `extras` (a third
    vector for each theme) each link is a row of six: the closeness of the third vectors of its two themes, in billionths, comes last, and decides nothing (not the floor,
    not the order, not the slots); it is `None` when an end has no usable third vector, and such a theme is not left out for it but named in `without_extra`. Without
    `extras` the rows are of five, as they always were."""
    slots, top, block = _whole(slots, "the number of slots"), _whole(top, "the number of candidates"), _whole(block, "the size of a block")
    np = _np()
    kept, order, left_out, rows_s, rows_m, rows_x = _prepare(np, keys, books, summaries, methods, extras)
    n = len(kept)
    result = {"links": [], "edges": None, "median": None, "pairs": 0, "left_out": left_out, "slots": slots, "top": top,
              "without_extra": [keys[i] for i, x in zip(kept, rows_x) if x is None]}
    if n < 2:
        return result
    K = [keys[i] for i in kept]
    ids = {}
    try:
        book = np.array([ids.setdefault(books[i], len(ids)) for i in kept], dtype=np.int64)
    except TypeError:
        raise KbError("the books of the themes must be values that can be compared for equality, such as text") from None
    S, M = np.stack(rows_s), np.stack(rows_m)
    per_book = np.bincount(book)
    result["pairs"] = pairs = (n * n - int((per_book * per_book).sum())) // 2
    if pairs == 0:
        return result
    cols = np.arange(n)

    def closeness(A, start, stop):
        return np.clip(np.rint((A[start:stop] @ A.T) * SCALE), -SCALE, SCALE).astype(np.int64)

    def pair_values(A):
        def passes():
            for start in range(0, n, block):
                stop = min(start + block, n)
                eligible = (cols[None, :] > np.arange(start, stop)[:, None]) & (book[start:stop, None] != book[None, :])
                yield closeness(A, start, stop)[eligible]
        return passes

    edges = exact_quantiles(pair_values(S), (0.25, 0.5, 0.75))
    median = exact_quantiles(pair_values(M), (0.5,))[0]
    result["edges"], result["median"] = edges, median
    floor = median if use_floor else None
    X, HX = _thirds(np, rows_x, S.shape[1]) if extras is not None else (None, None)
    found = _candidates(np, S, M, book, np.arange(n), edges, floor, top, block, X=X, HX=HX)
    a, b, m, s, bd = found[:5]
    if not len(a):
        return result
    strongest = np.lexsort((b, a, -m))
    third = [_third_of(v) for v in found[5][strongest].tolist()] if extras is not None else [None] * len(strongest)
    count = [[0] * BANDS for _ in range(n)]
    taken = set()
    links = []
    for x, y, closer, wording, where, carried in zip(a[strongest].tolist(), b[strongest].tolist(), m[strongest].tolist(), s[strongest].tolist(), bd[strongest].tolist(), third):
        bx, by = int(book[x]), int(book[y])
        if count[x][where] >= slots or count[y][where] >= slots or (x, where, by) in taken or (y, where, bx) in taken:
            continue
        count[x][where] += 1
        count[y][where] += 1
        taken.add((x, where, by))
        taken.add((y, where, bx))
        links.append((K[x], K[y], closer, wording, where) + ((carried,) if extras is not None else ()))
    result["links"] = links
    return result


def select_same_problem(keys, books, summaries, problems, methods, slots=SLOTS, top=TOP, block=BLOCK, use_floor=True):
    """The links of the weave of "same problem": the rule of `select` with the problem vectors of the themes as the vectors that decide the closeness (and the floor), the
    summary vectors for the bands as before, and the closeness of the method vectors of the two themes carried on each link as a number and nothing else. Rows of six:
    `(key_a, key_b, problem closeness, wording, band, method closeness)`. A theme missing its summary or its problem vector is left out and named; a theme with no usable
    method vector is kept, named in `without_extra`, and its links carry `None` for the method closeness."""
    return select(keys, books, summaries, problems, slots=slots, top=top, block=block, use_floor=use_floor, extras=methods)


# --- the weave of "fit together": a link has a direction (plan `2026-12-02-link-what-one-theme-provides-to-what-another-needs`)
#
# Everything here is its own code and not a mode of `select`, because every piece of the symmetric selection assumes one matrix and unordered pairs (a pair is put in key
# order, put forward once from both ends, and counted over `cols > rows`). Only what has no idea of order is shared: `exact_ranks` / `exact_quantiles`, and `_prepare` for
# the repair (the build takes the themes by halves with `_prepare_fit`; plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`).

def _closeness_between(np, A, B, rows):
    """The closeness, in billionths, of each row `rows` (indexes) of `A` to every row of `B`."""
    return np.clip(np.rint((A[rows] @ B.T) * SCALE), -SCALE, SCALE).astype(np.int64)


def _unordered_passes(np, S, book, block):
    """The blocks of the closeness of `S` over the unordered pairs of themes of different books (for the band edges of the summary closeness, which is the same both ways)."""
    n = len(book)
    cols = np.arange(n)

    def passes():
        for start in range(0, n, block):
            stop = min(start + block, n)
            eligible = (cols[None, :] > np.arange(start, stop)[:, None]) & (book[start:stop, None] != book[None, :])
            yield _closeness_between(np, S, S, np.arange(start, stop))[eligible]
    return passes


def _roles(np, n, can_p, can_n):
    """The masks of the themes that may provide and that may need: every theme, when the caller names none."""
    every = np.ones(n, dtype=bool)
    return (every if can_p is None else np.asarray(can_p, dtype=bool)), (every if can_n is None else np.asarray(can_n, dtype=bool))


def _ordered_passes(np, P, N, book, block, can_p=None, can_n=None):
    """The blocks of provides·needs over the ordered pairs of a provider and a needer of different books (`can_p` and `can_n` say which themes are which; every theme is both
    when they are not given)."""
    n = len(book)
    can_p, can_n = _roles(np, n, can_p, can_n)

    def passes():
        for start in range(0, n, block):
            stop = min(start + block, n)
            eligible = (book[start:stop, None] != book[None, :]) & can_p[start:stop, None] & can_n[None, :]
            yield _closeness_between(np, P, N, np.arange(start, stop))[eligible]
    return passes


def _directional_candidates(np, S, P, N, book, edges, floor, top, block, providers=None, needers=None, can_p=None, can_n=None):
    """The ordered pairs (provider, needer) put forward: each theme of `providers` (indexes, in order) puts forward its `top` closest needers in each band, and each theme of
    `needers` its `top` closest providers in each band, of other books and above `floor` if it is not `None`, the closest first and a tie to the lower index. A pair put forward
    from both ends is one, in its own direction, with the value its provider worked out. Only a theme that may provide (`can_p`) is a provider and only one that may need
    (`can_n`) a needer, at either end: a theme of `providers` that may not provide, or of `needers` that may not need, puts nothing forward. Returns `(a, b, closeness,
    wording, band)` as arrays, `a` the provider: the indexes, closeness and wording 32-bit, the band 8-bit."""
    n = len(book)
    can_p, can_n = _roles(np, n, can_p, can_n)
    providers = np.nonzero(can_p)[0].astype(np.int64) if providers is None else np.asarray(providers, dtype=np.int64)
    needers = np.nonzero(can_n)[0].astype(np.int64) if needers is None else np.asarray(needers, dtype=np.int64)
    providers = providers[can_p[providers]] if len(providers) else providers
    needers = needers[can_n[needers]] if len(needers) else needers
    bound = (len(providers) + len(needers)) * BANDS * min(top, n)     # the most candidates there can be: each array is made once at that size and filled in place
    found = (np.empty(bound, dtype=np.int32), np.empty(bound, dtype=np.int32), np.empty(bound, dtype=np.int32), np.empty(bound, dtype=np.int32),
             np.empty(bound, dtype=np.int8))
    filled = 0
    for side, sources in (("provider", providers), ("needer", needers)):     # the provider's side first: a pair put forward from both ends keeps its value
        for start in range(0, len(sources), block):
            rows = sources[start:start + block]
            if side == "provider":
                cf = _closeness_between(np, P, N, rows)        # row r, column j: rows[r] provides, j needs
            else:
                cf = _closeness_between(np, N, P, rows)        # row r, column k: k provides, rows[r] needs
            cs = _closeness_between(np, S, S, rows)
            band = np.digitize(cs, edges)
            other_end = can_n if side == "provider" else can_p
            for r, i in enumerate(rows.tolist()):
                row_cf = cf[r]
                allowed = (book != book[i]) & other_end
                if floor is not None:
                    allowed = allowed & (row_cf > floor)
                for b in range(BANDS):
                    idx = np.nonzero(allowed & (band[r] == b))[0]
                    if not len(idx):
                        continue
                    idx = idx[np.lexsort((idx, -row_cf[idx]))[:top]]
                    end = filled + len(idx)
                    found[0][filled:end] = i if side == "provider" else idx
                    found[1][filled:end] = idx if side == "provider" else i
                    found[2][filled:end] = row_cf[idx]
                    found[3][filled:end] = cs[r][idx]
                    found[4][filled:end] = b
                    filled = end
    a, b = found[0][:filled], found[1][:filled]
    _, first = np.unique(_pair_key(np, a, b, n), return_index=True)      # the first of each pair, which is the provider's where both ends put it forward
    out = tuple(v[:filled][first] for v in found)
    del found, a, b, first
    return out


def _pair_key(np, a, b, n):
    """One number for each ordered pair `(a[i], b[i])` of indexes below `n`, in 64 bits whatever the type of the indexes: 32 bits would wrap past 46,340 themes."""
    return a.astype(np.int64) * np.int64(n) + b.astype(np.int64)


def _in_order(order, arrays, chunk):
    """The rows `order` of the arrays `arrays`, one tuple of Python values each, made `chunk` rows at a time rather than all at once."""
    for start in range(0, len(order), chunk):
        part = order[start:start + chunk]
        yield from zip(*(v[part].tolist() for v in arrays))


LEAST_IN = 2      # the floor on incoming links of "fit together": a theme with fewer incoming links is given some (the owner, 2026-12-02)
GIVEN_CAP = 3     # the most given links one provider carries (the owner, 2026-12-02)


def _give_incoming(np, S, P, N, book, edges, slots, top, block, earned, least, cap, kept_given=(), can_p=None, can_n=None):
    """The floor on incoming links: after the earned links `earned` (a list of `(provider, needer, closeness, wording, band)` by index), each theme with fewer than `least`
    incoming links is given links from its own `top` closest providers in each band, **below the floor of strength included** (the owner's answer to 5a), by a gather of its
    own from those needers alone. A given link takes an incoming slot at the needer; it ignores the provider's outgoing slots, but a provider carries at most `cap` given
    links; one book per band holds at both ends. The needers take providers strongest first by their best available candidate, a tie to the needer; a needer's provider is its
    strongest available, a tie to the provider. `kept_given` are given links a repair keeps: they count as incoming links, take their slots and their books, and count
    against their provider's cap. Only a theme that may need (`can_n`) is given links, and only from a theme that may provide (`can_p`); a theme that only provides has no
    needs to be close to, and is never under the floor. Returns the new given links, in the form of `earned`, and the number of needers left under `least` with no
    available provider."""
    import heapq
    n = len(book)
    can_p, can_n = _roles(np, n, can_p, can_n)
    have = [0] * n
    in_slot = {}
    in_books, out_books = set(), set()
    given_on = [0] * n
    for number, (x, y, c, w, bd) in enumerate(list(earned) + list(kept_given)):
        have[y] += 1
        in_slot[(y, bd)] = in_slot.get((y, bd), 0) + 1
        in_books.add((y, bd, int(book[x])))
        out_books.add((x, bd, int(book[y])))
        if number >= len(earned):
            given_on[x] += 1
    short = [j for j in range(n) if have[j] < least and can_n[j]]
    if not short:
        return [], 0
    a, b, c, s, bd = _directional_candidates(np, S, P, N, book, edges, None, top, block, providers=[], needers=short, can_p=can_p, can_n=can_n)
    cand = {j: [] for j in short}
    by_needer = np.lexsort((a, -c, b))
    for x, y, closer, wording, where in zip(*(v[by_needer].tolist() for v in (a, b, c, s, bd))):
        cand[y].append((closer, x, wording, where))        # each needer's candidates, strongest first, a tie to the provider
    pointer = {j: 0 for j in short}

    def best(j):
        mine = cand[j]
        while pointer[j] < len(mine):
            closer, x, wording, where = mine[pointer[j]]
            if (given_on[x] < cap and in_slot.get((j, where), 0) < slots and (j, where, int(book[x])) not in in_books
                    and (x, where, int(book[j])) not in out_books):
                return mine[pointer[j]]
            pointer[j] += 1
        return None

    heap, starved, given = [], 0, []
    for j in short:
        first = best(j)
        if first is None:
            starved += 1
        else:
            heapq.heappush(heap, (-first[0], j))
    while heap:
        neg, j = heapq.heappop(heap)
        now = best(j)
        if now is None:
            starved += 1
            continue
        if -neg != now[0]:                   # its best was taken or closed since it was pushed: back in the queue at its present best
            heapq.heappush(heap, (-now[0], j))
            continue
        closer, x, wording, where = now
        given.append((x, j, closer, wording, where))
        given_on[x] += 1
        in_slot[(j, where)] = in_slot.get((j, where), 0) + 1
        in_books.add((j, where, int(book[x])))
        out_books.add((x, where, int(book[j])))
        have[j] += 1
        pointer[j] += 1
        if have[j] < least:
            following = best(j)
            if following is None:
                starved += 1
            else:
                heapq.heappush(heap, (-following[0], j))
    return given, starved


def select_fit_together(keys, books, summaries, provides, needs, slots=SLOTS, top=TOP, block=BLOCK, least=LEAST_IN, given_cap=GIVEN_CAP, chunk=CHUNK):
    """The links of the weave of "fit together", earned and given, for the themes `keys` (each with a key that can be put in an order, a book, and a summary, a provides and a
    needs vector, a missing one `None`). A theme is taken by halves (`_prepare_fit`): with a usable summary and provides vector it is a provider, with a usable summary and
    needs vector a needer, with both both; one with no usable summary or neither half is left out and named. A link runs **from** a provider A **to** a needer B of another
    book, and its closeness is provides(A)·needs(B) in billionths. The bands are the quarters of the summary closeness over the unordered pairs of themes of different books;
    the floor is the median of the closeness over the ordered pairs of a provider and a needer of different books, and a pair exactly at it is not linked. Each theme has
    `slots` outgoing and `slots` incoming links in each band; a link takes an outgoing slot at A and an incoming slot at B; a theme links out to at most one theme of one book
    in a band and in from at most one theme of one book in a band; links are taken strongest first, a tie to the provider's key and then the needer's. A→B and B→A are separate
    links. Then the floor on incoming links (`_give_incoming`, with `least` and `given_cap`; `least` of 0 turns it off), for needers only.
    Returns `{"links", "edges", "median", "pairs", "left_out", "slots", "top", "least", "given_cap", "given", "no_provider", "halves"}`: `links` is a list of
    `(provider_key, needer_key, closeness, wording, band, given)`, `given` 1 for a link the floor gave and 0 for an earned one, strongest first and then by the keys; `pairs`
    is the number of ordered pairs of a provider and a needer of different books; `given` the number of given links and `no_provider` the number of needers left under
    `least`; `halves` is `{key: (may provide, may need)}` for each theme in the weave. The candidates are taken `chunk` at a time (`_in_order`); the links do not depend
    on it."""
    slots, top, block = _whole(slots, "the number of slots"), _whole(top, "the number of candidates"), _whole(block, "the size of a block")
    chunk = _whole(chunk, "the size of a chunk")
    least, given_cap = _whole(least, "the floor on incoming links", least=0), _whole(given_cap, "the cap on given links")
    np = _np()
    kept, order, left_out, S, P, N, can_p, can_n = _prepare_fit(np, keys, books, summaries, provides, needs)
    n = len(kept)
    K = [keys[i] for i in kept]
    result = {"links": [], "edges": None, "median": None, "pairs": 0, "left_out": left_out, "slots": slots, "top": top, "least": least, "given_cap": given_cap,
              "given": 0, "no_provider": int(can_n.sum()) if least else 0,   # until a pair is found, every needer is under K with no provider
              "halves": {k: (bool(p), bool(q)) for k, p, q in zip(K, can_p.tolist(), can_n.tolist())}}
    if n < 2:
        return result
    ids = {}
    try:
        book = np.array([ids.setdefault(books[i], len(ids)) for i in kept], dtype=np.int64)
    except TypeError:
        raise KbError("the books of the themes must be values that can be compared for equality, such as text") from None
    result["pairs"] = pairs = _fit_pairs(np, book, can_p, can_n)
    if pairs == 0:
        return result
    edges = exact_quantiles(_unordered_passes(np, S, book, block), (0.25, 0.5, 0.75))
    median = exact_quantiles(_ordered_passes(np, P, N, book, block, can_p, can_n), (0.5,))[0]
    result["edges"], result["median"] = edges, median
    a, b, c, s, bd = _directional_candidates(np, S, P, N, book, edges, median, top, block, can_p=can_p, can_n=can_n)
    strongest = np.lexsort((b, a, -c))
    outs = [[0] * BANDS for _ in range(n)]
    ins = [[0] * BANDS for _ in range(n)]
    taken = set()
    earned = []
    for x, y, closer, wording, where in _in_order(strongest, (a, b, c, s, bd), chunk):
        bx, by = int(book[x]), int(book[y])
        if outs[x][where] >= slots or ins[y][where] >= slots or ("out", x, where, by) in taken or ("in", y, where, bx) in taken:
            continue
        outs[x][where] += 1
        ins[y][where] += 1
        taken.add(("out", x, where, by))
        taken.add(("in", y, where, bx))
        earned.append((x, y, closer, wording, where))
    del a, b, c, s, bd, strongest
    given, starved = _give_incoming(np, S, P, N, book, edges, slots, top, block, earned, least, given_cap, can_p=can_p, can_n=can_n) if least else ([], 0)
    links = [(K[x], K[y], closer, wording, where, 0) for x, y, closer, wording, where in earned]
    links += [(K[x], K[y], closer, wording, where, 1) for x, y, closer, wording, where in given]
    result["links"] = sorted(links, key=lambda link: (-link[2], link[0], link[1]))
    result["given"], result["no_provider"] = len(given), starved
    return result



def repair_fit_links(keys, books, summaries, provides, needs, old_links, edges, median, removed, added, slots=SLOTS, top=TOP, block=BLOCK, least=LEAST_IN,
                     given_cap=GIVEN_CAP, both_sides=False, chunk=CHUNK):
    """The links of a weave of "fit together" repaired, from the links it had (rows of six, the given mark last) and with its edges and median kept. `keys` (with their books and
    vectors, as for `select_fit_together`) are the themes now; `removed` are keys whose links are dropped in both directions (changed themes, which are also in `added`, and gone
    ones); `added` are keys linked anew, as provider and as needer. The rule (the plan, Increment C):
      * the earned candidates of the added themes (above the median, their top in each band from both ends) are taken strongest first; at the provider a candidate takes a free
        outgoing slot (earned links only) or replaces the weakest earned outgoing link of a full slot if that is weaker; at the needer it takes a free incoming slot or replaces
        the weakest incoming link (earned or given) of a full slot if that is weaker; where an end already links to a theme of the candidate's book in the band (given links
        counted), that link is replaced if it is weaker and the candidate refused if it is not; a candidate that either end cannot admit changes nothing;
      * a given link whose needer now has `least` earned incoming links is dropped, and each theme that lost a link puts forward its earned candidates again, into free
        slots only, **on the side where it lost it**: as provider if it lost an outgoing link (or the book of one), as needer if it lost an incoming one. A dropped link
        frees nothing else, so nothing else can admit a pair that was kept out. The theme that took a candidate in place of a link it displaced lost nothing, and does
        not gather. The two are repeated until no given link is dropped, so that no earned pair that would fit is left out;
      * the floor on incoming links is run again over **every** theme under `least` (a provider freed elsewhere can serve an unchanged theme), the given links kept counting
        against their providers' cap.
    With `both_sides` (for the tests, as the reference) every theme that lost or took a link gathers again on both sides, as the repair did before 2026-12-02.
    By halves (plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`): the themes are taken as `select_fit_together` takes them (`_prepare_fit`), a
    candidate runs only from a provider to a needer, the floor gives links only to needers, and a kept link whose provider is no longer a provider or whose needer is no
    longer a needer is dropped like the link of a changed theme.
    Returns `{"links", "dropped", "added", "touched", "given", "no_provider", "pairs", "halves"}`; `touched` counts every theme at an end of a dropped link, `pairs` the
    ordered pairs of a provider and a needer of different books and `halves` is `{key: (may provide, may need)}` as `select_fit_together` gives it. The candidates are
    taken `chunk` at a time, as in `select_fit_together`."""
    slots, top, block = _whole(slots, "the number of slots"), _whole(top, "the number of candidates"), _whole(block, "the size of a block")
    chunk = _whole(chunk, "the size of a chunk")
    least, given_cap = _whole(least, "the floor on incoming links", least=0), _whole(given_cap, "the cap on given links")
    np = _np()
    if edges is None or median is None:
        raise KbError("the weave has no edges or median to repair with: it needs a full build")
    kept, order, left_out, S, P, N, can_p, can_n = _prepare_fit(np, keys, books, summaries, provides, needs)
    removed, added = set(removed), set(added)
    K = [keys[i] for i in kept]
    index = {k: i for i, k in enumerate(K)}
    try:
        ids = {}
        book = np.array([ids.setdefault(books[i], len(ids)) for i in kept], dtype=np.int64)
    except TypeError:
        raise KbError("the books of the themes must be values that can be compared for equality, such as text") from None
    old_pairs = {(a, b) for a, b, *_ in old_links}
    links, out_idx, in_idx, touched = {}, {}, {}, set()

    def put(x, y, c, w, band, given):
        links[(x, y)] = (c, w, band, given)
        out_idx.setdefault((x, band), {})[y] = (c, given)
        in_idx.setdefault((y, band), {})[x] = (c, given)

    def drop(x, y):
        c, w, band, given = links.pop((x, y))
        del out_idx[(x, band)][y]
        del in_idx[(y, band)][x]
        touched.update((x, y))

    lost_out, lost_in = set(), set()       # the themes that lost an outgoing link, and an incoming one
    for a, b, c, w, band, given in old_links:
        if (a in removed or b in removed or a not in index or b not in index
                or not can_p[index[a]] or not can_n[index[b]]):        # an end no longer of its side: dropped as the link of a changed theme
            touched.update(index[t] for t in (a, b) if t in index and t not in removed)
            if a in index and a not in removed:
                lost_out.add(index[a])
            if b in index and b not in removed:
                lost_in.add(index[b])
        else:
            put(index[a], index[b], c, w, band, given)
    n = len(K)
    given_new, starved = [], (int(can_n.sum()) if least else 0)
    if n >= 2:

        def weakest(there):
            lowest = min(c for c, _ in there.values())
            return lowest, max(o for o, (c, _) in there.items() if c == lowest)

        news = sorted(index[k] for k in added if k in index)
        if news:
            a, b, c, s_, bd = _directional_candidates(np, S, P, N, book, edges, median, top, block, providers=news, needers=news, can_p=can_p, can_n=can_n)
            strongest = np.lexsort((b, a, -c))
            for x, y, closer, wording, where in _in_order(strongest, (a, b, c, s_, bd), chunk):
                if (x, y) in links:
                    continue
                drops, refused = [], False
                outs, ins = out_idx.get((x, where), {}), in_idx.get((y, where), {})
                same = [(o, oc, g) for o, (oc, g) in outs.items() if book[o] == book[y]]
                earned_outs = {o: v for o, v in outs.items() if not v[1]}
                if same:
                    refused = refused or same[0][1] >= closer
                    drops.append((x, same[0][0]))
                if (not same or same[0][2]) and len(earned_outs) >= slots:      # swapping an earned link of the same book keeps the count; a given one frees no earned slot
                    lowest, o = weakest(earned_outs)
                    refused = refused or lowest >= closer
                    drops.append((x, o))
                same = [(o, oc) for o, (oc, _) in ins.items() if book[o] == book[x]]
                if same:
                    refused = refused or same[0][1] >= closer
                    drops.append((same[0][0], y))
                elif len(ins) >= slots:
                    lowest, o = weakest(ins)
                    refused = refused or lowest >= closer
                    drops.append((o, y))
                if refused:
                    continue
                for p, q in dict.fromkeys(drops):
                    drop(p, q)
                    if p != x:                     # x took the candidate in place of (x, q): its outgoing slot and book are taken again, so it lost nothing
                        lost_out.add(p)
                    if q != y:                     # likewise y, in place of (p, y)
                        lost_in.add(q)
                put(x, y, closer, wording, where, 0)

        def fill(providers, needers):
            """The earned candidates of the themes `providers` as provider and of the themes `needers` as needer, taken strongest first into free slots only. A given
            link that is now an earned candidate with a free earned slot at its provider becomes earned, as a full build would mark it."""
            a, b, c, s_, bd = _directional_candidates(np, S, P, N, book, edges, median, top, block, providers=providers, needers=needers, can_p=can_p, can_n=can_n)
            strongest = np.lexsort((b, a, -c))
            for x, y, closer, wording, where in _in_order(strongest, (a, b, c, s_, bd), chunk):
                outs, ins = out_idx.get((x, where), {}), in_idx.get((y, where), {})
                if (x, y) in links:
                    if links[(x, y)][3] and sum(1 for _, g in outs.values() if not g) < slots:
                        drop(x, y)
                        put(x, y, closer, wording, where, 0)
                    continue
                if (sum(1 for _, g in outs.values() if not g) >= slots or len(ins) >= slots
                        or any(book[o] == book[y] for o in outs) or any(book[o] == book[x] for o in ins)):
                    continue
                put(x, y, closer, wording, where, 0)

        def drop_given_at_least():
            """The given links whose needer now has `least` earned incoming links dropped. Returns their providers, which have a book free again, and their needers, which
            have a slot and a book free again."""
            earned_in = {}
            for (x, y), (c, w, band, given) in links.items():
                if not given:
                    earned_in[y] = earned_in.get(y, 0) + 1
            gone = [p for p, v in links.items() if v[3] and earned_in.get(p[1], 0) >= least]
            for x, y in gone:
                drop(x, y)
            return {x for x, _ in gone}, {y for _, y in gone}

        outs, ins = drop_given_at_least()
        if both_sides:
            every = set(touched) | outs | ins
            outs, ins = every, every
        else:
            outs, ins = lost_out | outs, lost_in | ins
        while outs or ins:                   # each pass only drops given links, of which there are fewer each time, so this ends
            fill(sorted(outs), sorted(ins))
            outs, ins = drop_given_at_least()
            if both_sides:
                outs = ins = outs | ins
        earned = [(x, y, c, w, band) for (x, y), (c, w, band, g) in links.items() if not g]
        kept_given = [(x, y, c, w, band) for (x, y), (c, w, band, g) in links.items() if g]
        given_new, starved = (_give_incoming(np, S, P, N, book, edges, slots, top, block, earned, least, given_cap, kept_given, can_p=can_p, can_n=can_n)
                              if least else ([], 0))
        for x, y, c, w, band in given_new:
            put(x, y, c, w, band, 1)
    out = sorted(((K[a], K[b], c, w, band, given) for (a, b), (c, w, band, given) in links.items()), key=lambda link: (-link[2], link[0], link[1]))
    now = {(a, b) for a, b, *_ in out}
    return {"links": out, "dropped": len(old_pairs - now), "added": len(now - old_pairs), "touched": len(touched),
            "given": sum(1 for link in out if link[5]), "no_provider": starved, "pairs": _fit_pairs(np, book, can_p, can_n),
            "halves": {k: (bool(p), bool(q)) for k, p, q in zip(K, can_p.tolist(), can_n.tolist())}}


def repair_links(keys, books, summaries, methods, old_links, edges, median, removed, added, slots=SLOTS, top=TOP, block=BLOCK, extras=None):
    """The links of a weave repaired for themes that were added, changed or taken out, from the links it had and with its band edges and its median kept. `keys` (with their
    books and vectors, as for `select`) are the themes now; `removed` are keys whose links are dropped (themes that changed, which are also in `added`, and themes that are gone,
    which are not in `keys`), and `added` are keys that are linked anew (new themes, and changed themes). The rule: the links of themes in `removed`, or no longer in `keys`, are
    dropped. The themes in `added` put forward their closest partners in each band (above the median), and these candidates are taken strongest first: a link takes a free slot
    at each end, or replaces the weakest link of a slot that is full if that is weaker than the candidate (of the weakest, the one to the greater key); where an end already has a
    link to a theme of the candidate's book in the band, that link is replaced if it is weaker and the candidate is refused if it is not; a candidate that either end cannot admit
    changes nothing. Then each theme that lost a link puts forward its candidates again, and these are taken strongest first into free slots only. Returns `{"links", "dropped",
    "added", "touched"}`: the links in the form `select` gives them, the number of old links that are not there any more, the number of links there that were not, and the number
    of themes that lost a link and were offered new ones."""
    slots, top, block = _whole(slots, "the number of slots"), _whole(top, "the number of candidates"), _whole(block, "the size of a block")
    np = _np()
    if edges is None or median is None:
        raise KbError("the weave has no edges or median to repair with: it needs a full build")
    kept, order, left_out, rows_s, rows_m, rows_x = _prepare(np, keys, books, summaries, methods, extras)
    removed, added = set(removed), set(added)
    K = [keys[i] for i in kept]
    index = {k: i for i, k in enumerate(K)}
    try:
        ids = {}
        book = np.array([ids.setdefault(books[i], len(ids)) for i in kept], dtype=np.int64)
    except TypeError:
        raise KbError("the books of the themes must be values that can be compared for equality, such as text") from None
    old_pairs = {(a, b) for a, b, *_ in old_links}
    links, slot, touched = {}, {}, set()

    def put(a, b, m, w, band, *more):
        links[(a, b)] = (m, w, band, *more)
        slot.setdefault((a, band), {})[b] = m
        slot.setdefault((b, band), {})[a] = m

    def drop(x, o, band):
        del links[(min(x, o), max(x, o))]
        del slot[(x, band)][o]
        del slot[(o, band)][x]
        touched.update(y for y in (x, o))

    for a, b, m, w, band, *more in old_links:
        if a in removed or b in removed or a not in index or b not in index:
            touched.update(index[x] for x in (a, b) if x in index and x not in removed)
        else:
            put(index[a], index[b], m, w, band, *more)
    n = len(K)
    if n >= 2:
        S, M = np.stack(rows_s), np.stack(rows_m)
        X, HX = _thirds(np, rows_x, S.shape[1]) if extras is not None else (None, None)
        news = sorted(index[k] for k in added if k in index)
        if news:
            a, b, m, s_, bd, *xs = _candidates(np, S, M, book, news, edges, median, top, block, X=X, HX=HX)
            strongest = np.lexsort((b, a, -m))                   # worked out once, and every column taken in that order
            for x, y, closer, wording, where, *more in zip(*(v[strongest].tolist() for v in (a, b, m, s_, bd, *xs))):
                if (x, y) in links:
                    continue
                drops, refused = [], False
                for end, other in ((x, y), (y, x)):
                    there = slot.get((end, where), {})
                    same = [(o, mm) for o, mm in there.items() if book[o] == book[other]]
                    if same:
                        o, mm = same[0]
                        if mm >= closer:
                            refused = True
                        else:
                            drops.append((end, o))
                    elif len(there) >= slots:
                        lowest = min(there.values())
                        o = max(o2 for o2, mm in there.items() if mm == lowest)
                        if lowest >= closer:
                            refused = True
                        else:
                            drops.append((end, o))
                if refused:
                    continue
                for end, o in drops:
                    drop(end, o, where)
                put(x, y, closer, wording, where, *more)
        again = sorted(touched)
        if again:
            a, b, m, s_, bd, *xs = _candidates(np, S, M, book, again, edges, median, top, block, X=X, HX=HX)
            strongest = np.lexsort((b, a, -m))
            for x, y, closer, wording, where, *more in zip(*(v[strongest].tolist() for v in (a, b, m, s_, bd, *xs))):
                if (x, y) in links:
                    continue
                if (len(slot.get((x, where), {})) >= slots or len(slot.get((y, where), {})) >= slots
                        or any(book[o] == book[y] for o in slot.get((x, where), {})) or any(book[o] == book[x] for o in slot.get((y, where), {}))):
                    continue
                put(x, y, closer, wording, where, *more)
    out = sorted(((K[a], K[b], m, w, band, *(_third_of(x) for x in more)) for (a, b), (m, w, band, *more) in links.items()), key=lambda link: (-link[2], link[0], link[1]))
    now = {(a, b) for a, b, *_ in out}
    return {"links": out, "dropped": len(old_pairs - now), "added": len(now - old_pairs), "touched": len(touched),
            "without_extra": [K[i] for i, x in enumerate(rows_x) if x is None] if extras is not None else []}

# --- the file of the weave

def _command(kind=KIND, verb="build"):
    """The command that makes or mends the weave of `kind`: the first kind's is the one it always was, and any other names its kind."""
    base = f"python3 -m kb theme-links {verb}"
    return base if kind == KIND else f"{base} --kind {kind}"


def _again(kind=KIND):
    return f"run `{_command(kind)}` to build it again"


def _retarget(error, kind):
    """`error` with the command of the first kind, which the messages of this module name, put right for `kind`: a refusal about the file of another kind says how to build
    that one."""
    if kind == KIND:
        return error
    return KbError(str(error).replace(f"`{COMMAND}`", f"`{_command(kind)}`"))


# what differs between the kinds of weave, besides the vector that decides the closeness: the vectors a build collects for a theme, the texts whose hashes the themes table
# records (so that a change of any of them is seen as a change of the theme), and whether a link carries the closeness of the method vectors as a number of its own
_SPECS = {"same-mechanism": {"fields": ("summary", "method"), "hashes": ("method", "summary"), "carries_method": False},
          # a theme of "same problem" needs its summary and its problem; its method is optional and recorded empty when it was not used
          "same-problem": {"fields": ("summary", "problem", "method"), "hashes": ("problem", "summary", "method"), "carries_method": True, "optional": ("method",)},
          # a link of "fit together" runs from a (provides) to b (needs) and carries the mark `given` (1 for a link the floor on incoming links gave, 0 for an earned one)
          "fit-together": {"fields": ("summary", "provides", "needs"), "hashes": ("provides", "needs", "summary"), "carries_method": False},
          # a link of "alike" is decided by the summary vectors, which also cut the bands: one vector set for both, so the floor at the median is the second edge
          "alike": {"fields": ("summary",), "hashes": ("summary",), "carries_method": False}}


def _optional(kind):
    """The parts of a theme that a file of `kind` may record empty: a half of "fit together", the method of "same problem", nothing for the other kinds."""
    return ("provides", "needs") if kind == FIT else _SPECS[kind].get("optional", ())


def _needed(kind):
    """The parts a theme must have a usable vector for to be in a weave of a symmetric kind: every part of the kind but its optional ones."""
    return tuple(f for f in _SPECS[kind]["fields"] if f not in _optional(kind))


# what the number of themes left out of a weave means, said beside it to a reader (plan 2026-12-28-let-a-theme-with-no-method-join-the-weave-of-same-problem): a fixed
# sentence for each kind, never a warning
_LINKS_BY = {"same-mechanism": "a summary and a method", "same-problem": "a summary and a problem",
             "fit-together": "a summary and at least one of what it provides and what it needs", "alike": "a summary"}
LEFT_OUT_NOTES = {k: (f"left_out counts the themes that have no text, or no usable vector, for what this weave links a theme by ({v}): no repair or build of this "
                      "weave can link them, and that is not a fault of the weave; they may be in the other weaves, and their books are still found by the other searches")
                  for k, v in _LINKS_BY.items()}


def _theme_columns(kind=KIND):
    return ["book_id", "version_id", "theme_id", "theme_generation"] + [f"{h}_sha256" for h in _SPECS[_kind(kind)]["hashes"]] + ["links"]


def _link_columns(kind=KIND):
    kind = _kind(kind)
    return (["a_book", "a_version", "a_theme", "b_book", "b_version", "b_theme", "closeness", "wording", "band"] + (["method_closeness"] if _SPECS[kind]["carries_method"] else [])
            + (["given"] if kind == FIT else []))


def _schema(kind=KIND):
    """The statements that make a file of the weave of `kind`, from its columns (the column names are fixed in this module and never come from outside)."""
    themes = ", ".join(f"{c} {'INTEGER' if c in ('theme_generation', 'links') else 'TEXT'} NOT NULL" for c in _theme_columns(kind))
    links = ", ".join(f"{c} {'TEXT' if c.endswith(('_book', '_version', '_theme')) else 'INTEGER'}{'' if c == 'method_closeness' else ' NOT NULL'}" for c in _link_columns(kind))
    return ("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)",
            f"CREATE TABLE themes ({themes}, PRIMARY KEY (book_id, version_id, theme_id))",
            f"CREATE TABLE links ({links}, PRIMARY KEY (a_book, a_version, a_theme, b_book, b_version, b_theme))")


_AGAIN = _again(KIND)
_META_KEYS = ("format", "kind", "generation", "vectors_model", "vectors_configured", "vectors_dimension", "vectors_built", "vectors_document_prefix_sha256",
              "edges", "median", "pairs", "slots", "top", "bands", "built", "numpy")
_META_FIT = ("least", "given_cap", "no_provider")     # what the file of "fit together" records besides: K, the cap on given links and the themes left under K


def _meta_keys(kind):
    """The keys of the meta of a file of `kind`: the two symmetric kinds keep exactly the keys they always had."""
    return _META_KEYS + (_META_FIT if kind == FIT else ())
_GENERATION_LAST = 10 ** 12 - 1   # the highest generation a weave file can hold (twelve digits)
_COUNT = re.compile(r"[0-9]{1,15}")   # the number of pairs of themes of different books: about the square of the number of themes
_NUMPY_VERSION = re.compile(r"[0-9][0-9A-Za-z.+_-]{0,31}")


def _kind(kind):
    """`kind` if it is one of `KINDS`, and a refusal otherwise: a name is taken only from the list, never from the caller."""
    if type(kind) is not str or kind not in KINDS:
        raise KbError("the kind of weave is one of: " + ", ".join(KINDS))
    return kind


def path_of(index_root, kind=KIND):
    return os.path.join(index_root, _FILES[_kind(kind)][0])


def previous_path_of(index_root, kind=KIND):
    """The file that keeps the generation before the weave of `kind`."""
    return os.path.join(index_root, _FILES[_kind(kind)][1])


def _bad(what):
    return KbError(f"the file of the weave {what}: {_AGAIN}")


@contextmanager
def lock(index_root):
    """Hold the writers' lock on the weave. Waits up to the catalog's wait for another writer, then refuses. A lock file that is a link is not followed."""
    path = os.path.join(index_root, LOCK_FILE)
    try:
        fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    except OSError as e:
        raise KbError(f"the lock of the weave cannot be opened ({e.strerror})") from None
    try:
        deadline = time.monotonic() + catalog.LOCK_WAIT
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic() > deadline:
                    raise KbError("the weave is being written by another process; try again when it has finished") from None
                time.sleep(0.05)
        yield
    finally:
        os.close(fd)  # closing it lets go of the lock


def _clean_leftovers(index_root):
    """Remove what an earlier build that was killed left, under the lock: a folder, a file or a link whose name begins with BUILD_PREFIX. A link is removed as a
    link and its target is never entered; nothing else in the index root is touched."""
    try:
        names = os.listdir(index_root)
    except OSError as e:
        raise KbError(f"the index folder cannot be read ({e.strerror})") from None
    for name in names:
        if not name.startswith(BUILD_PREFIX):
            continue
        path = os.path.join(index_root, name)
        try:
            if os.path.isdir(path) and not os.path.islink(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
        except OSError as e:
            raise KbError(f"a leftover of an earlier build is in the way and cannot be removed ({e.strerror}): {path}") from None


def _connect(path, create=False, readonly=False, which=KIND):
    """The file at `path` of the weave of kind `which`, checked: a database of this engine's shape for that kind that holds nothing else, and not a link. `readonly` opens it
    so that nothing can be written."""
    if not create and (not os.path.lexists(path) or os.path.islink(path) or not os.path.isfile(path)):
        raise KbError(f"there is no file of the weave yet: run `{_command(_kind(which))}` to build one")
    try:
        target = Path(path).as_uri() + "?mode=ro" if readonly else path
    except (ValueError, UnicodeError):
        raise KbError("the path of the file of the weave cannot be opened as a file") from None
    try:
        conn = sqlite3.connect(target, timeout=5 if readonly else 30, uri=readonly)
        try:
            if create:
                for statement in _schema(which):
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
                conn.commit()
            else:
                try:
                    _check_shape(conn, which)
                except KbError as e:
                    raise _retarget(e, which) from None      # a refusal about the shape of a file of another kind names how to build that kind
        except BaseException:
            conn.close()
            raise
        return conn
    except sqlite3.Error as e:
        raise KbError(f"the file of the weave cannot be opened ({e}): {_again(which)}") from None


def _check_shape(conn, which=KIND):
    if conn.execute("PRAGMA user_version").fetchone()[0] != FORMAT:
        raise _bad("is not in the shape this version of the engine writes")
    objects = conn.execute("SELECT type, name FROM sqlite_master").fetchall()
    if any(kind in ("trigger", "view") for kind, _ in objects):
        raise _bad("holds a trigger or a view this engine did not put there")
    if {name for kind, name in objects if kind == "table"} != {"meta", "themes", "links"}:
        raise _bad("has tables that are not the ones this version of the engine writes")
    for table, columns in (("themes", _theme_columns(which)), ("links", _link_columns(which)), ("meta", ["key", "value"])):
        if [r[1] for r in conn.execute(f"PRAGMA table_info({table})")] != columns:
            raise _bad("has tables that are not the ones this version of the engine writes")


def _no_constant(name):
    raise ValueError(name)


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and -SCALE <= x <= SCALE and math.isfinite(x)   # the range first: `isfinite` of an integer of 400 digits raises


def _json_numbers(text, how_many):
    """One finite number in billionths (`how_many` 1: the median) or three in order (`how_many` 3: the edges), or `None` if the text is `null`; any other form (a list for the
    median, one number for the edges, a boolean, text, NaN) is a refusal."""
    if text == "null":
        return None
    try:
        value = json.loads(text, parse_constant=_no_constant)
    except (ValueError, RecursionError):
        raise _bad("holds a number that is not a number") from None
    values = value if how_many > 1 else [value]
    if (how_many > 1) != isinstance(value, list) or len(values) != how_many or not all(_is_number(x) for x in values) or values != sorted(values):
        raise _bad("holds edges or a median that are not what the build writes")
    return value


def _read_meta(conn, kind=KIND):
    try:
        rows = dict(conn.execute("SELECT key, value FROM meta").fetchall())
    except sqlite3.Error as e:
        raise KbError(f"the file of the weave cannot be read ({e}): {_AGAIN}") from None
    if set(rows) != set(_meta_keys(kind)) or not all(isinstance(v, str) for v in rows.values()):
        raise _bad("does not say what it was made from")
    extra = {}
    if kind == FIT:
        if (rows["least"] != str(LEAST_IN) or rows["given_cap"] != str(GIVEN_CAP)       # this engine writes its own K and cap, and reads no others
                or not re.fullmatch(r"(0|[1-9][0-9]{0,8})", rows["no_provider"])):
            raise _bad("does not say what it was made from")
        extra = {"least": int(rows["least"]), "given_cap": int(rows["given_cap"]), "no_provider": int(rows["no_provider"])}
    hexset = themevectors._HEX
    if (rows["format"] != str(FORMAT) or rows["kind"] != kind or not re.fullmatch(r"[1-9][0-9]{0,11}", rows["generation"])
            or not models._valid_model(rows["vectors_model"]) or not models._valid_model(rows["vectors_configured"])
            or not themevectors._DIMENSION.fullmatch(rows["vectors_dimension"]) or not 1 <= int(rows["vectors_dimension"]) <= models.MAX_DIMENSION
            or not themevectors._BUILT.fullmatch(rows["vectors_built"]) or not themevectors._BUILT.fullmatch(rows["built"])
            or len(rows["vectors_document_prefix_sha256"]) != 64 or set(rows["vectors_document_prefix_sha256"]) - hexset
            or not _COUNT.fullmatch(rows["pairs"]) or not re.fullmatch(r"[1-9][0-9]{0,2}", rows["slots"]) or not re.fullmatch(r"[1-9][0-9]{0,6}", rows["top"])
            or rows["bands"] != str(BANDS) or not _NUMPY_VERSION.fullmatch(rows["numpy"])):
        raise _bad("does not say what it was made from")
    edges, median = _json_numbers(rows["edges"], 3), _json_numbers(rows["median"], 1)
    if (edges is None) != (median is None):
        raise _bad("holds edges without a median or a median without edges")
    return {"format": FORMAT, "kind": kind, "generation": int(rows["generation"]), "vectors_model": rows["vectors_model"],
            "vectors_configured": rows["vectors_configured"], "vectors_dimension": int(rows["vectors_dimension"]), "vectors_built": rows["vectors_built"],
            "vectors_document_prefix_sha256": rows["vectors_document_prefix_sha256"], "edges": edges, "median": median, "pairs": int(rows["pairs"]),
            "slots": int(rows["slots"]), "top": int(rows["top"]), "bands": BANDS, "built": rows["built"], "numpy": rows["numpy"], **extra}


def _key(book, version, theme_id):
    if (not isinstance(book, str) or not ids._ID.fullmatch(book) or not isinstance(version, str) or not themevectors._VERSION.fullmatch(version)
            or not isinstance(theme_id, str) or not themevectors._THEME_ID.fullmatch(theme_id)):
        raise _bad("holds a row that is not what this engine writes")
    return book, version, theme_id


def _whole_number(value, least, most):
    if type(value) is not int or not least <= value <= most:
        raise _bad("holds a row that is not what this engine writes")
    return value


def check_rows(meta, themes, links, kind=KIND):
    """Refuse rows that are not what a build writes: `themes` as `[{"key", "links", ...}]`, `links` as `[(key_a, key_b, closeness, wording, band)]` (for a kind whose links
    carry the closeness of the method vectors, one more value: `[(key_a, key_b, closeness, wording, band, method_closeness)]`, a whole number, or `None` exactly when an
    end records its `method_sha256` empty, a theme of "same problem" linked with no usable method vector). Every link joins
    two themes of the file, of different books, in the order of their keys, once; its closeness is above the median and its band is the one its wording and the edges
    give; no theme has more links in a band than the slots, or two to one book in a band; and the number of links of a theme is the number it has. (`meta` needs
    `slots`, `median`, `edges` and `bands`.) The slots are those the file records: a build is given the number of slots, 3 by default, and a file says which it used."""
    median, edges = meta["median"], meta["edges"]
    if (median is None) != (edges is None) or (median is not None and (not _is_number(median) or not isinstance(edges, list) or len(edges) != 3
                                                                       or not all(_is_number(e) for e in edges) or edges != sorted(edges))):
        raise _bad("holds edges or a median that are not what the build writes")
    if _kind(kind) == FIT:
        return _check_rows_fit(meta, themes, links)
    have = {}
    for t in themes:
        if t["key"] in have:
            raise _bad("holds a theme twice")
        have[t["key"]] = t["links"]
    count, taken, degree = {}, set(), {}
    seen = set()
    if links and (meta["median"] is None or meta["edges"] is None):
        raise _bad("holds links but no edges or median")
    carries = _SPECS[_kind(kind)]["carries_method"]
    no_method = {t["key"] for t in themes if t.get("method_sha256") == ""}     # a theme of "same problem" that was linked with no method vector
    for a, b, closeness, wording, band, *rest in links:
        if a not in have or b not in have or not a < b or a[0] == b[0] or (a, b) in seen or len(rest) != (1 if carries else 0):
            raise _bad("holds a link that is not between two different themes of different books, in order, once")
        seen.add((a, b))
        _whole_number(closeness, -SCALE, SCALE)
        _whole_number(wording, -SCALE, SCALE)
        for carried in rest:
            if (carried is None) != (a in no_method or b in no_method):
                raise _bad("holds a link whose method closeness is missing where both themes have a method, or given where one has none")
            if carried is not None:
                _whole_number(carried, -SCALE, SCALE)
        if closeness <= meta["median"] or band != sum(1 for e in meta["edges"] if wording >= e) or type(band) is not int:
            raise _bad("holds a link that is not above the floor or is in the wrong band")
        for x, y in ((a, b), (b, a)):
            degree[x] = degree.get(x, 0) + 1
            count[(x, band)] = count.get((x, band), 0) + 1
            if count[(x, band)] > meta["slots"] or (x, band, y[0]) in taken:
                raise _bad("holds more links of a theme in a band than the slots allow, or two to one book")
            taken.add((x, band, y[0]))
    for key, n in have.items():
        if n != degree.get(key, 0):
            raise _bad("holds a theme whose number of links is not the number it has")


def _check_rows_fit(meta, themes, links):
    """`check_rows` for "fit together", whose links have a direction and a mark: `links` as `[(provider, needer, closeness, wording, band, given)]`. A link joins two themes of
    the file of different books, once in its direction (A->B beside B->A is two links, and no order of the keys is asked); `given` is 0 or 1; a link not marked given is above
    the median; its band is the one its wording and the edges give; a theme has at most `slots` incoming links in a band (given ones included) and `slots` outgoing earned
    links in a band; one book per band at each end (a provider's given and earned links counted together); at most `given_cap` given links on a provider; at most
    `BANDS * slots * 2 + given_cap` links on a theme in all; and the number of links of a theme (in and out) is the number it has. The floor on incoming links needs the
    vectors and is not checked here, but what the file alone shows of it is: a theme with a given link has fewer than `least` earned incoming links and at most `least`
    given ones (none when `least` is 0). (`meta` needs `slots`, `median`, `edges`, `least` and `given_cap`.)"""
    have, without = {}, set()
    for t in themes:
        if t["key"] in have:
            raise _bad("holds a theme twice")
        have[t["key"]] = t["links"]
        for half in ("provides", "needs"):            # a half the theme was not linked by is recorded empty; a row given without the hash says nothing of it
            if t.get(f"{half}_sha256") == "":
                without.add((t["key"], half))
    if links and (meta["median"] is None or meta["edges"] is None):
        raise _bad("holds links but no edges or median")
    slots, cap = meta["slots"], meta["given_cap"]
    seen, ins, outs, given_on, books_in, books_out, degree = set(), {}, {}, {}, set(), set(), {}
    for row in links:
        if len(row) != 6:
            raise _bad("holds a link that is not what this engine writes")
        a, b, closeness, wording, band, given = row
        if a not in have or b not in have or a == b or a[0] == b[0] or (a, b) in seen:
            raise _bad("holds a link that is not between two different themes of different books, once in its direction")
        if (a, "provides") in without or (b, "needs") in without:
            raise _bad("holds a link from a theme that was not linked as a provider, or to one that was not linked as a needer")
        seen.add((a, b))
        _whole_number(closeness, -SCALE, SCALE)
        _whole_number(wording, -SCALE, SCALE)
        _whole_number(given, 0, 1)
        if type(band) is not int or band != sum(1 for e in meta["edges"] if wording >= e) or (not given and closeness <= meta["median"]):
            raise _bad("holds a link that is not above the floor or is in the wrong band")
        ins[(b, band)] = ins.get((b, band), 0) + 1
        if given:
            given_on[a] = given_on.get(a, 0) + 1
        else:
            outs[(a, band)] = outs.get((a, band), 0) + 1
        if (ins[(b, band)] > slots or outs.get((a, band), 0) > slots or given_on.get(a, 0) > cap
                or (b, band, a[0]) in books_in or (a, band, b[0]) in books_out):
            raise _bad("holds more links of a theme in a band than the slots allow, more given links than the cap, or two to one book")
        books_in.add((b, band, a[0]))
        books_out.add((a, band, b[0]))
        for x in (a, b):
            degree[x] = degree.get(x, 0) + 1
            if degree[x] > BANDS * slots * 2 + cap:
                raise _bad("holds more links on a theme than the cap of the weave")
    for key, n in have.items():
        if n != degree.get(key, 0):
            raise _bad("holds a theme whose number of links is not the number it has")
    earned_in, given_in = {}, {}
    for a, b, c, w, band, given in links:
        (given_in if given else earned_in)[b] = (given_in if given else earned_in).get(b, 0) + 1
    for b, n in given_in.items():          # a link is given only to a theme under K, and only until it has K
        if n > meta["least"] or earned_in.get(b, 0) >= meta["least"]:
            raise _bad("holds a given link on a theme that has enough links of its own, or more given links on a theme than the floor asks for")


def read(path, kind=KIND):
    """The file of the weave of `kind` at `path`, every row checked as the build writes it. Returns `{"meta", "themes", "links"}`: `themes` as `[{"key": (book, version, theme),
    "theme_generation", "<text>_sha256" for each text the kind records, "links"}]` by key (the first kind records the method and the summary, the second the problem, the
    summary and the method, the method empty for a theme linked with no usable method vector), `links` as `[(key_a, key_b, closeness, wording, band)]`, strongest first
    (the second kind adds the closeness of the method vectors as a sixth value, `None` on a link to such a theme). A file that is missing, is a link, is not what a build writes, or is a weave of another kind is a refusal that names the command to run, with its kind."""
    _kind(kind)
    try:
        return _read(path, kind)
    except KbError as e:
        raise _retarget(e, kind) from None


def _read(path, kind):
    hashes = _SPECS[kind]["hashes"]
    with closing(_connect(path, readonly=True, which=kind)) as conn:
        meta = _read_meta(conn, kind)
        try:
            theme_rows = conn.execute(f"SELECT {', '.join(_theme_columns(kind))} FROM themes ORDER BY book_id, version_id, theme_id").fetchall()
            link_rows = conn.execute(f"SELECT {', '.join(_link_columns(kind))} FROM links").fetchall()
        except sqlite3.Error as e:
            raise KbError(f"the file of the weave cannot be read ({e}): {_AGAIN}") from None
    hexset = themevectors._HEX
    themes = []
    halves = {h for h in hashes if kind == FIT and h in ("provides", "needs")}     # the columns of "fit together" that may be empty: a half the theme was not linked by
    may_be_empty = set(_optional(kind))      # and the method of "same problem", which a theme may have been linked without
    for book, version, theme_id, generation, *shas, n in theme_rows:
        if not all(isinstance(sha, str) and ((len(sha) == 64 and not set(sha) - hexset) or (sha == "" and h in may_be_empty)) for h, sha in zip(hashes, shas)):
            raise _bad("holds a row that is not what this engine writes")
        if halves and all(sha == "" for h, sha in zip(hashes, shas) if h in halves):
            raise _bad("holds a theme with neither half")
        themes.append({"key": _key(book, version, theme_id), "theme_generation": _whole_number(generation, 1, 10 ** 9),
                       **{f"{h}_sha256": sha for h, sha in zip(hashes, shas)}, "links": _whole_number(n, 0, 10 ** 6)})
    links = [(_key(*row[0:3]), _key(*row[3:6]), *row[6:]) for row in link_rows]
    check_rows(meta, themes, links, kind)
    links.sort(key=lambda link: (-link[2], link[0], link[1]))
    return {"meta": meta, "themes": themes, "links": links}


# --- the build

def _existing(final, previous, kind=KIND):
    """`(generation to go on from, whether a file is in the way at `final` that is not a weave, whether the file at `final` is a weave)`. When the file in place is a weave
    its generation is the one to go on from. When it is missing or is not one, the generation goes on from the generation before if that is a weave, so that the numbers do
    not start again under a file that holds a higher one."""
    here = None
    if os.path.lexists(final):
        try:
            here = read(final, kind)["meta"]["generation"]
        except KbError:
            here = None
    if here is not None:
        return here, False, True
    before = 0
    if os.path.lexists(previous):
        try:
            before = read(previous, kind)["meta"]["generation"]
        except KbError:
            before = 0
    return before, os.path.lexists(final), False


def _refuse_the_last_generation(generation, final, previous_file=PREVIOUS_FILE):
    if generation >= _GENERATION_LAST:
        raise KbError(f"the generation of the weave ({generation}) is the highest that the file can hold: remove {os.path.basename(final)} and {previous_file} "
                      f"(the generation before holds the number too) from the index folder, and build again")


def _keep_previous(final, held, previous):
    """Keep the weave in place as the generation before, as it is: a second name for the same file (or, where a link cannot be made, a copy), put in place before the new
    file is. The file must be a regular file of this user's own, which is not followed if it has become a link."""
    info = os.lstat(final)
    if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
        raise KbError("the weave in place is not a file of this user's own; nothing was changed")
    try:
        os.link(final, held, follow_symlinks=False)
    except (OSError, NotImplementedError):
        # no link can be made: the weave is copied from a file opened without following a link and checked, as the descriptor and not the name says it is
        # (O_NONBLOCK so that a pipe swapped in cannot hold the lock while it waits for a writer; it is then refused as not a regular file)
        try:
            source = os.open(final, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError as e:
            raise KbError(f"the weave in place cannot be kept as the generation before ({e.strerror}); nothing was changed") from None
        try:
            info = os.fstat(source)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid():
                raise KbError("the weave in place is not a file of this user's own; nothing was changed")
            src = os.fdopen(source, "rb")
        except BaseException:
            os.close(source)
            raise
        with src:
            target = os.open(held, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            try:
                dst = os.fdopen(target, "wb")
            except BaseException:
                os.close(target)
                raise
            with dst:
                shutil.copyfileobj(src, dst)
    else:
        if not stat.S_ISREG(os.lstat(held).st_mode):      # the link of a link that was swapped in is not a file, and is not kept
            os.remove(held)
            raise KbError("the weave in place is not a regular file; nothing was changed")
    os.replace(held, previous)


@contextmanager
def _vectors_file(index_root, cfg):
    """The file of the theme vectors open read-only and checked as the search checks it: yields `(conn, entry, vmeta, by_theme)`, with `by_theme` as `{key: row}` for the
    themes of the file. A file for another model, dimension or document prefix than the config sets, a missing one and one that is not the engine's is a refusal."""
    name, _ = models.choose(cfg, "card-embed")
    entry = models.registry(cfg)[name]
    with closing(themevectors.connect(themevectors.path_of(index_root), readonly=True)) as conn:
        vmeta = themevectors.check_entry(conn, entry)
        rows = themevectors.read_themes(conn)
        themevectors.check_vector_rows(conn)
        yield conn, entry, vmeta, {(r["book_id"], r["version_id"], r["theme_id"]): r for r in rows}


def _usable_vectors(np, conn, entry, by_theme, fields=("summary", "method")):
    """`{(key, field): vector}` for the vectors of `fields` (the summary and the method by default) of each theme whose text is the text the theme still has and whose vector
    is of the right length."""
    wanted = {}
    for v in themevectors.iter_vectors(conn, entry["dimension"], lenient=True, ordered=False):
        if v["field"] not in fields or v["vector"] is None:
            continue
        key = (v["book_id"], v["version_id"], v["theme_id"])
        row = by_theme.get(key)
        if row is not None and row["hashes"].get(v["field"]) == v["text_sha256"]:   # a vector counts only if its text is the text the theme still has
            wanted[(key, v["field"])] = np.array(v["vector"], dtype=np.float32)
    return wanted


def _publish(index_root, meta, theme_rows, link_rows, expect_generation=None, kind=KIND):
    """Write the weave from its rows and put it in place under the lock, keeping the generation before as it was. The file is made in a folder of its own and renamed; it is never
    written in place, which would change the generation before (a second name for the same file). With `expect_generation`, a weave in place of another generation than that is a
    refusal that writes nothing. Returns `(generation, replaced)`."""
    final, previous = path_of(index_root, kind), previous_path_of(index_root, kind)
    with lock(index_root):
        folder = None
        try:
            _clean_leftovers(index_root)
            old_generation, replaced, in_place = _existing(final, previous, kind)
            _refuse_the_last_generation(old_generation, final, os.path.basename(previous))
            if expect_generation is not None and (not in_place or old_generation != expect_generation):
                raise KbError("the weave in place changed while the repair was worked out, so nothing was written; run it again")
            meta = {**meta, "generation": str(old_generation + 1)}
            # the file is built in a folder of its own, private to the owner and with a name no one can know before it is made, and renamed into place
            folder = tempfile.mkdtemp(prefix=BUILD_PREFIX, dir=index_root)
            identity = vectors._identity(folder)
            fresh = os.path.join(folder, os.path.basename(final))
            _connect(fresh, create=True, which=kind).close()
            os.chmod(fresh, 0o600)  # the links are about the owner's books
            theme_columns, link_columns = _theme_columns(kind), _link_columns(kind)
            with closing(_connect(fresh, which=kind)) as conn:
                conn.executemany("INSERT INTO meta (key, value) VALUES (?, ?)", sorted(meta.items()))
                conn.executemany(f"INSERT INTO themes ({', '.join(theme_columns)}) VALUES ({', '.join('?' * len(theme_columns))})", theme_rows)
                conn.executemany(f"INSERT INTO links ({', '.join(link_columns)}) VALUES ({', '.join('?' * len(link_columns))})", link_rows)
                conn.commit()
            read(fresh, kind)    # what is about to be put in place is a file that can be read back
            if vectors._identity(folder) != identity:
                raise KbError("the folder in which the weave was built is not the one that was made; nothing was put in place")
            for stale in (final + "-journal", final + "-wal", final + "-shm"):
                vectors._remove(stale, "a file of the old weave")
            if in_place:        # the generation before is kept as it was, put in place before the new one
                _keep_previous(final, os.path.join(folder, "previous"), previous)
            os.replace(fresh, final)
        except sqlite3.Error as e:
            raise KbError(f"the file of the weave could not be written ({e})") from None
        except OSError as e:
            raise KbError(f"the file of the weave could not be written ({e.strerror or 'error'})") from None
        finally:
            if folder is not None:  # whatever went wrong, the old file is as it was and no folder of the build is left
                shutil.rmtree(folder, ignore_errors=True)
    return old_generation + 1, replaced


def build(index_root, cfg, slots=SLOTS, top=TOP, block=BLOCK, kind=KIND):
    """Build the weave of `kind` ("same mechanism" unless another is named) from the file of the theme vectors and put it in place of the old one, keeping the generation before. Reads the file of the
    vectors read-only and nothing else, sends nothing to any model, and refuses (before it writes anything) a file for another model, dimension or document prefix than
    the config sets, or one that is missing or not the engine's (it needs the model work of the config to be on, to find the embedding entry, though nothing is sent). Returns the counts: the themes of the vectors file (`themes_in_vectors_file`), those the build processed
    (`themes_processed`, of which `themes_with_links` and `themes_with_no_link`), those left out (`left_out` and its `left_out_reasons`), the `links`, the `links_without_floor`
    (what the slot rule makes without the floor, from a second selection) of which `links_at_or_under_the_floor` are no closer than the median, the processed themes with no link in the farthest band (`no_link_in_farthest_band`), the `edges`, the `median` and the number of
    `pairs`, the `generation` and whether a file that was not a weave was `replaced`."""
    _kind(kind)
    spec = _SPECS[kind]
    fields = spec["fields"]
    np = _np()
    final, previous = path_of(index_root, kind), previous_path_of(index_root, kind)
    _refuse_the_last_generation(_existing(final, previous, kind)[0], final, os.path.basename(previous))
    with _vectors_file(index_root, cfg) as (conn, entry, vmeta, by_theme):
        wanted = _usable_vectors(np, conn, entry, by_theme, fields)
    keys = sorted(by_theme)
    vectors_of = {f: [wanted.get((k, f)) for k in keys] for f in fields}
    books = [k[0] for k in keys]
    if kind == FIT:
        return _build_fit(index_root, slots, top, block, np, vmeta, by_theme, keys, books, vectors_of)
    reasons = {"no_text": 0, "no_usable_vector": 0}
    needed = [f for f in fields if f not in _optional(kind)]        # the method of "same problem" is not needed: a theme without it is linked by its problem
    for key in keys:
        if any(f not in by_theme[key]["hashes"] for f in needed):
            reasons["no_text"] += 1
        elif any((key, f) not in wanted for f in needed):
            reasons["no_usable_vector"] += 1

    def choose(**kw):
        if kind == KIND:
            return select(keys, books, vectors_of["summary"], vectors_of["method"], slots=slots, top=top, block=block, **kw)
        if kind == ALIKE:
            return select(keys, books, vectors_of["summary"], vectors_of["summary"], slots=slots, top=top, block=block, **kw)
        return select_same_problem(keys, books, vectors_of["summary"], vectors_of["problem"], vectors_of["method"], slots=slots, top=top, block=block, **kw)

    chosen = choose()
    without = choose(use_floor=False)
    left_out = set(chosen["left_out"])
    processed = [k for k in keys if k not in left_out]
    degree, farthest = {}, set()
    for a, b, closeness, wording, band, *_ in chosen["links"]:
        for x in (a, b):
            degree[x] = degree.get(x, 0) + 1
            if band == 0:
                farthest.add(x)
    meta = {"format": str(FORMAT), "kind": kind, "vectors_model": vmeta["model"], "vectors_configured": vmeta["configured"],
            "vectors_dimension": vmeta["dimension"], "vectors_built": vmeta["built"], "vectors_document_prefix_sha256": vmeta["document_prefix_sha256"],
            "edges": json.dumps(chosen["edges"]), "median": json.dumps(chosen["median"]), "pairs": str(chosen["pairs"]), "slots": str(slots), "top": str(top),
            "bands": str(BANDS), "built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "numpy": np.__version__}
    no_extra = set(chosen["without_extra"])
    theme_rows = [_theme_row(k, by_theme[k], kind, no_extra, degree.get(k, 0)) for k in processed]
    link_rows = [(*a, *b, *rest) for a, b, *rest in chosen["links"]]
    generation, replaced = _publish(index_root, meta, theme_rows, link_rows, kind=kind)
    return {"themes_in_vectors_file": len(keys), "themes_processed": len(processed), "themes_with_links": len(degree),
            "themes_with_no_link": len(processed) - len(degree), "left_out": len(left_out), "left_out_reasons": reasons, "links": len(chosen["links"]),
            "links_without_floor": len(without["links"]), "links_at_or_under_the_floor": sum(1 for link in without["links"] if link[2] <= without["median"]),
            "no_link_in_farthest_band": len(processed) - len(farthest), "edges": chosen["edges"], "median": chosen["median"], "pairs": chosen["pairs"],
            "generation": generation, "replaced": replaced}


def _fit_meta(vmeta, edges, median, pairs, slots, top, least, given_cap, no_provider, np):
    return {"format": str(FORMAT), "kind": FIT, "vectors_model": vmeta["model"], "vectors_configured": vmeta["configured"], "vectors_dimension": vmeta["dimension"],
            "vectors_built": vmeta["built"], "vectors_document_prefix_sha256": vmeta["document_prefix_sha256"], "edges": json.dumps(edges), "median": json.dumps(median),
            "pairs": str(pairs), "slots": str(slots), "top": str(top), "bands": str(BANDS), "built": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "numpy": np.__version__, "least": str(least), "given_cap": str(given_cap), "no_provider": str(no_provider)}


def _fit_degree(links):
    degree, incoming = {}, {}
    for a, b, *_ in links:
        for x in (a, b):
            degree[x] = degree.get(x, 0) + 1
        incoming[b] = incoming.get(b, 0) + 1
    return degree, incoming


def _fit_theme_row(key, row, halves, links):
    """The row of a theme in the file of "fit together": the hash of the provides and of the needs text where the theme was linked by that half (a text and a usable vector),
    and the empty string where it was not, then the hash of the summary (the plan `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`, "How a row
    records an absent half")."""
    provides, needs = halves
    return (key[0], key[1], key[2], row["theme_generation"], row["hashes"]["provides"] if provides else "", row["hashes"]["needs"] if needs else "",
            row["hashes"]["summary"], links)


def _fit_halves(halves):
    """`{"both", "provider_only", "needer_only"}`: three counts of the themes in the weave of "fit together", apart, whose sum is the number of its themes."""
    out = {"both": 0, "provider_only": 0, "needer_only": 0}
    for provides, needs in halves.values():
        out["both" if provides and needs else "provider_only" if provides else "needer_only"] += 1
    return out


def _fit_reasons(left_out, by_theme):
    """Why each theme left out of "fit together" was, one reason each, in this order: `no_text` when it has no summary text or no text for either half, and otherwise
    `no_usable_vector` (it has a summary text and a text for a half, but not a usable summary and a usable half)."""
    reasons = {"no_text": 0, "no_usable_vector": 0}
    for key in left_out:
        hashes = by_theme[key]["hashes"]
        reasons["no_text" if "summary" not in hashes or ("provides" not in hashes and "needs" not in hashes) else "no_usable_vector"] += 1
    return reasons


def _build_fit(index_root, slots, top, block, np, vmeta, by_theme, keys, books, vectors_of):
    """The build of "fit together": one selection (`select_fit_together`, earned and given links), not a second one without the floor; what the floor leaves out is not
    counted here (the plan, choice 8)."""
    chosen = select_fit_together(keys, books, vectors_of["summary"], vectors_of["provides"], vectors_of["needs"], slots=slots, top=top, block=block)
    left_out = set(chosen["left_out"])
    processed = [k for k in keys if k not in left_out]
    degree, incoming = _fit_degree(chosen["links"])
    meta = _fit_meta(vmeta, chosen["edges"], chosen["median"], chosen["pairs"], slots, top, chosen["least"], chosen["given_cap"], chosen["no_provider"], np)
    theme_rows = [_fit_theme_row(k, by_theme[k], chosen["halves"][k], degree.get(k, 0)) for k in processed]
    link_rows = [(*a, *b, *rest) for a, b, *rest in chosen["links"]]
    generation, replaced = _publish(index_root, meta, theme_rows, link_rows, kind=FIT)
    return {"themes_in_vectors_file": len(keys), "themes_processed": len(processed), "themes_with_links": len(degree),
            "themes_with_no_link": len(processed) - len(degree), "halves": _fit_halves(chosen["halves"]), "left_out": len(left_out),
            "left_out_reasons": _fit_reasons(sorted(left_out), by_theme), "links": len(chosen["links"]),
            "given": chosen["given"], "no_provider": chosen["no_provider"], "themes_with_no_incoming_link": len(processed) - len(incoming),
            "edges": chosen["edges"], "median": chosen["median"], "pairs": chosen["pairs"], "least": chosen["least"], "given_cap": chosen["given_cap"],
            "generation": generation, "replaced": replaced}


# --- what is waiting, and the repair

REPAIR_SHARE = Fraction(1, 20)   # a repair is due when the themes waiting reach this share of the themes in the weave, and a full build is needed when more than this share changed
REPAIR_DAYS = 30                 # or when the oldest waiting book was added this many days ago


def _theme_row(key, row, kind, without, links):
    """The row of a theme in a file of a symmetric kind: the hashes of the texts the kind records, the method of "same problem" recorded empty for a theme in `without`
    (linked with no usable method vector), so that the file records what was used and not only what the theme holds."""
    return (key[0], key[1], key[2], row["theme_generation"], *("" if h in _optional(kind) and key in without else row["hashes"][h] for h in _SPECS[kind]["hashes"]), links)


def _same_theme(row, recorded, kind=KIND, usable=None):
    """Whether the theme of the vectors file is the one the weave recorded: its generation and the hashes of the texts that the kind records. For "fit together" a half is
    compared by the value it would be recorded as now: the hash of its text if it has a text and a usable vector, and the empty string if not, so that a theme the weave
    linked by one half is the same theme while nothing changes, and one whose half gains or loses a usable vector is not. `usable(field)` says whether the half has a usable
    vector now and is asked of each half with a text; without it, a half is taken to have a usable vector exactly when the weave recorded it by its hash, so only a change
    of text is seen."""
    hashes = _SPECS[kind]["hashes"]
    optional = _optional(kind)       # the halves of "fit together", the method of "same problem"

    def now(h):
        value = row["hashes"].get(h)
        if h not in optional:
            return value
        if value is None:
            return ""
        return value if (usable(h) if usable is not None else recorded[f"{h}_sha256"] != "") else ""
    return ((row["theme_generation"], *(now(h) for h in hashes))
            == (recorded["theme_generation"], *(recorded[f"{h}_sha256"] for h in hashes)))


def _age_in_days(store, books, now):
    """The age in days of the oldest of the books (when it was added, from the store, read only), or `None` if no age can be had."""
    oldest = None
    for book in sorted(books):
        try:
            added = store.read_book(book).get("added")
        except KbError:
            continue
        if not isinstance(added, str) or not themevectors._BUILT.fullmatch(added):
            continue
        try:
            age = (now - datetime.fromisoformat(added)).total_seconds() / 86400
        except (ValueError, OverflowError):      # it has the form of a date and is not one (month 13, year 0)
            continue
        oldest = age if oldest is None else max(oldest, age)
    return oldest


def _inspect(index_root, cfg, store, now, np=None, kind=KIND):
    """What the weave in place and the file of vectors say about each other: `{"made", "vmeta", "entry", "by_theme", "wanted", "new", "changed", "gone", "left_out", "status"}`.
    `new` are the themes of the vectors file that the weave did not process and that have a vector that counts of each part the kind needs (`_needed`; by halves for fit together), `left_out` those it did not
    process and that have not, `changed` those it processed whose generation or text is not what it recorded, `gone` those it processed that are no longer in the file. `wanted` is the
    vectors, only if `np` is given (for a repair). The numbers of the status are worked out from these."""
    fields = _SPECS[_kind(kind)]["fields"]
    with _vectors_file(index_root, cfg) as (conn, entry, vmeta, by_theme):
        made = read(path_of(index_root, kind), kind)
        wanted = _usable_vectors(np, conn, entry, by_theme, fields) if np is not None else None
        judged = judge(conn, entry, vmeta, by_theme, made, store, now, kind=kind, wanted=wanted)
    return {"made": made, "vmeta": vmeta, "entry": entry, "by_theme": by_theme, "wanted": wanted, **judged}


def judge(conn, entry, vmeta, by_theme, made, store, now=None, kind=KIND, wanted=None):
    """The rule of `status`, worked out from what a caller has already read: the file of vectors open as `conn` (with its checked `entry` and `vmeta`, and its themes as
    `by_theme`, `{key: row}`), the weave of `kind` as `read` gives it, and the library `store`, asked only for the date a waiting book was added. `wanted` is the usable vectors
    when a repair has them; without it each theme not in the weave is looked up in the file, one query each. Sends nothing and needs no numpy. Returns `{"new", "changed",
    "gone", "left_out", "status"}`, the status being what `status` prints. `show` and the walk take their warning from it (`warning_of`)."""
    now = now if now is not None else datetime.now(timezone.utc)
    fields = _SPECS[_kind(kind)]["fields"]
    in_weave = {t["key"]: t for t in made["themes"]}
    new, left_out = [], []
    for key in sorted(by_theme):
        if key in in_weave:
            continue
        have = {f for f in fields if (key, f) in wanted} if wanted is not None else _usable_fields(conn, by_theme[key], entry["dimension"], fields)
        usable = _in_fit(have) if kind == FIT else set(_needed(kind)) <= have
        (new if usable else left_out).append(key)

    def usable_now(key, recorded):
        """For a kind with optional parts (the halves of "fit together", the method of "same problem"), whether such a part of a theme of the weave has a usable vector now (`_same_theme`), asked the same way by `status`, `show`, the walk and the
        repair, so that they agree on which themes changed: a half recorded by its hash is taken as usable while its text is the same, and only a half recorded empty that
        now has a text is looked up (in `wanted` when a repair has every vector, else one query for the theme). So a half that gains a usable vector is a change, and the
        loss of a vector under an unchanged text is not: the repair finds it apart and links the theme again by its halves (`themes_lost_vectors`), as for the other kinds,
        since looking up every vector would add seconds to every call."""
        found = []

        def probe(h):
            if recorded[f"{h}_sha256"] != "":
                return True
            if wanted is not None:
                return (key, h) in wanted
            if not found:
                found.append(_usable_fields(conn, by_theme[key], entry["dimension"], _optional(kind)))
            return h in found[0]
        return probe
    changed = [k for k, t in sorted(in_weave.items())
               if k in by_theme and not _same_theme(by_theme[k], t, kind, usable=usable_now(k, t) if _optional(kind) else None)]
    gone = [k for k in sorted(in_weave) if k not in by_theme]
    wmeta = made["meta"]
    processed = len(in_weave)
    full, why_full = False, []
    if (wmeta["vectors_model"], wmeta["vectors_configured"], wmeta["vectors_dimension"], wmeta["vectors_document_prefix_sha256"]) != (
            vmeta["model"], vmeta["configured"], int(vmeta["dimension"]), vmeta["document_prefix_sha256"]):
        full, why_full = True, why_full + ["the weave was made from vectors of another model, dimension or document prefix than the file of vectors now holds"]
    if wmeta["edges"] is None or wmeta["median"] is None:
        full, why_full = True, why_full + ["the weave has no edges or median to repair with"]
    moved = len(changed) + len(gone)
    if processed and Fraction(moved, processed) > REPAIR_SHARE:
        full, why_full = True, why_full + [f"{moved} of the {processed} themes of the weave changed or are gone, more than {float(REPAIR_SHARE) * 100:g} percent"]
    waiting = len(new) + len(changed)
    age = _age_in_days(store, {k[0] for k in new + changed}, now) if waiting else None
    due, why_due = False, []
    if not full and waiting:
        if not processed or Fraction(waiting, processed) >= REPAIR_SHARE:
            due, why_due = True, why_due + [f"{waiting} themes are waiting, {float(REPAIR_SHARE) * 100:g} percent or more of the {processed} of the weave"]
        if age is not None and age >= REPAIR_DAYS:
            due, why_due = True, why_due + [f"the oldest waiting book was added {age:.1f} days ago, {REPAIR_DAYS} days or more"]
    degree_zero = sum(1 for t in made["themes"] if t["links"] == 0)
    status = {"weave": {"generation": wmeta["generation"], "built": wmeta["built"], "vectors_built": wmeta["vectors_built"]},
              "themes_in_vectors_file": len(by_theme), "themes_in_weave": processed, "themes_with_no_link": degree_zero,
              "waiting": {"new": len(new), "changed": len(changed), "total": waiting}, "left_out": len(left_out), "left_out_note": LEFT_OUT_NOTES[kind], "gone": len(gone),
              "changed_or_gone_share": (moved / processed) if processed else 0.0, "full_build_needed": full, "full_build_because": why_full,
              "repair_due": due, "repair_due_because": why_due, "oldest_waiting_days": age,
              "limits": {"share": float(REPAIR_SHARE), "days": REPAIR_DAYS},
              "next": (f"a full build is needed: run `{_command(kind)}`" if full else
                       f"a repair is due: run `{_command(kind, 'repair')}`" if due else
                       "nothing is due" if not waiting else "themes are waiting, but a repair is not due yet (`repair --now` goes on)")}
    if kind == FIT:
        status["halves"] = _fit_halves({t["key"]: _recorded_halves(t) for t in made["themes"]})
    return {"new": new, "changed": changed, "gone": gone, "left_out": left_out, "status": status}


def warning_of(state):
    """The warning a reader of the weave is given, from what `judge` (or `status`) says: none unless a full build is needed or a repair is due, and then the reasons and the
    command to run. Themes that wait below the share and the age are not a warning: the weave is mended when the rule says so."""
    if state["full_build_needed"]:
        return "the weave needs a full build: " + "; ".join(state["full_build_because"]) + "; " + state["next"]
    if state["repair_due"]:
        return "the weave is behind: " + "; ".join(state["repair_due_because"]) + "; " + state["next"]
    return None


def standing(state):
    """What a reader is told of where the weave stands, from what `judge` says: the themes waiting to be linked (new and changed), those left out for having no usable
    vectors (no repair links them) with the kind's fixed note on what that number means (`left_out_note`), and whether a repair is due or a full build is needed."""
    return {"waiting": state["waiting"]["total"], "left_out": state["left_out"], "left_out_note": state["left_out_note"], "repair_due": state["repair_due"],
            "full_build_needed": state["full_build_needed"]}


def link_hint(state, kind=KIND):
    """The command that links the themes that wait: the build when a full build is needed (a repair is then refused), else the repair, which `--now` runs before it is due."""
    return f"run `{_command(kind)}`, since a full build is needed" if state["full_build_needed"] else f"run `{_command(kind, 'repair')} --now`"


def status(index_root, cfg, store, now=None, kind=KIND):
    """What is waiting to be linked, and whether a repair is due or a full build is needed. Reads the file of the vectors, the weave and (for the age of a book, which it
    asks of `store`: `read_book` only) the library, all read-only; sends nothing to any model and needs no numpy. A theme the weave processed that ended with no link is counted
    apart (`themes_with_no_link`) and never waits; a theme it could not link because it has no usable vector of each of the kind's texts (`_SPECS`: the summary and the method; for "same problem" the summary and the problem, the method being optional; for "fit together" the summary and at least one of the provides and the needs, by halves; for "alike" the summary alone) is counted apart too (`left_out`) and never waits.
    The themes that wait are the new ones and those whose generation or text changed (a changed book is removed and added again); the themes that are gone are counted and
    alone make nothing due. A repair is due when the waiting themes are 5 percent or more of the themes of the weave, or the oldest waiting book was added 30 days ago or more;
    a full build is needed instead when more than 5 percent of the themes of the weave changed or are gone, or the vectors are of another model, dimension or prefix."""
    _kind(kind)
    return _inspect(index_root, cfg, store, now, kind=kind)["status"]


def repair(index_root, cfg, store, now=None, force=False, kind=KIND):
    """Add the themes that wait to the weave in place (`repair_links`: new themes and changed ones are linked, the links of changed and gone themes are dropped, the band edges
    and the median and the slots are the weave's own) and put the result in place as the next generation, keeping the generation before as it was. The new file is written and
    renamed and the old one is never written in place. Refused, with nothing written: when a full build is needed (even if `force`), when nothing is waiting and nothing is
    gone, when no repair is due unless `force`, and when the weave in place changed while the repair was worked out. Needs numpy. Returns the counts."""
    _kind(kind)
    spec = _SPECS[kind]
    fields = spec["fields"]
    np = _np()
    info = _inspect(index_root, cfg, store, now, np=np, kind=kind)
    state = info["status"]
    if state["full_build_needed"]:
        raise KbError("a full build is needed, not a repair (" + "; ".join(state["full_build_because"]) + f"): run `{_command(kind)}`")
    if not state["waiting"]["total"] and not state["gone"]:
        raise KbError("nothing is waiting to be linked and no theme is gone, so there is nothing to repair")
    if not state["repair_due"] and not force:
        raise KbError("no repair is due (" + state["next"] + f"); `{_command(kind, 'repair')} --now` goes on")
    made, by_theme, wanted = info["made"], info["by_theme"], info["wanted"]
    meta = made["meta"]
    _refuse_the_last_generation(meta["generation"], path_of(index_root, kind), os.path.basename(previous_path_of(index_root, kind)))
    if kind == FIT:       # by halves: a usable summary and at least one usable half (the repair puts each half in or leaves it out as `_prepare_fit` does)
        keys = [k for k in sorted(by_theme) if _in_fit({f for f in fields if (k, f) in wanted})]
    else:                 # every needed part; the method of "same problem" is optional
        keys = [k for k in sorted(by_theme) if all((k, f) in wanted for f in _needed(kind))]
    kept, changed = set(keys), set(info["changed"])
    unusable_changed = [k for k in info["changed"] if k not in kept]
    old_keys = {t["key"] for t in made["themes"]}
    lost_vectors = [k for k in sorted(old_keys) if k in by_theme and k not in kept and k not in changed]   # unchanged, but a vector of one of the kind's texts no longer counts
    removed = changed | set(info["gone"])      # a theme that lost its vectors is not in `keys`, so its links are dropped with the others
    added = set(info["new"]) | (changed & kept)
    if _optional(kind):  # unchanged and still in the weave, but a half of "fit together", or the method of "same problem", recorded by its hash no longer has a usable
                         # vector: linked again by the parts it has now
        lost_half = [t["key"] for t in made["themes"] if t["key"] in kept and t["key"] not in changed
                     and any(t[f"{h}_sha256"] != "" and (t["key"], h) not in wanted for h in _optional(kind))]
        moved = len(changed) + len(info["gone"]) + len(lost_half)       # a theme linked again counts toward the share of a full build, as a changed one does
        if old_keys and Fraction(moved, len(old_keys)) > REPAIR_SHARE:
            lost = "the vector of a half" if kind == FIT else "the vector of its method"
            raise KbError(f"a full build is needed, not a repair ({moved} of the {len(old_keys)} themes of the weave changed, are gone or lost {lost}, "
                          f"more than {float(REPAIR_SHARE) * 100:g} percent): run `{_command(kind)}`")
        lost_vectors += lost_half
        removed |= set(lost_half)
        added |= set(lost_half)
    vectors_of = {f: [wanted.get((k, f)) for k in keys] for f in fields}
    if kind == FIT:
        result = repair_fit_links(keys, [k[0] for k in keys], vectors_of["summary"], vectors_of["provides"], vectors_of["needs"], made["links"], meta["edges"],
                                  meta["median"], removed, added, slots=meta["slots"], top=meta["top"], least=meta["least"], given_cap=meta["given_cap"])
        degree, _ = _fit_degree(result["links"])
        new_meta = _fit_meta(info["vmeta"], meta["edges"], meta["median"], result["pairs"], meta["slots"], meta["top"],
                             meta["least"], meta["given_cap"], result["no_provider"], np)
        theme_rows = [_fit_theme_row(k, by_theme[k], result["halves"][k], degree.get(k, 0)) for k in keys]
        link_rows = [(*a, *b, *rest) for a, b, *rest in result["links"]]
        generation, _ = _publish(index_root, new_meta, theme_rows, link_rows, expect_generation=meta["generation"], kind=kind)
        return {"generation": generation, "themes_in_weave": len(keys), "themes_added": len(info["new"]), "themes_changed": len(info["changed"]),
                "themes_gone": len(info["gone"]), "themes_left_out_now": len(info["left_out"]) + len(unusable_changed), "themes_lost_vectors": len(lost_vectors),
                "links_before": len(made["links"]), "links": len(result["links"]), "links_dropped": result["dropped"], "links_added": result["added"],
                "themes_that_lost_a_link": result["touched"], "given": result["given"], "no_provider": result["no_provider"],
                "halves": _fit_halves(result["halves"]), "repair_due_because": state["repair_due_because"] or ["told to go on"]}
    if kind == KIND:
        result = repair_links(keys, [k[0] for k in keys], vectors_of["summary"], vectors_of["method"], made["links"],
                              meta["edges"], meta["median"], removed, added, slots=meta["slots"], top=meta["top"])
    elif kind == ALIKE:
        result = repair_links(keys, [k[0] for k in keys], vectors_of["summary"], vectors_of["summary"], made["links"],
                              meta["edges"], meta["median"], removed, added, slots=meta["slots"], top=meta["top"])
    else:
        result = repair_links(keys, [k[0] for k in keys], vectors_of["summary"], vectors_of["problem"], made["links"],
                              meta["edges"], meta["median"], removed, added, slots=meta["slots"], top=meta["top"], extras=vectors_of["method"])
    degree = {}
    for a, b, *_ in result["links"]:
        for x in (a, b):
            degree[x] = degree.get(x, 0) + 1
    per_book = {}
    for k in keys:
        per_book[k[0]] = per_book.get(k[0], 0) + 1
    vmeta = info["vmeta"]
    new_meta = {"format": str(FORMAT), "kind": kind, "vectors_model": vmeta["model"], "vectors_configured": vmeta["configured"], "vectors_dimension": vmeta["dimension"],
                "vectors_built": vmeta["built"], "vectors_document_prefix_sha256": vmeta["document_prefix_sha256"], "edges": json.dumps(meta["edges"]),
                "median": json.dumps(meta["median"]), "pairs": str((len(keys) ** 2 - sum(c * c for c in per_book.values())) // 2), "slots": str(meta["slots"]),
                "top": str(meta["top"]), "bands": str(BANDS), "built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "numpy": np.__version__}
    no_extra = set(result["without_extra"])
    theme_rows = [_theme_row(k, by_theme[k], kind, no_extra, degree.get(k, 0)) for k in keys]
    link_rows = [(*a, *b, *rest) for a, b, *rest in result["links"]]
    generation, _ = _publish(index_root, new_meta, theme_rows, link_rows, expect_generation=meta["generation"], kind=kind)
    return {"generation": generation, "themes_in_weave": len(keys), "themes_added": len(info["new"]), "themes_changed": len(info["changed"]),
            "themes_gone": len(info["gone"]), "themes_left_out_now": len(info["left_out"]) + len(unusable_changed), "themes_lost_vectors": len(lost_vectors), "links_before": len(made["links"]),
            "links": len(result["links"]), "links_dropped": result["dropped"], "links_added": result["added"], "themes_that_lost_a_link": result["touched"],
            "repair_due_because": state["repair_due_because"] or ["told to go on"]}


# --- looking at the links of a theme

BAND_NAMES = ("wording-farthest", "second", "third", "wording-nearest")
ABOUT = ("closeness is how close the method texts of the two themes are (1 is the same direction); wording_closeness is how close their summaries, the book's own words, "
         "are (so a low number means far apart in wording), and a link with a high closeness and a low wording_closeness is a theme that works the same way and is said in other words. A link is a lead, not a finding; the numbers "
         "say how the pair was found and are not a judgement of whether it is useful.")


ABOUT_PROBLEM = ("closeness is how close the problem texts of the two themes are (1 is the same direction), so a link says the two themes are about the same problem; "
                 "method_closeness is how close their method texts are, so a low number means the problem was solved another way, and it is null when one of the two themes has "
                 "no method or no usable vector for it, so nothing is known of how the methods differ (it decides nothing: a link whose methods are alike is "
                 "kept, and the number is there for you to read); wording_closeness is how close their summaries, the book's own words, are (a low number means far apart in wording). "
                 "A link is a lead, not a finding; the numbers say how the pair was found and are not a judgement of whether it is useful.")


def _theme_result(row, score, first="method"):
    """A theme as the search shows it (`themevectors.result_of`: every text of the file cleaned, the marked fields between the untrusted-text markers), with the text of the
    part `first` as the matched text (the method for the first kind, the problem for the second), or the summary if the theme has no such text any more."""
    texts = themevectors.texts_of(row["theme"])
    for field in (first, "summary"):
        if field in texts:
            return themevectors.result_of(row, score, field)
    return {"book_id": row["book_id"], "version_id": row["version_id"], "theme_id": row["theme_id"], "missing": True, "reason": f"the theme has no {first} or summary text"}


ABOUT_FIT = ("a link runs from the theme that provides to the theme that needs: closeness is how close the provides text of the first is to the needs text of the second (1 is "
             "the same direction), so a link says one theme offers what the other is missing; direction says whether this theme is the one that provides (out) or the one that "
             "needs (in), and both directions between two themes may be there; wording_closeness is how close their summaries, the book's own words, are (a low number means far "
             "apart in wording). A link marked given was not earned: it was given so that a theme that needs has at least a few providers, may be below the floor "
             "of strength, and is the best that was free, not necessarily a strong match. A link is a lead, not a finding; the numbers say how the pair was found and are not a judgement of whether it is useful.")


ABOUT_ALIKE = ("closeness is how close the summaries of the two themes are, the book's own words (1 is the same direction), so a link says the two themes are about a similar "
               "subject; wording_closeness is the same number, because the bands are cut by it, so every link is in one of the two wording-nearest bands. This weave is a "
               "reference for the neighbourhood of a theme in its own field, walked only on request and one step. A link is a lead, not a finding; the numbers say how the pair was found and are "
               "not a judgement of whether it is useful.")


def _text_of(row, field):
    """The `field` text of a theme as the search shows it (cleaned, with its mark), or `None` if the theme has none."""
    if row is None or field not in themevectors.texts_of(row["theme"]):
        return None
    shown = themevectors.result_of(row, None, field)
    return {"excerpt": shown["excerpt"], "mark": shown["excerpt_mark"]}


def _method_of(row):
    """The method text of a theme as the search shows it (cleaned, with its mark), or `None` if the theme has none: shown beside the problem in the weave of "same problem"."""
    return _text_of(row, "method")


def _in_fit(have):
    """Whether a theme whose vectors that count are the fields `have` is in the weave of "fit together": a usable summary and at least one usable half (plan
    `2026-12-04-let-a-theme-join-the-weave-of-fit-together-by-the-half-it-has`)."""
    return "summary" in have and ("provides" in have or "needs" in have)


def _recorded_halves(theme):
    """`(may provide, may need)` of a theme of the file of "fit together", as its row records them: a half is recorded empty where the theme was not linked by it."""
    return theme["provides_sha256"] != "", theme["needs_sha256"] != ""


def _usable_fields(conn, row, dimension, fields):
    """The fields of `fields` for which the file of theme vectors holds, for this theme, a vector that counts (of the text the theme still has, of the right length, finite and
    not all zero): one query."""
    have = set()
    try:
        for field, sha, blob in conn.execute(f"SELECT field, text_sha256, vector FROM vectors WHERE book_id = ? AND version_id = ? AND theme_id = ? "
                                             f"AND field IN ({', '.join('?' * len(fields))})", (row["book_id"], row["version_id"], row["theme_id"], *fields)):
            if row["hashes"].get(field) == sha:
                try:
                    themevectors.unpack(blob, dimension)
                    have.add(field)
                except KbError:
                    pass
    except sqlite3.Error as e:
        raise KbError(f"the file of theme vectors cannot be read ({e})") from None
    return have


def show(index_root, cfg, store, book_id, theme_id, version_id=None, kind=KIND, now=None):
    """The links of one theme in the weave, by band, each with the other theme as the search shows a theme and what the link is (its kind, the method closeness, the wording
    closeness and the texts that were matched). Reads the file of the theme vectors and the weave read-only, sends nothing to any model and needs no numpy. A theme that is not
    in the weave, or not in the file of vectors, is a refusal that says which: no such theme (the ids are those `theme-search` prints), one that came after the weave (not yet
    linked: build again), one the build left out because it has no usable vector of each part the kind needs (`_needed`; for fit together: no usable summary, or neither half; a build cannot help: the vectors must be made), or one that is no longer in
    the file of vectors. Where the weave stands is the rule of `status` (`judge`), worked out from what is read here and from the library `store`, asked only for the date a
    waiting book was added: `weave` says how many themes wait and how many are left out, and a `warning`, first in what is printed, is given only when a repair is due or a full
    build is needed, with the reasons and the command (`now` stands for the time in tests). The numbers of the weave are not worked out again from the vectors here. The theme is
    named by its book and its id (and its version if the file holds more than one)."""
    _kind(kind)
    fields, first = _SPECS[kind]["fields"], {KIND: "method", PROBLEM: "problem", FIT: "summary", ALIKE: "summary"}[kind]
    again = _again(kind)
    if (not isinstance(book_id, str) or not ids._ID.fullmatch(book_id) or not isinstance(theme_id, str) or not themevectors._THEME_ID.fullmatch(theme_id)
            or (version_id is not None and (not isinstance(version_id, str) or not themevectors._VERSION.fullmatch(version_id)))):
        raise KbError("a theme is named by the id of its book and its own id (and its version, if the book has more than one): these are not ids")
    name, _ = models.choose(cfg, "card-embed")
    entry = models.registry(cfg)[name]
    with closing(themevectors.connect(themevectors.path_of(index_root), readonly=True)) as conn:
        vmeta = themevectors.check_entry(conn, entry)
        rows = themevectors.read_themes(conn)
        themevectors.check_vector_rows(conn)
        made = read(path_of(index_root, kind), kind)
        by_key = {(r["book_id"], r["version_id"], r["theme_id"]): r for r in rows}
        in_weave = {t["key"]: t for t in made["themes"]}

        def named(keys):
            return [k for k in keys if k[0] == book_id and k[2] == theme_id and (version_id is None or k[1] == version_id)]

        in_file, in_links = named(by_key), named(in_weave)
        if len(in_file) > 1 or (not in_file and len(in_links) > 1):
            raise KbError("the theme is in more than one version of its book: name the version")
        if not in_file and not in_links:
            raise KbError("no such theme in the file of theme vectors or in the weave (the ids are those `python3 -m kb theme-search` prints)")
        key = (in_file or in_links)[0]
        if key not in by_key:
            raise KbError(f"the theme is in the weave but no longer in the file of theme vectors: {again}")
        if key not in in_weave:
            have = _usable_fields(conn, by_key[key], entry["dimension"], fields)
            if not (_in_fit(have) if kind == FIT else set(_needed(kind)) <= have):
                names = ("summary vector, or neither a usable provides nor a usable needs vector" if kind == FIT
                         else " vector or ".join(_needed(kind)) + " vector")
                raise KbError(f"the theme was left out of the weave: it has no usable {names} (its text is missing, or its vector is stale or not "
                              "usable), and building the weave again does not change that; the vectors are made by `python3 -m kb theme-vectors`")
            raise KbError(f"the theme is not yet linked: the weave was made before it was in the file of theme vectors: {again}")
        state = judge(conn, entry, vmeta, by_key, made, store, now, kind=kind)["status"]
    wmeta = made["meta"]
    note = warning_of(state)
    centre = _theme_result(by_key[key], None, first)
    if kind == FIT:
        centre["provides"], centre["needs"] = _text_of(by_key[key], "provides"), _text_of(by_key[key], "needs")
        may_provide, may_need = _recorded_halves(in_weave[key])
        centre["halves"] = "both" if may_provide and may_need else "provider_only" if may_provide else "needer_only"
        centre["halves_note"] = {"both": "it provides and needs, so it has links out and links in",
                                 "provider_only": "it only provides (it has no usable needs), so it has links out only",
                                 "needer_only": "it only needs (it has no usable provides), so it has links in only"}[centre["halves"]]
    elif kind == PROBLEM:
        centre["method"] = _method_of(by_key[key])
    bands = [({"band": b, "name": BAND_NAMES[b], "out": [], "in": []} if kind == FIT else {"band": b, "name": BAND_NAMES[b], "links": []}) for b in range(BANDS)]
    # the links of "fit together" are kept apart by direction (choice 7): those this theme provides to, and those that provide to it
    total = 0
    for a, b, closeness, wording, band, *more in made["links"]:
        if key not in (a, b):
            continue
        other = b if a == key else a
        row = by_key.get(other)
        shown = _theme_result(row, closeness / SCALE, first) if row is not None else {
            "book_id": other[0], "version_id": other[1], "theme_id": other[2], "missing": True, "reason": "the theme is no longer in the file of theme vectors"}
        link = {"closeness": closeness / SCALE, "wording_closeness": wording / SCALE, "kind": kind,
                "matched": {"this": centre.get("excerpt_field", first), "other": shown.get("excerpt_field", first)}, "theme": shown}
        if kind == FIT:
            link["direction"] = "out" if a == key else "in"
            link["given"] = bool(more[0])
            link["matched"] = {"this": "provides" if a == key else "needs", "other": "needs" if a == key else "provides"}
            link["provides"], link["needs"] = _text_of(by_key.get(a), "provides"), _text_of(by_key.get(b), "needs")
        elif kind == PROBLEM:
            link["method_closeness"] = None if more[0] is None else more[0] / SCALE
            link["method"] = {"this": _method_of(by_key[key]), "other": _method_of(row) if row is not None else None}
        bands[band][link["direction"] if kind == FIT else "links"].append(link)
        total += 1
    return {"warning": note, "weave": {"kind": kind, "generation": wmeta["generation"], "built": wmeta["built"], "vectors_built": wmeta["vectors_built"],
                                       **standing(state), "note": note, "about": {KIND: ABOUT, PROBLEM: ABOUT_PROBLEM, FIT: ABOUT_FIT, ALIKE: ABOUT_ALIKE}[kind]}, "theme": centre, "links": total, "bands": bands}
