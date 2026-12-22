"""The search queries of the unattended crawl, made from a topic (`docs/specs/population.md`, "Discovery").

The model sees one fixed text that holds the topic and a number and nothing else: the text of a fetched page is never used to make a
query. What it answers is untrusted: it is read by a strict reader that keeps a line only if it is a short plain query, and anything
it cannot read gives the plain queries made from the topic alone. The model is a function given by the caller (`chat(prompt) -> text`),
so that the work of the optional task `crawl-query` is not tied to a server here."""

import re
import unicodedata
from collections.abc import MutableMapping

from . import KbError, agenttopics, textutil

PROMPT_VERSION = "crawl-query-1"  # changes with the text below, so that the cache of a topic is asked again
MAX_QUERIES = 10
MAX_REPLY = 4096
_PROMPT = (
    "You help a librarian search the web for books, papers and reference articles.\n"
    "Topic: {topic}\n"
    "Write {n} short web search queries of 3 to 12 words each that would find substantial books, papers or reference articles on this "
    "topic, each from a different angle.\n"
    "Answer with one query on each line, with no numbering, no quotation marks, no comment and no other text.\n")
QUESTION_VERSION = "crawl-question-1"   # the test questions' own: their cache is never the queries'
UNREADABLE_VERSION = "crawl-question-unreadable-1"   # the day a topic's questions had no readable line: never read as questions
_DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_QUESTION_PROMPT = (
    "You help a librarian check whether a library covers a topic.\n"
    "Topic: {topic}\n"
    "Write {n} short questions of 3 to 12 words each that together cover the main parts of this topic, each a question that a good "
    "book or paper on the topic would answer.\n"
    "Answer with one question on each line, with no numbering, no quotation marks, no comment and no other text.\n")
_MARKS = " -+/&.,:'()"
_QUOTES = "\"'\u201c\u201d\u2018\u2019\u00ab\u00bb"
_NUMBERING = re.compile(r"(?:[0-9]{1,2}[.)]|[-*\u2022\u2013])\s+")
_VERSION = re.compile(r"[a-z0-9][a-z0-9.-]{0,39}")
_FALLBACK_VARIANTS = (" survey", " introduction")


def _refuse(message):
    return KbError(f"the crawl queries: {message}")


def _topic(topic):
    if not isinstance(topic, str) or not 1 <= len(topic) <= 300 or textutil.clean(topic, len(topic)) != topic:
        raise _refuse("a topic is a clean text of 1 to 300 characters")  # as the topics file reader takes it: `AI` and `Go` are topics
    return topic


def _number(n):
    if type(n) is not int or not 1 <= n <= MAX_QUERIES:
        raise _refuse(f"the number of queries is a whole number from 1 to {MAX_QUERIES}")
    return n


def build_prompt(topic, n):
    """The one text the model is given for a topic: fixed words, the topic and the number."""
    return _PROMPT.format(topic=_topic(topic), n=_number(n))


def _plain(query):
    """Whether `query` is, exactly as it stands, a query this module would keep."""
    if not isinstance(query, str) or not 3 <= len(query) <= 120 or textutil.clean(query, len(query)) != query:
        return False
    if len(query.split()) > 12 or query.endswith(":") or re.search(r"://|\bwww\.", query, re.I):
        return False
    for word in query.split():  # a search source reads `-word`, `+word` and `field:word` as syntax: a query is free text
        if (len(word) > 1 and word[0] in "-+") or ":" in word[:-1]:
            return False
    if not all(c.isalnum() or c in _MARKS for c in query):
        return False
    try:
        agenttopics.check_topic(query)   # the checks of an agent topic: no address, path, e-mail address or key goes out from a model or a cache
    except KbError:
        return False
    return True


def _key(query):
    return " ".join(query.split()).casefold()


def _read(reply, n, questions=False):
    """The queries in a model's reply, at most `n`, or None when there is none: one to a line, numbering and quotation marks taken
    off, hidden characters removed. A line is dropped, not repaired, if it is not a plain query."""
    if not isinstance(reply, str) or len(reply) > MAX_REPLY:
        return None
    made, seen = [], set()
    for line in re.split(r"\r\n|\r|\n", reply):
        line = line.strip()
        if any(unicodedata.category(c) == "Cc" and c != "\t" for c in line):
            continue
        numbering = _NUMBERING.match(line)  # at the start of the line only
        line = line[numbering.end():].strip() if numbering else line
        if len(line) >= 2 and line[0] in _QUOTES and line[-1] in _QUOTES:
            line = line[1:-1].strip()
        if questions:
            line = line.rstrip("?").rstrip()     # a question's mark is not a query's: the checks are the same otherwise
        line = textutil.clean(line, MAX_REPLY)
        if _plain(line) and _key(line) not in seen:
            seen.add(_key(line))
            made.append(line)
            if len(made) == n:
                break
    return made or None


