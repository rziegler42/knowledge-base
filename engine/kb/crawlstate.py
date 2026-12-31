"""The ceilings, the counters and the changes of a candidate row (`docs/specs/population.md`, "The queue and the seen list" and "Safeguards"; the plan `2026-11-16-build-the-safeguards-of-the-unattended-crawl`, Increment E).

`crawlstate` **makes the changes of state of a row of `candidates.sqlite`** (discovery adds rows, `crawlqueue` reads and counts them), with exceptions in `crawlworks`: `end_removed`
ends the queued rows made for requests the owner removed as rejected, in one transaction, and the requests step ends as rejected, each in one guarded statement, the queued row made
for a request by a variant of a removed address and a queued landing page beside the copy that serves a request. It writes the `counters` table of the fetch's ceilings, the stalled refills and
the requests for works; discovery and the refill write counters of their own to it too (`discover._bump`: the sources turned off for the day, the searches made, the measures of the topics). Each operation is one
transaction (`BEGIN IMMEDIATE`, so two processes take turns and SQLite's own lock is the only lock), made only with `conn.execute`, and it is all done or not done: a failure before any statement rolls back. **No function
deletes a row**, and none adds one.

The transitions it makes, by the spec's statuses (`queued`, `fetching`, `kept`, `rejected`, `failed`, `blocked`):

- `reserve`: `queued` to `fetching`, with `tries` plus one, and **one unit of `fetch` and of `fetch:<site>` of the day reserved in the same transaction**. A failed fetch keeps its count.
- `finish`: `fetching` to `kept` (a book exists), to `rejected` (final), or, for a failed try, back to `queued` at a later `next_try` (1, then 6, then 24 hours; a refusal waits 24) until `tries` reaches the plan's `retries`,
  when it is `failed` and final. (The spec words that last step as `rejected: failed 3 times`; the approved plan says `failed`, and the reason says how many times.)
- `requeue_stale`: a `fetching` row not touched for over 30 minutes goes back to `queued` as a try (its day's count stays), or, at `retries` tries, to `failed`.
- `block`: `queued` to `blocked`.
- `give_up`: `queued` to `failed`, when another copy of the row's work is being fetched; `mark_copy` writes the counter `copy:<work>` (`crawlcopies`).
- `reject_kept`: `kept` to `rejected` (a candidate whose book was made and was then judged out).
- `fail_kept`: `kept` to `failed` with the reason `BOT_CHECK_ROW` and the book kept (a candidate whose book was made and was then found to be a bot check: a refusal of the site that answered, so that another copy is looked for), and
  one `refusal:<site>` counted in the same transaction.
- `reopen_rejected`: `rejected` to `failed` with the reason `BOT_CHECK_ROW`, counting no refusal (the owner's `crawlrewall`: a row rejected on the page of a bot check is made the refusal that `fail_kept` makes).
- `requeue_kept`: `kept` to `queued`, untried, when the owner has the paper fetched in place of an abstract page (`crawlrefetch`).
- `record_titles` changes no status: it writes the `title` of a `kept` row that has none, the title OpenAlex gives the row's work, and the counter `title:<work>` (`crawltitles`); the fetch step
  reads them with `titles_due` and writes `titled:<work>` (`settle_title`) and `title_tries:<work>` (`title_try`).
- Counters: `fetch`, `fetch:<site>`, `card`, `refusal:<site>`, each by the plan's `timezone` day (`crawlplan.day_of`). `reserve_card` and `note_refusal` write the last two, `charge_hop` counts a redirect's hop to another site in `hop:<site>`, apart from the units of `fetch:<site>` that candidates take; `ceilings` reads.

`filed_total` is not a counter: `filed_total(events_by_book)` counts the books with a `crawl_found` event in the events it is given (this module reads no store). This module makes no request and reads no environment variable."""
import datetime
import fractions
import re
from contextlib import contextmanager

from . import KbError, crawlguard, crawlplan, textutil

STALE_MINUTES = 30
WAIT_HOURS = (1, 6, 24)
REFUSAL_WAIT_HOURS = 24
REASON_MAX = 300
BOT_CHECK_ROW = "the site asked for a bot check"      # the reason of a row whose book was a bot check (`fail_kept`); `crawlcopies` reads it as a refusal
BOOK_MAX = 120
FINISH_STATUSES = ("kept", "rejected", "failed")
_RUN = re.compile(r"[A-Za-z0-9._:-]{1,64}")
_SITE = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?")
_WORK = re.compile(r"W[0-9]{1,12}")      # an OpenAlex work number, as `srcopenalex.work_number` gives it
TITLE_MAX = 500                          # a row's title is never longer than a book's (`store.TITLE_CHARS`)


def _stamp(now):
    if not isinstance(now, datetime.datetime) or now.tzinfo is None:
        raise KbError("the crawl state needs a time with a time zone")
    return now.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _later(now, hours):
    """The time `hours` of elapsed time after `now`, in UTC (a wall-clock sum in a zone with a change of clock would be an hour out)."""
    return _stamp(now.astimezone(datetime.timezone.utc) + datetime.timedelta(hours=hours))


