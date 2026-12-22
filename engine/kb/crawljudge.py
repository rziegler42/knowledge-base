"""The judgement of a crawled book (`docs/specs/population.md`, "The judgement"; the plan `2026-11-16-run-the-steps-of-the-unattended-crawl`, Increment J).

A book is judged **once**, on the **converted text of its stored version** (`converted_text`: the stage `converted` is done and the conversion in use is read as `index` reads it), in two parts
that are loose, as `docs/specs/shelf.md` asks of relevance. **The text must be a real document** (`is_document`): at least the plan's `min_chars` characters (counted after white space is made one
space and the ends are cut), and not a bot check (a short page of wall wording, tested first), an error page, a login page or a menu. **Its best match among the home shelves of the schema (and the shelves the system made, `libshelves`) must reach the plan's `threshold`**: the title (cut to 300 characters)
and the first 1,500 characters of the text, made plain, are embedded as one document by the existing embedding entry of the task `place-embed` (the measured model, as `placement` uses it) and
compared by cosine with the vectors of the home shelves (`shelfvectors.load`, `shelfmatch.place`): a topic shelf or a custom shelf, never a domain, a field or a subfield. The best match is the
`score` and its `shelf`; a score **at or over** the threshold keeps the book. The topics of the plan are not part of the test.

`judge(store, cfg, plan, book_id, version_id, embed=None)` returns `(ok, score, shelf, reason)` and records nothing; `embed` is the embedding function (default `models.embed`) and is the one place a
model is called. A text that is not a document gives `(False, None, None, reason)` and **no model call and no read of the shelf vectors**. **An empty `threshold` refuses (`KbError`) before anything is read or
sent.** A model that fails or answers with something that is not a vector is a `ModelFailed` (a `KbError`), whose `why` is a fixed sentence: **what the model said is untrusted and is never kept**. A
refusal that is not that (no entry set, shelf vectors missing or stale, a model that is not the measured one) is a plain `KbError`: it is not a failed try and nothing is recorded for it.

`judge_book(store, conn, cfg, plan, book_id, version_id, run, now, embed=None)` takes one crawl book through the judgement and its record, once: it **finds a verdict already recorded** (`crawl_judged`, or a
`crawl_rejected` of the stage `judge`) and does not ask the model again; a kept book gets `crawlbooks.record_judged(..., True)`, and a book kept by a shelf the system made is first put on `holding` (its verdict
says `via` made-shelf; the plan `2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf`), while a book a shelf of the schema keeps that a stopped hold left on `holding` goes back to `default`; a book under the threshold, or one that is not a document, is **weeded**
(`crawlbooks.weed(..., "judge")`: the event `crawl_rejected` with the reason and the score, the state `weeded`, the files kept) and its queue row, if it is still `kept`, becomes `rejected`
(`crawlstate.reject_kept`); a model that fails is a failed try (`crawlbooks.fail_step`), and at the plan's `retries` such tries the book is parked (weeded, stage `judge`) and its row rejected. It writes **one
`judge` line of the log** for what it did (counts and the score only, no text of the page or the title). A book that is not one the crawl filed is refused; a book that is final already is left alone.
Nothing here opens a card, makes a request or reads the owner's config, plan or key."""
import datetime
import math
import re
import time
from urllib.parse import urlsplit

from . import KbError, catalog, convert, crawlbooks, crawlholding, crawllog, crawlstate, libshelves, models, placement, shelfmatch, shelfvectors, stages, webaddr

MAX_TEXT = 1500                      # characters of the converted text that are embedded (the spec's rule)
MAX_TITLE = 300                      # characters of the title that are embedded
JOIN = "\n\n"                        # between the title and the text
NOT_LONG_ENOUGH = "the text is too short to be a document"
BOT_CHECK = "the page is a bot check"
ERROR_PAGE = "the page is an error page"
LOGIN_PAGE = "the page is a login page"
MENU_PAGE = "the page is a menu or a list of links"
MODEL_FAILED = "the embedding model could not be reached or refused"
MODEL_ANSWER_BAD = "the embedding model's answer was not a usable vector"
REQUESTS_UNREADABLE = "the store of requests cannot be read, so a book linked to a request is left for the next run"