def _cut(text, limit):
    """`text` of at most `limit` characters, cut at a word when it has a space to cut at."""
    if len(text) <= limit:
        return text
    head = text[:limit]
    if text[limit] != " " and " " in head:
        head = head[: head.rindex(" ")]
    return head.rstrip()


def _fallback(topic, n):
    """The queries made without a model: the topic and one or two plain variants of it, each a query of at most 120 characters. The
    topic goes out as written (a `C#` stays `C#`), not through the reader that a model's line must pass: it is the owner's own text, or
    an agent's that `agenttopics.check_topic` passed when it was stored and again when the crawl read it. A source must put every query
    in its address as free text."""
    base = _cut(topic, 120)
    return ([base] + [_cut(base, 120 - len(v)) + v for v in _FALLBACK_VARIANTS])[:n]


def _cached(value, n):
    if not isinstance(value, list) or not 1 <= len(value) <= n or not all(_plain(q) for q in value):
        return None
    return value if len({_key(q) for q in value}) == len(value) else None


def make_queries(topic, n, chat, cache, prompt_version):
    """At most `n` search queries for a topic. `cache` is a dictionary (the caller keeps it between runs): the same topic, number and
    prompt version are served from it, read again before they are trusted, and the model is not asked again. `chat` is a function
    from the prompt to the model's reply, or None: with none, or when the model is down (a `KbError`), or when its reply holds no
    readable line, the answer is the plain queries made from the topic, which are not put in the cache. Any other error of the call
    is not hidden."""
    _topic(topic)
    _number(n)
    if not isinstance(prompt_version, str) or not _VERSION.fullmatch(prompt_version):
        raise _refuse("the prompt version is a short name of lower-case letters, digits, dots and hyphens")
    if not isinstance(cache, MutableMapping):
        raise _refuse("the cache is a dictionary that can be written")
    if chat is not None and not callable(chat):
        raise _refuse("the model is a function of the prompt, or None")
    key = f"{prompt_version}|{n}|{topic}"
    hit = _cached(cache.get(key), n)
    if hit:
        return list(hit)
    if chat is None:
        return _fallback(topic, n)
    try:
        reply = chat(build_prompt(topic, n))
    except KbError:
        return _fallback(topic, n)
    made = _read(reply, n)
    if made is None:
        return _fallback(topic, n)
    cache[key] = made
    return list(made)


def checked_questions(value, n=None):
    """The test questions of `value` that pass the checks of a query, in order, at most `n` (the plan's `test_questions`): a list read
    back from the store, which other means may have written. The rest are left out."""
    if not isinstance(value, list):
        return []
    kept = [q for q in value if _plain(q)]
    return kept if n is None else kept[:n]


def make_questions(topic, n, chat, cache, day=None):
    """`(questions, made)`: at most `n` test questions for an agent topic, each passing the checks of a query (a question mark at the end
    taken off), and whether the model made them. They are cached as the queries are, under `QUESTION_VERSION`, and read again before
    they are trusted. With no model, a model that is down (a `KbError`) or a reply with no readable line, the topic's own text is its one
    question and `made` is false. Nothing is cached for a model that is down, so that a later run asks again; a reply with no readable
    line is remembered for the UTC `day` given (`YYYY-MM-DD`), under a key of its own (`UNREADABLE_VERSION`), so that the topic costs one
    call of the model a day, not one a run, and a later day asks again (`docs/specs/crawl-topics.md`, "Serving a request"). With no
    `day` nothing is remembered."""
    _topic(topic)
    _number(n)
    if not isinstance(cache, MutableMapping):
        raise _refuse("the cache is a dictionary that can be written")
    if chat is not None and not callable(chat):
        raise _refuse("the model is a function of the prompt, or None")
    if day is not None and (not isinstance(day, str) or not _DAY.fullmatch(day)):
        raise _refuse("the day is a date written YYYY-MM-DD")
    key = f"{QUESTION_VERSION}|{n}|{topic}"
    hit = _cached(cache.get(key), n)
    if hit:
        return list(hit), True
    if chat is None:
        return [topic], False
    mark = f"{UNREADABLE_VERSION}|{n}|{topic}"
    if day is not None and cache.get(mark) == [day]:
        return [topic], False                       # its reply had no readable line today: asked again another day
    try:
        reply = chat(_QUESTION_PROMPT.format(topic=topic, n=n))
    except KbError:
        return [topic], False
    made = _read(reply, n, questions=True)
    if made is None:
        if day is not None:
            cache[mark] = [day]
        return [topic], False
    cache[key] = made
    if mark in cache:
        del cache[mark]
    return list(made), True
