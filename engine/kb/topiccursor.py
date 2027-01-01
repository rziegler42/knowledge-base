"""The cursor of each crawl topic, seed or agent (`docs/specs/crawl-topics.md`, "Serving a request"; plan
`2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment C).

One SQLite file in the index root, beside the queue and outside what the crawl approval's digest covers:

    crawl/topic-cursor.sqlite
      cursors   one row per topic: its key (`agenttopics.key_of` of its text, and no other text), its number of searches, the next of its
                queries to ask, the next page of results, its searches in a row that queued nothing new (the streak towards unserved),
                and, for an agent topic, when it last became outstanding (0 for any other)

It is kept apart from `candidates.sqlite`, whose strict check of its shape would refuse a new table and stop every run. A search asks
the cursor's query, and after the last query the next page; after `max_pages` pages of every query the cursor starts again. With no
source on that takes a page, only the first page is asked, so the cursor goes round the queries.

Anything that can write the index root could write this file, so nothing in it is trusted: a file that is a link, not a plain file,
not the owner's, writable by others, not SQLite or not of this shape is put aside (renamed, never followed) and a new one made, and
only the newest file put aside is kept (an older one is removed, a link itself and never its target, a folder of that name never);
a row whose values are not whole numbers in range (a query under `queries_per_topic`, a page from 1 to `max_pages`, counts from 0)
is reset to the start. The check compares the table's whole definition and the file's integrity, not only its columns, and a read or
a write that fails all the same puts the file aside and keeps the cursors in memory for the rest of the run. Each is a note for the
log, which never holds a key. When no file can be made, the cursors are kept in memory for the run (`fallback`). Nothing here ever stops
a refill.

A topic may have fewer queries than `queries_per_topic` (a model that answers one line, or the two or three made without a model): the
caller gives the number made (`queries`), and the cursor goes round those and then to the next page, never the same page again."""

import datetime
import os
import sqlite3
import stat
import urllib.parse
from contextlib import closing

from . import KbError

FILE = os.path.join("crawl", "topic-cursor.sqlite")
FORMAT = 1
MAX_COUNT = 10 ** 9
HELD = "held"    # the `new_rows` of a search that queued no row and held a new one at a stuck site: the streak is left as it was
MAX_SINCE = 2 ** 40
MAX_KEY = 2000
_FIELDS = ("searches", "query", "page", "streak", "since")
_SCHEMA = ("CREATE TABLE cursors (key TEXT PRIMARY KEY, searches INTEGER NOT NULL, query INTEGER NOT NULL, page INTEGER NOT NULL, "
           "streak INTEGER NOT NULL, since INTEGER NOT NULL)")
_COLUMNS = ["key", *_FIELDS]


def path_of(index_root):
    return os.path.join(os.fspath(index_root), FILE)


def _fresh(since=0):
    return {"searches": 0, "query": 0, "page": 1, "streak": 0, "since": since}


def _check_key(key):
    if not isinstance(key, str) or not 1 <= len(key) <= MAX_KEY:
        raise KbError(f"a cursor's key is text of 1 to {MAX_KEY} characters")
    return key


def _whole(value, low, high):
    return type(value) is int and low <= value <= high


