"""The fetcher `liquipedia-api`: Liquipedia's wikis, taken only through the MediaWiki API that their terms require (the plan
`2026-12-25-take-liquipedia-pages-through-a-site-fetcher`; the terms at `https://liquipedia.net/api-terms-of-use`, retrieved 2026-12-24, sha256
`43c9cb23b3bded951af1f5610333ba8ee138217cb71c31d7075de7f830a1d8b4`).

This module holds the pieces its capture uses (Increment C):

- **What it claims** (`claim`): `https://liquipedia.net/<wiki>/<title>`, a canonical address with a wiki of `[a-z0-9]+` other than `api`, a title that
  decodes to UTF-8 and holds no character MediaWiki refuses in a title and no `.` or `..` segment, and no query or fragment. The claim is the wiki and
  the title.
- **The title-to-address rule** (`page_address`): a canonical title becomes its page address as MediaWiki writes it, and only when that address claims
  the same title back.
- **The contact** (`read_contact`): the git `user.name` and `user.email` of the engine's checkout, chosen by the owner on 2026-12-25. It is a secret:
  no text of this module holds either value, and a refusal names neither.
- **The policy** (`policy`): the caller's, copied, with the contact in the User-Agent and as the client's secret values for `liquipedia.net` only, gzip
  taken, no redirect followed and JSON only.
- **The pacing** (`Pacing`): the last times a request and a parse ended, kept across processes in `capture/liquipedia.json` in the index root under
  an exclusive lock held from the read of those times through the wait and the whole request, the client's own wait included, until the time it ended
  is written. A request starts 2 seconds or more after the last one ended, and a parse 30 seconds or more after the last parse ended (the terms: one
  request per 2 seconds, one parse per 30), so the sends are spaced at least that. The lock is waited for at most `LOCK_WAIT_S` seconds, which is more
  than a holder's longest turn, and after a lock held too long, for `BUSY_HOLD_S` it is tried once and not waited for. A new, emptied or deleted file is
  read as a request just now, a failed write leaves the last record, a file replaced while a turn waits is opened again, and the process
  keeps its own last times as a floor.
- **The two requests** (`query`, `parse`) and the checks of their answers, among them the contact looked for in every string of the answer in the forms
  an escape, or the library's own cleaning of the text, could spell it.

Every refusal is a `webclient.Refused` with a fixed reason of `ALL_REASONS`, or the caller's own check of the address passed on, so a caller records
nothing for it and no text a server chose reaches it. After the site refuses (HTTP 403, 406 or 429)
nothing more is asked of it in this process."""
import contextlib
import copy
import fcntl
import html
import itertools
import json
import math
import os
import re
import stat
import subprocess
import time
import unicodedata
from collections import namedtuple
from urllib.parse import quote, unquote, unquote_to_bytes, urlencode, urlsplit

from .. import KbError, __version__, textutil, webaddr, webclient

HOST = "liquipedia.net"
MAX_BYTES = 5_000_000          # an answer of the API: a page's article HTML is far smaller
GAP_S = 2.0                    # the terms: at most one request per 2 seconds
PARSE_GAP_S = 30.0             # and at most one `action=parse` per 30 seconds
MAX_WAIT_S = 30.0              # no wait is longer
FUTURE_S = 30.0                # a kept time further ahead than this is refused
GIT_TIMEOUT_S = 5.0
MAX_TITLE_BYTES = 255          # MediaWiki's longest title
REQUEST_TIMEOUT_S = 10.0       # a request's limits, so that a turn is bounded: one network operation
REQUEST_TOTAL_S = 30.0         # and the connection and the body (the address is resolved within the same)
LOCK_WAIT_S = 150.0            # more than a holder's longest turn: its wait, the client's own wait, the resolve and the request
LOCK_POLL_S = 0.1
RECORD_BYTES = 128             # the pacing file's record, padded to this width, so a write never leaves a tail of an older one
REOPENS = 3                    # how often a turn opens the pacing file again when the file at its name is not the one it locked
BUSY_HOLD_S = 600.0            # after a lock held too long, for this long a turn tries the lock once and does not wait for it
PACING_FILE = os.path.join("capture", "liquipedia.json")
LOCK_FILE = os.path.join("capture", "liquipedia.lock")      # the lock of a turn, beside the times: never replaced, and no reason names it
MAX_STRINGS = 100              # the most strings, keys included, an answer may hold: the two answers need a few dozen
TYPES = ("application/json",)
TITLE_SAFE = "-_.~:/!$()*,;@"   # what MediaWiki's page addresses keep unescaped, besides letters and digits
_WIKI = re.compile(r"[a-z0-9]+")
_REFUSED_IN_TITLES = set("|#<>[]{}")
_EMAIL = re.compile(r"[^@\s<>()]+@[^@\s<>().]+(\.[^@\s<>().]+)+")
_TAG = re.compile(r"<[^<>]*>")       # no `<` inside, so a run of `<` with no `>` is read once, not once for each
_SPACES = re.compile(r"[\s_]+")

