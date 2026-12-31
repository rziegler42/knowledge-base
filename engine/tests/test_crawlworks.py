"""A crawl run serving the requests for one specific work (`kb/crawlworks.py` and what it changes in the queue's state and the fetch; plan
`2026-12-17-let-an-agent-ask-for-one-specific-paper`, increment C). Every store, queue and library here is made in a temporary folder, and
OpenAlex is a fake."""

import datetime
import json
import os
import sqlite3
import unittest
from unittest import mock
from urllib.parse import unquote, urlsplit

from engine.tests import test_crawlcopies, test_crawlfetch
from kb import KbError, agentworks, card, crawlbooks, crawlcopies, crawlfetch, crawlguard, crawlplan, crawlqueue, crawlrefill, crawlstate, crawlworks, srcopenalex, stages, webaddr

BOUND = {"requests_per_day": 10, "request_lookups_per_day": 30, "requests_open": 30}
TITLE = "Using Lanchester attrition laws for combat prediction in StarCraft"
DOI = "10.1609/aiide.v11i1.12780"
PDF = "https://repo.example.edu/1/paper.pdf"
OTHER_PDF = "https://papers.example.org/2/paper.pdf"
RECORD = "https://records.example.net/item/1"
PMC = "https://pmc.ncbi.nlm.nih.gov/articles/PMC1234567/"
DIGEST = test_crawlfetch.DIGEST


def place(landing=None, pdf=None, is_oa=True):
    return {"is_oa": is_oa, "landing_page_url": landing, "pdf_url": pdf}


def work(number=1, doi=DOI, title=TITLE, locations=(place(RECORD, PDF),)):
    return {"id": f"https://openalex.org/W{number}", "doi": f"https://doi.org/{doi}" if doi else None, "display_name": title, "locations": list(locations)}


class Get:
    """A fake OpenAlex: a DOI is answered with `by_doi`, a search with `found`, and every address asked for is kept."""

    def __init__(self, by_doi=None, found=(), status=None, headers=None):
        self.by_doi, self.found, self.status, self.headers, self.urls = by_doi or {}, list(found), status, headers or {}, []

    def __call__(self, url, headers=None, timeout=None):
        self.urls.append(url)
        if self.status is not None:
            return self.status, self.headers, b""
        parts = urlsplit(url)
        if parts.path.startswith("/works/doi:"):
            answer = self.by_doi.get(unquote(parts.path[len("/works/doi:"):]))
            return (404, {}, b"") if answer is None else (200, {}, json.dumps(answer).encode())
        return 200, {}, json.dumps({"results": self.found}).encode()


def site_of(host):
    return webaddr.site_of(host, frozenset({"com", "org", "net", "edu", "gov", "test"}))


class Case(test_crawlfetch.StepCase):
    def setUp(self):
        super().setUp()
        self.plan.update(requests_per_day=10, request_lookups_per_day=30)
        self.blocked_words = ()
        self.slept = []

    def ask(self, kind="doi", value=DOI, seconds=0):
        now = self.now + datetime.timedelta(seconds=seconds)
        return agentworks.add(self.index, kind=kind, value=value, reason="cited", project="sc2bot", bound=BOUND, now=now)["id"]

    def serve(self, get=None, pdfs=True):
        return crawlworks.run(self.conn, self.plan, self.index, self.now, open_store=lambda: self.store, get=get or Get(), pdfs=pdfs,
                              canon_address=webaddr.canon_address,
                              is_blocked=lambda a: "owner" if any(b in a for b in self.blocked_words) else None,
                              site_of=site_of, sleep=self.slept.append)

    def request(self, ident):
        return next(r for r in agentworks.listing(self.index) if r["id"] == ident)

    def ended(self, ident):
        r = self.request(ident)
        state = "waiting" if r["state"] in ("fetching", "being read in") else r["state"]      # here only open or how it ended matters
        return state, r["why"], r["book"]

    def rows(self):
        cur = self.conn.execute("SELECT * FROM candidates ORDER BY id")
        return [dict(zip([d[0] for d in cur.description], r)) for r in cur.fetchall()]

    def queued(self, address, status="queued", reason=None, book=None, source="openalex", source_id=None, key=None):
        site = site_of(urlsplit(address).hostname)
        stamp = "2026-11-16T09:00:00Z"
        cur = self.conn.execute("INSERT INTO candidates(identity_key, address, source, source_id, found_from, topic, domain, weight, status, reason, book_id, added, updated) "
                                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (key or address, address, source, source_id, "a query", "logic", site, 5, status, reason, book, stamp, stamp))
        return cur.lastrowid

    def book(self, key=None, state="active", title="A held work", events=(), filed=None):
        book = self.store.create_book(title=title, kind="preprint", auto_filed=True)
        if state == "active" if filed is None else filed:       # an active held book holds a filed file (`crawlworks.holds_file`); a weeded one stands for a failed capture, which holds none
            version = self.store.add_version(book)
            stages.mark(self.store, book, version, "fetched", "done")
        if key:
            self.ident.register(key[0], key[1], book)
        for name, data in events:
            self.store.append_event(book, name, **data)
        if state != "active":
            self.store.set_state(book, state)
        return book


class Resolving(Case):
    def test_an_arxiv_id_is_queued_as_the_paper_with_no_request_to_openalex(self):
        ident = self.ask("arxiv", "2101.00001v2")
        get = Get()
        self.serve(get)
        [row] = self.rows()
        self.assertEqual((row["source"], row["identity_key"], row["address"], row["status"], row["topic"], row["weight"], row["found_from"]),
                         ("arxiv", "arxiv:2101.00001", "https://arxiv.org/abs/2101.00001", "queued", None, None, None))
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row["id"], True)})
        self.assertEqual(get.urls, [])

    def test_an_arxiv_doi_is_the_arxiv_paper(self):
        self.ask("doi", "10.48550/arXiv.2101.00001")
        get = Get()
        self.serve(get)
        self.assertEqual([r["identity_key"] for r in self.rows()], ["arxiv:2101.00001"])
        self.assertEqual(get.urls, [])

    def test_a_doi_with_an_open_pdf_is_queued_at_the_pdf_and_linked(self):
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        [row] = self.rows()
        self.assertEqual((row["address"], row["source"], row["source_id"]), (PDF, "openalex", "openalex:W1"))
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row["id"], True)})
        self.assertEqual(self.ended(ident), ("waiting", "its turn", None))

    def test_the_doi_is_one_encoded_part_of_the_path_whatever_it_holds(self):
        doi = "10.1234/x,open_access.is_oa:false|y?filter=a&b=c#d/../e"
        self.ask("doi", doi)
        get = Get()
        self.serve(get)
        [url] = get.urls
        parts = urlsplit(url)
        self.assertEqual((parts.scheme, parts.netloc, parts.fragment), ("https", "api.openalex.org", ""))
        self.assertTrue(parts.path.startswith("/works/doi:10.1234%2F"))
        self.assertNotIn("/", parts.path[len("/works/doi:"):])
        self.assertEqual(parts.query, "select=id,doi,display_name,locations")

    def test_nothing_of_the_project_or_the_reason_goes_out(self):
        self.ask()
        get = Get({DOI: work()})
        self.serve(get)
        for url in get.urls:
            self.assertNotIn("sc2bot", url)
            self.assertNotIn("cited", url)

    def test_a_doi_openalex_does_not_know_is_no_such_work(self):
        ident = self.ask()
        self.serve(Get())
        self.assertEqual(self.ended(ident), ("ended", "no such work at the source", None))

    def test_an_answer_with_another_doi_is_no_such_work(self):
        ident = self.ask()
        self.serve(Get({DOI: work(doi="10.1609/something-else")}))
        self.assertEqual(self.ended(ident), ("ended", "no such work at the source", None))
        self.assertEqual(self.rows(), [])

    def test_a_work_with_only_a_landing_page_has_no_open_copy(self):
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD)])}))
        self.assertEqual(self.ended(ident), ("ended", "no open copy", None))
        self.assertEqual(self.rows(), [])

    def test_a_pdf_of_a_location_that_is_not_open_is_not_taken(self):
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD, PDF, is_oa=False)])}))
        self.assertEqual(self.ended(ident), ("ended", "no open copy", None))

    def test_a_resolvers_address_is_not_a_copy(self):
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(None, "https://doi.org/10.1/x.pdf")])}))
        self.assertEqual(self.ended(ident), ("ended", "no open copy", None))

    def test_arxiv_comes_before_pubmed_central_and_both_before_a_pdf(self):
        self.ask()
        self.serve(Get({DOI: work(locations=[place(None, PDF), place(PMC), place("https://arxiv.org/abs/2101.00001")])}))
        self.assertEqual([r["identity_key"] for r in self.rows()], ["arxiv:2101.00001"])

    def test_pubmed_central_is_taken_with_pdf_files_off(self):
        self.ask()
        self.serve(Get({DOI: work(locations=[place(None, PDF), place(PMC)])}), pdfs=False)
        self.assertEqual([r["address"] for r in self.rows()], [PMC])

    def test_with_pdf_files_off_a_work_that_is_only_a_pdf_ends_as_that(self):
        ident = self.ask()
        self.serve(Get({DOI: work()}), pdfs=False)
        self.assertEqual(self.ended(ident), ("ended", "PDF files are not taken", None))

    def test_with_pdf_files_off_an_arxiv_id_ends_as_that(self):
        ident = self.ask("arxiv", "2101.00001")
        self.serve(pdfs=False)
        self.assertEqual(self.ended(ident), ("ended", "PDF files are not taken", None))

    def test_a_blocked_copy_is_passed_over_for_the_next(self):
        self.blocked_words = ("repo.example.edu",)
        self.ask()
        self.serve(Get({DOI: work(locations=[place(None, PDF), place(None, OTHER_PDF)])}))
        self.assertEqual([r["address"] for r in self.rows()], [OTHER_PDF])

    def test_every_copy_blocked_ends_as_blocked(self):
        self.blocked_words = ("repo.example.edu",)
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.ended(ident), ("ended", "the address is blocked", None))

    def test_a_queue_at_its_cap_leaves_the_request_waiting(self):
        self.plan.update(queued_total=1)
        self.queued("https://a.test/else")
        ident = self.ask()
        get = Get({DOI: work()})
        self.serve(get)
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.assertEqual(get.urls, [])

    def test_a_removed_request_is_not_looked_up(self):
        ident = self.ask()
        agentworks.remove(self.index, request=ident, now=self.now)
        get = Get({DOI: work()})
        self.serve(get)
        self.assertEqual((get.urls, self.rows()), ([], []))

    def test_a_queued_row_made_for_a_removed_request_is_ended_as_rejected(self):
        # it would otherwise wait in the queue for ever, held from the fetch
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        (row,) = self.rows()
        self.assertEqual(row["status"], "queued")
        agentworks.remove(self.index, request=ident, now=self.now)
        self.assertEqual(crawlworks.end_removed(self.conn, self.index, self.now), 1)   # the refill ends it before the pass
        self.assertIsNone(self.serve())
        (row,) = self.rows()
        self.assertEqual((row["status"], row["reason"]), ("rejected", crawlworks.REMOVED_ROW))

    def test_a_row_another_open_request_links_to_or_one_not_made_for_a_request_is_left(self):
        removed, other = self.ask(), self.ask("arxiv", "2101.00001")
        made = self.queued("https://a.test/made")
        found = self.queued("https://a.test/found")
        crawlstate.link_work(self.conn, removed, made, made=True)
        crawlstate.link_work(self.conn, other, made, made=True)              # an open request links the same row
        agentworks.remove(self.index, request=removed, now=self.now)
        self.assertEqual(crawlworks.end_removed(self.conn, self.index, self.now), 0)
        crawlstate.link_work(self.conn, removed, found, made=False)          # found in the queue, not made for the request
        self.assertEqual(crawlworks.end_removed(self.conn, self.index, self.now), 0)
        self.assertEqual({r["status"] for r in self.rows()}, {"queued"})

    def test_a_failure_part_way_leaves_every_row_queued_and_a_later_pass_ends_and_counts_them_all(self):
        # plan `2026-12-29-fix-five-small-crawl-faults-in-one-approval`, increment B: the rows are ended in one transaction
        rows = []
        for n in range(3):
            ident = self.ask("doi", f"10.1234/r{n}")
            row = self.queued(f"https://a.test/r{n}")
            crawlstate.link_work(self.conn, ident, row, made=True)
            agentworks.remove(self.index, request=ident, now=self.now)
            rows.append(row)
        real, calls = crawlworks._reject_queued, []

        def fails_after_the_first(conn, row, now):
            calls.append(row)
            if len(calls) == 2:
                raise sqlite3.OperationalError("disk I/O error")
            return real(conn, row, now)
        with mock.patch.object(crawlworks, "_reject_queued", fails_after_the_first), self.assertRaises(sqlite3.OperationalError):
            crawlworks.end_removed(self.conn, self.index, self.now)
        self.assertEqual({r["status"] for r in self.rows()}, {"queued"})
        self.assertFalse(self.conn.in_transaction)
        self.assertEqual(crawlworks.end_removed(self.conn, self.index, self.now), 3)
        self.assertEqual({r["status"] for r in self.rows()}, {"rejected"})

    def test_when_the_store_of_requests_cannot_be_read_no_row_is_ended(self):
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        agentworks.remove(self.index, request=ident, now=self.now)
        with mock.patch.object(agentworks, "removed_ids", side_effect=KbError("cannot be read")):
            self.assertEqual(crawlworks.end_removed(self.conn, self.index, self.now), 0)
        with mock.patch.object(agentworks, "open_requests", side_effect=KbError("cannot be read")):
            self.assertEqual(crawlworks.end_removed(self.conn, self.index, self.now), 0)
        self.assertEqual([r["status"] for r in self.rows()], ["queued"])

    def test_no_store_is_no_work_and_no_store_is_made(self):
        self.assertIsNone(self.serve())
        self.assertFalse(os.path.exists(agentworks.path_of(self.index)))


