"""`kb capture <address>`: the owner's capture of any address through the fetcher that claims it (the plan
`2026-12-24-one-owner-command-captures-any-address-through-the-fetchers`, Increment B).

The tests use the fake resolver and server of `test_webclient` (every request goes to a server on this machine) and a temporary library; the arXiv capture is
replaced, since arXiv is off the machine. Nothing here touches the real network or the owner's config.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_capture_any`."""
import contextlib
import datetime
import io
import json
import os
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)
from engine.tests.test_capture_repo import ARCHIVE, COMMIT
from engine.tests.test_store import StoreCase
from engine.tests.test_webclient import Net, redirect, reply
from engine.tests.test_weblists import Fake, ok as list_ok, plan as lists_plan

from kb import KbError, capture_any, capture_arxiv, crawlguard, crawllists, fetchers, identity, webaddr, webclient, weblists
from kb import __main__ as cli

PAGE = b"<html><head><title>A page</title></head><body>Some words on a page.</body></html>"
PDF = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Type /Catalog >>\nendobj\ntrailer\n%%EOF\n"
NOTES = b"# Notes\n\nSome words in Markdown.\n"
NOW = datetime.datetime(2026, 12, 24, 12, 0, tzinfo=datetime.timezone.utc)
HOSTS = ("a.test", "github.com", "codeload.github.com", "evil.example", "listed.example", "held.test", "arxiv.org")


class Case(Net, StoreCase):
    def setUp(self):
        Net.setUp(self)
        StoreCase.setUp(self)
        self.ident = identity.Identity(self.index)
        for host in HOSTS:
            self.dns[host] = ["93.184.216.34"]
        tls = mock.patch.object(webclient, "_tls_wrap", lambda sock, host: sock)       # https to the fake server, as `test_capture_repo` does
        tls.start()
        self.addCleanup(tls.stop)
        os.makedirs(self.cfg, exist_ok=True)
        self.black = os.path.join(self.cfg, "black.txt")
        self.allow = os.path.join(self.cfg, "allow.txt")
        for path, text in ((self.black, "evil.example\n"), (self.allow, "")):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            os.chmod(path, 0o600)
        self.write_plan()

    def write_plan(self, gap=0, arxiv_gap=0, urlhaus=False):
        path = os.path.join(self.cfg, "crawl-plan.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"[pacing]\nmin_gap_s = {gap}\nmin_gap_arxiv_s = {arxiv_gap}\njitter = 0\n[files]\nblacklist = {self.black}\nallow = {self.allow}\n"
                    + ("[lists]\nurlhaus_recent = on\n" if urlhaus else ""))
        os.chmod(path, 0o600)

    def store_urlhaus(self, *urls):
        """The URLhaus state the crawl's lists step keeps, with `urls` seen today."""
        folder = crawllists.lists_folder(self.index)
        weblists.ensure_private_dir(folder)
        today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        path = os.path.join(folder, "urlhaus.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"version": 1, "entries": {u: today for u in urls}, "last": None, "off_day": None}, f)
        os.chmod(path, 0o600)

    def store_lists(self):
        """Stored copies of the public lists, as the crawl's lists step leaves them: `listed.example` is on the phishing list."""
        floors = mock.patch.dict(weblists.MIN_ENTRIES, {"phishing_domains": 1, "public_suffix": 1})
        floors.start()
        self.addCleanup(floors.stop)
        matcher = capture_any.load_matcher(capture_any.plan_of(), self.index)
        report = matcher.update(Fake({"https://lists.example/phishing-domains-ACTIVE.txt": list_ok(b"listed.example\n"),
                                      "https://lists.example/public_suffix_list.dat": list_ok(b"com\ntest\nexample\n")}), NOW, lists_plan())
        self.assertFalse(report["stop"], report)

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["capture", *args])
        lines = out.getvalue().splitlines()
        return code, (json.loads(lines[-1]) if lines else None), err.getvalue()

    def direct(self, address, registry=None, **lim):
        plan = capture_any.plan_of()
        return capture_any.capture(self.store, self.ident, address, index_root=self.index, plan=plan, limits=capture_any.limits(**lim), allow_private=False,
                                   matcher=capture_any.load_matcher(plan, self.index), registry=registry)

    def source(self, out):
        return self.store.read_version(out["book_id"], out["version_id"])["source"]


