"""Another open copy of a refused paper (`kb/crawlcopies.py`, plan `2026-12-12-try-another-open-copy-when-a-site-refuses-a-paper`): which works are asked about, which copy is queued, and what
happens to the rows. Every test uses a temporary queue and a fake OpenAlex; none makes a request.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlcopies`."""
import datetime
import json
import os
import tempfile
import unittest
from unittest import mock
from urllib.parse import unquote, urlsplit

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)
from engine.tests import test_crawlfetch

from kb import KbError, crawlcopies, crawlqueue, crawlrefill, crawlstate, srcopenalex, webaddr

UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 11, 16, 12, 0, 0, tzinfo=UTC)
TODAY, EARLIER = "2026-11-16", "2026-11-10"
REFUSED = "the site refused (HTTP 403)"
STOPPED = "the site it leads to is stopped for the day"
PLAN = {"timezone": "UTC", "queued_total": 1000, "queued_per_domain": 50}
PMC = "https://pmc.ncbi.nlm.nih.gov/articles/PMC1/"
OLD_PMC = "https://www.ncbi.nlm.nih.gov/pmc/articles/115"
PDF = "https://repo.example.edu/1/paper.pdf"
RECORD = "https://records.example.net/item/1"
ARXIV = "https://arxiv.org/pdf/2101.00001v2"


def place(landing=None, pdf=None, kind="repository", is_oa=True):
    return {"is_oa": is_oa, "landing_page_url": landing, "pdf_url": pdf, "source": {"type": kind}}


def site_of(host):
    return webaddr.site_of(host, frozenset({"com", "org", "net", "edu", "gov"}))


class Get:
    """A fake OpenAlex: it answers each request with the locations of the works named in it, out of `works` (`{number: [location, ...]}`)."""

    def __init__(self, works=None, status=200, body=None, titles=None):
        self.works, self.status, self.body, self.urls, self.titles = works or {}, status, body, [], titles or {}

    def __call__(self, url, headers=None, timeout=None):
        self.urls.append(url)
        asked = unquote(urlsplit(url).query).split("openalex:", 1)[1].split("&")[0].split("|")
        results = [{"id": f"https://openalex.org/{n}", "locations": self.works[n], **({"display_name": self.titles[n]} if n in self.titles else {})} for n in asked if n in self.works]
        return self.status, {}, self.body if self.body is not None else json.dumps({"results": results}).encode()


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = os.path.realpath(tmp.name)
        self.conn = crawlqueue.connect(self.dir)
        self.addCleanup(self.conn.close)
        self.added = 0

    def row(self, number="W1", status="failed", reason=REFUSED, address=None, source="openalex", day=EARLIER, topic="logic", title=None):
        self.added += 1
        address = address or f"https://doi.org/10.1/{self.added}"
        if status == "failed":
            reason = f"failed 3 times: {reason}"
        stamp = f"{day}T10:00:00Z"
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, source_id, topic, weight, depth, domain, status, reason, tries, added, updated, next_try) "
                          "VALUES (?,?,?,?,?,7,1,?,?,?,1,?,?,?)",
                          (address, address, source, f"openalex:{number}" if number else None, topic, site_of(urlsplit(address).hostname), status, reason, stamp, stamp,
                           "2026-11-17T10:00:00Z" if status == "queued" else None))
        ident = self.conn.execute("SELECT max(id) FROM candidates").fetchone()[0]
        if title is not None:
            self.conn.execute("UPDATE candidates SET title = ? WHERE id = ?", (title, ident))
        return ident

    def rows(self, where="1", *values):
        cur = self.conn.execute(f"SELECT * FROM candidates WHERE {where} ORDER BY id", values)
        return [dict(zip([d[0] for d in cur.description], r)) for r in cur.fetchall()]

    def one(self, ident):
        return self.rows("id = ?", ident)[0]

    def copies(self):
        return self.rows("found_from LIKE 'copy:%'")

    def run_pass(self, get, now=NOW, pdfs=True, plan=PLAN, held=(), blocked=(), wall_site=None):
        extra = {} if wall_site is None else {"wall_site": wall_site}
        return crawlcopies.run(self.conn, plan, get, now, pdfs=pdfs, canon_address=crawlrefill._without_keys(list(held)),
                               is_blocked=lambda a: "owner" if any(b in a for b in blocked) else None, site_of=site_of, **extra)