# the rules of a real document; each is a number or a list that a test holds
ERROR_SCAN = 300                     # an error phrase counts in the first characters of the text only ...
ERROR_MAX_CHARS = 2000               # ... and in a text of at most this many characters
ERROR_PHRASES = ("page not found", "404 not found", "error 404", "404 error", "403 forbidden", "error 403", "access denied", "internal server error", "500 error",
                 "service unavailable", "bad gateway", "gateway timeout", "too many requests", "something went wrong", "this page does not exist", "this page doesn't exist",
                 "this page is not available", "page you requested", "verify you are human", "enable javascript", "enable cookies", "unusual traffic", "request blocked",
                 "are you a robot")
# A bot check is a page a site gives instead of the work, to see whether the visitor is a program (`docs/plans/2026-12-18-find-another-copy-when-a-page-is-a-bot-check.md`). Wall wording only: a page that says
# just "access denied" is an error page, and a text that asks to verify a human stays with the error phrases above. The rule is the first one, before the minimum length: a wall is often shorter than `min_chars`.
BOT_CHECK_MAX_CHARS = 2000           # a bot check is a short page: a text over this many characters (after white space is made one space) is never one ...
BOT_CHECK_PHRASES = ("not a bot", "proof of work", "checking your browser", "captcha", "security check")      # ... and one with any of these words is (each is in the walls of the stored library: the count of the plan's Result)
LOGIN_MAX_CHARS = 3000               # a login page is a short page
LOGIN_MARKERS = ("sign in", "log in", "login", "password", "username", "forgot", "create an account", "remember me", "two-factor", "email address")
LOGIN_MIN_MARKERS = 3                # different markers
MENU_MIN_BLOCKS = 8                  # a menu is many blocks (blocks are the paragraphs of the converted text, separated by a blank line) ...
MENU_SHORT = 40                      # ... of at most this many characters ...
MENU_SHARE = 0.8                     # ... at least this share of them ...
MENU_LONGEST = 200                   # ... with no block over this many characters
MIN_SENTENCES = 2                    # a text of at most MENU_MAX_CHARS characters with fewer sentence endings than this is a list, not prose
MENU_MAX_CHARS = 3000
SENTENCE_ENDINGS = ".!?。！？"


class ModelFailed(KbError):
    """The embedding model failed or its answer was not a vector: a failed try, not a verdict. `why` is a fixed sentence; what the model said is not kept."""

    def __init__(self, why):
        super().__init__(why)
        self.why = why


# --- the plan's two numbers

def _threshold(plan):
    value = plan.get("threshold") if isinstance(plan, dict) else None
    if value is None:
        raise KbError("the plan's threshold is empty: it is set in the supervised run, and no book is judged until it is")
    if type(value) not in (int, float) or not math.isfinite(value) or not -1 <= value <= 1:
        raise KbError("the plan's threshold is a number from -1 to 1")
    return float(value)


def _min_chars(plan):
    value = plan.get("min_chars") if isinstance(plan, dict) else None
    if type(value) is not int or value < 1:
        raise KbError("the plan's min_chars is a whole number of at least 1")
    return value


# --- a real document

def _is_menu(text, plain):
    blocks = [b for b in (" ".join(part.split()) for part in text.split("\n\n")) if b]
    if len(blocks) >= MENU_MIN_BLOCKS:
        short = sum(len(b) <= MENU_SHORT for b in blocks)
        if short / len(blocks) >= MENU_SHARE and max(len(b) for b in blocks) <= MENU_LONGEST:
            return True
    return len(plain) <= MENU_MAX_CHARS and sum(plain.count(mark) for mark in SENTENCE_ENDINGS) < MIN_SENTENCES


