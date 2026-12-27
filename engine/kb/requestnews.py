"""What a project learns of its requests: the changes to its own agent topics and paper requests since the project last looked
(`docs/specs/crawl-topics.md`, "What a project learns of its requests"; the plan `2026-12-21-tell-a-project-what-became-of-its-requests`).

One SQLite file in the index root's `crawl` folder holds each project's last look, outside the books and outside what the crawl
approval's digest covers:

    crawl/request-looks.sqlite
      looks   one row per project key: the project as the agent named it, its key (as the topic store compares projects), the time and
              the key of the last change the project marked seen, when the row was first made, and when it was last written

**The window.** A reply covers the changes after the project's look and at or before `read_to`, which is fixed before either request
store is read at the whole second `DELAY` seconds before the clock. The stores stamp events in whole seconds, before they commit, so an
event written while they are read comes in a later reply. A project with no look, or one whose look is older than `KEEP_DAYS` days, sees
the last `FIRST_DAYS` days.

**What is a change.** For each of the project's own agent topics that is not removed, a finish (loaded or unserved) or an expiry in the
window; for each of its own paper requests that the owner has not removed, an end in the window, available with its book or ended with
its reason. A fulfilled topic is the agent's own act and is not news. Each change has a key that orders the changes of one second:
`topic:<state>:<topic key>`, `expiry:<topic key>` and `work:<request id>`.

**Paging.** Changes are listed oldest first, at most `MAX_CHANGES` and within `BUDGET` characters as printed. When a limit stops the list
the reply says `more` and gives a cursor, the time and key of the last change listed; marking it seen keeps every change not yet listed in
the next window. When nothing is left, the cursor is `read_to`.

**Seen.** `news` writes nothing. `seen` records the cursor of a reply as the project's look. The store holds one row per project key, at
most `MAX_ROWS` rows (a new project is refused when it is full, so no caller can push out another project's look), at most `NEW_PER_DAY`
new project keys in any 24 hours, and drops looks older than `KEEP_DAYS` days on a write. Every write is one transaction (`BEGIN
IMMEDIATE`) on a file that is not a link and that no one but its owner can write, and every row is checked when the store is read.

A project's name is a claim: one project can give another's name, and then sees which topics are that project's and can mark its look."""

import datetime
import json
import os
import re
import sqlite3
import unicodedata
import urllib.parse
from contextlib import closing

from . import KbError, agenttopics, agentworks, textutil

FILE = os.path.join("crawl", "request-looks.sqlite")
FORMAT = 1
DELAY = 300              # the seconds before the clock that a reply reads to; a write to a request store is far shorter
FIRST_DAYS = 30          # what a project with no look sees
KEEP_DAYS = 180          # a look older than this counts as none, and is dropped on a write
MAX_ROWS = 1000
NEW_PER_DAY = 50         # new project keys in any 24 hours: a guess to stop a loop of invented names, not measured
MAX_CHANGES = 50
BUDGET = 48000           # the printed reply; the helper's reader takes 65,536 characters with its marker lines and its escaping
MAX_COUNTED = 30         # topics whose books are counted in one reply (the default `max_outstanding` until 2026-12-27)
MAX_TIME = 253402300800  # the first second of the year 10000
DAY_SECONDS = 86400
NOTE = "a project's name is a claim; changes of the last five minutes come in a later reply"

# a topic is at most `MAX_TOPIC` characters as stored (NFKC); its key, casefolded and decomposed, is at most three characters for one
# stored character (measured over every code point by the second security look of increment A), so the engine never gives a cursor
# that `seen` refuses; and the bound keeps the reply of `seen`, which repeats the cursor, and each stored look small
MAX_TOPIC_KEY = agenttopics.MAX_TOPIC * 4
_CURSOR = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)(?:/(.{1,%d}))?" % (MAX_TOPIC_KEY + 20), re.S)
_WORK = re.compile(r"work:[0-9a-f]{16}")
_SCHEMA = ("CREATE TABLE looks (seq INTEGER PRIMARY KEY, project TEXT NOT NULL, key TEXT NOT NULL UNIQUE, at INTEGER NOT NULL, "
           "after TEXT, made INTEGER NOT NULL, written INTEGER NOT NULL)",)
_COLUMNS = ["seq", "project", "key", "at", "after", "made", "written"]
_OTHER_SHAPE = "the store of looks is not one this engine writes: move it aside"


def path_of(index_root):
    return os.path.join(os.fspath(index_root), FILE)


def _stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _from_stamp(text):
    return int(datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc).timestamp())


def _seconds(now):
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("the time is a datetime with a time zone")
    return int(now.timestamp())


