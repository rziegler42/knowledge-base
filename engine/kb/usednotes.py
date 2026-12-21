"""Used notes: which library book an agent read for a piece of work in a project, and what it changed there (`docs/specs/reading.md`,
"Used notes"; the plan `2026-12-20-record-which-source-was-used-and-what-it-changed`).

One SQLite file in the index root holds the notes, outside the books and outside what the crawl approval's digest covers:

    used-notes.sqlite
      notes   one row per note: the book, what it changed (`CHANGED`), how the book was found (`FOUND_BY`), the project as the agent
              named it and its key (what two spellings of one project are compared by, as the topic store compares them), the UTC day
              and the time

A note holds no free text but the project's name, and no text of the project. It is an agent's claim, and the report says so.

**The bound.** The same book, project, change and way of finding on one UTC day are one note: a second add succeeds and stores nothing.
At most `PER_DAY` new notes are stored in any 24 hours over all projects and `PER_PROJECT` for one project. An add that is stored
deletes the notes older than `KEEP_DAYS` days; a refused add changes nothing. The report counts only the last `KEEP_DAYS` days.

An add reads the library, read only, to check that the book exists and is active, and is refused when the library cannot be read. Every
write is one transaction (`BEGIN IMMEDIATE`) on a file that is not a link and that no one but its owner can write, and every row is
checked when the store is read. Times are whole seconds since the epoch, in UTC."""

import datetime
import os
import re
import sqlite3
import urllib.parse
from contextlib import closing

from . import KbError, agenttopics, ids

FILE = "used-notes.sqlite"
FORMAT = 1
CHANGED = ("decision", "design", "test", "nothing")
FOUND_BY = ("search", "problem-search", "theme-walk", "asked-for", "known")
PER_DAY = 200            # new notes in any 24 hours over all projects: a guess to stop a loop, not measured
PER_PROJECT = 50         # and for one project, so one project cannot use up the day for the others
KEEP_DAYS = 180          # `library.md`, the agreed retention
MAX_ROWS = 100_000       # far past `PER_DAY` times `KEEP_DAYS`, and keeps a read bounded
MAX_TIME = 253402300800  # the first second of the year 10000
DAY_SECONDS = 86400
NOTE = "the counts are of notes that agents recorded: claims, not checked against the projects"

_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_SCHEMA = ("CREATE TABLE notes (seq INTEGER PRIMARY KEY, book TEXT NOT NULL, changed TEXT NOT NULL, found_by TEXT NOT NULL, "
           "project TEXT NOT NULL, key TEXT NOT NULL, day TEXT NOT NULL, at INTEGER NOT NULL)",)
_COLUMNS = ["seq", "book", "changed", "found_by", "project", "key", "day", "at"]
_OTHER_SHAPE = "the store of used notes is not one this engine writes: move it aside"


def path_of(index_root):
    return os.path.join(os.fspath(index_root), FILE)


def _stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _day_of(seconds):
    return _stamp(seconds)[:10]


def _seconds(now):
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("the time is a datetime with a time zone")
    return int(now.timestamp())


def _check_day(text, name):
    if not isinstance(text, str) or not _DAY.fullmatch(text):
        raise KbError(f"{name} is a day written YYYY-MM-DD")
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        raise KbError(f"{name} is a day written YYYY-MM-DD") from None
    return text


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


def _check_words(changed, found_by):
    if changed not in CHANGED:
        raise KbError("--changed is one of " + ", ".join(CHANGED))
    if found_by not in FOUND_BY:
        raise KbError("--found-by is one of " + ", ".join(FOUND_BY))


def _check_book(library, book):
    """Refuse unless `book` is an active book of the library. A library whose books folder is not there cannot be read, which is
    told apart from a book that does not exist."""
    ids.check_id(book)
    try:
        if not os.path.isdir(os.path.dirname(os.path.dirname(library.book_dir(book)))):
            raise KbError("the library cannot be read (its disk may not be mounted): no note is stored")
        root = library.read_book(book)
    except OSError:
        raise KbError("the library cannot be read: no note is stored") from None
    except KbError as e:
        if str(e).startswith("no such book") or str(e).startswith("the library cannot be read"):
            raise
        raise KbError("the library cannot be read: no note is stored") from None
    if root.get("state") != "active":
        raise KbError("the book is not active")


def _connect(index_root, create):
    path = path_of(index_root)
    if os.path.islink(path):
        raise KbError("the store of used notes is a link, which is not followed")
    made = False
    if not os.path.lexists(path):
        if not create:
            return None
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
            made = True
    if os.path.islink(path) or not os.path.isfile(path):
        raise KbError("the store of used notes is not a plain file")
    if made:
        os.chmod(path, 0o600, follow_symlinks=False)
    else:
        st = os.stat(path, follow_symlinks=False)
        if st.st_uid != os.getuid() or st.st_mode & 0o022:
            raise KbError("the store of used notes belongs to someone else or can be written by someone other than its owner, so it is not used")
        if create and st.st_mode & 0o077:
            os.chmod(path, st.st_mode & 0o700, follow_symlinks=False)
    try:
        if create:
            return sqlite3.connect(path, timeout=30, isolation_level=None)
        return sqlite3.connect("file:" + urllib.parse.quote(path) + "?mode=ro", uri=True, timeout=30, isolation_level=None)
    except sqlite3.Error as e:
        raise KbError(f"the store of used notes cannot be opened ({e})") from None