class Titles(Case):
    def test_exactly_one_work_of_the_title_is_queued(self):
        ident = self.ask("title", TITLE)
        get = Get(found=[work(title="using Lanchester attrition laws, for combat prediction in StarCraft."), work(2, title="Something else")])
        self.serve(get)
        self.assertEqual([r["address"] for r in self.rows()], [PDF])
        self.assertIn(ident, crawlstate.work_links(self.conn))

    def test_two_works_of_the_title_fetch_nothing(self):
        ident = self.ask("title", TITLE)
        self.serve(Get(found=[work(1), work(2, locations=[place(None, OTHER_PDF)])]))
        self.assertEqual(self.ended(ident), ("ended", "no single work has this title", None))
        self.assertEqual(self.rows(), [])

    def test_no_work_of_the_title_fetches_nothing(self):
        ident = self.ask("title", TITLE)
        self.serve(Get(found=[work(title=TITLE + " revisited")]))
        self.assertEqual(self.ended(ident), ("ended", "no single work has this title", None))

    def test_the_title_is_one_encoded_value_of_the_search(self):
        self.ask("title", "Attrition: laws & models, a|b")
        get = Get()
        self.serve(get)
        [url] = get.urls
        self.assertIn("search=Attrition%3A%20laws%20%26%20models%2C%20a%7Cb&", url)
        self.assertNotIn("filter=", url)

    def test_an_end_is_stamped_with_the_clock_at_the_write(self):
        # plan 2026-12-21-tell-a-project-what-became-of-its-requests, increment A, step 6: a long refill stamps no end with its start
        book = self.book(title=TITLE.upper())
        ident = self.ask("title", TITLE)
        reads = []

        def clock():                                   # each read is a minute later, so the stamp shows the clock was read at the end
            reads.append(1)
            return self.now + datetime.timedelta(seconds=60 * len(reads))
        crawlworks.run(self.conn, self.plan, self.index, self.now, open_store=lambda: self.store, get=Get(), pdfs=True,
                       canon_address=webaddr.canon_address, is_blocked=lambda a: None, site_of=site_of, sleep=self.slept.append,
                       clock=clock)
        later = self.now + datetime.timedelta(seconds=60 * len(reads))
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual(self.request(ident)["ended_at"], later.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))

    def test_one_active_book_of_the_title_is_available_with_no_lookup(self):
        book = self.book(title=TITLE.upper())
        ident = self.ask("title", TITLE)
        get = Get()
        self.serve(get)
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual(get.urls, [])

    def test_several_active_books_of_the_title_are_no_single_work(self):
        self.book(title=TITLE)
        self.book(title=TITLE + ".")
        ident = self.ask("title", TITLE)
        get = Get()
        self.serve(get)
        self.assertEqual(self.ended(ident), ("ended", "no single work has this title", None))
        self.assertEqual(get.urls, [])

    def test_a_book_of_the_title_that_is_not_active_is_not_available(self):
        self.book(title=TITLE, state="weeded")
        ident = self.ask("title", TITLE)
        self.serve(Get(found=[work()]))
        self.assertEqual(self.ended(ident)[0], "waiting")


class RowTitles(Case):
    """The row a request queues for a work found by OpenAlex carries the work's title (the plan
    `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment F)."""

    def test_the_copy_of_a_work_found_by_its_doi_carries_the_works_title_cleaned(self):
        raw = "  Using   Lanchester attrition laws\n for combat prediction  "
        self.ask()
        self.serve(Get({DOI: work(title=raw)}))
        [row] = self.rows()
        self.assertEqual(row["title"], srcopenalex.title_of(raw))
        self.assertTrue(row["title"])

    def test_the_copy_of_a_work_found_by_its_title_carries_the_works_title(self):
        self.ask("title", TITLE)
        self.serve(Get(found=[work(title=TITLE)]))
        self.assertEqual([r["title"] for r in self.rows()], [srcopenalex.title_of(TITLE)])

    def test_a_work_with_no_usable_title_and_an_arxiv_id_give_a_row_with_none(self):
        self.ask()
        self.serve(Get({DOI: work(title="   ")}))
        self.ask("arxiv", "2101.00001", seconds=1)
        self.serve()
        self.assertEqual([r["title"] for r in self.rows()], [None, None])


class AlreadyHeld(Case):
    def test_an_active_book_under_the_arxiv_id(self):
        book = self.book(("arxiv", "2101.00001"))
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual(self.rows(), [])

    def found_under(self, address):
        book = self.book(("url", address))
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual(self.rows(), [])

    def test_an_active_book_under_the_html_address_of_the_arxiv_id(self):
        self.found_under("https://arxiv.org/html/2101.00001v2")

    def test_an_active_book_under_a_versioned_address_of_the_arxiv_id(self):
        self.found_under("https://arxiv.org/abs/2101.00001v3")

    def test_an_active_book_under_the_html_address_with_no_version(self):
        self.found_under("http://www.arxiv.org/html/2101.00001")

    def test_an_active_book_under_any_page_address_of_the_paper_on_a_mirror_host(self):
        # the plan `2026-12-31-finish-a-resumed-capture-after-a-stop-and-find-a-paper-filed-from-an-arxiv-mirror-page`, Increment B
        asked = []
        for n, address in enumerate(("https://de.arxiv.org/abs/{}", "https://lanl.arxiv.org/pdf/{}v2", "http://xxx.lanl.gov/html/{}",
                                     "https://de.arxiv.org/%61bs/{}", "https://de.\uff41\uff52\uff58\uff49\uff56.org/abs/{}",
                                     "https://DE.ARXIV.ORG/abs/{}")):
            paper = f"2101.0001{n}"                                      # a paper of its own for each address, all served in one run
            asked.append((address, self.book(("url", address.format(paper))), self.ask("arxiv", paper)))
        self.serve()
        for address, book, ident in asked:
            with self.subTest(address=address):
                self.assertEqual(self.ended(ident), ("available", None, book))

    def test_a_longer_id_or_a_host_that_only_holds_the_letters_is_not_the_work(self):
        self.book(("url", "https://de.arxiv.org/abs/2101.000012"))
        self.book(("url", "https://arxiv.org.evil.test/abs/2101.00001"))
        self.book(("url", "https://notarxiv.org/abs/2101.00001"))
        self.book(("url", "https://xxx.lanl.gov.evil.test/abs/2101.00001"))
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.assertEqual([r["identity_key"] for r in self.rows()], ["arxiv:2101.00001"])

    def test_a_valid_longer_id_that_begins_with_the_asked_one_is_not_the_work(self):
        self.book(("url", "https://de.arxiv.org/abs/1501.00010"))           # a paper of its own, read by `arxiv_paper` as 1501.00010
        ident = self.ask("arxiv", "1501.0001")
        self.serve()
        self.assertEqual(self.ended(ident)[0], "waiting")

    def test_when_two_addresses_match_one_on_arxivs_own_hosts_is_returned_first(self):
        self.book(("url", "http://de.arxiv.org/abs/2101.00001"))             # lower in order of value, but not on arXiv's own hosts
        own = self.book(("url", "https://www.arxiv.org/abs/2101.00001"))
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, own))

    def test_when_two_mirror_addresses_match_the_lower_in_order_of_value_is_returned(self):
        self.book(("url", "http://lanl.arxiv.org/abs/2101.00001"))
        first = self.book(("url", "http://de.arxiv.org/abs/2101.00001"))
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, first))

    def test_a_book_under_the_address_of_another_paper_is_not_the_work(self):
        self.book(("url", "https://arxiv.org/html/2101.00002v1"))
        self.book(("url", "https://example.com/html/2101.00001v1"))
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.assertEqual([r["identity_key"] for r in self.rows()], ["arxiv:2101.00001"])

    def test_a_weeded_book_under_the_html_address_neither_answers_nor_ends_the_request(self):
        # a failed or weeded render of the page says nothing of the paper: the paper is queued
        self.book(("url", "https://arxiv.org/html/2101.00001v2"), state="weeded")
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.assertEqual([r["identity_key"] for r in self.rows()], ["arxiv:2101.00001"])

    def test_an_active_book_under_another_open_address_of_the_doi(self):
        book = self.book(("url", RECORD))
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(None, OTHER_PDF), place(RECORD, PDF)])}))
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual(self.rows(), [])

    def test_an_active_book_under_the_doi_address_needs_no_lookup(self):
        book = self.book(("url", "https://doi.org/" + DOI))
        ident = self.ask()
        get = Get()
        self.serve(get)
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual(get.urls, [])

    def test_a_weeded_book_is_never_available(self):
        self.book(("arxiv", "2101.00001"), state="weeded")
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "rejected earlier", None))

    def test_a_book_held_by_the_scan_is_held_for_the_owner(self):
        self.book(("arxiv", "2101.00001"), state="weeded", events=[("crawl_held", {"kinds": ["javascript"]})])
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "held for the owner", None))


