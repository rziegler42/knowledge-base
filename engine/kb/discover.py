"""The refill of the candidate queue of the unattended crawl, and the command that shows what a refill would do
(`docs/specs/population.md`, "Discovery" and "The queue and the seen list").

`fill` is the one function the runner calls to refill the queue. It asks the sources the plan switches on (OpenAlex, arXiv, Wikipedia and,
only if the owner's plan switches them on, GitHub's repository search and a web search engine) for candidates, by the owner's topics and by the citation links of the works already kept,
and puts what they return in the queue through `crawlqueue`: within the plan's caps, in the shares the plan gives, at the pace of each
source. It holds no state of its own beyond what it writes in the queue's `counters` table:

- `source_off:<name>`, by day: a source that refused today is not asked again that day (a day is a UTC day, as OpenAlex's budget is), except that a
  refusal that says `for_day` is False (an OpenAlex 429 that shows budget left) leaves the source alone for the rest of that refill only and writes nothing here;
- `source_off:openalex-walk`, by day: a citation walk refused for an HTTP status other than 401, 403 and 429 ends the walk for the rest of that day and
  leaves OpenAlex's search on (`openalex-walk` is not a name in `SOURCES`, so the search does not read it); every other refusal of the walk is OpenAlex's
  for the day, or for the refill, as above;
- `walked:<work>`, under the day `permanent`: a kept work whose citations have been walked is not walked again;
- `web_search_queries`, by day: the queries made to a search engine today;
- `github_queries` and `github_skipped_queries`, by day: the requests made to GitHub's search today, and those of them it could not read (a
  422, which skips that query and leaves the source on);
- `topic_searches` and `seed_searches`, by day: the UTC day's topic searches that counted, and those of the seed side, for the seed's
  floor (`seed_share`).

Each topic's place in its queries and pages is its cursor (`kb/topiccursor.py`), which the caller keeps in a file of its own.

None of these is a row of `candidates`: discovery inserts `queued`, `blocked` and `rejected: type` rows and changes no row.

The plan is a dictionary of exactly the keys of `PLAN` (a key left out has the spec's default; one that is not in `PLAN` is refused). The
runner's own plan has many more keys: `read_plan` takes these from a plan file and leaves the rest, and the real parser is the runner's."""

import datetime
import fractions
import hashlib
import math
import re
import time
from collections.abc import MutableMapping

from . import (KbError, agenttopics, config, crawlqueries, crawlqueue, crawltopics, models, srcarxiv, srclangsearch, srcopenalex, srcwebsearch,
               srcgithub, srcwikipedia, textutil, topiccursor)

WALK_OFF = "source_off:openalex-walk"       # by day: the citation walk was refused for a status that ends only the walk
WALK_WHOLE_SOURCE = (401, 403, 429)          # statuses of a refusal of the walk that are OpenAlex's for the day (or the refill), as a search's refusal is
SOURCES = ("openalex", "arxiv", "wikipedia", "github", "web_search")  # the order in which a pick asks them
PAGE = 10  # works asked for in one request
MAX_PICKS = 50  # queries made in one refill, whatever the target
PERMANENT = "permanent"
_ASKABLE = re.compile(r"[^\W_]")   # what the sources take as a query: at least one letter or digit
_INT, _SHARE, _SECONDS, _SWITCH, _CHOICE = "int", "share", "seconds", "switch", "choice"
_WORDLIST, _DOMAINS = "words", "domains"     # a list of plain words (apart by spaces in the file) and a list of host names (apart by commas)
# key: (section of the plan file, kind, default, lowest, highest)
PLAN = {
    "queued_total": ("limits", _INT, 20000, 1, 10**6),
    "queued_per_domain": ("limits", _INT, 50, 1, 10**5),
    "site_backlog": ("limits", _INT, 40, 1, 10**5),         # a topic search or a citation walk queues no new row at a site that already holds this many queued rows
    "queue_low": ("limits", _INT, 10, 0, 10**6),
    # the small queue (`docs/specs/crawl-topics.md`, "Serving a request"; plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment A)
    "queue_high": ("limits", _INT, 30, 1, 2000),            # a refill stops when this many rows are queued (one agent search past them may add this many more)
    "max_pages": ("limits", _INT, 5, 1, 100),               # pages of each query before a topic's cursor starts again
    "seed_share": ("agents", _SHARE, 0.2, 0, 1),           # the seed topics' least share of a day's topic searches and fetches
    "queries_per_topic": ("limits", _INT, 3, 1, 10),
    "wander_share": ("sources", _SHARE, 0.2, 0, 1),
    "wander_depth": ("sources", _INT, 2, 0, 10),
    "wander_per_work": ("sources", _INT, 5, 1, 20),
    "openalex": ("sources", _SWITCH, True, None, None),
    "openalex_key": ("sources", _SWITCH, False, None, None),
    "arxiv": ("sources", _SWITCH, True, None, None),
    "wikipedia": ("sources", _SWITCH, True, None, None),
    "web_search": ("sources", _SWITCH, False, None, None),
    "web_search_engine": ("sources", _CHOICE, "duckduckgo", ("duckduckgo", "langsearch"), None),
    "gap_openalex_s": ("sources", _SECONDS, 1, 0, 3600),
    "gap_arxiv_s": ("sources", _SECONDS, 3, 0, 3600),
    "gap_wikipedia_s": ("sources", _SECONDS, 1, 0, 3600),
    "gap_web_search_s": ("sources", _SECONDS, 30, 0, 3600),
    "web_search_per_day": ("sources", _INT, 20, 0, 1000),
    # GitHub's repository search (plan `2026-12-07-find-github-repositories-and-markdown-files-for-a-topic`; the defaults are its
    # increment A's): off unless the owner switches it on, at least 7 seconds apart (GitHub allows 10 searches a minute without a key)
    "github": ("sources", _SWITCH, False, None, None),
    "gap_github_s": ("sources", _SECONDS, 10, 7, 3600),
    "github_per_day": ("sources", _INT, 20, 0, 1000),
    "github_min_stars": ("sources", _INT, 10, 0, srcgithub.MAX_STARS),
    "github_size_factor": ("sources", _SHARE, 2, 1, 20),     # a repository whose `size` is over this many times `repo_max_mb` is skipped
    "github_query_words": ("sources", _INT, 3, srcgithub.MIN_WORDS, srcgithub.MAX_WORDS),
    # web searches aimed at Markdown and text files, with LangSearch only (the same plan, increment E; the words and domains are its
    # increment A's, which found 38 text files in 100 results with both): off by default
    "web_search_markdown_share": ("sources", _SHARE, 0, 0, 1),
    "web_search_markdown_words": ("sources", _WORDLIST, ["markdown", "README"], None, None),
    "web_search_markdown_domains": ("sources", _DOMAINS, ["raw.githubusercontent.com"], None, None),
}
# keys a plan no longer has, each with what took its place: a plan that still names one is refused, so that an old plan is not read as
# if it still held (`docs/specs/crawl-topics.md`; plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment F)
_BOUND = "the bound of agent topics is now a backlog of a few days: backlog_days, start_rate, rate_window_days, max_outstanding, max_per_project, max_live in [agents]"
RETIRED = {
    "agent_topics_per_period": _BOUND,
    "agent_topics_period_days": _BOUND,
    "agent_topics_share": "the seed topics' least share is now seed_share in [agents]; outstanding agent topics are searched first",
    "discover_target": "a refill now stops when queue_high rows are queued (queue_high in [limits])",
}


