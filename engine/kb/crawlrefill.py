"""The `refill` point of a crawl run (`docs/specs/population.md`, "Discovery" and "Bounds against flooding"; the plan `2026-11-16-run-the-steps-of-the-unattended-crawl`, Increment E).

`make_step(fetch=None, sources=None, call=None)` gives the function that a run attaches at its `refill` point (`step` is the one with the shared web client, the real sources and the engine's model call). It asks
**discovery** (`discover.fill`) to refill the candidate queue, which searches each new agent request once whatever the queue holds, and otherwise does nothing unless fewer than the plan's `queue_low` rows are queued (or, after a gap and up to a daily number, fewer than that many can be taken now: a queue of rows at stopped sites is not "enough"), and then fills it up to `queue_high` rows within `queued_total`, each topic asked by its cursor (`topiccursor`)
and `queued_per_domain`. What the runner gives `fill`:

- `get`: the shared web client (`webclient.get`) under **one policy**: the honest generic user agent, no credential, redirects followed (each hop passes the hook), the types the sources answer in, the Public Suffix List
  the lists step left, and an address hook that looks at the stop file before each request and refuses an address the matcher blocks. Pacing between requests is discovery's own (each source has its gap), so the
  policy adds none; one request at a time to a site and to an address is the client's.
- `is_blocked`: the matcher the lists step left, as a reason (`owner` or `list:<name>`) or nothing; `canon_address` and `site_of` (with the Public Suffix List): `webaddr`'s.
- `chat`: the owner's `crawl-query` model, **only through the entry the config names for that task** and only if it names one (left unset, the queries are the topics' own); the stop file is looked at before each call;
  a model that fails gives the plain queries, never a failure of the run. The model sees the topic and nothing a page said (`crawlqueries`).
- `cache`: the model's answers, kept between runs in `<index root>/crawl/query-cache.json` (mode 600; a file that is a link, loose, too large or not in its form is not believed and is replaced).
- `log`: discovery's notes, said by **host and counts**: a candidate is named by its host, never its address, and no query or page text is in a line; the lines of each noisy kind (skipped, blocked, rejected) are
  capped, and the closing line of a refill that ends normally says how many were left out, so that a page with a hundred thousand links cannot flood the log.

A topics file that cannot be read, or no matcher (the lists step did not run), makes the step raise `crawlrun.StepRefused`; a refill that fails is logged and the run goes on, since the candidates already queued
can still be fetched. This module changes no candidate row itself (discovery inserts rows through `crawlqueue`), makes no request of its own and reads no environment variable of its own."""
import datetime
import hashlib
import json
import os
import re
import stat
import time
import unicodedata
from collections.abc import MutableMapping
from urllib.parse import quote, unquote, urlsplit, urlunsplit

from . import store as library_store
from . import (KbError, agenttopics, config, crawlcopies, crawlfetch, crawlguard, crawljudge, crawllists, crawllog, crawlplan, crawlqueries, crawlrun, crawlstate, crawltitles, crawltopics, crawlworks, discover, keyfile, models,
               srcopenalex,
               topiccursor, topicdecay, topicloaded, textutil, webaddr, webclient)
from . import fetchers

CACHE_FILE = "query-cache.json"
MAX_CACHE_BYTES = 1024 * 1024
MAX_LINES_PER_KIND = 25
MAX_DROPPED_IDS = 20  # the numbers of agent topics left out that a refill's note names for one reason
CAPPED = ("skipped", "blocked", "rejected")
SET_BY_POLICY = ("user-agent", "accept")
DISCOVERY_TYPES = ("application/json", "application/atom+xml", "application/xml", "text/xml", "text/html")
ACCEPT = "application/json, application/atom+xml, application/xml;q=0.9, text/xml;q=0.9, text/html;q=0.5"
ARXIV_TURN = webclient.arxiv_host_gaps(0, 0)   # discovery adds no gap of its own, but its requests to arXiv's three hosts wait the turn a fetch left, under the one key `site:arxiv.org`
OPENALEX_HOST = "api.openalex.org"
GITHUB_ACCEPT = "application/vnd.github+json"   # the media type GitHub's REST documentation asks for (plan `2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`, increment A)
LANGSEARCH_HOST = "api.langsearch.com"
LANGSEARCH_URL = "https://api.langsearch.com/v1/web-search"
LANGSEARCH_KEY_FILE = "langsearch.key"  # in the owner's config folder, read by the same checks (a regular file of the owner, mode 600, one printable line)
MAX_POST_BODY = webclient.MAX_POST_BYTES
MAX_UNQUOTE = 8  # the most percent escapes of an address that are undone, one level at a time, to see whether it holds a key
MAX_ANSWER_BYTES = 1_100_000  # the client holds no more of an answer of the search than the adapter takes (its cap is a million bytes)
OPENALEX_KEY_FILE = "openalex.key"  # in the owner's config folder, read by the checks of the URLhaus key (a regular file of the owner, mode 600, one printable line)
GITHUB_KEY_FILE = "github.key"      # in the owner's config folder, read by the same checks; optional: only a name that does not exist means the search is keyless
GITHUB_HOST = "api.github.com"      # the one host the GitHub key is sent to
GITHUB_SEARCH_PATH = "/search/repositories"   # and the one path: the repository search (`srcgithub.API`)
GITHUB_KEY_REFUSED = "GitHub refused the key in github.key (status 401), so its search is off for the day"


