"""The crawl topics that agents add, beside the owner's seed topics, within a backlog of a few days (`docs/specs/crawl-topics.md`; the
decisions `2026-12-04-agents-add-crawl-topics-within-a-bound` and `2026-12-05-serve-agent-topics-first-within-a-backlog-of-days`).

One SQLite file in the index root, outside what the crawl approval's digest covers, so that adding a topic does not stop the crawl:

    crawl/agent-topics.sqlite
      topics     one row per topic ever added: its text as stored, its key (the text without case or spacing), the project and the
                 reason of its last add, when it was last added, when it expires, and when the owner removed it (or null)
      events     one row per add and per renewal, kept for good
      finishes   one row each time the crawl found a topic loaded (its books are available) or unserved (its searches find nothing)
      fulfillments  one row each time the agent that asked for a topic said its request is served, with its reason
      questions  the test questions of a topic, which the crawl writes and reads back, each with its best closeness to an available
                 book (or null until it is measured)

**States.** A topic is live from its add until it expires or the owner removes it. A live topic is outstanding until a finish later
than its last add or renewal says it is loaded or unserved, or a fulfillment that late says it is fulfilled; a renewal makes a finished
topic outstanding again. A fulfillment is an agent's word, so it does not count in the rate below and is not an end for the shelves. So the state is worked
out from the events and the finishes, never stored apart from them, and a removed or expired topic stops being outstanding at once.

**The bound.** An add, or a renewal of a finished topic, is refused when the outstanding topics with it would pass the ceiling over all
projects (`max_outstanding`) or the backstop of its project (`max_per_project`), or when its project's backlog with it would pass
`backlog_days` (the decision of 2026-12-27: other projects' topics do not count against it). A project's backlog is its outstanding
topics over the rate at which topics finish, over all projects: the finishes of the last `rate_window_days`, per day of that window, never
under `start_rate` (the owner's floor of 2026-12-05, so the rate is `start_rate` until enough topics have finished) nor over
`max_outstanding` over `backlog_days` (so that finish times written by other means loosen the bound only up to the backstop).

Everything here is text from an agent, or from a model, and goes out later as search words, so it is checked when it is stored
(`check_topic`), and the crawl checks it again when it reads the store and bounds what it reads (`for_refill`). Every write, the
command's and the crawl's, is one transaction (`BEGIN IMMEDIATE`) on a file that is not a link and that no one but its owner can write,
so two adds at once cannot both take the last place. A store of the 2026-12-04 shape is upgraded by the first write that opens it. Times
are whole seconds since the epoch, in UTC."""

import bisect
import datetime
import json
import os
import re
import sqlite3
import unicodedata
import urllib.parse
from contextlib import closing

from . import KbError, textutil

FILE = os.path.join("crawl", "agent-topics.sqlite")
FORMAT = 3
MID_FORMAT = 2           # the shape before fulfillments (2026-12-16)
OLD_FORMAT = 1           # the shape of 2026-12-04: topics and events only
MAX_TOPIC = 300  # the limit of a seed topic (`crawltopics.MAX_TOPIC`)
MAX_PROJECT = 80
MAX_REASON = 500
MAX_QUESTIONS = 10       # the ceiling of the plan's `test_questions`
DAY = 86400
FINISHED = ("loaded", "unserved")    # what the crawl finds
FULFILLED = "fulfilled"              # what the agent that asked says
# The spec's defaults; the crawl and the `crawl-topic` command read the bound from the approved crawl plan (`crawlplan.agent_bound`).
DEFAULT_BOUND = {"expiry_days": 30, "backlog_days": 3, "start_rate": 5, "rate_window_days": 14, "max_outstanding": 60,
                 "max_per_project": 15, "max_live": 120}

_OLD_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS topics (id INTEGER PRIMARY KEY, topic TEXT NOT NULL, key TEXT NOT NULL UNIQUE, project TEXT NOT NULL, "
    "reason TEXT NOT NULL, added INTEGER NOT NULL, expires INTEGER NOT NULL, removed INTEGER)",
    "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, topic_id INTEGER NOT NULL REFERENCES topics(id), "
    "kind TEXT NOT NULL CHECK (kind IN ('add', 'renew')), at INTEGER NOT NULL, project TEXT NOT NULL, reason TEXT NOT NULL)",
)
_NEW_TABLES = (
    "CREATE TABLE IF NOT EXISTS finishes (id INTEGER PRIMARY KEY, topic_id INTEGER NOT NULL REFERENCES topics(id), "
    "state TEXT NOT NULL CHECK (state IN ('loaded', 'unserved')), at INTEGER NOT NULL)",
    "CREATE TABLE IF NOT EXISTS questions (id INTEGER PRIMARY KEY, topic_id INTEGER NOT NULL REFERENCES topics(id), "
    "question TEXT NOT NULL, at INTEGER NOT NULL, best REAL)",
)
_FULFILL_TABLE = (
    "CREATE TABLE IF NOT EXISTS fulfillments (id INTEGER PRIMARY KEY, topic_id INTEGER NOT NULL REFERENCES topics(id), "
    "at INTEGER NOT NULL, project TEXT NOT NULL, reason TEXT NOT NULL)",
)
_OLD_COLUMNS = {"topics": ["id", "topic", "key", "project", "reason", "added", "expires", "removed"],
                "events": ["id", "topic_id", "kind", "at", "project", "reason"]}
_MID_COLUMNS = dict(_OLD_COLUMNS, finishes=["id", "topic_id", "state", "at"], questions=["id", "topic_id", "question", "at", "best"])
_COLUMNS = dict(_MID_COLUMNS, fulfillments=["id", "topic_id", "at", "project", "reason"])

# A mailbox: `@` before a name of at least three characters that starts with a letter (`admin@intranet`), so that a metric such as
# `recall@k` or `nDCG@10` is not taken for one.
_EMAIL = re.compile(r"\w[\w.+-]*@[A-Za-z][\w-]{2,}")
_TLD = ("com|org|net|edu|gov|mil|int|io|ai|dev|app|co|uk|de|fr|info|biz|me|xyz|ly|us|ca|eu|jp|cn|ru|nl|au|in|ch|se|no|es|it|tv|gg|be|pl|"
        "sh|br|at|dk|fi|ie|nz|kr|tw|hk|sg|za|mx|ar|cz|gr|pt|hu|ro|il|tr|ua|cc|ws|to|site|online|tech|cloud|page|blog|"
        "local|lan|internal|home|corp|arpa")   # the last six: the names of a home or office network
# A host name of letters of either case ending in a top-level domain in small letters (`example.org`, `GitHub.com`); a product name
# whose last part is in capitals (`ASP.NET`, `Socket.IO`) is not taken for one. A host with a port starts with a letter, so that
# `ISO 9001:2015` or a time is not taken for one.
# A host may follow an underscore or a letter outside ASCII (`secret_host.com`, `\u00e9example.com`), so its start is any character that
# cannot be part of an ASCII host name. An IPv6 address has `::` or at least four groups.
_ADDRESS = re.compile(r"(?i:\b[a-z][a-z0-9+.-]*://)|(?i:\bwww\.)|(?<![A-Za-z0-9.-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.(?:" + _TLD + r")(?![A-Za-z0-9])"
                      r"|\b\d{1,3}(?:\.\d{1,3}){3}\b|(?i:\blocalhost\b)|\b[A-Za-z][A-Za-z0-9-]*:\d{2,5}\b"
                      r"|(?i:(?<![\w:])[0-9a-f]{0,4}::[0-9a-f]{0,4}(?=[\s.:]|$)|\b(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{1,4}\b)")