class TheQueueAlreadyHasIt(Case):
    def test_a_queued_row_of_the_paper_is_linked_and_no_row_is_added(self):
        row = self.queued("https://arxiv.org/abs/2101.00001", source="arxiv", key="arxiv:2101.00001")
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})
        self.assertEqual(len(self.rows()), 1)

    def test_a_queued_row_of_the_same_openalex_work_is_linked(self):
        row = self.queued(OTHER_PDF, source_id="openalex:W1")
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})

    def test_a_rejected_row_ends_the_request_as_rejected_earlier(self):
        self.queued(PDF, status="rejected", reason="not a PDF")
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.ended(ident), ("ended", "rejected earlier", None))

    def test_a_blocked_row_ends_it_as_blocked(self):
        self.queued(PDF, status="blocked", reason="owner")
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.ended(ident), ("ended", "the address is blocked", None))

    def test_a_kept_row_whose_book_is_active_is_available(self):
        book = self.book()
        self.queued(PDF, status="kept", book=book)
        ident = self.ask()
        with mock.patch.object(card, "generations", return_value=[1]), mock.patch.object(crawlworks, "_version", return_value="v1"):
            self.serve(Get({DOI: work()}))
            self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))


class FromReview(Case):
    """Cases the increment's review found."""

    def test_an_active_book_with_no_card_whose_row_is_in_the_queue_is_waited_for(self):
        book = self.book(("arxiv", "2101.00001"))
        row = self.queued("https://arxiv.org/abs/2101.00001", status="kept", book=book, source="arxiv", key="arxiv:2101.00001")
        ident = self.ask("arxiv", "2101.00001")
        with mock.patch.object(crawlworks, "_version", return_value="v1"), mock.patch.object(card, "generations", return_value=[]):
            self.serve()
            self.assertEqual(self.ended(ident)[0], "waiting")
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})
        with mock.patch.object(crawlworks, "_version", return_value="v1"), mock.patch.object(card, "generations", return_value=[1]):
            self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))

    def test_an_active_book_of_the_title_with_no_card_whose_row_is_in_the_queue_is_waited_for(self):
        book = self.book()
        title = self.store.read_book(book)["title"]
        row = self.queued(PDF, status="kept", book=book)
        ident = self.ask("title", title)
        with mock.patch.object(crawlworks, "_version", return_value="v1"), mock.patch.object(card, "generations", return_value=[]):
            self.serve()
        self.assertEqual((self.ended(ident)[0], crawlstate.work_links(self.conn)), ("waiting", {ident: (row, False)}))

    def test_a_refused_arxiv_copy_of_a_doi_ends_at_once(self):
        ident = self.ask()
        row = self.queued("https://arxiv.org/abs/2101.00001", status="failed", reason="failed 3 times: the site refused (HTTP 403)",
                          source="arxiv", source_id="openalex:W1", key="arxiv:2101.00001")
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))

    def test_a_refused_row_ends_at_once_with_openalex_off(self):
        self.plan.update(openalex=False)
        ident = self.ask()
        row = self.queued(PDF, status="failed", reason="failed 3 times: the site refused (HTTP 403)", source_id="openalex:W1")
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))

    def test_a_queued_landing_page_of_the_work_is_not_linked_and_the_copy_is_queued(self):
        self.queued(RECORD, source_id="openalex:W1")
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
        linked, made = crawlstate.work_links(self.conn)[ident]
        self.assertEqual((made, [r["address"] for r in self.rows() if r["id"] == linked]), (True, [PDF]))

    def test_a_queued_landing_page_of_a_work_with_no_copy_is_not_linked(self):
        row = self.queued(RECORD, source_id="openalex:W1")
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD, None)])}))
        self.assertEqual((self.ended(ident), crawlstate.work_links(self.conn), [(r["id"], r["status"]) for r in self.rows()]),
                         (("ended", "no open copy", None), {}, [(row, "queued")]))

    def test_a_book_a_failed_try_at_the_landing_page_left_does_not_end_the_request(self):
        self.book(("url", RECORD), state="weeded", events=[("capture_failed", {})])
        self.queued(RECORD, source_id="openalex:W1")
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
        linked, made = crawlstate.work_links(self.conn)[ident]
        self.assertEqual((self.ended(ident)[0], made, [r["address"] for r in self.rows() if r["id"] == linked]), ("waiting", True, [PDF]))

    def test_a_queued_landing_page_beside_the_copy_queued_for_the_request_is_set_apart(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment E
        row = self.queued(RECORD, source_id="openalex:W1")
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
        linked, _made = crawlstate.work_links(self.conn)[ident]
        status = {r["id"]: (r["status"], r["reason"]) for r in self.rows()}
        self.assertEqual(status[row], ("rejected", crawlworks.BESIDE_ROW))
        self.assertEqual(status[linked], ("queued", None))

    def test_a_landing_page_is_left_queued_when_the_copy_found_has_already_ended(self):
        # the review of increment E: a copy the queue holds in any state is a duplicate; one that ended serves nothing
        row = self.queued(RECORD, source_id="openalex:W1")
        failed = self.queued(PDF, status="failed", reason="failed 3 times: the site refused (HTTP 403)")
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
        self.assertEqual({r["id"]: r["status"] for r in self.rows()}[row], "queued")
        self.assertEqual(crawlstate.work_links(self.conn)[ident][0], failed)        # the request was linked to the copy that ended

    def test_a_book_the_owner_released_or_judged_again_is_no_reason_to_end_the_request(self):
        for events in ([("crawl_held", {"reason": "held"}), ("crawl_released", {"kinds": ["near"]})],
                       [("crawl_rejected", {"reason": "too far", "score": None, "stage": "judge"}), ("crawl_rejudged", {})]):
            with self.subTest(events=events[1][0]):
                self.setUp()
                self.book(("url", RECORD), state="weeded", events=events)
                self.queued(RECORD, source_id="openalex:W1")
                ident = self.ask()
                self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
                self.assertEqual(self.ended(ident)[0], "waiting")                # the copy is queued for it, as before

    def test_an_active_book_the_owner_released_waits_for_its_card_through_its_kept_row(self):
        book = self.book(("url", RECORD), events=[("crawl_held", {"reason": "held"}), ("crawl_released", {"kinds": ["near"]})])
        kept = self.queued(OTHER_PDF, status="kept", book=book)
        self.queued(RECORD, source_id="openalex:W1")
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
        self.assertEqual((self.ended(ident)[0], crawlstate.work_links(self.conn)[ident]), ("waiting", (kept, False)))

    def test_a_landing_page_that_a_request_by_address_links_is_left_queued(self):
        row = self.queued(RECORD, source_id="openalex:W1")
        by_address = agentworks.add(self.index, kind="address", value=RECORD, reason="cited", project="sc2bot", bound=BOUND, now=self.now,
                                    admit=lambda address: None)["id"]
        self.serve()
        self.assertEqual(crawlstate.work_links(self.conn)[by_address], (row, False))
        ident = self.ask(seconds=1)
        self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
        links = crawlstate.work_links(self.conn)
        self.assertEqual(links[by_address], (row, False))
        self.assertNotEqual(links[ident][0], row)                               # the work request queues a copy of its own
        self.assertEqual({r["id"]: r["status"] for r in self.rows()}[row], "queued")

    def test_a_work_the_crawl_rejected_or_held_is_not_queued_again_through_its_landing_page(self):
        for event, reason in (("crawl_rejected", "rejected earlier"), ("crawl_held", "held for the owner")):
            with self.subTest(event=event):
                self.setUp()
                self.book(("url", RECORD), state="weeded", events=[(event, {"reason": "too far", "score": None, "stage": "judge"})])
                row = self.queued(RECORD, source_id="openalex:W1")
                ident = self.ask()
                self.serve(Get({DOI: work(locations=[place(RECORD, PDF)])}))
                self.assertEqual(self.ended(ident), ("ended", reason, None))
                self.assertEqual([r["id"] for r in self.rows()], [row])          # no copy is queued

    def test_a_request_that_could_not_be_sent_waits_a_day_and_does_not_turn_the_source_off(self):
        ident = self.ask()
        sent = []

        def get(url, headers=None, timeout=None):
            sent.append(url)
            raise srcopenalex.SourceRefused("the address is over the limit")

        self.serve(get)
        self.serve(get)
        self.assertEqual((len(sent), self.ended(ident)[0], crawlstate.source_off(self.conn, self.now.strftime("%Y-%m-%d"), "source_off:openalex")), (1, "waiting", False))

    def test_rows_queued_for_requests_do_not_count_as_rows_the_crawl_can_take(self):
        before = crawlstate.takeable_count(self.conn, self.plan, self.now)
        made = self.queued(PDF)
        crawlstate.link_work(self.conn, "0123456789abcdef", made, made=True)
        self.assertEqual((crawlstate.takeable_count(self.conn, self.plan, self.now), crawlstate.made_queued(self.conn)), (before, 1))
        found = self.queued(OTHER_PDF)
        crawlstate.link_work(self.conn, "fedcba9876543210", found, made=False)
        self.assertEqual((crawlstate.takeable_count(self.conn, self.plan, self.now), crawlstate.made_queued(self.conn)), (before + 1, 1))

    def test_a_request_whose_copy_the_queue_has_no_room_for_is_looked_up_once_a_day(self):
        self.plan.update(queued_per_domain=0)
        self.ask()
        get = Get({DOI: work()})
        self.serve(get)
        self.serve(get)
        self.assertEqual(len(get.urls), 1)
        self.later(days=1)
        self.serve(get)
        self.assertEqual(len(get.urls), 2)

    def test_an_odd_answer_to_one_request_does_not_turn_the_source_off(self):
        for status in (400, 500):
            with self.subTest(status=status):
                self.setUp()
                ident = self.ask()
                get = Get(status=status)
                self.serve(get)
                self.assertFalse(crawlstate.source_off(self.conn, self.now.strftime("%Y-%m-%d"), "source_off:openalex"))
                self.assertEqual(self.ended(ident)[0], "waiting")
                self.serve(get)
                self.assertEqual(len(get.urls), 1)

class FromSecurityReview(Case):
    """Cases the security review of the feature found."""

    def off(self):
        return crawlstate.source_off(self.conn, self.now.strftime("%Y-%m-%d"), "source_off:openalex")

    def test_a_refused_lookup_never_turns_the_source_off_for_the_day(self):
        for status in (401, 403, 429):
            with self.subTest(status=status):
                self.setUp()
                ident = self.ask()
                self.serve(Get(status=status))
                self.assertFalse(self.off())
                self.assertEqual(self.ended(ident)[0], "waiting")

    def test_a_refusal_ends_the_runs_lookups_and_holds_that_request_for_the_day(self):
        self.ask()
        self.ask("doi", "10.1234/second", seconds=1)
        get = Get(status=403)
        self.serve(get)
        self.assertEqual(len(get.urls), 1)
        self.serve(get)
        self.assertEqual(len(get.urls), 2)
        self.assertIn("second", unquote(get.urls[1]))

    def test_a_network_failure_with_nothing_back_ends_the_runs_lookups_and_holds_nothing(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D
        for error, held in ((srcopenalex.NetworkFailed("the request was refused or failed"), False), (KbError("the request was refused or failed"), True)):
            with self.subTest(network=not held):
                self.setUp()
                first = self.ask()
                self.ask("doi", "10.1234/second", seconds=1)
                urls = []

                def get(url, headers=None, timeout=None):
                    urls.append(url)
                    raise error
                self.serve(get)
                self.assertEqual(len(urls), 1)                     # the run's asking stops (`source_down`)
                self.assertEqual(crawlstate.work_held(self.conn, self.plan, self.now, first), held)
                self.assertEqual(self.ended(first)[0], "waiting")

    def test_an_http_refusal_still_holds_the_request_for_the_day(self):
        ident = self.ask()
        self.serve(Get(status=500))
        self.assertTrue(crawlstate.work_held(self.conn, self.plan, self.now, ident))

    def test_a_network_failure_of_the_copy_search_leaves_the_request_to_be_asked_at_the_next_run(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D, step 2a
        self.queued(OTHER_PDF, status="failed", reason="failed 3 times: the site refused (HTTP 403)", source_id="openalex:W9")
        ident = self.ask()

        def down(url, headers=None, timeout=None):
            raise srcopenalex.NetworkFailed("the request was refused or failed")
        said = crawlcopies.run(self.conn, self.plan, down, self.now, pdfs=True, canon_address=webaddr.canon_address,
                               is_blocked=lambda a: None, site_of=site_of)
        self.assertTrue(said["refused"])
        self.assertFalse(self.off())
        self.serve(down)                                                   # the first run: the network is still down
        self.assertFalse(crawlstate.work_held(self.conn, self.plan, self.now, ident))
        get = Get({DOI: work()})
        self.serve(get)                                                    # the next run, the same day, with the network back
        self.assertEqual(len(get.urls), 1)
        self.assertIn(ident, crawlstate.work_links(self.conn))             # served: its copy is queued and linked

    def removed_with_row(self, address, **kw):
        first = self.ask("doi", "10.1234/first")
        row = self.queued(address, **kw)
        crawlstate.link_work(self.conn, first, row, made=True)
        agentworks.remove(self.index, request=first, now=self.now)
        return row

    def test_the_row_of_a_removed_request_is_not_linked_again(self):
        row = self.removed_with_row("https://arxiv.org/abs/2101.00001", source="arxiv", key="arxiv:2101.00001")
        ident = self.ask("arxiv", "2101.00001", seconds=1)
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "held for the owner", None))
        self.assertEqual(crawlworks.rows(self.conn, self.index), (frozenset(), frozenset({row})))

    def test_another_copy_of_the_work_of_a_removed_request_is_not_queued(self):
        self.removed_with_row(OTHER_PDF, source_id="openalex:W1")
        ident = self.ask(seconds=1)
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.ended(ident), ("ended", "held for the owner", None))
        self.assertEqual(len(self.rows()), 1)

    def crawled(self, source, source_id=None):
        book = self.book(title=TITLE)
        row = self.queued("https://blog.example.org/an-explainer", status="kept", book=book, source=source, source_id=source_id)
        self.store.append_event(book, "crawl_found", candidate=row, source=source, found_from=None, topic=None, run="r1", plan_digest="a" * 32)
        return book

    def test_a_crawled_web_page_of_the_title_is_not_the_work(self):
        self.crawled("web-search")
        ident = self.ask("title", TITLE)
        get = Get(found=[work(title=TITLE)])
        with mock.patch.object(crawlworks, "_version", return_value="v1"), mock.patch.object(card, "generations", return_value=[1]):
            self.serve(get)
        self.assertEqual(len(get.urls), 1)
        linked, made = crawlstate.work_links(self.conn)[ident]
        self.assertEqual((self.ended(ident)[0], made, [r["address"] for r in self.rows() if r["id"] == linked]), ("waiting", True, [PDF]))

    def test_two_crawled_web_pages_of_the_title_do_not_end_the_request(self):
        self.book(title=TITLE, events=[("crawl_found", {"source": "web-search"})])
        self.book(title=TITLE, events=[("crawl_found", {"source": "web-search"})])
        ident = self.ask("title", TITLE)
        self.serve(Get(found=[work(title=TITLE)]))
        self.assertIn(ident, crawlstate.work_links(self.conn))

    def test_a_crawled_book_of_the_title_from_arxiv_or_openalex_is_the_work(self):
        for source, source_id in (("arxiv", None), ("openalex", "openalex:W9")):
            with self.subTest(source=source):
                self.setUp()
                book = self.crawled(source, source_id)
                ident = self.ask("title", TITLE)
                get = Get()
                with mock.patch.object(crawlworks, "_version", return_value="v1"), mock.patch.object(card, "generations", return_value=[1]):
                    self.serve(get)
                self.assertEqual((self.ended(ident), get.urls), (("available", None, book), []))