def _plan_numbers(plan, *keys):
    if not isinstance(plan, dict):
        raise KbError("the plan is not a table of settings")
    for key in keys:
        value = plan.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            raise KbError(f"the plan's {key} is a whole number from 1")
    if not isinstance(plan.get("timezone"), str):
        raise KbError("the plan's timezone is text")


def _id(value):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise KbError("a candidate is named by its number")
    return value


def _reason(value):
    return textutil.clean(value, REASON_MAX) or None


def _wait(tries):
    return WAIT_HOURS[min(max(tries, 1), len(WAIT_HOURS)) - 1]


@contextmanager
def _transaction(conn):
    """One transaction that is taken with the write lock at once and rolled back on any failure."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _bump(conn, day, key):
    conn.execute("INSERT INTO counters(day, key, n) VALUES (?, ?, 1) ON CONFLICT(day, key) DO UPDATE SET n = n + 1", (day, key))


def _count(conn, day, key):
    row = conn.execute("SELECT n FROM counters WHERE day = ? AND key = ?", (day, key)).fetchone()
    return row[0] if row else 0


def _row(conn, ident):
    cur = conn.execute("SELECT * FROM candidates WHERE id = ?", (ident,))
    names = [d[0] for d in cur.description]
    found = cur.fetchone()
    return dict(zip(names, found)) if found else None


def _used_today(conn, day):
    """`{site: fetches}` of the plan's `day`, from the `fetch:<site>` counters."""
    return {key[6:]: n for key, n in conn.execute("SELECT key, n FROM counters WHERE day = ? AND substr(key, 1, 6) = 'fetch:'", (day,)).fetchall()}


def _takeable(domain, used, refusals, plan):
    """The rule of a row of `domain` that can be taken now, as far as its site goes (a row that is queued, due and has a site is assumed): the site is a registrable name, is under
    `per_domain_per_day` for the day and is not stopped for the day. **One place for the rule: `reserve` and `takeable_count` both use it.**"""
    return _SITE.fullmatch(domain) is not None and used.get(domain, 0) < plan["per_domain_per_day"] and not crawlguard.site_stopped(refusals, domain, plan)


def takeable_count(conn, plan, now, apart=None):
    """The number of queued rows that `reserve` could take now, one after the other, if the day's fetch, filed and batch ceilings allowed it: queued, with a site, due (`next_try`), at a site that is
    not stopped for the day, and for each site no more rows than the site may still give today (`per_domain_per_day` less what it has given). A row in `apart` (`set_apart`: the rows `reserve` never takes in
    the ordinary order) is not counted; without it, the rows queued for a request, open or not (`made_rows`). Reads and changes nothing."""
    _plan_numbers(plan, "per_domain_per_day", "domain_refusals")
    stamp = _stamp(now)
    day = crawlplan.day_of(now, plan["timezone"])
    used = _used_today(conn, day)
    refusals = crawlguard.refusals_today(conn, plan, now)
    made = made_rows(conn) if apart is None else frozenset(apart)
    waiting = {}
    for ident, domain in conn.execute("SELECT id, domain FROM candidates WHERE status = 'queued' AND domain IS NOT NULL AND (next_try IS NULL OR next_try <= ?)", (stamp,)).fetchall():
        if ident not in made:
            waiting[domain] = waiting.get(domain, 0) + 1
    total = 0
    for domain, rows in waiting.items():
        if _takeable(domain, used, refusals, plan):
            total += min(rows, plan["per_domain_per_day"] - used.get(domain, 0))
    return total


STALLED_AT = "refill_stalled_at"   # not a count: when the day's last stalled refill was claimed, in seconds since 1970


def claim_stalled_refill(conn, plan, now):
    """Claim a refill for a queue whose rows cannot be taken (discovery's `stalled` check): `"first"` for the first of a day of the plan's `timezone`, `"again"` for a later one, and None when the day has had
    `stalled_refills_per_day` of them or the last was less than `stalled_refill_gap_min` minutes ago (a plan without the two keys gets their defaults). The count and the time of the last claim are counters of the
    day, checked and written in one transaction, so that two runs asking at once get one claim; a stored time later than `now` (a clock set back) holds nothing off."""
    _plan_numbers(plan, "per_domain_per_day")
    per_day, gap = (plan.get(key, crawlplan.PLAN[key][2]) for key in ("stalled_refills_per_day", "stalled_refill_gap_min"))
    day = crawlplan.day_of(now, plan["timezone"])
    at = int(now.timestamp())
    with _transaction(conn):
        made = _count(conn, day, "refill_stalled")
        last = _count(conn, day, STALLED_AT)
        if made >= per_day or (made and 0 <= at - last < gap * 60):
            return None
        _bump(conn, day, "refill_stalled")
        conn.execute("INSERT INTO counters(day, key, n) VALUES (?, ?, ?) ON CONFLICT(day, key) DO UPDATE SET n = excluded.n", (day, STALLED_AT, at))
        return "again" if made else "first"


AGENT_FETCHES = "fetch_agent"   # the counter of the plan's day: the fetches of rows of an outstanding agent topic (the seed side's are the rest)


def _outstanding(value):
    if not isinstance(value, (set, frozenset, list, tuple)) or not all(isinstance(t, str) for t in value):
        raise KbError("the outstanding agent topics are a set of topic texts")
    return frozenset(value)