def _project(raw):
    """`(project, key)`, checked as a crawl topic's project is, or a refusal."""
    text = raw
    for _ in range(4):        # read again until it settles, as `agentworks` does
        again = agenttopics._check_field(text, "project", agenttopics.MAX_PROJECT)
        if again == text:
            break
        text = again
    else:
        raise KbError("the project does not settle into one form: write it plainly")
    key = agenttopics.key_of(text)
    if not key:
        raise KbError("the project holds at least one letter or digit")
    return text, key


def _key_letter(c):
    """True for a character a topic key can hold: a letter or a digit that case folding leaves as it is, `+`, `#`, or a mark that is not a Latin
    accent; never one that `textutil.clean` drops as hidden. As the helper's `key_letter`."""
    if textutil._hidden(c):
        return False
    o = ord(c)
    return (c.isalnum() and c.casefold() == c) or c in "+#" or (unicodedata.category(c).startswith("M") and not 0x300 <= o <= 0x36F)


def _is_key(text):
    """True when `text` is the key of a change: `topic:<state>:<topic key>`, `expiry:<topic key>` or `work:<request id>`. A topic key is
    checked by its characters and not by folding it again: `key_of` can leave two marks out of canonical order, so that the key of its
    key differs, and such a cursor, which this engine gives, would be refused (plan `2026-12-21-tell-a-project-what-became-of-its-requests`,
    increment C)."""
    if not isinstance(text, str):
        return False
    if _WORK.fullmatch(text):
        return True
    for head in ("topic:loaded:", "topic:unserved:", "expiry:"):
        if text.startswith(head):
            rest = text[len(head):]
            return bool(rest) and len(rest) <= MAX_TOPIC_KEY and all(_key_letter(c) for c in rest)
    return False


def _parse_cursor(cursor):
    """`(seconds, key or None)` of a cursor a reply gave, or a refusal that does not repeat it."""
    m = _CURSOR.fullmatch(cursor) if isinstance(cursor, str) else None
    if m is None or (m.group(2) is not None and not _is_key(m.group(2))):
        raise KbError("--seen is a cursor that a reply gave: a UTC time, YYYY-MM-DDTHH:MM:SSZ, and perhaps / and the key of a change")
    try:
        t = _from_stamp(m.group(1))
    except ValueError:
        raise KbError("--seen is a cursor that a reply gave: its time is not a real time") from None
    return t, m.group(2)


def _after(change, look):
    """True when `change` (seconds, key) comes after `look` (seconds, key or None): a look with no key has seen its whole second."""
    t, key = change
    look_t, look_key = look
    if t != look_t:
        return t > look_t
    if look_key is None:
        return False
    return key is None or key > look_key


# the store of looks, modelled on `agentworks`

def _connect(index_root, create):
    path = path_of(index_root)
    if os.path.islink(path):
        raise KbError("the store of looks is a link, which is not followed")
    made = False
    if not os.path.lexists(path):
        if not create:
            return None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        except FileExistsError:
            pass
        except OSError:
            raise KbError("the store of looks cannot be made: the index root has no crawl folder that can be written") from None
        else:
            os.close(fd)
            made = True
    if os.path.islink(path) or not os.path.isfile(path):
        raise KbError("the store of looks is not a plain file")
    if made:
        os.chmod(path, 0o600, follow_symlinks=False)
    else:
        st = os.stat(path, follow_symlinks=False)
        if st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise KbError("the store of looks belongs to someone else or can be written by someone other than its owner, so it is not used")
        if create and st.st_mode & 0o077:
            os.chmod(path, st.st_mode & 0o700, follow_symlinks=False)
    try:
        if create:
            return sqlite3.connect(path, timeout=30, isolation_level=None)
        return sqlite3.connect("file:" + urllib.parse.quote(path) + "?mode=ro", uri=True, timeout=30, isolation_level=None)
    except sqlite3.Error as e:
        raise KbError(f"the store of looks cannot be opened ({e})") from None


def _shape(conn):
    objects = conn.execute("SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite\\_%' ESCAPE '\\'").fetchall()
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if not objects and version == 0:
        return "empty"
    if version != FORMAT or objects != [("table", "looks")]:
        raise KbError(_OTHER_SHAPE)
    info = conn.execute("PRAGMA table_info(looks)").fetchall()
    if [r[1] for r in info] != _COLUMNS or not (info[0][2].upper() == "INTEGER" and info[0][5] == 1):
        raise KbError(_OTHER_SHAPE)
    return "ok"


def _valid(row):
    _seq, project, key, t, after, made, written = row
    if not all(type(v) is int and 0 <= v < MAX_TIME for v in (t, made, written)):
        return False
    if after is not None and not _is_key(after):
        return False
    try:
        return _project(project) == (project, key)
    except KbError:
        return False