class Lookups(Case):
    def test_no_more_than_the_days_lookups_are_made(self):
        self.plan.update(request_lookups_per_day=2)
        for n in range(4):
            self.ask("doi", f"10.1234/w{n}", seconds=n)
        get = Get(by_doi={f"10.1234/w{n}": work(n + 1, doi=f"10.1234/w{n}", locations=[place(None, f"https://h{n}.test/p.pdf")]) for n in range(4)})
        self.serve(get)
        self.assertEqual(len(get.urls), 2)
        self.serve(get)
        self.assertEqual(len(get.urls), 2)
        self.later(days=1)
        self.serve(get)
        self.assertEqual(len(get.urls), 4)

    def test_a_lookup_that_ends_in_no_fetch_counts(self):
        self.plan.update(request_lookups_per_day=1)
        self.ask("doi", "10.1234/none")
        self.ask("doi", "10.1234/other", seconds=1)
        get = Get()
        self.serve(get)
        self.serve(get)
        self.assertEqual(len(get.urls), 1)

    def test_a_refusal_for_the_day_leaves_the_request_waiting_until_another_day(self):
        ident = self.ask()
        get = Get(status=429)
        self.serve(get)
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.serve(get)
        self.assertEqual(len(get.urls), 1)

    def test_a_refusal_for_the_moment_is_tried_again_at_another_run(self):
        ident = self.ask()
        self.serve(Get(status=429, headers={"X-RateLimit-Remaining": "5"}))
        self.assertFalse(crawlstate.source_off(self.conn, self.now.strftime("%Y-%m-%d"), "source_off:openalex"))
        self.serve(Get({DOI: work()}))
        self.assertIn(ident, crawlstate.work_links(self.conn))

    def test_with_openalex_off_in_the_plan_nothing_is_sent(self):
        self.plan.update(openalex=False)
        ident = self.ask()
        get = Get({DOI: work()})
        self.serve(get)
        self.assertEqual((get.urls, self.ended(ident)[0]), ([], "waiting"))

    def test_the_gap_of_openalex_is_kept_after_a_lookup(self):
        self.plan.update(gap_openalex_s=1)
        self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.slept, [1])


