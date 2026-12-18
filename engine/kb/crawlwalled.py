"""The works whose page was a bot check and that have no other copy (`kb crawl-walled`; plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment C).

**Read only.** It reads the candidate queue (opened `mode=ro` by `crawlstatus.open_queue`), the counters through `crawlstate`, the events and the root file of the library's books, and `docs/specs/walled-sites.md`; it writes nothing and
makes no request. A row is a **wall row** when it is `failed` with `crawlstate.BOT_CHECK_ROW` as its reason (with or without `failed N times:`, as `crawlcopies.REFUSED` reads it).

The first part is the works with no other copy, one line each: a wall row of an OpenAlex work **is listed** when its lookup of another open copy was made (`copy:<work>`, day `permanent`) and queued none (no other row of the queue has
`found_from` `copy:<source id>` while still queued, fetching, kept or ended some other way than `failed` or `blocked`: a copy that failed, as a bot check or a refusal, is no copy, and a work whose copy was a bot check too is listed once); it is **counted as waiting** and not listed when the lookup is still to be made; a wall row of any other source is listed with `no lookup is possible`. The line has the address, the title of the
book if it has one, the topic the work was found for, the site that served the wall, and that state. **The second part is one line for each site that served a wall:** the number of walls, the day of the first (the `at` of the
`crawl_rejected` event of each row's book, which the judge wrote when it saw the wall and which a reopening never changes), how many walls have no such day, and `new` when the spec of walled sites has no entry for the site.
The site is the registrable domain of `address_final` of the book's `filed` event (`crawljudge.wall_site`), never a resolver and never the row's `domain`; a row whose book gives none is counted under `unknown`. Every text that a
site or an agent sent (address, title, topic) is printed through `textutil.clean` and `placement.plain`."""
import os
import re

from . import KbError, crawlcopies, crawljudge, crawlstate, crawlstatus, placement, srcopenalex, textutil, webaddr

SPEC = os.path.join("docs", "specs", "walled-sites.md")
UNKNOWN = "unknown"
NO_LOOKUP = "no lookup is possible"
LOOKED_UP = "another copy was looked for and none was found"
SHOWN = 300                                             # characters of an address, a title or a topic
_HEADING = re.compile(r"^###[ \t]+(.+?)[ \t]*$", re.M)


def _shown(value, limit=SHOWN):
    return placement.plain(textutil.clean(value, limit), limit) if isinstance(value, str) else ""


def _is_wall(reason):
    return re.fullmatch(r"(?:failed [0-9]+ times: )?" + re.escape(crawlstate.BOT_CHECK_ROW), reason or "") is not None


def known_sites(spec_text, suffixes=None):
    """The sites the spec of walled sites has an entry for: each `###` heading, taken as a site by its registrable domain. None for a spec that is missing (a text that is not text)."""
    if not isinstance(spec_text, str):
        return None
    found = set()
    for title in _HEADING.findall(spec_text):
        word = (title.split() or [""])[0].strip("`").lower()          # the first word: `### example.org (Anubis)` names example.org
        try:
            found.add(webaddr.site_of(word, suffixes) if word else word)
        except (KbError, ValueError):
            continue
    return found


def _book_title(store, book):
    try:
        title = store.read_book(book).get("title")
    except (KbError, OSError, ValueError, AttributeError):
        return ""
    return _shown(title)