# the fixed reasons
NO_CONTACT = "the git user name and email of the engine's checkout are not set or not usable, so Liquipedia is not asked"
NO_PAGE = "Liquipedia has no such page"
API_REFUSED = "the Liquipedia API refused the request"
SITE_REFUSED = "Liquipedia refused the request"
STOPPED = "Liquipedia refused an earlier request, so nothing more is asked of it now"
BAD_ANSWER = "the Liquipedia API gave an answer that is not usable"
ECHOED = "the Liquipedia API answer repeats the contact the request was sent with, so it is not taken"
UNREAD = "the Liquipedia API answer could not be read"
PACING_BAD = "the pacing file capture/liquipedia.json in the index root is not usable: delete it"
PACING_BUSY = "another process held the Liquipedia pacing lock too long, so nothing is asked now"
PUT_OFF_MINUTES = {PACING_BUSY: BUSY_HOLD_S / 60, PACING_BAD: 24 * 60}   # the reasons the crawl puts a row off for, keeping its try, and how long:
PUT_OFF = tuple(PUT_OFF_MINUTES)                                          # a busy lock for the hold, a file that is not usable for a day
ALL_REASONS = (NO_CONTACT, NO_PAGE, API_REFUSED, SITE_REFUSED, STOPPED, BAD_ANSWER, ECHOED, UNREAD, PACING_BAD, PACING_BUSY)
_PASSED_ON = ("the address check failed, so the request was not made", f"{HOST} resolves to an address that is not fetched",
              "a secret value is sent only over https to its own hosts, in a call that follows no redirect")
# the client's refusals made before anything is sent, besides the caller's `refused: ...`: fixed texts that hold nothing a server or a resolver chose
SITE_STATUSES = (403, 406, 429)

Claim = namedtuple("Claim", "wiki title")
Contact = namedtuple("Contact", "name email text")
Page = namedtuple("Page", "title page_id revision")
Answer = namedtuple("Answer", "data body result")

_stopped = False               # set once the site refuses, for the rest of this process


def stopped():
    return _stopped


def _reset_stop():
    """For tests: forget an earlier refusal of the site."""
    global _stopped
    _stopped = False


def claim(address):
    """`Claim(wiki, title)` for a Liquipedia page address, or `None`. It makes no request."""
    if not isinstance(address, str) or "#" in address or "?" in address:      # the canonical form drops a fragment: the address as given is judged too
        return None
    try:
        canon = webaddr.canon_address(address)
        parts = urlsplit(canon)
    except (KbError, ValueError):
        return None
    if parts.scheme != "https" or parts.hostname != HOST or parts.port is not None or parts.query or parts.fragment or "?" in canon or "#" in canon:
        return None
    wiki, sep, rest = parts.path[1:].partition("/")
    if not sep or not _WIKI.fullmatch(wiki) or wiki == "api" or not rest or rest in ("index.php", "api.php"):
        return None
    try:
        title = unquote_to_bytes(rest).decode("utf-8")
    except UnicodeDecodeError:
        return None
    if any(c in _REFUSED_IN_TITLES or ord(c) < 32 or 127 <= ord(c) < 160 for c in title):
        return None
    title = re.sub(" +", " ", title.replace("_", " ")).strip(" ")         # as MediaWiki reads a title: runs of spaces and underscores are one space
    if not title or len(title.encode("utf-8")) > MAX_TITLE_BYTES:         # MediaWiki's limit, so its page address always has a canonical form
        return None
    if _dot_segment(title):
        return None
    return Claim(wiki, title)


def _dot_segment(title):
    """Whether a title has a `.` or `..` segment between its slashes, which MediaWiki refuses in a title and which an address resolves into another
    page's (`%2E%2E` decodes to one)."""
    return any(segment in (".", "..") for segment in title.split("/"))


def page_address(wiki, title):
    """The canonical page address of a canonical title, as MediaWiki writes it: spaces as underscores, and every character but letters, digits and
    `TITLE_SAFE` percent-encoded from UTF-8."""
    if not isinstance(wiki, str) or not _WIKI.fullmatch(wiki) or wiki == "api" or not isinstance(title, str) or not title or _dot_segment(title):
        raise webclient.Refused(BAD_ANSWER)
    try:
        address = webaddr.canon_address(f"https://{HOST}/{wiki}/" + quote(title.replace(" ", "_"), safe=TITLE_SAFE))
    except (KbError, ValueError):            # a title the server gave that makes no address (a lone surrogate is a UnicodeEncodeError, a ValueError)
        raise webclient.Refused(BAD_ANSWER) from None
    if claim(address) != (wiki, title):
        raise webclient.Refused(BAD_ANSWER)  # not a canonical title, or one whose address names another page: no book is keyed by it
    return address


def api_address(wiki):
    if not isinstance(wiki, str) or not _WIKI.fullmatch(wiki) or wiki == "api":
        raise webclient.Refused(BAD_ANSWER)
    return f"https://{HOST}/{wiki}/api.php"