class Titles(Case):
    """A copy row carries a title (plan `2026-12-23-harden-the-public-lists-and-carry-titles-on-two-more-paths`, Increment D)."""

    def test_the_copy_takes_the_old_rows_title_when_it_has_one(self):
        self.row(title="The title of the row")
        self.run_pass(Get({"W1": [place(PMC)]}, titles={"W1": "The title OpenAlex gives"}))
        new, = self.copies()
        self.assertEqual(new["title"], "The title of the row")

    def test_else_the_copy_takes_the_title_of_the_work(self):
        self.row()
        self.run_pass(Get({"W1": [place(PMC)]}, titles={"W1": "The title OpenAlex gives"}))
        new, = self.copies()
        self.assertEqual(new["title"], "The title OpenAlex gives")

    def test_a_stored_title_that_is_not_text_or_not_clean_gives_way_to_the_works(self):
        for stored, expected in ((b"bytes", "The title OpenAlex gives"), ("\u200b", "The title OpenAlex gives"), ("A\x07 bell", "A bell")):
            with self.subTest(stored=stored):
                self.setUp()
                ident = self.row()
                self.conn.execute("UPDATE candidates SET title = ? WHERE id = ?", (stored, ident))
                said = self.run_pass(Get({"W1": [place(PMC)]}, titles={"W1": "The title OpenAlex gives"}))
                self.assertEqual(said["queued"], 1)
                new, = self.copies()
                self.assertEqual(new["title"], expected)

    def test_else_the_copy_has_none(self):
        self.row()
        self.run_pass(Get({"W1": [place(PMC)]}))
        new, = self.copies()
        self.assertIsNone(new["title"])


