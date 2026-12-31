"""Capture a web page: one plain GET, stored as it came, with a record of where it came from.

The fetch is bounded (a size cap, a per-read timeout and a deadline for the whole fetch), asks for the page unencoded,
sends no cookies or credentials, and follows at most a few redirects, only to http and https. Unless the owner allows it,
it refuses addresses on the local machine or a private network, including a redirect to one. Nothing downloaded is
parsed here: the page is stored whole and left for the conversion stage.

A page is looked up by identity before any download and by content hash after it. A page the library already holds is
not stored again: a different address with the same bytes, or a redirect to a held address, is a sighting on the
existing book. A capture that stopped half way is resumed by the next call for the same address."""
import copy
import hashlib
import http.client
import ipaddress
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from . import KbError, __version__, identity, ids, stages, textutil, webaddr
from . import store as store_module
from .store import now

USER_AGENT = f"knowledge-base/{__version__} (single GET; personal research library)"
TOOL = f"capture-url {__version__}"
KEPT_HEADERS = ("content-type", "content-encoding", "last-modified", "etag", "content-language", "cache-control", "date")
PAGE_TYPES = ("text/html", "application/xhtml+xml")
TEXT_TYPES = ("text/plain", "text/markdown", "text/x-markdown")   # taken only when the caller gives `text_max_bytes`
MARKDOWN_TYPES = ("text/markdown", "text/x-markdown")
MARKDOWN_SUFFIXES = (".md", ".markdown")                           # a `text/plain` response at such an address is Markdown
# the charsets a text may declare besides UTF-8 (which is always tried first); another declared charset is not read
TEXT_CHARSETS = {"utf-8": "utf-8", "utf8": "utf-8", "us-ascii": "utf-8", "ascii": "utf-8", "iso-8859-1": "latin-1", "latin1": "latin-1", "latin-1": "latin-1",
                 "windows-1252": "cp1252", "cp1252": "cp1252"}
NOT_TEXT = "the response is not readable text"
TEXT_AS_PAGE = "the response is text, not a web page"
# the bytes that do not belong in text: the C0 controls but tab, line feed, form feed and carriage return, and DEL. Counted on the raw bytes, which is the same in every charset above (all
# keep ASCII as it is), so a text in Windows-1252 full of curly quotes is not taken for binary. `scan_tool` carries the same rule (it cannot import the engine): a test holds the two equal
CONTROL_BYTES = bytes(b for b in range(32) if b not in (9, 10, 12, 13)) + b"\x7f"
MAX_CONTROL_SHARE = 0.01
MAX_BYTES = 20_000_000
TIMEOUT = 10.0
TOTAL_TIMEOUT = 30.0
MAX_REDIRECTS = 5


class FetchError(Exception):
    """A fetch that did not give a page. The message is the reason that is recorded. `category` is set by the shared client
    (`webclient.REFUSED`, `TRANSPORT` or `ANSWER`) and is None for an error raised elsewhere."""

    category = None


class PolicyError(FetchError):
    """An address refused by policy: on the local machine or a private network."""


class PrivateName(PolicyError):
    """A name that resolves to an address that is not public: an answer of the resolver, which a request by address treats as it treats a
    name that does not exist (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment C)."""


NO_SUCH_NAME = "the host name does not exist"          # the start of a lookup's failure when the resolver says the name is not there (EAI_NONAME, EAI_NODATA)
LOOKUP_TIMED_OUT = "the name lookup timed out"         # the whole text of a lookup that did not answer within its deadline (`webclient.get`)
_NO_SUCH_NAME_CODES = frozenset(getattr(socket, n) for n in ("EAI_NONAME", "EAI_NODATA") if hasattr(socket, n))


def _with_deadline(fn, seconds, on_timeout=None, name="kb-fetch", message="timed out"):
    """Run fn and give up after `seconds`, whatever it is waiting on (a connection, the headers, a name lookup).

    The work runs in a thread, which cannot be stopped from outside. When the time is up, `on_timeout` is called to cut
    what the thread is waiting on (the fetch closes its sockets), so the thread ends within moments instead of living on
    behind a server that trickles its answer. A name lookup that is stuck in the system resolver cannot be cut, and
    ends when the resolver gives up."""
    box = {}

    def run():
        try:
            box["value"] = fn()
        except BaseException as e:  # carried back to the caller
            box["error"] = e

    worker = threading.Thread(target=run, daemon=True, name=name)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        if on_timeout is not None:
            on_timeout()
            worker.join(2)
        raise FetchError(message)
    if "error" in box:
        raise box["error"]
    return box["value"]