def query_address(wiki, title):
    """The address of the query that gives a title's canonical form, its page id and its latest revision."""
    return api_address(wiki) + "?" + urlencode([("action", "query"), ("prop", "info|revisions"), ("rvprop", "ids"), ("redirects", "1"), ("titles", title),
                                                ("format", "json"), ("formatversion", "2")])


def parse_address(wiki, revision):
    """The address of the parse of one revision: its article HTML."""
    return api_address(wiki) + "?" + urlencode([("action", "parse"), ("oldid", str(int(revision))), ("prop", "text"), ("format", "json"), ("formatversion", "2")])


def checkout():
    """The engine's own checkout, whose git configuration names the owner's contact."""
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))


def _git(key, cwd):
    """The value git gives for `key` in `cwd`: a fixed argument list, no shell, a short timeout. `None` when git fails or is slow."""
    try:
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}      # the checkout's own configuration, not one a variable points at
        done = subprocess.run(["git", "config", "--get", key], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True, timeout=GIT_TIMEOUT_S, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None


def _usable(raw, low, high):
    if not isinstance(raw, (bytes, str)):
        return None
    try:
        text = raw.decode("ascii") if isinstance(raw, bytes) else raw
    except UnicodeDecodeError:
        return None
    if text.endswith("\n"):
        text = text[:-1]
    if any(not (32 <= ord(c) < 127) for c in text) or text != text.strip(" ") or "  " in text or any(c in text for c in "<>()"):
        return None
    return text if low <= len(text) <= high else None


def read_contact(runner=None, cwd=None):
    """The owner's `Contact`, from the git `user.name` (8 to 100 characters) and `user.email` (8 to 200, `local@domain` with a dot in the domain), each
    printable ASCII with no space at an end or doubled and no `<`, `>`, `(` or `)`. `runner(key, cwd)` gives git's output (tests give a fake). Raises
    `webclient.Refused(NO_CONTACT)`, which holds neither value."""
    run = runner or _git
    where = cwd or checkout()
    name = _usable(run("user.name", where), 8, 100)
    email = _usable(run("user.email", where), 8, 200)
    if name is None or email is None or not _EMAIL.fullmatch(email):
        raise webclient.Refused(NO_CONTACT)
    return Contact(name, email, f"{name} <{email}>")


def user_agent(contact):
    return f"knowledge-base/{__version__} (personal research library; {contact.text})"


def policy(base, contact):
    """The caller's policy, copied, for the API: the contact in the User-Agent and as the secret values of `liquipedia.net`, gzip taken, no redirect
    followed, JSON only. The caller's check of each hop (the held hosts, the lists, the stop file) stays."""
    own = copy.copy(base) if base is not None else webclient.Policy()
    own.user_agent = user_agent(contact)
    own.secret_values, own.secret_hosts = (contact.name, contact.email, contact.text), (HOST,)
    own.accept_gzip, own.follow_redirects, own.types, own.accept = True, False, TYPES, "application/json"
    own.headers, own.credential_headers, own.credential_host = None, None, None      # the caller's extra headers and credentials are not sent here
    own.gap, own.jitter, own.site_gaps = 0.0, 0.0, {}         # the pacing file spaces the requests, under its lock; the client adds no wait, so a turn is bounded
    webclient._secret_hosts(own)          # refused now if a rule is broken, as when a policy is made
    return own


_floor = {}                    # a pacing file's path: this process's own last times, a floor under what the file says
_busy = {}                     # a pacing file's path: when (`time.monotonic`) its lock was last held too long


def _reset_pacing():
    """For tests: forget this process's last times and busy locks."""
    _floor.clear()
    _busy.clear()


class Pacing:
    """The terms' pacing, kept across processes in `capture/liquipedia.json` of the index root. `turn(kind)` holds an exclusive lock on the file
    from the read of the last times, through the wait and the request, until the time the request ended is written. The lock is waited for at most
    `LOCK_WAIT_S`. The clock and the sleeper are injectable."""

    def __init__(self, index_root, clock=time.time, sleep=time.sleep, lock_wait=LOCK_WAIT_S, gap=GAP_S):
        self.path = os.path.join(index_root, PACING_FILE)
        self.lock_path = os.path.join(index_root, LOCK_FILE)
        self._clock, self._sleep, self._lock_wait = clock, sleep, lock_wait
        self._gap = min(max(GAP_S, float(gap)), MAX_WAIT_S)       # a caller's larger gap is kept, up to the longest wait

    def _lock(self, fd):
        """Take the lock, waiting at most `lock_wait`; within `BUSY_HOLD_S` of a lock held too long, try it once and do not wait, so that the rows
        after it are put off at once."""
        since = _busy.get(self.path)
        hold = since is not None and time.monotonic() - since < BUSY_HOLD_S
        deadline = time.monotonic() + (0.0 if hold else self._lock_wait)
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                _busy.pop(self.path, None)
                return
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    if not hold:
                        _busy[self.path] = time.monotonic()
                    raise webclient.Refused(PACING_BUSY) from None
                time.sleep(LOCK_POLL_S)

    def _read(self, fd, now):
        os.lseek(fd, 0, os.SEEK_SET)
        raw = b""
        while True:
            chunk = os.read(fd, 4096)
            if not chunk:
                break
            raw += chunk
            if len(raw) > 4096:
                raise webclient.Refused(PACING_BAD)
        if not raw:
            return now, now              # a file just made, emptied or deleted is read as a request and a parse that ended just now: no clean slate
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise webclient.Refused(PACING_BAD) from None
        if not isinstance(data, dict) or set(data) - {"last", "last_parse"}:
            raise webclient.Refused(PACING_BAD)
        out = []
        for key in ("last", "last_parse"):
            value = data.get(key, now)            # a missing time is no clean slate: it reads as a request just now
            try:
                usable = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value) and 0 <= value <= now + FUTURE_S
            except OverflowError:                    # an integer too large for a float
                usable = False
            if not usable:
                raise webclient.Refused(PACING_BAD)
            out.append(float(value))
        return tuple(out)

    def _open_locked(self, folder):
        """`(fd, reopened)`: the lock file, opened in `folder` (a descriptor), checked to be a regular file and locked; opened again when the
        file now at its name is not the one locked (it was replaced or deleted while this turn waited), at most `REOPENS` times, and then
        `reopened` is the number of times. `PACING_BAD` otherwise."""
        name = os.path.basename(self.lock_path)
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        for opened in range(REOPENS):
            try:
                fd = os.open(name, flags, 0o600, dir_fd=folder)
            except OSError:
                raise webclient.Refused(PACING_BAD) from None
            try:
                held = os.fstat(fd)
                if not stat.S_ISREG(held.st_mode):                  # a FIFO or a device in the file's place
                    raise webclient.Refused(PACING_BAD)
                self._lock(fd)
                try:
                    named = os.stat(name, dir_fd=folder, follow_symlinks=False)
                except FileNotFoundError:
                    named = None
                if named is not None and (named.st_dev, named.st_ino) == (held.st_dev, held.st_ino):
                    return fd, opened
            except OSError:
                os.close(fd)
                raise webclient.Refused(PACING_BAD) from None
            except BaseException:
                os.close(fd)
                raise
            os.close(fd)                                            # the lock of a file no longer at the name spaces nothing: open again
        raise webclient.Refused(PACING_BAD)

    def _open_data(self, folder):
        """The times file at its name now, opened in `folder` and checked to be a regular file (raises `OSError` otherwise)."""
        flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        fd = os.open(os.path.basename(self.path), flags, 0o600, dir_fd=folder)
        try:
            if not stat.S_ISREG(os.fstat(fd).st_mode):
                raise OSError("the pacing file is not a regular file")
        except BaseException:
            os.close(fd)
            raise
        return fd

    @contextlib.contextmanager
    def turn(self, kind):
        """Wait for a turn of `kind` (`query` or `parse`), run the request, and keep the time it ended. The lock is on `LOCK_FILE`; the times are
        read from the file at `PACING_FILE`'s name once the lock is held, and the end time is written to the file at that name when the request
        has ended, so a times file deleted or put in place while a turn holds the lock still gets that turn's end. A file that cannot be made or
        read is `PACING_BAD` and the request is not made; one that cannot be written after it is `PACING_BAD` too, marked as sent, and the
        answer is not taken."""
        if kind not in ("query", "parse"):
            raise ValueError(kind)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            folder = os.open(os.path.dirname(self.path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0))   # not a link to a folder elsewhere
        except OSError:
            raise webclient.Refused(PACING_BAD) from None
        try:
            lock, reopened = self._open_locked(folder)
            try:
                try:
                    data = self._open_data(folder)
                    try:
                        last, last_parse = self._read(data, self._clock())
                    finally:
                        os.close(data)
                    if reopened:                                    # a lock file put at the name while this turn waited: the record is not believed,
                        last = last_parse = max(self._clock(), last, last_parse)    # and it reads as a request and a parse just now
                    floor = _floor.get(self.path, (0.0, 0.0))
                    last, last_parse = max(last, floor[0]), max(last_parse, floor[1])     # a file another process rewrote is no clean slate for this one
                    ready = max(last + self._gap, last_parse + PARSE_GAP_S if kind == "parse" else 0.0)
                    wait = min(MAX_WAIT_S, ready - self._clock())
                    if wait > 0:
                        self._sleep(wait)
                except OSError:
                    raise webclient.Refused(PACING_BAD) from None
                try:
                    yield
                finally:
                    ended = self._clock()                           # whatever the request did, the time it ended is kept
                    record = {"last": ended, "last_parse": ended if kind == "parse" else last_parse}
                    _floor[self.path] = (record["last"], record["last_parse"])     # kept in this process even when the file cannot be written
                    body = json.dumps(record).encode("ascii").ljust(RECORD_BYTES)    # padded: a write over an older record of ours leaves no tail of it
                    try:
                        if len(body) != RECORD_BYTES:
                            raise OSError("the record is too long")
                        data = self._open_data(folder)
                        try:
                            if os.write(data, body) != len(body):       # written over the last record first, and cut after: a failed write never
                                raise OSError("short write")            # leaves an empty file, and a stop before the cut leaves a whole record
                            os.ftruncate(data, RECORD_BYTES)
                        finally:
                            os.close(data)
                    except OSError:
                        raise _after_request(PACING_BAD) from None
            finally:
                os.close(lock)          # the lock goes with the descriptor
        finally:
            os.close(folder)