class Memory:
    """The cursors of a run kept in memory: when no file can be used, and for a check that writes nothing."""

    def __init__(self, *, queries_per_topic, max_pages, notes=None, fallback=False):
        if not _whole(queries_per_topic, 1, 10) or not _whole(max_pages, 1, 100):
            raise KbError("the cursors take queries_per_topic from 1 to 10 and max_pages from 1 to 100")
        self.queries, self.pages, self.rows, self.notes = queries_per_topic, max_pages, {}, list(notes or [])
        self.fallback = fallback          # true when a file was wanted and none could be used: the cursors last this run only

    def _read(self, key):
        return self.rows.get(key)

    def _write(self, key, row):
        self.rows[key] = dict(row)

    def get(self, key):
        """The cursor of a topic: a new topic, or a row out of range (reset, with a note), starts fresh."""
        row = self._read(_check_key(key))
        if row is None:
            return _fresh()
        if not (_whole(row.get("searches"), 0, MAX_COUNT) and _whole(row.get("query"), 0, self.queries - 1)
                and _whole(row.get("page"), 1, self.pages) and _whole(row.get("streak"), 0, MAX_COUNT)
                and _whole(row.get("since"), 0, MAX_SINCE)):
            self.notes.append("a topic's cursor was out of range and starts again from its first query")
            self._write(key, _fresh())
            return _fresh()
        return {f: row[f] for f in _FIELDS}

    def _moved(self, row, pages, queries=None):
        if not _whole(pages, 1, self.pages):
            raise KbError(f"the pages of a cursor are from 1 to {self.pages}")
        if queries is not None and not _whole(queries, 1, 10 ** 6):
            raise KbError("the queries made for a topic are a whole number from 1")
        made = self.queries if queries is None else min(queries, self.queries)
        query, page = row["query"] + 1, row["page"]
        if query >= made:
            query, page = 0, page + 1
        if page > pages:
            page = 1
        return dict(row, query=query, page=page)

    def advance(self, key, *, new_rows, pages, queries=None):
        """After a search that counted: one more search, the streak cleared when it queued something new (`new_rows` True), raised
        when it found nothing new (False), and left as it was when it queued nothing and held a new row at a stuck site (`HELD`; plan
        `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment A), and the next query or page
        (`pages`: the pages the sources that are on can give, 1 when none takes a page; `queries`: the queries made for the topic,
        when fewer than the plan's number). Any other `new_rows` is refused, so that no other value can clear the streak."""
        if not (new_rows is True or new_rows is False or (type(new_rows) is str and new_rows == HELD)):
            raise KbError('new_rows is True, False or "held"')
        row = self._moved(self.get(key), pages, queries)
        row["searches"] = min(row["searches"] + 1, MAX_COUNT)
        if new_rows is True:
            row["streak"] = 0
        elif new_rows is False:
            row["streak"] = min(row["streak"] + 1, MAX_COUNT)
        self._write(key, row)

    def skip(self, key, *, pages, queries=None):
        """Past a query that could not be asked, which counts for nothing."""
        self._write(key, self._moved(self.get(key), pages, queries))

    def seek(self, key, *, query, page):
        """Put the cursor at a query and a page, its counts kept (a place past the queries a topic has goes on from the next page)."""
        if not _whole(query, 0, self.queries - 1) or not _whole(page, 1, self.pages):
            raise KbError("a cursor's place is a query under queries_per_topic and a page from 1 to max_pages")
        self._write(key, dict(self.get(key), query=query, page=page))

    def restart(self, key, *, since):
        """An agent topic outstanding again after it finished: its tries are cleared."""
        if not _whole(since, 0, MAX_SINCE):
            raise KbError("since is a time in whole seconds")
        self._write(_check_key(key), _fresh(since))

    def close(self):
        pass


class Store(Memory):
    """The cursors in their file, each change written at once. A read or a write that fails puts the file aside and keeps the cursors
    in memory for the rest of the run."""

    def __init__(self, conn, path, **kw):
        super().__init__(**kw)
        self.conn, self.path = conn, path

    def _failed(self):
        try:
            self.conn.close()
        except sqlite3.Error:
            pass
        self.conn = None
        try:
            _put_aside(self.path)
            aside = "put aside"
        except OSError:
            aside = "left where it is"
        self.notes.append(f"the file of topic cursors failed and was {aside}: the cursors are kept in memory for the rest of this run")

    def _read(self, key):
        if self.conn is not None:
            try:
                row = self.conn.execute("SELECT searches, query, page, streak, since FROM cursors WHERE key = ?", (key,)).fetchone()
                return None if row is None else dict(zip(_FIELDS, row))
            except sqlite3.Error:
                self._failed()
        return Memory._read(self, key)

    def _write(self, key, row):
        if self.conn is not None:
            try:
                self.conn.execute("INSERT INTO cursors (key, searches, query, page, streak, since) VALUES (?, ?, ?, ?, ?, ?) "
                                  "ON CONFLICT(key) DO UPDATE SET searches = excluded.searches, query = excluded.query, page = excluded.page, "
                                  "streak = excluded.streak, since = excluded.since", (key, *(row[f] for f in _FIELDS)))
                return
            except sqlite3.Error:
                self._failed()
        Memory._write(self, key, row)

    def close(self):
        if self.conn is not None:
            self.conn.close()


