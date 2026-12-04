"""The crawl topics that agents add, within a bound, beside the owner's seed topics (`docs/specs/crawl-topics.md`; the decision
`2026-12-04-agents-add-crawl-topics-within-a-bound`).

One SQLite file in the index root, outside what the crawl approval's digest covers, so that adding a topic does not stop the crawl:

    crawl/agent-topics.sqlite
      topics   one row per topic ever added: its text as stored, its key (the text without case or spacing), the project and the
               reason of its last add, when it was last added, when it expires, and when the owner removed it (or null)
      events   one row per add and per renewal, kept for good: what the global limit counts, so that a removal frees no slot

The limit is counted over a rolling period: the adds and renewals of the last `period_days` days before now. A topic is live from its
add until it expires; a renewal of a live topic, at most once a period, sets its expiry to the time of the renewal plus `expiry_days`.
An expired topic cannot be renewed, and adding it again is an add. A topic the owner removed cannot be added again by an agent.

Everything here is text from an agent and goes out later as search words, so it is checked when it is stored (`check_topic`), and the
crawl checks it again when it reads the store. The check of the limit and the write are one transaction (`BEGIN IMMEDIATE`), so two
adds at once cannot both take the last slot. Times are whole seconds since the epoch, in UTC."""

import collections
import datetime
import os
import re
import sqlite3
import unicodedata
import urllib.parse
from contextlib import closing

from . import KbError, textutil

FILE = os.path.join("crawl", "agent-topics.sqlite")
FORMAT = 1
MAX_TOPIC = 300  # the limit of a seed topic (`crawltopics.MAX_TOPIC`)
MAX_PROJECT = 80
MAX_REASON = 500
DAY = 86400
# The guesses of the spec; the crawl and the `crawl-topic` command read the bound from the approved crawl plan (`crawlplan.agent_bound`).
DEFAULT_BOUND = {"per_period": 5, "period_days": 7, "expiry_days": 30}

_SCHEMA = (
    "CREATE TABLE IF NOT EXISTS topics (id INTEGER PRIMARY KEY, topic TEXT NOT NULL, key TEXT NOT NULL UNIQUE, project TEXT NOT NULL, "
    "reason TEXT NOT NULL, added INTEGER NOT NULL, expires INTEGER NOT NULL, removed INTEGER)",
    "CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, topic_id INTEGER NOT NULL REFERENCES topics(id), "
    "kind TEXT NOT NULL CHECK (kind IN ('add', 'renew')), at INTEGER NOT NULL, project TEXT NOT NULL, reason TEXT NOT NULL)",
)
_COLUMNS = {"topics": ["id", "topic", "key", "project", "reason", "added", "expires", "removed"],
            "events": ["id", "topic_id", "kind", "at", "project", "reason"]}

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
        raise KbError("the bound is per_period, period_days and expiry_days, each a whole number from 1")
    return bound