def _seed_share(plan):
    share = plan.get("seed_share")
    if isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 <= share <= 1:
        raise KbError("seed_share is a share from 0 to 1")
    return share


# The requests for one specific work (`crawlworks`). The link from a request to the row that serves it is a counter whose number is the row's id, under a day that is no day: the queue's table stays as it is, and nothing
# recognises a request by what a row says. `work:<request>` is every link; `work_made:<request>` says that the row was queued for the request, so it is taken for no other reason.
LINK_DAY = "request"
REQUEST_FETCHES = "fetch_request"   # the counter of the plan's day: the fetches of requested rows, which are not in `fetch`
LOOKUPS = "work_lookup"             # and the requests looked up


def link_work(conn, request, ident, made):
    """Record that the candidate `ident` serves the request; `made` when the row was queued for it."""
    ident = _id(ident)
    if not isinstance(request, str) or not re.fullmatch(r"[0-9a-f]{16}", request):
        raise KbError("a request is named by its id")
    with _transaction(conn):
        for key, value in ((f"work:{request}", ident), (f"work_made:{request}", ident if made else 0)):      # 0 is no row's id
            conn.execute("INSERT INTO counters(day, key, n) VALUES (?, ?, ?) ON CONFLICT(day, key) DO UPDATE SET n = excluded.n", (LINK_DAY, key, value))


def work_links(conn):
    """`{request id: (candidate id, whether the row was made for it)}`."""
    found = dict(conn.execute("SELECT key, n FROM counters WHERE day = ?", (LINK_DAY,)).fetchall())
    return {key[5:]: (n, found.get(f"work_made:{key[5:]}") == n) for key, n in found.items() if key.startswith("work:") and type(n) is int}


def made_rows(conn):
    """The ids of the rows that were queued for a request, open or not."""
    return frozenset(row for row, made in work_links(conn).values() if made)


def made_queued(conn):
    """How many queued rows were queued for a request. They are not the crawl's own to take, so what decides a refill does not count them."""
    return queued_apart(conn, made_rows(conn))


def set_apart(requested=frozenset(), held=frozenset()):
    """The rows a request sets apart: those that serve an open request, linked or made for it, and those held (`crawlworks.rows`). `reserve`
    never takes them in the ordinary order, and the refill's counts (`takeable_count`, `discover.fill`) leave out the same rows (the plan
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment E)."""
    return frozenset(requested) | frozenset(held)


def queued_apart(conn, apart):
    """How many of the rows `apart` are queued."""
    return sum(1 for ident in apart if conn.execute("SELECT 1 FROM candidates WHERE id = ? AND status = 'queued'", (ident,)).fetchone())


def hold_work(conn, plan, now, request, room=False):
    """Do not look the request up again on this day of the plan: its lookup gave nothing that could be used now. `room` says that the
    queue had no room for its copy, which is stored as 2 so that the list can say so."""
    value = 2 if room else 1
    with _transaction(conn):
        conn.execute("INSERT INTO counters(day, key, n) VALUES (?, ?, ?) ON CONFLICT(day, key) DO UPDATE SET n = excluded.n", (crawlplan.day_of(now, plan["timezone"]), f"work_wait:{request}", value))


def work_held(conn, plan, now, request):
    return _count(conn, crawlplan.day_of(now, plan["timezone"]), f"work_wait:{request}") > 0


def move_work_links(conn, old, new, made):
    """The work of the rows `old` is now to come from the row `new` (another copy of it): their links name it, as made for their requests only when `made` says the row is new."""
    new = _id(new)
    with _transaction(conn):
        for request, (ident, was_made) in work_links(conn).items():
            if ident not in old:
                continue
            conn.execute("UPDATE counters SET n = ? WHERE day = ? AND key = ?", (new, LINK_DAY, f"work:{request}"))
            if was_made and made:
                conn.execute("UPDATE counters SET n = ? WHERE day = ? AND key = ?", (new, LINK_DAY, f"work_made:{request}"))


def reserve_lookup(conn, plan, now):
    """Take one unit of the day's `request_lookups_per_day`: true if there was one, false at the ceiling."""
    _plan_numbers(plan, "request_lookups_per_day")
    day = crawlplan.day_of(now, plan["timezone"])
    with _transaction(conn):
        if _count(conn, day, LOOKUPS) >= plan["request_lookups_per_day"]:
            return False
        _bump(conn, day, LOOKUPS)
        return True