def retired(key):
    """The refusal of a key the plan no longer has, naming what took its place; None for any other key."""
    why = RETIRED.get(key) if isinstance(key, str) else None
    return None if why is None else f"{key} is no longer a key of the plan: {why}"
_NOW = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_SECTION = re.compile(r"\[([a-z_]+)\]")
_LINE = re.compile(r"([a-z_][a-z0-9_]*)[ \t]*=(.*)")
_NUMBER = re.compile(r"[0-9]{1,9}(?:\.[0-9]{1,15})?")  # bounded, so that no number is a thousand digits that `int` cannot read
_WHOLE = re.compile(r"[0-9]{1,9}")


def _refuse(message):
    return KbError(f"the refill of the queue: {message}")


def _number(value):
    return type(value) in (int, float) and math.isfinite(value)


def normalize_plan(plan):
    """`plan` with the spec's default for each key it leaves out; a key that is not one of the plan's, or a value of the wrong kind or out of
    range, is a refusal."""
    if not isinstance(plan, dict):
        raise _refuse("the plan is a dictionary")
    made = {key: list(spec[2]) if isinstance(spec[2], list) else spec[2] for key, spec in PLAN.items()}   # a default list is never shared
    for key, value in plan.items():
        if retired(key):
            raise _refuse(retired(key))
        spec = PLAN.get(key) if isinstance(key, str) else None
        if spec is None:
            raise _refuse(f"{textutil.literal(key)} is not a key of the plan")
        _, kind, _, low, high = spec
        if kind == _SWITCH:
            good = type(value) is bool
        elif kind == _CHOICE:
            good = isinstance(value, str) and value in low
        elif kind == _INT:
            good = type(value) is int and low <= value <= high
        elif kind in (_WORDLIST, _DOMAINS):
            try:
                value = (srclangsearch.check_words if kind == _WORDLIST else srclangsearch.check_domains)(value)
                good = True
            except KbError:
                good = False
        else:
            good = _number(value) and low <= value <= high
        if not good:
            raise _refuse(f"{key} is not a value that the plan takes")
        made[key] = value
    return made