def _first_day(store, book):
    """The day (`YYYY-MM-DD`) of the earliest `crawl_rejected` event of the book, or None."""
    try:
        days = [e["at"][:10] for e in store.read_events(book) if isinstance(e, dict) and e.get("event") == "crawl_rejected" and isinstance(e.get("at"), str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", e["at"])]
    except (KbError, OSError, ValueError):
        return None
    return min(days) if days else None


def read(conn, store, spec_text=None, suffixes=None):
    """`{"counts": {"walls", "listed", "waiting"}, "works": [...], "sites": [...], "spec": bool}` from a connection to the queue and a library store. Writes nothing."""
    cur = conn.execute("SELECT * FROM candidates WHERE status = 'failed' ORDER BY id")
    names = [d[0] for d in cur.description]
    rows = [dict(zip(names, values)) for values in cur.fetchall()]
    walls = [row for row in rows if _is_wall(row["reason"])]
    known = known_sites(spec_text, suffixes)
    works, waiting, by_site, listed = [], 0, {}, set()
    for row in walls:
        book = row["book_id"] if isinstance(row["book_id"], str) and row["book_id"] else None
        site = crawljudge.wall_site(store, book, suffixes) if book else None
        site = site or UNKNOWN
        entry = by_site.setdefault(site, {"site": site, "walls": 0, "days": [], "no_day": 0})
        entry["walls"] += 1
        day = _first_day(store, book) if book else None
        if day:
            entry["days"].append(day)
        else:
            entry["no_day"] += 1
        number = srcopenalex.work_number(row["source_id"]) if row["source"] == "openalex" else None
        if number is None:
            state = NO_LOOKUP
        elif conn.execute("SELECT 1 FROM candidates WHERE found_from = ? AND id != ? AND status NOT IN ('failed', 'blocked') LIMIT 1", (f"copy:{row['source_id']}", row["id"])).fetchone():
            continue                                             # a lookup queued a copy that is still a way to the work (queued, fetching, kept or done): the work is not left without one
        elif row["source_id"] in listed:
            continue                                             # a copy of the work that was a bot check too: the work is listed once
        elif crawlstate.copy_looked_up(conn, number, "permanent"):
            state = LOOKED_UP
        else:
            waiting += 1
            continue
        if number is not None:
            listed.add(row["source_id"])
        works.append({"address": _shown(row["address"]), "title": _book_title(store, book) if book else "", "topic": _shown(row["topic"]), "site": site, "state": state})
    sites = [{"site": e["site"], "walls": e["walls"], "first_day": min(e["days"]) if e["days"] else None, "no_day": e["no_day"], "new": known is None or e["site"] not in known}
             for e in sorted(by_site.values(), key=lambda e: (-e["walls"], e["site"]))]
    return {"counts": {"walls": len(walls), "listed": len(works), "waiting": waiting}, "works": works, "sites": sites, "spec": known is not None}


def render(report):
    """The text printed: the counts first, then one line for each work, then one for each site."""
    counts = report["counts"]
    out = [f"bot-check rows: {counts['walls']}; listed (no other copy): {counts['listed']}; waiting for a lookup: {counts['waiting']}"]
    for w in report["works"]:
        out.append(f"{w['address']} | {w['title'] or 'no title'} | topic: {w['topic'] or 'none'} | site: {w['site']} | {w['state']}")
    out.append("sites that served a bot check:" if report["sites"] else "no site served a bot check")
    if not report["spec"]:
        out.append(f"({SPEC} does not exist yet, so every site reads as new)")
    for s in report["sites"]:
        day = f"first {s['first_day']}" if s["first_day"] else "no day known"
        gap = f", {s['no_day']} with no day" if s["no_day"] and s["first_day"] else ""
        out.append(f"{s['site']}: {s['walls']} walls, {day}{gap}{', new' if s['new'] else ''}")
    return "\n".join(_line(line) for line in out) + "\n"


def _line(text):
    return text.replace("\n", " ").replace("\r", " ")


def command(index_root, store, repo_root, suffixes=None):
    """Read the queue (read only) and the spec and return the text to print; a queue that is missing or cannot be read is a `KbError` with its fixed reason."""
    opened = crawlstatus.open_queue(index_root)
    if opened.status != "ok":
        raise KbError(f"the queue cannot be read ({opened.status}{': ' + opened.reason if opened.reason else ''})")
    try:
        try:
            with open(os.path.join(repo_root, SPEC), encoding="utf-8") as f:
                spec_text = f.read(1_000_000)
        except (OSError, UnicodeDecodeError):
            spec_text = None
        return render(read(opened.conn, store, spec_text, suffixes))
    finally:
        opened.conn.close()