def is_document(text, plan):
    """`(True, None)` if `text` is a real document, else `(False, the reason)`: **a bot check first** (a text of at most `BOT_CHECK_MAX_CHARS` characters with a word of `BOT_CHECK_PHRASES`, which is a bot check
    even when it is shorter than `min_chars`), too short (under `min_chars` after white space is made one space), an error page (an error phrase in its first 300
    characters, in a text of at most 2,000), a login page (three different login words in a text of at most 3,000), or a menu or a list of links (eight or more blocks, 80% of them of at most 40
    characters and none over 200; or fewer than two sentence endings in a text of at most 3,000 characters). The rules are applied in that order."""
    minimum = _min_chars(plan)
    if not isinstance(text, str):
        raise KbError("the text to judge is text")
    plain = " ".join(text.split())
    lower = plain.lower()
    if plain and len(plain) <= BOT_CHECK_MAX_CHARS and any(phrase in lower for phrase in BOT_CHECK_PHRASES):
        return False, BOT_CHECK
    if len(plain) < minimum:
        return False, NOT_LONG_ENOUGH
    if len(plain) <= ERROR_MAX_CHARS and any(phrase in lower[:ERROR_SCAN] for phrase in ERROR_PHRASES):
        return False, ERROR_PAGE
    if len(plain) <= LOGIN_MAX_CHARS and sum(marker in lower for marker in LOGIN_MARKERS) >= LOGIN_MIN_MARKERS:
        return False, LOGIN_PAGE
    if _is_menu(text, plain):
        return False, MENU_PAGE
    return True, None


# --- the text of a version

def converted_text(store, book_id, version_id):
    """`(the title of the book, the converted text of the version)`: the conversion in use of a version whose stage `converted` is done. Only the root file, the stage state and the stored conversion
    are read; no card and no original."""
    if stages.read(store, book_id, version_id)["stages"]["converted"]["status"] != "done":
        raise KbError("the version has not been converted, so there is nothing to judge")
    loaded = convert.load_in_use(store, book_id, version_id)
    if loaded is None:
        raise KbError("the version has no conversion to judge")
    title = store.read_book(book_id).get("title")
    return (title if isinstance(title, str) else ""), loaded[1].text


def embedded_text(title, text):
    """What is embedded: the title (made plain, at most 300 characters) and the first 1,500 characters of the text (made plain), apart by a blank line; the text alone if there is no title."""
    body = placement.plain(text, MAX_TEXT)
    head = placement.plain(title, MAX_TITLE) if isinstance(title, str) else ""
    return head + JOIN + body if head else body


# --- the verdict

_LONG_NAME = re.compile(r"[A-Za-z0-9_+/=-]{40,}")      # the run of characters that the crawl log takes for a key (`crawllog._LONG`)


def logged(reason):
    """The reason as the log is given it: each run of 40 or more name characters (a long shelf name) cut to its first 36 and `...`, which the log's credential check accepts. What is recorded is not cut."""
    return _LONG_NAME.sub(lambda found: found.group(0)[:36] + "...", reason) if isinstance(reason, str) else reason


def below_threshold(shelf, score, threshold):
    return f"the best shelf is {shelf} at {score:.3f}, under the threshold {threshold:g}"


def _best(store, cfg, sent, embed, notes=None, trace=None):
    """`(score, shelf)` of the best home shelf for the text `sent`: a home shelf of the schema, or a shelf the system made (`libshelves`). The entry and the shelf vectors are checked before the model is
    asked. A file of made shelves that cannot be used is left out, and its fixed sentence is added to `notes` (a list) when one is given; it never stops the judgement. `trace` (a dictionary), when given, is handed the
    unit vector of the text under `vector`, which the topic test reuses."""
    name, entry = shelfvectors.entry_for(cfg)
    loaded = shelfvectors.load(store.cfg["index_root"], cfg)
    space = shelfmatch.build_space(loaded["schema"], loaded["vectors"])
    made, why = libshelves.vectors_or_none(store.cfg["index_root"], entry, loaded["schema"])
    if why is not None and notes is not None:
        notes.append(why)
    embed = embed or models.embed
    try:
        got = embed(cfg, name, [sent], kind="document")
    except (KbError, OSError):
        raise ModelFailed(MODEL_FAILED) from None
    vectors = got.get("vectors") if isinstance(got, dict) else None
    if not isinstance(vectors, list) or len(vectors) != 1:
        raise ModelFailed(MODEL_ANSWER_BAD)
    if got.get("model") != shelfvectors.MEASURED_MODEL or got.get("model") != loaded["meta"]["model"]:
        raise KbError("the embedding model the bridge reports is not the measured one that made the shelf vectors; nothing was recorded")
    vector = vectors[0]
    if not isinstance(vector, list) or len(vector) != entry["dimension"]:
        raise ModelFailed(MODEL_ANSWER_BAD)
    try:
        slug, cosine = shelfmatch.place(space, vector, k=1, extra=made)["home"][0]
        if trace is not None:
            trace["vector"] = shelfmatch.unit(vector)
            trace["made"] = slug in made                    # the best shelf is one the system made, not one of the schema
    except KbError:
        raise ModelFailed(MODEL_ANSWER_BAD) from None
    return float(cosine), slug