def _tables(text):
    """Two tables for `str.translate` over `text`, from each distinct character judged once: `plain` reads it as `textutil.clean` leaves it (the
    hidden characters dropped) with `_` as a space, and `compat` also folds each character whose compatibility form holds an ASCII character
    (fullwidth letters), the only ones that can spell part of the contact, which is ASCII; a form with none (U+FDFA's eighteen letters) is not
    made, so no answer is made many times longer. White space is left to the split that follows."""
    plain, compat = {ord("_"): " "}, {ord("_"): " "}
    for c in set(text):
        if c.isspace() or c == "_":
            continue
        if textutil._hidden(c):
            plain[ord(c)] = compat[ord(c)] = None
        elif not c.isascii():
            folded = unicodedata.normalize("NFKC", c)
            if folded != c and any(x.isascii() and not x.isspace() for x in folded):
                compat[ord(c)] = "".join(x for x in folded if x.isspace() or not textutil._hidden(x)).replace("_", " ")   # a fullwidth `_` too
    return plain, compat


def _forms(text):
    """The forms an escape, or the library's own cleaning, could spell a text in, made one at a time. From the text as given, with character
    references resolved and with percent escapes decoded, each with its tags removed and with its tags read as a space (as a converter reads
    `<br>` or a table cell); then each of those with `_` as a space, as `textutil.clean` leaves it (a soft hyphen, a zero-width or a control
    character dropped) and with the compatibility forms that hold ASCII folded (fullwidth letters); any run of white space read as one space,
    and case-folded. The check of what a converter makes of a page is the convert stage's (`convert.SENT_VALUE`): no list of tags here is
    complete."""
    underscore = {ord("_"): " "}
    for f in _raw_forms(text):
        yield " ".join(f.translate(underscore).split()).casefold()
        plain, compat = _tables(f)
        yield " ".join(f.translate(plain).split()).casefold()
        if compat != plain:
            yield " ".join(f.translate(compat).split()).casefold()


