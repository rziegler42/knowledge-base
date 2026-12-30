"""Another open copy of a paper that a site refused (`docs/specs/population.md`, "Another copy after a refusal"; the plan `2026-12-12-try-another-open-copy-when-a-site-refuses-a-paper`).

`run` takes the works of OpenAlex whose row says that a site refused it, or that the site it leads to is stopped for the day, asks OpenAlex for their locations (one request for at most `BATCH` works) and queues
the best open copy of each as a new row, with the title of the old row or, failing that, of the work (asked for in the same request). **It gets past no refusal:** only a copy that OpenAlex lists as open, and no address queued is at a site that refused: not on the domain of the refused address, nor on one
charged a refusal on the day of the row or of this lookup (which covers the site that answered after a redirect; the row does not keep it). The rule is of the address queued: where its redirects lead is held by
the fetch's own limits, which turn away a site that is stopped or at its limit. A work is asked about once: a counter that never resets records it
(`copy:<work>` under the day `permanent`), and one under a day where it should be asked again another day. It changes rows and counters only through `crawlstate`, and adds rows through `crawlqueue`."""
import datetime
import re
from urllib.parse import urlsplit

from . import KbError, crawlplan, crawlqueue, crawlstate, srcopenalex

BATCH = 20                  # the works of one request, and so of one run
SOURCE_OFF = "source_off:openalex"       # the counter that discovery keeps for a source that refused today
REFUSED = re.compile(r"(?:failed [0-9]+ times: )?(?:the site refused \(HTTP (?:401|403|429|451)\)|the site it leads to is stopped for the day|" + re.escape(crawlstate.BOT_CHECK_ROW) + ")")
HELD = ("queued", "fetching", "kept")    # a copy the queue already holds in one of these is as good as queued
_STAMP = "%Y-%m-%dT%H:%M:%SZ"


def _eligible(conn, today):
    """`{work number: [its eligible rows]}` for at most `BATCH` works that have not been looked up, in the order of their oldest rows."""
    works = {}
    cur = conn.execute("SELECT * FROM candidates WHERE source = 'openalex' AND source_id LIKE 'openalex:W%' AND status IN ('queued', 'failed') AND reason IS NOT NULL ORDER BY id")
    names = [d[0] for d in cur.description]
    for values in cur.fetchall():
        row = dict(zip(names, values))
        number = srcopenalex.work_number(row["source_id"])
        if number is None or not REFUSED.fullmatch(row["reason"]):
            continue
        if number not in works:
            if len(works) == BATCH or crawlstate.copy_looked_up(conn, number, today):
                continue
            works[number] = []
        works[number].append(row)
    return works


def _is_wall(row):
    return re.fullmatch(r"(?:failed [0-9]+ times: )?" + re.escape(crawlstate.BOT_CHECK_ROW), row["reason"] or "") is not None


def _refusing_sites(conn, rows, zone, now, wall_site=None):
    """The sites no copy of these rows may be on: each row's own, the site that served the wall of a bot-check row (`wall_site(row)`, read from what is stored, so that a row of any day and a row that was reopened are
    excluded as one seen today), and every site charged a refusal on the plan's day of a row's last change or of `now`."""
    sites = {row["domain"] for row in rows}
    for row in rows:
        if wall_site is not None and _is_wall(row):
            try:
                site = wall_site(row)
            except (KbError, ValueError, OSError):
                site = None
            if isinstance(site, str) and site:
                sites.add(site)
    days = {crawlplan.day_of(now, zone)}
    for row in rows:
        try:
            days.add(crawlplan.day_of(datetime.datetime.strptime(row["updated"], _STAMP).replace(tzinfo=datetime.timezone.utc), zone))
        except (TypeError, ValueError):
            pass
    for day in days:
        sites |= {key[8:] for (key,) in conn.execute("SELECT key FROM counters WHERE day = ? AND substr(key, 1, 8) = 'refusal:'", (day,))}
    return sites