def reserve(conn, plan, now, run, filed, outstanding=frozenset(), requested=frozenset(), held=frozenset()):
    """Take the next queued candidate for `run`: `(row, "")`, or `(None, why)` with `why` one of `fetches_per_day`, `filed_total`, `batch`, `nothing_queued`.

    **The order is the topics in turn, in proportion to their weights**: the next row comes from the topic (a topic and its weight) whose fetches so far, divided by its weight, are the smallest, so that over time a topic's
    share of the fetches is its weight's share (core 10, exploratory 5, low 1); a tie goes to the higher weight, then within a topic to the oldest row, then the lower depth, then the lower id. A topic's fetches are its rows that
    have been taken at least once (`tries` above 0: kept, rejected, failed, fetching or queued for another try), over the whole life of the queue, so that the order does not start again at the first topic at each run. A
    wandered candidate (weight 0 or none) comes after every weighted row, oldest first. A topic whose weight was changed in the plan has two groups (a row keeps the weight it was added with), each with its own share, until the old rows are used up; and a topic that is new, or has run dry and is refilled, takes the turns until its share has caught up with the others'. A row waits for its `next_try`; a row of a site at `per_domain_per_day` for the day, or one that
    `crawlguard.site_stopped` says is stopped for the day, is skipped (it stays queued), and other sites' rows are still taken; a row with no site cannot be paced and is not taken. `filed` is the number of books filed so far
    (`filed_total`): **required**, so that a caller cannot leave that ceiling unchecked by forgetting it.

    **Outstanding agent topics first** (`docs/specs/crawl-topics.md`, "Serving a request"; plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`, increment D): a row of a topic in `outstanding` (the texts of
    the outstanding agent topics) is taken before any other, among themselves in the order above, except that the seed side keeps `seed_share` of the plan's day of fetches when it has a row to take: the seed side takes
    the turn while its fetches of the day (the day's fetches less the counter `fetch_agent`) are under `seed_share` of the day's fetches with this one, as the refill counts searches, so that wherever a day ends the seed has
    had at least its share (the day's first fetch is the seed's). The seed side is every other row, wandered rows and rows of agent topics no longer outstanding included, in the order above.

    **Requested rows first of all** (`crawlworks.rows`): a row in `requested` serves an open request for one specific work and is taken before any other, the oldest first, while the plan's day has had fewer than
    `requests_per_day` of them. It is counted in `fetch_request` and not in `fetch`, so it takes nothing from `fetches_per_day` or the seed share; the batch, `filed_total` and its site's limits are the same for it. A row in
    `requested` or in `held` is never taken in the ordinary order."""
    _plan_numbers(plan, "fetches_per_day", "per_domain_per_day", "batch", "filed_total", "domain_refusals")
    stamp = _stamp(now)
    if not isinstance(run, str) or not _RUN.fullmatch(run):
        raise KbError("a run name is 1 to 64 letters, digits or . _ : -")
    if isinstance(filed, bool) or not isinstance(filed, int) or filed < 0:
        raise KbError("the number of books filed is a whole number from 0")
    outstanding = _outstanding(outstanding)
    share = _seed_share(plan) if outstanding else None
    day = crawlplan.day_of(now, plan["timezone"])
    with _transaction(conn):
        apart = set_apart(requested, held)
        asking = requested and _count(conn, day, REQUEST_FETCHES) < plan.get("requests_per_day", crawlplan.PLAN["requests_per_day"][2])
        if not asking and _count(conn, day, "fetch") >= plan["fetches_per_day"]:
            return None, "fetches_per_day"
        if filed >= plan["filed_total"]:
            return None, "filed_total"
        if conn.execute("SELECT COUNT(*) FROM candidates WHERE run_id = ?", (run,)).fetchone()[0] >= plan["batch"]:
            return None, "batch"
        used = _used_today(conn, day)
        refusals = crawlguard.refusals_today(conn, plan, now)
        if asking:
            for ident in sorted(requested):
                found = conn.execute("SELECT domain FROM candidates WHERE id = ? AND status = 'queued' AND domain IS NOT NULL AND (next_try IS NULL OR next_try <= ?)", (ident, stamp)).fetchone()
                if found is None or not _takeable(found[0], used, refusals, plan):
                    continue
                conn.execute("UPDATE candidates SET status = 'fetching', tries = tries + 1, run_id = ?, updated = ? WHERE id = ?", (run, stamp, ident))
                _bump(conn, day, REQUEST_FETCHES)
                _bump(conn, day, f"fetch:{found[0]}")
                return _with_units(_row(conn, ident), day, (REQUEST_FETCHES, f"fetch:{found[0]}")), ""
            if _count(conn, day, "fetch") >= plan["fetches_per_day"]:
                return None, "fetches_per_day"
        fetched = {(topic, weight): n for topic, weight, n in conn.execute("SELECT topic, COALESCE(weight, 0), COUNT(*) FROM candidates WHERE tries > 0 GROUP BY topic, COALESCE(weight, 0)")}
        best = {True: None, False: None}                                  # the best row of the outstanding agent topics, and of the seed side
        cur = conn.execute("SELECT id, domain, topic, COALESCE(weight, 0), added, depth FROM candidates WHERE status = 'queued' AND domain IS NOT NULL AND (next_try IS NULL OR next_try <= ?)", (stamp,))
        for ident, domain, topic, weight, added, depth in cur:
            if ident in apart or not _takeable(domain, used, refusals, plan):
                continue                                                  # (a row that cannot be taken now does not take its topic's turn)
            if isinstance(weight, int) and not isinstance(weight, bool) and weight > 0:
                key = (0, fractions.Fraction(fetched.get((topic, weight), 0), weight), -weight, str(added), depth, ident)
            else:
                key = (1, 0, 0, str(added), depth, ident)
            side = isinstance(topic, str) and topic in outstanding
            if best[side] is None or key < best[side][0]:
                best[side] = (key, (ident, domain))
        cur.close()
        agent, seed = best[True], best[False]
        if agent is None and seed is None:
            return None, "nothing_queued"
        if agent is not None and seed is not None:
            total = _count(conn, day, "fetch")
            owed = total - _count(conn, day, AGENT_FETCHES) < share * (total + 1) - 1e-9
            taken = seed if owed else agent
        else:
            taken = agent if agent is not None else seed
        ident, domain = taken[1]
        moved = conn.execute("UPDATE candidates SET status = 'fetching', tries = tries + 1, run_id = ?, updated = ? WHERE id = ? AND status = 'queued'", (run, stamp, ident))
        if moved.rowcount != 1:
            raise KbError("the candidate was taken by another run")
        _bump(conn, day, "fetch")
        _bump(conn, day, f"fetch:{domain}")
        if taken is agent:
            _bump(conn, day, AGENT_FETCHES)
        return _with_units(_row(conn, ident), day, ("fetch", f"fetch:{domain}") + ((AGENT_FETCHES,) if taken is agent else ())), ""