def _shape(conn):
    objects = conn.execute("SELECT type, name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if not objects and version == 0:
        return "empty"
    if version != FORMAT or objects != [("table", "notes")]:
        raise KbError(_OTHER_SHAPE)
    info = conn.execute("PRAGMA table_info(notes)").fetchall()
    if [r[1] for r in info] != _COLUMNS or not (info[0][2].upper() == "INTEGER" and info[0][5] == 1):
        raise KbError(_OTHER_SHAPE)
    return "ok"


def _valid(row):
    _seq, book, changed, found_by, project, key, day, t = row
    if type(t) is not int or not 0 <= t < MAX_TIME or day != _day_of(t):
        return False
    if changed not in CHANGED or found_by not in FOUND_BY:
        return False
    try:
        ids.check_id(book)
        return _project(project) == (project, key)
    except KbError:
        return False


def _rows(conn):
    rows = conn.execute("SELECT " + ", ".join(_COLUMNS) + " FROM notes ORDER BY seq LIMIT ?", (MAX_ROWS + 1,)).fetchall()
    if len(rows) > MAX_ROWS or not all(_valid(r) for r in rows):
        raise KbError(_OTHER_SHAPE)
    return rows


def _write(index_root, act):
    conn = _connect(index_root, create=True)
    with closing(conn):
        try:
            conn.execute("BEGIN IMMEDIATE")
            if _shape(conn) == "empty":
                for statement in _SCHEMA:
                    conn.execute(statement)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
            result = act(conn, _rows(conn))
            conn.execute("COMMIT")
            return result
        except sqlite3.Error as e:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise KbError(f"the store of used notes cannot be used ({e})") from None
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise


def _read(index_root):
    try:
        conn = _connect(index_root, create=False)
        if conn is None:
            return []
        with closing(conn):
            conn.execute("BEGIN")
            try:
                return [] if _shape(conn) == "empty" else _rows(conn)
            finally:
                conn.execute("ROLLBACK")
    except sqlite3.Error as e:
        raise KbError(f"the store of used notes cannot be read ({e})") from None


def add(index_root, *, book, changed, found_by, project, now, library):
    """Record that `book` was read for a piece of work in `project` and what it changed. `library` is the library store, read only."""
    _check_words(changed, found_by)
    project, key = _project(project)
    t = _seconds(now)
    _check_book(library, book)
    day = _day_of(t)
    out = {"book": book, "changed": changed, "found_by": found_by, "project": project, "at": _stamp(t)}

    def act(conn, rows):
        if any(r[1] == book and r[2] == changed and r[3] == found_by and r[5] == key and r[6] == day for r in rows):
            return dict(out, stored=False)
        recent = [r for r in rows if t - DAY_SECONDS < r[7] <= t]
        if len(recent) >= PER_DAY:
            raise KbError(f"at most {PER_DAY} notes are stored in 24 hours over all projects: no note is stored, try again later")
        mine = sum(1 for r in recent if r[5] == key)
        if mine >= PER_PROJECT:
            raise KbError(f"at most {PER_PROJECT} notes are stored in 24 hours for one project: no note is stored, try again later")
        if len(rows) >= MAX_ROWS:
            raise KbError("the store of used notes is full: the owner can clear it")
        conn.execute("DELETE FROM notes WHERE at < ?", (t - KEEP_DAYS * DAY_SECONDS,))
        conn.execute("INSERT INTO notes (book, changed, found_by, project, key, day, at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                     (book, changed, found_by, project, key, day, t))
        return dict(out, stored=True)

    return _write(index_root, act)


def _counts(rows):
    return {"notes": len(rows), "books": len({r[1] for r in rows}),
            "changed": {w: sum(1 for r in rows if r[2] == w) for w in CHANGED},
            "found_by": {w: sum(1 for r in rows if r[3] == w) for w in FOUND_BY}}


def report(index_root, *, now, project=None, since=None):
    """The owner's: the notes of the last `KEEP_DAYS` days, from `since` if it is later, counted over all and by project. Reads only."""
    t = _seconds(now)
    oldest = t - KEEP_DAYS * DAY_SECONDS          # what a stored add keeps
    first = _day_of(oldest)
    if since is not None:
        first = max(first, _check_day(since, "--since"))
    mine = None if project is None else _project(project)[1]
    rows = [r for r in _read(index_root) if oldest <= r[7] <= t and r[6] >= first and (mine is None or r[5] == mine)]
    projects = {}
    for r in rows:
        projects.setdefault(r[5], []).append(r)
    listed = [dict(project=group[-1][4], **_counts(group)) for _key, group in sorted(projects.items())]
    return dict(note=NOTE, **{"from": first, "to": _day_of(t)}, **_counts(rows), projects=listed)


def clear(index_root, *, before):
    """The owner's: delete the notes of the days before `before`. A missing store is not made."""
    before = _check_day(before, "--before")
    if not os.path.lexists(path_of(index_root)):
        return {"cleared": 0, "before": before}

    def act(conn, rows):
        n = sum(1 for r in rows if r[6] < before)
        conn.execute("DELETE FROM notes WHERE day < ?", (before,))
        return {"cleared": n, "before": before}

    return _write(index_root, act)