def _place(conn, plan, number, rows, copies, *, stamp, today, pdfs, canon_address, is_blocked, site_of, sites, title=None):
    """Queue the best of `copies` for the work and give up its queued rows, or record that there is none. Returns 1 when a row was queued. The row queued carries the old row's title,
    cleaned as a title from the source is, when something usable is left of it, else `title` (the work's, from the lookup), else none."""
    old = rows[0]
    stored = srcopenalex.title_of(old.get("title"))       # cleaned as a title from the source is, so a stored value that the queue would not take falls back to the work's
    title = stored or title
    limits = {"queued_total": plan["queued_total"], "queued_per_domain": plan["queued_per_domain"]}
    pdf_left = False
    for kind, address, identity_key in copies:
        if kind != "pmc" and not pdfs:
            pdf_left = True
            continue
        try:
            canonical = canon_address(address)
            site = site_of(urlsplit(canonical).hostname or "")
        except (KbError, ValueError):
            continue
        if site in sites or is_blocked(canonical):
            continue
        candidate = {"address": address, "source": "openalex", "source_id": old["source_id"], "found_from": f"copy:{old['source_id']}", "topic": old["topic"], "weight": old["weight"], "depth": old["depth"]}
        if identity_key:
            candidate["identity_key"] = identity_key
        if isinstance(title, str) and title:
            candidate["title"] = title
        said = crawlqueue.enqueue(conn, candidate, canon_address=canon_address, site_of=site_of, limits=limits, now=stamp)
        if said == "capped":
            crawlstate.mark_copy(conn, number, today)
            return 0
        if said == "duplicate":
            held = conn.execute("SELECT status FROM candidates WHERE identity_key = ?", (identity_key or canonical,)).fetchone()
            if held is None or held[0] not in HELD:
                break
        elif said != "queued":
            continue
        for row in rows:
            if row["status"] == "queued":
                crawlstate.give_up(conn, row["id"])
        new = conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (identity_key or canonical,)).fetchone()
        if new is not None:           # a request for the work is served by the copy from now
            crawlstate.move_work_links(conn, {row["id"] for row in rows}, new[0], made=said == "queued")
        crawlstate.mark_copy(conn, number)
        return 1 if said == "queued" else 0
    crawlstate.mark_copy(conn, number, today if pdf_left else None)
    if pdf_left and not any(kind == "pmc" for kind, _address, _key in copies):
        # only PDF copies were left: a request for the work can end while PDF files are off (`crawlworks._refused`); a PubMed Central copy
        # that was found and not queued today (its site refused or blocked, or the placing stopped early) may be queued another day
        crawlstate.mark_pdf_only(conn, number, today)
    return 0


def run(conn, plan, get, now, *, pdfs, canon_address, is_blocked, site_of, wall_site=None):
    """One pass, at most one request through `get` (a source's `get`). `now` is an aware time. `pdfs` says whether PDF files are taken; `canon_address`, `is_blocked` and `site_of` are the ones discovery
    queues with. Returns None when nothing was asked, else `{"asked": works, "queued": rows, "refused": reason or None}`; a refusal of OpenAlex changes no row and no mark of a work, and one for the
    day is written as discovery writes it. `wall_site(row)` (optional) gives the site that served the bot check of a row whose reason is `crawlstate.BOT_CHECK_ROW`, or none."""
    stamp = now.astimezone(datetime.timezone.utc).strftime(_STAMP)
    utc_day = stamp[:10]                                  # the day of the source's counter, as discovery counts it
    today = crawlplan.day_of(now, plan["timezone"])        # the day of a work put off, as the crawl counts its own
    if crawlstate.source_off(conn, utc_day, SOURCE_OFF):
        return None
    works = _eligible(conn, today)
    if not works:
        return None
    try:
        found = srcopenalex.copies(list(works), get)
    except srcopenalex.SourceRefused as refused:
        if refused.for_day is not False:
            crawlstate.note_source_off(conn, utc_day, SOURCE_OFF)
        return {"asked": len(works), "queued": 0, "refused": refused.reason}
    queued = 0
    for number, rows in works.items():
        work = found.get(number, {"copies": [], "title": None})
        queued += _place(conn, plan, number, rows, work["copies"], title=work["title"], stamp=stamp, today=today, pdfs=pdfs, canon_address=canon_address, is_blocked=is_blocked, site_of=site_of,
                         sites=_refusing_sites(conn, rows, plan["timezone"], now, wall_site))
    return {"asked": len(works), "queued": queued, "refused": None}