# Address ranges that hide another address inside an IPv6 one, and ranges that are never a public host.
_V4_IN_V6 = ipaddress.ip_network("::/96")            # IPv4-compatible (deprecated)
_NAT64 = ipaddress.ip_network("64:ff9b::/96")        # NAT64: the last 32 bits are an IPv4 address
_NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")
_SIXTOFOUR = ipaddress.ip_network("2002::/16")       # 6to4: bits 16 to 48 are an IPv4 address
_TEREDO = ipaddress.ip_network("2001::/32")
_SITE_LOCAL = ipaddress.ip_network("fec0::/10")
_SIIT = ipaddress.ip_network("::ffff:0:0:0/96")       # IPv4-translated (SIIT): the last 32 bits are an IPv4 address
_PLATFORM = ipaddress.ip_network("168.63.129.16/32")  # a cloud platform's service address, which looks global


def is_public(ip):
    """Whether an address is an ordinary public one. An IPv6 address that carries an IPv4 one (mapped, translated, compatible, NAT64,
    6to4) is judged by the IPv4 address it carries; Teredo, site-local and NAT64-local ranges are never public, and nor is a cloud platform's
    service address, however it is written (the plan `2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval`, Increment F)."""
    if ip.version == 6:
        if ip.ipv4_mapped is not None:
            return is_public(ip.ipv4_mapped)
        if ip in _SIIT:
            return is_public(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
        if ip in _TEREDO or ip in _SITE_LOCAL or ip in _NAT64_LOCAL:
            return False
        if ip in _NAT64 or (ip in _V4_IN_V6 and int(ip) > 1):
            return is_public(ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF))
        if ip in _SIXTOFOUR:
            return is_public(ipaddress.IPv4Address((int(ip) >> 80) & 0xFFFFFFFF))
    if ip.version == 4 and ip in _PLATFORM:
        return False
    return ip.is_global and not ip.is_multicast


def resolve_checked(host, port, allow_private):
    """Resolve a host once and return its addresses, refusing the name if any of them is not public (unless allowed).
    The caller connects to one of these addresses, so what was checked is what is connected to."""
    if "%" in host:
        raise PolicyError(f"the host {host!r} is written with percent escapes")
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as e:
        if e.errno in _NO_SUCH_NAME_CODES:
            raise FetchError(f"{NO_SUCH_NAME}: {host}") from None       # the resolver's answer; whether it can be trusted is the caller's (an outage can give it too)
        raise FetchError(f"cannot resolve {host}: {getattr(e, 'strerror', None) or e}") from None
    except UnicodeError as e:
        raise FetchError(f"cannot resolve {host}: {e}") from None
    addresses = []
    for info in infos:
        ip = ipaddress.ip_address(str(info[4][0]).split("%")[0])
        if not allow_private and not is_public(ip):
            raise PrivateName(f"{host} is a private or local address ({ip})")
        if str(ip) not in addresses:
            addresses.append(str(ip))
    if not addresses:
        raise FetchError(f"cannot resolve {host}")
    return addresses


def check_host_allowed(host, port, allow_private):
    """Refuse a host that resolves to a private or local address, unless that is allowed (see `resolve_checked`)."""
    resolve_checked(host, port, allow_private)


def _connect_checked(host, port, timeout, allow_private, live):
    """Open a connection to a host by the address that was checked, never by looking the name up a second time."""
    last = None
    for address in resolve_checked(host, port, allow_private):
        try:
            sock = socket.create_connection((address, port), timeout)
        except OSError as e:
            last = e
            continue
        live.append(sock)
        return sock
    raise last or OSError(f"cannot connect to {host}")


def _guarded_handlers(allow_private, live):
    """http and https handlers whose connections go through `_connect_checked`, and keep their sockets in `live` so that
    the caller can cut them when the deadline passes."""
    class Conn(http.client.HTTPConnection):
        def connect(self):
            self.sock = _connect_checked(self.host, self.port, self.timeout, allow_private, live)

    class SConn(http.client.HTTPSConnection):
        def connect(self):
            raw = _connect_checked(self.host, self.port, self.timeout, allow_private, live)
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)  # the certificate is checked for the name
            live.append(self.sock)  # wrapping detaches the raw socket from its descriptor: only this one can be cut now

    class HTTP(urllib.request.HTTPHandler):
        def http_open(self, req):
            return self.do_open(Conn, req)

    class HTTPS(urllib.request.HTTPSHandler):
        def https_open(self, req):
            return self.do_open(SConn, req, context=self._context)

    return HTTP(), HTTPS()