class EachKind(Case):
    def test_a_page_a_pdf_and_a_markdown_file_are_taken_by_web(self):
        self.srv.routes["/page"] = reply(200, body=PAGE)
        self.srv.routes["/paper.pdf"] = reply(200, body=PDF, ctype="application/pdf")
        self.srv.routes["/notes.md"] = reply(200, body=NOTES, ctype="text/markdown")
        for path, kind in (("/page", "web page"), ("/paper.pdf", "paper"), ("/notes.md", "text")):
            code, out, err = self.run_cli(f"http://a.test{path}")
            self.assertEqual((code, out["status"], out["fetcher"]), (0, "filed", "web"), (path, err))
            self.assertEqual(self.store.read_book(out["book_id"])["kind"], kind, path)
            self.assertEqual(self.source(out)["fetcher"], "web", path)

    def test_a_repository_root_is_taken_by_github_repo(self):
        self.srv.routes["/Owner/Repo/archive/HEAD.tar.gz"] = redirect(f"https://codeload.github.com/Owner/Repo/tar.gz/{COMMIT}")
        self.srv.routes[f"/Owner/Repo/tar.gz/{COMMIT}"] = reply(200, body=ARCHIVE, ctype="application/x-gzip", length=False)
        code, out, err = self.run_cli("https://github.com/Owner/Repo")
        self.assertEqual((code, out["status"], out["fetcher"]), (0, "filed", "github-repo"), err)
        self.assertEqual(self.store.read_book(out["book_id"])["kind"], "repository")
        self.assertEqual(self.source(out)["fetcher"], "github-repo")

    def test_an_arxiv_address_is_taken_by_arxiv(self):
        seen = []

        def fake(store, ident, arxiv_id, **kw):
            seen.append((arxiv_id, kw))
            return {"status": "filed", "book_id": "B", "version_id": "V"}

        with mock.patch.object(capture_arxiv, "capture", fake):
            code, out, err = self.run_cli("https://arxiv.org/abs/2101.00001")
        self.assertEqual((code, out["fetcher"]), (0, "arxiv"), err)
        self.assertEqual(seen[0][0], "2101.00001")
        self.assertEqual(seen[0][1]["fetcher"], "arxiv")
        self.assertIsInstance(seen[0][1]["policy"], webclient.Policy)
        self.assertEqual(self.srv.hits, [])

    def test_the_version_an_arxiv_address_names_is_the_one_captured(self):
        # plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment B: the owner's capture only
        from kb.fetchers import arxiv
        seen = []

        def fake(store, ident, arxiv_id, **kw):
            seen.append(arxiv_id)
            return {"status": "filed", "book_id": "B", "version_id": "V"}

        with mock.patch.object(capture_arxiv, "capture", fake):
            for address in ("https://arxiv.org/abs/2101.00001v1", "https://arxiv.org/pdf/2101.00001v3.pdf", "https://arxiv.org/abs/2101.00001",
                            "https://arxiv.org/abs/hep-th/9901001v2"):
                code, _out, err = self.run_cli(address)
                self.assertEqual(code, 0, err)
        self.assertEqual(seen, ["2101.00001v1", "2101.00001v3", "2101.00001", "hep-th/9901001v2"])
        self.assertEqual(arxiv.FETCHER.claim("https://arxiv.org/abs/2101.00001v1"), "2101.00001")      # the crawl's claim is unchanged
        self.assertEqual(webaddr.identity_key("https://arxiv.org/abs/2101.00001v1"), "arxiv:2101.00001")


class OutputAndExitCodes(Case):
    def test_a_second_run_is_held(self):
        self.srv.routes["/page"] = reply(200, body=PAGE)
        self.assertEqual(self.run_cli("http://a.test/page")[1]["status"], "filed")
        code, out, _err = self.run_cli("http://a.test/page")
        self.assertEqual((code, out["status"], out["fetcher"]), (0, "held", "web"))
        self.assertEqual(len(self.srv.hits), 1)

    def test_a_failed_fetch_exits_1_with_its_reason_recorded(self):
        self.srv.routes["/gone"] = reply(503, body=b"x")
        code, out, err = self.run_cli("http://a.test/gone")
        self.assertEqual((code, out["status"], out["fetcher"]), (1, "failed", "web"))
        self.assertIn("failed:", err)

    def test_a_type_that_is_turned_off_is_refused_with_exit_2_and_no_book(self):
        self.srv.routes["/paper.pdf"] = reply(200, body=PDF, ctype="application/pdf")
        code, out, err = self.run_cli("http://a.test/paper.pdf", "--pdf-max-mb", "0")
        self.assertEqual((code, out), (2, None))
        self.assertIn("refused:", err)
        self.assertEqual(self.store.list_books(), [])