class _Stopped(Exception):
    """The stop file was seen: the refill ends at once and no source is marked off for the day (a `KbError` would be taken for a refusal by the source)."""


def _stored_form(text):
    """`text` as the queue would store an address that holds it: a percent escape undone (as often as it changes the text, to a bound), the compatibility forms folded (a full-width letter is the letter) and the case removed, so that
    a key that a server wrote with a letter escaped or in another script shows. A JSON escape is already undone by the reader of the answer."""
    for _ in range(MAX_UNQUOTE):   # as many times as it takes (a server can escape a letter three times), with a bound
        again = unquote(text)
        if again == text:
            break
        text = again
    return unicodedata.normalize("NFKC", text).casefold()


def _without_keys(held):
    """The address function that `discover.fill` gives the queue: `webaddr.canon_address`, except that an address which holds a key that is in use, in the form that is stored, is refused (the queue
    takes the refusal as an address that cannot be used, and queues nothing). `held` is the list of the keys in use, which fills as a run reads them."""
    def canon(address):
        made = webaddr.canon_address(address)
        stored = _stored_form(made)
        if any(_stored_form(key) in stored for key in held):
            raise KbError("an address that holds a key")
        return made

    return canon


def _names_api_key(query):
    """True if a parameter of `query` is named `api_key`, in any case, any percent-encoding (read twice over) and either separator (`&` or `;`) of a query. The word in a
    value (`search=api_key leak detection`) is not a parameter."""
    for piece in re.split(r"[&;]", query):
        if unquote(unquote(piece.split("=", 1)[0])).strip().lower() == "api_key":
            return True
    return False


def _repeats(key, status_headers_body):
    """True if the answer holds the key: in a header value or the body, as written, in lower or upper case, or percent-encoded (in either case of the hex digits)."""
    _status, headers, body = status_headers_body
    if not isinstance(headers, dict) or not isinstance(body, (bytes, bytearray)):
        return True  # an answer that is not what the client gives is not looked through, and so is not used
    forms = {key.lower(), quote(key, safe="").lower()}
    seen = " ".join(str(v) for v in headers.values()).lower() + " " + body.decode("utf-8", "replace").lower()
    return any(form in seen for form in forms)


def _keyed_address(url, key):
    """`url` with the owner's OpenAlex key added as the `api_key` query parameter, or None if the address may not have it: it is not an `https` address, its host is
    not exactly `api.openalex.org` (a user name or a password in it, a port other than 443, a name that only starts or ends like it), or it already holds an `api_key`
    in any spelling. The key is percent-encoded and goes after the query and before the fragment. The shared client refuses an `Authorization` header even as a
    credential, so this is the one form that OpenAlex takes: the sources never see the key, and it is given only to the client."""
    if not isinstance(url, str):
        return None
    try:
        parts = urlsplit(url)
        port = parts.port
    except ValueError:
        return None
    if parts.scheme != "https" or parts.hostname != OPENALEX_HOST or port not in (None, 443) or parts.username is not None or parts.password is not None:
        return None
    if _names_api_key(parts.query):
        return None
    query = (parts.query + "&" if parts.query else "") + "api_key=" + quote(key, safe="")
    keyed = urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))
    try:
        webaddr.canon_address(keyed)  # the client refuses an address that is too long once it is canonical (a bar becomes three characters), with a text that names no cause
    except webaddr.AddressError:
        return None
    return keyed


class QueryCache(MutableMapping):
    """The model's answers (`{key: [query, ...]}`) in a file of mode 600 that is read strictly and written whole or not at all. A file that cannot be believed is ignored and replaced by the next `save`."""

    def __init__(self, path):
        self._path, self._data, self._dirty = path, {}, False
        self._load()

    def _load(self):
        try:
            info = os.lstat(self._path)
        except FileNotFoundError:
            return
        except OSError:
            self._dirty = True
            return
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077 or info.st_size > MAX_CACHE_BYTES:
            self._dirty = True                      # not believed, and replaced on the next save
            return
        try:
            fd = os.open(self._path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            try:
                raw = os.read(fd, MAX_CACHE_BYTES + 1)
            finally:
                os.close(fd)
            data = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError, UnicodeDecodeError, RecursionError):
            self._dirty = True
            return
        if not isinstance(data, dict):
            self._dirty = True
            return
        self._data = {k: v for k, v in data.items() if isinstance(v, list) and all(isinstance(q, str) for q in v)}

    def __getitem__(self, key):
        return self._data[key]

    def __setitem__(self, key, value):
        self._data[key] = value
        self._dirty = True

    def __delitem__(self, key):
        del self._data[key]
        self._dirty = True

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)

    def save(self):
        """Write the cache if it changed or the file on disk was not believed: a new file at mode 600, synced, renamed over the name (a link there is replaced, not followed)."""
        if not self._dirty:
            return
        data = json.dumps(self._data, sort_keys=True).encode("utf-8")
        if len(data) > MAX_CACHE_BYTES:                       # too large to keep: the oldest are not known, so none is kept
            data = b"{}"
        folder = os.path.dirname(self._path)
        tmp = os.path.join(folder, f".{CACHE_FILE}-{os.urandom(6).hex()}")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
        try:
            try:
                view = memoryview(data)
                while view:
                    view = view[os.write(fd, view):]
                os.fsync(fd)
            finally:
                os.close(fd)
            os.replace(tmp, self._path)
        except OSError:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise


class _Notes:
    """Discovery's notes as log lines: a candidate by its host, the source and the reason as text, the lines of the noisy kinds capped."""

    def __init__(self, log, now, held=()):
        self.log, self.now, self.counts, self.left_out, self.held = log, now, {}, 0, held   # `held`: the keys in use, which fills as the run reads them

    def __call__(self, step, outcome, **fields):
        outcome = outcome if outcome in crawllog.OUTCOMES else "failed"
        kind = (step, outcome)
        self.counts[kind] = self.counts.get(kind, 0) + 1
        if outcome in CAPPED and self.counts[kind] > MAX_LINES_PER_KIND:
            self.left_out += 1
            return
        address = fields.get("candidate")
        host = None
        if isinstance(address, str):
            try:
                host = urlsplit(address).hostname
            except ValueError:
                host = None
        if host and any(_stored_form(key) in _stored_form(host) for key in self.held):
            host = None   # the log's own test of a secret does not fold a full-width letter, which the address function of the queue does
        parts = [str(p) for p in (fields.get("source"), fields.get("reason")) if p]
        n = fields.get("n")
        self.log.write(step, outcome, host=self.log.safe(host, "host") if host else None, reason=self.log.safe(": ".join(parts) or None),
                       n=n if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else None, now=self.now)


def _stamp(now):
    return now.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _stopped_today(conn, plan, now):
    """`site_stopped(domain)` for discovery: whether the site is stopped in the plan's day, by the refusals counted when the refill begins."""
    refusals = crawlguard.refusals_today(conn, plan, now)
    return lambda domain: crawlguard.site_stopped(refusals, domain, plan)


def _stalled(conn, plan, now, apart=None):
    """Whether a queue that holds `queue_low` rows or more is refilled all the same: when fewer than `queue_low` of its rows can be taken now (stopped sites, sites at their limit of the day, rows
    that wait for their time) and `crawlstate.claim_stalled_refill` gives a claim: its `"first"` or `"again"`, or None. Asking makes the claim, so it is asked only when the answer is to be acted on."""
    if crawlstate.takeable_count(conn, plan, now, apart=apart) >= plan["queue_low"]:
        return None
    return crawlstate.claim_stalled_refill(conn, plan, now)


MEASURED = "topic_decay_measured"   # the counter of the day in the queue: the day's measure has run
NOTED = "topic_decay_noted"         # and its note is in the log


def _library_and_entry(ctx, open_store):
    """The library, read only, and the embedding entry the config sets; a `KbError` when either cannot be had."""
    try:
        name, _ = models.choose(ctx.cfg, "card-embed")
        entry = models.registry(ctx.cfg)[name]
        store = (open_store or (lambda: library_store.Store(ctx.cfg, write=False)))()
    except (KbError, KeyError, TypeError, OSError) as e:
        raise KbError(f"the library or its embedding model cannot be read ({e})") from None
    return store, entry


def _day_weights(ctx, plan, now, seed, agent, open_store, states=None):
    """The day's decayed weights of the seed and agent topics, for the quota (`topicdecay`), the day's note for the log (how many
    topics are under their starting weight, or why the starting weights are used) and the day's record, whose novelty can load an
    agent topic. The measure runs at most once a UTC day. An unserved agent topic (`states`) is at the floor."""
    settings = crawlplan.decay_settings(plan)
    day = topicdecay.day_of(now)

    def compute():
        discover._bump(ctx.conn, day, MEASURED)     # before the measure, so a record lost later in the day is known as lost
        store, entry = _library_and_entry(ctx, open_store)
        return topicdecay.measure(store, ctx.index_root, entry, window=settings["window"], threshold=settings["threshold"])

    record = topicdecay.for_day(ctx.index_root, day, compute, measured_today=bool(discover._counter(ctx.conn, day, MEASURED)))
    every = list(seed) + list(agent)
    states = states or {}
    unserved = [i >= len(seed) and states.get(t[0], {}).get("state") == "unserved" for i, t in enumerate(every)]
    weights = [topicdecay.weight(t[1], record["topics"].get(t[0]), settings["floor"], unserved=u) for t, u in zip(every, unserved)]
    lowered = sum(1 for t, w in zip(every, weights) if w < t[1] * topicdecay.SCALE)
    return weights, record["fallback"] or f"topic weights for {day}: {lowered} of {len(weights)} topics under their starting weight", record


def _embedder(ctx):
    """The embedding of the test questions: the entry the config sets for `card-embed`, the one that made the card vectors, each text as
    a query (with the entry's query prefix, as a search by meaning sends it)."""
    def embed(texts):
        try:
            name, _ = models.choose(ctx.cfg, "card-embed")
        except (KeyError, TypeError) as e:
            raise KbError(f"no embedding model is set ({type(e).__name__})") from None
        return models.embed(ctx.cfg, name, texts, kind="query")
    return embed


def _rotated(items, now):
    """`items` in their order, started at a place that the run's time chooses (a hash of it, so that runs at a fixed interval do not
    always start at the same place): which topic the query model is asked for first changes from run to run."""
    items = list(items)
    if not items:
        return []
    start = int.from_bytes(hashlib.sha256(str(now).encode("utf-8")).digest()[:8], "big") % len(items)
    return items[start:] + items[:start]