def _ask_hop(hop_check, address):
    """The fixed reason `hop_check` gives for an address, or None; a check that fails is a refusal (`fetchers.hop_check`: a host another fetcher holds)."""
    if hop_check is None:
        return None
    try:
        return hop_check(address)
    except Exception:
        return "the address check failed"


def make_redirect_handler(allow_private, max_redirects, hop_check=None):
    class Handler(urllib.request.HTTPRedirectHandler):
        max_redirections = max_redirects

        def redirect_request(self, req, fp, code, msg, headers, newurl):
            """The next request of a redirect that may be followed. A refusal closes `fp`, the 3xx answer: urllib reads and
            closes it only after this returns, so a refusal raised from here would leave it, and its socket, open (the plan
            `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment A)."""
            try:
                return self._checked(req, fp, code, msg, headers, newurl)
            except BaseException:
                if fp is not None:
                    try:
                        fp.close()
                    except Exception:
                        pass                           # the refusal is what is reported, not a failure to close
                raise

        def _checked(self, req, fp, code, msg, headers, newurl):
            parts = urlsplit(newurl)
            scheme = parts.scheme.lower()
            if scheme not in ("http", "https") or not parts.hostname:
                raise FetchError(f"a redirect to a {scheme or 'relative'} address was refused")
            if parts.username is not None or parts.password is not None:
                raise FetchError("a redirect carrying a user name or password was refused")
            if "%" in parts.hostname:
                raise FetchError("a redirect to a host written with percent escapes was refused")
            why = _ask_hop(hop_check, newurl)            # before the host is resolved: a held host is never looked up
            if why:
                raise FetchError(f"a redirect was refused: {why}")
            check_host_allowed(parts.hostname, parts.port or identity.DEFAULT_PORT[scheme], allow_private)
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    return Handler()


def _opener(allow_private, max_redirects, live, hop_check=None):
    """An opener with only the http and https handlers (no file, ftp or data), no proxy from the environment, and
    connections that go to the address that was checked."""
    opener = urllib.request.OpenerDirector()
    http_handler, https_handler = _guarded_handlers(allow_private, live)
    for handler in (urllib.request.ProxyHandler({}), http_handler, https_handler,
                    urllib.request.HTTPDefaultErrorHandler(), make_redirect_handler(allow_private, max_redirects, hop_check),
                    urllib.request.HTTPErrorProcessor()):
        opener.add_handler(handler)
    return opener


class Page:
    def __init__(self, final, status, headers, body):
        self.final, self.status, self.headers, self.body = final, status, headers, body


def _timed_out(exc):
    return isinstance(exc, (socket.timeout, TimeoutError)) or (
        isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, (socket.timeout, TimeoutError)))


def _fetch(address, allow_private, max_bytes, timeout, total_timeout, max_redirects, types, what, accept, live, hop_check=None):
    request = urllib.request.Request(address, headers={
        "User-Agent": USER_AGENT,
        "Accept": accept,
        "Accept-Encoding": "identity",
    })
    deadline = time.monotonic() + total_timeout
    try:
        response = _opener(allow_private, max_redirects, live, hop_check).open(request, timeout=timeout)
    except urllib.error.HTTPError as e:
        e.close()
        if 300 <= e.code < 400:
            raise FetchError("too many redirects, or a redirect loop") from None
        raise FetchError(f"HTTP {e.code}") from None
    except FetchError:
        raise
    except Exception as e:  # a network failure of any kind is a failed fetch, not a crash
        if _timed_out(e):
            raise FetchError("timed out") from None
        if isinstance(e, urllib.error.URLError):
            raise FetchError(f"cannot connect: {e.reason}") from None
        if isinstance(e, (OSError, http.client.HTTPException, ValueError)):
            raise FetchError(f"network error: {e}") from None
        raise
    with response:
        if response.status != 200:
            raise FetchError(f"HTTP {response.status}")
        content_type = response.headers.get("Content-Type")
        if content_type and content_type.split(";")[0].strip().lower() not in types:
            raise FetchError(f"not a {what}: its content type is {content_type.split(';')[0].strip()}")
        for encoding in response.headers.get_all("Content-Encoding") or []:  # every such header, not only the first
            if encoding.strip().lower() != "identity":
                raise FetchError(f"the server sent the page encoded ({encoding.strip()}) although none was asked for")
        lengths = response.headers.get_all("Content-Length") or []
        if len(lengths) > 1 and len({v.strip() for v in lengths}) > 1:
            raise FetchError("the server sent conflicting Content-Length headers")
        declared = None
        if lengths:
            if not re.fullmatch(r"[0-9]{1,15}", lengths[0].strip()):  # ASCII digits only: str.isdigit accepts others
                raise FetchError("the server sent a Content-Length that is not a number")
            declared = int(lengths[0].strip())
        if declared is not None and declared > max_bytes:
            raise FetchError(f"the page is larger than {max_bytes} bytes (it says {declared})")
        chunks, total = [], 0
        while True:
            if time.monotonic() > deadline:
                raise FetchError("timed out reading the page")
            try:
                chunk = response.read1(65536)  # whatever has arrived, so the deadline is checked often
            except Exception as e:
                if _timed_out(e):
                    raise FetchError("timed out") from None
                raise FetchError(f"network error while reading: {e}") from None
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise FetchError(f"the page is larger than {max_bytes} bytes")
            chunks.append(chunk)
        if declared is not None and total != declared:
            # read1 does not raise when the connection closes early, so the length is checked here
            raise FetchError(f"the page ended early: {total} of {declared} bytes arrived")
        headers = {k: textutil.clean(response.headers[k], 300) for k in KEPT_HEADERS if response.headers.get(k) is not None}
        return Page(response.geturl(), response.status, headers, b"".join(chunks))