def _fault(path, *, read_only=False):
    """Why the file cannot be used as it is, or None. `read_only` opens it so that nothing is written, not even a journal rolled
    back, and waits less for a lock."""
    if os.path.islink(path) or not os.path.isfile(path):
        return "it is not a plain file"
    st = os.stat(path, follow_symlinks=False)
    if st.st_uid != os.getuid() or st.st_mode & 0o022:
        return "it belongs to someone else or others can write it"
    try:
        opened = (sqlite3.connect(f"file:{urllib.parse.quote(path)}?mode=ro", uri=True, timeout=5) if read_only
                  else sqlite3.connect(path, timeout=30))
        with closing(opened) as conn:
            objects = conn.execute("SELECT type, name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            info = conn.execute("PRAGMA table_info(cursors)").fetchall()
            whole = conn.execute("PRAGMA quick_check").fetchall()
    except sqlite3.Error:
        return "it is not a database of cursors"
    if whole != [("ok",)]:
        return "it is damaged"
    if version != FORMAT or objects != [("table", "cursors", _SCHEMA)] or [r[1] for r in info] != _COLUMNS:
        return "it is not of the shape this engine writes"
    return None


def _put_aside(path):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for n in range(100):
        target = f"{path}.aside-{stamp}" + (f"-{n}" if n else "")
        if not os.path.lexists(target):
            os.rename(path, target)       # a link is renamed itself, never followed
            _drop_older_asides(path, target)
            return
    raise OSError("no free name to put the file aside")


def _drop_older_asides(path, kept):
    """Remove the files put aside before `kept`, so that a file put aside at every run does not leave one a run: only the newest is kept.
    A name that is a link is removed itself, never followed; a folder of that name is left alone; one that cannot be removed stays."""
    folder, prefix = os.path.dirname(path), os.path.basename(path) + ".aside-"
    try:
        names = os.listdir(folder)
    except OSError:                    # the file is put aside all the same: the older ones stay, and nothing else fails
        return
    for name in names:
        older = os.path.join(folder, name)
        if not name.startswith(prefix) or older == kept:
            continue
        try:
            if stat.S_ISDIR(os.stat(older, follow_symlinks=False).st_mode):
                continue
            os.unlink(older)
        except OSError:
            continue


def read_searches(index_root):
    """Each topic's searches, by its key, read only for `crawl-status`: nothing is made, put aside or changed. No file is no search
    yet (`{}`); a file the crawl would put aside, or one that cannot be read, gives None. A count out of range is left out, as the
    crawl would start that cursor again."""
    path = path_of(index_root)
    if not os.path.lexists(path):
        return {}
    if _fault(path, read_only=True) is not None:
        return None
    try:
        with closing(sqlite3.connect(f"file:{urllib.parse.quote(path)}?mode=ro", uri=True, timeout=5)) as conn:
            rows = conn.execute("SELECT key, searches FROM cursors").fetchall()
    except sqlite3.Error:
        return None
    return {key: n for key, n in rows if isinstance(key, str) and _whole(n, 0, MAX_COUNT)}


def open_cursors(index_root, *, queries_per_topic, max_pages):
    """The cursors of the crawl topics: from their file, made when missing; one that cannot be used is put aside and a new one made;
    when no file can be had, in memory for the run. `notes` says what was done, for the log."""
    Memory(queries_per_topic=queries_per_topic, max_pages=max_pages)       # the settings, checked before any file is touched
    path, notes = path_of(index_root), []
    try:
        if os.path.lexists(path):
            fault = _fault(path)
            if fault is not None:
                _put_aside(path)
                notes.append(f"the file of topic cursors was put aside ({fault}) and every topic starts again from its first query")
        if not os.path.lexists(path):
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC, 0o600)
            os.close(fd)
            os.chmod(path, 0o600, follow_symlinks=False)
            with closing(sqlite3.connect(path, timeout=30)) as conn:
                conn.execute(_SCHEMA)
                conn.execute(f"PRAGMA user_version = {FORMAT}")
                conn.commit()
        elif os.stat(path, follow_symlinks=False).st_mode & 0o777 != 0o600:      # the owner's own file: private, and writable by the owner
            os.chmod(path, 0o600, follow_symlinks=False)
        conn = sqlite3.connect(path, timeout=30, isolation_level=None)
    except (OSError, sqlite3.Error):
        notes.append("the file of topic cursors cannot be used: the cursors are kept in memory for this run")
        return Memory(queries_per_topic=queries_per_topic, max_pages=max_pages, notes=notes, fallback=True)
    return Store(conn, path, queries_per_topic=queries_per_topic, max_pages=max_pages, notes=notes)