def _embed_texts(cfg, name, entry, texts, embed):
    """One unit vector for each of `texts`, by the entry of `place-embed`: a model that fails, or answers with something that is not that many vectors of the entry's length, is a `ModelFailed`."""
    try:
        got = (embed or models.embed)(cfg, name, texts, kind="document")
    except (KbError, OSError):
        raise ModelFailed(MODEL_FAILED) from None
    vectors = got.get("vectors") if isinstance(got, dict) else None
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise ModelFailed(MODEL_ANSWER_BAD)
    if got.get("model") != shelfvectors.MEASURED_MODEL:
        raise KbError("the embedding model the bridge reports is not the measured one; nothing was recorded")
    try:
        made = [shelfmatch.unit(v) for v in vectors]
    except KbError:
        raise ModelFailed(MODEL_ANSWER_BAD) from None
    if any(len(v) != entry["dimension"] for v in made):
        raise ModelFailed(MODEL_ANSWER_BAD)
    return made


def topic_closeness(cfg, keeper, topic, vector, embed):
    """The closeness of a book (its unit `vector`) to its topic and the topic's test questions, when `topic` is an agent topic of the keeper; else None. The topic's embeddings are made once and kept by the keeper."""
    key = keeper.key(topic)
    if key is None:
        return None
    name, entry = shelfvectors.entry_for(cfg)
    return keeper.closeness(key, vector, lambda texts: _embed_texts(cfg, name, entry, texts, embed), placement.plain)


def _verdict(store, cfg, plan, threshold, title, text, embed, notes=None, trace=None):
    ok, reason = is_document(text, plan)
    if not ok:
        return False, None, None, reason
    score, shelf = _best(store, cfg, embedded_text(title, text), embed, notes, trace)
    if score >= threshold:
        return True, score, shelf, None
    return False, score, shelf, below_threshold(shelf, score, threshold)


def judge(store, cfg, plan, book_id, version_id, embed=None):
    """`(ok, score, shelf, reason)` for the converted text of a version, and nothing recorded. See the top of this module for the rule."""
    threshold = _threshold(plan)
    title, text = converted_text(store, book_id, version_id)
    return _verdict(store, cfg, plan, threshold, title, text, embed)


# --- the record

def _newest(events, name):
    found = [e for e in events if isinstance(e, dict) and e.get("event") == name]
    return found[-1] if found else None


def _number(value):
    """A stored score, if it is a number in the range of a score; what an event holds is not trusted."""
    return float(value) if type(value) in (int, float) and math.isfinite(value) and -1 <= value <= 1 else None


def _name(value):
    return value if isinstance(value, str) and value else None


def _result(outcome, ok=None, score=None, shelf=None, reason=None):
    return {"outcome": outcome, "ok": ok, "score": score, "shelf": shelf, "reason": reason}


RESOLVERS = frozenset({"doi.org", "handle.net"})          # sites that only lead to a work: a refusal charged to one would stop every DOI or handle row for the day