def _strings(data):
    """Every string of a parsed JSON value, keys included."""
    stack = [data]
    while stack:
        item = stack.pop()
        if isinstance(item, str):
            yield item
        elif isinstance(item, dict):
            for key, value in item.items():
                yield key
                stack.append(value)
        elif isinstance(item, list):
            stack.extend(item)


def _raw_forms(text):
    unescaped = html.unescape(text)
    decoded = unquote(unescaped, errors="replace")
    raw = {text, unescaped, decoded}
    raw |= {_TAG.sub(r, f) for f in list(raw) for r in ("", " ")}
    raw |= {html.unescape(_TAG.sub(r, text)) for r in ("", " ")}
    return raw


def _repeats(data, contact):
    """Whether any string of the answer (the canonical title included), in any of its forms, holds a value of the contact: as a spelling in
    its cleaned and folded forms (`_forms`), or as words in order as the index's own tokenizer reads them (`convert.holds_words`) in its raw,
    cleaned and folded forms. Each distinct form of a string is made once and checked once (forms that differ only in case or white space,
    which the tokenizer reads alike, are one); the strings are taken one at a time."""
    from .. import convert
    values = (contact.name, contact.email, contact.text)
    secrets = [_SPACES.sub(" ", s).casefold() for s in values]
    for text in _strings(data):
        cleaned = set(_forms(text))
        if any(s in form for form in cleaned for s in secrets):
            return True
        words = cleaned | {" ".join(form.split()).casefold() for form in _raw_forms(text)}   # the tokenizer reads case and white space alike
        if convert.holds_words(words, values):
            return True
    return False


def _too_many_strings(data):
    """Whether the answer holds more strings, keys included, than the two API answers need (`MAX_STRINGS`), counted without making any."""
    return sum(1 for _ in itertools.islice(_strings(data), MAX_STRINGS + 1)) > MAX_STRINGS


def _after_request(reason):
    """A refusal of `reason` that says a request was already sent (`sent`), so the crawl counts the try and keeps the day's units."""
    refused = webclient.Refused(reason)
    refused.sent = True
    return refused


def _no_repeat(pairs):
    made = {}
    for key, value in pairs:
        if key in made:
            raise ValueError("a key is repeated")        # a value shadowed by a later one would be filed in api.json unchecked
        made[key] = value
    return made


def _no_constant(name):
    raise ValueError(name)


def _encodes(text):
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def _count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 1