# A secret: a known prefix of a key, or a run of 20 characters or more that mixes letters and digits.
_SECRET = re.compile(r"(?<![A-Za-z0-9])(?:(?:sk-|ghp_|gho_|ghs_|github_pat_|xox[abpr]-|glpat-)(?=[A-Za-z0-9_-]*[0-9])[A-Za-z0-9_-]{12,}"
                     r"|(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9]))"
                     r"|(?<![A-Za-z0-9_-])(?=[A-Za-z0-9_]*[0-9])(?=[A-Za-z0-9_]*[A-Za-z])[A-Za-z0-9_]{20,}")
# (a run without a hyphen: `text-embedding-3-large` and `SARS-CoV-2-infection` are names, not keys)
_WORD = re.compile(r"[^\W_]")
_DOTS = str.maketrans({"\u3002": ".", "\uff61": ".", "\ufe52": "."})
# An absolute, home or relative path; a Windows drive (with either slash) or share; a run of segments that holds a file name (a dot
# or an underscore in a segment, `docs/specs/x.md`) or starts at a folder of the system (`Users/name/x`). Slashes between words
# (`TCP/IP`, `read/write/execute`, `model/view/controller`) are not paths.
_PATH = re.compile(r"(?:^|[\s(\[{\"'])[~.]{0,2}/\S|\b[A-Za-z]:[\\/]|\\\\"
                   r"|(?<!\S)(?:[\w.-]*/)+[\w-]*[._][\w.-]*|(?i:(?<![\w/])(?:users|home|etc|var|tmp|opt|usr|mnt|volumes|private)/[^\s/]+/)")


def path_of(index_root):
    return os.path.join(os.fspath(index_root), FILE)


def _stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _seconds(now):
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("the time is a datetime with a time zone")
    return int(now.timestamp())


def _has_break(text):
    return any(unicodedata.category(c) in ("Cc", "Zl", "Zp") for c in text)


def _normal(text):
    """Compatibility forms folded (a fullwidth letter or dot becomes the plain one), so that a check and a comparison see what a
    search engine would."""
    return unicodedata.normalize("NFKC", str(text)).translate(_DOTS)


def key_of(text):
    """A topic without case or spacing, compatibility forms folded: what two topics are compared by."""
    text = _normal(text)
    text = unicodedata.normalize("NFKD", textutil.clean(text, len(text) + 1).casefold())
    # case, spacing, punctuation and Latin accents set aside; other combining marks (a kana's voicing) are kept, so distinct words stay distinct
    return "".join(c for c in text if c.isalnum() or c in "+#" or (unicodedata.category(c).startswith("M") and not 0x300 <= ord(c) <= 0x36F))


def check_topic(raw):
    """The topic as it is stored, or a refusal that says why without repeating the text. Used when a topic is added, and again by
    the crawl when it reads the store."""
    if not isinstance(raw, str):
        raise KbError("a topic is text")
    raw = _normal(raw)
    if _has_break(raw):
        raise KbError("a topic holds a line break or control character")
    topic = textutil.clean(raw, len(raw) + 1)
    if not topic:
        raise KbError("the topic is empty once hidden characters are removed")
    if len(topic) > MAX_TOPIC:
        raise KbError(f"a topic is at most {MAX_TOPIC} characters")
    if not _WORD.search(topic):
        raise KbError("a topic holds at least one letter or digit")    # a source refuses a query without one
    if _SECRET.search(topic):
        raise KbError("a topic holds what looks like a key or a token: name a field in general words")
    if _EMAIL.search(topic):
        raise KbError("a topic holds an e-mail address: name a field in general words")
    if _ADDRESS.search(topic):
        raise KbError("a topic holds an address: name a field in general words")
    if _PATH.search(topic):
        raise KbError("a topic holds a path: name a field in general words")
    return topic


def _check_field(raw, name, limit):
    if not isinstance(raw, str):
        raise KbError(f"the {name} is text")
    raw = _normal(raw)
    if _has_break(raw):
        raise KbError(f"the {name} holds a line break or control character")
    text = textutil.clean(raw, len(raw) + 1)
    if not text:
        raise KbError(f"the {name} is empty")
    if len(text) > limit:
        raise KbError(f"the {name} is at most {limit} characters")
    return text


def _check_bound(bound):
    if not isinstance(bound, dict) or set(bound) != set(DEFAULT_BOUND) or not all(type(v) is int and v >= 1 for v in bound.values()):
        raise KbError("the bound is " + ", ".join(DEFAULT_BOUND) + ", each a whole number from 1")
    return bound