def fetch(address, allow_private=False, max_bytes=MAX_BYTES, timeout=TIMEOUT, total_timeout=TOTAL_TIMEOUT,
          max_redirects=MAX_REDIRECTS, types=PAGE_TYPES, what="web page",
          accept="text/html,application/xhtml+xml;q=0.9,*/*;q=0.1", hop_check=None):
    """One GET of an already-normalised address, with a deadline over the whole of it. Only a response whose content
    type is in `types` is taken (`what` names it in the refusal). `hop_check`, when given, is asked about each redirect
    (`fetchers.hop_check`). Returns a Page or raises FetchError."""
    live = []  # the sockets the fetch opens, so that they can be cut if the deadline passes

    def cut():
        for sock in list(live):
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()

    # the thread's limit sits a little after the fetch's own, so the fetch normally reports its own reason first
    return _with_deadline(lambda: _fetch(address, allow_private, max_bytes, timeout, total_timeout, max_redirects,
                                         types, what, accept, live, hop_check), total_timeout + 0.3, on_timeout=cut)


def policy_fetch(policy, address, max_bytes, timeout, total_timeout, types=None, accept=None):
    """One GET of a canonical address through the shared client (`webclient.get`) under a policy, as a Page. `types` and `accept`, when given, replace those of the policy for this request. A refusal by the
    policy is `webclient.Refused` (a FetchError); a status other than 200 is a FetchError. The client is imported here and not at the top, because `webclient` imports this module."""
    from . import webclient
    own = copy.copy(policy)
    if types is not None:
        own.types = tuple(types)
    if accept is not None:
        own.accept = accept
    result = webclient.get(address, policy=own, max_bytes=max_bytes, timeout=timeout, total_timeout=total_timeout)
    status, headers, body = result
    if status != 200:
        raise FetchError(f"HTTP {status}")
    kept = {k: textutil.clean(headers[k], 300) for k in KEPT_HEADERS if k in headers}
    return Page(result.final, status, kept, body)


def is_refusal(error):
    """Whether a FetchError is a refusal by the shared client's policy (which makes no book), not a failed fetch."""
    from . import webclient
    return isinstance(error, webclient.Refused)


def _live(store, ident, kind, value):
    """The book an index entry names, if that book exists. An entry for a book that was never made is stale."""
    book_id = ident.lookup(kind, value)
    if book_id:
        try:
            store.read_book(book_id)
        except KbError:
            return None
    return book_id


def _current_version(store, book_id):
    version = store.read_book(book_id)["current_version"]
    return version if version else store.add_version(book_id)


def _unfinished(store, book_id):
    version = store.read_book(book_id)["current_version"]
    if not version:
        return True
    return stages.read(store, book_id, version)["stages"]["fetched"]["status"] not in ("done", "skipped")


def _result(status, book_id, version_id, reason=None):
    out = {"status": status, "book_id": book_id, "version_id": version_id}
    if reason is not None:
        out["reason"] = reason
    return out


def _set_title(store, book_id, title):
    """Give a book a title when it has none: a paper the title from discovery, or a page its own title (Liquipedia, on a resume). `set_metadata` cleans it as every title is."""
    if title and textutil.title(title, store_module.TITLE_CHARS).strip() and not (store.read_book(book_id).get("title") or "").strip():
        store.set_metadata(book_id, title=title)