class Settling(Case):
    """What a linked row and its book became ends the request at a later run."""

    def linked(self, status, reason=None, book=None, **kw):
        ident = self.ask()
        row = self.queued(kw.pop("address", PDF), status=status, reason=reason, book=book, **kw)
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.serve()
        return ident

    def test_a_queued_row_is_still_waited_for(self):
        self.assertEqual(self.ended(self.linked("queued"))[0], "waiting")

    def test_a_kept_book_with_no_card_is_still_waited_for(self):
        self.assertEqual(self.ended(self.linked("kept", book=self.book()))[0], "waiting")

    def test_a_kept_book_with_a_card_is_available(self):
        book = self.book()
        with mock.patch.object(card, "generations", return_value=[1]), mock.patch.object(crawlworks, "_version", return_value="v1"):
            self.assertEqual(self.ended(self.linked("kept", book=book)), ("available", None, book))

    def test_a_book_the_scan_held(self):
        book = self.book(state="weeded", events=[("crawl_held", {"kinds": ["javascript"]})])
        self.assertEqual(self.ended(self.linked("kept", book=book)), ("ended", "held for the owner", None))

    def test_a_book_that_could_not_be_given_a_card(self):
        book = self.book(state="weeded", events=[("crawl_rejected", {"reason": "x", "score": None, "stage": "card"})])
        self.assertEqual(self.ended(self.linked("rejected", "x", book=book)), ("ended", "could not be given a card", None))

    def test_a_book_weeded_at_another_step(self):
        book = self.book(state="weeded", events=[("crawl_rejected", {"reason": "too short", "score": None, "stage": "judge"})])
        self.assertEqual(self.ended(self.linked("rejected", "too short", book=book)), ("ended", "the file could not be used", None))

    def test_a_duplicate_of_an_active_book_is_available(self):
        book = self.book()
        self.assertEqual(self.ended(self.linked("rejected", crawlfetch.ALREADY_HELD, book=book)), ("available", None, book))

    def test_each_reason_of_a_fetch(self):
        cases = [("rejected", crawlfetch.TOO_LARGE, "the file is too large"), ("rejected", crawlfetch.NOT_A_PDF, "the file could not be used"),
                 ("rejected", crawlfetch.OWNER_BLOCK, "the address is blocked"), ("rejected", crawlfetch.LIST_BLOCK, "the address is blocked"),
                 ("rejected", crawlfetch.NO_PAPER, "no such work at the source"), ("rejected", crawlfetch.PDF_REASON, "PDF files are not taken"),
                 ("failed", "failed 3 times: timed out", "the fetch failed"), ("failed", "stalled; gave up after 3 tries", "the fetch failed"),
                 ("blocked", "list:urlhaus", "the address is blocked")]
        for n, (status, reason, said) in enumerate(cases):
            with self.subTest(reason=reason):
                ident = self.ask("doi", f"10.1234/case{n}", seconds=n)
                row = self.queued(f"https://h{n}.test/p.pdf", status=status, reason=reason)
                crawlstate.link_work(self.conn, ident, row, made=True)
                self.serve()
                self.assertEqual(self.ended(ident), ("ended", said, None))

    def test_a_site_that_refused_for_good_ends_it_once_another_copy_was_looked_for(self):
        ident = self.linked("failed", "failed 3 times: the site refused (HTTP 403)", source_id="openalex:W7")
        self.assertEqual(self.ended(ident)[0], "waiting")
        crawlstate.mark_copy(self.conn, "W7")
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))

    def refused_paper(self):
        ident = self.ask()
        row = self.queued(PDF, status="failed", reason="failed 3 times: the site refused (HTTP 403)", source_id="openalex:W7")
        crawlstate.link_work(self.conn, ident, row, made=True)
        return ident

    def test_with_pdfs_off_a_refused_paper_left_with_only_pdf_copies_today_ends(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment D
        today = crawlplan.day_of(self.now, self.plan["timezone"])
        ident = self.refused_paper()
        crawlstate.mark_pdf_only(self.conn, "W7", "2026-11-15")         # an earlier day: it waits for that day's copy search
        self.serve(pdfs=False)
        self.assertEqual(self.ended(ident)[0], "waiting")
        crawlstate.mark_pdf_only(self.conn, "W7", today)
        self.serve(pdfs=True)                                            # with PDF files on, it waits until the copies are looked up for good
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.serve(pdfs=False)
        self.assertEqual(self.ended(ident), ("ended", "PDF files are not taken", None))

    def test_a_later_copy_search_that_finds_a_pubmed_central_copy_serves_the_request(self):
        ident = self.refused_paper()
        crawlstate.mark_pdf_only(self.conn, "W7", "2026-11-15")
        get = test_crawlcopies.Get({"W7": [test_crawlcopies.place("https://pmc.ncbi.nlm.nih.gov/articles/PMC7/"), test_crawlcopies.place(pdf=PDF)]})
        crawlcopies.run(self.conn, self.plan, get, self.now + datetime.timedelta(days=1), pdfs=False, canon_address=webaddr.canon_address,
                        is_blocked=lambda a: None, site_of=site_of)
        row, _made = crawlstate.work_links(self.conn)[ident]
        self.assertIn("pmc.ncbi.nlm.nih.gov", self.conn.execute("SELECT address FROM candidates WHERE id = ?", (row,)).fetchone()[0])
        self.serve(pdfs=False)
        self.assertEqual(self.ended(ident)[0], "waiting")

    def test_a_refused_row_with_no_openalex_work_ends_at_once(self):
        ident = self.linked("failed", "failed 3 times: the site refused (HTTP 403)")
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))


class BotChecks(Case):
    """A row whose book was a bot check serves a request as a refusal does (plan `2026-12-18-find-another-copy-when-a-page-is-a-bot-check`, Increment B): the request waits for the lookup of another copy, and
    ends `the site refused` once it was made; never `rejected earlier` and never `the file could not be used`."""
    WALL = crawlstate.BOT_CHECK_ROW

    def wall_row(self, source_id="openalex:W1", source="openalex", address=PDF):
        book = self.book(state="weeded", events=[("crawl_rejected", {"reason": "the page is a bot check", "score": None, "stage": "judge"})])
        return self.queued(address, status="failed", reason=self.WALL, book=book, source=source, source_id=source_id), book

    def test_a_linked_wall_row_is_waited_for_until_the_lookup_is_made_and_then_ends_the_site_refused(self):
        ident = self.ask()
        row, _ = self.wall_row()
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.serve()
        self.assertEqual(self.ended(ident)[0], "waiting")
        crawlstate.mark_copy(self.conn, "W1")
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))

    def test_a_linked_wall_row_that_is_not_openalex_ends_at_once_as_the_site_refused(self):
        ident = self.ask()
        row, _ = self.wall_row(source="arxiv", source_id=None)
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))

    def test_a_wall_row_with_a_book_is_not_the_file_could_not_be_used(self):
        ident = self.ask()
        row, book = self.wall_row()
        crawlstate.mark_copy(self.conn, "W1")
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))
        self.assertEqual(self.store.read_book(book)["state"], "weeded")

    def test_a_request_made_after_the_row_ended_waits_while_a_lookup_is_still_to_be_made(self):
        row, _ = self.wall_row(address=OTHER_PDF)
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})

    def test_a_request_made_after_the_lookup_was_made_ends_the_site_refused_and_never_rejected_earlier(self):
        self.wall_row(address=OTHER_PDF)
        crawlstate.mark_copy(self.conn, "W1")
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))

    def test_the_wall_reason_is_read_with_the_failed_times_prefix_too(self):
        row = self.queued(OTHER_PDF, status="failed", reason="failed 3 times: " + self.WALL, book=self.book(state="weeded"), source_id="openalex:W1")
        crawlstate.mark_copy(self.conn, "W1")
        ident = self.ask()
        self.serve(Get({DOI: work()}))
        self.assertEqual(self.ended(ident), ("ended", "the site refused", None))
        self.assertEqual(self.rows()[0]["id"], row)

    def test_a_book_that_is_not_a_wall_keeps_its_old_answer(self):
        book = self.book(state="weeded", events=[("crawl_rejected", {"reason": "too short", "score": None, "stage": "judge"})])
        ident = self.ask()
        row = self.queued(PDF, status="rejected", reason="too short", book=book)
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the file could not be used", None))


class Taking(Case):
    """`reserve` with requested rows: first, under their own ceiling, and apart from the day's fetches."""

    def take(self, requested=(), held=(), outstanding=frozenset()):
        row, why = crawlstate.reserve(self.conn, self.plan, self.now, "run-1", 0, outstanding, frozenset(requested), frozenset(held))
        return (row["id"] if row else None), why

    def test_a_requested_row_is_taken_before_any_other_and_before_an_outstanding_topic(self):
        self.plan.update(seed_share=0)
        self.add("/a", topic="urgent")
        wanted = self.add("/b", host="b.test", topic=None)
        self.assertEqual(self.take([wanted], outstanding=frozenset({"urgent"}))[0], wanted)

    def test_it_is_taken_when_the_days_fetches_are_used_up(self):
        self.plan.update(fetches_per_day=1)
        first = self.add("/a")
        self.assertEqual(self.take()[0], first)
        self.add("/b", host="b.test")
        wanted = self.add("/c", host="c.test")
        self.assertEqual(self.take([wanted])[0], wanted)
        self.assertEqual(self.take(), (None, "fetches_per_day"))

    def test_it_takes_nothing_from_the_days_fetches_or_the_agents_share_and_uses_its_site(self):
        wanted = self.add("/c", host="c.test")
        self.take([wanted], outstanding=frozenset({"verification"}))
        counted = {key for (day, key) in self.counters()}
        self.assertEqual(counted, {"fetch_request", "fetch:c.test"})

    def test_past_the_requests_of_the_day_it_waits_and_is_not_taken_as_any_other_row(self):
        self.plan.update(requests_per_day=1)
        one, two = self.add("/a"), self.add("/b", host="b.test")
        self.assertEqual(self.take([one, two])[0], one)
        self.assertEqual(self.take([one, two]), (None, "nothing_queued"))
        self.later(days=1)
        self.assertEqual(self.take([one, two])[0], two)

    def test_a_held_row_is_never_taken(self):
        held = self.add("/a")
        self.assertEqual(self.take(held=[held]), (None, "nothing_queued"))

    def test_the_batch_the_filed_total_and_the_site_limit_apply(self):
        wanted = self.add("/a")
        self.plan.update(batch=1)
        other = self.add("/b", host="b.test")
        self.assertEqual(self.take()[0], wanted)
        self.assertEqual(self.take([other]), (None, "batch"))
        self.plan.update(batch=50, filed_total=1)
        self.assertEqual(crawlstate.reserve(self.conn, self.plan, self.now, "run-1", 1, frozenset(), frozenset({other}))[1], "filed_total")
        self.plan.update(filed_total=500, per_domain_per_day=1)
        same = self.add("/again")
        self.assertEqual(self.take([same], held=[other]), (None, "nothing_queued"))

    def test_text_that_imitates_a_request_gets_nothing(self):
        self.plan.update(fetches_per_day=1)
        first = self.add("/a")
        self.take()
        ident = self.ask()
        self.add("/b", host="b.test", topic=f"work:{ident}", found_from=f"request:{ident}")
        requested, held = crawlworks.rows(self.conn, self.index)
        self.assertEqual((requested, held), (frozenset(), frozenset()))
        self.assertEqual(self.take(requested, held), (None, "fetches_per_day"))


