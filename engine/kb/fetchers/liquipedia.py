"""The fetcher `liquipedia-api`: Liquipedia's wikis, taken only through the MediaWiki API that their terms require (the plan
`2026-12-25-take-liquipedia-pages-through-a-site-fetcher`; the terms at `https://liquipedia.net/api-terms-of-use`, retrieved 2026-12-24, sha256
`43c9cb23b3bded951af1f5610333ba8ee138217cb71c31d7075de7f830a1d8b4`).

This module holds the pieces its capture uses (Increment C):

- **What it claims** (`claim`): `https://liquipedia.net/<wiki>/<title>`, a canonical address with a wiki of `[a-z0-9]+` other than `api`, a title that
  decodes to UTF-8 and holds no character MediaWiki refuses in a title, and no query or fragment. The claim is the wiki and the title.
- **The title-to-address rule** (`page_address`): a canonical title becomes its page address as MediaWiki writes it.
- **The contact** (`read_contact`): the git `user.name` and `user.email` of the engine's checkout, chosen by the owner on 2026-12-25. It is a secret:
  no text of this module holds either value, and a refusal names neither.
- **The policy** (`policy`): the caller's, copied, with the contact in the User-Agent and as the client's secret values for `liquipedia.net` only, gzip
  taken, no redirect followed and JSON only.
- **The pacing** (`Pacing`): the last times a request and a parse ended, kept across processes in `capture/liquipedia.json` in the index root under
  an exclusive lock held from the read of those times through the wait and the whole request, the client's own wait included, until the time it ended
  is written. A request starts 2 seconds or more after the last one ended, and a parse 30 seconds or more after the last parse ended (the terms: one
  request per 2 seconds, one parse per 30), so the sends are spaced at least that. The lock is waited for at most `LOCK_WAIT_S` seconds, which is more
  than a holder's longest turn.
- **The two requests** (`query`, `parse`) and the checks of their answers, among them the contact looked for in every string of the answer in the forms
  an escape could spell it.

Every refusal is a `webclient.Refused` with a fixed reason of `ALL_REASONS`, or the caller's own check of the address passed on, so a caller records
nothing for it and no text a server chose reaches it. After the site refuses (HTTP 403, 406 or 429)
nothing more is asked of it in this process."""
import contextlib
import copy
import fcntl
import html
import json
import math
import os
import re
import stat
import subprocess
import time
from collections import namedtuple
from urllib.parse import quote, unquote, unquote_to_bytes, urlencode, urlsplit

from .. import KbError, __version__, webaddr, webclient

HOST = "liquipedia.net"
MAX_BYTES = 5_000_000          # an answer of the API: a page's article HTML is far smaller
GAP_S = 2.0                    # the terms: at most one request per 2 seconds
PARSE_GAP_S = 30.0             # and at most one `action=parse` per 30 seconds
MAX_WAIT_S = 30.0              # no wait is longer
FUTURE_S = 30.0                # a kept time further ahead than this is refused
GIT_TIMEOUT_S = 5.0
REQUEST_TIMEOUT_S = 10.0       # a request's limits, so that a turn is bounded: one network operation
REQUEST_TOTAL_S = 30.0         # and the connection and the body (the address is resolved within the same)
LOCK_WAIT_S = 150.0            # more than a holder's longest turn: its wait, the client's own wait, the resolve and the request
LOCK_POLL_S = 0.1
PACING_FILE = os.path.join("capture", "liquipedia.json")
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
    if not title:
        return None
    return Claim(wiki, title)


def page_address(wiki, title):
    """The canonical page address of a canonical title, as MediaWiki writes it: spaces as underscores, and every character but letters, digits and
    `TITLE_SAFE` percent-encoded from UTF-8."""
    if not isinstance(wiki, str) or not _WIKI.fullmatch(wiki) or wiki == "api" or not isinstance(title, str) or not title:
        raise webclient.Refused(BAD_ANSWER)
    try:
        return webaddr.canon_address(f"https://{HOST}/{wiki}/" + quote(title.replace(" ", "_"), safe=TITLE_SAFE))
    except (KbError, ValueError):            # a title the server gave that makes no address (a lone surrogate is a UnicodeEncodeError, a ValueError)
        raise webclient.Refused(BAD_ANSWER) from None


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