def _resume(store, ident, book_id, version_id, title=None, page_title=None):
    """If an earlier capture filed its payload before it stopped, check and adopt it. Returns a result to hand back,
    or None when there is nothing filed and the page has to be fetched (or stored) now. An adopted PDF (its primary
    file is `paper.pdf`) gets `title` as a first try gives it; an adopted PDF or text file in a book of the kind `web page` (the kind
    a failed fetch gives) gets the kind `paper` or `text`, and any other kind is left as it is.

    The finishing work (the kind, the title, the keys and the `filed` event) is done **before** `stages.reconcile` marks the stage
    done (the plan `2026-12-31-finish-a-resumed-capture-after-a-stop-and-find-a-paper-filed-from-an-arxiv-mirror-page`, Increment A):
    the payload is adopted first with `store.adopt_payload`, which checks it and is safe to repeat, so a stop at any point leaves a
    fetch that is not done, which the next capture resumes, or a book finished as far as this function goes. A repeat of the
    finishing work changes nothing. A payload that fails its check is left to `stages.reconcile`, which marks the stage failed; when
    the first adoption is refused for another reason and `reconcile`'s own succeeds, the finishing work follows it. A caller with work
    of its own after this (the Liquipedia fetcher's aliases) is not covered.

    `page_title`, when it is text, is the title of a page of any kind, set after a good adoption when the book has none: the
    Liquipedia fetcher gives the title its first try set (the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`,
    Increment B). A payload that fails its check gets no title."""
    finished = False
    state = stages.read(store, book_id, version_id)
    if (state["stages"]["fetched"]["status"] != "done" and stages._needs_met(state, "fetched")    # as `reconcile` would adopt: a blocked stage is left as it is
            and store.payload_dir(book_id, version_id, "original") is not None):
        try:
            store.adopt_payload(book_id, version_id, "original")
        except KbError:
            pass                                       # reconcile checks it again: a failed check marks the stage failed
        else:
            _finish_adopted(store, ident, book_id, version_id, title, page_title)
            finished = True
    outcome = stages.reconcile(store, book_id, version_id, "fetched", "original")
    if outcome == "adopted":
        if not finished:                               # the first adoption was refused and this one was not
            _finish_adopted(store, ident, book_id, version_id, title, page_title)
        return _result("held", book_id, version_id)
    if outcome == "invalid":
        reason = stages.read(store, book_id, version_id)["stages"]["fetched"]["reason"]
        return _result("failed", book_id, version_id, reason)
    return None


def _finish_adopted(store, ident, book_id, version_id, title, page_title=None):
    """What a capture does once a payload filed before a stop is adopted: the kind, the title, the keys and one `filed` event."""
    primary = store.read_version(book_id, version_id).get("primary")
    came = "paper" if primary == "paper.pdf" else "text" if primary in ("text.txt", "text.md") else None
    if came and store.read_book(book_id).get("kind") == "web page":
        store.set_metadata(book_id, kind=came)     # as a fresh capture sets it (the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment F)
    if primary == "paper.pdf":
        _set_title(store, book_id, title)
    if isinstance(page_title, str):
        _set_title(store, book_id, page_title)    # a page's own title (Liquipedia), only when the book has none
    _register_from_source(store, ident, book_id, version_id)
    source = store.read_version(book_id, version_id)["source"]
    if not any(e["event"] == "filed" and e.get("sha256") == source["sha256"] for e in store.read_events(book_id)):
        store.append_event(book_id, "filed", address_asked=source["address_asked"],
                           address_final=source["address_final"], sha256=source["sha256"],
                           retrieved=source["retrieved"], resumed=True)


def require_allowed(address, allow_private, total_timeout=TOTAL_TIMEOUT):
    """Refuse (KbError) an address that resolves to a private or local address, unless that is allowed. A name that
    cannot be resolved, or resolves too slowly, is left to the fetch, which records it as a failed fetch."""
    parts = urlsplit(address)
    try:
        _with_deadline(lambda: check_host_allowed(parts.hostname, parts.port or identity.DEFAULT_PORT[parts.scheme],
                                                  allow_private), total_timeout)
    except PolicyError as e:
        raise KbError(f"{e}; pass --allow-private to allow local and private-network addresses") from None
    except FetchError:
        pass


def too_many_controls(data):
    """Whether more than `MAX_CONTROL_SHARE` of the bytes are control bytes (`CONTROL_BYTES`)."""
    return len(data) - len(data.translate(None, CONTROL_BYTES)) > len(data) * MAX_CONTROL_SHARE