def wall_site(store, book_id, suffixes=None):
    """The site that answered with the page of a book: the registrable domain (`webaddr.site_of`, by the suffix list when there is one) of `address_final` of its `filed` event, and never a resolver the first address went
    through. None for a book with no readable address, for a resolver (`RESOLVERS`, even when it served the page itself), and for any fault in reading it: a site that cannot be named is charged nothing."""
    try:
        filed = next((e for e in store.read_events(book_id) if isinstance(e, dict) and e.get("event") == "filed"), None)
        address = filed.get("address_final") if filed else None
        host = urlsplit(address).hostname if isinstance(address, str) else None
        site = webaddr.site_of(host, suffixes) if host else None
    except (KbError, ValueError, OSError, AttributeError, TypeError):
        return None
    return site if isinstance(site, str) and site and site not in RESOLVERS else None


def _reject_row(conn, plan, row, reason, now, store=None, book_id=None, suffixes=None):
    """The queue row of a weeded book becomes `rejected` if it is still `kept`; true if it was changed. **A bot check is not a rejection of the work** (plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`): its
    row becomes `failed` with `crawlstate.BOT_CHECK_ROW`, and the site that answered with the wall (`wall_site`, of the book given by `store` and `book_id`; none when they are not given) is charged one refusal, so that
    `crawlcopies` looks for another copy. Every path that ends a row for the reason of its book (the judgement, its recovery, the sweep of `crawlsteps`, `crawlwithdraw`) comes here."""
    if type(row) is not int:
        return False
    found = conn.execute("SELECT status FROM candidates WHERE id = ?", (row,)).fetchone()
    if found is None or found[0] != "kept":
        return False
    if reason == BOT_CHECK:
        site = wall_site(store, book_id, suffixes) if store is not None and book_id is not None else None
        crawlstate.fail_kept(conn, plan, row, crawlstate.BOT_CHECK_ROW, site, now)
    else:
        crawlstate.reject_kept(conn, plan, row, reason, now)
    return True


def charge_failed_try(store, conn, plan, book_id, why, run, now, chars=None):
    """Charge one failed try of the judgement to a crawl book whose model call failed (`crawlbooks.fail_step`, step `judge`): at the plan's `retries` such tries the book is parked, weeded with its queue row rejected.
    Returns the result with the outcome `retry` or `parked`. `KbError` for a book that is not one the crawl filed."""
    log = crawllog.Log(store.cfg["index_root"], run)
    found = crawlbooks._found(store.read_events(book_id))
    if found is None or store.read_book(book_id).get("auto_filed") is not True:
        raise KbError("the book is not one the crawl filed")
    row = found.get("candidate")
    why = why if why in (MODEL_FAILED, MODEL_ANSWER_BAD) else MODEL_FAILED          # (only one of the judge's own fixed sentences is ever written)
    state = crawlbooks.fail_step(store, plan, book_id, "judge", why, run)
    if state == "parked":
        parked = _newest(crawlbooks.live(store.read_events(book_id)), "crawl_rejected")
        reason = parked.get("reason") if parked is not None else why
        if _reject_row(conn, plan, row, reason, now):
            log.write("judge", "rejected", candidate=row if type(row) is int else None, book=book_id, n=chars, reason=reason, now=now)
        return _result("parked", None, None, None, reason)
    log.write("judge", "failed", candidate=row if type(row) is int else None, book=book_id, n=chars, reason=why, now=now)
    return _result("retry", None, None, None, why)


def _keep_by_topic(store, book_id, nearness, score, shelf):
    """Keep a book by its topic: set it on `holding` under the catalog lock, then record the verdict (`via` topic). The shelf is set first, so that a stop between the two writes leaves a book on `holding` with no verdict,
    which the next run judges again. False when the book did not end on `holding` (it is not active, or has ended): the caller goes on to weed it."""
    with catalog.lock(store.cfg["index_root"]):
        crawlholding.set_on_holding(store, book_id, f"close to its topic, {nearness:.3f}")
        if store.read_book(book_id).get("shelf") != crawlholding.HOLDING:
            return False
    crawlbooks.record_judged(store, book_id, score, shelf, True, via="topic", closeness=nearness)
    return True