def _shape(conn):
    """'empty' for a new file, 'ok' for one of this shape, 'mid' for one from before fulfillments, 'old' for one of the 2026-12-04 shape;
    anything else is a refusal."""
    again = "the store of agent topics is not one this engine writes: move it aside and add the topics again"
    objects = conn.execute("SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if not objects and version == 0:
        return "empty"
    if any(kind in ("trigger", "view") for kind, _ in objects):
        raise KbError(again)
    tables = {name for kind, name in objects if kind == "table"}
    for shape, format_, columns in (("ok", FORMAT, _COLUMNS), ("mid", MID_FORMAT, _MID_COLUMNS), ("old", OLD_FORMAT, _OLD_COLUMNS)):
        if version == format_ and tables == set(columns):
            for table, names in columns.items():
                info = conn.execute(f"PRAGMA table_info({table})").fetchall()
                if [r[1] for r in info] != names or not (info[0][2].upper() == "INTEGER" and info[0][5] == 1):
                    raise KbError(again)       # the id is the table's key, so no two rows share one
            return shape
    raise KbError(again)


def _private(path):
    """Refuse a store that another user owns or that someone other than its owner can write: anything that can write it could plant
    topics that go out as search words, or finishes that loosen the bound."""
    st = os.stat(path, follow_symlinks=False)
    if st.st_uid != os.getuid() or st.st_mode & 0o022:
        raise KbError("the store of agent topics belongs to someone else or can be written by someone other than its owner, so it is not used")
    return st


WENT_AWAY = "the store of agent topics went away while it was read"


def _connect(index_root, create, read_only=False, existing=False):
    """A connection to the store, or None when there is none and `create` is false. With `existing` (a write that must not make a
    store), the write connection is opened with SQLite's `mode=rw`, which fails on a missing file instead of making one, and a store
    that goes away between the looks below or before that open is the refusal `WENT_AWAY`."""
    path = path_of(index_root)
    if os.path.islink(path):
        raise KbError("the store of agent topics is a link, which is not followed")
    made = False
    if not os.path.lexists(path):
        if not create:
            return None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        except FileExistsError:        # another writer made it first: it is checked as any file that exists
            pass
        else:
            os.close(fd)
            made = True
    if os.path.islink(path) or not os.path.isfile(path):
        if existing and not os.path.lexists(path):
            raise KbError(WENT_AWAY)  # gone between the look that it exists and the look at its type
        raise KbError("the store of agent topics is not a plain file")
    if made:
        os.chmod(path, 0o600, follow_symlinks=False)
    else:
        st = _private(path)
        if (create or existing) and st.st_mode & 0o077:
            os.chmod(path, st.st_mode & 0o700, follow_symlinks=False)     # no one else reads it either
    try:
        if read_only:
            conn = sqlite3.connect("file:" + urllib.parse.quote(path) + "?mode=ro", uri=True, timeout=30, isolation_level=None)
        elif existing:
            conn = sqlite3.connect("file:" + urllib.parse.quote(path) + "?mode=rw", uri=True, timeout=30, isolation_level=None)
        else:
            conn = sqlite3.connect(path, timeout=30, isolation_level=None)
    except sqlite3.Error as e:
        if existing and not os.path.lexists(path):
            raise KbError(WENT_AWAY) from None
        raise KbError(f"the store of agent topics cannot be opened ({e})") from None
    return conn


def _write(index_root, act, create=True):
    """Run `act(conn)` in one immediate transaction, the file made if it is new and upgraded if it is of the 2026-12-04 shape. A
    failure leaves the store as it was. A store from before fulfillments is upgraded in the same way. With `create` false (the
    upgrade a reading makes), no store is made: one that went away is the refusal `WENT_AWAY`."""
    conn = _connect(index_root, create=True) if create else _connect(index_root, create=False, existing=True)
    if conn is None:
        raise KbError(WENT_AWAY)
    with closing(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            shape = _shape(conn)
            if shape != "ok":
                for statement in (_OLD_SCHEMA if shape == "empty" else ()) + _NEW_TABLES + _FULFILL_TABLE:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
            _check_values(conn, "ok")
            result = act(conn)
            conn.execute("COMMIT")
            return result
        except sqlite3.Error as e:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise KbError(f"the store of agent topics cannot be used ({e})") from None
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise


def _open_read(index_root, upgrade):
    """A read-only connection to the store and its shape, `(None, None)` when there is none. With `upgrade`, a store of the 2026-12-04
    shape is upgraded first, by the write path; without it, it is read as it is."""
    try:
        conn = _connect(index_root, create=False, read_only=True)
        if conn is None:
            return None, None
        try:
            shape = _shape(conn)
        except BaseException:
            conn.close()
            raise
        if shape in ("old", "mid") and upgrade:
            conn.close()
            _write(index_root, lambda _conn: None, create=False)        # makes no store if it went away meanwhile
            conn = _connect(index_root, create=False, read_only=True)
            if conn is None:
                raise KbError(WENT_AWAY)
            try:
                shape = _shape(conn)
            except BaseException:
                conn.close()
                raise
        return conn, shape
    except sqlite3.Error as e:
        raise KbError(f"the store of agent topics cannot be read ({e})") from None
    except FileNotFoundError:          # removed between the look that it exists and its checks: no topic, and the seed refills
        raise KbError(WENT_AWAY) from None


def _check_values(conn, shape):
    """Refuse a store whose values are not of the types this engine writes, so that nothing later fails on them."""
    bad = conn.execute(
        "SELECT 1 FROM topics WHERE typeof(id) != 'integer' OR typeof(topic) != 'text' OR typeof(key) != 'text' "
        "OR typeof(project) != 'text' OR typeof(reason) != 'text' OR typeof(added) != 'integer' OR typeof(expires) != 'integer' "
        "OR typeof(removed) NOT IN ('integer', 'null') LIMIT 1").fetchone() or conn.execute(
        "SELECT 1 FROM events WHERE typeof(topic_id) != 'integer' OR typeof(at) != 'integer' OR kind IS NULL OR kind NOT IN ('add', 'renew') "
        "OR typeof(project) != 'text' OR typeof(reason) != 'text' LIMIT 1").fetchone()
    if not bad and shape == "ok":
        bad = conn.execute(
            "SELECT 1 FROM fulfillments WHERE typeof(topic_id) != 'integer' OR typeof(at) != 'integer' OR typeof(project) != 'text' "
            "OR typeof(reason) != 'text' LIMIT 1").fetchone()
    if not bad and shape in ("ok", "mid"):
        bad = conn.execute(
            "SELECT 1 FROM finishes WHERE typeof(topic_id) != 'integer' OR typeof(at) != 'integer' OR state IS NULL "
            "OR state NOT IN ('loaded', 'unserved') LIMIT 1").fetchone() or conn.execute(
            "SELECT 1 FROM questions WHERE typeof(topic_id) != 'integer' OR typeof(question) != 'text' OR typeof(at) != 'integer' "
            "OR typeof(best) NOT IN ('real', 'null') OR best < -1 OR best > 1 LIMIT 1").fetchone()
    if bad:
        raise KbError("the store of agent topics holds a value of the wrong type: it is not one this engine writes")


def _read_store(conn, shape):
    """Every row of the store: (topics, events, finishes, questions). The finishes hold the fulfillments too, each with the state
    `fulfilled`. A store of the old shape has no finishes and no questions, and one from before fulfillments has none of those."""
    rows = conn.execute("SELECT id, topic, key, project, reason, added, expires, removed FROM topics ORDER BY id").fetchall()
    events = conn.execute("SELECT id, topic_id, kind, at FROM events ORDER BY at, id").fetchall()
    finishes = conn.execute("SELECT id, topic_id, state, at FROM finishes ORDER BY at, id").fetchall() if shape in ("ok", "mid") else []
    if shape == "ok":
        finishes += conn.execute("SELECT id, topic_id, 'fulfilled', at FROM fulfillments ORDER BY at, id").fetchall()
    questions = conn.execute("SELECT topic_id, question, best FROM questions ORDER BY id").fetchall() if shape in ("ok", "mid") else []
    return rows, events, finishes, questions


def _ends_of(conn, topic_id):
    """What has ended a request for one topic, in a store of this shape: the crawl's finishes and the agent's fulfillments."""
    return (conn.execute("SELECT id, topic_id, state, at FROM finishes WHERE topic_id = ?", (topic_id,)).fetchall()
            + conn.execute("SELECT id, topic_id, 'fulfilled', at FROM fulfillments WHERE topic_id = ?", (topic_id,)).fetchall())


def _served(finishes):
    """The times at which the crawl finished a topic: what the rate is counted from. A fulfillment is not one."""
    return [f[3] for f in finishes if f[2] in FINISHED]


def _by_topic(events, finishes):
    """The events and the finishes of each topic, so that a topic's state is worked out from its own rows: the work of a read grows with
    the rows, not with the topics times the rows (a store written by other means may hold many)."""
    ev, fin = {}, {}
    for e in events:
        ev.setdefault(e[1], []).append(e)
    for f in finishes:
        fin.setdefault(f[1], []).append(f)
    return ev, fin


def _state(events, finishes, t):
    """A topic's state at `t` from its own events and finishes, and when it was reached: the latest finish not before its last add or
    renewal, else outstanding since that add or renewal. Events and finishes after `t` are not counted. A finish in the same second as
    the last add or renewal counts, as the crawl finishes a topic after it is added; `renew` refuses a renewal in the second of a finish,
    so that no tie is left that the two tables cannot order."""
    last = max((at for _id, _tid, _kind, at in events if at <= t), default=None)
    done = [(at, i, state) for i, _tid, state, at in finishes if at <= t and last is not None and at >= last]
    if done:
        at, _i, state = max(done)
        return state, at
    return "outstanding", last


def _life_end(events, life, t):
    """The end of a topic's life as the crawl works it out from these events up to `t` (`_choose`), or 0 with no add: an add starts a
    life, and a renewal within it extends it to the renewal plus `life`. A renewal is moved only where this end, without it, lies
    after the new time, so that the crawl's reading and the stored expiry agree (the review of increment F, round 2)."""
    end = None
    for _id, _tid, kind, at in sorted((e for e in events if e[3] <= t), key=lambda e: (e[3], e[0])):
        if kind == "add":
            end = at + life
        elif end is not None and end > at:
            end = at + life
    return end or 0


def _since(events, finishes, t):
    """When a topic last became outstanding, from its own events and finishes: its last add, or a later renewal that came after a finish
    of the same life. A renewal of an outstanding topic only moves its expiry, so it leaves this time, and the topic's tries in the
    cursor of the refill, as they were (plan of 2026-12-05, increment C). The finishes are sorted once and looked up by bisection, so
    that the work grows with the rows, not with the renewals times the finishes (the security review after increment E)."""
    times = sorted(_served(finishes))   # not a fulfillment: else an agent could clear its topic's tries by fulfilling and renewing it
    since = None
    for _id, _tid, kind, at in sorted((e for e in events if e[3] <= t), key=lambda e: (e[3], e[0])):
        if kind == "add":
            since = at
        elif since is not None:
            i = bisect.bisect_left(times, since)
            if i < len(times) and times[i] <= at:
                since = at
    return since


def _outstanding(rows, events, finishes, t):
    """The command's view of the topics outstanding at `t`: live by the stored expiry and removal, and not finished. `(id, project
    key)` each."""
    ev, fin = _by_topic(events, finishes)
    return [(topic_id, key_of(project)) for topic_id, _text, _key, project, _reason, _added, expires, removed in rows
            if removed is None and expires > t and _state(ev.get(topic_id, []), fin.get(topic_id, []), t)[0] == "outstanding"]


def _rate(finish_times, bound, t):
    """Topics finished a day over the last `rate_window_days`, the window counted whole; never under `start_rate`, nor over
    `max_outstanding` over `backlog_days`."""
    window = bound["rate_window_days"] * DAY
    measured = sum(1 for f in finish_times if t - window < f <= t) / bound["rate_window_days"]
    return min(max(measured, float(bound["start_rate"])), bound["max_outstanding"] / bound["backlog_days"])


def _over(n, rate, days):
    """Whether `n` topics at `rate` a day take more than `days`: compared as `n` against `rate * days`, with room for a rounding loss, so
    that the capped rate always allows the backstop."""
    return n > rate * days * (1 + 1e-9)


def _check_room(conn, bound, t, project):
    """Refuse if one more outstanding topic, from `project`, would pass the ceiling over all projects, the backstop of one project or
    that project's own backlog (the decision of 2026-12-27): the first refusal with the wait over all projects in days, the others with
    the project's own."""
    rows, events, finishes, _questions = _read_store(conn, "ok")
    outstanding = _outstanding(rows, events, finishes, t)
    n = len(outstanding) + 1
    mine = sum(1 for _id, p in outstanding if p == key_of(project)) + 1
    rate = _rate(_served(finishes), bound, t)
    if n > bound["max_outstanding"]:
        raise KbError(f"at most {bound['max_outstanding']} outstanding agent topics are allowed over all projects and {n - 1} are "
                      f"outstanding (the backlog of agent topics over all projects would be {n / rate:.1f} days): try again when one is served")
    said = f"this project's backlog of agent topics would be {mine / rate:.1f} days"
    if mine > bound["max_per_project"]:
        raise KbError(f"at most {bound['max_per_project']} outstanding agent topics are allowed from one project and this project has "
                      f"{mine - 1} ({said}): try again when one is served")
    if _over(mine, rate, bound["backlog_days"]):
        raise KbError(f"{said}, over the {bound['backlog_days']} days the crawl plan allows, at {rate:.1f} topics served a day: "
                      "try again when topics are served")


def add(index_root, *, topic, reason, project, seed, bound, now):
    """Add a topic for the crawl, outstanding from now. `seed` is the list of the owner's topics; a repeat of one of them, of a live
    agent topic or of one the owner removed is refused, and so is an add past the backstop or the backlog. Returns the topic's record."""
    text = check_topic(topic)
    reason = _check_field(reason, "reason", MAX_REASON)
    project = _check_field(project, "project", MAX_PROJECT)
    bound = _check_bound(bound)
    t = _seconds(now)
    key = key_of(text)
    if key in {key_of(s) for s in seed}:
        raise KbError("the topic is already a topic: one of the owner's seed topics")

    def act(conn):
        row = conn.execute("SELECT id, expires, removed FROM topics WHERE key = ?", (key,)).fetchone()
        if row is not None and row[2] is not None:
            raise KbError("the owner removed this topic: only the owner can bring it back")
        if row is not None and row[1] > t:
            raise KbError("the topic is already a topic: a live agent topic; renew it instead")
        _check_room(conn, bound, t, project)
        expires = t + bound["expiry_days"] * DAY
        if row is None:
            cur = conn.execute("INSERT INTO topics (topic, key, project, reason, added, expires, removed) VALUES (?, ?, ?, ?, ?, ?, NULL)",
                               (text, key, project, reason, t, expires))
            topic_id = cur.lastrowid
        else:
            topic_id = row[0]
            conn.execute("UPDATE topics SET topic = ?, project = ?, reason = ?, added = ?, expires = ? WHERE id = ?",
                         (text, project, reason, t, expires, topic_id))
            conn.execute("DELETE FROM questions WHERE topic_id = ?", (topic_id,))   # its test questions are made again for this life
        conn.execute("INSERT INTO events (topic_id, kind, at, project, reason) VALUES (?, 'add', ?, ?, ?)", (topic_id, t, project, reason))
        return {"topic": text, "added": _stamp(t), "expires": _stamp(expires)}

    return _write(index_root, act)


def renew(index_root, *, topic, bound, now):
    """Renew a live topic, at any time: its expiry becomes now plus `expiry_days`. A loaded, unserved or fulfilled topic becomes outstanding again,
    which is checked against the bound like an add; an outstanding one only moves its expiry. A renewal of an outstanding topic whose
    last event is a renewal less than a day old moves that renewal to now instead of recording another, unless that renewal is the one
    that made the topic outstanding again or the new time lies past the life the earlier events give (`_life_end`), so that renewals of an
    outstanding topic add at most about one event a day (the security review after increment E), and the crawl, which works the expiry
    out from the events, keeps the topic as long as the store does (the review of increment F)."""
    bound = _check_bound(bound)
    t = _seconds(now)
    key = key_of(topic) if isinstance(topic, str) else ""

    def act(conn):
        row = conn.execute("SELECT id, topic, project, reason, expires, removed FROM topics WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise KbError("there is no agent topic of that name")
        topic_id, text, project, reason, expires, removed = row
        if removed is not None:
            raise KbError("the owner removed this topic: only the owner can bring it back")
        if expires <= t:
            raise KbError("the topic has expired and cannot be renewed: add it again")
        events = conn.execute("SELECT id, topic_id, kind, at FROM events WHERE topic_id = ?", (topic_id,)).fetchall()
        finishes = _ends_of(conn, topic_id)
        if any(f[3] == t for f in finishes):
            raise KbError("the topic was finished this very second: renew it again in a moment")
        outstanding = _state(events, finishes, t)[0] == "outstanding"
        if not outstanding:
            _check_room(conn, bound, t, project)
        new = t + bound["expiry_days"] * DAY
        conn.execute("UPDATE topics SET expires = ? WHERE id = ?", (new, topic_id))
        last = max((e for e in events if e[3] <= t), key=lambda e: (e[3], e[0]), default=None)
        if (outstanding and last is not None and last[2] == "renew" and t - last[3] < DAY
                and _since(events, finishes, t) != last[3]
                and _life_end([e for e in events if e[0] != last[0]], bound["expiry_days"] * DAY, t) > t):
            conn.execute("UPDATE events SET at = ? WHERE id = ?", (t, last[0]))
        else:
            conn.execute("INSERT INTO events (topic_id, kind, at, project, reason) VALUES (?, 'renew', ?, ?, ?)", (topic_id, t, project, reason))
        return {"topic": text, "expires": _stamp(new), "state": "outstanding"}

    return _write(index_root, act)


def remove(index_root, *, topic, now):
    """The owner's: take a topic out of the crawl from the next refill. Its record, its events and its finishes stay."""
    t = _seconds(now)
    key = key_of(topic) if isinstance(topic, str) else ""

    def act(conn):
        row = conn.execute("SELECT id, topic, removed FROM topics WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise KbError("there is no agent topic of that name")
        if row[2] is not None:
            raise KbError("the topic was removed already")
        conn.execute("UPDATE topics SET removed = ? WHERE id = ?", (t, row[0]))
        return {"topic": row[1], "removed": _stamp(t)}

    return _write(index_root, act)


def finish(index_root, *, topic, state, now):
    """The crawl's: a live outstanding topic is `loaded` or `unserved` from `now`, and stops being outstanding. Any other topic is
    refused."""
    if state not in FINISHED:
        raise KbError("a topic is finished as loaded or unserved")
    t = _seconds(now)
    key = key_of(topic) if isinstance(topic, str) else ""

    def act(conn):
        row = conn.execute("SELECT id, topic, expires, removed FROM topics WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise KbError("there is no agent topic of that name")
        topic_id, text, expires, removed = row
        if removed is not None or expires <= t:
            raise KbError("the topic is not live: only a live topic is finished")
        events = conn.execute("SELECT id, topic_id, kind, at FROM events WHERE topic_id = ?", (topic_id,)).fetchall()
        finishes = _ends_of(conn, topic_id)
        last = max((e[3] for e in events), default=0)
        # whatever `now` is: the refill stamps a finish with the clock at the write, and an agent may still have marked the topic fulfilled while the refill ran
        if any(f[2] == FULFILLED and f[3] >= last for f in finishes):
            raise KbError("the topic is not outstanding: it is fulfilled already")
        current = _state(events, finishes, t)[0]
        if current != "outstanding":
            raise KbError(f"the topic is not outstanding: it is {current} already")
        conn.execute("INSERT INTO finishes (topic_id, state, at) VALUES (?, ?, ?)", (topic_id, state, t))
        return {"topic": text, "state": state, "at": _stamp(t)}

    return _write(index_root, act)


def fulfill(index_root, *, topic, reason, project, bound, now):
    """An agent's: a live outstanding topic that `project` added is `fulfilled` from `now`, and stops being outstanding. At most
    `max_outstanding` in any 24 hours, over all projects. An unknown topic, a removed one and another project's get the same refusal,
    and the project is compared last, after everything that can refuse for another reason, so that no refusal says whether a guess at
    who added a topic was right. The project is the caller's own claim, compared as the bound groups projects."""
    reason = _check_field(reason, "reason", MAX_REASON)
    project = _check_field(project, "project", MAX_PROJECT)
    bound = _check_bound(bound)
    t = _seconds(now)
    key = key_of(topic) if isinstance(topic, str) else ""

    def act(conn):
        no_such = "there is no agent topic of that name added by that project"
        row = conn.execute("SELECT id, topic, project, expires, removed FROM topics WHERE key = ?", (key,)).fetchone()
        if row is None or row[4] is not None:
            raise KbError(no_such)
        topic_id, text, owner, expires, _removed = row
        if expires <= t:
            raise KbError("the topic has expired, so it is no longer a request")
        events = conn.execute("SELECT id, topic_id, kind, at FROM events WHERE topic_id = ?", (topic_id,)).fetchall()
        current = _state(events, _ends_of(conn, topic_id), t)[0]
        if current != "outstanding":
            raise KbError(f"the topic is not outstanding: it is {current} already")
        recent = conn.execute("SELECT COUNT(*) FROM fulfillments WHERE at > ?", (t - DAY,)).fetchone()[0]
        if recent >= bound["max_outstanding"]:
            raise KbError(f"at most {bound['max_outstanding']} topics are marked fulfilled in 24 hours, and {recent} were: try again later")
        if not key_of(project) or key_of(owner) != key_of(project):
            raise KbError(no_such)
        conn.execute("INSERT INTO fulfillments (topic_id, at, project, reason) VALUES (?, ?, ?, ?)", (topic_id, t, project, reason))
        return {"topic": text, "state": FULFILLED, "at": _stamp(t)}

    return _write(index_root, act)


def set_questions(index_root, *, topic, questions, now):
    """The crawl's: the test questions of a live topic, each checked as a topic is, replacing those it had."""
    if not isinstance(questions, list) or not 1 <= len(questions) <= MAX_QUESTIONS:
        raise KbError(f"the test questions are a list of 1 to {MAX_QUESTIONS}")
    checked = [check_topic(q) for q in questions]
    t = _seconds(now)
    key = key_of(topic) if isinstance(topic, str) else ""

    def act(conn):
        row = conn.execute("SELECT id, topic, expires, removed FROM topics WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise KbError("there is no agent topic of that name")
        if row[3] is not None or row[2] <= t:
            raise KbError("the topic is not live: only a live topic is given test questions")
        conn.execute("DELETE FROM questions WHERE topic_id = ?", (row[0],))
        conn.executemany("INSERT INTO questions (topic_id, question, at) VALUES (?, ?, ?)", [(row[0], q, t) for q in checked])
        return {"topic": row[1], "questions": checked}

    return _write(index_root, act)


def set_closeness(index_root, *, topic, best, now):
    """The crawl's: each test question's closeness to an available book now (`{question: a cosine from -1 to 1, or None}`); the store
    keeps each question's best so far. A question the topic does not hold is passed over, so one stored question that the crawl cannot
    read back does not keep the others from being kept. Only a live topic is measured."""
    if not isinstance(best, dict) or not 1 <= len(best) <= MAX_QUESTIONS or not all(
            isinstance(q, str) and (b is None or (type(b) is float and -1 <= b <= 1)) for q, b in best.items()):
        raise KbError(f"the closeness is a table of 1 to {MAX_QUESTIONS} questions, each with a number from -1 to 1 or none")
    t = _seconds(now)
    key = key_of(topic) if isinstance(topic, str) else ""

    def act(conn):
        row = conn.execute("SELECT id, topic, expires, removed FROM topics WHERE key = ?", (key,)).fetchone()
        if row is None:
            raise KbError("there is no agent topic of that name")
        if row[3] is not None or row[2] <= t:
            raise KbError("the topic is not live: only a live topic is measured")
        conn.executemany("UPDATE questions SET best = MAX(COALESCE(best, -1), ?) WHERE topic_id = ? AND question = ?",
                         [(b, row[0], q) for q, b in best.items() if b is not None])
        return {"topic": row[1], "closeness": dict(best)}

    return _write(index_root, act)


def _listed(data, t, why):
    rows, events, finishes, questions = data
    ev, fin = _by_topic(events, finishes)
    asked, best = {}, {}
    for topic_id, question, closeness in questions:
        asked.setdefault(topic_id, []).append(question)
        best.setdefault(topic_id, []).append(closeness)
    out = []
    for topic_id, text, _key, project, reason, added, expires, removed in sorted(rows, key=lambda r: (r[5], r[0])):
        renewals = [at for _id, _tid, kind, at in ev.get(topic_id, []) if kind == "renew" and at >= added]
        status = "removed" if removed is not None else "live" if expires > t else "expired"
        state, state_at = _state(ev.get(topic_id, []), fin.get(topic_id, []), t)
        if state == "outstanding" and status != "live":
            state, state_at = None, None             # only a live topic is outstanding
        out.append({"topic": text, "status": status, "state": state, "state_at": None if state_at is None else _stamp(state_at),
                    "project": project, "reason": reason, "added": _stamp(added), "expires": _stamp(expires),
                    "removed": None if removed is None else _stamp(removed), "renewals": [_stamp(r) for r in sorted(renewals)],
                    "fulfilled_reason": why.get((topic_id, state_at)) if state == FULFILLED else None,
                    "questions": asked.get(topic_id, []), "closeness": best.get(topic_id, [])})
    return out


def _read_listing(index_root, t, upgrade, bound=None):
    conn, shape = _open_read(index_root, upgrade)
    if conn is None:
        return [], None
    with closing(conn):
        try:
            if shape == "empty":
                return [], None
            conn.execute("BEGIN")                    # one snapshot: the type check and the reads see the same rows
            try:
                _check_values(conn, shape)
                data = _read_store(conn, shape)
                why = {(tid, at): reason for tid, at, reason in conn.execute("SELECT topic_id, at, reason FROM fulfillments")} if shape == "ok" else {}
            finally:
                conn.execute("ROLLBACK")
            rows = _listed(data, t, why)
        except sqlite3.Error as e:
            raise KbError(f"the store of agent topics cannot be read ({e})") from None
        except (OverflowError, OSError, ValueError):
            raise KbError("the store of agent topics holds a time that is not a time") from None
    return rows, data


def listing(index_root, *, now, upgrade=True):
    """Every agent topic ever added, oldest first: its text, `status` (live, expired or removed), `state` (outstanding, loaded or
    unserved, and None for a topic that is not live and never finished) and when it was reached, its project, reason, when it was
    added, when it expires, when it was removed (or null), the times of its renewals since it was last added, and its test questions.
    A missing store is an empty list, and nothing is made; one of the 2026-12-04 shape is upgraded first, unless `upgrade` is false."""
    return _read_listing(index_root, _seconds(now), upgrade)[0]


def report(index_root, *, now, bound=None):
    """What `crawl-status` shows of the store, read only and never upgraded: `(topics, backlog)`, `topics` as `listing` gives them and
    `backlog` (None with no `bound`): the topics outstanding over all projects and the wait they hold in days, the rate a day, the
    horizon and the backstops of the bound, and `by_project`, each project's outstanding topics and backlog in days as the command
    counts them when it refuses an add, keyed as the bound groups projects (`key_of`)."""
    t = _seconds(now)
    rows, data = _read_listing(index_root, t, False)
    if bound is None:
        return rows, None
    _check_bound(bound)
    topics, events, finishes, _questions = data if data is not None else ([], [], [], [])
    outstanding = _outstanding(topics, events, finishes, t)
    n = len(outstanding)
    rate = _rate(_served(finishes), bound, t)
    counts = {}
    for _id, project in outstanding:
        counts[project] = counts.get(project, 0) + 1
    return rows, {"outstanding": n, "rate": round(rate, 2), "days": round(n / rate, 1), "backlog_days": bound["backlog_days"],
                  "max_outstanding": bound["max_outstanding"], "max_per_project": bound["max_per_project"],
                  "at_start_rate": rate <= bound["start_rate"],
                  "by_project": {k: {"outstanding": c, "days": round(c / rate, 1)} for k, c in sorted(counts.items())}}


def for_refill(index_root, *, now, bound, seed, weight, upgrade=True):
    """The agent topics a refill at `now` uses, read strictly: `{"topics": [(text, weight, "agent"), ...], "outstanding": [text, ...],
    "finished": [text, ...], "states": {text: {"state", "at", "project"}}, "since": {text: seconds}, "questions": {text: [question,
    ...]}, "dropped": [{"id", "reason"}, ...], "unusable": None or a reason}`. `since` gives each outstanding topic kept the time it
    last became outstanding (`_since`), which the refill's cursor compares to clear the tries of a topic renewed after it finished.

    A topic counts from the first refill after its add, and a removal or an expiry from the first refill after it. Lives are worked
    out again from the events and the plan's `bound`, not from the stored expiry, and an event or a finish after `now` is not counted. A
    topic whose text fails `check_topic`, repeats a seed topic or another agent topic, or has no add, is left out. Then the read side's
    bounds: at most `max_outstanding` outstanding topics, and `max_per_project` from one project, the oldest added first
    (`outstanding`); then the finished (loaded or unserved, then fulfilled) topics, the most recently finished first, up to `max_live` live in all
    (`finished`), so that a new request is never dropped for an old finished one. The rest are dropped. A reason never holds the
    topic's text. `topics` is every topic kept, in the order of the store. A test question that fails the checks is left out.

    A missing store is no topic and makes no file. A store of the 2026-12-04 shape is upgraded first by the write path, unless
    `upgrade` is false; a store that cannot be used, or upgraded, is no topic and a reason, so a damaged store never stops the seed's
    refill."""
    _check_bound(bound)
    if type(weight) is not int or weight < 1:
        raise KbError("the weight of the agent topics is a whole number from 1")
    t = _seconds(now)
    seed_keys = {key_of(s) for s in seed}
    out = {"topics": [], "outstanding": [], "finished": [], "states": {}, "since": {}, "questions": {}, "dropped": [], "unusable": None}
    try:
        conn, shape = _open_read(index_root, upgrade)
    except KbError as e:
        out["unusable"] = str(e)
        return out
    if conn is None:
        return out
    with closing(conn):
        try:
            if shape == "empty":
                return out
            conn.execute("BEGIN")                    # one snapshot: the type check and the reads see the same rows
            try:
                _check_values(conn, shape)
                rows, events, finishes, questions = _read_store(conn, shape)
            finally:
                conn.execute("ROLLBACK")
        except sqlite3.Error as e:
            out["unusable"] = f"the store of agent topics cannot be read ({e})"
            return out
        except KbError as e:
            out["unusable"] = str(e)
            return out
    try:
        _choose(out, rows, events, finishes, questions, t, bound, seed_keys, weight)
    except (OverflowError, OSError, ValueError, TypeError):     # a time that is not a time: the seed refills all the same
        return dict(out, topics=[], outstanding=[], finished=[], states={}, since={}, questions={}, dropped=[],
                    unusable="the store of agent topics holds a time that is not a time")
    return out


def _choose(out, rows, events, finishes, questions, t, bound, seed_keys, weight):
    life = bound["expiry_days"] * DAY
    seen = set(seed_keys)
    by_topic, fin = _by_topic(events, finishes)
    live = []
    for topic_id, text, _key, project, _reason, _added, _expires, removed in rows:
        mine = by_topic.get(topic_id, [])
        expires, added_at, notes = None, None, []
        for event_id, _tid, kind, at in mine:
            if at > t:
                notes.append("a time after now")
            elif kind == "add":
                expires, added_at = at + life, at
            elif expires is not None and expires > at:
                expires = at + life
        reason = None
        try:
            good = check_topic(text) == text
        except KbError:
            good = False
        if not good:
            reason = "fails the text checks"
        elif key_of(text) in seen:
            reason = "repeats a seed topic or another agent topic"
        elif notes and (expires is None or expires <= t):
            reason = notes[-1]
        elif not any(e[2] == "add" for e in mine):
            reason = "has no add"
        if reason is not None:
            out["dropped"].append({"id": topic_id, "reason": reason})
            continue
        seen.add(key_of(text))
        if removed is not None and removed <= t:
            continue    # a removal counts from the first refill after it
        if expires is None or expires <= t:
            continue
        state, state_at = _state(mine, fin.get(topic_id, []), t)
        live.append({"id": topic_id, "text": text, "project": project, "pkey": key_of(project), "added": added_at, "state": state, "at": state_at,
                     "since": _since(mine, [f for f in fin.get(topic_id, []) if f[3] <= t], t)})

    kept, per = [], {}
    for c in sorted((c for c in live if c["state"] == "outstanding"), key=lambda c: (c["added"], c["id"])):
        if len(kept) >= bound["max_outstanding"]:
            out["dropped"].append({"id": c["id"], "reason": "over the backstop of outstanding topics"})
        elif per.get(c["pkey"], 0) >= bound["max_per_project"]:
            out["dropped"].append({"id": c["id"], "reason": "over the backstop of outstanding topics from one project"})
        else:
            kept.append(c)
            per[c["pkey"]] = per.get(c["pkey"], 0) + 1
    # what the crawl finished before what agents marked fulfilled, so that closing topics cannot push the crawl's out of the bound
    done = sorted((c for c in live if c["state"] != "outstanding"), key=lambda c: (c["state"] == FULFILLED, -c["at"], -c["id"]))
    room = max(bound["max_live"] - len(kept), 0)
    for c in done[room:]:
        out["dropped"].append({"id": c["id"], "reason": "over the bound of live agent topics"})
    done = done[:room]

    ids = {c["id"] for c in kept + done}
    asked = {}
    for topic_id, question, _best in questions:
        if topic_id in ids:
            try:
                ok = check_topic(question) == question
            except KbError:
                ok = False
            if ok and len(asked.get(topic_id, [])) < MAX_QUESTIONS:
                asked.setdefault(topic_id, []).append(question)
    out["topics"] = [(c["text"], weight, "agent") for c in sorted(kept + done, key=lambda c: c["id"])]
    out["outstanding"] = [c["text"] for c in kept]
    out["finished"] = [c["text"] for c in done]
    out["states"] = {c["text"]: {"state": c["state"], "at": _stamp(c["at"]), "project": c["project"]} for c in kept + done}
    out["questions"] = {c["text"]: asked[c["id"]] for c in kept + done if c["id"] in asked}
    out["since"] = {c["text"]: c["since"] for c in kept}


# The books an agent topic brought in (plan `2026-12-08-list-the-books-each-agent-topic-brought-in`, increment A)
MAX_BOOKS = 200
DEFAULT_BOOKS = 50
MAX_BOOKS_REPLY = 61000      # as printed: the helper's reader takes at most 65,536 characters, its marker lines included (as `problem-search`)
MAX_BOOK_TITLE = 300
MAX_BOOK_REASON = 200
BOOK_STATES = ("active", "weeded", "removed", "duplicate")
BOOK_COUNTS = ("queued", "fetching", "failed", "blocked", "already_held")
MAX_FETCHES = 50           # the queued, fetching, failed and blocked rows `books` lists, newest first; the rest are counted in `fetches_left_out`
_FETCH_HOST = re.compile(r"[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
# A reason that holds a number with a fraction is the judge's (its score, the threshold and the best shelf, `crawljudge`): those are the
# owner's, as the shelf of a book that is not active is, so the agent is told only what they mean (review of increment A, F2)
NO_SHELF_NEAR = "no shelf of the library was close enough to keep it"
NOT_NEAR_TOPIC = "the book was not close enough to its topic to keep it"
FLOOR_REASON = "closeness to its topic "         # how the judge begins the reason of a book the floor on closeness to the topic weeded (`crawljudge.judge_book`)
_FRACTION = re.compile(r"[0-9]\.[0-9]")


def _shown_reason(reason):
    text = textutil.clean(_normal(reason or ""), MAX_BOOK_REASON) or None
    if text and _normal(reason).startswith(FLOOR_REASON) and text.startswith(FLOOR_REASON):
        return NOT_NEAR_TOPIC
    # checked on what is shown as well, so that a hidden character between the digits cannot carry a score past it (second look, Low B)
    return NO_SHELF_NEAR if text and (_FRACTION.search(_normal(reason)) or _FRACTION.search(text)) else text


OTHER_REASON = "another reason"           # what a fetch shows when its reason is not one of the listed ones (a row written by other means, or by a later version of the engine)
_FINAL_FAILURE = re.compile(r"failed ([0-9]{1,3}) times(?:: (.+))?", re.DOTALL)   # `crawlstate.finish` at the last try of a row: the count, and the reason of that try
_GAVE_UP = re.compile(r"stalled; gave up after [0-9]{1,3} tries")                  # `crawlstate.requeue_stale`
STALLED = "stalled for over 30 minutes"                                           # `crawlstate.requeue_stale`


def _classified(reason):
    """True for a reason that `crawlfetch.classify` can give: a member of `crawlfetch.REASONS`, or a status text (`HTTP 404`, `the site refused (HTTP 429)`)."""
    from . import crawlfetch
    return reason in crawlfetch.REASONS or bool(crawlfetch.HTTP_REASON.fullmatch(reason) or crawlfetch.REFUSED_REASON.fullmatch(reason))


def listed_reason(reason):
    """The reason of a row whose fetch did not finish, as `books` shows it: **the text itself when it is one of the listed reasons, and `OTHER_REASON` otherwise**, so that no text that a
    host, a server or a link chose can be shown; `None` for no reason. The listed reasons are the closed set `crawlfetch.REASONS` and the status texts of `crawlfetch.classify`, `owner`
    and `list:<name>` (`crawlqueue.insert_blocked`; a name that holds a number with a fraction is `OTHER_REASON`), the two texts of a stale row, `failed <n> times` of a row at its last try (`<n>` of one to three digits) alone or with `: ` and one
    reason of `classify`, and `OTHER_REASON`. The tail of `failed <n> times: ` is never shown unless it is such a reason. The helper keeps a copy of these rules."""
    if not isinstance(reason, str) or not reason:
        return None
    from . import crawlqueue
    if crawlqueue._LIST_REASON.fullmatch(reason):
        return OTHER_REASON if _FRACTION.search(reason) else reason         # a list name with a number with a fraction (`list:v1.2`) is not shown, as no reason is
    if reason in (OTHER_REASON, "owner", STALLED) or _GAVE_UP.fullmatch(reason) or _classified(reason):
        return reason
    final = _FINAL_FAILURE.fullmatch(reason)
    if final and (final.group(2) is None or _classified(final.group(2))):
        return reason
    return OTHER_REASON


# A host is shown only when it is a plain host name that no one could use to name a machine of the owner's or to carry a token: not an address (every label all digits, or a number
# written `0x…`), not `localhost` nor a name that ends in a local suffix, and no label of `TOKEN_LABEL` characters or more that holds a letter and a digit (an `xn--` label is a name)
LOCAL_SUFFIXES = (".localhost", ".local", ".internal")
TOKEN_LABEL = 20
_NUMBER_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*")
_NAME_LABEL = re.compile(r"[a-z0-9]([a-z0-9-]*[a-z0-9])?")       # a label starts and ends with a letter or a digit


def _fetch_host(domain):
    """The domain the queue recorded for a row, when it is a plain host name by the rules above, and None otherwise."""
    if not isinstance(domain, str) or not _FETCH_HOST.fullmatch(domain):
        return None
    labels = domain.split(".")
    if not all(_NAME_LABEL.fullmatch(label) for label in labels) or all(_NUMBER_LABEL.fullmatch(label) for label in labels):
        return None
    if domain == "localhost" or domain.endswith(LOCAL_SUFFIXES):
        return None
    for label in labels:
        if len(label) >= TOKEN_LABEL and not label.startswith("xn--") and any(c.isdigit() for c in label) and any(c.isalpha() for c in label):
            return None
    return domain


def _book_added(value):
    """A book's `added` time as `YYYY-MM-DDTHH:MM:SSZ` in UTC, or None when it is not a time with a zone."""
    try:
        when = datetime.datetime.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None
    if when is None or when.tzinfo is None:
        return None
    return when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _book_entry(store, outcome, reason, book_id):
    """One listed book. Only an active book shows its title, kind and shelf (as `read` and `card --agent` refuse any other); a book
    that cannot be read shows its outcome and `unreadable` and nothing else, so that no error text (which can hold the id or a path of
    the library) is shown."""
    try:
        root = store.read_book(book_id)
    except (KbError, OSError, ValueError):
        return {"outcome": outcome, "state": "unreadable"}
    state = root.get("state")
    if state not in BOOK_STATES:
        return {"outcome": outcome, "state": "unreadable"}
    entry = {"book": book_id, "outcome": outcome, "reason": None if outcome == "kept" else _shown_reason(reason),
             "state": state, "added": _book_added(root.get("added"))}
    if state == "active":
        for name, limit in (("title", MAX_BOOK_TITLE), ("kind", 40), ("shelf", 120)):
            value = root.get(name)
            entry[name] = textutil.clean(_normal(value), limit) or None if isinstance(value, str) else None
    return entry


def books(index_root, cfg, *, topic, since=None, limit=DEFAULT_BOOKS, now):
    """The books one agent topic brought in, read only: for each queue row of the topic (in any spelling of it) whose book the crawl
    made for that row, the book, its outcome and, for an active book, its title, kind and shelf, newest first by the book's `added`;
    and the counts of the topic's other rows. A row the crawl rejected as `already held` names a book that someone else brought in,
    perhaps the owner, so it is only counted. No address is shown (the address asked can hold a token, as `card --agent` says), nor
    the topic's project, reason or questions, nor any number with a fraction. A topic not in the store, or removed, is refused; a seed
    topic is not in it. The store is read as it is, and the queue as `crawl-status` reads it."""
    t = _seconds(now)
    if type(limit) is not int or not 1 <= limit <= MAX_BOOKS:
        raise KbError(f"the limit is a whole number from 1 to {MAX_BOOKS}")
    if since is not None:
        try:
            if not isinstance(since, str) or not _DATE.fullmatch(since):
                raise ValueError
            datetime.date.fromisoformat(since)
        except ValueError:
            raise KbError("since is a date, YYYY-MM-DD") from None
    key = key_of(topic) if isinstance(topic, str) else ""
    rows = _read_listing(index_root, t, upgrade=False)[0] if key else []
    # a removed topic is refused as an unknown one, so that no project can test a guess against the topics the owner took out, whose
    # text `list` hides (the security review of increment B, Low 2)
    found = [r for r in rows if key_of(r["topic"]) == key and r["status"] != "removed"]
    if not found:
        raise KbError("there is no agent topic of that name")
    listed = found[0]
    from . import crawlfetch, crawlstatus
    from .store import Store
    counts = dict.fromkeys(BOOK_COUNTS, 0)
    picked, fetches = [], []
    opened = crawlstatus.open_queue(index_root)
    if opened.status == "busy":
        raise KbError("the crawl queue is busy: try again in a minute")
    if opened.status not in ("ok", "missing"):
        raise KbError("the crawl queue cannot be read")
    if opened.conn is not None:
        with closing(opened.conn) as conn:
            try:
                data = conn.execute("SELECT topic, status, reason, book_id, domain, tries, updated FROM candidates WHERE topic IS NOT NULL ORDER BY id").fetchall()
            except sqlite3.Error:
                raise KbError("the crawl queue cannot be read") from None
        keys = {}
        for text, status, reason, book_id, domain, tries, updated in data:
            if not isinstance(text, str):
                continue
            if text not in keys:
                keys[text] = key_of(text)
            if keys[text] != key:
                continue
            if status in ("queued", "fetching", "failed", "blocked"):
                counts[status] += 1
                fetches.append((updated if isinstance(updated, str) else "", len(fetches), {
                    "status": status, "host": _fetch_host(domain), "reason": listed_reason(reason),
                    "tries": tries if type(tries) is int and tries >= 0 else 0}))
            elif status == "rejected" and reason == crawlfetch.ALREADY_HELD:
                counts["already_held"] += 1
            elif status in ("kept", "rejected") and isinstance(book_id, str) and book_id:
                picked.append((status, reason, book_id))
            # a row rejected before any book was made is neither listed nor counted: the plan's reply has no field for it
    store = Store(cfg, write=False)
    entries = [_book_entry(store, status, reason, book_id) for status, reason, book_id in picked]
    if since is not None:
        # a book with no usable date (one that cannot be read included) is listed whatever the date asked (review of increment A, F3, round 2)
        entries = [e for e in entries if not e.get("added") or e["added"] >= since]
    entries.sort(key=lambda e: (e.get("added") or "", e.get("book") or ""), reverse=True)
    fetches.sort(key=lambda f: (f[0], f[1]), reverse=True)           # the row updated last first, and of equal times the row made last
    out = {"topic": listed["topic"], "state": listed["state"], "books": entries[:limit], "counts": counts,
           "left_out": max(len(entries) - limit, 0), "fetches": [f[2] for f in fetches[:MAX_FETCHES]],
           "fetches_left_out": max(len(fetches) - MAX_FETCHES, 0)}
    while (out["fetches"] or out["books"]) and len(json.dumps(out, indent=1)) > MAX_BOOKS_REPLY:   # measured as `__main__` prints it
        if out["fetches"]:
            out["fetches"].pop()
            out["fetches_left_out"] += 1
        else:
            out["books"].pop()
            out["left_out"] += 1
    return out


def command(index_root, cfg, action, *, topic=None, reason=None, project=None, since=None, limit=DEFAULT_BOOKS, now, kb_root=None):
    """The `crawl-topic` command. `add`, `renew` and `fulfill` take the bound from the approved crawl plan, and `add` compares against its
    approved seed topics, as the crawl does; with no approved plan (or one the engine's code or model settings no longer match) they
    are refused. `remove` and `list` need no approval."""
    if action in ("add", "renew", "fulfill"):
        from . import crawlapprove, crawlplan, crawltopics
        try:
            approved = crawlapprove.load_approved(index_root, cfg, kb_root)
        except crawlapprove.NotApproved as e:
            raise KbError(f"agents add, renew and fulfill topics only within an approved crawl plan: {e}") from None
        bound = crawlplan.agent_bound(approved["plan"])
        if action == "renew":
            return renew(index_root, topic=topic, bound=bound, now=now)
        if action == "fulfill":
            return fulfill(index_root, topic=topic, reason=reason, project=project, bound=bound, now=now)
        seed = [t[0] for t in crawltopics.read_topics(approved["plan"]["topics"])]
        return add(index_root, topic=topic, reason=reason, project=project, seed=seed, bound=bound, now=now)
    if action == "remove":
        return remove(index_root, topic=topic, now=now)
    if action == "list":            # changes nothing, as the helper says: a store of the old shape is read as it is
        # no closeness: the helper's reader refuses a number with a fraction, and the owner sees it in `crawl-status`
        return {"topics": [{k: v for k, v in t.items() if k != "closeness"} for t in listing(index_root, now=now, upgrade=False)]}
    if action == "books":           # changes nothing; needs no approval, as `list`
        return books(index_root, cfg, topic=topic, since=since, limit=limit, now=now)
    raise KbError("the action is add, renew, fulfill, remove, list or books")