class Refusals(Case):
    def assert_refused(self, *args, hits=0):
        code, out, err = self.run_cli(*args)
        self.assertEqual((code, out), (2, None), err)
        self.assertIn("refused:", err)
        self.assertEqual(len(self.srv.hits), hits)
        self.assertEqual(self.store.list_books(), [])
        return err

    def test_a_host_on_the_owner_blacklist(self):
        self.srv.routes["/p"] = reply(200, body=PAGE)
        self.assert_refused("http://evil.example/p")

    def test_a_host_on_a_stored_public_list(self):
        self.store_lists()
        self.srv.routes["/p"] = reply(200, body=PAGE)
        self.assert_refused("http://listed.example/p")

    def test_an_address_on_the_stored_urlhaus_list_when_the_plan_turns_it_on(self):
        self.write_plan(urlhaus=True)
        self.store_urlhaus("http://a.test/bad")
        self.srv.routes["/bad"] = reply(200, body=PAGE)
        self.assert_refused("http://a.test/bad")

    def test_the_urlhaus_list_is_not_applied_when_the_plan_leaves_it_off(self):
        self.store_urlhaus("http://a.test/bad")
        self.srv.routes["/bad"] = reply(200, body=PAGE)
        self.assertEqual(self.run_cli("http://a.test/bad")[0], 0)

    def test_a_redirect_to_a_blacklisted_host(self):
        self.srv.routes["/go"] = redirect("http://evil.example/p")
        self.srv.routes["/p"] = reply(200, body=PAGE)
        self.assert_refused("http://a.test/go", hits=1)

    def test_a_private_address_without_allow_private(self):
        self.srv.routes["/p"] = reply(200, body=PAGE)
        self.assert_refused("http://internal.test/p")

    def test_a_port_that_is_not_the_default(self):
        self.assert_refused("http://a.test:8080/p")

    def test_any_address_while_the_stop_file_is_present(self):
        self.srv.routes["/p"] = reply(200, body=PAGE)
        with open(os.path.join(self.index, "crawl.stop"), "w", encoding="utf-8") as f:
            f.write("")
        self.assertTrue(crawlguard.stop_requested(self.index))
        self.assert_refused("http://a.test/p")


def held_registry():
    """A registry where a site fetcher holds `held.test` and takes nothing, before the three of the engine."""
    site = fetchers.Fetcher(name="site", claim=lambda a: None, call=lambda *a, **k: {"status": "filed"}, exclusive_hosts=("held.test",))
    return (site, *fetchers.registry())


class HeldHosts(Case):
    def test_an_address_on_a_held_host_its_holder_does_not_take_is_refused_with_no_request(self):
        self.srv.routes["/p"] = reply(200, body=PAGE)
        with self.assertRaises(KbError):
            self.direct("http://held.test/p", registry=held_registry())
        self.assertEqual(self.srv.hits, [])

    def test_a_redirect_to_a_held_host_is_refused(self):
        self.srv.routes["/go"] = redirect("http://held.test/p")
        self.srv.routes["/p"] = reply(200, body=PAGE)
        with self.assertRaises(KbError):
            self.direct("http://a.test/go", registry=held_registry())
        self.assertEqual([p for p, _h in self.srv.hits], ["/go"])
        self.assertEqual(self.store.list_books(), [])