class WhichRows(Case):
    def test_the_rows_of_open_requests_are_requested(self):
        ident = self.ask()
        row = self.add("/a")
        crawlstate.link_work(self.conn, ident, row, made=True)
        self.assertEqual(crawlworks.rows(self.conn, self.index), (frozenset({row}), frozenset()))

    def test_a_row_made_for_a_request_the_owner_removed_is_held(self):
        ident = self.ask()
        row = self.add("/a")
        crawlstate.link_work(self.conn, ident, row, made=True)
        agentworks.remove(self.index, request=ident, now=self.now)
        self.assertEqual(crawlworks.rows(self.conn, self.index), (frozenset(), frozenset({row})))

    def test_a_row_that_was_there_already_goes_back_to_being_any_row(self):
        ident = self.ask()
        row = self.add("/a")
        crawlstate.link_work(self.conn, ident, row, made=False)
        agentworks.remove(self.index, request=ident, now=self.now)
        self.assertEqual(crawlworks.rows(self.conn, self.index), (frozenset(), frozenset()))

    def test_a_store_that_cannot_be_read_holds_the_rows_made_for_requests(self):
        ident = self.ask()
        row = self.add("/a")
        crawlstate.link_work(self.conn, ident, row, made=True)
        os.chmod(agentworks.path_of(self.index), 0o666)
        self.assertEqual(crawlworks.rows(self.conn, self.index), (frozenset(), frozenset({row})))

    def test_no_store_and_no_link_is_nothing(self):
        self.assertEqual(crawlworks.rows(self.conn, self.index), (frozenset(), frozenset()))


class Fetching(Case):
    """The fetch step with a requested row."""

    def link(self, row):
        ident = self.ask()
        crawlstate.link_work(self.conn, ident, row, made=True)
        return ident

    def test_the_step_takes_it_when_the_days_fetches_are_used_up(self):
        self.plan.update(fetches_per_day=1)
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES (?, 'fetch', 1)", (self.now.strftime("%Y-%m-%d"),))
        row = self.add("/dead")
        self.link(row)
        self.run_step()
        self.assertEqual(self.row(row)["tries"], 1)

    def test_a_requested_rows_failure_is_not_given_to_the_breaker(self):
        self.plan.update(consecutive_failures=1)
        row = self.add("/dead")
        self.link(row)
        self.run_step()
        self.assertEqual((crawlguard.load_state(self.index)[0]["history"], self.tripped), ([], []))

    def test_an_ordinary_rows_failure_still_is_whatever_its_topic_says(self):
        self.plan.update(consecutive_failures=1)
        self.ask()
        self.add("/dead", topic="work:request", found_from="request")
        with self.assertRaises(crawlrun_BreakerTripped()):
            self.run_step()

    def test_a_refusal_of_a_requested_row_is_charged_to_its_site(self):
        self.srv.routes["/no"] = test_crawlfetch.reply(403, body=b"no")
        row = self.add("/no")
        self.link(row)
        with mock.patch.object(crawlfetch, "pdf_limit", return_value=1_000_000):
            self.run_step()
        self.assertEqual(self.counters().get((self.now.strftime("%Y-%m-%d"), "refusal:a.test")), 1)

    def test_a_page_at_the_address_of_a_requested_copy_is_not_the_work(self):
        self.doc("/abstract")
        row = self.add("/abstract")
        self.link(row)
        with mock.patch.object(crawlfetch, "pdf_limit", return_value=1_000_000):
            self.run_step()
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"], self.active_books()), ("rejected", crawlfetch.NOT_A_PDF, []))

    def test_with_pdf_files_off_it_is_rejected_for_that_with_no_request(self):
        row = self.add("/abstract")
        self.link(row)
        self.run_step()
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", crawlfetch.PDF_REASON))


def crawlrun_BreakerTripped():
    from kb import crawlrun
    return crawlrun.BreakerTripped


class Classify(unittest.TestCase):
    def test_a_paper_arxiv_does_not_know_is_rejected_and_not_tried_again(self):
        out = crawlfetch.classify(crawlfetch.capture_url.FetchError("paper not found at arXiv (the metadata answer has no entry)"))
        self.assertEqual((out.kind, out.reason, out.retry), ("rejected", crawlfetch.NO_PAPER, False))
        self.assertIn(crawlfetch.NO_PAPER, crawlfetch.REASONS)


class TheRefillPoint(unittest.TestCase):
    def test_the_refill_serves_requests_before_it_looks_for_copies_or_fills(self):
        with open(crawlrefill.__file__, encoding="utf-8") as f:
            text = f.read()
        run = text[text.index("def _run("):]
        self.assertLess(run.index("works()"), run.index("copies()\n            except"))
        self.assertLess(run.index("works()"), run.index("discover.fill("))