def _shape(conn):
    """'empty' for a new file, 'ok' for one of this shape; anything else is a refusal."""
    again = "the store of agent topics is not one this engine writes: move it aside and add the topics again"
    objects = conn.execute("SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if not objects and version == 0:
        return "empty"
    if version != FORMAT or any(kind in ("trigger", "view") for kind, _ in objects):
        raise KbError(again)
    tables = {name for kind, name in objects if kind == "table"}
    if tables != set(_COLUMNS):
        raise KbError(again)
    for table, columns in _COLUMNS.items():
        info = conn.execute(f"PRAGMA table_info({table})").fetchall()
        if [r[1] for r in info] != columns or not (info[0][2].upper() == "INTEGER" and info[0][5] == 1):
            raise KbError(again)       # the id is the table's key, so no two rows share one
    return "ok"


def _connect(index_root, create, read_only=False):
    path = path_of(index_root)
    if os.path.islink(path):
        raise KbError("the store of agent topics is a link, which is not followed")
    if not os.path.lexists(path):
        if not create:
            return None
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        os.close(fd)
    if not os.path.isfile(path):
        raise KbError("the store of agent topics is not a plain file")
    if create:
        os.chmod(path, 0o600, follow_symlinks=False)
    if read_only:
        st = os.stat(path, follow_symlinks=False)
        if st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise KbError("the store of agent topics can be written by someone other than its owner, so it is not used")
    try:
        if read_only:
            conn = sqlite3.connect("file:" + urllib.parse.quote(path) + "?mode=ro", uri=True, timeout=30, isolation_level=None)
        else:
            conn = sqlite3.connect(path, timeout=30, isolation_level=None)
    except sqlite3.Error as e:
        raise KbError(f"the store of agent topics cannot be opened ({e})") from None
    return conn


def _write(index_root, act):
    """Run `act(conn)` in one immediate transaction, the file made if it is new."""
    conn = _connect(index_root, create=True)
    with closing(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            if _shape(conn) == "empty":
                for statement in _SCHEMA:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
            _check_values(conn)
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


def _check_values(conn):
    """Refuse a store whose values are not of the types this engine writes, so that nothing later fails on them."""
    bad = conn.execute(
        "SELECT 1 FROM topics WHERE typeof(id) != 'integer' OR typeof(topic) != 'text' OR typeof(key) != 'text' "
        "OR typeof(project) != 'text' OR typeof(reason) != 'text' OR typeof(added) != 'integer' OR typeof(expires) != 'integer' "
        "OR typeof(removed) NOT IN ('integer', 'null') LIMIT 1").fetchone() or conn.execute(
        "SELECT 1 FROM events WHERE typeof(topic_id) != 'integer' OR typeof(at) != 'integer' OR kind IS NULL OR kind NOT IN ('add', 'renew') "
        "OR typeof(project) != 'text' OR typeof(reason) != 'text' LIMIT 1").fetchone()
    if bad:
        raise KbError("the store of agent topics holds a value of the wrong type: it is not one this engine writes")


def _room(conn, bound, now):
    """Refuse if the adds and renewals of the period fill the limit, with the time of the next one allowed."""
    since = now - bound["period_days"] * DAY
    times = [r[0] for r in conn.execute("SELECT at FROM events WHERE at > ? ORDER BY at", (since,))]
    if len(times) >= bound["per_period"]:
        nxt = times[len(times) - bound["per_period"]] + bound["period_days"] * DAY
        raise KbError(f"the limit of {bound['per_period']} topics added or renewed in any {bound['period_days']} days is reached: "
                      f"the next is allowed at {_stamp(nxt)}")


def add(index_root, *, topic, reason, project, seed, bound, now):
    """Add a topic for the crawl. `seed` is the list of the owner's topics; a repeat of one of them, of a live agent topic or of one
    the owner removed is refused. Returns the topic's record."""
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
        _room(conn, bound, t)
        expires = t + bound["expiry_days"] * DAY
        if row is None:
            cur = conn.execute("INSERT INTO topics (topic, key, project, reason, added, expires, removed) VALUES (?, ?, ?, ?, ?, ?, NULL)",
                               (text, key, project, reason, t, expires))
            topic_id = cur.lastrowid
        else:
            topic_id = row[0]
            conn.execute("UPDATE topics SET topic = ?, project = ?, reason = ?, added = ?, expires = ? WHERE id = ?",
                         (text, project, reason, t, expires, topic_id))
        conn.execute("INSERT INTO events (topic_id, kind, at, project, reason) VALUES (?, 'add', ?, ?, ?)", (topic_id, t, project, reason))
        return {"topic": text, "added": _stamp(t), "expires": _stamp(expires)}

    return _write(index_root, act)


def renew(index_root, *, topic, bound, now):
    """Renew a live topic, at most once a period: its expiry becomes now plus `expiry_days`. It counts against the limit."""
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
        since = t - bound["period_days"] * DAY
        if conn.execute("SELECT 1 FROM events WHERE topic_id = ? AND kind = 'renew' AND at > ?", (topic_id, since)).fetchone():
            raise KbError(f"a topic can be renewed at most once a period of {bound['period_days']} days")
        _room(conn, bound, t)
        new = t + bound["expiry_days"] * DAY
        conn.execute("UPDATE topics SET expires = ? WHERE id = ?", (new, topic_id))
        conn.execute("INSERT INTO events (topic_id, kind, at, project, reason) VALUES (?, 'renew', ?, ?, ?)", (topic_id, t, project, reason))
        return {"topic": text, "expires": _stamp(new)}

    return _write(index_root, act)


def remove(index_root, *, topic, now):
    """The owner's: take a topic out of the crawl from the next day (UTC). Its record and its events stay, so its slots stay counted."""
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


def listing(index_root, *, now):
    """Every agent topic ever added, oldest first: its text, `status` (live, expired or removed), project, reason, when it was added,
    when it expires, when it was removed (or null) and the times of its renewals since it was last added. A missing store is an empty
    list, and nothing is made."""
    t = _seconds(now)
    conn = _connect(index_root, create=False)
    if conn is None:
        return []
    with closing(conn):
        try:
            if _shape(conn) == "empty":
                return []
            _check_values(conn)
            out = []
            for topic_id, text, project, reason, added, expires, removed in conn.execute(
                    "SELECT id, topic, project, reason, added, expires, removed FROM topics ORDER BY added, id").fetchall():
                renewals = [r[0] for r in conn.execute(
                    "SELECT at FROM events WHERE topic_id = ? AND kind = 'renew' AND at >= ? ORDER BY at", (topic_id, added))]
                status = "removed" if removed is not None else "live" if expires > t else "expired"
                out.append({"topic": text, "status": status, "project": project, "reason": reason, "added": _stamp(added),
                            "expires": _stamp(expires), "removed": None if removed is None else _stamp(removed),
                            "renewals": [_stamp(r) for r in renewals]})
            return out
        except sqlite3.Error as e:
            raise KbError(f"the store of agent topics cannot be read ({e})") from None
        except (OverflowError, OSError, ValueError):
            raise KbError("the store of agent topics holds a time that is not a time") from None


def _limit_replay(events, bound):
    """The ids of the events within the limit, taken in time order: an event is within it when fewer than `per_period` events already
    taken fall in the period before it. What the command enforces, so an event over it was written by other means."""
    period, taken, kept = bound["period_days"] * DAY, collections.deque(), set()
    for event_id, _topic_id, _kind, at in events:
        while taken and taken[0] <= at - period:
            taken.popleft()
        if len(taken) < bound["per_period"]:
            taken.append(at)
            kept.add(event_id)
    return kept


def for_day(index_root, *, now, bound, seed, weight):
    """The agent topics a refill at `now` uses, read strictly and written nowhere: `{"topics": [(text, weight, "agent"), ...],
    "dropped": [{"id", "reason"}, ...], "unusable": None or a reason}`. The topics of a day are those live at the start of its UTC day
    (so a topic added, renewed or removed during the day counts from the next day, and every refill of a day picks the same; one that
    expires during the day keeps its place until the day ends). Lives are worked out again from the events and the plan's `bound`, not from the stored expiry: an event after
    `now` or over the limit is not counted, and a topic whose text fails `check_topic`, repeats a seed topic or another agent topic, or
    has no live add, is left out. A reason never holds the topic's text. A missing store is no topic and makes no file; a store that
    cannot be used is no topic and a reason, so a damaged store never stops the seed's refill."""
    _check_bound(bound)
    if type(weight) is not int or weight < 1:
        raise KbError("the weight of the agent topics is a whole number from 1")
    t = _seconds(now)
    start = int(datetime.datetime.fromtimestamp(t, datetime.timezone.utc).replace(hour=0, minute=0, second=0).timestamp())
    seed_keys = {key_of(s) for s in seed}
    out = {"topics": [], "dropped": [], "unusable": None}
    try:
        conn = _connect(index_root, create=False, read_only=True)
    except KbError as e:
        out["unusable"] = str(e)
        return out
    if conn is None:
        return out
    with closing(conn):
        try:
            if _shape(conn) == "empty":
                return out
            _check_values(conn)
            rows = conn.execute("SELECT id, topic, removed FROM topics ORDER BY id").fetchall()
            events = conn.execute("SELECT id, topic_id, kind, at FROM events ORDER BY at, id").fetchall()
        except sqlite3.Error as e:
            out["unusable"] = f"the store of agent topics cannot be read ({e})"
            return out
        except KbError as e:
            out["unusable"] = str(e)
            return out
    late = {e[0] for e in events if e[3] > t}
    kept = _limit_replay([e for e in events if e[0] not in late], bound)
    life = bound["expiry_days"] * DAY
    seen = set(seed_keys)
    by_topic = {}
    for e in events:
        by_topic.setdefault(e[1], []).append(e)
    for topic_id, text, removed in rows:
        mine = by_topic.get(topic_id, [])
        expires, notes = None, []
        for event_id, _tid, kind, at in mine:
            if event_id in late:
                notes.append("a time after now")
            elif event_id not in kept:
                notes.append("over the limit")
            elif at >= start:
                continue    # counted from the next day
            elif kind == "add":
                expires = at + life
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
        elif notes and (expires is None or expires <= start):
            reason = notes[-1]
        elif not any(e[2] == "add" for e in mine):
            reason = "has no add"
        if reason is not None:
            out["dropped"].append({"id": topic_id, "reason": reason})
            continue
        seen.add(key_of(text))
        if removed is not None and removed <= start:
            continue    # a removal counts from the next day, so every refill of a day picks the same
        if expires is not None and expires > start:
            out["topics"].append((text, weight, "agent"))
    return out


def command(index_root, cfg, action, *, topic=None, reason=None, project=None, now, kb_root=None):
    """The `crawl-topic` command. `add` and `renew` take the bound from the approved crawl plan, and `add` compares against its
    approved seed topics, as the crawl does; with no approved plan (or one the engine's code or model settings no longer match) they
    are refused. `remove` and `list` need no approval."""
    if action in ("add", "renew"):
        from . import crawlapprove, crawlplan, crawltopics
        try:
            approved = crawlapprove.load_approved(index_root, cfg, kb_root)
        except crawlapprove.NotApproved as e:
            raise KbError(f"agents add and renew topics only within an approved crawl plan: {e}") from None
        bound = crawlplan.agent_bound(approved["plan"])
        if action == "renew":
            return renew(index_root, topic=topic, bound=bound, now=now)
        seed = [t[0] for t in crawltopics.read_topics(approved["plan"]["topics"])]
        return add(index_root, topic=topic, reason=reason, project=project, seed=seed, bound=bound, now=now)
    if action == "remove":
        return remove(index_root, topic=topic, now=now)
    if action == "list":
        return {"topics": listing(index_root, now=now)}
    raise KbError("the action is add, renew, remove or list")