def _with_units(row, day, keys):
    """The row a reserve took, with `units`: the plan's day and the counters the reserve took one of, which a put-off gives back (`finish`)."""
    row["units"] = (day, keys)
    return row


def _give_back(conn, row, give_back):
    """Take back one of each counter a reserve of `row` took (`_with_units`), of that day, never below 0. Only the counters a reserve takes,
    each once, and the row's own site's, are given back."""
    if not isinstance(give_back, (tuple, list)) or len(give_back) != 2 or not isinstance(give_back[0], str) or not isinstance(give_back[1], (tuple, list)):
        raise KbError("the units given back are the day and the counters a reserve took")
    day, keys = give_back
    allowed = {"fetch", REQUEST_FETCHES, AGENT_FETCHES, f"fetch:{row['domain']}"}
    if not keys or len(set(keys)) != len(keys) or not all(isinstance(k, str) and k in allowed for k in keys):
        raise KbError("only the counters a reserve of the row took are given back")
    for key in keys:
        found = conn.execute("UPDATE counters SET n = n - 1 WHERE day = ? AND key = ? AND n > 0", (day, key))
        if found.rowcount != 1:
            raise KbError("a unit given back was not taken that day")


PUT_OFF_MINUTES = 10           # how long a row put off with its try given back waits, when the caller names no time
PUT_OFF_MAX_MINUTES = 24 * 60


def finish(conn, plan, ident, status, reason, book_id, now, refusal=False, run=None, count=True, count_try=True, put_off_minutes=PUT_OFF_MINUTES, give_back=None,
           usual_wait=False):
    """Close the try of a `fetching` row: `kept` (with the `book_id`), `rejected` (final; a `book_id` may name the book it duplicates), or `failed` (this try failed: back to `queued` at a later `next_try`, or `failed` and
    final when `tries` has reached `retries`). With `refusal`, a failed try is a refusal of the site (403, 429, an abuse signal): it waits a day and, unless `count` is false, counts for the row's own site's refusals (a caller that charges the refusal to a different site, the one that a redirect led to and that answered it, passes `count=False`: the row's site is then not charged for what another site did). With `run`, only the run that took the row can finish it (a late finish of a try that was
    given up and taken again by another run is refused). A try given back (`count_try` false) waits `put_off_minutes`, or with `usual_wait` the
    wait a counted try would have (a failed name lookup of a request by address, `crawlfetch._Run.lookup_failed`)."""
    _plan_numbers(plan, "retries")
    ident = _id(ident)
    if not isinstance(status, str) or status not in FINISH_STATUSES:
        raise KbError("a try ends as " + ", ".join(FINISH_STATUSES))
    if not isinstance(count, bool):
        raise KbError("whether a refusal counts for the row's site is true or false")
    if not isinstance(refusal, bool) or (refusal and status != "failed"):
        raise KbError("a refusal is a failed try")
    if not isinstance(count_try, bool) or (not count_try and (status != "failed" or refusal)):
        raise KbError("only a failed try that is no refusal is put off with its try given back")
    if isinstance(put_off_minutes, bool) or not isinstance(put_off_minutes, (int, float)) or not 0 < put_off_minutes <= PUT_OFF_MAX_MINUTES:
        raise KbError(f"a row is put off for more than 0 and at most {PUT_OFF_MAX_MINUTES} minutes")
    if give_back is not None and count_try:
        raise KbError("only a put-off gives back the units of the day's fetches")
    if not isinstance(usual_wait, bool) or (usual_wait and (count_try or give_back is not None)):
        raise KbError("only a try given back with no units waits as a counted try would")
    book = None
    if book_id is not None:
        book = textutil.clean(book_id, BOOK_MAX) if isinstance(book_id, str) else ""
        if not book:
            raise KbError("a book is named by text")
    if status == "kept" and book is None:
        raise KbError("a kept candidate has its book")
    stamp = _stamp(now)
    day = crawlplan.day_of(now, plan["timezone"])
    text = _reason(reason)
    with _transaction(conn):
        row = _row(conn, ident)
        if row is None or row["status"] != "fetching" or (run is not None and row["run_id"] != run):
            raise KbError("only a candidate that is being fetched, by this run, can be finished")
        new, next_try = status, None
        if not count_try:
            if give_back is not None:
                _give_back(conn, row, give_back)                       # in the same transaction: no request was made for the row
            wait = _wait(row["tries"]) if usual_wait else put_off_minutes / 60
            conn.execute("UPDATE candidates SET status = 'queued', tries = MAX(tries - 1, 0), reason = ?, next_try = ?, updated = ? WHERE id = ? AND status = 'fetching'",
                         (text, _later(now, wait), stamp, ident))
            return
        if status == "failed":
            tries = row["tries"]
            if tries < plan["retries"]:
                new, next_try = "queued", _later(now, REFUSAL_WAIT_HOURS if refusal else _wait(tries))
            else:
                text = textutil.clean(f"failed {tries} times" + (f": {text}" if text else ""), REASON_MAX)
        conn.execute("UPDATE candidates SET status = ?, reason = ?, book_id = ?, next_try = ?, updated = ? WHERE id = ? AND status = 'fetching'", (new, text, book, next_try, stamp, ident))
        if refusal and count and isinstance(row["domain"], str) and _SITE.fullmatch(row["domain"]):
            _bump(conn, day, f"refusal:{row['domain']}")