class AddressServing(Case):
    """The crawl serves a request by address (the plan `2026-12-24-let-an-agent-ask-for-a-source-by-its-address`, increment B)."""

    def setUp(self):
        super().setUp()
        from engine.tests.test_capture_repo import ARCHIVE, COMMIT
        self.archive, self.commit = ARCHIVE, COMMIT
        for host in ("a.test", "github.com", "codeload.github.com", "evil.example", "held.test"):
            self.dns[host] = [test_crawlfetch.ALL_PUBLIC]
        tls = mock.patch.object(test_crawlfetch.webclient, "_tls_wrap", lambda sock, host: sock)
        tls.start()
        self.addCleanup(tls.stop)

    def address(self, value):
        return agentworks.add(self.index, kind="address", value=value, reason="cited", project="sc2bot", bound=BOUND, now=self.now,
                              admit=lambda address: None)["id"]

    def lookups_spent(self):
        return self.counters().get((self.now.strftime("%Y-%m-%d"), crawlstate.LOOKUPS), 0)

    def cycle(self, **kw):
        """A refill's request step, the fetch, and the request step again, which ends what the fetch finished."""
        self.serve()
        self.run_step(**kw)
        with mock.patch.object(card, "generations", return_value=[1]):          # the card step has made its card
            self.serve()

    def version_of(self, book):
        return self.store.read_version(book, self.store.read_book(book)["current_version"])

    def serve_repository(self, owner="Someone", repo="Some-Tool"):
        self.srv.routes[f"/{owner}/{repo}/archive/HEAD.tar.gz"] = test_crawlfetch.reply(
            302, headers=[("Location", f"https://codeload.github.com/{owner}/{repo}/tar.gz/{self.commit}")], ctype="text/html")
        self.srv.routes[f"/{owner}/{repo}/tar.gz/{self.commit}"] = test_crawlfetch.reply(200, body=self.archive, ctype="application/x-gzip")

    # -- what is held
    def test_a_held_book_at_the_address_ends_the_request_with_it(self):
        book = self.book(key=("url", "http://a.test/p"))
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual((self.rows(), self.lookups_spent()), ([], 0))

    def test_a_held_repository_asked_for_in_another_case_ends_the_request_with_it(self):
        book = self.book(key=("url", "https://github.com/someone/some-tool"))
        ident = self.address("https://github.com/Someone/Some-Tool")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))

    def test_a_row_the_queue_holds_at_the_address_is_linked_whatever_its_source(self):
        row = self.add("/p", source="web-search")
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})
        self.assertEqual(len(self.rows()), 1)

    # -- what is queued
    def test_otherwise_the_address_is_queued_for_the_request_and_one_lookup_is_spent(self):
        ident = self.address("http://a.test/p")
        get = test_crawlworks_get()
        self.serve(get)
        [row] = self.rows()
        self.assertEqual((row["source"], row["identity_key"], row["address"], row["status"], row["topic"]), ("request", "http://a.test/p", "http://a.test/p", "queued", None))
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row["id"], True)})
        self.assertEqual((get.urls, self.lookups_spent()), ([], 1))

    def test_with_the_days_lookups_used_up_it_waits(self):
        self.plan.update(request_lookups_per_day=1)
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES (?, ?, 1)", (self.now.strftime("%Y-%m-%d"), crawlstate.LOOKUPS))
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual((self.rows(), self.ended(ident)[0]), ([], "waiting"))

    def test_the_requested_row_is_taken_before_a_topics_row(self):
        self.doc("/topic")
        self.doc("/asked")
        self.add("/topic")
        self.address("http://a.test/asked")
        self.serve()
        self.plan.update(batch=1)
        self.run_step()
        taken = [r["address"] for r in self.rows() if r["status"] != "queued"]
        self.assertEqual(taken, ["http://a.test/asked"])

    # -- what is filed
    def test_a_page_is_filed_and_the_request_ends_with_its_book(self):
        self.doc("/p")
        ident = self.address("http://a.test/p")
        self.cycle()
        state, _why, book = self.ended(ident)
        self.assertEqual(state, "available")
        self.assertEqual((self.store.read_book(book)["kind"], self.version_of(book)["source"]["fetcher"]), ("web page", "web"))

    def test_a_markdown_file_is_filed(self):
        self.srv.routes["/notes.md"] = test_crawlfetch.reply(200, body=b"# Notes\n\nSome words in Markdown about a build order.\n", ctype="text/markdown")
        ident = self.address("http://a.test/notes.md")
        self.cycle()
        state, _why, book = self.ended(ident)
        self.assertEqual(state, "available")
        self.assertEqual(self.version_of(book)["source"]["fetcher"], "web")

    def test_a_repository_root_is_filed_as_a_repository(self):
        self.plan.update(repo_max_mb=5)
        self.serve_repository()
        ident = self.address("https://github.com/Someone/Some-Tool")
        self.cycle(rss_reader=test_crawlfetch.readable)
        state, _why, book = self.ended(ident)
        self.assertEqual(state, "available")
        self.assertEqual((self.store.read_book(book)["kind"], self.version_of(book)["source"]["fetcher"]), ("repository", "github-repo"))

    def test_a_page_whose_row_came_from_another_source_is_filed_with_pdfs_off(self):
        self.doc("/w")
        row = self.add("/w", source="web-search")
        ident = self.address("http://a.test/w")
        self.cycle()
        self.assertEqual(self.row(row)["status"], "kept")
        self.assertEqual(self.ended(ident)[0], "available")

    def test_a_requested_works_row_is_still_refused_with_pdfs_off(self):
        row = self.add("/abstract")
        crawlstate.link_work(self.conn, self.ask("arxiv", "2101.00009"), row, made=True)
        self.address("http://a.test/other")
        self.run_step()
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", crawlfetch.PDF_REASON))

    # -- what ends as blocked
    def test_a_redirect_to_a_blacklisted_host_ends_as_blocked_and_the_breaker_is_not_given_it(self):
        self.plan.update(consecutive_failures=1)
        self.srv.routes["/go"] = test_crawlfetch.redirect("http://evil.example/p")
        ident = self.address("http://a.test/go")
        self.cycle()
        self.assertEqual(self.ended(ident)[:2], ("ended", "the address is blocked"))
        self.assertEqual((crawlguard.load_state(self.index)[0]["history"], self.tripped), ([], []))

    def twice(self, control=True):
        """Two cycles, with the control lookup answering `control` and the row due again between them (plan
        `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment C: an ending answer ends at its second try in a row)."""
        with mock.patch.object(crawlfetch, "control_lookup", lambda timeout: control):
            for _ in range(2):
                self.conn.execute("UPDATE candidates SET next_try = NULL")
                self.cycle()

    def test_a_name_that_resolves_to_a_private_address_ends_as_the_fetch_failed(self):
        self.dns["inside.test"] = ["10.0.0.5"]
        self.doc("/p")
        ident = self.address("http://inside.test/p")
        self.twice()
        self.assertEqual(self.ended(ident)[:2], ("ended", "the fetch failed"))        # as a name that does not resolve: the ending tells no internal name
        self.assertEqual(self.srv.hits, [])

    def test_a_redirect_to_a_held_host_ends_as_blocked(self):
        self.srv.routes["/go"] = test_crawlfetch.redirect("http://held.test/p")
        self.doc("/p")
        ident = self.address("http://a.test/go")
        self.cycle(registry=test_crawlfetch.held_registry("held.test"))
        self.assertEqual(self.ended(ident)[:2], ("ended", "the address is blocked"))

    # -- the plan `2026-12-24-close-the-findings-of-the-security-review-of-requests-by-address`, increment B
    def test_a_name_that_does_not_exist_ends_at_its_second_answer_as_the_fetch_failed(self):
        ident = self.address("http://nowhere.test/p")
        self.twice()
        self.assertEqual(self.ended(ident)[:2], ("ended", "the fetch failed"))
        [row] = self.rows()
        self.assertEqual((row["status"], row["reason"]), ("rejected", crawlfetch.ENDING_ANSWER))

    def test_in_a_resolver_outage_a_name_that_does_not_exist_ends_nothing(self):
        ident = self.address("http://nowhere.test/p")
        self.twice(control=False)
        self.assertEqual(self.ended(ident)[0], "waiting")
        [row] = self.rows()
        self.assertEqual((row["status"], row["tries"]), ("queued", 0))

    def test_a_private_answer_is_stored_as_a_missing_name_is(self):
        self.dns["inside.test"] = ["10.0.0.5"]
        self.address("http://inside.test/p")
        self.address("http://nowhere.test/p")
        with mock.patch.object(crawlfetch, "control_lookup", lambda timeout: True):
            self.serve()
            self.run_step()
        self.assertEqual({(r["status"], r["reason"], r["tries"]) for r in self.rows()}, {("queued", crawlfetch.ENDING_ANSWER, 0)})

    def test_a_variant_of_a_removed_address_already_queued_is_ended_and_its_row_is_not_fetched(self):
        self.doc("/p")
        first = self.address("http://a.test/p")
        second = self.address("http://a.test/p?x=1")
        self.serve()
        self.assertEqual(len(self.rows()), 2)
        agentworks.remove(self.index, request=first, now=self.now)
        crawlworks.end_removed(self.conn, self.index, self.now)          # as the refill does before the pass
        self.serve()
        self.assertEqual(self.ended(second), ("ended", "held for the owner", None))
        self.assertEqual({(r["status"], r["reason"]) for r in self.rows()}, {("rejected", crawlworks.REMOVED_ROW)})
        self.run_step()
        self.assertEqual(self.srv.hits, [])

    def test_a_variant_of_a_removed_address_not_yet_served_is_ended_and_nothing_is_queued(self):
        first = self.address("http://a.test/p")
        second = self.address("http://www.a.test/P/")
        agentworks.remove(self.index, request=first, now=self.now)
        self.serve()
        self.assertEqual((self.ended(second), self.rows(), self.lookups_spent()), (("ended", "held for the owner", None), [], 0))

    def test_a_variant_vetoed_after_the_request_step_is_not_fetched(self):
        self.doc("/p")
        first = self.address("http://a.test/p")
        second = self.address("http://a.test/p?x=1")
        self.serve()
        agentworks.remove(self.index, request=first, now=self.now)
        self.assertEqual(crawlworks.fetch_rows(self.conn, self.index)[2], frozenset())
        self.run_step()
        self.assertEqual(self.srv.hits, [])
        self.assertEqual(self.ended(second)[0], "waiting")

    def test_a_request_that_fails_in_the_pass_does_not_keep_a_variant_from_its_veto(self):
        older = self.address("http://a.test/q")
        first = self.address("http://a.test/p")
        second = self.address("http://a.test/p?x=1")
        agentworks.remove(self.index, request=first, now=self.now)
        with mock.patch.object(crawlworks._Lookup, "one", side_effect=KbError("the lookup failed")):
            with self.assertRaises(KbError):
                self.serve()
        self.assertEqual(self.ended(second), ("ended", "held for the owner", None))
        self.assertEqual(self.ended(older)[0], "waiting")

    def test_a_name_that_does_not_resolve_ends_a_request_for_a_work_as_the_fetch_failed(self):
        self.assertEqual(crawlworks._FETCH_REASONS[crawlfetch.RESOLVE], "the fetch failed")

    def test_an_escaped_variant_open_before_the_removal_is_ended_and_held(self):
        self.doc("/p")
        first = self.address("http://a.test/p")
        second = self.address("http://a.test/x/%2e%2e/p")
        self.serve()
        agentworks.remove(self.index, request=first, now=self.now)
        self.assertEqual(crawlworks.fetch_rows(self.conn, self.index)[2], frozenset())
        self.serve()
        self.assertEqual(self.ended(second), ("ended", "held for the owner", None))
        self.run_step()
        self.assertEqual(self.srv.hits, [])

    def test_a_redirect_to_an_escaped_root_is_refused(self):
        self.srv.routes["/o/r/%2E"] = test_crawlfetch.reply(200, body=b"<html><body>the repository page, long enough to keep</body></html>")
        for n, target in enumerate(("https://github.com/o/r/%2E", "https://github.com/%2E/o/r", "https://github.com/o/%2E/r", "https://github.com//o/r",
                                    "https://github.com/o/next%2Ejs")):
            with self.subTest(target=target):
                self.srv.routes[f"/esc{n}"] = test_crawlfetch.redirect(target)
                ident = self.address(f"http://a.test/esc{n}")
                self.cycle()
                self.assertEqual(self.ended(ident), ("ended", "the fetch failed", None))
                [row] = [r for r in self.rows() if r["id"] == crawlstate.work_links(self.conn)[ident][0]]
                self.assertEqual((row["status"], row["reason"]), ("rejected", crawlfetch.NOT_ALLOWED))       # refused at the hop, not a page that was not found

    def test_another_path_on_the_host_of_a_removed_address_is_served(self):
        first = self.address("http://a.test/p")
        agentworks.remove(self.index, request=first, now=self.now)
        other = self.address("http://a.test/q")
        self.serve()
        self.assertEqual(self.ended(other)[0], "waiting")
        self.assertEqual(len(self.rows()), 1)

    def test_a_redirect_to_a_github_root_is_refused_with_repositories_on_and_off(self):
        self.srv.routes["/owner/repo"] = test_crawlfetch.reply(200, body=b"<html><body>the repository page, long enough to keep</body></html>")
        for n, (target, reader) in enumerate((("https://github.com/owner/repo", test_crawlfetch.readable), ("https://github.com/owner/repo?tab=readme-ov-file", test_crawlfetch.readable),
                                              ("https://github.com/owner/repo", test_crawlfetch.unreadable), ("http://www.github.com/owner/repo?tab=x", test_crawlfetch.unreadable))):
            with self.subTest(target=target, reader=reader):
                self.plan.update(repo_max_mb=5)
                self.srv.routes[f"/go{n}"] = test_crawlfetch.redirect(target)
                ident = self.address(f"http://a.test/go{n}")
                self.cycle(rss_reader=reader)
                self.assertEqual(self.ended(ident), ("ended", "the fetch failed", None))
                [row] = [r for r in self.rows() if r["id"] == crawlstate.work_links(self.conn)[ident][0]]
                self.assertEqual((row["status"], row["reason"]), ("rejected", crawlfetch.NOT_ALLOWED))
        self.assertNotIn("/owner/repo", [hit[0] for hit in self.srv.hits])
        root = self.address("https://github.com/owner/repo")
        self.serve()
        self.assertEqual(self.ended(root)[0], "waiting")

    # -- repositories off for the run
    def test_with_repositories_off_for_the_run_a_requested_root_is_left_for_a_later_try(self):
        self.plan.update(repo_max_mb=5)
        self.serve_repository()
        self.srv.routes["/Someone/Some-Tool"] = test_crawlfetch.reply(200, body=b"<html><body>the repository page</body></html>")
        ident = self.address("https://github.com/Someone/Some-Tool")
        self.cycle(rss_reader=test_crawlfetch.unreadable)
        [row] = self.rows()
        self.assertEqual((row["status"], row["reason"], row["next_try"] is not None, row["book_id"]), ("queued", crawlfetch.REQUEST_REPOS_OFF, True, None))
        self.assertEqual((self.srv.hits, self.ended(ident)[0]), ([], "waiting"))
        self.assertEqual(self.store.list_books(), [])

    def test_a_link_moved_to_another_copy_is_not_taken_as_the_address(self):
        row = self.add("/p")
        copy = self.add("/copy.pdf")
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual(crawlworks.fetch_rows(self.conn, self.index)[2], frozenset({row}))
        crawlstate.move_work_links(self.conn, {row}, copy, made=True)              # as the search for other copies moves it
        requested, _held, by_address, _papers = crawlworks.fetch_rows(self.conn, self.index)
        self.assertEqual((requested, by_address), (frozenset({copy}), frozenset()))

    def test_a_finally_refused_row_ends_the_request_and_no_other_copy_is_waited_for(self):
        row = self.add("/p")
        ident = self.address("http://a.test/p")
        self.serve()
        self.conn.execute("UPDATE candidates SET status = 'failed', reason = ?, source_id = 'openalex:W7' WHERE id = ?", ("failed 3 times: the site refused (HTTP 403)", row))
        self.serve()
        self.assertEqual(self.ended(ident)[:2], ("ended", "the site refused"))

    def test_the_fetch_step_reads_the_store_of_requests_once(self):
        self.doc("/p")
        self.address("http://a.test/p")
        self.serve()
        with mock.patch.object(agentworks, "open_requests", wraps=agentworks.open_requests) as opened:
            self.run_step()
        self.assertEqual(opened.call_count, 1)

    def test_when_the_store_cannot_be_read_no_row_is_by_address(self):
        self.address("http://a.test/p")
        self.serve()
        with mock.patch.object(agentworks, "open_requests", side_effect=KbError("cannot be read")):
            self.assertEqual(crawlworks.fetch_rows(self.conn, self.index), (frozenset(), frozenset({self.rows()[0]["id"]}), frozenset(), frozenset()))

    def test_a_github_row_of_discovery_in_another_case_serves_a_request_for_that_repository(self):
        # the plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment E
        found = "https://github.com/Owner/Repo"
        row = self.conn.execute("INSERT INTO candidates(identity_key, address, source, found_from, topic, domain, weight, status, added, updated) VALUES (?,?,?,?,?,?,?,?,?,?)",
                                (found, found, "github", "q", "verification", "github.com", 1, "queued", "2026-11-16T10:00:01Z", "2026-11-16T10:00:01Z")).lastrowid
        ident = self.address("https://github.com/owner/repo")
        self.serve()
        self.assertEqual(len(self.rows()), 1)                                   # no second row is queued
        self.assertEqual(crawlstate.work_links(self.conn)[ident], (row, False))
        self.assertEqual(self.lookups_spent(), 0)

    def test_with_repositories_off_for_the_run_a_topics_root_is_still_a_page(self):
        self.plan.update(repo_max_mb=5)
        self.srv.routes["/Someone/Some-Tool"] = test_crawlfetch.reply(200, body=b"<html><body>the repository page</body></html>")
        self.dns["github.com"] = [test_crawlfetch.ALL_PUBLIC]
        address = "https://github.com/Someone/Some-Tool"
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, found_from, topic, domain, weight, status, added, updated) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (address, address, "web-search", "web:q", "verification", "github.com", 1, "queued", "2026-11-16T10:00:01Z", "2026-11-16T10:00:01Z"))
        self.run_step(rss_reader=test_crawlfetch.unreadable)
        [row] = self.rows()
        self.assertEqual(self.store.read_book(row["book_id"])["kind"], "web page")