def _keep_by_made_shelf(store, book_id, score, shelf):
    """Keep a book that a shelf the system made keeps: set it on `holding` under the catalog lock, then record the verdict (`via` made-shelf), as `_keep_by_topic` does. The move step offers only shelves of the schema,
    so the shelf step moves the book to `shelf` once it has its card (the plan `2026-12-07-hold-a-book-the-judge-keeps-by-a-made-shelf-so-it-reaches-that-shelf`). False when the book did not end on `holding`: the caller
    records the verdict as for any kept book."""
    with catalog.lock(store.cfg["index_root"]):
        crawlholding.set_on_holding(store, book_id, f"near a shelf the system made, {shelf} at {score:.3f}")
        if store.read_book(book_id).get("shelf") != crawlholding.HOLDING:
            return False
    crawlbooks.record_judged(store, book_id, score, shelf, True, via="made-shelf")
    return True


def _left_on_holding(store, book_id):
    """True for a book on `holding` that a shelf of the schema now keeps. The judge reaches a kept verdict only for a book with no verdict, so such a book was set there by a hold that stopped before its verdict, with or
    without its `crawl_held_by_topic` event. It goes back to `default`, as a weeded book does: with no event no step would count or move it, and with one the shelf step would group it and could make a shelf for a
    book of a seed topic or with none. On `default` no step moves or counts the book by its hold event (the shelf step and `crawl-status` read the shelf too; `crawlrejudge` reads
    the event alone, but only to leave a weeded book out, and this book is not weeded), and the move step places the book."""
    return store.read_book(book_id).get("shelf") == crawlholding.HOLDING