def _rows(conn):
    rows = conn.execute("SELECT " + ", ".join(_COLUMNS) + " FROM looks ORDER BY seq LIMIT ?", (MAX_ROWS + 1,)).fetchall()
    if len(rows) > MAX_ROWS or not all(_valid(r) for r in rows):
        raise KbError(_OTHER_SHAPE)
    return rows


def _look_of(index_root, key):
    """The project's recorded look as `(seconds, key or None)`, or None."""
    try:
        conn = _connect(index_root, create=False)
        if conn is None:
            return None
        with closing(conn):
            conn.execute("BEGIN")
            try:
                rows = [] if _shape(conn) == "empty" else _rows(conn)
            finally:
                conn.execute("ROLLBACK")
    except sqlite3.Error as e:
        raise KbError(f"the store of looks cannot be read ({e})") from None
    mine = [r for r in rows if r[2] == key]
    return (mine[0][3], mine[0][4]) if mine else None


def seen(index_root, *, project, cursor, now):
    """Record `cursor`, which a reply of `news` gave, as the project's look. Refused when the cursor is malformed, later than any reply
    could have shown (`DELAY` seconds before the clock) or not after the look already recorded."""
    project, key = _project(project)
    t = _seconds(now)
    look = _parse_cursor(cursor)
    if look[0] > t - DELAY:
        raise KbError("--seen names a time not yet shown: give the cursor of a reply")
    if look[0] < t - KEEP_DAYS * DAY_SECONDS:        # older than any reply shows; and a row the store's check refuses would lock every project out
        raise KbError(f"--seen names a time older than {KEEP_DAYS} days: give the cursor of a reply")
    conn = _connect(index_root, create=True)
    with closing(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            if _shape(conn) == "empty":
                for statement in _SCHEMA:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
            rows = _rows(conn)
            mine = [r for r in rows if r[2] == key]
            if mine and t - mine[0][3] <= KEEP_DAYS * DAY_SECONDS and not _after(look, (mine[0][3], mine[0][4])):
                raise KbError("the project has already seen up to that cursor")
            conn.execute("DELETE FROM looks WHERE written < ?", (t - KEEP_DAYS * DAY_SECONDS,))
            kept = [r for r in rows if r[6] >= t - KEEP_DAYS * DAY_SECONDS]
            if mine and mine[0] in kept:
                conn.execute("UPDATE looks SET project = ?, at = ?, after = ?, written = ? WHERE key = ?", (project, look[0], look[1], t, key))
            else:
                if len(kept) >= MAX_ROWS:
                    raise KbError("the store of looks is full: this project's look is not recorded, so it sees the last 30 days again")
                if sum(1 for r in kept if t - DAY_SECONDS < r[5] <= t) >= NEW_PER_DAY:
                    raise KbError(f"at most {NEW_PER_DAY} new projects record a look in 24 hours: try again later")
                conn.execute("INSERT INTO looks (project, key, at, after, made, written) VALUES (?, ?, ?, ?, ?, ?)",
                             (project, key, look[0], look[1], t, t))
            conn.execute("COMMIT")
        except sqlite3.Error as e:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise KbError(f"the store of looks cannot be used ({e})") from None
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise
    return {"project": project, "seen": cursor}


# the read

UNAVAILABLE = "unavailable"   # the `books` of a topic whose count could not be made
UNAVAILABLE_WHEN = ("the crawl queue cannot be read", "there is no agent topic of that name")   # `agenttopics.books`' refusals that mark one topic only


def _count_books(index_root, cfg, topic, look_t, read_to):
    """The kept, active books of `topic` added in `(look_t, read_to]`: `{books, at_least, busy}`. A busy queue sets `busy`; a queue that
    cannot be read, or a topic removed while the reply was read, makes `books` the mark `UNAVAILABLE`, and the rest of the reply stands.
    Any other refusal fails the reply."""
    try:
        got = agenttopics.books(index_root, cfg, topic=topic, since=_stamp(look_t)[:10], limit=agenttopics.MAX_BOOKS,
                                now=datetime.datetime.fromtimestamp(read_to, datetime.timezone.utc))
    except KbError as e:
        if str(e).startswith("the crawl queue is busy"):
            return {"books": None, "at_least": False, "busy": True}
        if str(e) in UNAVAILABLE_WHEN:
            return {"books": UNAVAILABLE, "at_least": False, "busy": False}
        raise
    n = 0
    for b in got.get("books", []):
        added = b.get("added")
        if b.get("outcome") == "kept" and b.get("state") == "active" and isinstance(added, str):
            try:
                when = _from_stamp(added)
            except ValueError:
                continue
            if look_t < when <= read_to:
                n += 1
    return {"books": n, "at_least": bool(got.get("left_out")), "busy": False}


def news(index_root, cfg, *, project, now):
    """The project's changes since its look, oldest first, paged; reads only."""
    project, key = _project(project)
    read_to = _seconds(now) - DELAY                   # fixed before either store is read
    as_of = datetime.datetime.fromtimestamp(read_to, datetime.timezone.utc)
    look = _look_of(index_root, key)
    if look is None or read_to - look[0] > KEEP_DAYS * DAY_SECONDS:
        look = (read_to - FIRST_DAYS * DAY_SECONDS, None)
    topics = [t for t in agenttopics.listing(index_root, now=as_of, upgrade=False)
              if agenttopics.key_of(t["project"]) == key and t["status"] != "removed"]
    papers = agentworks.listing(index_root, project=project)

    changes = []                                       # (seconds, key, entry)
    for t in topics:
        tkey = agenttopics.key_of(t["topic"])
        if t["state"] in agenttopics.FINISHED and t["state_at"] is not None:
            when = _from_stamp(t["state_at"])
            changes.append((when, f"topic:{t['state']}:{tkey}", {"kind": "topic", "topic": t["topic"], "state": t["state"]}))
        expires = _from_stamp(t["expires"])
        if t["status"] == "expired" and t["state"] != "fulfilled":     # a fulfilled topic is the agent's own act, its expiry too
            changes.append((expires, f"expiry:{tkey}", {"kind": "topic", "topic": t["topic"], "state": "expired"}))
    for p in papers:
        if p["state"] in ("available", "ended") and p["ended_at"] is not None:
            entry = {"kind": "paper", "by": p["by"], "asked": p["asked"], "state": p["state"]}
            entry.update({"book": p["book"]} if p["state"] == "available" else {"why": p["why"]})
            changes.append((_from_stamp(p["ended_at"]), f"work:{p['id']}", entry))
    changes = sorted((c for c in changes if c[0] <= read_to and _after((c[0], c[1]), look)), key=lambda c: (c[0], c[1]))

    changed = {c[1].split(":")[-1] for c in changes if not c[1].startswith("work:")}
    quiet = [t for t in topics if t["status"] == "live" and agenttopics.key_of(t["topic"]) not in changed]
    opened = {"topics": sum(1 for t in topics if t["status"] == "live" and t["state"] == "outstanding"),
              "papers": sum(1 for p in papers if p["state"] not in ("available", "ended", "removed"))}

    # the books of at most MAX_COUNTED topics are counted, those of the latest change first, then the live topics with none
    def latest(t):
        tkey = agenttopics.key_of(t["topic"])
        times = [c[0] for c in changes if not c[1].startswith("work:") and c[1].split(":")[-1] == tkey]
        return max(times) if times else -1
    reach = sorted([t for t in topics if agenttopics.key_of(t["topic"]) in changed] + quiet, key=latest, reverse=True)
    counts = {t["topic"]: _count_books(index_root, cfg, t["topic"], look[0], read_to) for t in reach[:MAX_COUNTED]}
    not_read = {t["topic"] for t in reach[MAX_COUNTED:]}

    def counted(topic):
        got = counts.get(topic, {"books": None, "at_least": False, "busy": False})
        return dict(got, not_read=topic in not_read)

    def build(page, final, live_cut=0):
        listed = []
        for when, key_, entry in page:
            item = dict(at=_stamp(when), key=key_, **entry)
            if entry["kind"] == "topic":
                item.update(counted(entry["topic"]))
            listed.append(item)
        live = [dict(topic=t["topic"], **counted(t["topic"])) for t in quiet[:len(quiet) - live_cut]] if final else []
        shown = {e["topic"] for e in listed + live if "topic" in e}
        return {"project": project, "from": _stamp(look[0]), "read_to": _stamp(read_to), "changes": listed, "live": live,
                "live_left_out": live_cut if final else 0,
                "open": opened, "books_not_read": len(shown & not_read), "more": not final,
                "cursor": _stamp(read_to) if final else f"{listed[-1]['at']}/{listed[-1]['key']}", "note": NOTE}

    def size(out):
        return len(json.dumps(out, indent=1))

    page = []
    for c in changes:
        if len(page) >= MAX_CHANGES or (page and size(build(page + [c], final=False)) > BUDGET):
            break
        page.append(c)
    if len(page) < len(changes):
        return build(page, final=False)
    # the last page: the live topics with no change are added while they fit; those left out are counted, and are live again next time
    lo, hi = 0, len(quiet)
    while lo < hi:
        mid = (lo + hi) // 2
        if size(build(page, final=True, live_cut=mid)) <= BUDGET:
            hi = mid
        else:
            lo = mid + 1
    return build(page, final=True, live_cut=lo)