class Pacing:
    """The terms' pacing, kept across processes in `capture/liquipedia.json` of the index root. `turn(kind)` holds an exclusive lock on the file
    from the read of the last times, through the wait and the request, until the time the request ended is written. The lock is waited for at most
    `LOCK_WAIT_S`. The clock and the sleeper are injectable."""

    def __init__(self, index_root, clock=time.time, sleep=time.sleep, lock_wait=LOCK_WAIT_S):
        self.path = os.path.join(index_root, PACING_FILE)
        self._clock, self._sleep, self._lock_wait = clock, sleep, lock_wait

    def _lock(self, fd):
        deadline = time.monotonic() + self._lock_wait
        while True:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                return
            except BlockingIOError:
                if time.monotonic() >= deadline:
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
            return 0.0, 0.0
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            raise webclient.Refused(PACING_BAD) from None
        if not isinstance(data, dict) or set(data) - {"last", "last_parse"}:
            raise webclient.Refused(PACING_BAD)
        out = []
        for key in ("last", "last_parse"):
            value = data.get(key, 0.0)
            try:
                usable = not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value) and 0 <= value <= now + FUTURE_S
            except OverflowError:                    # an integer too large for a float
                usable = False
            if not usable:
                raise webclient.Refused(PACING_BAD)
            out.append(float(value))
        return tuple(out)

    @contextlib.contextmanager
    def turn(self, kind):
        """Wait for a turn of `kind` (`query` or `parse`), run the request, and keep the time it ended. A file that cannot be made or read is
        `PACING_BAD` and the request is not made; one that cannot be written after it is `PACING_BAD` too, and the answer is not taken."""
        if kind not in ("query", "parse"):
            raise ValueError(kind)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            fd = os.open(self.path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0), 0o600)
        except OSError:
            raise webclient.Refused(PACING_BAD) from None
        try:
            try:
                if not stat.S_ISREG(os.fstat(fd).st_mode):          # a FIFO or a device in the file's place
                    raise webclient.Refused(PACING_BAD)
                self._lock(fd)
                last, last_parse = self._read(fd, self._clock())
                ready = max(last + GAP_S, last_parse + PARSE_GAP_S if kind == "parse" else 0.0)
                wait = min(MAX_WAIT_S, ready - self._clock())
                if wait > 0:
                    self._sleep(wait)
            except OSError:
                raise webclient.Refused(PACING_BAD) from None
            try:
                yield
            finally:
                ended = self._clock()                               # whatever the request did, the time it ended is kept
                record = {"last": ended, "last_parse": ended if kind == "parse" else last_parse}
                try:
                    os.lseek(fd, 0, os.SEEK_SET)
                    os.ftruncate(fd, 0)
                    os.write(fd, json.dumps(record).encode("ascii"))
                except OSError:
                    raise webclient.Refused(PACING_BAD) from None
        finally:
            os.close(fd)        # the lock goes with the descriptor


def _forms(text):
    """The forms an escape could spell a text in: as given, with character references resolved, with percent escapes decoded, and with tags
    removed, each case-folded."""
    unescaped = html.unescape(text)
    decoded = unquote(unescaped, errors="replace")
    forms = {text, unescaped, decoded, _TAG.sub("", unescaped), _TAG.sub("", decoded), html.unescape(_TAG.sub("", text))}
    forms |= {_SPACES.sub(" ", f) for f in forms}          # any white space, a no-break space or `_` between the words of the name
    return {f.casefold() for f in forms}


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


def _repeats(data, contact):
    secrets = [_SPACES.sub(" ", s).casefold() for s in (contact.name, contact.email, contact.text)]
    for text in _strings(data):
        for form in _forms(text):
            if any(s in form for s in secrets):
                return True
    return False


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
        data = json.loads(result[2].decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise webclient.Refused(BAD_ANSWER) from None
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