def _ask(address, kind, *, policy, contact, pacing, get=None, max_bytes=MAX_BYTES, timeout=None, total_timeout=None):
    """One request of the API, paced, with its answer checked: `Answer(data, body, result)`. Every refusal is `webclient.Refused` with a fixed reason."""
    global _stopped
    if _stopped:
        raise webclient.Refused(STOPPED)
    fetch = get or webclient.get
    kw = {"max_bytes": min(max_bytes or MAX_BYTES, MAX_BYTES),               # a turn holds the pacing lock, so its request is bounded
          "timeout": min(timeout or REQUEST_TIMEOUT_S, REQUEST_TIMEOUT_S), "total_timeout": min(total_timeout or REQUEST_TOTAL_S, REQUEST_TOTAL_S)}
    failure = None
    with pacing.turn(kind):
        try:
            result = fetch(address, policy=policy, **kw)
        except webclient.Refused as e:
            said = str(e)
            if said == webclient.ECHOED:
                failure = ECHOED
            elif said.startswith("refused: ") or said in _PASSED_ON:
                raise                       # the caller's own check of the address (a held host, a list, the stop file): no text of a server
            else:
                failure = UNREAD            # a refusal of the answer (its type, its first bytes, a redirect) can hold what the server sent
        except webclient.FetchError:
            failure = UNREAD                # too large, not valid gzip, cut short, timed out: never retried in another form
    if failure is not None:
        raise webclient.Refused(failure)
    status = result[0]
    if status in SITE_STATUSES:
        _stopped = True
        raise webclient.Refused(SITE_REFUSED)
    if status != 200:
        raise webclient.Refused(API_REFUSED)
    try:
        data = json.loads(result[2].decode("utf-8"), object_pairs_hook=_no_repeat, parse_constant=_no_constant)   # what is checked is all of what is filed
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise webclient.Refused(BAD_ANSWER) from None
    if _too_many_strings(data):
        raise webclient.Refused(BAD_ANSWER)         # an answer made to be costly to check: refused before any form of it is made
    if any(not _encodes(s) for s in _strings(data)):
        raise webclient.Refused(BAD_ANSWER)         # a lone surrogate: no address and no file can hold it
    headers = result[1] if isinstance(result[1], dict) else {}
    if _repeats(data, contact) or _repeats(dict(headers), contact):
        raise webclient.Refused(ECHOED)
    if not isinstance(data, dict):
        raise webclient.Refused(BAD_ANSWER)
    error = data.get("error")
    if error is not None:
        code = error.get("code") if isinstance(error, dict) else None
        raise webclient.Refused(NO_PAGE if code == "missingtitle" else API_REFUSED)
    return Answer(data, result[2], result)


def query(wiki, title, **kw):
    """`(Page(title, page_id, revision), Answer)` for a title: its canonical title, page id and latest revision."""
    answer = _ask(query_address(wiki, title), "query", **kw)
    pages = (answer.data.get("query") or {}).get("pages") if isinstance(answer.data.get("query"), dict) else None
    if not isinstance(pages, list) or len(pages) != 1 or not isinstance(pages[0], dict):
        raise webclient.Refused(BAD_ANSWER)
    page = pages[0]
    if page.get("missing") or page.get("invalid"):
        raise webclient.Refused(NO_PAGE)
    revisions = page.get("revisions")
    name, page_id = page.get("title"), page.get("pageid")
    if not isinstance(name, str) or not name or not _count(page_id) or not isinstance(revisions, list) or len(revisions) != 1 or not isinstance(revisions[0], dict):
        raise webclient.Refused(BAD_ANSWER)
    revision = revisions[0].get("revid")
    if not _count(revision):
        raise webclient.Refused(BAD_ANSWER)
    return Page(name, page_id, revision), answer


def parse(wiki, revision, **kw):
    """`(title, page_id, text, Answer)` of one revision: its plain title, page id and article HTML."""
    if not _count(revision):
        raise webclient.Refused(BAD_ANSWER)
    answer = _ask(parse_address(wiki, revision), "parse", **kw)
    parsed = answer.data.get("parse")
    if not isinstance(parsed, dict):
        raise webclient.Refused(BAD_ANSWER)
    name, page_id, text = parsed.get("title"), parsed.get("pageid"), parsed.get("text")
    if not isinstance(name, str) or not name or not _count(page_id) or not isinstance(text, str):
        raise webclient.Refused(BAD_ANSWER)
    return name, page_id, text, answer


# ---- the capture and the fetcher (Increment D) ----

_policy_for = policy            # the capture's own argument is named `policy`, as every fetcher's is

TOOL = f"liquipedia-api {__version__}"
LICENCE, ATTRIBUTION = "CC-BY-SA 3.0", "Liquipedia"
NO_POLICY = "the Liquipedia fetcher is asked only under a policy of the shared client"
CRAWL_NOTE = ("its pages are taken only through Liquipedia's API (liquipedia.net), with your git user name and email from the engine's checkout in the "
              "User-Agent of every request, at most one request per 2 seconds and one page per 30 seconds; none are taken while either is unset. An address an "
              "agent asks for goes there with them, and may carry words the agent chose.")