def requeue_stale(conn, plan, now):
    """Return the rows that have been `fetching` for over 30 minutes to `queued` as a try (the count of their day stays), or, at `retries` tries, make them `failed`. Returns `{"requeued": n, "failed": m}`."""
    _plan_numbers(plan, "retries")
    stamp = _stamp(now)
    limit = _stamp(now.astimezone(datetime.timezone.utc) - datetime.timedelta(minutes=STALE_MINUTES))
    out = {"requeued": 0, "failed": 0}
    with _transaction(conn):
        for ident, tries in conn.execute("SELECT id, tries FROM candidates WHERE status = 'fetching' AND updated < ? ORDER BY id", (limit,)).fetchall():
            if tries >= plan["retries"]:
                conn.execute("UPDATE candidates SET status = 'failed', reason = ?, next_try = NULL, updated = ? WHERE id = ? AND status = 'fetching'",
                             (f"stalled; gave up after {tries} tries", stamp, ident))
                out["failed"] += 1
            else:
                conn.execute("UPDATE candidates SET status = 'queued', reason = 'stalled for over 30 minutes', next_try = ?, updated = ? WHERE id = ? AND status = 'fetching'",
                             (_later(now, _wait(tries)), stamp, ident))
                out["requeued"] += 1
    return out


def reject_kept(conn, plan, ident, reason, now):
    """`kept` to `rejected`, with the reason: a candidate whose book was made and was then judged out. With `requeue_kept` it is one of the two ways a `kept` row changes, and it changes nothing else."""
    _plan_numbers(plan, "retries")
    ident = _id(ident)
    stamp = _stamp(now)
    text = _reason(reason)
    with _transaction(conn):
        moved = conn.execute("UPDATE candidates SET status = 'rejected', reason = ?, updated = ? WHERE id = ? AND status = 'kept'", (text, stamp, ident))
        if moved.rowcount != 1:
            raise KbError("only a kept candidate can be rejected after its book was made")


def fail_kept(conn, plan, ident, reason, site, now):
    """`kept` to `failed`, with the reason and with the book kept: a candidate whose book was made and then found to be a bot check (`BOT_CHECK_ROW`), which is a refusal of the site that answered with it and not a rejection of the work,
    so that `crawlcopies` may look for another copy. **One refusal of `site` is counted for the plan's day in the same transaction** (`refusal:<site>`, as `finish` counts one), with `_bump` and not `note_refusal`, which opens a
    transaction of its own and cannot be nested; a `site` that is not a lower-case registrable name (or none) counts nothing and the row still ends. It changes nothing else and no other row."""
    _plan_numbers(plan, "domain_refusals")
    ident = _id(ident)
    stamp = _stamp(now)
    text = _reason(reason)
    day = crawlplan.day_of(now, plan["timezone"])
    with _transaction(conn):
        moved = conn.execute("UPDATE candidates SET status = 'failed', reason = ?, next_try = NULL, updated = ? WHERE id = ? AND status = 'kept'", (text, stamp, ident))
        if moved.rowcount != 1:
            raise KbError("only a kept candidate can end as a bot check")
        if isinstance(site, str) and len(site) <= 253 and _SITE.fullmatch(site):
            _bump(conn, day, f"refusal:{site}")


def reopen_rejected(conn, ident, reason, now):
    """`rejected` to `failed`, with the reason and nothing else: a row that was rejected on the page of a bot check (the owner's `crawlrewall`) becomes the refusal that `fail_kept` makes, so that `crawlcopies` looks for another
    copy. No refusal is counted: the site was charged, or not, when the wall was seen, and a day long past is not counted again. `KbError` for a row that is not `rejected`, with nothing written. It takes no plan: nothing of the
    plan is read."""
    ident = _id(ident)
    stamp = _stamp(now)
    text = _reason(reason)
    with _transaction(conn):
        moved = conn.execute("UPDATE candidates SET status = 'failed', reason = ?, updated = ? WHERE id = ? AND status = 'rejected'", (text, stamp, ident))
        if moved.rowcount != 1:
            raise KbError("only a rejected candidate can be reopened")