_CHARSET = re.compile(r";\s*charset\s*=\s*\"?([A-Za-z0-9_.:-]{1,40})\"?\s*(?:;|$)", re.I)


def is_text(body, content_type):
    """Whether a body is text the library can read: no NUL byte, few control bytes, and it decodes as UTF-8 or, failing that, as the charset `content_type` declares when that is one of `TEXT_CHARSETS`.
    The server's type alone never makes a body text."""
    if b"\x00" in body or too_many_controls(body):
        return False
    declared = re.search(r";\s*charset\s*=", content_type or "", re.I)
    found = _CHARSET.search(content_type or "")
    codec = TEXT_CHARSETS.get(found.group(1).lower()) if found else None
    if declared and codec is None:
        return False                    # a charset off the list (ISO-2022-JP, UTF-7) is refused even when the bytes are UTF-8: a reader that honours it would see what the scan did not
    try:
        body.decode("utf-8")
        return True
    except UnicodeDecodeError:
        pass
    if codec is None or codec == "utf-8":
        return False
    try:
        body.decode(codec)
        return True
    except UnicodeDecodeError:
        return False


def _is_markdown(kind_of, final):
    if kind_of in MARKDOWN_TYPES:
        return True
    try:
        return urlsplit(final).path.lower().endswith(MARKDOWN_SUFFIXES)
    except ValueError:
        return False


def _limit(name, value):
    if value is not None and (type(value) is not int or value < 1):
        raise KbError(f"{name} is a whole number of bytes, at least 1")