def page_html(title, text):
    """The book's primary file: the article HTML of the parse, byte for byte, between a fixed opening and closing."""
    return (f'<!DOCTYPE html>\n<html>\n<head>\n<meta charset="utf-8">\n<title>{html.escape(title)}</title>\n</head>\n<body>\n').encode("utf-8") \
        + text.encode("utf-8") + b"\n</body>\n</html>\n"


def _forms_of(address):
    """The spellings of an address that may name a held book: its canonical form, and the form the owner's `capture-url` keeps."""
    from .. import identity
    out = []
    for make in (webaddr.canon_address, identity.normalize_address):
        try:
            value = make(address)
        except (KbError, ValueError):
            continue
        if value not in out:
            out.append(value)
    return out


def _held(store, ident, addresses):
    from .. import capture_url
    for value in addresses:
        book = capture_url._live(store, ident, "url", value)
        if book:
            return book
    return None


def _done(store, book):
    from .. import stages
    version = store.read_book(book)["current_version"]
    return bool(version) and stages.read(store, book, version)["stages"]["fetched"]["status"] in ("done", "skipped")


def _alias(store, ident, book, addresses, canonical, retrieved):
    """A held page asked for by another address: the address joins the book as an alias, with a sighting, and nothing is fetched."""
    keys = store.read_book(book)["identity_keys"]
    aliases = [a for a in addresses if a != keys.get("url") and a not in keys.get("url_alias", [])]
    store.append_event(book, "sighting", address_asked=addresses[0], address_final=canonical, retrieved=retrieved)
    if aliases:
        store.merge_identity_keys(book, add_keys={"url_alias": aliases})
        for value in aliases:
            ident.reassign("url", value, book)


def capture(store, ident, address, claim_, *, policy=None, auto_filed=False, max_bytes=None, timeout=None, total_timeout=None, fetcher=None, types=None,
            contact=None, pacing=None, runner=None, get=None, **_unused):
    """File one Liquipedia page through the API. Returns `{"status", "book_id", "version_id"}`: `held` when the library holds it already (no request), or
    holds its canonical address (the asked address becomes an alias, and no parse is asked: `duplicate`); `filed` otherwise, as a new book or into a book
    whose earlier fetch of the asked or the canonical address failed. A capture with `auto_filed` (the crawl's) writes nothing into a book not marked so.
    Every refusal is a `webclient.Refused` with a fixed reason, and records nothing."""
    import hashlib
    from .. import capture_url, ids, stages, textutil
    from ..store import now as clock_now
    if policy is None:
        raise webclient.Refused(NO_POLICY)
    claimed = claim_ if isinstance(claim_, Claim) else claim(address)
    if claimed is None:
        raise webclient.Refused(BAD_ANSWER)
    asked_forms = _forms_of(address)
    asked = asked_forms[0]
    store._guard()
    book = _held(store, ident, asked_forms)
    version = None
    if book and auto_filed and store.read_book(book).get("auto_filed") is not True:
        return capture_url._result("held", book, store.read_book(book)["current_version"])
    if book:
        if _done(store, book):
            return capture_url._result("held", book, store.read_book(book)["current_version"])
        version = capture_url._current_version(store, book)
        kept = (store.read_version(book, version).get("source") or {}).get("title")    # the title a first try kept in the source (Increment B of the plan below)
        resumed = capture_url._resume(store, ident, book, version, page_title=kept if isinstance(kept, str) else None)
        if resumed:
            return resumed
    who = contact or read_contact(runner)
    own = _policy_for(policy, who)
    pace = pacing or Pacing(os.path.dirname(ident.path), gap=getattr(policy, "gap", GAP_S) or GAP_S)   # the caller's gap, which `apply_limits` raised to the fetcher's, is the pacing file's
    kw = dict(policy=own, contact=who, pacing=pace, get=get, max_bytes=max_bytes or MAX_BYTES, timeout=timeout, total_timeout=total_timeout)
    page, query_answer = query(claimed.wiki, claimed.title, **kw)
    from ..store import TITLE_CHARS
    if _repeats({"title": textutil.title(page.title, TITLE_CHARS)}, who):
        raise webclient.Refused(ECHOED)          # the title as the store will keep it, its hidden characters dropped: checked before anything is filed
    canonical = page_address(claimed.wiki, page.title)
    other = _held(store, ident, _forms_of(canonical))
    if other and other != book:
        if auto_filed and store.read_book(other).get("auto_filed") is not True:
            return capture_url._result("held", other, store.read_book(other)["current_version"])
        if _done(store, other):
            _alias(store, ident, other, asked_forms, canonical, clock_now())
            if book:
                stages.mark(store, book, version, "fetched", "skipped", reason=f"duplicate of book {other}", tool=TOOL)
                store.set_state(book, "duplicate")
            return capture_url._result("duplicate", other, store.read_book(other)["current_version"])
        if not book:
            book = other                       # an earlier fetch of the canonical address failed: it is filed into
            version = capture_url._current_version(store, book)
            resumed = capture_url._resume(store, ident, book, version, page_title=page.title)     # a payload filed before a stop is adopted, with the title just queried, and no parse is asked
            if resumed:
                extra = [a for a in asked_forms if a != canonical]
                if resumed.get("status") == "held" and extra:              # the asked address joins the adopted book, as it joins a held one
                    store.merge_identity_keys(book, add_keys={"url_alias": extra})
                    for value in extra:
                        ident.reassign("url", value, book)
                return resumed
    try:
        title, page_id, text, answer = parse(claimed.wiki, page.revision, **kw)
    except webclient.Refused as refused:
        if str(refused) in PUT_OFF:
            refused.sent = True                       # the query went out before this put-off: the crawl counts the try and keeps the units
        raise
    body = answer.body
    digest = hashlib.sha256(body).hexdigest()
    retrieved = clock_now()
    source = {"address_asked": asked, "address_final": canonical, "api_address": parse_address(claimed.wiki, page.revision),
              "api_query_address": query_address(claimed.wiki, claimed.title), "wiki": claimed.wiki, "page_id": page_id, "revision": page.revision,
              "retrieved": retrieved, "headers": {k: textutil.clean(answer.result[1][k], 300) for k in capture_url.KEPT_HEADERS if k in answer.result[1]},
              "decoded_bytes": len(body), "title": textutil.title(page.title, TITLE_CHARS),     # kept for a resume after a stop (the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment B)
              "sha256": digest, "bytes": len(body), "licence": LICENCE, "attribution": ATTRIBUTION}
    if fetcher:
        source["fetcher"] = fetcher
    label = f"r{page.revision}"
    if book:
        store.set_version_source(book, version, source)
        store.set_version_label(book, version, label)
    else:
        book = ids.new_book_id()
        aliases = [a for a in asked_forms if a != canonical]
        for value in [canonical] + aliases:
            ident.reassign("url", value, book)          # recorded first, so a stop after the book is made still finds it
        keys = {"url": canonical, **({"url_alias": aliases} if aliases else {})}
        store.create_book(title="", kind="web page", identity_keys=keys, book_id=book, auto_filed=auto_filed)
        version = store.add_version(book, label=label, source=source)
    store.file_payload(book, version, "original", {"page.html": page_html(title, text), "api.json": body}, primary="page.html", tool=TOOL)
    if not (store.read_book(book).get("title") or "").strip():
        store.set_metadata(book, title=page.title)
    capture_url._register_from_source(store, ident, book, version)
    extra = [a for a in asked_forms[1:] if a != canonical]
    if extra:
        store.merge_identity_keys(book, add_keys={"url_alias": extra})
        for value in extra:
            ident.reassign("url", value, book)
    store.append_event(book, "filed", address_asked=asked, address_final=canonical, sha256=digest, retrieved=retrieved)
    stages.mark(store, book, version, "fetched", "done", tool=TOOL)
    return capture_url._result("filed", book, version)