def requeue_kept(conn, ident, book, now):
    """`kept` to `queued`, as a row not yet tried, for a row whose kept book is `book`: the owner's command that fetches the paper in place of an abstract page (`crawlrefetch`). The reason, next try and book are cleared."""
    ident = _id(ident)
    stamp = _stamp(now)
    with _transaction(conn):
        moved = conn.execute("UPDATE candidates SET status = 'queued', tries = 0, reason = NULL, next_try = NULL, book_id = NULL, updated = ? WHERE id = ? AND status = 'kept' AND book_id = ?", (stamp, ident, book))
        if moved.rowcount != 1:
            raise KbError("only a kept candidate that holds this book can be queued again")


def block(conn, ident, reason, now):
    """`queued` to `blocked`, with the reason; only a queued row can be blocked."""
    ident = _id(ident)
    stamp = _stamp(now)
    text = _reason(reason)
    with _transaction(conn):
        moved = conn.execute("UPDATE candidates SET status = 'blocked', reason = ?, updated = ? WHERE id = ? AND status = 'queued'", (text, stamp, ident))
        if moved.rowcount != 1:
            raise KbError("only a queued candidate can be blocked")


def give_up(conn, ident):
    """`queued` to `failed` with no further try, for a row whose work is being fetched from another copy. Its reason stays, and so does its `updated`: the row then counts as failed on the day of
    its refusal, not on the day of this change (a report of that day made again shows one more failed)."""
    ident = _id(ident)
    with _transaction(conn):
        moved = conn.execute("UPDATE candidates SET status = 'failed', next_try = NULL WHERE id = ? AND status = 'queued'", (ident,))
        if moved.rowcount != 1:
            raise KbError("only a queued candidate can be given up")


def copy_looked_up(conn, work, today):
    """Whether another copy of `work` (`W123`) is not to be asked about: it was looked up for good, or today."""
    return bool(_count(conn, "permanent", f"copy:{work}") or _count(conn, today, f"copy:{work}"))


def mark_copy(conn, work, day=None):
    """Record that another copy of `work` was looked for: for good, or for `day` only."""
    with _transaction(conn):
        _bump(conn, day or "permanent", f"copy:{work}")


def mark_pdf_only(conn, work, day):
    """Record that the copy search of `work` (`W123`) on `day` left only PDF copies, while PDF files are off (`crawlcopies`; the plan
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D). It is kept for that day only, as the search's own mark is."""
    with _transaction(conn):
        _bump(conn, day, f"copy-pdf-only:{work}")


def pdf_only(conn, work, day):
    """Whether the copy search of `work` on `day` left only PDF copies (`mark_pdf_only`)."""
    return bool(_count(conn, day, f"copy-pdf-only:{work}"))


def title_looked_up(conn, work):
    """Whether the title of `work` (`W123`) was asked for, or found not to be needed, for good (`crawltitles`)."""
    return bool(_count(conn, "permanent", f"title:{work}"))


def record_titles(conn, found):
    """In one transaction, for each work of `found` (`{work: (title or None, [row ids])}`): write `title` to each named row that is `kept` and has none, and record that the work's title was
    looked for (`title:<work>` under `permanent`). Nothing else of a row changes. Every argument is checked before the transaction, so a bad one changes nothing; a failure inside it leaves no
    title and no mark (plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`, Increment A)."""
    if not isinstance(found, dict):
        raise KbError("the titles found are a mapping of works")
    for work, value in found.items():
        if not isinstance(work, str) or not _WORK.fullmatch(work) or not isinstance(value, tuple) or len(value) != 2:
            raise KbError("each work is W followed by digits and gives a title and its rows")
        title, rows = value
        if title is not None and (not isinstance(title, str) or not title.strip() or len(title) > TITLE_MAX):
            raise KbError("a title is a text that is not empty")
        if not isinstance(rows, list):
            raise KbError("the rows of a work are a list of numbers")
        for ident in rows:
            _id(ident)
    with _transaction(conn):
        for work, (title, rows) in found.items():
            if title is not None:
                for ident in rows:
                    conn.execute("UPDATE candidates SET title = ? WHERE id = ? AND status = 'kept' AND (title IS NULL OR title = '')", (title, ident))
            _bump(conn, "permanent", f"title:{work}")


def _work(work):
    if not isinstance(work, str) or not _WORK.fullmatch(work):
        raise KbError("a work is W followed by digits")
    return work


def titles_due(conn, limit):
    """The works whose title was looked for (`title:<work>`) and that the fetch step has not settled (`titled:<work>`), the oldest mark first, at most `limit` (Increment B)."""
    if type(limit) is not int or limit < 1:
        raise KbError("the number of works is a whole number above zero")
    found = conn.execute("SELECT substr(key, 7) FROM counters WHERE day = 'permanent' AND key LIKE 'title:W%' "
                         "AND NOT EXISTS (SELECT 1 FROM counters AS done WHERE done.day = 'permanent' AND done.key = 'titled:' || substr(counters.key, 7)) "
                         "ORDER BY rowid LIMIT ?", (limit,)).fetchall()
    return [work for (work,) in found if _WORK.fullmatch(work)]