class EmptyBooks(Case):
    """A book that holds no filed file, as an owner's failed capture leaves one, answers no request (the plan
    `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`, increment A)."""

    address = AddressServing.address

    def empty(self, key=None, versions=("failed",), title="", kind="web page"):
        book = self.store.create_book(title=title, kind=kind, auto_filed=False)
        if key:
            self.ident.register(key[0], key[1], book)
        for how in versions:
            version = self.store.add_version(book)
            if how == "failed":
                stages.mark(self.store, book, version, "fetched", "failed", reason="HTTP 403")
            elif how == "filed":
                stages.mark(self.store, book, version, "fetched", "done")
            elif how == "payload":                  # a stop between the filing and the mark
                self.store.file_payload(book, version, "original", {"page.html": b"<p>x</p>"}, primary="page.html", tool="test")
                stages.mark(self.store, book, version, "fetched", "failed", reason="stopped")
        return book

    def only_row(self):
        [row] = self.rows()
        return row

    # -- the request step looks past the book
    def test_a_request_by_address_is_queued_past_an_empty_book(self):
        self.empty(("url", "http://a.test/p"))
        ident = self.address("http://a.test/p")
        self.serve()
        row = self.only_row()
        self.assertEqual((row["source"], row["status"]), ("request", "queued"))
        self.assertEqual(self.ended(ident)[0], "waiting")
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row["id"], True)})

    def test_a_book_with_no_version_is_looked_past_too(self):
        self.empty(("url", "http://a.test/p"), versions=())
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual(self.only_row()["status"], "queued")
        self.assertEqual(self.ended(ident)[0], "waiting")

    def test_a_request_by_arxiv_id_is_queued_past_an_empty_book(self):
        self.empty(("arxiv", "2101.00001"), kind="preprint")
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual(self.only_row()["identity_key"], "arxiv:2101.00001")
        self.assertEqual(self.ended(ident)[0], "waiting")

    def test_a_request_by_doi_is_looked_up_past_an_empty_book_at_its_address(self):
        self.empty(("url", "https://doi.org/" + DOI))
        ident = self.ask()
        get = Get({DOI: work()})
        self.serve(get)
        self.assertTrue(get.urls)
        self.assertEqual([r["address"] for r in self.rows()], [PDF])
        self.assertEqual(self.ended(ident)[0], "waiting")

    def test_a_request_by_title_is_looked_up_past_an_empty_book_of_the_title(self):
        self.empty(title=TITLE)
        ident = self.ask("title", TITLE)
        get = Get(found=[work()])
        self.serve(get)
        self.assertTrue(get.urls)
        self.assertEqual([r["address"] for r in self.rows()], [PDF])
        self.assertEqual(self.ended(ident)[0], "waiting")

    def test_an_older_filed_version_still_ends_the_request_with_the_book(self):
        book = self.empty(("url", "http://a.test/p"), versions=("filed", "failed"))
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))
        self.assertEqual(self.rows(), [])

    def test_a_filed_payload_under_a_failed_stage_is_a_filed_file(self):
        book = self.empty(("url", "http://a.test/p"), versions=("payload",))
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual(self.ended(ident), ("available", None, book))

    # -- a row already on the book
    def test_a_row_rejected_as_already_held_on_the_book_is_queued_again_and_linked(self):
        book = self.empty(("url", "http://a.test/p"))
        row = self.queued("http://a.test/p", status="rejected", reason=crawlfetch.ALREADY_HELD, book=book, source="web-search")
        self.conn.execute("UPDATE candidates SET tries = 2 WHERE id = ?", (row,))
        ident = self.address("http://a.test/p")
        self.serve()
        again = self.only_row()
        self.assertEqual((again["id"], again["status"], again["reason"], again["tries"]), (row, "queued", None, 2))
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})
        self.assertEqual(self.ended(ident)[0], "waiting")

    def test_a_row_of_the_book_in_another_status_is_not_queued_again(self):
        book = self.empty(("url", "http://a.test/p"))
        row = self.queued("http://a.test/p", status="failed", reason="HTTP 503", book=book, source="web-search")
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual(self.only_row()["status"], "failed")
        self.assertEqual(self.only_row()["id"], row)
        self.assertEqual(self.ended(ident), ("ended", "the fetch failed", None))      # a failed row is final: it ends the request, and not with the book

    def test_the_paper_row_of_an_arxiv_request_rejected_on_an_empty_book_is_queued_again(self):
        book = self.empty(("arxiv", "2101.00001"), kind="preprint")
        row = self.queued("https://arxiv.org/abs/2101.00001", status="rejected", reason=crawlfetch.ALREADY_HELD, book=book, source="arxiv", key="arxiv:2101.00001")
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        self.assertEqual((self.only_row()["id"], self.only_row()["status"]), (row, "queued"))
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})

    def test_a_doi_of_an_arxiv_paper_takes_the_same_path(self):
        book = self.empty(("arxiv", "2101.00001"), kind="preprint")
        row = self.queued("https://arxiv.org/abs/2101.00001", status="rejected", reason=crawlfetch.ALREADY_HELD, book=book, source="arxiv", key="arxiv:2101.00001")
        ident = self.ask("doi", "10.48550/arXiv.2101.00001")
        self.serve()
        self.assertEqual((self.only_row()["id"], self.only_row()["status"]), (row, "queued"))
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (row, False)})

    def test_a_kept_row_whose_book_holds_no_file_ends_its_request_as_the_fetch_failed(self):
        book = self.empty(("url", "http://a.test/p"))
        ident = self.address("http://a.test/p")
        self.serve()
        self.conn.execute("UPDATE candidates SET status = 'kept', book_id = ? WHERE id = ?", (book, self.only_row()["id"]))
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the fetch failed", None))

    def test_an_index_entry_naming_a_book_that_cannot_be_read_is_not_looked_past(self):
        self.ident.register("url", "http://a.test/p", "01ARZ3NDEKTSV4RRFFQ69G5FAV")
        ident = self.address("http://a.test/p")
        self.serve()
        self.assertEqual((self.rows(), self.ended(ident)), ([], ("ended", "rejected earlier", None)))

    def test_a_rejected_copy_on_a_weeded_failed_capture_still_ends_as_rejected_earlier(self):
        weeded = self.book(state="weeded", events=[("capture_failed", {"reason": "not a PDF"})])
        self.queued(PDF, status="rejected", reason="not a PDF", book=weeded)
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(None, PDF)])}))
        self.assertEqual(self.ended(ident), ("ended", "rejected earlier", None))

    def test_a_linked_row_rejected_on_an_empty_book_ends_the_request_as_the_fetch_failed(self):
        book = self.empty(("url", "http://a.test/p"))
        ident = self.address("http://a.test/p")
        self.serve()
        row = self.only_row()["id"]
        self.conn.execute("UPDATE candidates SET status = 'rejected', reason = ?, book_id = ? WHERE id = ?", (crawlfetch.ALREADY_HELD, book, row))
        self.serve()
        self.assertEqual(self.ended(ident), ("ended", "the fetch failed", None))

    def test_the_page_row_of_an_arxiv_request_on_an_empty_book_is_passed_over(self):
        book = self.empty(("url", "https://arxiv.org/abs/2101.00001"))
        page = self.queued("https://arxiv.org/abs/2101.00001", status="rejected", reason=crawlfetch.ALREADY_HELD, book=book)
        ident = self.ask("arxiv", "2101.00001")
        self.serve()
        paper = [r for r in self.rows() if r["identity_key"] == "arxiv:2101.00001"]
        self.assertEqual(len(paper), 1)
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (paper[0]["id"], True)})
        self.assertEqual(_status(self, page), "rejected")

    def test_an_openalex_copy_on_an_empty_book_is_skipped_and_no_other_copy_ends_as_no_open_copy(self):
        book = self.empty(("url", PDF))
        self.queued(PDF, status="rejected", reason=crawlfetch.ALREADY_HELD, book=book)
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(None, PDF)])}))
        self.assertEqual(self.ended(ident), ("ended", "no open copy", None))

    def test_an_openalex_copy_on_an_empty_book_is_skipped_for_the_next_copy(self):
        book = self.empty(("url", PDF))
        skipped = self.queued(PDF, status="rejected", reason=crawlfetch.ALREADY_HELD, book=book)
        ident = self.ask()
        self.serve(Get({DOI: work(locations=[place(None, PDF), place(None, OTHER_PDF)])}))
        [other] = [r for r in self.rows() if r["address"] == OTHER_PDF]
        self.assertEqual(crawlstate.work_links(self.conn), {ident: (other["id"], True)})
        self.assertEqual(_status(self, skipped), "rejected")


def _status(case, row):
    return case.conn.execute("SELECT status FROM candidates WHERE id = ?", (row,)).fetchone()[0]


def test_crawlworks_get():
    return Get()


if __name__ == "__main__":
    unittest.main()