def judge_book(store, conn, cfg, plan, book_id, version_id, run, now, embed=None, charge=True, keeper=None, suffixes=None):
    """Take one crawl book through the judgement and its record. Returns `{"outcome", "ok", "score", "shelf", "reason"}`, `outcome` being `kept`, `rejected`, `retry`, `parked`, `already_kept`,
    `already_rejected`, `final` or `later` (a book linked to a request while the store of requests cannot be read: nothing is recorded, no try is
    charged, and the next run judges it), and with `"via"` "topic", "made-shelf" or "request" for a book kept so. Refused (`KbError`) before anything is read of the book or sent: an empty or odd threshold, a run that is not a name, a time with no zone; and, before the model is
    asked, a book that is not one the crawl filed, a version that is not converted, and an entry, shelf vectors or model that are not right. **With `charge=False` a model that fails is not charged to the book:** the
    outcome is `model_failed` and nothing is recorded or written for the book (the caller asks whether the entry answers and then charges the try with `charge_failed_try`, or does not). `suffixes` is the suffix list that names the site of a bot check's address."""
    threshold = _threshold(plan)
    log = crawllog.Log(store.cfg["index_root"], run)
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("the judgement needs a time with a time zone")
    events = store.read_events(book_id)
    found = crawlbooks._found(events)
    if found is None or store.read_book(book_id).get("auto_filed") is not True:
        raise KbError("the book is not one the crawl filed")
    row = found.get("candidate")

    def line(outcome, reason, chars=None, seconds=None):
        log.write("judge", outcome, candidate=row if type(row) is int else None, book=book_id, n=chars, reason=logged(reason), seconds=seconds, now=now)

    def weed(reason, score, chars, seconds):
        weeded = crawlbooks.weed(store, book_id, reason, score, "judge")
        if store.read_book(book_id).get("shelf") == crawlholding.HOLDING:          # a book set on `holding` by an earlier run that this run does not keep (the cut-off was raised, say) goes back to `default`
            store.set_shelf(book_id, "default")
        moved = _reject_row(conn, plan, row, reason, now, store, book_id, suffixes)
        if weeded or moved:
            line("rejected", reason, chars, seconds)

    judged, rejected = _newest(events, "crawl_judged"), _newest(crawlbooks.live(events), "crawl_rejected")
    if judged is not None and judged.get("ok") is True:
        return _result("already_kept", True, _number(judged.get("score")), _name(judged.get("shelf")))
    if rejected is not None:
        earlier = _name(rejected.get("reason"))             # what an event holds is not trusted: a reason that is not text is none
        if rejected.get("stage") == "judge" and _reject_row(conn, plan, row, earlier, now, store, book_id, suffixes):
            line("rejected", earlier)
        return _result("already_rejected", False, _number(rejected.get("score")), None, earlier)
    if crawlbooks._has_terminal(events):
        return _result("final")
    if judged is not None:                                  # a verdict of no with no weeding after it: finish it from what is written
        shelf, score = _name(judged.get("shelf")), _number(judged.get("score"))
        reason = below_threshold(shelf, score, threshold) if shelf is not None and score is not None else "judged out before"
        weed(reason, score, None, None)
        return _result("rejected", False, score, shelf, reason)
    from . import crawlworks
    requested, _held, unknown = crawlworks.request_rows(conn, store.cfg["index_root"])
    if row in unknown:                                      # linked to a request, and the store of requests cannot be read: whether it is asked for is not known, so it is not weeded
        line("skipped", REQUESTS_UNREADABLE)
        return _result("later")
    title, text = converted_text(store, book_id, version_id)
    requested = row in requested                            # an agent asked for this work and the request is open: the verdicts of nearness below are not applied to it, and every other one is
    if requested:
        keeper = None
    started = time.monotonic()
    notes, trace, nearness = [], {}, None
    try:
        ok, score, shelf, reason = _verdict(store, cfg, plan, threshold, title, text, embed, notes, trace)
        if score is not None and keeper is not None and "vector" in trace and ((not ok and keeper.keeps) or (ok and keeper.floor is not None)):
            # no shelf keeps the book: an agent topic's book may be kept by its topic; a shelf keeps it: the floor may weed it (with the floor empty a book a shelf keeps is not measured)
            nearness = topic_closeness(cfg, keeper, found.get("topic"), trace["vector"], embed)
    except ModelFailed as failed:
        if not charge:
            return _result("model_failed", None, None, None, failed.why)
        return charge_failed_try(store, conn, plan, book_id, failed.why, run, now, len(text))
    seconds = round(time.monotonic() - started, 3) if score is not None else None
    for note in notes:                                      # the file of made shelves was not usable: said once for this book, the verdict is on the schema alone
        line("skipped", note)
    if nearness is not None and keeper.floor is not None and nearness < keeper.floor and (ok or (keeper.keeps and nearness >= keeper.cut)):
        floored = f"closeness to its topic {nearness:.3f} is under the floor {keeper.floor:.3f}"           # numbers only: the agent is shown a fixed sentence (`agenttopics._shown_reason`)
        weed(floored, score, len(text), seconds)
        return _result("rejected", False, score, shelf, floored)
    if not ok and nearness is not None and keeper.keeps and nearness >= keeper.cut and _keep_by_topic(store, book_id, nearness, score, shelf):
        line("ok", f"score {score:.3f} shelf {shelf}, kept by its topic at {nearness:.3f}", len(text), seconds)
        return dict(_result("kept", True, score, shelf), via="topic", closeness=nearness)
    if requested and not ok and score is not None:          # a score means the text is a document; only its nearness to a shelf was short
        if _left_on_holding(store, book_id):
            with catalog.lock(store.cfg["index_root"]):
                store.set_shelf(book_id, "default")
        crawlbooks.record_judged(store, book_id, score, shelf, True, via="request")
        line("ok", f"score {score:.3f} shelf {shelf}, kept as a requested work", len(text), seconds)
        return dict(_result("kept", True, score, shelf), via="request")
    if ok and trace.get("made") is True and not requested and _keep_by_made_shelf(store, book_id, score, shelf):
        line("ok", f"score {score:.3f} shelf {shelf}, a shelf the system made: it waits on holding", len(text), seconds)
        return dict(_result("kept", True, score, shelf), via="made-shelf")
    if ok:
        if _left_on_holding(store, book_id):
            with catalog.lock(store.cfg["index_root"]):
                store.set_shelf(book_id, "default")
        crawlbooks.record_judged(store, book_id, score, shelf, True)
        line("ok", f"score {score:.3f} shelf {shelf}", len(text), seconds)
        return _result("kept", True, score, shelf)
    weed(reason, score, len(text), seconds)
    return _result("rejected", False, score, shelf, reason)