class Choosing(Case):
    def test_the_copy_is_arxiv_then_pubmed_central_then_a_repository_pdf_and_never_a_record_page(self):
        every = [place(RECORD), place(pdf=PDF), place(PMC), place(pdf=ARXIV)]
        for locations, address, key in ((every, "https://arxiv.org/abs/2101.00001", "arxiv:2101.00001"), (every[:3], PMC, PMC), (every[:2], PDF, PDF),
                                        ([place(OLD_PMC, "https://pmc.ncbi.nlm.nih.gov/articles/PMC115/pdf/a.pdf")], OLD_PMC, OLD_PMC), (every[:1], None, None)):
            with self.subTest(address=address):
                self.setUp()
                old = self.row()
                before = self.one(old)
                self.run_pass(Get({"W1": locations}))
                self.assertEqual([(c["address"], c["identity_key"]) for c in self.copies()], [(address, key)] if address else [])
                self.assertEqual(self.one(old), before)  # a row that had failed is not changed

    def test_the_new_row_takes_what_the_old_one_had_and_names_the_work_it_is_a_copy_of(self):
        self.row()
        said = self.run_pass(Get({"W1": [place(PMC)]}))
        self.assertEqual((said["asked"], said["queued"], said["refused"]), (1, 1, None))
        new, = self.copies()
        self.assertEqual((new["status"], new["source"], new["source_id"], new["found_from"], new["topic"], new["weight"], new["depth"]),
                         ("queued", "openalex", "openalex:W1", "copy:openalex:W1", "logic", 7, 1))

    def test_a_copy_put_off_for_the_day_is_put_off_for_the_day_of_the_plans_timezone(self):
        self.row()
        plan = dict(PLAN, timezone="Pacific/Auckland")  # UTC+13: 12:00 UTC on the 16th is already the 17th there
        get = Get({"W1": [place(pdf="https://repo.example/a.pdf")]})
        asked = []
        for hours in (-2, 0, 13):  # 23:00 of the 16th there, 01:00 of the 17th (the same UTC day), 14:00 of the 17th (another UTC day)
            self.run_pass(get, plan=plan, pdfs=False, now=NOW + datetime.timedelta(hours=hours))
            asked.append(len(get.urls))
        self.assertEqual(asked, [1, 2, 2])

    def test_a_location_not_marked_open_and_a_resolver_address_are_no_copy(self):
        self.row()
        self.run_pass(Get({"W1": [place(PMC, is_oa=False), place(pdf="https://doi.org/10.1/x.pdf"), place(pdf="https://hdl.handle.net/1/2"), place(pdf="https://www.doi.org/10.1/y.pdf"), place(pdf=PDF, kind="journal")]}))
        self.assertEqual(self.copies(), [])

    def test_no_copy_is_on_the_domain_of_the_refused_address(self):
        self.row(address="https://www.example.edu/paper")
        self.run_pass(Get({"W1": [place(pdf=PDF)]}))
        self.assertEqual(self.copies(), [])

    def test_no_copy_is_on_a_site_charged_a_refusal_on_the_day_of_the_row_or_of_the_lookup(self):
        for day in (EARLIER, TODAY):
            with self.subTest(day=day):
                self.setUp()
                self.row()  # a resolver's address: the site that answered is only known by the counter
                self.conn.execute("INSERT INTO counters(day, key, n) VALUES (?, 'refusal:nih.gov', 1)", (day,))
                self.run_pass(Get({"W1": [place(PMC), place(pdf=PDF)]}))
                self.assertEqual([c["address"] for c in self.copies()], [PDF])

    def test_a_refusal_of_a_site_on_another_day_turns_no_copy_away(self):
        self.row()
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-01', 'refusal:nih.gov', 1)")
        self.run_pass(Get({"W1": [place(PMC)]}))
        self.assertEqual([c["address"] for c in self.copies()], [PMC])

    def test_a_blocked_address_and_one_that_holds_the_key_are_passed_over_for_the_next(self):
        self.row()
        secret = "kQ9xT3vLmN8pR2sW"
        self.run_pass(Get({"W1": [place("https://pmc.ncbi.nlm.nih.gov/articles/PMC1/?t=" + secret), place(pdf="https://bad.example.net/x.pdf"), place(pdf=PDF)]}),
                      held=[secret], blocked=["bad.example"])
        self.assertEqual([c["address"] for c in self.copies()], [PDF])
        self.assertNotIn(secret, json.dumps(self.rows()))

    def test_with_pdfs_off_no_pdf_copy_is_taken_and_the_work_is_asked_again_another_day(self):
        self.row()
        get = Get({"W1": [place(pdf=ARXIV), place(pdf=PDF)]})
        self.run_pass(get, pdfs=False)
        self.run_pass(get, pdfs=False)
        self.assertEqual((self.copies(), len(get.urls)), ([], 1))
        self.run_pass(get, now=NOW + datetime.timedelta(days=1))
        self.assertEqual(([c["identity_key"] for c in self.copies()], len(get.urls)), (["arxiv:2101.00001"], 2))


    def test_with_pdfs_off_a_work_left_with_only_pdf_copies_is_marked_so_for_that_day_only(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D
        self.row()
        self.run_pass(Get({"W1": [place(pdf=ARXIV), place(pdf=PDF)]}), pdfs=False)
        self.assertTrue(crawlstate.pdf_only(self.conn, "W1", TODAY))
        self.assertFalse(crawlstate.pdf_only(self.conn, "W1", "2026-11-17"))

    def test_no_such_mark_when_a_pubmed_central_copy_is_queued_or_no_copy_is_left(self):
        self.row("W1")
        self.row("W2")
        self.run_pass(Get({"W1": [place("https://pmc.ncbi.nlm.nih.gov/articles/PMC1/"), place(pdf=PDF)], "W2": [place(is_oa=False)]}), pdfs=False)
        self.assertEqual(len(self.copies()), 1)
        for work in ("W1", "W2"):
            self.assertFalse(crawlstate.pdf_only(self.conn, work, TODAY), work)
        self.row("W3")
        self.run_pass(Get({"W3": [place(pdf=PDF)]}), pdfs=True)
        self.assertFalse(crawlstate.pdf_only(self.conn, "W3", TODAY))

    def test_no_such_mark_when_a_pubmed_central_copy_was_found_and_not_queued(self):
        # a PMC copy that is blocked today may be queued another day: the request waits for it
        self.row()
        self.run_pass(Get({"W1": [place(pdf=PDF), place("https://pmc.ncbi.nlm.nih.gov/articles/PMC1/")]}), pdfs=False, blocked=("pmc.ncbi",))
        self.assertEqual(self.copies(), [])
        self.assertFalse(crawlstate.pdf_only(self.conn, "W1", TODAY))

WALL = "the site asked for a bot check"
REPO = "example.edu"          # the registrable domain of `repo.example.edu`


class BotChecks(Case):
    """A row whose book was a bot check is a refusal (plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment B)."""

    def wall(self, number="W1", day=EARLIER, source="openalex", address=None):
        ident = self.row(number=number, status="failed", reason=WALL, address=address or "https://doi.org/10.1/wall", source=source, day=day)
        self.conn.execute("UPDATE candidates SET reason = ?, book_id = 'BOOK', tries = 1 WHERE id = ?", (WALL, ident))      # the reason is the fixed one, with no `failed N times`
        return ident

    def of_repo(self, row):
        return REPO

    def test_the_reason_is_read_as_a_refusal_with_and_without_the_failed_times_prefix(self):
        self.assertEqual(crawlcopies.REFUSED.fullmatch(WALL) is not None, True)
        self.assertIsNotNone(crawlcopies.REFUSED.fullmatch("failed 3 times: " + WALL))
        for other in ("the site asked for a bot check and more", "the site asked", "rejected: " + WALL, ""):
            self.assertIsNone(crawlcopies.REFUSED.fullmatch(other))

    def test_a_wall_row_of_an_openalex_work_gets_one_copy_queued_and_stays_failed_with_its_book(self):
        old = self.wall()
        said = self.run_pass(Get({"W1": [place(PMC)]}), wall_site=self.of_repo)
        self.assertEqual((said["asked"], said["queued"]), (1, 1))
        self.assertEqual([c["address"] for c in self.copies()], [PMC])
        row = self.one(old)
        self.assertEqual((row["status"], row["reason"], row["book_id"]), ("failed", WALL, "BOOK"))

    def test_a_wall_row_that_is_not_openalex_gets_no_lookup(self):
        self.wall(source="arxiv")
        self.conn.execute("UPDATE candidates SET source_id = NULL")
        get = Get({"W1": [place(PMC)]})
        self.assertIsNone(self.run_pass(get, wall_site=self.of_repo))
        self.assertEqual((self.copies(), get.urls), ([], []))

    def test_a_wall_row_is_asked_about_once(self):
        self.wall()
        get = Get({"W1": [place(PMC)]})
        self.run_pass(get, wall_site=self.of_repo)
        self.assertIsNone(self.run_pass(get, wall_site=self.of_repo))
        self.assertEqual(len(get.urls), 1)

    def test_no_copy_is_at_the_site_that_served_the_wall_for_a_row_of_today_of_last_week_and_a_reopened_one(self):
        for label, day, counter in (("today, counted", TODAY, TODAY), ("last week, not counted", EARLIER, None), ("reopened, not counted", TODAY, None)):
            with self.subTest(label=label):
                self.setUp()
                self.wall(day=day)                                              # the first address is a resolver: doi.org
                if counter:
                    self.conn.execute("INSERT INTO counters(day, key, n) VALUES (?, ?, 1)", (counter, f"refusal:{REPO}"))
                self.run_pass(Get({"W1": [place(pdf=PDF), place(pdf=PDF.replace("repo.example.edu", "other.example.org"))]}), wall_site=self.of_repo)
                self.assertEqual([c["address"] for c in self.copies()], ["https://other.example.org/1/paper.pdf"])

    def test_without_the_stored_site_the_repository_would_have_been_taken_and_that_is_what_the_function_prevents(self):
        self.wall()
        self.run_pass(Get({"W1": [place(pdf=PDF)]}))
        self.assertEqual([c["address"] for c in self.copies()], [PDF])          # no `wall_site` given: the old behaviour for the other reasons

    def test_a_wall_site_that_is_none_or_fails_excludes_nothing_and_does_not_stop_the_lookup(self):
        for fn in (lambda row: None, lambda row: "", lambda row: (_ for _ in ()).throw(KbError("no book"))):
            with self.subTest(fn=fn):
                self.setUp()
                self.wall()
                self.run_pass(Get({"W1": [place(pdf=PDF)]}), wall_site=fn)
                self.assertEqual([c["address"] for c in self.copies()], [PDF])

    def test_the_function_is_asked_only_about_wall_rows(self):
        self.row()                                                              # an HTTP refusal
        asked = []
        self.run_pass(Get({"W1": [place(PMC)]}), wall_site=lambda row: asked.append(row["id"]) or REPO)
        self.assertEqual(asked, [])


class Rows(Case):
    def test_a_row_queued_for_another_try_is_given_up_when_its_copy_is_queued(self):
        for reason in (REFUSED, "the site refused (HTTP 429)", "the site refused (HTTP 401)", "the site refused (HTTP 451)", STOPPED):
            with self.subTest(reason=reason):
                self.setUp()
                old = self.row(status="queued", reason=reason)
                before = self.one(old)
                self.run_pass(Get({"W1": [place(PMC)]}))
                after = self.one(old)
                self.assertEqual((after["status"], after["next_try"], after["reason"], after["updated"]), ("failed", None, reason, before["updated"]))
                self.assertEqual(len(self.copies()), 1)

    def test_with_no_copy_a_queued_row_keeps_its_tries(self):
        old = self.row(status="queued")
        before = self.one(old)
        self.run_pass(Get({"W1": [place(RECORD)]}))
        self.assertEqual(self.one(old), before)

    def test_a_copy_the_queue_already_holds_gives_up_the_old_row_only_when_that_row_may_still_be_fetched(self):
        for status, given_up in (("queued", True), ("kept", True), ("fetching", True), ("rejected", False), ("failed", False), ("blocked", False)):
            with self.subTest(status=status):
                self.setUp()
                old = self.row(status="queued")
                self.conn.execute("INSERT INTO candidates(identity_key, address, source, status, added, updated) VALUES (?,?,'web-search',?,?,?)", (PMC, PMC, status, TODAY, TODAY))
                self.run_pass(Get({"W1": [place(PMC), place(pdf=PDF)]}))
                self.assertEqual(self.one(old)["status"], "failed" if given_up else "queued")
                self.assertEqual(self.copies(), [])  # one copy only: no second when the first is held

    def test_a_work_is_asked_about_once_also_after_its_row_is_refused_again(self):
        old = self.row(status="queued")
        get = Get({"W1": [place(RECORD)]})
        self.run_pass(get)
        self.conn.execute("UPDATE candidates SET status = 'failed', reason = ? WHERE id = ?", (f"failed 3 times: {REFUSED}", old))
        self.assertIsNone(self.run_pass(get, now=NOW + datetime.timedelta(days=3)))
        self.assertEqual(len(get.urls), 1)

    def test_a_work_that_the_answer_does_not_hold_is_asked_about_once(self):
        self.row()
        get = Get({})
        self.run_pass(get)
        self.run_pass(get, now=NOW + datetime.timedelta(days=1))
        self.assertEqual(len(get.urls), 1)

    def test_a_capped_copy_is_asked_about_again_another_day_and_not_the_same_day(self):
        old = self.row(status="queued")
        get = Get({"W1": [place(PMC)]})
        full = dict(PLAN, queued_total=1)
        self.run_pass(get, plan=full)
        self.run_pass(get, plan=full)
        self.assertEqual((self.copies(), len(get.urls), self.one(old)["status"]), ([], 1, "queued"))
        self.run_pass(get, now=NOW + datetime.timedelta(days=1))
        self.assertEqual(len(self.copies()), 1)

    def test_a_row_of_another_source_or_cause_is_not_asked_about(self):
        self.row("W1", source="web-search")
        self.row("W2", reason="a redirect was refused")
        self.row("W3", reason="the site it leads to is at its limit for the day")
        self.row("W4", reason="timed out")
        self.row("W5", status="kept")
        self.row(None)
        get = Get()
        self.assertIsNone(self.run_pass(get))
        self.assertEqual(get.urls, [])

    def test_one_request_for_at_most_twenty_works_the_oldest_first_with_only_their_ids(self):
        for n in range(1, 26):
            self.row(f"W{n}")
        get = Get()
        self.run_pass(get)
        url, = get.urls
        self.assertEqual(unquote(url), "https://api.openalex.org/works?filter=openalex:" + "|".join(f"W{n}" for n in range(1, 21)) + "&per_page=20&select=id,display_name,locations")


class RequestLinks(Case):
    """The link of a request for one work follows the copy queued after a refusal (plan `2026-12-17-let-an-agent-ask-for-one-specific-paper`, increment C)."""
    REQUEST = "0123456789abcdef"

    def test_the_link_of_a_made_row_moves_to_the_new_copy(self):
        for status in ("queued", "failed"):
            with self.subTest(status=status):
                self.setUp()
                old = self.row(status=status)
                crawlstate.link_work(self.conn, self.REQUEST, old, made=True)
                self.run_pass(Get({"W1": [place(PMC)]}))
                [copy] = self.copies()
                self.assertEqual(crawlstate.work_links(self.conn), {self.REQUEST: (copy["id"], True)})

    def test_to_a_copy_the_queue_already_held_it_moves_as_a_row_not_made_for_it(self):
        old = self.row(status="queued")
        crawlstate.link_work(self.conn, self.REQUEST, old, made=True)
        cur = self.conn.execute("INSERT INTO candidates(identity_key, address, source, status, added, updated) VALUES (?,?,'web-search','queued',?,?)", (PMC, PMC, TODAY, TODAY))
        self.run_pass(Get({"W1": [place(PMC)]}))
        self.assertEqual(crawlstate.work_links(self.conn), {self.REQUEST: (cur.lastrowid, False)})

    def test_with_no_copy_the_link_stays(self):
        old = self.row(status="queued")
        crawlstate.link_work(self.conn, self.REQUEST, old, made=True)
        self.run_pass(Get({"W1": [place(RECORD)]}))
        self.assertEqual(crawlstate.work_links(self.conn), {self.REQUEST: (old, True)})

    def test_a_copy_for_a_row_with_no_request_is_linked_to_nothing(self):
        self.row(status="queued")
        self.run_pass(Get({"W1": [place(PMC)]}))
        self.assertEqual(crawlstate.work_links(self.conn), {})


class SourceFaults(Case):
    def test_a_refusal_or_a_bad_answer_changes_no_row_and_no_mark_and_turns_the_source_off(self):
        for get, day_long in ((Get(status=403), True), (Get(body=b"not json"), True), (Get(body=b'{"results": 3}'), True),
                              (Get(body=b'{"results": [{"id": "https://openalex.org/W1"}]}'), True)):
            with self.subTest(status=get.status, body=get.body):
                self.setUp()
                self.row(status="queued")
                before = self.rows()
                said = self.run_pass(get)
                self.assertTrue(said["refused"])
                self.assertEqual(self.rows(), before)
                self.assertEqual(self.conn.execute("SELECT day, key FROM counters").fetchall(), [(TODAY, "source_off:openalex")] if day_long else [])
                self.assertIsNone(self.run_pass(get))  # off for the rest of the day
                self.assertEqual(len(get.urls), 1)

    def test_a_network_failure_changes_no_row_and_does_not_turn_the_source_off_for_the_day(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D, step 2a
        self.row(status="queued")
        before = self.rows()
        urls = []

        def down(url, headers=None, timeout=None):
            urls.append(url)
            raise srcopenalex.NetworkFailed("the request was refused or failed")
        self.assertTrue(self.run_pass(down)["refused"])
        self.assertEqual(self.rows(), before)
        self.assertEqual(self.conn.execute("SELECT day, key FROM counters").fetchall(), [])
        get = Get({"W1": [place(PMC)]})
        self.assertEqual(self.run_pass(get)["queued"], 1)                 # the next run asks again
        self.assertEqual((len(urls), len(get.urls)), (1, 1))


class KeptCopy(test_crawlfetch.StepCase):
    def test_a_kept_copy_is_a_book_whose_manifest_holds_its_address_and_whose_event_names_the_work(self):
        self.doc("/copy")
        ident = self.add("/copy", found_from="copy:openalex:W1")
        with mock.patch.object(test_crawlfetch.crawlfetch.srcopenalex, "is_pmc_article", lambda url: True):  # an article page: the fake network has no host of that name
            self.run_step()
        book = self.row(ident)["book_id"]
        self.assertEqual(self.store.read_book(book)["identity_keys"]["url"], "http://a.test/copy")
        found = next(e for e in self.store.read_events(book) if e["event"] == "crawl_found")
        self.assertEqual((found["source"], found["found_from"]), ("openalex", "copy:openalex:W1"))


if __name__ == "__main__":
    unittest.main()