def _settle(ctx, plan, now, agent, cursors, chat, cache, record, open_store, embed):
    """At each run with an outstanding agent topic, after the refill point whether or not a refill searched (the owner's decision of
    2026-12-05): each outstanding agent topic is loaded, unserved or left outstanding (`topicloaded`; plan
    `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment E). Returns the notes for the log, fixed texts that hold no topic.

    - **Test questions.** A topic searched at least once with none stored is given them by the query model (`crawlqueries.make_questions`),
      stored, and read back with the checks of a query at the next run. With no query model, or a reply with no readable line, the
      topic's own text is its one question, and nothing is stored; a reply with no readable line is not asked again that UTC day. With a
      query model, a topic not yet searched waits for its questions.
    - **Loaded.** The questions are embedded and compared with the available books (`topicloaded`); each stored question's best
      closeness so far is kept.
    - **Unserved.** The cursor's streak (not when the cursors last this run only; a search that queued no row and held a new one at
      a stuck site leaves it as it was) or the rows of this life all taken and none kept.
    - **A model that is down** (the plan's assumption "the query model and the embedding model are on `ned`").
      - A failed call to the query model holds only the topics that wait for their questions: that topic, and every later one with
        none stored or cached, which is not asked at that run (the owner's decisions of 2026-12-05: a failure that depends on one
        topic's reply must not hold every topic). A topic with its questions goes on. Each run starts asking at a different place.
      - An embedding model that fails, or card vectors or a reply of another or unknown model (or vectors whose model cannot be
        checked), hold every topic: no topic is marked loaded or unserved at that run, and the log says so.
      - Card vectors, a catalog or numpy that cannot be had measure no closeness, and the novelty backstop and unserved still apply,
        as they need none of them.

    The stop file is looked at before the model calls. Nothing here stops the crawl: a failure is a note."""
    outstanding = list(agent["outstanding"])
    if not outstanding:
        return []
    notes = []
    questions, stored, failed = {}, {}, []

    def asking(prompt):                         # a failed call; a reply with no readable line is not one
        try:
            return chat(prompt)
        except KbError:
            failed.append(True)
            raise

    def not_asked(prompt):                      # after a failed call: the cache is read, the model is not asked
        raise KbError("the query model is not asked again at this run")

    waiting, need = set(), []                   # with a query model, a topic not yet searched waits for its questions
    for text in outstanding:
        kept = crawlqueries.checked_questions(agent["questions"].get(text, []), plan["test_questions"])
        if kept:
            questions[text], stored[text] = kept, True
        elif chat is None:
            questions[text], stored[text] = [text], False
        elif cursors.get(discover.cursor_key(text))["searches"] == 0:
            waiting.add(text)
        else:
            need.append(text)
    for text in _rotated(need, now):            # a different first topic at each run: one whose call always fails holds no other for ever
        made, by_model = crawlqueries.make_questions(text, plan["test_questions"], not_asked if failed else asking, cache,
                                                     day=_stamp(now)[:10])     # a reply with no readable line: asked again the next UTC day
        if not by_model and failed:
            waiting.add(text)                   # its call failed, or it was not asked after one: it waits, and holds no other topic
            continue
        if by_model:
            try:
                agenttopics.set_questions(ctx.index_root, topic=text, questions=made, now=now)
                questions[text], stored[text] = made, True
                continue
            except KbError:
                notes.append("the test questions of a topic could not be stored")
        questions[text], stored[text] = [text], False
    if failed:
        notes.append("the query model failed: the topics with no test questions wait for them, and the others go on")
    if not questions:
        return notes                            # every topic waits: nothing to measure or decide
    best, embed_down = {}, False
    if crawlguard.stop_requested(ctx.index_root):
        raise _Stopped()
    try:
        store, entry = _library_and_entry(ctx, open_store)
        model, cards = topicloaded.available(store, ctx.index_root, entry)
    except topicloaded.OtherModel:
        cards, embed_down = None, True          # vectors of a different or unknown model: refused, and nothing changes
        notes.append("the test questions were not measured: the card vectors are not of the embedding model the config sets, "
                     "or their model cannot be checked")
    except KbError:
        cards = None
        notes.append("the test questions were not measured: the card vectors or the catalog cannot be read")
    if cards is not None:
        try:
            best = topicloaded.measure(questions, cards=cards, model=model, embed=embed)
        except KbError:
            embed_down = True
            notes.append("the test questions were not measured: the embedding model is down or is not the one that made the card vectors")
    held = embed_down
    settings = crawlplan.decay_settings(plan)
    fallback = bool(getattr(cursors, "fallback", False))
    finished = {"loaded": 0, "unserved": 0}
    for text in outstanding:
        if text in waiting:
            continue
        closeness = best.get(text)
        if closeness is not None and stored[text]:
            try:
                agenttopics.set_closeness(ctx.index_root, topic=text, best=dict(zip(questions[text], closeness)), now=now)
            except KbError:
                notes.append("the closeness of a topic's test questions could not be stored")
        if held:
            continue                            # an embedding model that is down changes no state at this run
        entry = record["topics"].get(text) if isinstance(record, dict) and isinstance(record.get("topics"), dict) else None
        novelty = entry.get("novelty") if isinstance(entry, dict) else None
        books = entry.get("books") if isinstance(entry, dict) else None
        streak = None if fallback else cursors.get(discover.cursor_key(text))["streak"]
        since = agent["since"].get(text)
        rows = topicloaded.rows_of_life(ctx.conn, text, since) if type(since) is int and since >= 0 else (0, 0, 0)
        state = topicloaded.decide(best=closeness, novelty=novelty, books=books, streak=streak, rows=rows, closeness=plan["loaded_closeness"],
                                   floor=settings["floor"], unserved_after=plan["unserved_after"], window=settings["window"])
        if state is not None:
            try:
                agenttopics.finish(ctx.index_root, topic=text, state=state, now=ctx.clock())    # the clock at the write, not the refill's start
                finished[state] += 1
            except KbError:
                notes.append("a topic could not be marked loaded or unserved")
    if held:
        notes.append("the measure cannot be used: no topic is marked loaded or unserved at this run")
    if finished["loaded"] or finished["unserved"]:
        notes.append(f"requests served: {finished['loaded']} loaded, {finished['unserved']} unserved")
    return notes