def read_plan(path):
    """The values of a crawl plan file for the keys of `PLAN`, as `normalize_plan` takes them (a key that the file does not give is not in
    the answer). The file is the spec's form (`[section]` lines and `key = value` lines, a hash starting a comment anywhere in a line); keys
    that this refill does not use are left alone, a key of the plan in another section than its own is refused, and a refusal names the line
    and never quotes it."""
    text = crawltopics.read_text(path, "the crawl plan file")
    made, section, seen, word = {}, None, set(), None  # `word` is what the plan wrote for web_search, in lower case; `seen` holds (section, key): a key may be in two sections, not twice in one
    for number, raw in enumerate(text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n").split("\n"), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        found = _SECTION.fullmatch(line)
        if found:
            section = found.group(1)
            continue
        found = _LINE.fullmatch(line)
        if not found or section is None:
            raise _refuse(f"line {number}: a line is [section] or key = value, under a section")
        key, value = found.group(1), found.group(2).strip()
        if (section, key) in seen:
            raise _refuse(f"line {number}: the key is given twice in the section")
        seen.add((section, key))
        if retired(key):
            raise _refuse(f"line {number}: {retired(key)}")
        spec = PLAN.get(key)
        if spec is None:
            continue
        if spec[0] != section:
            raise _refuse(f"line {number}: this key belongs to the section [{spec[0]}]")
        made[key] = _value(spec, key, value, number)
        if key == "web_search":
            word = value.lower()
        if word == "duckduckgo" and made.get("web_search_engine") == "langsearch" and key in ("web_search", "web_search_engine"):
            raise _refuse(f"line {number}: web_search = duckduckgo names the engine and web_search_engine says langsearch: write web_search = on")
    return made


def parse_list(kind, value):
    """The words (apart by white space) or the domains (apart by commas) that a line of the plan file gives, checked as the plan takes them,
    or a `KbError` that never quotes the line. Both readers of the plan file use it."""
    if kind == _WORDLIST:
        return srclangsearch.check_words(value.split())
    return srclangsearch.check_domains([part.strip() for part in value.split(",")])


def _value(spec, key, value, number):
    _, kind, _, low, _ = spec
    if kind in (_WORDLIST, _DOMAINS):
        try:
            return parse_list(kind, value)
        except KbError:
            raise _refuse(f"line {number}: " + ("the value is 1 to 3 plain words of letters and digits" if kind == _WORDLIST else
                                                "the value is 1 to 10 host names in lower case, apart by commas")) from None
    if kind == _CHOICE:
        if value in low:
            return value
        raise _refuse(f"line {number}: the value is one of: " + ", ".join(low))
    if kind == _SWITCH:
        lower = value.lower()
        if lower == "on" or (key == "web_search" and lower == "duckduckgo"):
            return True
        if lower == "off":
            return False
        raise _refuse(f"line {number}: the value is on or off" + (" (or duckduckgo)" if key == "web_search" else ""))
    if kind == _INT:
        if not _WHOLE.fullmatch(value):
            raise _refuse(f"line {number}: the value is a whole number")
        return int(value)
    if not _NUMBER.fullmatch(value):
        raise _refuse(f"line {number}: the value is a number")
    return float(value) if "." in value else int(value)


def date_of(now):
    """The date of a UTC time written `2026-11-16T10:00:00Z`; any other form is a refusal."""
    if not isinstance(now, str) or not _NOW.fullmatch(now):
        raise _refuse("the time is a UTC time like 2026-11-16T10:00:00Z")
    try:
        return datetime.date.fromisoformat(now[:10])
    except ValueError:
        raise _refuse("the time is not a date") from None


class _Gap:
    """The least time between two requests to one source: `wait()` sleeps for what is left of it."""

    def __init__(self, seconds, clock, sleep):
        self.seconds, self.clock, self.sleep, self.last = seconds, clock, sleep, None

    def wait(self):
        now = self.clock()
        if self.last is not None:
            left = self.seconds - (now - self.last)
            if left > 0:
                self.sleep(min(left, self.seconds))
                now = self.clock()
        self.last = now


def _paced(get, gap):
    def paced(*args, **kw):   # a GET is `(url, headers=, timeout=)` and the POST of a keyed search is `(body)`: what is given is passed on
        gap.wait()
        return get(*args, **kw)

    return paced


def _counter(conn, day, key):
    row = conn.execute("SELECT n FROM counters WHERE day = ? AND key = ?", (day, key)).fetchone()
    return row[0] if row else 0


def _bump(conn, day, key):
    conn.execute("BEGIN IMMEDIATE")
    try:
        conn.execute("INSERT OR IGNORE INTO counters (day, key, n) VALUES (?, ?, 0)", (day, key))
        conn.execute("UPDATE counters SET n = n + 1 WHERE day = ? AND key = ?", (day, key))
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


TOPIC_SEARCHES = "topic_searches"    # the counters of the day in the queue: the UTC day's topic searches that counted,
SEED_SEARCHES = "seed_searches"      # and those of them that went to the seed side, for the seed's floor (`seed_share`)
NEW_TOPIC_SEARCHES = "new_topic_searches"   # the day's searches of topics new since their last search, for `new_topic_cap`
MARKDOWN_SEARCHES = "web_search_markdown"   # the counter of the day: the web searches that were Markdown searches
MAX_REPO_MB = 200   # the plan reader's bound on `repo_max_mb` (`crawlplan`), so that the size bound GitHub is given is always in its range
PAGED = ("openalex", "arxiv", "wikipedia", "github")   # the sources that take a page, each by its documented offset; the web engines do not


def cursor_key(text):
    """The key of a topic's cursor: `agenttopics.key_of` of its text, or, for a text with no letter or digit (whose key is empty), a hash
    of it, so that the cursor file never holds a topic's text."""
    key = agenttopics.key_of(text)
    return key if key else "#" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


def _rows_wanted(plan, queued, stalled):
    """The rows a refill is for: up to `queue_high` queued, or for a stalled queue `queue_high` more whatever is queued; never past
    `queued_total`."""
    room = max(0, plan["queued_total"] - queued)
    return min(plan["queue_high"] if stalled else max(0, plan["queue_high"] - queued), room)


def _slots(rows):
    return min(MAX_PICKS, max(1, math.ceil(rows / PAGE)))


def _seed_turn(plan, searched, seed, agents):
    """Whether the next search is the seed side's: always when no agent topic is outstanding, and otherwise while the day's seed
    searches would be under `seed_share` of the day's topic searches with this one. Decided search by search from the day's counters,
    so that a refill stopped at `queue_high` after one search still gives the seed what the day owes it (the floor is reserved before
    the agents' searches)."""
    return not agents or seed < plan["seed_share"] * (searched + 1) - 1e-9


def _seed_owed(plan, searched, seed, slots, agents):
    """How many of a refill's `slots` searches the seed side will have, for its part of the exploring."""
    if not agents:
        return slots
    return min(slots, max(0, math.ceil(plan["seed_share"] * (searched + slots) - 1e-9) - seed))


def _next(indexes, searches, weight=None):
    """The topic to search next among `indexes`: the one with the fewest searches, or on the seed side the fewest for its weight, ties
    to the first listed (for the outstanding agent topics, the oldest added). So a burst of requests is served in turn: the spec's
    "oldest added first, and among those the least searched" is read as least searched first, ties oldest, because the literal reading
    would give every search to the oldest topic."""
    def rank(position):
        i = indexes[position]
        return (searches(i) if weight is None else fractions.Fraction(searches(i), weight(i)), position)

    return indexes[min(range(len(indexes)), key=rank)]


def _texts(value, name):
    if not isinstance(value, (list, tuple)) or not all(isinstance(t, str) for t in value):
        raise _refuse(f"{name} is a list of topic texts")
    return list(dict.fromkeys(value))


def _since(value):
    if value is None:
        return {}
    if not isinstance(value, dict) or not all(isinstance(k, str) and type(v) is int for k, v in value.items()):
        raise _refuse("since gives each outstanding topic a time in whole seconds")
    # a time out of range (a store written by other means) is taken as none, so that it never stops the seed's refill
    return {k: v if 0 <= v <= topiccursor.MAX_SINCE else 0 for k, v in value.items()}


def _quota_weights(weights, length):
    if weights is None:
        return None
    if (not isinstance(weights, (list, tuple)) or len(weights) != length
            or not all(type(w) is int and w >= 1 for w in weights)):
        raise _refuse("the weights of the quota are one whole number of at least 1 for each seed and agent topic")
    return list(weights)


def _registry(plan):
    """The source modules the plan's choices name: the web engine is the one `web_search_engine` chooses (either gives candidates of the
    source `web-search`)."""
    return {"openalex": srcopenalex, "arxiv": srcarxiv, "wikipedia": srcwikipedia, "github": srcgithub,
            "web_search": srclangsearch if plan["web_search_engine"] == "langsearch" else srcwebsearch}


def _once_down(chat):
    """`chat`, not asked again in this refill after a call that failed (a `KbError`): a model that is down fails each call only after its
    timeout, so the rest of the refill uses what the cache holds and the plain queries (`crawlqueries.make_queries`), as the measure of
    the topics does after a failure (`crawlrefill._settle`). A reply with no readable line is not a failure."""
    down = []

    def asked(prompt):
        if down:
            raise KbError("the query model is not asked again in this refill")
        try:
            return chat(prompt)
        except KbError:
            down.append(True)
            raise

    return asked


def fill(conn, plan, topics, *, now, get, gets=None, chat=None, sources=None, log=None, cache=None, is_blocked=None, canon_address=None, site_of=None,
         arxiv_pacer=None, clock=time.monotonic, sleep=time.sleep, pdfs=False, stalled=None, agent_topics=(), quota_weights=None,
         outstanding=(), since=None, cursor=None, new_topic_cap=None, repo_max_mb=0, site_stopped=None, apart=None):
    """Refill the queue (`docs/specs/crawl-topics.md`, "Serving a request"). A run may make two refills, in this order:

    - for new requests: each outstanding agent topic never searched (`outstanding`, its cursor at no search) gets one search, whatever
      the queue holds, and nothing else; its rows may take the queue past `queue_high`. Not when no source can be asked today,
      nor when the cursors last this run only (`fallback`: every topic would look new at every run). At most `new_topic_cap` of
      these searches are made a UTC day, counted in the queue (`NEW_TOPIC_SEARCHES`), not in the cursor file, so that neither a
      topic renewed as soon as it finishes nor a cursor file reset can force more; past the cap a new topic waits for the refill
      when the queue runs low, and the run notes it once (the security review after increment E);
    - for the queue: when fewer than `queue_low` rows were queued at the start, up to `queue_high` queued; or, when `stalled()` says
      the rows queued cannot be taken (a function of no arguments that the caller gives, asked only when the queue holds `queue_low`
      rows or more, as asking claims a refill: it says `"again"` for a refill after the day's first, any other true value for a first,
      and nothing for none, see `crawlstate.claim_stalled_refill`), `queue_high` rows more. A refill that is `"again"` serves the
      outstanding agent topics as the day's first does, and its searches count in the day's split; it walks citations only when it has
      a seed side (plan `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment B, which replaced the
      seed-only rule of the plan `2026-12-16-keep-the-crawl-fetching-when-one-site-fills-the-queue-and-refuses`). A `queue_low` of nothing means the queue is never refilled. It
      makes at most `ceil(rows / PAGE)` searches (at most `MAX_PICKS`), and the rows end it, except that a refill that has made no counted
      search of an outstanding topic (its new-topic searches included), whose next search is not the seed side's, makes one more for an
      outstanding topic, which stores at most `queue_high` rows past them, and no search after it; a pick that asks no source leaves
      that for the next slot. Each search is the seed side's while the UTC day's seed searches
      would be under `seed_share` of its topic searches, and with no agent topic outstanding, and otherwise the outstanding agent
      topics' (the least searched first, ties to the oldest added). The seed side is the seed topics and the agent topics that are
      not outstanding, the fewest searches for their weight first (the day's decayed weights `quota_weights` when given; a row keeps
      its topic's own weight). Exploring by citation takes `wander_share` of the seed side's part of the rows, from the citation links
      of kept works (at most `wander_part // wander_per_work` kept works, never one twice).

    A topic search, for the seed side or for an outstanding agent topic, and a citation walk, queue no row at a site that already holds
    `site_backlog` queued rows, or for which `site_stopped(domain)` says the site is stopped for the day (a function the caller gives, as
    it reads the plan's day). Such a row is not recorded, so it can be found again, and a kept work with such a row is walked again. A
    search that queued no row and held at least one leaves its topic's streak towards unserved as it was (plan
    `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment A).

    A search asks a topic's next query, on its next page, by the topic's cursor (`cursor`, as `topiccursor` keeps it; in memory for
    this refill when none is given), of each source that is on in the order OpenAlex, arXiv, Wikipedia, and a web engine only on a
    first page. It counts, and moves the cursor on, only when a source answered and the queue did not reach `queued_total`; a query
    with no letter or digit moves the cursor on and counts for nothing. `since` gives each outstanding agent topic the time it last
    became outstanding: a cursor that holds another starts again (a topic renewed after it finished, or added again). A source that
    refuses (`srcopenalex.SourceRefused`) is off for the rest of the day, or for the rest of this refill when the refusal says so
    (`for_day` is False), and the others go on; a refusal of the citation walk for an HTTP status other than 401, 403 and 429 ends only the
    walk for the rest of the day (`WALK_OFF`), and OpenAlex's search goes on.

    `conn` is a `crawlqueue` connection; `plan` the dictionary of `PLAN`; `topics` what `crawltopics.read_topics` gives; `now` a UTC time
    (`2026-11-16T10:00:00Z`; its date is the day); `get(url, headers=None, timeout=None) -> (status, headers, body)` the shared web client.
    `chat(prompt)` is the model of `crawlqueries` (none: the queries are the topic's own) and `cache` the dictionary it keeps its answers in
    (the caller keeps it between runs, in the index root, mode 600). `sources` replaces the source modules (a dictionary of name to an
    object with `search`, and with `wander` for openalex); `log(step, outcome, **fields)` is called for each request and each row, with the
    steps `discover`, `enqueue` and `block`, and no query is ever in a line. `is_blocked(address)` is the owner's blacklist and the public
    lists: it gives a reason (`owner` or `list:<name>`) for an address that is off limits, which is then recorded as `blocked` and not
    queued. `canon_address` and `site_of` are `webaddr`'s, by default. `arxiv_pacer` is the pause of arXiv, which the runner shares with its
    `capture-arxiv`; without one a pacer of the plan's gap (never under three seconds) is made for this refill. `clock` and `sleep` keep
    the gaps between requests to each source. `repo_max_mb` is the plan's largest repository archive: GitHub is asked only when it is
    over 0, with the size bound `github_size_factor` times it; a query GitHub cannot read (`srcgithub.QuerySkipped`) is counted and
    skipped, and the repositories under its floors are noted by reason (`github_floor` in the answer). Returns a dictionary of the counts."""
    plan = normalize_plan(plan)
    day = date_of(now)
    key_day = day.isoformat()
    agent_topics = list(crawltopics._checked(agent_topics))   # `(topic, weight, section)`, as the seed's; the caller reads them from the store
    every = list(topics) + agent_topics     # the seed topics, then the agent topics: the picks index this list
    quota_weights = _quota_weights(quota_weights, len(every))   # the day's decayed weights: the quota only; a row keeps the topic's own weight
    checks = {"get": get, "clock": clock, "sleep": sleep}
    for name, function in list(checks.items()) + [("chat", chat), ("log", log), ("is_blocked", is_blocked)]:
        if function is not None and not callable(function):
            raise _refuse(f"{name} is a function")
        if function is None and name in checks:
            raise _refuse(f"{name} is a function")
    if chat is not None:
        chat = _once_down(chat)
    if cache is None:
        cache = {}
    if not isinstance(cache, MutableMapping):
        raise _refuse("the cache is a dictionary that can be written")
    if arxiv_pacer is not None and not callable(getattr(arxiv_pacer, "wait", None)):
        raise _refuse("the pacer of arXiv has a wait")
    outstanding, since = _texts(outstanding, "outstanding"), _since(since)
    if cursor is None:
        cursor = topiccursor.Memory(queries_per_topic=plan["queries_per_topic"], max_pages=plan["max_pages"])
    if not all(callable(getattr(cursor, m, None)) for m in ("get", "advance", "skip", "restart", "seek")):
        raise _refuse("the cursor has a get, an advance, a skip, a restart and a seek")
    if type(repo_max_mb) is not int or not 0 <= repo_max_mb <= MAX_REPO_MB:
        raise _refuse(f"repo_max_mb is a whole number of megabytes from 0 to {MAX_REPO_MB}")
    registry = _registry(plan)
    if sources is not None:
        if not isinstance(sources, dict) or not set(sources) <= set(SOURCES):
            raise _refuse("sources is a dictionary of source names to the objects that ask them")
        registry.update(sources)
    for name, source in registry.items():
        if not callable(getattr(source, "search", None)) or (name == "openalex" and not callable(getattr(source, "wander", None))):
            raise _refuse(f"the source {name} has a search" + (" and a wander" if name == "openalex" else ""))

    def note(step, outcome, **fields):
        if log is not None:
            log(step, outcome, **fields)

    result = {"added": 0, "skipped": 0, "rejected": 0, "blocked": 0, "capped": False, "requests": {}, "refused": {}, "walked": 0,
              "refills": [], "searches": 0, "github_floor": {}, "github_skipped_queries": 0,
              "markdown": {"searches": 0, "queued": 0, "dropped": 0}}
    from . import crawlstate                      # here: `crawlstate` reads the plan's keys, which are built from this module's
    def not_own():          # the rows a request set apart (`crawlstate.set_apart`) are not the crawl's own; without `apart`, those queued for a request
        return crawlstate.made_queued(conn) if apart is None else crawlstate.queued_apart(conn, apart)

    queued = crawlqueue.counts(conn)["queued"] - not_own()
    limits = {"queued_total": plan["queued_total"], "queued_per_domain": plan["queued_per_domain"]}
    pass_through = {"canon_address": canon_address, "site_of": site_of, "now": now}
    off = {name for name in SOURCES if _counter(conn, key_day, f"source_off:{name}")}
    asking = [name for name in SOURCES if plan[name] and name in registry and (name != "github" or repo_max_mb > 0)]
    keys = [cursor_key(t[0]) for t in every]
    agent_at = {t[0]: len(topics) + i for i, t in enumerate(agent_topics)}
    out = [agent_at[t] for t in outstanding if t in agent_at]
    side = [i for i in range(len(every)) if i not in set(out)]          # the seed topics, then the agent topics not outstanding
    for i in out:                                                       # a topic outstanding again after it finished starts again
        if cursor.get(keys[i])["since"] != since.get(every[i][0], 0):
            cursor.restart(keys[i], since=since.get(every[i][0], 0))
    can_ask = any(name not in off for name in asking)
    kept = not getattr(cursor, "fallback", False)      # cursors that last this run only would make every run's topics look new
    fresh = [i for i in out if cursor.get(keys[i])["searches"] == 0] if can_ask and kept else []
    if fresh and new_topic_cap is not None:
        room = max(0, new_topic_cap - _counter(conn, key_day, NEW_TOPIC_SEARCHES))
        if len(fresh) > room:
            note("discover", "skipped", reason=f"the day's cap of {new_topic_cap} new-topic searches is reached: "
                 f"{len(fresh) - room} new topics wait for the refill when the queue runs low")
            fresh = fresh[:room]
    low = queued < plan["queue_low"]
    claim = stalled() if not low and plan["queue_low"] > 0 and stalled is not None else None
    stalled_now = bool(claim)
    served = out      # the outstanding topics this refill's queue part may search: every refill's, a later stalled one's too (plan
    #                   `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment B)
    if not (fresh or low or stalled_now):
        note("discover", "skipped", reason="the queue holds enough")
        return result
    for name in SOURCES:
        if plan[name] and name in off:
            note("discover", "skipped", source=name, reason="the source is off for the day")
    if plan["github"] and repo_max_mb == 0:
        note("discover", "skipped", source="github", reason="repo_max_mb is 0, so no repository can be taken")
    gaps = {name: _Gap(plan[f"gap_{name}_s"], clock, sleep) for name in ("openalex", "wikipedia", "github", "web_search")}
    paced = {name: _paced((gets or {}).get(name) or get, gap) for name, gap in gaps.items()}  # a source may have a `get` of its own (OpenAlex with the owner's key); none or no entry is the shared one
    state = {"topic": 0, "pacer": arxiv_pacer}

    def held_back(domain, waiting):
        return waiting >= plan["site_backlog"] or (site_stopped is not None and bool(site_stopped(domain)))

    def put(kind, row):
        state["held"] = False
        address = row["address"]
        reason = is_blocked(address) if is_blocked is not None else None
        if reason is not None:
            code = crawlqueue.insert_blocked(conn, row, reason, **pass_through)
            if code == "blocked":
                result["blocked"] += 1
                note("block", "blocked", candidate=address, reason=reason)
            else:
                result["skipped"] += 1
                note("block", "skipped", candidate=address, reason=code)
            return True
        if kind == "rejected":
            code = crawlqueue.insert_rejected(conn, row, "type", **pass_through)
            if code == "rejected":
                result["rejected"] += 1
                note("enqueue", "rejected", candidate=address, reason="type")
            else:
                result["skipped"] += 1
                note("enqueue", "skipped", candidate=address, reason=code)
            return True
        code = crawlqueue.enqueue(conn, row, limits=limits, hold=held_back, **pass_through)
        state["held"] = code == "held"
        if code == "held":
            result["skipped"] += 1
            state["held_rows"] = state.get("held_rows", 0) + 1     # one line for the refill, below: a stuck site can be most of what is found
        elif code == "queued":
            result["added"] += 1
            state["topic"] += 1 if row.get("topic") is not None else 0
            note("enqueue", "ok", candidate=address)
        elif code == "capped" and crawlqueue.counts(conn)["queued"] >= plan["queued_total"]:
            result["capped"] = True  # the queue is full: nothing more is asked of anyone, and this row is not taken
            result["skipped"] += 1
            note("enqueue", "skipped", candidate=address, reason="capped")
            return False
        elif code == "capped":
            result["skipped"] += 1  # the registrable domain is at its cap: this row is left, and other sources and domains go on
            note("enqueue", "skipped", candidate=address, reason="domain cap")
        else:
            result["skipped"] += 1
            note("enqueue", "skipped", candidate=address, reason=code)
        return True

    def store(found, topic=None, weight=None, stop=lambda: False):
        """Put the rows of `found` in the queue until the queue is full or `stop()` (which is about rows that are queued: a row that is
        rejected for its type takes no room, and is recorded whatever the target); the `found_from` of each row that was left is the answer."""
        left = set()
        groups = (("candidate", found["candidates"] + found["rejected"]),) if pdfs else (("candidate", found["candidates"]), ("rejected", found["rejected"]))        # with PDFs on, a work whose only text is a PDF is a candidate
        for kind, rows in groups:
            for row in rows:
                if result["capped"] or (kind == "candidate" and stop()) or not put(
                        kind, dict(row, topic=topic, weight=weight) if topic is not None else dict(row)) or state["held"]:
                    left.add(row.get("found_from"))
        return left

    def refused(name, error):
        result["refused"][name] = error.reason
        off.add(name)
        if error.for_day is not False:  # a refusal for this refill only (a 429 with budget left) is not written for the day: the next refill asks again
            _bump(conn, key_day, f"source_off:{name}")
        note("discover", "refused", source=name, reason=error.reason)

    def ask(name, query, page=1):
        more = {"page": page} if page > 1 else {}   # the first page is asked as before
        source = registry[name]
        if name == "web_search":
            asked = _counter(conn, key_day, "web_search_queries")
            if asked >= plan["web_search_per_day"]:
                note("discover", "skipped", source=name, reason="the daily number of queries is reached")
                return None
            # a Markdown search (LangSearch only) while the day's Markdown searches, with this one, stay within the share of its
            # searches with this one: so, below a share of 1, an ordinary search comes first, and the share holds over the day whatever the refills
            if (plan["web_search_engine"] == "langsearch" and plan["web_search_markdown_share"] > 0
                    and _counter(conn, key_day, MARKDOWN_SEARCHES) + 1 <= plan["web_search_markdown_share"] * (asked + 1) + 1e-9):
                more = {"extra_words": plan["web_search_markdown_words"], "domains": plan["web_search_markdown_domains"],
                        "suffixes": srclangsearch.TEXT_SUFFIXES}
                _bump(conn, key_day, MARKDOWN_SEARCHES)
                result["markdown"]["searches"] += 1
            _bump(conn, key_day, "web_search_queries")
        if name == "github":
            if not srcgithub.words_of(query, plan["github_query_words"]):   # GitHub would be sent nothing: no request, no count
                note("discover", "skipped", source=name, reason="a query with no word for GitHub")
                state["skipped_query"] = True
                return None
            if _counter(conn, key_day, "github_queries") >= plan["github_per_day"]:
                note("discover", "skipped", source=name, reason="the daily number of queries is reached")
                return None
            _bump(conn, key_day, "github_queries")
        result["requests"][name] = result["requests"].get(name, 0) + 1
        try:
            if name == "github":
                found = source.search(query, paced[name], PAGE, page, min_stars=plan["github_min_stars"],
                                      max_size_kb=int(plan["github_size_factor"] * repo_max_mb * 1024), words=plan["github_query_words"])
            elif name == "arxiv":
                if state["pacer"] is None:
                    state["pacer"] = srcarxiv.Pacer(max(srcarxiv.MIN_GAP, plan["gap_arxiv_s"]), clock=clock, sleep=sleep)
                found = source.search(query, get, PAGE, state["pacer"], **more)
            else:
                found = source.search(query, paced[name], PAGE, **more)
        except srcopenalex.SourceRefused as error:
            refused(name, error)
            return None
        except srcgithub.QuerySkipped:
            _bump(conn, key_day, "github_skipped_queries")
            result["github_skipped_queries"] += 1
            note("discover", "skipped", source=name, reason="GitHub could not read the query")
            state["skipped_query"] = True
            return None
        note("discover", "ok", source=name, n=len(found["candidates"]) + len(found["rejected"]))
        for why, n in (found.get("skipped") or {}).items() if name == "github" else ():
            result["github_floor"][why] = result["github_floor"].get(why, 0) + n
        if name == "web_search" and "suffixes" in more:
            state["markdown_ask"] = True          # its rows the queue takes are counted by `search`, after `store`
            dropped = found.get("dropped")
            result["markdown"]["dropped"] += dropped if type(dropped) is int and dropped >= 0 else 0
        return found

    state["searched"], state["seed"] = _counter(conn, key_day, TOPIC_SEARCHES), _counter(conn, key_day, SEED_SEARCHES)
    queries = {}

    def search(index, seed_side, stop):
        """One search of a topic by its cursor, counted when a source answered and the queue did not become full."""
        topic, weight, _ = every[index]
        key = keys[index]
        live = [name for name in asking if name not in off]
        pages = plan["max_pages"] if any(name in PAGED for name in live) else 1
        if index not in queries:
            queries[index] = crawlqueries.make_queries(topic, plan["queries_per_topic"], chat, cache, crawlqueries.PROMPT_VERSION)
        made = len(queries[index])          # a model may give fewer queries than the plan asks: the cursor goes round those made
        place = cursor.get(key)
        at, page = place["query"], (place["page"] if place["page"] <= pages else 1)
        if at >= made:                      # a place past the queries made goes on from the next page, never the same one again
            at, page = 0, (page + 1 if page < pages else 1)
        if (at, page) != (place["query"], place["page"]):
            cursor.seek(key, query=at, page=page)
        query = queries[index][at]
        if not _ASKABLE.search(query):   # every source refuses a query with no letter or digit, and that refusal would end the refill
            note("discover", "skipped", reason="a query with no letter or digit")
            cursor.skip(key, pages=pages, queries=made)
            return
        before, held_before, answered = state["topic"], state.get("held_rows", 0), False
        state["skipped_query"] = False
        for name in live:
            if name in off or (page > 1 and name not in PAGED):
                continue
            if result["capped"] or stop():
                break
            state["markdown_ask"], added = False, result["added"]
            found = ask(name, query, page)
            if found is not None:
                answered = True
                store(found, topic, weight, stop=stop)
                if state["markdown_ask"]:         # the rows a Markdown search put in the queue, not those it found
                    result["markdown"]["queued"] += result["added"] - added
        if not answered and state["skipped_query"] and not result["capped"]:
            # a query that no source answered because GitHub could not use it (a 422, or no word for it) moves the cursor on and counts
            # for nothing, as a query with no letter or digit does, so that the same query is not sent again
            cursor.skip(key, pages=pages, queries=made)
            return
        if not answered or result["capped"]:
            return
        # a search that queued no row and held a new one at a stuck site leaves the streak towards unserved as it was (plan
        # `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment A): a held row is always a new one
        new_rows = True if state["topic"] > before else (topiccursor.HELD if state.get("held_rows", 0) > held_before else False)
        cursor.advance(key, new_rows=new_rows, pages=pages, queries=made)
        result["searches"] += 1
        if not seed_side:
            state["agent_searches"] = state.get("agent_searches", 0) + 1     # a counted search of an outstanding topic in this refill
        _bump(conn, key_day, TOPIC_SEARCHES)
        state["searched"] += 1
        if seed_side:
            _bump(conn, key_day, SEED_SEARCHES)
            state["seed"] += 1

    def searches_of(i):
        return cursor.get(keys[i])["searches"]

    def weight_of(i):
        return quota_weights[i] if quota_weights is not None else every[i][1]

    if fresh:
        result["refills"].append("new topics")
        for index in fresh:
            if result["capped"] or not any(name not in off for name in asking):
                break
            # counted when the search was asked of at least one source (`crawl-topics.md`, "What counts as a search"), answered or not,
            # so that a source refusing for the refill only does not let a new topic be asked again at every run
            before = sum(result["requests"].values())
            search(index, False, lambda: False)
            if sum(result["requests"].values()) > before and not result["capped"]:   # one ended by `queued_total` counts for nothing
                _bump(conn, key_day, NEW_TOPIC_SEARCHES)

    later = claim == "again"      # a stalled refill after the day's first: it walks citations only with a seed side
    wander_part = 0
    if (low or stalled_now) and not result["capped"]:
        rows = _rows_wanted(plan, crawlqueue.counts(conn)["queued"] - not_own(), stalled_now)
        if rows:
            result["refills"].append("stalled" if stalled_now else "low")
            slots = _slots(rows)
            wander_part = int(rows * plan["wander_share"] * _seed_owed(plan, state["searched"], state["seed"], slots, served) / slots)
            topic_rows, start = rows - wander_part, state["topic"]
            stop = lambda: state["topic"] - start >= topic_rows   # noqa: E731
            for _ in range(slots):
                if not every or result["capped"] or not any(name not in off for name in asking):
                    break
                if not served and not side:
                    break
                seed_side = (_seed_turn(plan, state["searched"], state["seed"], served) and bool(side)) or not served
                if stop():
                    # the rows do not end a refill that has made no counted search of an outstanding topic (new-topic searches
                    # included) while the next search is not the seed side's: it makes one, which stores at most `queue_high` rows
                    # more, and no search starts after it; a pick that asks no source leaves this unmet for the next slot (plan
                    # `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment B)
                    if seed_side or state.get("agent_searches", 0) or not topic_rows:   # no topic rows: the walk has them all, as before
                        break
                    past, more = state["topic"], plan["queue_high"]
                    search(_next(served, searches_of), False, lambda: state["topic"] - past >= more)
                    continue
                if seed_side:
                    search(_next(side, searches_of, weight_of), True, stop)
                else:
                    search(_next(served, searches_of), False, stop)

    walk_off = _counter(conn, key_day, WALK_OFF)
    if wander_part and (side or not later) and plan["openalex"] and "openalex" not in off and not result["capped"] and walk_off:
        note("discover", "skipped", source="openalex", reason="the walk is off for the day")
    elif wander_part and (side or not later) and plan["openalex"] and "openalex" not in off and not result["capped"]:
        kept = crawlqueue.kept_sources(conn, "openalex", plan["wander_depth"])
        fresh, listed = [], set()
        for work in kept:  # a work is listed once, and only if its citations have not been walked
            if work[0] not in listed and not _counter(conn, PERMANENT, "walked:" + work[0][len("openalex:"):]):
                fresh.append(work)
                listed.add(work[0])
        chosen = fresh[: max(1, wander_part // plan["wander_per_work"])]
        if chosen:
            result["requests"]["openalex"] = result["requests"].get("openalex", 0) + 1
            before = result["added"]
            full = lambda: result["added"] - before >= wander_part  # noqa: E731  the walk takes its share and no more: the rest is left
            try:
                found = registry["openalex"].wander(chosen, paced["openalex"], plan["wander_per_work"], plan["wander_depth"],
                                                    seen={k[0] for k in kept})
            except srcopenalex.SourceRefused as error:
                if error.for_day is not False and error.status is not None and error.status not in WALK_WHOLE_SOURCE:
                    # a refusal of the walk for an HTTP status (the 400 of a request the walk built, a 5xx) ends the walk for the day and not the search; a refusal
                    # with no status (one about the key, a request that failed, an answer that is not what was expected) and a 401, 403 or 429 are OpenAlex's, as before
                    _bump(conn, key_day, WALK_OFF)      # first, so that the walk's end is recorded whatever happens to the rows found before it
                    result["refused"]["openalex"] = "walk: " + error.reason
                    note("discover", "refused", source="openalex", reason="walk: " + error.reason)
                else:
                    refused("openalex", error)  # first, so that a refusal is recorded whatever happens to the rows found before it
                store(error.partial, stop=full)
            else:
                note("discover", "ok", source="openalex", n=len(found["candidates"]) + len(found["rejected"]))
                left = store(found, stop=full)
                for source_id, _ in chosen:
                    if source_id not in left:  # a work that has rows left over (its share or the queue was full) is walked again
                        _bump(conn, PERMANENT, "walked:" + source_id[len("openalex:"):])
                        result["walked"] += 1
    if state.get("held_rows"):
        note("discover", "ok", reason="site held back", n=state["held_rows"])    # `ok`: the skipped lines of a busy refill reach the run log's cap
    for why, n in sorted(result["github_floor"].items()):     # one line a reason for the refill, so that the cap on noisy lines leaves none out
        note("discover", "ok", source="github", reason=f"below the floor: {why}", n=n)
    if result["markdown"]["searches"]:                         # the refill's Markdown searches, in three lines
        note("discover", "ok", source="web_search", reason="markdown searches", n=result["markdown"]["searches"])
        note("discover", "ok", source="web_search", reason="markdown search queued", n=result["markdown"]["queued"])
        note("discover", "ok", source="web_search", reason="markdown search dropped, not a text file", n=result["markdown"]["dropped"])
    result["off"] = sorted(off)
    return result


def _model_state(load_config):
    """Whether the config sets a chat model for `crawl-query`: no call is made and no entry, server or model is named."""
    none = {"configured": False, "would_call": False, "calls": 0}
    try:
        cfg = load_config()
    except KbError:
        return dict(none, why="there is no config that sets crawl-query")
    if cfg.get("models_on") is not True:
        return dict(none, why="model work is off in the config")
    try:
        name = models.optional(cfg, "crawl-query")
    except KbError as error:
        return dict(none, why="the config does not say: " + textutil.clean(str(error), 160))
    if name is None:
        return dict(none, why="tasks.crawl-query is not set in the config")
    return {"configured": True, "would_call": True, "calls": 0, "why": "tasks.crawl-query names a chat entry"}


def _check_order(plan, topics, agent_topics, outstanding, made=None):
    """The searches of a run from an empty queue, every cursor fresh and the day's counters at nothing, as `fill` would order them if
    every search counted: `[(index, query index, page), ...]`, the indexes into the seed topics followed by the agent topics. `made`
    gives the number of queries a topic has, by its index, when it is known (no model is called): the cursor goes round those and then
    to the next page, as `fill` does; when it is None, the plan's `queries_per_topic` stands for it.

    It takes every slot, as a run whose searches each stay under the refill's rows would. `fill`'s one agent search past the rows
    (plan `2027-01-01-search-outstanding-agent-topics-again-in-every-stalled-refill`, increment B) changes nothing here: it is made in
    a slot of the refill, and only when the refill has made no search of an outstanding topic, while from a fresh cursor every
    outstanding topic is new and searched first."""
    every = list(topics) + list(agent_topics)
    cursor = topiccursor.Memory(queries_per_topic=plan["queries_per_topic"], max_pages=plan["max_pages"])
    keys = [cursor_key(t[0]) for t in every]
    agent_at = {t[0]: len(topics) + i for i, t in enumerate(agent_topics)}
    out = [agent_at[t] for t in dict.fromkeys(outstanding) if t in agent_at]
    side = [i for i in range(len(every)) if i not in set(out)]
    pages = plan["max_pages"] if any(plan[name] for name in PAGED) else 1
    order, counts = [], {"searched": 0, "seed": 0}

    def take(index, seed_side):
        place = cursor.get(keys[index])
        order.append((index, place["query"], place["page"]))
        cursor.advance(keys[index], new_rows=True, pages=pages, queries=made(index) if made is not None else None)
        counts["searched"] += 1
        counts["seed"] += 1 if seed_side else 0

    for index in out:                                       # every outstanding topic is new to a fresh cursor
        take(index, False)
    rows = _rows_wanted(plan, 0, False)
    if every and rows:
        for _ in range(_slots(rows)):
            seed_side = (_seed_turn(plan, counts["searched"], counts["seed"], out) and bool(side)) or not out
            take(_next(side, lambda i: cursor.get(keys[i])["searches"], lambda i: every[i][1]) if seed_side
                 else _next(out, lambda i: cursor.get(keys[i])["searches"]), seed_side)
    return order, rows, counts


def check(plan_path, topics_path, *, now=None, load_config=config.load, agent=None):
    """What a run would send from an empty queue, from a plan file and a topics file, and nothing sent and nothing written: no request
    is made, no model is called, the queue and the cursor file are not opened (so how many rows are queued, where each topic's cursor
    stands, the day's searches so far, and which kept works there are to walk, are not known: every cursor is taken as fresh, so each
    outstanding agent topic is shown as new) and no cache is kept. The queries are shown when no model would make them."""
    plan = normalize_plan(read_plan(plan_path))
    topics = crawltopics.read_topics(topics_path)
    moment = now or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    day = date_of(moment)
    agent = agent or {"topics": [], "outstanding": [], "dropped": [], "unusable": None}
    agent_topics = list(agent["topics"])
    every = list(topics) + agent_topics
    model = _model_state(load_config)
    made = {}

    def made_of(index):        # the plain queries a topic has with no model, made once
        if index not in made:
            made[index] = crawlqueries.make_queries(every[index][0], plan["queries_per_topic"], None, {}, crawlqueries.PROMPT_VERSION)
        return len(made[index])

    order, rows, counts = _check_order(plan, topics, agent_topics, agent.get("outstanding", []),
                                       made=None if model["would_call"] else made_of)
    if model["would_call"]:
        model["calls"] = len({i for i, _, _ in order})
        queries = None
    else:
        queries = [made[index][query] for index, query, _page in order]
    shown = {}
    for name in SOURCES:
        asked = [n for n, (_, _, page) in enumerate(order) if plan[name] and (page == 1 or name in PAGED)]
        if name == "web_search":
            asked = asked[:plan["web_search_per_day"]]  # a day's queries to a search engine are at most the plan's number
        if name == "github":
            asked = asked[:plan["github_per_day"]]
        sent = [queries[n] for n in asked] if queries is not None else None
        if name == "github" and sent is not None:   # what GitHub is sent: the first content words of each query
            sent = [" ".join(srcgithub.words_of(q, plan["github_query_words"])) for q in sent]
        shown[name] = {"on": plan[name], "requests": len(asked), "gap_s": plan[f"gap_{name}_s"], "queries": sent}
        if name == "web_search":
            shown[name]["markdown"] = ({"share": plan["web_search_markdown_share"], "words": plan["web_search_markdown_words"],
                                        "domains": plan["web_search_markdown_domains"]} if plan["web_search_engine"] == "langsearch" else None)
        if name == "github":
            shown[name].update(min_stars=plan["github_min_stars"], size_factor=plan["github_size_factor"], query_words=plan["github_query_words"],
                               note="the size bound is github_size_factor times repo_max_mb, which this check does not read; GitHub is asked only when it is over 0")
    out = len([t for t in dict.fromkeys(agent.get("outstanding", [])) if t in {a[0] for a in agent_topics}])
    slots = len(order) - out
    wander_part = int(rows * plan["wander_share"] * _seed_owed(plan, out, 0, slots, out) / slots) if slots else 0
    works = max(1, wander_part // plan["wander_per_work"]) if wander_part and plan["openalex"] else 0
    shown_agents = {"used": [t[0] for t in agent_topics], "outstanding": out, "dropped": len(agent["dropped"]), "unusable": agent["unusable"],
                    "seed_share": plan["seed_share"], "picks": sum(1 for i, _, _ in order if i >= len(topics)), "seed_picks": counts["seed"]}
    return {"check": True, "day": day.isoformat(), "plan": plan, "topics": len(topics), "agent_topics": shown_agents, "picks": len(order), "model": model,
            "sources": shown, "rows": rows,
            "wander": {"on": bool(works), "rows": wander_part, "kept_works_at_most": works, "requests_per_kept_work": 3,
                       "per_work": plan["wander_per_work"], "depth": plan["wander_depth"],
                       "note": "the queue is not read here, so the kept works to walk from are not known"},
            "sends": "nothing", "writes": "nothing"}