class ListsAndPacing(Case):
    def test_with_no_stored_list_the_output_says_only_the_owner_blacklist_applied(self):
        self.srv.routes["/p"] = reply(200, body=PAGE)
        self.assertEqual(self.run_cli("http://a.test/p")[1]["lists"], capture_any.OWNER_ONLY)

    def test_with_a_stored_list_the_output_says_nothing_of_the_lists(self):
        self.store_lists()
        self.srv.routes["/p"] = reply(200, body=PAGE)
        self.assertNotIn("lists", self.run_cli("http://a.test/p")[1])

    def test_the_policy_takes_the_plan_gap_and_the_arxiv_gap(self):
        self.write_plan(gap=3, arxiv_gap=7)
        seen = []
        with mock.patch.object(fetchers.Fetcher, "capture", lambda self, *a, **k: seen.append(k["policy"]) or {"status": "held", "book_id": "B", "version_id": "V"}):
            self.direct("http://a.test/p")
            self.direct("https://arxiv.org/abs/2101.00001")
        for policy in seen:
            self.assertEqual((policy.gap, policy.jitter, policy.site_gaps), (3, 0, {"arxiv.org": (7, 0)}))
            self.assertEqual(policy.host_gaps, webclient.arxiv_host_gaps(7, 0))           # Increment D of the 2026-12-30 plan
            self.assertEqual(set(policy.type_caps), set(capture_any.capture_url.TEXT_TYPES) if policy.type_caps else set())   # Increment F: the text types are held to the text limit
            self.assertEqual(policy.user_agent, webclient.GENERIC_USER_AGENT)


class Limits(Case):
    def test_with_pdfs_off_an_arxiv_address_is_refused_with_the_fetcher_reason(self):
        with mock.patch.object(capture_arxiv, "capture", lambda *a, **k: self.fail("no capture")):
            code, _out, err = self.run_cli("https://arxiv.org/abs/2101.00001", "--pdf-max-mb", "0")
        self.assertEqual(code, 2)
        self.assertIn(fetchers.PDF_OFF, err)

    def test_with_repositories_off_a_repository_root_is_taken_by_web_as_a_page(self):
        self.srv.routes["/Owner/Repo"] = reply(200, body=PAGE)
        code, out, err = self.run_cli("https://github.com/Owner/Repo", "--repo-max-mb", "0")
        self.assertEqual((code, out["status"], out["fetcher"]), (0, "filed", "web"), err)
        self.assertEqual(self.store.read_book(out["book_id"])["kind"], "web page")

    def test_a_pdf_over_the_page_cap_within_the_pdf_cap_is_filed(self):
        big = PDF + b"0" * (2 * 1024 * 1024)
        self.srv.routes["/big.pdf"] = reply(200, body=big, ctype="application/pdf")
        code, out, err = self.run_cli("http://a.test/big.pdf", "--page-max-mb", "1", "--pdf-max-mb", "5")
        self.assertEqual((code, out["status"]), (0, "filed"), err)
        self.assertEqual(self.source(out)["bytes"], len(big))

    def test_the_limits_map_as_the_crawl_maps_them(self):
        lim = capture_any.limits(page_mb=1, pdf_mb=0, text_kb=4096, repo_mb=0)
        self.assertEqual((lim.max_bytes, lim.page_bytes, lim.pdf_bytes, lim.text_bytes, lim.repo_bytes), (1024 * 1024, 1024 * 1024, None, 1024 * 1024, None))
        for bad in ({"page_mb": 0}, {"pdf_mb": -1}, {"text_kb": 1.5}, {"repo_mb": True}, {"timeout": 0}):
            with self.assertRaises(KbError, msg=bad):
                capture_any.limits(**bad)



class NamedOnly(Case):
    """The owner's command takes a fetcher that waits for the crawl plan to name it, whatever the plan says (the plan
    `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`, Increment B)."""

    def test_a_named_only_fetcher_is_asked_by_the_owners_command(self):
        calls = []

        def call(*a, **k):
            calls.append(a[2])
            return {"status": "filed", "book_id": "B"}

        site = fetchers.Fetcher(name="site", claim=lambda a: a if "held.test" in a else None, call=call, named_only=True, exclusive_hosts=("held.test",),
                                prepare=lambda limits, row, pdf_only: {})
        base = capture_any.plan_of()                       # the test's config folder, never the owner's files
        for names in ([], ["site"]):                       # whatever the crawl plan names
            with self.subTest(names=names):
                with mock.patch.object(capture_any, "plan_of", lambda path=None, n=names: dict(base, fetchers=n)):
                    out = self.direct("http://held.test/p", registry=(site, *fetchers.registry()))
                self.assertEqual(out["fetcher"], "site")
        self.assertEqual(calls, ["http://held.test/p", "http://held.test/p"])


if __name__ == "__main__":
    unittest.main()