def settle_title(conn, work):
    """Record for good that the fetch step is done with the title of `work`."""
    key = f"titled:{_work(work)}"
    with _transaction(conn):
        _bump(conn, "permanent", key)


def title_try(conn, work):
    """Count one failed try of the fetch step to give the book of `work` its title, for good, and give the count."""
    key = f"title_tries:{_work(work)}"
    with _transaction(conn):
        _bump(conn, "permanent", key)
        return _count(conn, "permanent", key)


def source_off(conn, day, key):
    """Whether the source whose counter is `key` refused on `day`."""
    return bool(_count(conn, day, key))


def note_source_off(conn, day, key):
    with _transaction(conn):
        _bump(conn, day, key)


def reserve_card(conn, plan, now):
    """Take one unit of the day's `cards_per_day`: true if there was one, false at the ceiling."""
    _plan_numbers(plan, "cards_per_day")
    day = crawlplan.day_of(now, plan["timezone"])
    with _transaction(conn):
        if _count(conn, day, "card") >= plan["cards_per_day"]:
            return False
        _bump(conn, day, "card")
        return True


def release_card(conn, plan, day):
    """Give back one unit of `cards_per_day` taken on the plan day `day`, for a book that a card pass cut short never served (the plan
    `2026-12-31-stop-the-card-step-between-model-calls-and-take-up-a-stopped-book-where-it-left-off`, Increment B), or one of a card step that
    ended before it began its first queue call (the plan
    `2026-12-31-keep-the-card-steps-rejected-journals-when-a-queue-call-fails-and-give-back-units-when-no-pass-ran`). Never below zero."""
    _plan_numbers(plan, "cards_per_day")
    if not isinstance(day, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", day):
        raise KbError("the day of a card unit is a date")
    with _transaction(conn):
        conn.execute("UPDATE counters SET n = n - 1 WHERE day = ? AND key = 'card' AND n > 0", (day,))


def note_refusal(conn, plan, now, site):
    """Count one refusal (403, 429, an abuse signal) by `site` in the plan's day."""
    _plan_numbers(plan, "domain_refusals")
    if not isinstance(site, str) or len(site) > 253 or not _SITE.fullmatch(site):
        raise KbError("a site is its lower-case registrable name")
    day = crawlplan.day_of(now, plan["timezone"])
    with _transaction(conn):
        _bump(conn, day, f"refusal:{site}")


def charge_hop(conn, plan, now, site):
    """Count one request that a redirect led to, **apart from the units that candidates take** (the first request of a candidate is reserved by `reserve`, in `fetch:<site>`; this is for the hops after it, to a site other
    than the first, and is counted in `hop:<site>`, which `reserve` does not read: a hostile redirect cannot use up the units that the site's own candidates would have used). A hop is refused when the site is stopped for
    the day, when its candidates' units are at `per_domain_per_day`, or when its hops have reached `per_domain_per_day` too. Returns `""` when the
    unit was taken, or the reason it was not: `the site is stopped for the day` (it has reached `domain_refusals` refusals) or `the site is at its limit for the day` (`per_domain_per_day`). Nothing is taken then."""
    _plan_numbers(plan, "per_domain_per_day", "domain_refusals")
    if not isinstance(site, str) or len(site) > 253 or not _SITE.fullmatch(site):
        raise KbError("a site is its lower-case registrable name")
    day = crawlplan.day_of(now, plan["timezone"])
    with _transaction(conn):
        if crawlguard.site_stopped(crawlguard.refusals_today(conn, plan, now), site, plan):
            return "the site is stopped for the day"
        if _count(conn, day, f"fetch:{site}") >= plan["per_domain_per_day"] or _count(conn, day, f"hop:{site}") >= plan["per_domain_per_day"]:
            return "the site is at its limit for the day"
        _bump(conn, day, f"hop:{site}")
        return ""


def ceilings(conn, plan, now, filed=None):
    """What the day has used of each ceiling, without changing anything: `{"day", "fetch": (used, limit), "card": (used, limit), "filed": (filed or None, limit)}`."""
    _plan_numbers(plan, "fetches_per_day", "cards_per_day", "filed_total")
    day = crawlplan.day_of(now, plan["timezone"])
    return {"day": day, "fetch": (_count(conn, day, "fetch"), plan["fetches_per_day"]), "card": (_count(conn, day, "card"), plan["cards_per_day"]), "filed": (filed, plan["filed_total"])}


def filed_total(events_by_book):
    """The number of books with a `crawl_found` event in `{book id: [event, ...]}` (each event a dictionary with its `event` name), as `filed_total` counts them. It reads no store."""
    if not isinstance(events_by_book, dict):
        raise KbError("the books' events are a table of book to events")
    total = 0
    for book, events in events_by_book.items():
        if not isinstance(book, str) or not isinstance(events, (list, tuple)):
            raise KbError("the books' events are a table of book to events")
        found = False
        for event in events:
            if not isinstance(event, dict) or not isinstance(event.get("event"), str):
                raise KbError("an event of a book is a dictionary with its name")
            found = found or event["event"] == "crawl_found"
        total += found
    return total