def _github_key(path):
    """`(key, None)` from the GitHub key file, `(None, None)` when its name does not exist (the search is then keyless, as without the
    file), or `(None, reason)` when it cannot be used: a link, a dangling link included, or a file that fails the key checks
    (`keyfile.read_key`). The reason holds none of the file's text."""
    try:
        os.lstat(path)
    except FileNotFoundError:
        return None, None
    except (OSError, ValueError) as e:
        return None, f"the key file cannot be examined ({getattr(e, 'strerror', None) or 'bad path'})"
    try:
        return keyfile.read_key(path), None
    except keyfile.KeyFileError as e:
        return None, textutil.clean(str(e), 160)


def _run(ctx, fetch, sources, call, rss_reader=None, openalex_key_path=None, post=None, langsearch_key_path=None, open_store=None, embed=None, github_key_path=None):
    plan, log, now = ctx.plan, ctx.log, ctx.clock()
    if ctx.matcher is None:
        raise crawlrun.StepRefused("the refill needs the matcher of the lists step, which did not run")
    try:
        topics = crawltopics.read_topics(plan["topics"])
    except KbError as e:
        raise crawlrun.StepRefused(f"the topics file cannot be used: {e}") from None
    agent = agenttopics.for_refill(ctx.index_root, now=now, bound=crawlplan.agent_bound(plan), seed=[t[0] for t in topics],
                                   weight=plan["agent_topics_weight"])
    weights, day_note, day_record = _day_weights(ctx, plan, now, topics, agent["topics"], open_store, agent["states"])
    suffixes = ctx.suffixes or None
    discovery_check = fetchers.hop_check(fetchers.by_name("web"), crawllists.address_hook(ctx.index_root, ctx.matcher))   # a hop to a host another fetcher holds (Liquipedia's) is refused with its fixed reason
    policy = webclient.Policy(user_agent=webclient.GENERIC_USER_AGENT, gap=0, jitter=0, follow_redirects=True, types=DISCOVERY_TYPES, check=discovery_check,
                              suffixes=suffixes, accept=ACCEPT, host_gaps=ARXIV_TURN)

    def make_get(use, key=None):
        def get(url, headers=None, timeout=None):
            """The sources' `get`. The sources send their own `User-Agent` and `Accept`, which the client refuses from a caller (the policy sets both); every other header goes on. A request the client
            refuses or cannot make is a `KbError` with a fixed text, which a source takes as its own refusal (with no status) and discovery as the source being off for the day. With a `key` (OpenAlex's, as
            `openalex_key = on` says) the address is given the key here, just before the client is called, or is refused if it may not have it."""
            if crawlguard.stop_requested(ctx.index_root):
                raise _Stopped()
            address = url
            if key is not None:
                address = _keyed_address(url, key)
                if address is None:
                    raise srcopenalex.SourceRefused("the address is not one that the key may be sent to")
            kept = {name: value for name, value in (headers or {}).items() if not (isinstance(name, str) and name.lower() in SET_BY_POLICY)}
            failed = None
            try:
                result = fetch(address, policy=use, headers=kept or None, **({} if timeout is None else {"timeout": timeout}))
            except webclient.FetchError as e:
                failed = e.category or webclient.ANSWER
            if failed == webclient.TRANSPORT:
                raise srcopenalex.NetworkFailed("the request was refused or failed")   # the network failed: asked again at the next run
            if failed is not None:
                raise KbError("the request was refused or failed")   # outside the `except`: the client's error, which may hold what a server said, is not this one's context
            if key is None:
                return result
            answer = tuple(result)  # the client's `Result` also says `.final`, the address it came from, which holds the key: a keyed answer is only `(status, headers, body)`
            if _repeats(key, answer):
                raise srcopenalex.SourceRefused("the answer repeats the key, so it is not used")  # it would put the key in a candidate address or a header the sources keep
            return answer
        return get

    get = make_get(policy)
    gets = None
    held = []   # the keys in use: no address that holds one of them is queued, whichever source gave it and whatever way it is written
    if plan["openalex"] and plan["openalex_key"]:
        # OpenAlex alone has the owner's key, and a policy that follows no redirect (the key is in the address); a key file that cannot be used makes the source refuse for the day with a
        # fixed reason, and no request is made, with or without the key
        try:
            key = keyfile.read_key(openalex_key_path or os.path.join(config.config_dir(), OPENALEX_KEY_FILE))
        except keyfile.KeyFileError as e:
            why = textutil.clean(str(e), 160)

            def refusing(url, headers=None, timeout=None):
                raise srcopenalex.SourceRefused("the OpenAlex key file is refused: " + why)

            gets = {"openalex": refusing}
        else:
            log.add_secrets([key, quote(key, safe="")])
            held.append(key)
            keyed = webclient.Policy(user_agent=webclient.GENERIC_USER_AGENT, gap=0, jitter=0, follow_redirects=False, types=DISCOVERY_TYPES, check=policy.check, suffixes=suffixes, accept=ACCEPT,
                                     host_gaps=ARXIV_TURN)
            gets = {"openalex": make_get(keyed, key)}
    if plan["web_search"] and plan["web_search_engine"] == "langsearch":
        # LangSearch alone has this key, as `Authorization: Bearer` of a policy of its own (https to its host, no redirect), through a `post` that the adapter calls with a dictionary and
        # nothing else: the adapter never has the key or the address. A key file that cannot be used makes the search refuse for the day with a fixed reason, and no request is made.
        gets = dict(gets or {})
        try:
            ls_key = keyfile.read_key(langsearch_key_path or os.path.join(config.config_dir(), LANGSEARCH_KEY_FILE))
        except keyfile.KeyFileError as e:
            ls_why = textutil.clean(str(e), 160)

            def ls_refusing(body):
                raise srcopenalex.SourceRefused("the LangSearch key file is refused: " + ls_why)

            gets["web_search"] = ls_refusing
        else:
            log.add_secrets([ls_key, quote(ls_key, safe="")])
            held.append(ls_key)
            ls_policy = webclient.Policy(user_agent=webclient.GENERIC_USER_AGENT, gap=0, jitter=0, follow_redirects=False, types=("application/json",), check=policy.check, suffixes=suffixes,
                                         accept="application/json", credential_headers={"Authorization": "Bearer " + ls_key}, credential_host=LANGSEARCH_HOST, host_gaps=ARXIV_TURN)
            send = post or webclient.post_json

            def ls_post(body):
                if crawlguard.stop_requested(ctx.index_root):
                    raise _Stopped()
                try:
                    data = json.dumps(body, separators=(",", ":")).encode("utf-8") if isinstance(body, dict) else None
                except (TypeError, ValueError):
                    data = None
                if data is None or len(data) > MAX_POST_BODY:
                    raise KbError("the request is not a small JSON dictionary")
                failed = False
                try:
                    result = send(LANGSEARCH_URL, data, policy=ls_policy, max_bytes=MAX_ANSWER_BYTES)
                except webclient.FetchError:
                    failed = True
                if failed:
                    raise KbError("the request was refused or failed")   # outside the `except`, as in `make_get`
                answer = tuple(result)   # not the client's `Result`, which also says the address it came from
                if _repeats(ls_key, answer):
                    raise srcopenalex.SourceRefused("the answer repeats the key, so it is not used")
                return answer

            gets["web_search"] = ls_post

    gh_keyed = [0]   # the GitHub requests sent with the key at this refill
    if plan["github"]:
        # GitHub's search has a policy of its own: JSON only, no redirect (an answer that moves is not followed), the generic user agent, GitHub's media type, and the same
        # address hook as every request. With the owner's key file it also has the key, as `Authorization: Bearer` sent only to GitHub's API host (the client's credential
        # header and host), through a `get` of its own that `srcgithub` calls and that never gives it the key; without the file it has no credential. A file that cannot be
        # used, and a key GitHub refuses (401), turn the source off for the day with a fixed reason: a keyless search is not tried in its place.
        gh_key, gh_why = _github_key(github_key_path or os.path.join(config.config_dir(), GITHUB_KEY_FILE))
        if gh_why is not None:
            gh_why = "the GitHub key file is refused: " + gh_why

            def gh_refusing(url, headers=None, timeout=None):
                raise srcopenalex.SourceRefused(gh_why)

            gets = dict(gets or {}, github=gh_refusing)
        elif gh_key is None:
            gh_policy = webclient.Policy(user_agent=webclient.GENERIC_USER_AGENT, gap=0, jitter=0, follow_redirects=False, types=("application/json",), check=policy.check,
                                         suffixes=suffixes, accept=GITHUB_ACCEPT, host_gaps=ARXIV_TURN)
            gets = dict(gets or {}, github=make_get(gh_policy))
        else:
            log.add_secrets([gh_key, quote(gh_key, safe="")])
            held.append(gh_key)
            gh_policy = webclient.Policy(user_agent=webclient.GENERIC_USER_AGENT, gap=0, jitter=0, follow_redirects=False, types=("application/json",), check=policy.check,
                                         suffixes=suffixes, accept=GITHUB_ACCEPT, credential_headers={"Authorization": "Bearer " + gh_key}, credential_host=GITHUB_HOST, host_gaps=ARXIV_TURN)
            gh_plain = make_get(gh_policy)

            def gh_get(url, headers=None, timeout=None):
                try:
                    parts = urlsplit(url) if isinstance(url, str) else None
                except ValueError:
                    parts = None
                if parts is None or parts.scheme != "https" or parts.netloc != GITHUB_HOST or parts.path != GITHUB_SEARCH_PATH:
                    raise srcopenalex.SourceRefused("the address is not one that the key may be sent to")
                gh_keyed[0] += 1                                  # counted as sent with the key whatever comes back
                answer = tuple(gh_plain(url, headers, timeout))   # not the client's `Result`, which also says the address it came from
                if answer[0] == 401:
                    raise srcopenalex.SourceRefused(GITHUB_KEY_REFUSED)
                if _repeats(gh_key, answer):
                    raise srcopenalex.SourceRefused("the answer repeats the key, so it is not used")
                return answer

            gets = dict(gets or {}, github=gh_get)

    def is_blocked(address):
        """A reason discovery can record (`owner`, `list:<name>`), or nothing. An address the matcher cannot read (`unusable`) is not a block: the queue drops it by its own checks (too long, not an address),
        and a reason it cannot record would end the whole refill, which a source could use to keep the queue empty."""
        block = ctx.matcher.blocked(address)
        reason = block.reason if block else None
        return reason if reason == "owner" or (isinstance(reason, str) and reason.startswith("list:")) else None

    entry = ctx.cfg.get("tasks", {}).get("crawl-query") if isinstance(ctx.cfg, dict) and isinstance(ctx.cfg.get("tasks"), dict) else None

    def chat(prompt):
        if crawlguard.stop_requested(ctx.index_root):
            raise _Stopped()
        reply = call(ctx.cfg, entry, prompt)
        text = reply.get("reply") if isinstance(reply, dict) else None
        if not isinstance(text, str):
            raise KbError("the model's reply is not text")
        return text

    def wall_site(row):
        """The site that served the bot check of a row (`crawljudge.wall_site`, from the book the row holds); none when the library cannot be opened or the row has no book."""
        book = row.get("book_id")
        if not isinstance(book, str) or not book:
            return None
        try:
            return crawljudge.wall_site((open_store or (lambda: library_store.Store(ctx.cfg, write=False)))(), book, suffixes)
        except (KbError, OSError, ValueError):
            return None

    def copies():
        """Another open copy of the papers that a site refused, before the refill and the measure of the topics (`crawlcopies`); it is asked through OpenAlex's own `get`, and the gap of its
        requests is kept after it. True when OpenAlex refused it, which ends OpenAlex for the rest of this refill at least."""
        said = crawlcopies.run(ctx.conn, plan, (gets or {}).get("openalex") or get, now, pdfs=crawlfetch.pdf_limit(ctx, rss_reader) is not None, canon_address=_without_keys(held),
                               is_blocked=is_blocked, site_of=lambda host: webaddr.site_of(host, suffixes), wall_site=wall_site)
        if said is None:
            return False
        if said["refused"]:
            log.write("discover", "refused", reason=log.safe(f"openalex: {said['refused']}"), now=now)
        else:
            log.write("discover", "ok", reason=log.safe(f"open copies: {said['asked']} works looked up, {said['queued']} queued"), n=said["queued"], now=now)
        time.sleep(plan["gap_openalex_s"])
        return bool(said["refused"])

    def titles():
        """The titles of the papers the crawl filed with none (`crawltitles`), after the lookup of other copies; asked through OpenAlex's own `get`, with the library read only, and the gap of its
        requests is kept after a request."""
        said = crawltitles.run(ctx.conn, (gets or {}).get("openalex") or get, now, open_store or (lambda: library_store.Store(ctx.cfg, write=False)))
        if said is None:
            return
        if said["refused"]:
            log.write("discover", "refused", reason=log.safe(f"openalex: {said['refused']}"), now=now)
        else:
            log.write("discover", "ok", reason=f"titles: {said['asked']} works looked up, {said['found']} titles found", n=said["found"], now=now)
        time.sleep(plan["gap_openalex_s"])

    def works():
        """The requests for one specific work (`crawlworks`): first the queued rows of requests the owner removed are ended and their count
        said at once, so that a later failure of the pass does not lose it; then what has finished is ended and what is new is looked up,
        through OpenAlex's own `get`."""
        removed = crawlworks.end_removed(ctx.conn, ctx.index_root, now)
        if removed:
            try:
                log.write("discover", "ok", reason=f"requests for works: queued rows of removed requests ended: {removed}", n=removed, now=now)
            except KbError:
                pass                                # a log that cannot take the line does not lose the requests
        said = crawlworks.run(ctx.conn, plan, ctx.index_root, now, open_store=open_store or (lambda: library_store.Store(ctx.cfg, write=False)),
                              get=(gets or {}).get("openalex") or get, pdfs=crawlfetch.pdf_limit(ctx, rss_reader) is not None, canon_address=_without_keys(held),
                              is_blocked=is_blocked, site_of=lambda host: webaddr.site_of(host, suffixes), sleep=time.sleep,
                              clock=ctx.clock)
        if said is not None and said.get("rows_vetoed"):
            try:
                log.write("discover", "ok", reason=f"requests for works: queued rows of variants of removed addresses ended: {said['rows_vetoed']}",
                          n=said["rows_vetoed"], now=now)
            except KbError:
                pass                                # a log that cannot take the line does not lose the requests
        if said is not None and said["ended"]:
            log.write("discover", "ok", reason=f"requests for works: {said['ended']} of {said['open']} ended", n=said["ended"], now=now)

    cache = QueryCache(os.path.join(ctx.index_root, "crawl", CACHE_FILE))
    notes = _Notes(log, now, held)
    cursors = topiccursor.open_cursors(ctx.index_root, queries_per_topic=plan["queries_per_topic"], max_pages=plan["max_pages"])
    try:
        try:
            works()
        except _Stopped:
            raise
        except Exception as e:                  # a request is never a reason to lose the refill
            log.write("discover", "failed", reason=log.safe(f"the requests for works could not be served ({type(e).__name__})"), now=now)
        if plan["openalex"]:
            copies_refused = False
            try:
                copies_refused = copies()
            except KbError:
                log.write("discover", "failed", reason="the lookup of open copies failed", now=now)
            if not copies_refused:      # a refusal, even one for this refill only, ends OpenAlex's lookups of this refill (`srcopenalex.SourceRefused`)
                try:
                    titles()
                except KbError:
                    log.write("discover", "failed", reason="the lookup of titles failed", now=now)
        # read after the requests and the copy search have linked and moved their rows: what `reserve` will leave is what the counts leave out
        apart = crawlstate.set_apart(*crawlworks.rows(ctx.conn, ctx.index_root))
        try:
            result = discover.fill(ctx.conn, crawlplan.discovery_plan(plan), topics, now=_stamp(now), get=get, gets=gets, chat=chat if isinstance(entry, str) and entry else None, sources=sources, log=notes,
                                   cache=cache, is_blocked=is_blocked, canon_address=_without_keys(held), site_of=lambda host: webaddr.site_of(host, suffixes),
                                   pdfs=crawlfetch.pdf_limit(ctx, rss_reader) is not None, stalled=lambda: _stalled(ctx.conn, plan, now, apart),
                                   agent_topics=agent["topics"], quota_weights=weights, outstanding=agent["outstanding"], since=agent["since"], cursor=cursors,
                                   new_topic_cap=plan["max_outstanding"], repo_max_mb=plan["repo_max_mb"], site_stopped=_stopped_today(ctx.conn, plan, now), apart=apart)
            if result.get("requests"):          # noted only when the refill asked: not every run while the queue holds enough
                if agent["unusable"] is not None:   # the seed refilled all the same: a damaged store must not stop the crawl
                    log.write("discover", "skipped", reason=log.safe(f"no agent topic is used: {agent['unusable']}"), now=now)
                by_reason = {}                      # by their numbers and the reason, never their text; one line a reason, as the
                for dropped in agent["dropped"]:    # bound of live topics drops many finished topics in ordinary use
                    by_reason.setdefault(dropped["reason"], []).append(dropped["id"])
                for why, ids in by_reason.items():
                    shown = ", ".join(str(i) for i in ids[:MAX_DROPPED_IDS]) + (f" and {len(ids) - MAX_DROPPED_IDS} more" if len(ids) > MAX_DROPPED_IDS else "")
                    what = f"agent topic {shown}" if len(ids) == 1 else f"{len(ids)} agent topics ({shown})"
                    log.write("discover", "skipped", reason=log.safe(f"{what} left out: {why}"), now=now)
        except KbError:
            result = {"status": "failed", "added": 0}
            log.write("discover", "failed", reason="the refill of the queue failed", now=now)
        if agent["outstanding"]:                # at each run with an outstanding agent topic, whether or not a refill searched
            try:
                settled = _settle(ctx, plan, now, agent, cursors, chat if isinstance(entry, str) and entry else None, cache, day_record,
                                  open_store, embed or _embedder(ctx))
            except _Stopped:
                settled = ["the stop file is present: no topic was measured"]
            except Exception as e:              # the measure is never a reason to lose the refill
                settled = [f"the measure of loaded and unserved topics failed ({type(e).__name__})"]
            for said in settled:
                log.write("discover", "ok" if said.startswith("requests served") else "skipped", reason=log.safe(said), now=now)
    except _Stopped:
        result = {"status": "stopped", "added": 0}
        log.write("discover", "skipped", reason="the stop file is present", now=now)
    finally:
        cursors.close()
        try:
            cache.save()
        except OSError:
            pass                                                 # the cache saves model calls and nothing else
    seen = {}
    for said in cursors.notes:                                   # fixed texts that hold no key: one line each, with how many
        seen[said] = seen.get(said, 0) + 1
    for said, n in seen.items():
        log.write("discover", "skipped", reason=log.safe(said if n == 1 else f"{said} ({n} times)"), now=now)
    if gh_keyed[0]:
        log.write("discover", "ok", reason=f"github: requests sent with the key in github.key: {gh_keyed[0]}", n=gh_keyed[0], now=now)
    ctx.refill_report = result
    if result.get("status") not in ("failed", "stopped"):
        said = f"added {result['added']}, skipped {result['skipped']}, rejected {result['rejected']}, blocked {result['blocked']}"
        said += "; the total cap was reached" if result.get("capped") else ""
        said += f"; {notes.left_out} lines left out" if notes.left_out else ""
        noted_day = topicdecay.day_of(now)
        if not discover._counter(ctx.conn, noted_day, NOTED):    # the day's weights, once a day, on the first refill that ends well
            log.write("discover", "ok", reason=log.safe(day_note), now=now)
            discover._bump(ctx.conn, noted_day, NOTED)
        log.write("discover", "ok", reason=said, n=result["added"], now=now)


def make_step(fetch=None, sources=None, call=None, rss_reader=None, openalex_key_path=None, post=None, langsearch_key_path=None, open_store=None, embed=None, github_key_path=None):
    """The step for the `refill` point. `fetch` is `webclient.get` or a stand-in with its signature, `sources` replaces the source modules (tests), `call` is `models.call` or a stand-in, `rss_reader` reads the
    memory of a process group (`crawlfetch.pdf_limit`: with PDFs on and the memory readable, a work whose only text is a PDF is queued, and otherwise rejected for its type)."""
    def step(ctx):
        _run(ctx, fetch or webclient.get, sources, call or models.call, rss_reader, openalex_key_path, post, langsearch_key_path, open_store, embed, github_key_path)
    return step


step = make_step()