def capture(store, ident, address, allow_private=False, max_bytes=MAX_BYTES, timeout=TIMEOUT,
            total_timeout=TOTAL_TIMEOUT, policy=None, types=None, auto_filed=False, pdf_max_bytes=None, page_max_bytes=None, text_max_bytes=None,
            title=None, hop_check=None, fetcher=None):
    """Capture one web page into the library. Returns a dict whose status is:

    filed      the page was fetched and stored as a new book (or into a book whose earlier fetch had failed or stopped);
    held       the library already holds it, so nothing was downloaded;
    duplicate  it was fetched but the library already holds it (same final address or same bytes): a sighting;
    failed     the fetch failed; the reason is recorded in the book's stage state, and a later call retries it.

    A refused address (bad scheme, credentials, a private address without permission) raises KbError and records nothing.

    With a `policy` (a `webclient.Policy`) the request is made by the shared client under it: the address is made canonical by `webaddr`, and a refusal by the policy (a blocked address at any hop, a private
    address, a type or content that the policy will not take) raises `webclient.Refused` and records nothing, no book and no index entry. `types` replaces the content types that are taken. `auto_filed` marks a
    book made by this call as filed by the unattended crawl; a capture with it **writes nothing to a book that is not marked the same way**: a page whose final address or bytes are held by such a book is `held`, and the owner's book is not changed. Under a policy `allow_private` is not used (the policy's own `allow_private` decides), and a book that is already held is returned without the
    policy's hook being asked, since nothing is fetched.

    **A PDF is filed only when the caller gives `pdf_max_bytes`** (and `types` names `application/pdf`): a response of that type whose body begins with `%PDF-` exactly (no white space before it) and is no larger than
    the limit is filed as the primary file `paper.pdf` of a book of the kind `paper`, and the check for binary data is not made for it; a larger one, or one that does not begin so, is a failed fetch with a fixed reason. With
    no `pdf_max_bytes` a capture is as it always was, and a PDF is refused as binary data. `page_max_bytes`, when given, is the size a page may have when `max_bytes` was raised for a PDF: a larger page is a failed fetch.

    **Plain text and Markdown are filed only when the caller gives `text_max_bytes`** (and `types` names their types, `TEXT_TYPES`): a response of such a type, no larger than the limit, that `is_text` finds readable, is filed
    as `text.md` when it is Markdown (its type is one of `MARKDOWN_TYPES`, or its final address ends in `.md` or `.markdown`) and as `text.txt` otherwise, in a book of the kind `text`. A larger one is a failed fetch
    that says the limit; one that is not readable text is a failed fetch with the reason `NOT_TEXT`. With no `text_max_bytes` a response of a text type is a failed fetch (`TEXT_AS_PAGE`), never a page.

    **`title`**, the title discovery found for the address (the crawl gives OpenAlex's for a work), is set on a book filed as a **paper** that has no title, on the
    first try, on a retry that reuses the book a failed try made, and when a capture stopped after its PDF was filed is resumed; it is cleaned as any title is, and one with nothing left is not set. A web page or a text gets
    none, so the title of its own conversion is taken later, and a book that has a title keeps it. A title that is not a text is a `KbError`, before any request.

    **`hop_check`** (`fetchers.hop_check`, the owner's commands give it) is asked about the address before anything is looked up or recorded, and a reason it gives is a
    `KbError`; with no policy it is asked again at each redirect, before the host is resolved, and a reason then is a failed fetch."""
    if title is not None and not isinstance(title, str):
        raise KbError("the title from discovery must be a text")
    _limit("pdf_max_bytes", pdf_max_bytes)
    _limit("page_max_bytes", page_max_bytes)
    _limit("text_max_bytes", text_max_bytes)
    asked = identity.normalize_address(address) if policy is None else webaddr.canon_address(address)
    why = _ask_hop(hop_check, asked)             # a host another fetcher holds (`fetchers.hop_check`): refused before anything is looked up or recorded
    if why:
        raise KbError(why)
    store._guard()
    if policy is None:
        require_allowed(asked, allow_private, total_timeout)

    book_id = _live(store, ident, "url", asked)
    version_id = None
    if book_id and auto_filed and store.read_book(book_id).get("auto_filed") is not True:
        return _result("held", book_id, store.read_book(book_id)["current_version"])      # the crawl neither resumes nor marks a book that is not its own
    if book_id:
        version_id = _current_version(store, book_id)
        if stages.read(store, book_id, version_id)["stages"]["fetched"]["status"] in ("done", "skipped"):
            return _result("held", book_id, version_id)
        resumed = _resume(store, ident, book_id, version_id, title)  # a payload may have been filed before a stop
        if resumed:
            return resumed

    is_pdf = is_text_kind = False
    try:
        if policy is None:
            page = fetch(asked, allow_private, max_bytes, timeout, total_timeout, hop_check=hop_check, **({} if types is None else {"types": tuple(types)}))
        else:
            page = policy_fetch(policy, asked, max_bytes, timeout, total_timeout, types)
        kind_of = str(page.headers.get("content-type") or "").split(";")[0].strip().lower()
        is_pdf = pdf_max_bytes is not None and kind_of == "application/pdf"
        is_text_kind = text_max_bytes is not None and kind_of in TEXT_TYPES
        if kind_of == "application/pdf" and not is_pdf:
            raise FetchError("the response looks like binary or compressed data, not a web page")       # a PDF is never filed as a page, whatever bytes it has
        if kind_of in TEXT_TYPES and not is_text_kind:
            raise FetchError(TEXT_AS_PAGE)                                                              # nor is a text: it would be stored as page.html
        if is_text_kind:
            if len(page.body) > text_max_bytes:
                raise FetchError(f"the text is larger than {text_max_bytes} bytes")
            if page.body[:2] == b"\x1f\x8b" or not is_text(page.body, page.headers.get("content-type")):
                raise FetchError(NOT_TEXT)
        elif is_pdf:
            if len(page.body) > pdf_max_bytes:
                raise FetchError(f"the response is larger than {pdf_max_bytes} bytes")
            if page.body[:5] != b"%PDF-":
                raise FetchError("the response says it is a PDF but does not begin with %PDF-")
        elif page_max_bytes is not None and len(page.body) > page_max_bytes:
            raise FetchError(f"the page is larger than {page_max_bytes} bytes")
        elif page.body[:2] == b"\x1f\x8b" or b"\x00" in page.body[:8192]:
            # a web page is text; compressed or binary data under a page's name would be stored as page.html
            raise FetchError("the response looks like binary or compressed data, not a web page")
        try:
            final = identity.normalize_address(page.final) if policy is None else page.final   # the client's final address is canonical already
        except KbError as e:
            raise FetchError(f"the final address is not usable: {e}") from None
    except FetchError as e:
        if policy is not None and is_refusal(e):
            raise   # the policy said no: nothing is recorded
        reason = textutil.clean(str(e), 300)  # the reason can carry text a server chose, such as a content type
        if not book_id:
            book_id = ids.new_book_id()
            ident.reassign("url", asked, book_id)  # recorded first, so a stop after the book is made still finds it
            store.create_book(title="", kind="web page", identity_keys={"url": asked}, book_id=book_id, auto_filed=auto_filed)
            version_id = store.add_version(book_id, source={"address_asked": asked})
            store.append_event(book_id, "found", address_asked=asked)
        stages.mark(store, book_id, version_id, "fetched", "failed", reason=reason, tool=TOOL)
        return _result("failed", book_id, version_id, reason)

    digest = hashlib.sha256(page.body).hexdigest()
    retrieved = now()
    url_owner, hash_owner = _live(store, ident, "url", final), _live(store, ident, "sha256", digest)
    other = next((b for b in (url_owner, hash_owner) if b and b != book_id), None)
    if other and auto_filed and store.read_book(other).get("auto_filed") is not True:
        # a book that is not the crawl's is the owner's: the crawl writes no sighting, alias, hash or payload into it
        return _result("held", other, store.read_book(other)["current_version"])
    if other and _unfinished(store, other):
        # not a duplicate: the book that holds this address is an earlier capture of the same page that never finished
        book_id, other = other, None
        version_id = _current_version(store, book_id)
        resumed = _resume(store, ident, book_id, version_id, title)
        if resumed:
            return resumed
    if other:
        return _sighting(store, ident, other, hash_owner, book_id, version_id, asked, final, digest, retrieved)

    source = {"address_asked": asked, "address_final": final, "http_status": page.status, "retrieved": retrieved,
              "headers": page.headers, "sha256": digest, "bytes": len(page.body)}
    if fetcher:
        source["fetcher"] = fetcher            # the fetcher that filed it (`docs/specs/fetchers.md`); only a filed version's source has it
    retried = bool(book_id)
    if book_id:
        store.set_version_source(book_id, version_id, source)
    else:
        book_id = ids.new_book_id()
        aliases = [asked] if asked != final else []
        for value in [final] + aliases:
            ident.reassign("url", value, book_id)  # recorded first, so a stop after the book is made still finds it
        keys = {"url": final, **({"url_alias": aliases} if aliases else {})}
        store.create_book(title="", kind="paper" if is_pdf else "text" if is_text_kind else "web page", identity_keys=keys, book_id=book_id, auto_filed=auto_filed)
        version_id = store.add_version(book_id, source=source)
    name = "paper.pdf" if is_pdf else ("text.md" if _is_markdown(kind_of, final) else "text.txt") if is_text_kind else "page.html"
    store.file_payload(book_id, version_id, "original", {name: page.body}, primary=name, tool=TOOL)
    came = "paper" if is_pdf else "text" if is_text_kind else "web page"
    if retried and came != "web page" and store.read_book(book_id).get("kind") == "web page":   # the kind a failed fetch gives; no other is changed, and only once the file is filed
        store.set_metadata(book_id, kind=came)
    if is_pdf:
        _set_title(store, book_id, title)   # a paper's title from discovery
    _register_from_source(store, ident, book_id, version_id)
    store.append_event(book_id, "filed", address_asked=asked, address_final=final, sha256=digest, retrieved=retrieved)
    stages.mark(store, book_id, version_id, "fetched", "done", tool=TOOL)
    return _result("filed", book_id, version_id)