def _prepare(limits, _row, pdf_only):
    from . import PASS, Rejected
    if pdf_only:
        return PASS                  # a row that must arrive as a PDF: this fetcher gives none, so its host is refused as held
    try:
        read_contact()
    except webclient.Refused:
        return Rejected(NO_CONTACT)
    return {"max_bytes": MAX_BYTES, "timeout": limits.timeout, "total_timeout": limits.total_timeout}


def _secrets():
    """The values the crawl names to its log as secrets before the fetcher's first request: none when there is no usable contact."""
    try:
        who = read_contact()
    except webclient.Refused:
        return ()
    return (who.name, who.email, who.text)


def _call(store, ident, address, claim_, fn=None, **kwargs):
    return (fn or capture)(store, ident, address, claim_, **kwargs)       # looked up now (a test patches it)


def _held_key(claim_):
    return ("url", page_address(claim_.wiki, claim_.title))


def _reasons():
    from . import Reason
    agent = {NO_PAGE: "no such work at the source", BAD_ANSWER: "the file could not be used", ECHOED: "the file could not be used",
             SITE_REFUSED: "the site refused", STOPPED: "the site refused"}
    # a busy lock or an unusable pacing file is no fault of the row: the crawl puts it off for a later try (`stopped`), gives back its try and
    # charges no breaker
    return tuple(Reason(text, "stopped" if text in PUT_OFF else "rejected", text, agent.get(text, "the fetch failed")) for text in ALL_REASONS + (NO_POLICY,))


def _fetcher():
    from . import Fetcher, Limits
    return Fetcher(name="liquipedia-api", claim=claim, call=_call, exclusive_hosts=(HOST,), contacts=(HOST,), limits=Limits(max_bytes=MAX_BYTES, gap=GAP_S),
                   types=TYPES, kinds=("web page",), needs="the git user.name and user.email of the engine's checkout", held_key=_held_key, prepare=_prepare,
                   reasons=_reasons(), named_only=True, crawl_note=CRAWL_NOTE, log_secrets=_secrets)


FETCHER = _fetcher()