def _register_from_source(store, ident, book_id, version_id):
    """Record a captured version's addresses and hash as the book's identity keys and in the index."""
    source = store.read_version(book_id, version_id)["source"]
    asked, final, digest = source["address_asked"], source["address_final"], source["sha256"]
    aliases = [asked] if asked != final else []
    store.merge_identity_keys(book_id, set_keys={"url": final}, add_keys={"url_alias": aliases, "sha256": [digest]})
    for value in [final] + aliases:
        ident.reassign("url", value, book_id)
    ident.register("sha256", digest, book_id)


def _sighting(store, ident, other, hash_owner, candidate, candidate_version, asked, final, digest, retrieved):
    """The fetched page is one the library holds under another book: note it there, and point the new addresses at it.

    The bytes' hash is added to that book only when no other book already holds those bytes."""
    keys = store.read_book(other)["identity_keys"]
    same_bytes = digest in keys.get("sha256", [])
    store.append_event(other, "sighting", address_asked=asked, address_final=final, sha256=digest,
                       same_bytes=same_bytes, retrieved=retrieved)
    aliases = [a for a in dict.fromkeys([asked, final]) if a != keys.get("url")]
    claim_hash = hash_owner in (None, other)
    store.merge_identity_keys(other, add_keys={"url_alias": aliases, "sha256": [digest] if claim_hash else []})
    for value in aliases:
        ident.reassign("url", value, other)
    if claim_hash:
        ident.register("sha256", digest, other)
    if candidate:
        stages.mark(store, candidate, candidate_version, "fetched", "skipped", reason=f"duplicate of book {other}",
                    tool=TOOL)
        store.set_state(candidate, "duplicate")
    return _result("duplicate", other, store.read_book(other)["current_version"])
