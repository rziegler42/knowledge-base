"""The policy of a fetch of the unattended crawl (`kb/crawlfetch.py`, Increment F of the plan `2026-11-16-run-the-steps-of-the-unattended-crawl`).

`crawlfetch.build` makes the one `webclient.Policy` under which every candidate is fetched, from the approved plan, the matcher and the Public Suffix List that the `lists` step left; `crawlfetch.classify` says what
a failed fetch was (a block by the policy, a refusal by the site, a candidate to reject, or a failure). These tests run the real shared client (`webclient.get`, and `capture_url.capture` for the capture) against the
fake resolver and the fake server of `test_webclient`; nothing here touches the real network.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_crawlfetch`."""
import datetime
import json
import os
import socket
import tempfile
import threading
import types
import unittest
from urllib.parse import urlsplit
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)
from engine.tests import test_crawllists, test_crawlrefill
from engine.tests.test_capture_arxiv import PDF1, atom
from engine.tests.test_capture_policy import PAGE
from engine.tests.test_discover import Source
from engine.tests.test_store import StoreCase, make_writable
from engine.tests.test_weblists import Fake, ok as list_ok, plan as lists_plan
from engine.tests.test_webclient import PRIVATE, Net, PeerSock, redirect, reply

from kb import KbError, capture_arxiv, capture_url, crawlbooks, crawlfetch, crawlguard, crawllog, crawlplan, crawlqueue, crawlrefill, crawlrun, crawlstate, identity, library, stages, store, webclient, weblists
from kb.capture_url import FetchError

NOW = datetime.datetime(2026, 11, 16, 12, 0, tzinfo=datetime.timezone.utc)
SUFFIXES = frozenset({"com", "org", "uk", "co.uk", "test", "example"})
ALL_PUBLIC = "93.184.216.34"


class Case(Net):
    def setUp(self):
        super().setUp()
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = os.path.realpath(self._tmp.name)
        self.index = os.path.join(self.dir, "index")
        os.makedirs(os.path.join(self.index, "crawl"), mode=0o700)
        for name in ("evil.example", "www.evil.example", "notevil.example", "listed.example", "other.listed.example", "urlhost.example", "pinned.example", "ok.example", "xn--bcher-kva.example", "flip.test"):
            self.dns.setdefault(name, [ALL_PUBLIC])
        self.black = os.path.join(self.dir, "black.txt")
        self.allow = os.path.join(self.dir, "allow.txt")
        for path, text in ((self.black, "evil.example\nbücher.example\n"), (self.allow, "")):
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            os.chmod(path, 0o600)
        lists = os.path.join(self.dir, "lists")
        weblists.ensure_private_dir(lists)
        floors = mock.patch.dict(weblists.MIN_ENTRIES, {"phishing_domains": 1, "public_suffix": 1})
        floors.start()
        self.addCleanup(floors.stop)
        self.matcher = weblists.Matcher(self.black, self.allow, lists, ["pinned.example"])
        feed = b"listed.example\npinned.example\n"
        report = self.matcher.update(Fake({"https://lists.example/phishing-domains-ACTIVE.txt": list_ok(feed), "https://lists.example/public_suffix_list.dat": list_ok(b"com\nuk\nco.uk\ntest\nexample\n")}),
                                     NOW, lists_plan())
        self.assertFalse(report["stop"], report)
        self.matcher.set_urls("urlhaus_recent", ["http://urlhost.example/bad/page", "http://10.9.9.9/x"])
        self.plan = dict(crawlplan.defaults(), min_gap_s=0, min_gap_arxiv_s=0, jitter=0, fetch_timeout_s=20)

    def build(self, **plan):
        return crawlfetch.build(dict(self.plan, **plan), self.matcher, SUFFIXES, self.index)

    def fetch(self, address, fp=None, **kw):
        fp = fp or self.build()
        return webclient.get(address, policy=fp.policy, max_bytes=fp.max_bytes, timeout=fp.timeout, total_timeout=fp.total_timeout, **kw)

    def page(self, path="/p", body=b"<html><body>hello</body></html>", **kw):
        self.srv.routes[path] = reply(200, body=body, **kw)


class Fields(Case):
    def test_the_policy_has_the_plans_pacing_limits_and_the_page_types_and_no_credential(self):
        fp = self.build(min_gap_s=7, jitter=1.5, fetch_timeout_s=33)
        p = fp.policy
        self.assertEqual((p.gap, p.jitter, p.max_redirects, p.follow_redirects), (7, 1.5, 5, True))
        self.assertEqual(p.types, ("text/html", "application/xhtml+xml", "text/plain", "text/markdown", "text/x-markdown"))     # the default plan takes text (text_max_kb 2048)
        self.assertEqual(self.build(text_max_kb=0).policy.types, ("text/html", "application/xhtml+xml"))
        self.assertEqual((p.allow_private, p.credential_headers, p.credential_host, p.headers), (False, None, None, None))
        self.assertEqual(p.suffixes, SUFFIXES)
        self.assertTrue(callable(p.check))
        self.assertEqual((fp.total_timeout, fp.max_bytes), (33, crawlfetch.PAGE_MAX_BYTES))
        self.assertEqual(fp.timeout, capture_url.TIMEOUT)                   # one network operation: the capture's own limit, never over the whole time of a hop
        self.assertEqual(self.build(fetch_timeout_s=4).timeout, 4)
        self.assertEqual(crawlfetch.PAGE_MAX_BYTES, capture_url.MAX_BYTES)

    def test_the_policy_gives_arxiv_the_gap_of_its_own_and_the_plans_jitter(self):
        p = self.build(min_gap_s=7, min_gap_arxiv_s=90, jitter=1.5).policy
        self.assertEqual((p.gap, p.jitter, p.site_gaps), (7, 1.5, {"arxiv.org": (90, 1.5)}))
        p = self.build(min_gap_s=7, min_gap_arxiv_s=0, jitter=0).policy
        self.assertEqual(p.site_gaps, {"arxiv.org": (0, 0)})

    def test_the_policy_gives_the_three_arxiv_hosts_arxivs_gap_by_name(self):
        # plan `2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval`, Increment D
        p = self.build(min_gap_s=7, min_gap_arxiv_s=90, jitter=1.5).policy
        self.assertEqual(p.host_gaps, webclient.arxiv_host_gaps(90, 1.5))

    def test_a_plan_made_without_the_key_of_arxiv_gets_the_plans_min_gap_s(self):
        plan = {k: v for k, v in dict(self.plan, min_gap_s=11, jitter=2).items() if k != "min_gap_arxiv_s"}
        p = crawlfetch.build(plan, self.matcher, SUFFIXES, self.index).policy
        self.assertEqual(p.site_gaps, {"arxiv.org": (11, 2)})

    def test_the_user_agent_is_the_plans_choice_a_common_browsers_or_the_honest_generic_one(self):
        self.assertEqual(self.build(user_agent="browser").policy.user_agent, crawlfetch.BROWSER_AGENT)
        self.assertEqual(self.build(user_agent="generic").policy.user_agent, webclient.GENERIC_USER_AGENT)
        self.assertTrue(crawlfetch.BROWSER_AGENT.startswith("Mozilla/5.0 ("))
        self.assertNotIn("knowledge-base", crawlfetch.BROWSER_AGENT)
        self.page()
        self.fetch("http://a.test/p", self.build(user_agent="browser"))
        self.assertEqual(self.srv.hits[-1][1]["user-agent"], crawlfetch.BROWSER_AGENT)

    def test_a_user_agent_that_is_neither_is_refused(self):
        for bad in ("Mozilla/5.0", "", None, 3):
            with self.subTest(bad), self.assertRaises(KbError):
                self.build(user_agent=bad)

    def test_a_plan_with_a_missing_or_wrong_value_is_refused_and_a_matcher_is_required(self):
        for key, bad in (("min_gap_s", -1), ("min_gap_s", "8"), ("jitter", None), ("fetch_timeout_s", 0), ("fetch_timeout_s", True), ("min_gap_s", float("nan")), ("min_gap_s", True), ("jitter", False), ("fetch_timeout_s", 2.5), ("min_gap_arxiv_s", -1), ("min_gap_arxiv_s", "8"), ("min_gap_arxiv_s", True), ("min_gap_arxiv_s", float("nan")), ("min_gap_arxiv_s", None)):
            with self.subTest((key, bad)), self.assertRaises(KbError):
                self.build(**{key: bad})
        with self.assertRaises(KbError):
            crawlfetch.build(self.plan, None, SUFFIXES, self.index)
        with self.assertRaises(KbError):
            crawlfetch.build({k: v for k, v in self.plan.items() if k != "fetch_timeout_s"}, self.matcher, SUFFIXES, self.index)

    def test_a_missing_public_suffix_list_is_said_loudly_and_the_policy_still_works_with_the_fallback(self):
        said, lines = [], []
        log = type("L", (), {"write": lambda self, *a, **k: lines.append((a, k)), "safe": staticmethod(lambda t, f=None: t)})()
        for none in (None, frozenset(), ()):
            said.clear()
            lines.clear()
            fp = crawlfetch.build(self.plan, self.matcher, none, self.index, log=log, warn=said.append, now=NOW)
            self.assertIsNone(fp.policy.suffixes)
            self.assertTrue(said and "Public Suffix List" in said[0])
            self.assertEqual(lines[0][0][:2], ("list_update", "failed"))
        said.clear()
        lines.clear()
        crawlfetch.build(self.plan, self.matcher, SUFFIXES, self.index, log=log, warn=said.append, now=NOW)
        self.assertEqual((said, lines), ([], []))


class Pacing(Case):
    def test_the_gap_and_the_jitter_are_kept_between_two_requests_to_one_site(self):
        slept, clock = [], [100.0]
        pacer = webclient.Pacer(clock=lambda: clock[0], sleep=lambda s: (slept.append(s), clock.__setitem__(0, clock[0] + s)), rng=mock.Mock(uniform=lambda a, b: b))
        fp = crawlfetch.build(dict(self.plan, min_gap_s=8, jitter=2), self.matcher, SUFFIXES, self.index, pacer=pacer)
        self.page()
        self.fetch("http://a.test/p", fp)
        self.fetch("http://www.a.test/p", fp)                       # the same registrable domain
        self.assertEqual(len(slept), 1)
        self.assertGreaterEqual(slept[0], 8)
        self.assertLessEqual(slept[0], 10 + 1e-6)

    def paced(self, **plan):
        slept, clock = [], [100.0]
        pacer = webclient.Pacer(clock=lambda: clock[0], sleep=lambda s: (slept.append(s), clock.__setitem__(0, clock[0] + s)), rng=mock.Mock(uniform=lambda a, b: b))
        for name in ("arxiv.org", "export.arxiv.org", "www.arxiv.org"):
            self.dns.setdefault(name, [ALL_PUBLIC])
        self.page()
        return slept, crawlfetch.build(dict(self.plan, **plan), self.matcher, SUFFIXES, self.index, pacer=pacer)

    def test_the_api_request_and_the_pdf_request_of_one_paper_wait_the_gap_of_arxiv_between_them(self):
        slept, fp = self.paced(min_gap_s=8, min_gap_arxiv_s=60, jitter=2)
        self.fetch("http://export.arxiv.org/p", fp)                 # the API host
        self.fetch("http://arxiv.org/p", fp)                        # the PDF host: one site with the first
        self.assertEqual(len(slept), 1)
        self.assertGreaterEqual(slept[0], 60)
        self.assertLessEqual(slept[0], 62 + 1e-6)

    def test_a_request_to_another_site_waits_the_plans_min_gap_s_and_not_the_gap_of_arxiv(self):
        for name in ("one.example", "two.example"):
            self.dns[name] = ["93.184.216.35" if name == "one.example" else "93.184.216.36"]
        slept, fp = self.paced(min_gap_s=8, min_gap_arxiv_s=60, jitter=2)
        self.fetch("http://one.example/p", fp)
        self.fetch("http://two.example/p", fp)                      # another site and another address: no wait at all
        self.assertEqual(slept, [])
        self.fetch("http://one.example/p", fp)                      # the same site again: the plan's gap
        self.assertEqual(len(slept), 1)
        self.assertGreaterEqual(slept[0], 8)
        self.assertLessEqual(slept[0], 10 + 1e-6)

    def test_a_site_that_shares_an_address_with_arxiv_waits_for_the_address_key_the_long_gap_set(self):
        slept, fp = self.paced(min_gap_s=8, min_gap_arxiv_s=60, jitter=2)    # ok.example and arxiv.org are both ALL_PUBLIC in this fake resolver
        self.fetch("http://arxiv.org/p", fp)
        self.fetch("http://ok.example/p", fp)
        self.assertEqual(len(slept), 1)
        self.assertGreaterEqual(slept[0], 60)                       # the pacer records the long gap on the shared address; accepted, not changed

    def test_one_request_at_a_time_goes_to_a_registrable_domain_and_to_an_address(self):
        def slow(conn, path, headers):
            threading.Event().wait(0.15)
            return reply(200, body=b"<html>x</html>")

        self.srv.routes["/s"] = slow
        fp = self.build()
        for names in (("a.test", "www.a.test"), ("a.test", "alias.test")):         # one domain; two names for one address
            self.srv.max_inflight = 0
            threads = [threading.Thread(target=self.fetch, args=(f"http://{h}/s", fp)) for h in names]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(self.srv.max_inflight, 1, names)


class MatcherAtEveryHop(Case):
    def refused(self, address, fp=None):
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch(address, fp)
        return str(caught.exception)

    def test_the_owners_blacklist_blocks_a_host_and_its_subdomains_and_not_a_similar_name(self):
        for h in ("evil.example", "www.evil.example"):
            self.assertIn("owner", self.refused(f"http://{h}/p"))
        self.assertEqual(self.dials, [])
        self.page()
        self.assertEqual(self.fetch("http://notevil.example/p")[0], 200)

    def test_a_public_host_list_blocks_that_exact_host_only(self):
        self.assertIn("list:", self.refused("http://listed.example/p"))
        self.page()
        self.assertEqual(self.fetch("http://other.listed.example/p")[0], 200)

    def test_a_url_list_blocks_that_url_and_not_others_on_its_host_unless_the_host_is_a_bare_ip(self):
        self.assertIn("list:", self.refused("http://urlhost.example/bad/page"))
        self.page("/other")
        self.assertEqual(self.fetch("http://urlhost.example/other")[0], 200)
        self.assertIn("list:", self.refused("http://10.9.9.9/anything"))

    def test_a_pinned_source_host_is_never_blocked_by_a_public_list_but_is_by_the_owners_blacklist(self):
        self.page()
        self.assertEqual(self.fetch("http://pinned.example/p")[0], 200)
        with open(self.black, "a", encoding="utf-8") as f:
            f.write("pinned.example\n")
        self.matcher.reload()
        self.assertIn("owner", self.refused("http://pinned.example/p"))

    def test_a_canonical_form_of_a_blocked_host_is_the_same_key(self):
        for form in ("http://EVIL.example./p", "http://Evil.Example/p#frag", "http://www.EVIL.example./p", "http://xn--bcher-kva.example/p", "http://bücher.example/p"):
            with self.subTest(form):
                self.assertIn("owner", self.refused(form))
        self.assertEqual(self.dials, [])

    def test_a_redirect_to_a_blocked_host_is_refused_at_that_hop_and_nothing_is_dialled_for_it(self):
        for target in ("http://evil.example/x", "http://listed.example/x", "http://urlhost.example/bad/page"):
            with self.subTest(target):
                self.srv.routes["/go"] = redirect(target)
                before = len(self.dials)
                self.assertRaises(webclient.Refused, self.fetch, "http://a.test/go")
                self.assertEqual(len(self.dials), before + 1)                        # the first hop only

    def test_every_rule_is_applied_at_a_redirect_hop_with_its_reason_and_a_similar_name_goes_through(self):
        blocked = (("http://EVIL.example./x", "owner"), ("http://sub.evil.example/x", "owner"), ("http://xn--bcher-kva.example/x", "owner"), ("http://listed.example/x", "list:"),
                   ("http://urlhost.example/bad/page", "list:"), ("http://93.184.216.99/anything", "list:"))
        self.matcher.set_urls("urlhaus_recent", ["http://urlhost.example/bad/page", "http://93.184.216.99/x"])
        for target, why in blocked:
            with self.subTest(target):
                self.srv.routes["/go"] = redirect(target)
                before = len(self.dials)
                with self.assertRaises(webclient.Refused) as caught:
                    self.fetch("http://a.test/go")
                self.assertIn(why, str(caught.exception))
                self.assertEqual(len(self.dials), before + 1)
        self.page("/x")
        for target in ("http://notevil.example/x", "http://other.listed.example/x", "http://urlhost.example/x", "http://pinned.example/x"):
            with self.subTest(target):
                self.srv.routes["/go"] = redirect(target)
                self.assertEqual(self.fetch("http://a.test/go")[0], 200)
        with open(self.black, "a", encoding="utf-8") as f:
            f.write("pinned.example\n")
        self.matcher.reload()
        self.srv.routes["/go"] = redirect("http://pinned.example/x")
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/go")
        self.assertIn("owner", str(caught.exception))

    def test_an_address_found_by_discovery_gets_the_same_verdict_from_the_same_matcher(self):
        fp = self.build()
        for address in ("http://EVIL.example./p", "http://www.evil.example/x", "http://listed.example/x", "http://urlhost.example/bad/page", "http://10.9.9.9/z"):
            self.assertTrue(self.matcher.blocked(address), address)
            self.assertIsNotNone(fp.policy.check(address), address)
        for address in ("http://notevil.example/x", "http://other.listed.example/x", "http://urlhost.example/other", "http://pinned.example/x"):
            self.assertFalse(self.matcher.blocked(address), address)
            self.assertIsNone(fp.policy.check(address), address)


class Connection(Case):
    def test_a_host_that_resolves_to_a_private_loopback_link_local_or_metadata_address_is_refused_at_the_first_hop(self):
        for name in PRIVATE:
            with self.subTest(name):
                self.assertRaises(webclient.Refused, self.fetch, f"http://{name}/p")
        self.assertEqual(self.dials, [])

    def test_a_redirect_to_a_private_address_is_refused_at_that_hop(self):
        for name in PRIVATE:
            with self.subTest(name):
                self.srv.routes["/go"] = redirect(f"http://{name}/p")
                before = len(self.dials)
                self.assertRaises(webclient.Refused, self.fetch, "http://a.test/go")
                self.assertEqual(len(self.dials), before + 1)

    def test_an_answer_that_changes_between_the_check_and_the_connect_is_harmless_because_the_checked_address_is_dialled(self):
        self.page()
        real = webclient.resolve_checked
        calls = []

        def flipping(host, port, allow_private):
            found = real(host, port, allow_private)
            calls.append(host)
            self.dns["flip.test"] = ["10.0.0.5"]                    # every later lookup says private
            return found

        with mock.patch.object(webclient, "resolve_checked", flipping):
            self.assertEqual(self.fetch("http://flip.test/p")[0], 200)
        self.assertEqual(self.dials, [(ALL_PUBLIC, 80)])

    def test_a_connected_peer_that_is_not_the_checked_address_is_refused(self):
        def dial(address, timeout):
            sock = PeerSock(socket.create_connection(("127.0.0.1", self.srv.port), timeout), "10.0.0.5")
            self.socks.append(sock)
            return sock

        self.page()
        with mock.patch.object(webclient, "_dial", dial), self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/p")
        self.assertIn("did not reach the address that was checked", str(caught.exception))

    def test_only_ports_80_and_443_are_fetched_and_a_candidate_with_another_is_refused_before_a_dial(self):
        for address in ("http://a.test:8080/p", "http://a.test:22/p", "https://a.test:8443/p", "ftp://a.test/p", "file:///etc/passwd", "http://user:pw@a.test/p"):
            with self.subTest(address):
                self.assertRaises(webclient.Refused, self.fetch, address)
        self.assertEqual(self.dials, [])

    def test_at_most_five_redirects_are_followed(self):
        for i in range(5):
            self.srv.routes[f"/r{i}"] = redirect(f"http://a.test/r{i + 1}")
        self.page("/r5")
        self.assertEqual(self.fetch("http://a.test/r0")[0], 200)                     # five hops, then the page
        for i in range(6):
            self.srv.routes[f"/q{i}"] = redirect(f"http://a.test/q{i + 1}")
        self.page("/q6")
        self.assertRaises(webclient.Refused, self.fetch, "http://a.test/q0")          # six hops


class Shared(Case):
    """The same client, with the same guarantees, is the one that capture, discovery and the list refresh use."""

    def test_the_capture_of_a_candidate_through_the_policy_refuses_a_private_address_and_makes_no_book(self):
        class Holder(StoreCase):
            def runTest(self):
                pass

        holder = Holder()
        holder.setUp()
        self.addCleanup(lambda: self.assertTrue(holder.doCleanups()))   # the helper case's own cleanups (its folder, the environment it set); one that fails is seen
        ident = identity.Identity(holder.index)
        fp = self.build()
        with self.assertRaises(webclient.Refused):
            capture_url.capture(holder.store, ident, "http://internal.test/p", policy=fp.policy, types=fp.policy.types, auto_filed=True)
        self.assertEqual(holder.store.list_books(), [])
        self.assertEqual(self.dials, [])
        self.page(body=PAGE)
        result = capture_url.capture(holder.store, ident, "http://a.test/p", policy=fp.policy, types=fp.policy.types, auto_filed=True, max_bytes=fp.max_bytes)
        self.assertEqual(result["status"], "filed")
        self.assertEqual(self.srv.hits[-1][1]["user-agent"], fp.policy.user_agent)

    def test_the_policy_of_a_fetch_is_the_one_client_with_no_private_address_allowed(self):
        fp = self.build()
        self.assertIs(fp.policy.allow_private, False)
        for address in ("http://10.0.0.5/p", "http://127.0.0.1/p", "http://169.254.169.254/p", "http://[::1]/p", "http://[fe80::1]/p"):
            with self.subTest(address), self.assertRaises(webclient.Refused):
                self.fetch(address, fp)
        self.assertEqual(self.dials, [])


class TypeGate(Case):
    def test_a_page_and_an_xhtml_page_are_taken(self):
        self.page()
        self.page("/x", ctype="application/xhtml+xml; charset=utf-8")
        self.assertEqual(self.fetch("http://a.test/p")[0], 200)
        self.assertEqual(self.fetch("http://a.test/x")[0], 200)

    def test_a_response_with_no_content_type_or_another_type_or_a_body_that_disagrees_with_its_type_is_refused(self):
        self.page("/none", ctype=None)
        self.page("/json", ctype="application/json", body=b"{}")
        self.page("/lie", body=b"%PDF-1.7\n1 0 obj")
        self.page("/zip", body=b"PK\x03\x04binary")
        self.page("/nul", body=b"<html>\x00\x00</html>")
        for path in ("/none", "/json", "/lie", "/zip", "/nul"):
            with self.subTest(path):
                self.assertRaises(webclient.Refused, self.fetch, f"http://a.test{path}")

    def test_a_pdf_is_refused_with_the_reason_pdf_not_safe_to_convert(self):
        self.srv.routes["/doc"] = reply(200, body=b"%PDF-1.7\nbody", ctype="application/pdf")
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/doc")
        got = crawlfetch.classify(caught.exception)
        self.assertEqual((got.kind, got.reason), ("rejected", "pdf not safe to convert"))

    def test_a_page_whose_bytes_disagree_with_its_type_is_rejected_as_not_a_web_page(self):
        for path, body in (("/lie", b"%PDF-1.7\nbody"), ("/zip", b"PK\x03\x04binary"), ("/nul", b"<html>\x00</html>")):
            with self.subTest(path):
                self.srv.routes[path] = reply(200, body=body, ctype="text/html")
                with self.assertRaises(webclient.Refused) as caught:
                    self.fetch(f"http://a.test{path}")
                got = crawlfetch.classify(caught.exception)
                self.assertEqual((got.kind, got.reason, got.retry), ("rejected", "not a web page", False))
        self.srv.routes["/none"] = reply(200, body=b"<html></html>", ctype=None)
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/none")
        self.assertEqual(crawlfetch.classify(caught.exception).kind, "rejected")

    def test_a_page_over_the_size_limit_is_rejected_and_not_retried(self):
        self.page("/big", body=b"<html>" + b"x" * 5000 + b"</html>")
        fp = self.build()
        fp.max_bytes = 1000
        with self.assertRaises(FetchError) as caught:
            self.fetch("http://a.test/big", fp)
        got = crawlfetch.classify(caught.exception)
        self.assertEqual((got.kind, got.reason), ("rejected", "over the size limit"))
        self.assertFalse(got.retry)

    def test_a_page_that_takes_too_long_is_a_failure_that_may_be_tried_again(self):
        self.srv.routes["/slow"] = lambda conn, path, headers: threading.Event().wait(3)
        fp = self.build(fetch_timeout_s=1)
        fp.timeout = 0.3
        with self.assertRaises(FetchError) as caught:
            self.fetch("http://a.test/slow", fp)
        got = crawlfetch.classify(caught.exception)
        self.assertEqual((got.kind, got.reason, got.retry), ("failed", "timed out", True))


class Classify(Case):
    def classify_status(self, status):
        self.srv.routes["/s"] = reply(status, body=b"no")
        with self.assertRaises(FetchError) as caught:
            capture_url.policy_fetch(self.build().policy, "http://a.test/s", 100_000, 3, 5)
        return crawlfetch.classify(caught.exception)

    def test_a_refusal_by_a_site_is_a_refusal_for_the_caller_and_not_a_failure(self):
        for status in (401, 403, 429, 451):
            with self.subTest(status):
                got = self.classify_status(status)
                self.assertEqual((got.kind, got.reason, got.retry), ("refused", f"the site refused (HTTP {status})", False))

    def test_other_statuses_are_failures_and_say_the_status(self):
        for status in (404, 410, 500, 502, 503):
            with self.subTest(status):
                got = self.classify_status(status)
                self.assertEqual((got.kind, got.reason, got.retry), ("failed", f"HTTP {status}", True))

    def test_a_block_by_the_policy_is_blocked_and_says_who_blocked_it(self):
        for address, reason in (("http://evil.example/p", "owner"), ("http://listed.example/p", "list")):
            with self.subTest(address), self.assertRaises(webclient.Refused) as caught:
                self.fetch(address)
            got = crawlfetch.classify(caught.exception)
            self.assertEqual(got.kind, "blocked")
            self.assertIn(reason, got.reason)
            self.assertFalse(got.retry)

    def test_a_private_address_and_an_unusable_address_are_blocked_with_a_fixed_reason(self):
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://internal.test/p")
        self.assertEqual(crawlfetch.classify(caught.exception).kind, "blocked")
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test:8080/p")
        self.assertEqual(crawlfetch.classify(caught.exception).kind, "blocked")

    def test_the_reason_is_a_fixed_text_that_never_holds_what_the_server_said(self):
        self.srv.routes["/s"] = reply(403, [("X-Note", "SECRETWORD-from-the-server")], b"SECRETWORD page")
        with self.assertRaises(FetchError) as caught:
            capture_url.policy_fetch(self.build().policy, "http://a.test/s", 100_000, 3, 5)
        got = crawlfetch.classify(caught.exception)
        self.assertNotIn("SECRETWORD", got.reason)
        self.assertNotIn("a.test", got.reason)
        self.srv.routes["/c"] = reply(200, body=b"<html></html>", ctype="SECRETWORD/odd")
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/c")
        self.assertNotIn("SECRETWORD", crawlfetch.classify(caught.exception).reason)

    def test_an_error_that_is_not_a_fetch_error_is_not_classified_away(self):
        for error in (ValueError("x"), KeyError("k"), KbError("k")):
            with self.subTest(error), self.assertRaises(type(error)):
                crawlfetch.classify(error)

    def test_a_block_that_the_hook_calls_unusable_and_a_type_that_is_not_a_pdf_have_their_own_reasons(self):
        got = crawlfetch.classify(webclient.Refused("refused: unusable"))
        self.assertEqual((got.kind, got.reason, got.retry), ("blocked", "the address is not usable", False))
        self.srv.routes["/j"] = reply(200, body=b"{}", ctype="application/json")
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/j")
        self.assertEqual(crawlfetch.classify(caught.exception).reason, "not a web page")

    def test_a_status_text_that_is_not_three_digits_is_a_failure_and_not_a_status(self):
        for text in ("HTTP 12345", "HTTP 40", "HTTP 4x3", "HTTP "):
            got = crawlfetch.classify(FetchError(text))
            self.assertEqual((got.kind, got.reason), ("failed", "the fetch failed"), text)

    def test_a_server_cannot_choose_its_class_by_what_it_puts_into_a_message(self):
        for text, reason in (("the server sent the page encoded (x larger than y) although none was asked for", crawlfetch.BAD_RESPONSE),
                             ("the server sent the page encoded (timed out) although none was asked for", crawlfetch.BAD_RESPONSE),
                             ("network error while reading: HTTP 429", crawlfetch.BROKEN), ("cannot connect to larger than.example: timed out", crawlfetch.CONNECT)):
            got = crawlfetch.classify(FetchError(text))
            self.assertEqual((got.kind, got.reason, got.retry), ("failed", reason, True), text)
        for ctype in ("text/x-pdf", "application/x-pdf", "pdf/application", "application/pdf-not"):
            with self.subTest(ctype):
                got = crawlfetch.classify(webclient.Refused(f"not an expected type: its content type is {ctype}"))
                self.assertEqual((got.kind, got.reason), ("rejected", "not a web page"))

    def test_a_redirect_loop_a_redirect_without_a_location_and_a_failed_address_check_are_failures_that_can_be_tried_again(self):
        self.srv.routes["/loop"] = redirect("http://a.test/loop")
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/loop")
        got = crawlfetch.classify(caught.exception)
        self.assertEqual((got.kind, got.reason, got.retry), ("failed", "a redirect was refused", True))
        self.srv.routes["/nowhere"] = reply(302, body=b"", ctype="text/html")
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/nowhere")
        self.assertEqual(crawlfetch.classify(caught.exception).kind, "failed")

        def broken(address):
            raise RuntimeError("the matcher broke")

        fp = self.build()
        fp.policy.check = broken
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/p", fp)
        got = crawlfetch.classify(caught.exception)
        self.assertEqual((got.kind, got.reason, got.retry), ("failed", "the address check failed", True))

    def test_a_redirect_to_an_address_the_client_will_not_take_is_blocked(self):
        for target in ("javascript:alert(1)", "ftp://a.test/x", "http://user:pw@a.test/x"):
            with self.subTest(target):
                self.srv.routes["/go"] = redirect(target)
                with self.assertRaises(webclient.Refused) as caught:
                    self.fetch("http://a.test/go")
                self.assertIn(crawlfetch.classify(caught.exception).kind, ("blocked", "failed"))

    def test_the_wording_of_the_clients_messages_that_decide_the_class_is_pinned(self):
        for text, kind in (("HTTP 429", "refused"), ("HTTP 500", "failed"), ("timed out", "failed"), ("the response is larger than 5 bytes", "rejected"),
                           ("the response is larger than 5 bytes (it says 9)", "rejected")):
            self.assertEqual(crawlfetch.classify(FetchError(text)).kind, kind, text)


class ClassifyCauses(Case):
    """The causes of a fetch that failed have their own fixed reasons, from the closed set `crawlfetch.REASONS`, and the kind and the retry of each message are what
    they were (plan 2026-12-11-name-why-a-fetch-failed-in-the-crawl-topic-books-list, increment A). A text that a host or a server put into a message never reaches a reason."""

    FAILED = "failed"
    TABLE = (
        # the new causes: the reason is told from the fixed start of the message
        ("cannot resolve nowhere.example", crawlfetch.RESOLVE),
        ("cannot resolve nowhere.example: Name or service not known", crawlfetch.RESOLVE),
        ("cannot resolve https://x.example/?token=s3cret: nope", crawlfetch.RESOLVE),
        ("cannot connect to a.example: Connection refused", crawlfetch.CONNECT),
        ("cannot connect to a.example: no address answered", crawlfetch.CONNECT),
        ("cannot connect: [Errno 61] Connection refused", crawlfetch.CONNECT),
        ("cannot connect to larger than.example: timed out", crawlfetch.CONNECT),
        ("the server's certificate was not accepted", crawlfetch.CERTIFICATE),
        ("network error: ConnectionResetError", crawlfetch.BROKEN),
        ("network error: <urlopen error x>", crawlfetch.BROKEN),
        ("network error while reading: IncompleteRead", crawlfetch.BROKEN),
        ("network error while reading: HTTP 429", crawlfetch.BROKEN),
        ("the page ended early: 10 of 20 bytes arrived", crawlfetch.BROKEN),
        ("the response ended early: 10 of 20 bytes arrived", crawlfetch.BROKEN),
        ("the server sent conflicting Content-Length headers", crawlfetch.BAD_RESPONSE),
        ("the server sent a Content-Length that is not a number", crawlfetch.BAD_RESPONSE),
        ("the server sent the page encoded (gzip) although none was asked for", crawlfetch.BAD_RESPONSE),
        ("the server sent the page encoded (x larger than y) although none was asked for", crawlfetch.BAD_RESPONSE),
        ("a redirect to a ftp address was refused", "a redirect was refused"),
        ("a redirect to a relative address was refused", "a redirect was refused"),
        ("a redirect carrying a user name or password was refused", "a redirect was refused"),
        ("a redirect to a host written with percent escapes was refused", "a redirect was refused"),
        # what they were, and still are
        ("timed out", "timed out"),
        ("timed out reading the page", "timed out"),
        ("timed out reading the response", "timed out"),
        ("HTTP 404", "HTTP 404"),
        ("HTTP 12345", "the fetch failed"),
        ("too many redirects, or a redirect loop", "the fetch failed"),                       # a plain FetchError of the legacy path; the client's `Refused` is told apart
        ("a redirect with no usable Location was refused", "a redirect was refused"),
        ("the address check failed, so the request was not made", "the fetch failed"),            # as a plain FetchError; as a `Refused` it has its own reason
        ("the final address is not usable: x", "the fetch failed"),
        ("paper not found at arXiv", "the fetch failed"),
        ("arXiv reports an error: <b>token=s3cret</b>", "the fetch failed"),
        ("not a PDF: its content type is text/html", "the fetch failed"),
        ("", "the fetch failed"),
    )

    def test_each_message_gives_its_reason_with_the_kind_failed_and_a_retry(self):
        for text, reason in self.TABLE:
            with self.subTest(text):
                got = crawlfetch.classify(FetchError(text))
                self.assertEqual((got.kind, got.reason), ("failed", reason), text)
                self.assertTrue(got.retry, text)

    def test_the_variable_part_of_a_message_never_reaches_a_reason(self):
        for text, _ in self.TABLE:
            got = crawlfetch.classify(FetchError(text))
            for secret in ("s3cret", "nowhere.example", "a.example", "x.example", "gzip", "Errno", "Connection refused"):
                self.assertNotIn(secret, got.reason, text)

    def test_every_reason_that_classify_gives_is_in_the_closed_set_or_a_status_pattern(self):
        refusals = [webclient.Refused(t) for t in ("refused: owner", "refused: list:x", "refused: unusable", "refused: the site is stopped for the day", "refused: the site is at its limit for the day",
                                                    "refused: the stop file", "refused: other", "a hop off the shapes", "the address check failed, so the request was not made",
                                                    "the response says it is a PDF but does not start like one", "not an expected type: its content type is application/pdf",
                                                    "not an expected type: its content type is image/png", "10.0.0.1 is a private or local address (10.0.0.1)")]
        errors = [FetchError(t) for t, _ in self.TABLE] + refusals + [FetchError(t) for t in ("HTTP 403", "HTTP 429", "HTTP 451", "HTTP 401", "HTTP 500", "the page is larger than 5 bytes",
                                                                                              "the text is larger than 5 bytes", "the response is larger than 5 bytes",
                                                                                              crawlfetch.capture_url.NOT_TEXT, crawlfetch.capture_url.TEXT_AS_PAGE,
                                                                                              "the response looks like binary or compressed data, not a web page",
                                                                                              "the response says it is a PDF but does not begin with %PDF-")]
        errors += [webclient.Refused("refused: the site is stopped for the day"), webclient.Refused("refused: pinned"), webclient.Refused(crawlfetch.capture_repo.NOT_PINNED),
                   webclient.Refused(crawlfetch.capture_repo.NOT_ARCHIVE)]
        seen = set()
        for error in errors:
            reason = crawlfetch.classify(error).reason
            seen.add(reason)
            self.assertTrue(reason in crawlfetch.REASONS or crawlfetch.HTTP_REASON.fullmatch(reason) or crawlfetch.REFUSED_REASON.fullmatch(reason), (str(error), reason))
        for reason in (crawlfetch.RESOLVE, crawlfetch.CONNECT, crawlfetch.CERTIFICATE, crawlfetch.BROKEN, crawlfetch.BAD_RESPONSE):
            self.assertIn(reason, seen)

    def test_the_closed_set_holds_only_fixed_texts_with_no_address_and_no_number_with_a_fraction(self):
        self.assertGreater(len(crawlfetch.REASONS), 20)
        for reason in crawlfetch.REASONS:
            self.assertIsInstance(reason, str)
            self.assertTrue(0 < len(reason) <= 200, reason)
            for bad in ("://", "@", "\n", "\x00"):
                self.assertNotIn(bad, reason)
        self.assertIn("the fetch failed", crawlfetch.REASONS)
        self.assertIn("timed out", crawlfetch.REASONS)
        self.assertFalse(crawlfetch.HTTP_REASON.fullmatch("HTTP 12345"))
        self.assertTrue(crawlfetch.HTTP_REASON.fullmatch("HTTP 404"))
        self.assertTrue(crawlfetch.REFUSED_REASON.fullmatch("the site refused (HTTP 429)"))


class StopFile(Case):
    def test_the_stop_file_is_looked_at_before_each_request_and_each_hop(self):
        self.page()
        fp = self.build()
        self.assertIsNone(fp.policy.check("http://a.test/p"))
        stop = os.path.join(self.index, "crawl.stop")
        open(stop, "w").close()
        self.assertIn("stop file", str(fp.policy.check("http://a.test/p")))
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/p", fp)
        self.assertIn("stop file", str(caught.exception))
        self.assertEqual(self.dials, [])
        os.remove(stop)

        def drops_the_stop_file(conn, path, headers):
            open(stop, "w").close()
            return redirect("http://b.test/p")

        self.srv.routes["/go"] = drops_the_stop_file
        self.page("/p")
        before = len(self.dials)
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/go", fp)
        self.assertIn("stop file", str(caught.exception))
        self.assertEqual(len(self.dials), before + 1)                              # the second hop was not dialled


class SharedLists(test_crawllists.Case):
    """The `lists` step makes its requests through the shared client under its own policy, which allows no private address."""

    def test_the_policy_the_list_refresh_builds_refuses_a_private_address_and_nothing_is_dialled(self):
        seen = []

        def spy(url, *, policy, **kw):
            seen.append(policy)
            return webclient.get(url, policy=policy, **kw)

        with mock.patch.object(webclient, "_dial", side_effect=AssertionError("dialled")):
            for address in ("https://10.0.0.5/l", "https://127.0.0.1/l", "https://169.254.169.254/l"):
                with self.subTest(address), self.assertRaises(crawlrun.StepRefused):
                    self.step(self.ctx(dict(self.plan, phishing_domains_url=address)), fetch=spy)
        self.assertTrue(seen)
        self.assertEqual({p.allow_private for p in seen}, {False})


class SharedRefill(test_crawlrefill.Case):
    """Discovery makes its requests through the shared client under its own policy, which allows no private address."""

    def test_the_policy_discovery_builds_refuses_a_private_address_and_nothing_is_dialled(self):
        seen, answers = [], []

        def spy(url, *, policy, headers=None, **kw):
            seen.append(policy)
            return webclient.get(url, policy=policy, headers=headers, **kw)

        class Asking(Source):
            def search(inner, query, get, limit, *more):
                for address in ("http://10.0.0.5/x", "http://127.0.0.1/x", "http://169.254.169.254/x"):
                    try:
                        get(address)
                        answers.append("answered")
                    except KbError as e:
                        answers.append(str(e))
                return {"candidates": [], "rejected": []}

        self.sources["openalex"] = Asking("openalex")
        with mock.patch.object(webclient, "_dial", side_effect=AssertionError("dialled")):
            crawlrefill.make_step(fetch=spy, sources=self.sources, call=self.call)(self.ctx())
        self.assertTrue(answers)
        self.assertEqual(set(answers), {"the request was refused or failed"})
        self.assertEqual({p.allow_private for p in seen}, {False})


class StopClass(Case):
    def test_a_refusal_because_of_the_stop_file_is_stopped_and_is_tried_again_later(self):
        open(os.path.join(self.index, "crawl.stop"), "w").close()
        with self.assertRaises(webclient.Refused) as caught:
            self.fetch("http://a.test/p")
        got = crawlfetch.classify(caught.exception)
        self.assertEqual((got.kind, got.reason, got.retry), ("stopped", "the stop file is present", True))


class Wiring(Case):
    def test_the_module_makes_no_request_of_its_own_and_reads_no_environment_variable(self):
        with open(os.path.join(ENGINE_DIR, "kb", "crawlfetch.py"), encoding="utf-8") as f:
            source = f.read()
        for word in ("socket", "urllib.request", "http.client", "subprocess", "os.environ", "getenv", "open("):
            self.assertNotIn(word, source, word)


# ---- Increment G: the `fetch` step

DIGEST = "c" * 32
APPROVED = {DIGEST}


class Boom(BaseException):
    """A death of the process, injected where a test says."""


def roomy(path):
    return types.SimpleNamespace(f_bavail=10**9, f_frsize=4096)


class StepCase(Case):
    """A temporary library and queue, the fake network of `Case`, and a context like the runner's."""

    def setUp(self):
        super().setUp()
        self.cfgdir, self.bulk, self.libindex = (os.path.join(self.dir, n) for n in ("cfg", "bulk", "libindex"))
        saved = os.environ.get("KB_CONFIG_DIR")
        os.environ["KB_CONFIG_DIR"] = self.cfgdir
        self.addCleanup(lambda: os.environ.pop("KB_CONFIG_DIR", None) if saved is None else os.environ.__setitem__("KB_CONFIG_DIR", saved))
        library.setup(self.bulk, self.libindex, allow_main_disk=True)
        self.addCleanup(make_writable, self.dir)
        self.index = self.libindex
        os.makedirs(os.path.join(self.index, "crawl"), mode=0o700, exist_ok=True)
        self.store = store.Store.open()
        self.ident = identity.Identity(self.index)
        self.conn = crawlqueue.connect(self.index)
        self.addCleanup(self.conn.close)
        self.now = NOW
        self.log = crawllog.Log(self.index, "run-1", clock=lambda: self.now)
        self.plan.update(batch=50, retries=3, per_domain_per_day=100, fetches_per_day=500, filed_total=500, consecutive_failures=1000, window=1000, domain_refusals=3, timezone="UTC")
        self.rows_added = 0
        self.tripped = []

    # -- the fixture
    def add(self, path="/p", host="a.test", source="openalex", **kw):
        self.rows_added += 1
        address = f"http://{host}{path}"
        site = host.split(".", 1)[1] if host.count(".") > 1 else host
        self.dns.setdefault(host, [ALL_PUBLIC])
        added = f"2026-11-16T10:{self.rows_added // 60:02d}:{self.rows_added % 60:02d}Z"
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, found_from, topic, domain, weight, status, added, updated, title) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (address, address, source, kw.get("found_from", "openalex:W1"), kw.get("topic", "verification"), kw.get("domain", site), 1, "queued", added, added,
                           kw.get("title")))
        return self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (address,)).fetchone()[0]

    def doc(self, path, text=None):
        self.srv.routes[path] = reply(200, body=f"<html><head><title>{path}</title></head><body>{text or path} words on a page</body></html>".encode())

    def ctx(self):
        ctx = types.SimpleNamespace(cfg={"bulk_root": self.bulk, "index_root": self.index}, index_root=self.index, plan=self.plan, conn=self.conn, log=self.log, clock=lambda: self.now, secrets=(), run="run-1", matcher=self.matcher,
                                    suffixes=SUFFIXES, plan_digest=DIGEST, tripped=False, steps={})

        def trip(kind, reason):
            ctx.tripped = True
            self.tripped.append((kind, reason))
            return crawlguard.trip(self.index, kind, reason, "run-1", now=self.now, log=self.log)

        ctx.trip = trip
        return ctx

    def run_step(self, ctx=None, **kw):
        ctx = ctx or self.ctx()
        kw.setdefault("statvfs", roomy)
        crawlfetch.make_step(**kw)(ctx)
        return ctx

    def row(self, ident):
        cur = self.conn.execute("SELECT * FROM candidates WHERE id = ?", (ident,))
        return dict(zip([d[0] for d in cur.description], cur.fetchone()))

    def counters(self):
        return dict(((day, key), n) for day, key, n in self.conn.execute("SELECT day, key, n FROM counters"))

    def lines(self):
        folder = os.path.join(self.index, "crawl", "log")
        out = []
        if os.path.isdir(folder):
            for name in sorted(os.listdir(folder)):
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    out += [json.loads(line) for line in f.read().splitlines()]
        return out

    def active_books(self):
        return [b for b in self.store.list_books() if self.store.read_book(b)["state"] == "active"]

    def names(self, book):
        return [e["event"] for e in self.store.read_events(book)]

    def later(self, **delta):
        self.now = self.now + datetime.timedelta(**delta)


class OneCandidate(StepCase):
    def test_a_filed_page_is_a_book_with_auto_filed_and_its_found_event_the_row_kept_and_the_log_lines(self):
        self.doc("/p")
        ident = self.add("/p", source="openalex")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["tries"]), ("kept", 1))
        book = row["book_id"]
        root = self.store.read_book(book)
        self.assertEqual((root["auto_filed"], root["state"], root["identity_keys"]["url"]), (True, "active", "http://a.test/p"))
        found = [e for e in self.store.read_events(book) if e["event"] == "crawl_found"]
        self.assertEqual(len(found), 1)
        self.assertEqual({k: found[0][k] for k in ("candidate", "source", "found_from", "topic", "run", "plan_digest")},
                         {"candidate": ident, "source": "openalex", "found_from": "openalex:W1", "topic": "verification", "run": "run-1", "plan_digest": DIGEST})
        self.assertIn("filed", self.names(book))
        self.assertEqual(crawlbooks.crawl_books(self.store, APPROVED), [book])
        self.assertEqual(self.counters()[("2026-11-16", "fetch")], 1)
        lines = [(x["step"], x["outcome"], x["candidate"], x["book"], x["host"]) for x in self.lines() if x["step"] in ("fetch", "capture") and x["candidate"] is not None]
        self.assertEqual(lines, [("capture", "ok", ident, book, "a.test"), ("fetch", "ok", ident, book, "a.test")])
        self.assertEqual(crawlbooks.filed_count(self.store), 1)

    def test_the_source_and_the_places_it_came_from_are_the_candidates_own_and_the_capture_gets_the_plans_timeouts_and_the_row_is_finished_by_this_run(self):
        self.doc("/w")
        ident = self.add("/w", source="wikipedia", found_from="wikipedia:Q1", topic="logic")
        seen, finished = [], []
        real, real_finish = capture_url.capture, crawlstate.finish

        def spy(*a, **k):
            seen.append((k["timeout"], k["total_timeout"]))
            return real(*a, **k)

        def spy_finish(*a, **k):
            finished.append(k.get("run"))
            return real_finish(*a, **k)

        with mock.patch.object(capture_url, "capture", spy), mock.patch.object(crawlstate, "finish", spy_finish):
            self.run_step()
        found = [e for e in self.store.read_events(self.row(ident)["book_id"]) if e["event"] == "crawl_found"][0]
        self.assertEqual((found["source"], found["found_from"], found["topic"]), ("wikipedia", "wikipedia:Q1", "logic"))
        self.assertEqual(seen, [(capture_url.TIMEOUT, 20)])
        self.assertEqual(finished, ["run-1"])

    def test_the_order_of_one_candidate_is_the_disk_floor_the_stop_file_the_reserve_and_then_the_capture_then_the_found_event_then_the_row(self):
        self.doc("/p")
        ident = self.add("/p")
        order = []
        real_capture, real_found, real_finish = capture_url.capture, crawlbooks.record_found, crawlstate.finish

        def spy_capture(*a, **k):
            order.append(("capture", self.row(ident)["status"], k["auto_filed"], k["policy"].types, k["max_bytes"]))
            return real_capture(*a, **k)

        def spy_found(*a, **k):
            order.append(("found", self.row(ident)["status"]))
            return real_found(*a, **k)

        def spy_finish(*a, **k):
            order.append("finish")
            return real_finish(*a, **k)

        with mock.patch.object(crawlguard, "check_disk", side_effect=lambda *a, **k: order.append("disk")), mock.patch.object(crawlguard, "stop_requested", side_effect=lambda root: order.append("stop") or False), \
                mock.patch.object(capture_url, "capture", spy_capture), mock.patch.object(crawlbooks, "record_found", spy_found), mock.patch.object(crawlstate, "finish", spy_finish):
            self.run_step()
        steps = [x if isinstance(x, str) else x[0] for x in order]
        first = steps.index("capture")
        self.assertLess(steps.index("disk"), first)
        self.assertLess(steps.index("stop"), first)
        self.assertEqual([x for x in steps[first:] if x != "stop"][:3], ["capture", "found", "finish"])      # (the hook asks the stop file at each hop of the capture)
        capture = order[first]
        self.assertEqual(capture[1:], ("fetching", True, capture_url.PAGE_TYPES + capture_url.TEXT_TYPES, crawlfetch.PAGE_MAX_BYTES))     # the default plan takes text
        self.assertIn(("found", "fetching"), order[first:])

    def test_an_address_the_library_holds_already_is_rejected_as_held_with_the_books_id_and_the_owners_book_is_untouched(self):
        self.doc("/mine")
        held = capture_url.capture(self.store, self.ident, "http://a.test/mine", policy=self.build().policy)["book_id"]
        before = self.store.read_events(held)
        hits = len(self.srv.hits)
        ident = self.add("/mine")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["book_id"], row["reason"]), ("rejected", held, "already held"))
        self.assertEqual(len(self.srv.hits), hits)
        self.assertEqual(self.store.read_events(held), before)
        self.assertEqual(crawlbooks.crawl_books(self.store, APPROVED), [])
        self.assertEqual(crawlbooks.filed_count(self.store), 0)

    def test_the_same_bytes_at_another_address_are_rejected_as_a_duplicate_of_the_book_that_holds_them(self):
        self.doc("/one", "same")
        self.srv.routes["/two"] = self.srv.routes["/one"]
        first, second = self.add("/one"), self.add("/two", host="b.test")
        self.run_step()
        a, b = self.row(first), self.row(second)
        self.assertEqual(a["status"], "kept")
        self.assertEqual((b["status"], b["book_id"], b["reason"]), ("rejected", a["book_id"], "already held"))
        self.assertEqual(self.active_books(), [a["book_id"]])
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [True, True])         # a duplicate was fetched: a request that worked

    def test_a_page_of_a_hundred_thousand_links_over_ten_thousand_subdomains_is_stored_as_one_book_and_adds_no_candidate(self):
        links = "".join(f'<a href="http://s{i % 10000}.big.example/{i}">x</a>' for i in range(100_000))
        body = ("<html><head><title>links</title></head><body>" + links + "</body></html>").encode()
        self.assertGreater(len(body), 3_000_000)
        self.srv.routes["/big"] = reply(200, body=body)
        ident = self.add("/big")
        before = self.conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0]
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "kept")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM candidates").fetchone()[0], before)   # the links of a page are not followed: the spec leaves that out of the first version
        self.assertEqual(len(self.srv.hits), 1)
        self.assertEqual(len(self.active_books()), 1)

    def test_a_page_over_the_size_limit_is_rejected_for_its_size_and_makes_no_active_book(self):
        self.srv.routes["/huge"] = reply(200, body=b"x" * 10, headers=[("X-Pad", "1")])
        self.srv.routes["/huge"] = self.srv.routes["/huge"].replace(b"Content-Length: 10", b"Content-Length: %d" % (crawlfetch.PAGE_MAX_BYTES + 1))
        ident = self.add("/huge")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "over the size limit"))
        self.assertEqual(self.active_books(), [])


class BadAddresses(StepCase):
    def test_an_address_that_cannot_be_read_is_rejected_for_that_and_not_as_a_pdf_and_nothing_is_requested(self):
        ident = self.add("/x")
        self.conn.execute("UPDATE candidates SET address = 'http://[bad/x', identity_key = 'bad' WHERE id = ?", (ident,))
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "the address is not usable"))
        self.assertEqual((self.srv.hits, self.store.list_books()), ([], []))


class FailedCaptures(StepCase):
    def test_a_failed_capture_leaves_no_active_book_and_the_row_waits_and_is_tried_again(self):
        ident = self.add("/gone")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["tries"], row["reason"]), ("queued", 1, "HTTP 404"))
        self.assertEqual(row["next_try"], "2026-11-16T13:00:00Z")
        self.assertEqual(self.active_books(), [])
        made = self.store.list_books()
        self.assertEqual(len(made), 1)
        self.assertEqual(self.store.read_book(made[0])["state"], "weeded")
        self.assertIn("capture_failed", self.names(made[0]))
        self.assertNotIn("crawl_found", self.names(made[0]))
        self.assertEqual((crawlbooks.crawl_books(self.store, APPROVED), crawlbooks.filed_count(self.store)), ([], 0))

    def test_a_second_failure_of_the_same_address_leaves_the_weeded_book_as_it_is(self):
        self.add("/gone")
        self.run_step()
        self.later(hours=2)
        self.run_step()
        book = self.store.list_books()[0]
        self.assertEqual(self.names(book).count("capture_failed"), 1)
        self.assertEqual(self.store.read_book(book)["state"], "weeded")

    def test_a_retry_that_succeeds_files_into_the_same_book_and_makes_it_active_with_its_found_event(self):
        ident = self.add("/later")
        self.run_step()
        failed_book = self.store.list_books()[0]
        self.later(hours=2)
        self.doc("/later")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["tries"], row["book_id"]), ("kept", 2, failed_book))
        self.assertEqual(self.store.list_books(), [failed_book])
        self.assertEqual(self.store.read_book(failed_book)["state"], "active")
        self.assertEqual(crawlbooks.crawl_books(self.store, APPROVED), [failed_book])
        self.assertEqual(crawlbooks.filed_count(self.store), 1)

    def test_a_row_that_fails_retries_times_is_failed_and_final_and_its_book_stays_weeded(self):
        ident = self.add("/never")
        for _ in range(3):
            self.run_step()
            self.later(hours=30)
        row = self.row(ident)
        self.assertEqual((row["status"], row["tries"]), ("failed", 3))
        self.assertIn("failed 3 times", row["reason"])
        self.assertEqual(self.active_books(), [])
        hits = len(self.srv.hits)
        self.run_step()
        self.assertEqual(len(self.srv.hits), hits)

    def test_over_a_hundred_dead_addresses_leave_the_count_of_active_books_unchanged(self):
        self.doc("/alive")
        alive = self.add("/alive")
        self.run_step()
        before = self.active_books()
        self.assertEqual(len(before), 1)
        self.plan["batch"] = 120
        for i in range(105):
            self.add(f"/dead{i}", host=f"h{i}.test")
        self.run_step(ctx=self.ctx())
        self.assertEqual(self.active_books(), before)
        self.assertEqual(crawlbooks.filed_count(self.store), 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM candidates WHERE status = 'queued' AND tries = 1").fetchone()[0], 105)
        self.assertEqual(self.row(alive)["status"], "kept")

    def test_the_reason_kept_is_a_fixed_text_that_holds_nothing_the_server_said(self):
        self.srv.routes["/odd"] = reply(500, body=b"SECRET-SERVER-TEXT")
        ident = self.add("/odd")
        self.run_step()
        text = json.dumps([self.row(ident), self.lines()])
        self.assertNotIn("SECRET-SERVER-TEXT", text)
        self.assertEqual(self.row(ident)["reason"], "HTTP 500")


class StopWaits(StepCase):
    def test_a_try_ended_by_the_stop_file_still_waits_the_hour_and_is_not_made_a_day(self):
        ident = self.add("/p")

        def stopped(*args, **kw):
            raise webclient.Refused("refused: the stop file is present")

        self.run_step(capture=stopped)
        row = self.row(ident)
        self.assertEqual((row["status"], row["tries"], row["next_try"]), ("queued", 1, "2026-11-16T13:00:00Z"))


class Refusals(StepCase):
    def test_a_refusal_of_a_site_counts_for_the_site_waits_a_day_and_is_not_a_failure_of_the_breaker(self):
        self.srv.routes["/no"] = reply(403, body=b"no")
        ident = self.add("/no")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["tries"], row["next_try"]), ("queued", 1, "2026-11-17T12:00:00Z"))
        self.assertEqual(self.counters()[("2026-11-16", "refusal:a.test")], 1)
        state, restarted = crawlguard.load_state(self.index)
        self.assertEqual(state["history"], [])
        self.assertEqual([x["outcome"] for x in self.lines() if x["step"] == "fetch" and x["candidate"] is not None], ["refused"])
        self.assertEqual(self.active_books(), [])

    def test_every_status_the_policy_calls_a_refusal_is_one(self):
        for status in (401, 403, 429, 451):
            with self.subTest(status):
                path = f"/s{status}"
                self.srv.routes[path] = reply(status, body=b"x")
                ident = self.add(path, host=f"site{status}.test")
                self.run_step()
                self.assertEqual(self.counters()[("2026-11-16", f"refusal:site{status}.test")], 1)
                self.assertEqual(self.row(ident)["next_try"], "2026-11-17T12:00:00Z")

    def test_after_domain_refusals_the_site_is_skipped_by_the_next_reserve_and_other_sites_go_on(self):
        for i in range(3):
            self.srv.routes[f"/no{i}"] = reply(429, body=b"slow")
        first = [self.add(f"/no{i}", host=f"x{i}.a.test", domain="a.test") for i in range(3)]
        fourth = self.add("/fourth", host="y.a.test", domain="a.test")
        other = self.add("/other", host="c.test")
        self.doc("/other")
        self.doc("/fourth")
        self.run_step()
        hits = [p for p, _ in self.srv.hits]
        self.assertEqual(sorted(p for p in hits if p.startswith("/no")), ["/no0", "/no1", "/no2"])
        self.assertNotIn("/fourth", hits)
        self.assertEqual((self.row(fourth)["status"], self.row(fourth)["tries"]), ("queued", 0))
        self.assertEqual(self.row(other)["status"], "kept")
        self.assertEqual(self.counters()[("2026-11-16", "refusal:a.test")], 3)

    def test_a_policy_block_is_rejected_for_its_reason_with_no_request_and_no_book(self):
        for host, reason in (("evil.example", "blocked by the owner's blacklist"), ("listed.example", "blocked by a public list")):
            with self.subTest(host):
                ident = self.add("/p", host=host)
                hits = len(self.srv.hits)
                self.run_step()
                row = self.row(ident)
                self.assertEqual((row["status"], row["reason"]), ("rejected", reason))
                self.assertEqual(len(self.srv.hits), hits)
        self.assertEqual(self.store.list_books(), [])
        state, _ = crawlguard.load_state(self.index)
        self.assertEqual(state["history"], [])

    def test_a_blocked_redirect_target_is_rejected_and_the_book_is_not_made(self):
        self.srv.routes["/go"] = redirect("http://evil.example/page")
        ident = self.add("/go")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "blocked by the owner's blacklist"))
        self.assertEqual(self.store.list_books(), [])

    def test_a_private_address_is_rejected_and_never_dialled(self):
        self.dns["private.test"] = ["10.1.2.3"]
        ident = self.add("/p", host="private.test")
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "rejected")
        self.assertEqual(self.dials, [])
        self.assertEqual(self.store.list_books(), [])


class Pdfs(StepCase):
    def test_an_arxiv_candidate_is_rejected_as_a_pdf_without_a_request_or_a_book(self):
        ident = self.add("/abs", host="arxiv.test", source="arxiv")
        hits = len(self.srv.hits)
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "pdf not safe to convert"))
        self.assertEqual((len(self.srv.hits), self.store.list_books(), self.dials), (hits, [], []))

    def test_an_address_that_names_a_pdf_is_rejected_without_a_request(self):
        ident = self.add("/paper.PDF")
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "pdf not safe to convert"))
        self.assertEqual(self.srv.hits, [])

    def test_a_response_that_says_it_is_a_pdf_is_rejected_and_makes_no_book(self):
        self.srv.routes["/doc"] = reply(200, body=b"%PDF-1.4 x", ctype="application/pdf")
        ident = self.add("/doc")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "pdf not safe to convert"))
        self.assertEqual(self.store.list_books(), [])

    def test_a_pdf_served_as_html_and_a_response_with_no_content_type_are_refused_and_make_no_book(self):
        self.srv.routes["/sneaky"] = reply(200, body=b"%PDF-1.4 sneaky", ctype="text/html")
        self.srv.routes["/bare"] = reply(200, body=b"<html>x</html>", ctype=None)
        a, b = self.add("/sneaky"), self.add("/bare")
        self.run_step()
        self.assertEqual((self.row(a)["status"], self.row(b)["status"]), ("rejected", "rejected"))
        self.assertEqual(self.store.list_books(), [])


class Texts(StepCase):
    """Plain text and Markdown (the plan `2026-12-07-take-text-markdown-and-git-repositories-from-the-web`, Increment A): taken under `text_max_kb`; a body that is not text, or is too large, is rejected and not tried again."""

    def test_a_text_and_a_markdown_file_are_filed_as_books_of_the_kind_text(self):
        self.srv.routes["/notes"] = reply(200, body=b"Some notes on proofs.\n" * 30, ctype="text/plain; charset=utf-8")
        self.srv.routes["/readme.md"] = reply(200, body=b"# Proofs\n\nA *readme*.\n" * 30, ctype="text/plain")
        a, b = self.add("/notes"), self.add("/readme.md")
        self.run_step()
        books = {self.row(i)["status"] for i in (a, b)}
        self.assertNotIn("rejected", books)
        primaries = sorted(self.store.read_version(x, self.store.read_book(x)["current_version"])["primary"] for x in self.store.list_books())
        self.assertEqual(primaries, ["text.md", "text.txt"])
        self.assertEqual({self.store.read_book(x)["kind"] for x in self.store.list_books()}, {"text"})

    def test_a_text_that_is_not_text_or_is_over_the_limit_is_rejected_and_not_retried(self):
        self.plan["text_max_kb"] = 1
        self.srv.routes["/junk"] = reply(200, body=b"\x01\x02\x03\x04ab" * 40, ctype="text/plain")
        self.srv.routes["/big"] = reply(200, body=b"words " * 400, ctype="text/plain")
        a, b = self.add("/junk"), self.add("/big")
        self.run_step()
        self.assertEqual((self.row(a)["status"], self.row(a)["reason"]), ("rejected", "not text"))
        self.assertEqual((self.row(b)["status"], self.row(b)["reason"]), ("rejected", "over the size limit"))

    def test_a_text_refused_on_its_declared_length_ends_as_one_refused_after_its_body(self):
        # plan `2026-12-30-harden-the-crawls-public-lists-pacing-and-redirects-in-one-approval`, Increment F
        self.plan["text_max_kb"] = 1
        self.srv.routes["/declared"] = reply(200, body=b"words " * 400, ctype="text/plain")
        self.srv.routes["/undeclared"] = reply(200, body=b"words " * 400, ctype="text/plain", length=False)
        a, b = self.add("/declared"), self.add("/undeclared")
        self.run_step()
        for ident in (a, b):
            self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "over the size limit"))

    def test_the_policy_caps_the_text_types_at_the_text_limit(self):
        p = self.build(text_max_kb=4).policy
        self.assertEqual(p.type_caps, {t: 4096 for t in capture_url.TEXT_TYPES})
        self.assertEqual(self.build(text_max_kb=0).policy.type_caps, {})

    def test_with_text_max_kb_at_0_a_text_response_is_rejected_as_not_a_web_page_and_makes_no_book(self):
        self.plan["text_max_kb"] = 0
        self.srv.routes["/notes"] = reply(200, body=b"notes\n", ctype="text/plain")
        ident = self.add("/notes")
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "not a web page"))
        self.assertEqual(self.store.list_books(), [])

    def test_the_new_reasons_are_classified_as_rejections_with_no_retry(self):
        for text, reason in ((capture_url.NOT_TEXT, "not text"), ("the text is larger than 2097152 bytes", "over the size limit")):
            with self.subTest(text):
                got = crawlfetch.classify(capture_url.FetchError(text))
                self.assertEqual((got.kind, got.reason, got.retry), ("rejected", reason, False))

    def test_a_text_body_the_client_refuses_is_rejected_as_not_text_with_no_retry(self):
        for n, (ctype, body) in enumerate((("text/plain", b"a\x00b"), ("text/markdown", b"\x1f\x8bpacked"), ("text/x-markdown", b"\xff\xfe" + "日本".encode("utf-16-le")))):
            with self.subTest(ctype):
                self.srv.routes[f"/r{n}"] = reply(200, body=body, ctype=ctype)
                ident = self.add(f"/r{n}")
                self.run_step()
                self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "not text"))
        self.assertEqual(self.active_books(), [])


PDF_BODY = b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n1 0 obj\n<< /Type /Catalog >>\nendobj\n\x00\x01 binary\ntrailer\n%%EOF\n"
MIB = 1024 * 1024


def readable(pgid):
    return 0


def unreadable(pgid):
    raise ValueError("ps gave no rows")


class Repositories(StepCase):
    """A GitHub repository's root (the plan `2026-12-07-take-text-markdown-and-git-repositories-from-the-web`, Increment C): with `repo_max_mb` above 0, and the memory of a tool readable, it is taken as
    its archive at the commit GitHub names; otherwise, or with anything after the root, it is fetched as a page, as before."""

    def setUp(self):
        super().setUp()
        from engine.tests.test_capture_repo import ARCHIVE, COMMIT
        self.archive, self.commit = ARCHIVE, COMMIT
        self.plan.update(repo_max_mb=5)
        for host in ("github.com", "codeload.github.com"):
            self.dns[host] = [ALL_PUBLIC]
        tls = mock.patch.object(webclient, "_tls_wrap", lambda sock, host: sock)
        tls.start()
        self.addCleanup(tls.stop)

    def add_repo(self, owner="Owner", repo="Repo", tail=""):
        self.rows_added += 1
        address = f"https://github.com/{owner}/{repo}{tail}"
        added = f"2026-11-16T10:00:{self.rows_added:02d}Z"
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, found_from, topic, domain, weight, status, added, updated) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (address, address, "web-search", "web:q", "verification", "github.com", 1, "queued", added, added))
        return self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (address,)).fetchone()[0]

    def serve(self, owner="Owner", repo="Repo", location=None, body=None, ctype="application/x-gzip"):
        self.srv.routes[f"/{owner}/{repo}/archive/HEAD.tar.gz"] = reply(302, headers=[("Location", location or f"https://codeload.github.com/{owner}/{repo}/tar.gz/{self.commit}")], ctype="text/html")
        self.srv.routes[f"/{owner}/{repo}/tar.gz/{self.commit}"] = reply(200, body=self.archive if body is None else body, ctype=ctype)

    def go(self, **kw):
        kw.setdefault("rss_reader", readable)
        return self.run_step(**kw)

    def test_a_repository_root_is_filed_as_its_archive_and_kept_as_a_crawl_book(self):
        self.serve()
        ident = self.add_repo()
        self.go()
        row = self.row(ident)
        self.assertEqual(row["status"], "kept", row)
        book = row["book_id"]
        self.assertEqual(self.store.read_book(book)["kind"], "repository")
        self.assertEqual(self.store.read_version(book, self.store.read_book(book)["current_version"])["primary"], "repo.tar.gz")
        self.assertIn("crawl_found", self.names(book))

    def test_a_repository_root_with_one_trailing_slash_is_still_filed_as_its_archive(self):
        self.serve()
        ident = self.add_repo(tail="/")
        self.go()
        row = self.row(ident)
        self.assertEqual(row["status"], "kept", row)
        self.assertEqual(self.store.read_book(row["book_id"])["kind"], "repository")

    def test_the_redirect_to_codeload_takes_no_unit_of_another_site(self):
        self.serve()
        self.add_repo()
        self.go()
        units = {key: n for (_day, key), n in self.counters().items() if ":" in key}
        self.assertEqual(units, {"fetch:github.com": 1})

    def test_a_redirect_elsewhere_is_rejected_with_its_reason_and_not_retried(self):
        self.dns["evil.example"] = [ALL_PUBLIC]
        self.serve(location=f"https://evil.example/Owner/Repo/tar.gz/{self.commit}")
        ident = self.add_repo()
        self.go()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "no commit in the final address"))
        self.assertEqual([p for p, _h in self.srv.hits], ["/Owner/Repo/archive/HEAD.tar.gz"])
        self.assertNotIn("hop:evil.example", {k for (_d, k) in self.counters()})
        self.assertEqual(self.active_books(), [])

    def test_an_answer_that_is_not_an_archive_and_one_over_the_cap_are_rejected_and_not_retried(self):
        self.plan.update(repo_max_mb=1)
        self.serve(owner="A", body=b"<html>a page</html>", ctype="text/html")
        self.serve(owner="B", body=b"\x1f\x8b" + b"x" * (MIB + 10))
        a, b = self.add_repo("A"), self.add_repo("B")
        self.go()
        self.assertEqual((self.row(a)["status"], self.row(a)["reason"]), ("rejected", "not a repository archive"))
        self.assertEqual((self.row(b)["status"], self.row(b)["reason"]), ("rejected", "over the size limit"))

    def test_with_repo_max_mb_at_0_or_anything_after_the_root_the_address_is_fetched_as_a_page(self):
        self.srv.routes["/Owner/Repo"] = reply(200, body=b"<html><body>the repository page</body></html>")
        self.srv.routes["/Other/Repo/tree/main"] = reply(200, body=b"<html><body>a tree page</body></html>")
        self.plan.update(repo_max_mb=0)
        a = self.add_repo()
        self.go()
        self.plan.update(repo_max_mb=5)
        b = self.add_repo("Other", tail="/tree/main")
        self.go()
        for ident in (a, b):
            book = self.row(ident)["book_id"]
            self.assertEqual(self.store.read_book(book)["kind"], "web page")
        self.assertFalse(any("archive" in p for p, _h in self.srv.hits))

    def test_where_the_memory_of_a_tool_cannot_be_read_a_repository_is_fetched_as_a_page_and_the_log_says_so(self):
        self.srv.routes["/Owner/Repo"] = reply(200, body=b"<html><body>the repository page</body></html>")
        ident = self.add_repo()
        self.go(rss_reader=unreadable)
        self.assertEqual(self.store.read_book(self.row(ident)["book_id"])["kind"], "web page")
        self.assertIn(crawlfetch.REPOS_OFF, [l["reason"] for l in self.lines() if l["step"] == "fetch" and l["outcome"] == "skipped"])

    def test_the_memory_is_read_once_for_pdfs_and_repositories(self):
        self.plan.update(pdf_max_mb=5)
        calls = []

        def reader(pgid):
            calls.append(pgid)
            return 0

        ctx = self.ctx()
        self.assertEqual((crawlfetch.pdf_limit(ctx, reader), crawlfetch.repo_limit(ctx, reader)), (5 * MIB, 5 * MIB))
        self.assertEqual(len(calls), 1)

    def test_two_rows_that_differ_only_in_case_make_one_book_and_one_request(self):
        self.serve()
        a, b = self.add_repo("Owner", "Repo"), self.add_repo("owner", "repo")
        self.go()
        self.assertEqual(self.row(a)["status"], "kept")
        self.assertEqual((self.row(b)["status"], self.row(b)["reason"], self.row(b)["book_id"]), ("rejected", "already held", self.row(a)["book_id"]))
        self.assertEqual(sum(1 for p, _h in self.srv.hits if "archive" in p), 1)

    def test_a_book_of_the_owners_at_the_repository_gets_no_request(self):
        mine = self.store.create_book(title="mine", kind="web page", identity_keys={"url": "https://github.com/owner/repo"})
        self.ident.reassign("url", "https://github.com/owner/repo", mine)
        self.serve()
        ident = self.add_repo()
        self.go()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "already held"))
        self.assertEqual(self.srv.hits, [])

    def test_a_repository_root_on_a_url_list_is_blocked_with_no_request(self):
        self.matcher.set_urls("urlhaus_recent", ["https://github.com/Owner/Repo"])
        self.plan.update(urlhaus_recent="on")
        self.serve()
        ident = self.add_repo()
        self.go()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "blocked by a public list"))
        self.assertEqual(self.srv.hits, [])

    def test_a_repository_duplicate_that_made_no_request_is_not_given_to_the_breaker(self):
        page = self.store.create_book(title="a page", kind="web page", identity_keys={"url": "https://github.com/owner/repo"}, auto_filed=True)
        self.ident.reassign("url", "https://github.com/owner/repo", page)
        seen = []
        with mock.patch.object(crawlguard, "record_fetch", lambda state, ok, plan: seen.append(ok)):
            ident = self.add_repo()
            self.go()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "already held"))
        self.assertEqual((self.srv.hits, seen), ([], []))

    def test_a_page_candidate_answered_with_an_archive_type_is_rejected_and_makes_no_book(self):
        for n, ctype in enumerate(("application/x-gzip", "application/gzip", "application/octet-stream")):
            with self.subTest(ctype):
                self.srv.routes[f"/a{n}"] = reply(200, body=self.archive, ctype=ctype)
                ident = self.add(f"/a{n}")
                self.go()
                self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "not a web page"))
        self.assertEqual(self.active_books(), [])

    def test_the_new_reasons_are_classified_as_rejections_with_no_retry(self):
        from kb import capture_repo
        for error, reason in ((webclient.Refused("refused: " + capture_repo.NOT_PINNED), "no commit in the final address"), (webclient.Refused(capture_repo.NOT_PINNED), "no commit in the final address"),
                              (webclient.Refused(capture_repo.NOT_ARCHIVE), "not a repository archive")):
            with self.subTest(str(error)):
                got = crawlfetch.classify(error)
                self.assertEqual((got.kind, got.reason, got.retry), ("rejected", reason, False))

    def test_the_policy_takes_no_archive_type(self):
        fp = crawlfetch.build(self.plan, self.matcher, SUFFIXES, self.index, repo_bytes=5 * MIB)
        self.assertFalse(set(fp.policy.types) & set(webclient.ARCHIVE_TYPES))
        self.assertEqual(fp.repo_bytes, 5 * MIB)
        for bad in (0, -1, 1.5, "5"):
            with self.subTest(bad), self.assertRaises(KbError):
                crawlfetch.build(self.plan, self.matcher, SUFFIXES, self.index, repo_bytes=bad)


class PdfsOn(StepCase):
    """With `pdf_max_mb` above 0 and a memory that can be read, a PDF is a book; with 0, or when the memory cannot be read, a PDF is rejected as before."""

    def setUp(self):
        super().setUp()
        self.plan.update(pdf_max_mb=5)

    def pdf(self, path="/paper.pdf", body=PDF_BODY, ctype="application/pdf", **kw):
        self.srv.routes[path] = reply(200, body=body, ctype=ctype)
        return self.add(path, **kw)

    def off_lines(self):
        return [x for x in self.lines() if x["step"] == "fetch" and x["outcome"] == "skipped" and "PDF files are off" in (x["reason"] or "")]

    def test_a_pdf_under_the_limit_is_a_crawl_book_with_paper_pdf_as_its_primary_file_and_the_row_is_kept(self):
        ident = self.pdf()
        self.run_step(rss_reader=readable)
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("kept", None))
        book = row["book_id"]
        root = self.store.read_book(book)
        self.assertEqual((root["auto_filed"], root["kind"], root["state"]), (True, "paper", "active"))
        self.assertEqual(self.store.read_version(book, root["current_version"])["primary"], "paper.pdf")
        self.assertEqual([e["event"] for e in self.store.read_events(book) if e["event"] == "crawl_found"], ["crawl_found"])
        self.assertEqual(crawlbooks.filed_count(self.store), 1)
        self.assertEqual(self.off_lines(), [])

    def test_a_pdf_from_a_row_with_a_title_is_filed_under_that_title(self):
        ident = self.pdf(title="Optimal Discards in Cribbage")
        self.run_step(rss_reader=readable)
        row = self.row(ident)
        self.assertEqual(row["status"], "kept")
        self.assertEqual(self.store.read_book(row["book_id"])["title"], "Optimal Discards in Cribbage")

    def test_a_pdf_from_a_row_with_no_title_is_filed_with_none_as_before(self):
        ident = self.pdf()
        self.run_step(rss_reader=readable)
        self.assertEqual(self.store.read_book(self.row(ident)["book_id"])["title"], "")

    def test_a_pdf_from_a_row_whose_title_is_not_text_is_filed_with_none_and_the_step_goes_on(self):
        # security review of C, Low 1: a writer of the queue file could store a BLOB, which the capture refuses as not text
        ident = self.pdf(title=b"\x00binary title")
        self.run_step(rss_reader=readable)
        row = self.row(ident)
        self.assertEqual(row["status"], "kept")
        self.assertEqual(self.store.read_book(row["book_id"])["title"], "")

    def test_a_web_page_from_a_row_with_a_title_does_not_take_it(self):
        self.srv.routes["/w"] = reply(200, body=b"<html><head><title>Its Own</title></head><body>" + b"words " * 200 + b"</body></html>", ctype="text/html")
        ident = self.add("/w", title="A Title From Discovery")
        self.run_step(rss_reader=readable)
        row = self.row(ident)
        self.assertEqual(row["status"], "kept")
        self.assertNotEqual(self.store.read_book(row["book_id"])["title"], "A Title From Discovery")

    def test_a_pdf_at_an_address_that_does_not_end_in_pdf_is_taken_too(self):
        ident = self.pdf("/download?id=7")
        self.run_step(rss_reader=readable)
        self.assertEqual(self.row(ident)["status"], "kept")

    def test_a_pdf_over_the_limit_is_rejected_for_its_size_and_leaves_no_active_book(self):
        self.plan.update(pdf_max_mb=1)
        ident = self.pdf(body=PDF_BODY + b"x" * MIB)
        self.run_step(rss_reader=readable)
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "over the size limit"))
        self.assertEqual(self.active_books(), [])

    def test_a_response_of_the_type_pdf_that_does_not_begin_with_the_five_characters_is_rejected_and_makes_no_active_book(self):
        a = self.pdf("/html.pdf", body=b"<html><body>not a pdf</body></html>")
        b = self.pdf("/spaced.pdf", body=b" \n" + PDF_BODY)
        self.run_step(rss_reader=readable)
        for ident in (a, b):
            self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "not a PDF"))
        self.assertEqual(self.active_books(), [])

    def test_a_pdf_served_as_a_page_is_still_refused_with_pdfs_on(self):
        ident = self.pdf("/sneaky", body=PDF_BODY, ctype="text/html")
        self.run_step(rss_reader=readable)
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "not a web page"))
        self.assertEqual(self.active_books(), [])

    def test_a_repository_copy_is_taken_as_a_pdf_only_and_a_page_behind_its_address_is_rejected_with_no_book(self):
        page = self.pdf("/record.pdf", body=b"<html><head><title>r</title></head><body>an abstract of the paper</body></html>", ctype="text/html", found_from="copy:openalex:W1")
        paper = self.pdf("/paper.pdf", found_from="copy:openalex:W2")
        self.run_step(rss_reader=readable)
        self.assertEqual((self.row(page)["status"], self.row(page)["reason"]), ("rejected", "not a PDF"))
        self.assertEqual(self.row(paper)["status"], "kept")
        self.assertEqual(self.active_books(), [self.row(paper)["book_id"]])

    def test_the_pdf_only_rule_of_a_copy_does_not_reach_the_rows_after_it(self):
        copied = self.pdf("/paper.pdf", found_from="copy:openalex:W1")
        self.doc("/p")
        page = self.add("/p")
        self.run_step(rss_reader=readable)
        self.assertEqual((self.row(copied)["status"], self.row(page)["status"]), ("kept", "kept"))

    def test_a_copy_that_is_an_article_page_of_pubmed_central_is_taken_as_a_page(self):
        self.doc("/p")
        ident = self.add("/p", found_from="copy:openalex:W1")
        with mock.patch.object(crawlfetch.srcopenalex, "is_pmc_article", lambda url: url.endswith("/p")):  # the fake network has no host of that name
            self.run_step(rss_reader=readable)
        self.assertEqual(self.row(ident)["status"], "kept")

    def test_a_page_is_still_a_page_with_pdfs_on(self):
        self.doc("/p")
        ident = self.add("/p")
        self.run_step(rss_reader=readable)
        book = self.row(ident)["book_id"]
        self.assertEqual(self.store.read_version(book, self.store.read_book(book)["current_version"])["primary"], "page.html")

    def test_a_page_over_the_page_limit_is_rejected_even_though_the_request_allowed_a_larger_pdf(self):
        self.srv.routes["/big"] = reply(200, body=b"<html><body>" + b"x" * 200_000 + b"</body></html>")
        ident = self.add("/big")
        with mock.patch.object(crawlfetch, "PAGE_MAX_BYTES", 100_000):
            self.run_step(rss_reader=readable)
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "over the size limit"))
        self.assertEqual(self.active_books(), [])

    def test_where_the_memory_cannot_be_read_no_pdf_is_taken_without_a_request_and_one_line_says_so(self):
        pdf = self.pdf("/paper.pdf")
        hits = len(self.srv.hits)
        self.run_step(rss_reader=unreadable)
        self.assertEqual((self.row(pdf)["status"], self.row(pdf)["reason"]), ("rejected", "pdf not safe to convert"))
        self.assertEqual((len(self.srv.hits), self.store.list_books()), (hits, []))
        self.assertEqual(len(self.off_lines()), 1)
        self.assertIn("the memory of a tool cannot be read", self.off_lines()[0]["reason"])

    def test_where_the_memory_cannot_be_read_pages_go_on_as_before(self):
        self.doc("/p")
        page = self.add("/p")
        self.run_step(rss_reader=unreadable)
        self.assertEqual(self.row(page)["status"], "kept")
        self.assertEqual(len(self.off_lines()), 1)

    def test_with_pdfs_off_the_memory_is_not_looked_at_and_a_pdf_is_rejected_as_before_with_no_line(self):
        self.plan.update(pdf_max_mb=0)
        ident = self.pdf()
        looked = []
        self.run_step(rss_reader=lambda pgid: looked.append(pgid))
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "pdf not safe to convert"))
        self.assertEqual((looked, self.off_lines()), ([], []))

    def test_the_memory_is_probed_once_for_a_run_and_the_limit_is_in_bytes(self):
        ctx, looked = self.ctx(), []
        reader = lambda pgid: looked.append(pgid) or 0    # noqa: E731
        self.assertEqual(crawlfetch.pdf_limit(ctx, reader), 5 * MIB)
        self.assertEqual(crawlfetch.pdf_limit(ctx, unreadable), 5 * MIB)            # decided once for this context
        self.assertEqual(looked, [os.getpgrp()])
        other = self.ctx()
        self.assertIsNone(crawlfetch.pdf_limit(other, unreadable))
        self.assertIsNone(crawlfetch.pdf_limit(other, reader))

    def test_an_arxiv_source_candidate_that_is_not_a_paper_address_is_rejected_as_not_usable_without_a_request_with_pdfs_on(self):
        ident = self.add("/abs", host="arxiv.test", source="arxiv")             # a host that is not an arXiv host: no id to read
        hits = len(self.srv.hits)
        self.run_step(rss_reader=readable)
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "the address is not usable"))
        self.assertEqual((len(self.srv.hits), self.store.list_books()), (hits, []))

    def test_the_policy_takes_the_type_and_the_larger_cap_only_when_a_pdf_limit_is_given(self):
        off = crawlfetch.build(dict(self.plan, text_max_kb=0), self.matcher, SUFFIXES, self.index)
        self.assertEqual((off.policy.types, off.max_bytes, off.pdf_bytes), (capture_url.PAGE_TYPES, crawlfetch.PAGE_MAX_BYTES, None))
        on = crawlfetch.build(dict(self.plan, text_max_kb=0), self.matcher, SUFFIXES, self.index, pdf_bytes=3 * crawlfetch.PAGE_MAX_BYTES)
        self.assertEqual((on.policy.types, on.max_bytes, on.pdf_bytes), (capture_url.PAGE_TYPES + ("application/pdf",), 3 * crawlfetch.PAGE_MAX_BYTES, 3 * crawlfetch.PAGE_MAX_BYTES))
        small = crawlfetch.build(dict(self.plan), self.matcher, SUFFIXES, self.index, pdf_bytes=MIB)
        self.assertEqual((small.max_bytes, small.pdf_bytes), (crawlfetch.PAGE_MAX_BYTES, MIB))

    def test_a_bad_pdf_limit_given_to_build_is_refused(self):
        for bad in (0, -1, True, 1.5, "5"):
            with self.subTest(bad), self.assertRaises(KbError):
                crawlfetch.build(dict(self.plan), self.matcher, SUFFIXES, self.index, pdf_bytes=bad)


class ArxivPapers(StepCase):
    """A candidate whose address is an arXiv paper (`webaddr.identity_key` reads `arxiv:<id>`) is fetched with the capture for arXiv, under the plan's limit for PDF files."""

    def setUp(self):
        super().setUp()
        self.plan.update(pdf_max_mb=5)
        self.calls = []

    def fake(self, mode="filed"):
        """A capture for arXiv that records its call and makes the book the real one makes (`held` and `failed` as modes)."""
        def capture(library, ident, arxiv_id, **kw):
            self.calls.append((arxiv_id, kw))
            held = ident.lookup("arxiv", arxiv_id)
            if mode == "refused":
                raise webclient.Refused("refused: the address is blocked")
            if held and mode == "filed":
                return {"status": "held", "book_id": held, "version_id": "v1"}
            book = library.create_book(title="A paper " + arxiv_id, kind="preprint", authors=[], year=None, identity_keys={"arxiv": arxiv_id}, auto_filed=kw["auto_filed"])
            ident.reassign("arxiv", arxiv_id, book)
            if mode == "failed":
                return {"status": "failed", "book_id": book, "version_id": None, "reason": "the PDF could not be fetched"}
            return {"status": "filed", "book_id": book, "version_id": "v1"}
        return capture

    def go(self, mode="filed", **kw):
        kw.setdefault("rss_reader", readable)
        return self.run_step(capture_paper=self.fake(mode), **kw)

    def test_an_arxiv_source_candidate_is_captured_by_its_id_under_the_plans_limit_and_is_a_crawl_book(self):
        ident = self.add("/abs/2101.00001", host="arxiv.org", source="arxiv")
        hits = len(self.srv.hits)
        self.go()
        self.assertEqual(len(self.calls), 1)
        arxiv_id, kw = self.calls[0]
        self.assertEqual((arxiv_id, kw["auto_filed"], kw["max_bytes"]), ("2101.00001", True, 5 * MIB))
        self.assertIsInstance(kw["policy"], webclient.Policy)
        self.assertEqual((kw["timeout"], kw["total_timeout"]), (self.build().timeout, self.build().total_timeout))
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("kept", None))
        book = row["book_id"]
        root = self.store.read_book(book)
        self.assertEqual((root["auto_filed"], root["kind"], root["state"]), (True, "preprint", "active"))
        found = [e for e in self.store.read_events(book) if e["event"] == "crawl_found"]
        self.assertEqual([(e["candidate"], e["source"]) for e in found], [(ident, "arxiv")])
        self.assertEqual(len(self.srv.hits), hits)                                                    # no page was asked for
        self.assertEqual(self.counters()[("2026-11-16", "fetch")], 1)
        lines = [(x["step"], x["outcome"], x["candidate"], x["book"]) for x in self.lines() if x["step"] in ("fetch", "capture") and x["candidate"] is not None]
        self.assertEqual(lines, [("capture", "ok", ident, book), ("fetch", "ok", ident, book)])

    def test_a_copy_at_an_arxiv_address_is_captured_as_a_paper(self):
        ident = self.add("/abs/2101.00009", host="arxiv.org", source="openalex", found_from="copy:openalex:W1")
        hits = len(self.srv.hits)
        self.go()
        self.assertEqual([c[0] for c in self.calls], ["2101.00009"])
        self.assertEqual((self.row(ident)["status"], len(self.srv.hits)), ("kept", hits))

    def test_a_candidate_of_another_source_at_an_arxiv_address_is_captured_as_a_paper_and_not_as_a_page(self):
        ident = self.add("/abs/2101.00002", host="arxiv.org", source="openalex")
        hits = len(self.srv.hits)
        self.go()
        self.assertEqual([c[0] for c in self.calls], ["2101.00002"])
        self.assertEqual((self.row(ident)["status"], len(self.srv.hits)), ("kept", hits))

    def test_every_spelling_of_an_arxiv_address_gives_the_id_without_its_version_from_either_source(self):
        cases = [("arxiv.org", "/pdf/2101.00003v2", "2101.00003"), ("www.arxiv.org", "/abs/2101.00004", "2101.00004"), ("export.arxiv.org", "/pdf/2101.00005.pdf", "2101.00005"),
                 ("arxiv.org", "/abs/cs/0112017", "cs/0112017"), ("arxiv.org", "/pdf/cs/0112018.pdf", "cs/0112018"), ("arxiv.org", "/abs/cs/0112019v2", "cs/0112019")]
        others = [("www.arxiv.org", "/pdf/2102.00003v3", "2102.00003"), ("export.arxiv.org", "/abs/2102.00004", "2102.00004"), ("arxiv.org", "/pdf/2102.00005.pdf", "2102.00005"),
                  ("www.arxiv.org", "/abs/cs/0111017", "cs/0111017"), ("export.arxiv.org", "/pdf/cs/0111018.pdf", "cs/0111018"), ("arxiv.org", "/abs/cs/0111019v4", "cs/0111019")]
        for host, path, _ in cases:
            self.add(path, host=host, source="arxiv")
        for host, path, _ in others:
            self.add(path, host=host, source="openalex")
        self.go()
        self.assertEqual(sorted(c[0] for c in self.calls), sorted(want for _, _, want in cases + others))

    def test_with_no_limit_for_pdf_files_or_an_unreadable_memory_such_a_candidate_is_rejected_as_a_pdf_with_no_request_and_no_book(self):
        for limit, reader in ((0, readable), (5, unreadable)):
            self.plan.update(pdf_max_mb=limit)
            a = self.add(f"/abs/2101.1{limit}001", host="arxiv.org", source="arxiv")
            b = self.add(f"/abs/2101.1{limit}002", host="arxiv.org", source="openalex")
            hits = len(self.srv.hits)
            self.go(rss_reader=reader)
            for ident in (a, b):
                self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "pdf not safe to convert"))
            self.assertEqual((self.calls, len(self.srv.hits), self.store.list_books()), ([], hits, []))

    def test_a_paper_the_owner_holds_by_its_key_or_by_its_address_is_rejected_as_held_with_no_request(self):
        mine = self.store.create_book(title="Mine", kind="preprint", authors=[], year=None, identity_keys={"arxiv": "2101.00006"})
        self.ident.reassign("arxiv", "2101.00006", mine)
        theirs = self.store.create_book(title="Page", kind="web page", authors=[], year=None, identity_keys={"url": "http://arxiv.org/abs/2101.00007"})
        self.ident.reassign("url", "http://arxiv.org/abs/2101.00007", theirs)
        a = self.add("/abs/2101.00006", host="arxiv.org", source="arxiv")
        b = self.add("/abs/2101.00007", host="arxiv.org", source="openalex")
        self.go()
        self.assertEqual(self.calls, [])
        self.assertEqual([(self.row(x)["status"], self.row(x)["reason"], self.row(x)["book_id"]) for x in (a, b)], [("rejected", "already held", mine), ("rejected", "already held", theirs)])
        self.assertEqual((self.names(mine), self.names(theirs)), ([], []))                                  # neither book was touched

    def test_an_abstract_page_the_crawl_kept_does_not_stop_the_paper_from_being_fetched_as_a_second_book(self):
        page = self.store.create_book(title="Abstract", kind="web page", authors=[], year=None, identity_keys={"url": "http://arxiv.org/abs/2101.00008"}, auto_filed=True)
        self.ident.reassign("url", "http://arxiv.org/abs/2101.00008", page)
        crawlbooks.record_found(self.store, page, candidate=999, source="openalex", found_from=None, topic="t", run="run-0", plan_digest=DIGEST)
        ident = self.add("/abs/2101.00008", host="arxiv.org", source="openalex")
        self.go()
        row = self.row(ident)
        self.assertEqual([c[0] for c in self.calls], ["2101.00008"])
        self.assertEqual(row["status"], "kept")
        self.assertNotEqual(row["book_id"], page)

    def test_a_paper_of_the_crawls_own_made_by_a_try_that_died_is_adopted_and_one_of_another_candidate_is_rejected_as_held(self):
        orphan = self.store.create_book(title="Orphan", kind="preprint", authors=[], year=None, identity_keys={"arxiv": "2101.00009"}, auto_filed=True)
        self.ident.reassign("arxiv", "2101.00009", orphan)
        counted = self.store.create_book(title="Counted", kind="preprint", authors=[], year=None, identity_keys={"arxiv": "2101.00010"}, auto_filed=True)
        self.ident.reassign("arxiv", "2101.00010", counted)
        crawlbooks.record_found(self.store, counted, candidate=998, source="arxiv", found_from=None, topic="t", run="run-0", plan_digest=DIGEST)
        a = self.add("/abs/2101.00009", host="arxiv.org", source="arxiv")
        b = self.add("/abs/2101.00010", host="arxiv.org", source="arxiv")
        self.go()
        self.assertEqual([c[0] for c in self.calls], ["2101.00009"])                                        # the one already counted is rejected before any request
        self.assertEqual((self.row(a)["status"], self.row(a)["book_id"]), ("kept", orphan))
        self.assertIn("crawl_found", self.names(orphan))
        self.assertEqual((self.row(b)["status"], self.row(b)["reason"], self.row(b)["book_id"]), ("rejected", "already held", counted))

    def test_a_paper_the_crawl_has_counted_or_that_someone_weeded_is_never_fetched_into_but_a_failed_capture_of_the_crawls_is_tried_again(self):
        def paper(arxiv_id, weeded=False, found=False, failed=False, auto=True):
            book = self.store.create_book(title="P " + arxiv_id, kind="preprint", authors=[], year=None, identity_keys={"arxiv": arxiv_id}, auto_filed=auto)
            self.ident.reassign("arxiv", arxiv_id, book)
            if found:
                crawlbooks.record_found(self.store, book, candidate=990, source="arxiv", found_from=None, topic="t", run="run-0", plan_digest=DIGEST)
            if failed:
                self.store.append_event(book, "capture_failed", reason="the capture did not finish", run="run-0")
            if weeded:
                self.store.set_state(book, "weeded")
            return book
        counted = paper("2101.00021", found=True)
        counted_weeded = paper("2101.00022", found=True, weeded=True)
        weeded_by_someone = paper("2101.00023", weeded=True)
        retry = paper("2101.00024", weeded=True, failed=True)
        rows = {name: self.add(f"/abs/{name}", host="arxiv.org", source="arxiv") for name in ("2101.00021", "2101.00022", "2101.00023", "2101.00024")}
        self.go()
        self.assertEqual([c[0] for c in self.calls], ["2101.00024"])
        for name in ("2101.00021", "2101.00022", "2101.00023"):
            self.assertEqual((self.row(rows[name])["status"], self.row(rows[name])["reason"]), ("rejected", "already held"))
        self.assertEqual((self.row(rows["2101.00024"])["status"], self.row(rows["2101.00024"])["book_id"]), ("kept", retry))
        self.assertEqual([self.names(b).count("filed") for b in (counted, counted_weeded, weeded_by_someone)], [0, 0, 0])

    def test_a_row_requeued_after_a_death_between_its_found_event_and_its_finish_is_kept_for_the_book_it_was_counted_for(self):
        ident = self.add("/abs/2101.00025", host="arxiv.org", source="arxiv")
        book = self.store.create_book(title="Counted", kind="preprint", authors=[], year=None, identity_keys={"arxiv": "2101.00025"}, auto_filed=True)
        self.ident.reassign("arxiv", "2101.00025", book)
        crawlbooks.record_found(self.store, book, candidate=ident, source="arxiv", found_from=None, topic="t", run="run-0", plan_digest=DIGEST)
        self.go()
        row = self.row(ident)
        self.assertEqual(([c[0] for c in self.calls], row["status"], row["book_id"]), (["2101.00025"], "kept", book))

    def test_an_id_that_is_far_longer_than_any_real_one_is_not_read_as_a_paper(self):
        long_id = "a" * 60 + "/0112017"
        junk = self.add(f"/abs/{long_id}", host="arxiv.org", source="arxiv")
        self.go()
        self.assertEqual((self.row(junk)["status"], self.row(junk)["reason"], self.calls), ("rejected", "the address is not usable", []))

    def test_a_failed_capture_leaves_no_active_book_and_is_a_failed_try(self):
        ident = self.add("/abs/2101.00011", host="arxiv.org", source="arxiv")
        self.go("failed")
        row = self.row(ident)
        self.assertEqual((row["tries"], row["status"]), (1, "queued"))
        self.assertEqual(self.active_books(), [])
        made = self.store.list_books()
        self.assertEqual([self.store.read_book(b)["state"] for b in made], ["weeded"])
        self.assertIn("capture_failed", self.names(made[0]))
        state, _ = crawlguard.load_state(self.index)
        self.assertEqual(state["history"], [False])

    def test_a_refusal_by_the_policy_is_a_block_as_for_a_page(self):
        ident = self.add("/abs/2101.00012", host="arxiv.org", source="arxiv")
        self.go("refused")
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", crawlfetch.classify(webclient.Refused("refused: the address is blocked")).reason))
        self.assertEqual((self.store.list_books(), self.tripped), ([], []))

    def test_an_arxiv_source_candidate_that_is_not_a_paper_address_is_rejected_as_not_usable_and_another_source_keeps_the_page_capture(self):
        a = self.add("/list/cs/new", host="arxiv.org", source="arxiv")
        self.doc("/list/cs/new")
        b = self.add("/list/cs/new", host="www.arxiv.org", source="openalex")
        self.go()
        self.assertEqual((self.row(a)["status"], self.row(a)["reason"]), ("rejected", "the address is not usable"))
        self.assertEqual((self.row(b)["status"], self.calls), ("kept", []))
        self.assertEqual(self.store.read_book(self.row(b)["book_id"])["kind"], "web page")

    def test_the_size_limit_is_the_plans_and_never_more_than_the_captures_own_cap(self):
        self.plan.update(pdf_max_mb=200)
        self.add("/abs/2101.00013", host="arxiv.org", source="arxiv")
        self.go()
        self.assertEqual(self.calls[0][1]["max_bytes"], capture_arxiv.PDF_MAX_BYTES)
        self.assertLess(capture_arxiv.PDF_MAX_BYTES, 200 * MIB)

    def test_the_real_capture_counts_the_two_hosts_it_asks_as_one_site_and_one_fetch_of_the_day(self):
        patcher = mock.patch.object(webclient, "_tls_wrap", lambda sock, host: sock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.dns["export.arxiv.org"], self.dns["arxiv.org"] = ["93.184.216.70"], ["93.184.216.71"]       # the two hosts the capture asks in production
        self.srv.routes["/api/query?id_list=2101.00014"] = reply(200, body=atom("2101.00014", 1), ctype="application/atom+xml")
        self.srv.routes["/pdf/2101.00014v1"] = reply(200, body=PDF1, ctype="application/pdf")

        def real(library, ident, arxiv_id, **kw):
            return capture_arxiv.capture(library, ident, arxiv_id, api_base="https://export.arxiv.org/api/query", pdf_base="https://arxiv.org/pdf", **kw)

        ident = self.add("/abs/2101.00014", host="arxiv.org", source="arxiv")
        self.run_step(rss_reader=readable, capture_paper=real)
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("kept", None))
        self.assertEqual([path for path, _ in self.srv.hits], ["/api/query?id_list=2101.00014", "/pdf/2101.00014v1"])
        self.assertEqual(self.store.read_book(row["book_id"])["kind"], "preprint")
        self.assertEqual(self.counters(), {("2026-11-16", "fetch"): 1, ("2026-11-16", "fetch:arxiv.org"): 1})

    def test_a_paper_larger_than_the_plans_limit_makes_no_book_through_the_real_capture(self):
        self.plan.update(pdf_max_mb=1)
        patcher = mock.patch.object(webclient, "_tls_wrap", lambda sock, host: sock)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.dns["export.arxiv.org"], self.dns["arxiv.org"] = ["93.184.216.70"], ["93.184.216.71"]
        self.srv.routes["/api/query?id_list=2101.00015"] = reply(200, body=atom("2101.00015", 1), ctype="application/atom+xml")
        self.srv.routes["/pdf/2101.00015v1"] = reply(200, body=b"%PDF-1.4\n" + b"0" * (2 * MIB), ctype="application/pdf")

        def real(library, ident, arxiv_id, **kw):
            return capture_arxiv.capture(library, ident, arxiv_id, api_base="https://export.arxiv.org/api/query", pdf_base="https://arxiv.org/pdf", **kw)

        ident = self.add("/abs/2101.00015", host="arxiv.org", source="arxiv")
        self.run_step(rss_reader=readable, capture_paper=real)
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "over the size limit"))
        self.assertEqual(self.active_books(), [])


class ClassifyPdf(Case):
    def test_the_texts_of_a_pdf_that_is_not_one_and_one_that_is_too_large_are_rejections_for_what_they_are(self):
        for error, expected in (
                (webclient.Refused("the response says it is a PDF but does not start like one"), ("rejected", "not a PDF", False)),
                (FetchError("the response says it is a PDF but does not begin with %PDF-"), ("rejected", "not a PDF", False)),
                (FetchError("the response is larger than 1048576 bytes"), ("rejected", "over the size limit", False)),
                (webclient.Refused("the response says it is text/html but its first bytes are binary or another format"), ("rejected", "not a web page", False))):
            with self.subTest(str(error)):
                out = crawlfetch.classify(error)
                self.assertEqual((out.kind, out.reason, out.retry), expected)


class Breaker(StepCase):
    def test_each_fetch_is_passed_to_the_breaker_and_a_trip_ends_the_run_with_the_breaker_tripped(self):
        self.plan.update(consecutive_failures=2)
        rows = [self.add(f"/dead{i}", host=f"h{i}.test") for i in range(4)]
        with self.assertRaises(crawlrun.BreakerTripped):
            self.run_step()
        self.assertEqual([r for r in rows if self.row(r)["tries"]], rows[:2])
        self.assertEqual(self.row(rows[2])["status"], "queued")
        self.assertEqual(self.tripped[0][0], "consecutive_failures")
        self.assertTrue(crawlguard.read_breaker(self.index)["tripped"])
        state, _ = crawlguard.load_state(self.index)
        self.assertEqual(state["history"], [False, False])

    def test_the_history_of_fetches_is_kept_between_runs_so_failures_in_a_row_add_up(self):
        self.plan.update(consecutive_failures=2)
        self.add("/dead1", host="h1.test")
        self.run_step()
        self.add("/dead2", host="h2.test")
        with self.assertRaises(crawlrun.BreakerTripped):
            self.run_step()
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [False, False])

    def test_a_page_filed_is_a_success_in_the_history_and_a_failure_after_it_is_a_failure(self):
        self.doc("/ok")
        self.add("/ok", host="a.test")
        self.add("/dead", host="b.test")
        self.run_step()
        state, _ = crawlguard.load_state(self.index)
        self.assertEqual(state["history"], [True, False])

    def test_the_share_of_failures_over_the_window_trips_it(self):
        self.plan.update(window=4, failure_share=0.5, consecutive_failures=100)
        self.doc("/a")
        self.doc("/b")
        for path, host in (("/a", "a.test"), ("/dead1", "b.test"), ("/b", "c.test"), ("/dead2", "d.test"), ("/dead3", "e.test")):
            self.add(path, host=host)
        with self.assertRaises(crawlrun.BreakerTripped):
            self.run_step()
        self.assertEqual(self.tripped[0][0], "failure_share")

    def test_the_report_and_the_closing_line_are_written_when_the_breaker_trips(self):
        self.plan.update(consecutive_failures=1)
        self.add("/dead")
        ctx = self.ctx()
        with self.assertRaises(crawlrun.BreakerTripped):
            self.run_step(ctx)
        self.assertEqual(ctx.fetch_report["ended"], "the circuit breaker was tripped")
        self.assertEqual([x["reason"] for x in self.lines() if x["step"] == "fetch" and x["candidate"] is None], ["the circuit breaker was tripped"])

    def test_a_trip_leaves_the_row_it_was_noted_for_finished_and_the_guard_state_saved(self):
        self.plan.update(consecutive_failures=1)
        ident = self.add("/dead")
        with self.assertRaises(crawlrun.BreakerTripped):
            self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["tries"]), ("queued", 1))
        state, restarted = crawlguard.load_state(self.index)
        self.assertEqual((state["history"], restarted), ([False], False))

    def test_blocks_stops_and_rejections_are_not_fetches_the_breaker_counts(self):
        self.plan.update(consecutive_failures=1)
        self.add("/p", host="evil.example")
        self.add("/p", host="arxiv.test", source="arxiv")
        self.srv.routes["/pdf"] = reply(200, body=b"%PDF", ctype="application/pdf")
        self.add("/pdf", host="d.test")
        self.run_step()
        state, _ = crawlguard.load_state(self.index)
        self.assertEqual((state["history"], self.tripped), ([], []))


class AgentRowsFirst(StepCase):
    """The fetch takes an outstanding agent topic's row first (plan `2026-12-05-serve-agent-topics-first-from-a-small-queue`,
    increment D). The topics file is the test's own, never the owner's."""

    def setUp(self):
        super().setUp()
        topics = os.path.join(self.dir, "topics.txt")
        with open(topics, "w", encoding="utf-8") as f:
            f.write("[core weight=10]\nverification\n")
        os.chmod(topics, 0o600)
        self.plan.update(topics=topics, batch=1)
        self.doc("/seed")
        self.doc("/agent")
        self.seed_row = self.add("/seed", topic="verification")
        self.agent_row = self.add("/agent", host="b.test", topic="Card games")

    def add_agent(self, topic="Card games"):
        from kb import agenttopics
        agenttopics.add(self.index, topic=topic, reason="a gap", project="cribbage", seed=[], bound=dict(agenttopics.DEFAULT_BOUND),
                        now=self.now - datetime.timedelta(days=1))

    def seed_served(self):
        """The seed has had its share of the plan's day, so that the next fetch is the agent's turn."""
        self.conn.execute("INSERT INTO counters(day, key, n) VALUES ('2026-11-16', 'fetch', 1)")

    def test_an_outstanding_agent_topics_row_is_fetched_before_an_older_seed_row(self):
        self.seed_served()
        self.add_agent()
        self.run_step()
        self.assertEqual((self.row(self.agent_row)["status"], self.row(self.seed_row)["status"]), ("kept", "queued"))

    def test_with_no_store_the_order_is_as_built(self):
        self.run_step()
        self.assertEqual((self.row(self.seed_row)["status"], self.row(self.agent_row)["status"]), ("kept", "queued"))

    def test_a_store_that_cannot_be_read_is_noted_and_the_order_is_as_built(self):
        from kb import agenttopics
        with open(agenttopics.path_of(self.index), "wb") as f:
            f.write(b"not a database" * 100)
        self.run_step()
        self.assertEqual(self.row(self.seed_row)["status"], "kept")
        self.assertTrue([l for l in self.lines() if l["step"] == "fetch" and "agent topic" in (l.get("reason") or "")])

    def test_a_topics_file_that_cannot_be_read_is_noted_and_the_order_is_as_built(self):
        self.add_agent()
        self.plan.update(topics=os.path.join(self.dir, "no-such-topics.txt"))
        self.run_step()
        self.assertEqual(self.row(self.seed_row)["status"], "kept")
        self.assertTrue([l for l in self.lines() if l["step"] == "fetch" and "agent topic" in (l.get("reason") or "")])

    def test_an_agent_topic_that_repeats_a_seed_topic_does_not_put_the_seeds_rows_first(self):
        self.seed_served()
        self.add_agent("verification")                       # the seed topic's own text: kept, its rows would be fetched first
        self.conn.execute("UPDATE candidates SET added = '2026-11-16T09:00:00Z' WHERE id = ?", (self.agent_row,))   # the older row
        self.run_step()
        self.assertEqual((self.row(self.agent_row)["status"], self.row(self.seed_row)["status"]), ("kept", "queued"))   # as built

    def test_a_store_that_fails_with_an_os_error_is_noted_and_the_order_is_as_built(self):
        from kb import agenttopics
        self.add_agent()
        with mock.patch.object(agenttopics, "for_refill", side_effect=FileNotFoundError("gone")):
            self.run_step()
        self.assertEqual(self.row(self.seed_row)["status"], "kept")
        self.assertTrue([l for l in self.lines() if l["step"] == "fetch" and "agent topic" in (l.get("reason") or "")])


class Bounds(StepCase):
    def test_the_fetch_ceiling_ends_new_fetches_and_the_step_returns_so_the_later_steps_run(self):
        self.plan["fetches_per_day"] = 2
        for i in range(4):
            self.doc(f"/p{i}")
            self.add(f"/p{i}", host=f"h{i}.test")
        ctx = self.run_step()
        self.assertEqual(len(self.srv.hits), 2)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM candidates WHERE status = 'queued'").fetchone()[0], 2)
        skipped = [x for x in self.lines() if x["step"] == "fetch" and x["outcome"] == "skipped"]
        self.assertEqual(len(skipped), 1)
        self.assertIn("fetches_per_day", skipped[0]["reason"])
        self.assertFalse(ctx.tripped)

    def test_the_filed_total_ceiling_counts_the_books_the_crawl_filed_and_an_unfinished_orphan(self):
        self.plan["filed_total"] = 2
        self.doc("/orphan")
        orphan = capture_url.capture(self.store, self.ident, "http://a.test/orphan", policy=self.build().policy, auto_filed=True)["book_id"]     # filed by the crawl, found event never written: the process died
        self.assertNotIn("crawl_found", self.names(orphan))
        for i in range(3):
            self.doc(f"/p{i}")
            self.add(f"/p{i}", host=f"h{i}.test")
        self.run_step()
        self.assertEqual(len(self.active_books()), 2)             # the orphan counted as one of the two
        skipped = [x for x in self.lines() if x["step"] == "fetch" and x["outcome"] == "skipped"]
        self.assertTrue(skipped and "filed_total" in skipped[0]["reason"])

    def test_the_batch_bounds_the_candidates_of_one_run(self):
        self.plan["batch"] = 2
        for i in range(4):
            self.doc(f"/p{i}")
            self.add(f"/p{i}", host=f"h{i}.test")
        self.run_step()
        self.assertEqual(len(self.srv.hits), 2)
        self.assertEqual([x["outcome"] for x in self.lines() if x["step"] == "fetch" and x["outcome"] == "skipped"], ["skipped"])

    def test_the_disk_floor_refuses_every_fetch_before_a_row_is_taken_and_the_run_goes_on(self):
        self.doc("/p")
        ident = self.add("/p")
        asked = []

        def full(path):
            asked.append(path)
            return types.SimpleNamespace(f_bavail=1, f_frsize=4096)

        ctx = self.run_step(statvfs=full)
        self.assertEqual(sorted(asked), sorted([self.bulk, self.index]))
        self.assertEqual((self.row(ident)["status"], self.row(ident)["tries"], self.counters()), ("queued", 0, {}))
        self.assertEqual(self.srv.hits, [])
        self.assertFalse(ctx.tripped)
        line = [x for x in self.lines() if x["step"] == "fetch"][0]
        self.assertEqual(line["outcome"], "skipped")
        self.assertIn("floor", line["reason"])

    def test_nothing_queued_is_a_quiet_step_with_one_line(self):
        self.run_step()
        self.assertEqual([(x["step"], x["outcome"]) for x in self.lines()], [("fetch", "skipped")])

    def test_a_book_is_never_fetched_twice(self):
        self.doc("/p")
        ident = self.add("/p")
        self.run_step()
        hits = len(self.srv.hits)
        self.run_step()
        self.run_step()
        self.assertEqual(len(self.srv.hits), hits)
        self.assertEqual(self.row(ident)["tries"], 1)
        again = self.add("/p?utm_source=x", host="a.test")           # another address that names the same page
        self.run_step()
        self.assertEqual(len(self.srv.hits), hits)
        self.assertEqual((self.row(again)["status"], self.row(again)["reason"]), ("rejected", "already held"))


class TheTimeBudget(StepCase):
    def test_no_candidate_is_taken_when_the_budget_of_the_run_is_spent_and_the_line_says_so(self):
        self.doc("/p")
        ident = self.add("/p")
        ctx = self.ctx()
        ctx.deadline = self.now
        self.run_step(ctx=ctx)
        self.assertEqual((self.row(ident)["tries"], self.counters(), self.srv.hits), (0, {}, []))
        self.assertEqual(ctx.fetch_report["ended"], "the time budget of the run is spent")

    def test_the_budget_is_looked_at_before_each_candidate(self):
        for i in range(3):
            self.doc(f"/p{i}")
            self.add(f"/p{i}", host=f"h{i}.test")
        ctx = self.ctx()
        real = capture_url.capture

        def spending(*a, **k):
            out = real(*a, **k)
            ctx.deadline = self.now
            return out

        with mock.patch.object(capture_url, "capture", spending):
            self.run_step(ctx=ctx)
        self.assertEqual([p for p, _ in self.srv.hits], ["/p0"])


class StopFile(StepCase):
    def test_a_stop_file_at_the_start_takes_no_row_and_makes_no_request(self):
        self.doc("/p")
        ident = self.add("/p")
        open(os.path.join(self.index, "crawl.stop"), "w").close()
        self.run_step()
        self.assertEqual((self.row(ident)["tries"], self.counters(), self.srv.hits), (0, {}, []))
        self.assertEqual([x["reason"] for x in self.lines() if x["step"] == "fetch" and x["outcome"] == "skipped"], ["the stop file is present"])

    def test_a_stop_file_made_in_the_middle_of_the_batch_ends_it_before_the_next_request(self):
        for i in range(3):
            self.doc(f"/p{i}")
            self.add(f"/p{i}", host=f"h{i}.test")
        real = capture_url.capture

        def stopping(*a, **k):
            out = real(*a, **k)
            open(os.path.join(self.index, "crawl.stop"), "w").close()
            return out

        with mock.patch.object(capture_url, "capture", stopping):
            self.run_step()
        self.assertEqual([p for p, _ in self.srv.hits], ["/p0"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM candidates WHERE tries = 0").fetchone()[0], 2)

    def test_a_stop_file_between_the_hops_of_one_fetch_ends_it_as_a_stop_and_not_a_failure_and_the_batch_ends(self):
        self.srv.routes["/go"] = redirect("http://b.test/new")
        self.doc("/new")
        first, second = self.add("/go"), self.add("/other", host="c.test")
        real = capture_url.capture

        def stopping(*a, **k):
            pol = k["policy"]
            inner = pol.check

            def check(address):
                if "b.test" in address:
                    open(os.path.join(self.index, "crawl.stop"), "w").close()
                return inner(address)
            pol.check = check
            return real(*a, **k)

        with mock.patch.object(capture_url, "capture", stopping):
            self.run_step()
        self.assertEqual(self.row(first)["status"], "queued")
        self.assertEqual(self.row(first)["reason"], "the stop file is present")
        self.assertEqual((self.row(second)["tries"], self.store.list_books()), (0, []))
        state, _ = crawlguard.load_state(self.index)
        self.assertEqual(state["history"], [])
        self.assertEqual(self.counters().get(("2026-11-16", "refusal:b.test")), None)


class Crashes(StepCase):
    def test_a_death_between_the_capture_and_the_found_event_is_adopted_by_the_next_run_with_no_second_fetch_and_no_second_book(self):
        self.doc("/p")
        ident = self.add("/p")
        with mock.patch.object(crawlbooks, "record_found", side_effect=Boom), self.assertRaises(Boom):
            self.run_step()
        book = self.store.list_books()[0]
        self.assertNotIn("crawl_found", self.names(book))
        self.assertEqual(self.row(ident)["status"], "fetching")
        self.later(minutes=31)
        crawlstate.requeue_stale(self.conn, self.plan, self.now)
        self.later(hours=2)                                  # the swept row waits its hour
        hits = len(self.srv.hits)
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["book_id"]), ("kept", book))
        self.assertEqual((len(self.srv.hits), self.store.list_books()), (hits, [book]))
        self.assertEqual(crawlbooks.crawl_books(self.store, APPROVED), [book])
        self.assertEqual(self.names(book).count("crawl_found"), 1)

    def test_a_death_between_the_found_event_and_the_row_is_finished_by_the_next_run_with_no_second_fetch(self):
        self.doc("/p")
        ident = self.add("/p")
        with mock.patch.object(crawlstate, "finish", side_effect=Boom), self.assertRaises(Boom):
            self.run_step()
        book = self.store.list_books()[0]
        self.assertEqual(self.names(book).count("crawl_found"), 1)
        self.later(minutes=31)
        crawlstate.requeue_stale(self.conn, self.plan, self.now)
        self.later(hours=2)                                  # the swept row waits its hour
        hits = len(self.srv.hits)
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["book_id"]), ("kept", book))
        self.assertEqual((len(self.srv.hits), self.names(book).count("crawl_found")), (hits, 1))

    def test_an_adopted_orphan_is_counted_once_so_the_ceiling_leaves_room_for_the_next_book_and_it_is_no_new_fetch_for_the_breaker(self):
        self.plan["filed_total"] = 2
        self.doc("/o")
        ident = self.add("/o", host="a.test")
        with mock.patch.object(crawlbooks, "record_found", side_effect=Boom), self.assertRaises(Boom):
            self.run_step()
        self.later(minutes=31)
        crawlstate.requeue_stale(self.conn, self.plan, self.now)
        self.later(hours=2)
        self.doc("/n")
        other = self.add("/n", host="b.test")
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(other)["status"]), ("kept", "kept"))
        self.assertEqual(len(self.active_books()), 2)
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [True])       # the book of the earlier try made no request now: only the new page did

    def test_a_book_found_for_this_candidate_that_was_weeded_since_is_not_kept(self):
        self.doc("/p")
        ident = self.add("/p")
        with mock.patch.object(crawlstate, "finish", side_effect=Boom), self.assertRaises(Boom):
            self.run_step()
        book = self.store.list_books()[0]
        self.store.set_state(book, "weeded")
        self.later(minutes=31)
        crawlstate.requeue_stale(self.conn, self.plan, self.now)
        self.later(hours=2)
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "already held"))

    def test_the_owners_unfinished_capture_that_a_redirect_leads_to_never_gets_a_found_event(self):
        owners = capture_url.capture(self.store, self.ident, "http://a.test/new", policy=self.build().policy)
        self.assertEqual(owners["status"], "failed")
        self.srv.routes["/go"] = redirect("http://a.test/new")
        self.doc("/new")
        ident = self.add("/go", host="b.test")
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "already held"))
        self.assertNotIn("crawl_found", self.names(owners["book_id"]))
        self.assertFalse(self.store.read_book(owners["book_id"])["auto_filed"])

    def test_a_death_in_the_middle_of_weeding_a_failed_capture_leaves_the_event_and_the_next_sweep_finishes_it(self):
        ident = self.add("/gone")
        with mock.patch.object(self.store.__class__, "set_state", side_effect=Boom), self.assertRaises(Boom):
            self.run_step()
        book = self.store.list_books()[0]
        self.assertEqual((self.store.read_book(book)["state"], self.names(book).count("capture_failed")), ("active", 1))
        self.later(minutes=31)
        crawlstate.requeue_stale(self.conn, self.plan, self.now)
        self.later(hours=2)
        self.doc("/gone")
        self.run_step()                                       # the sweep weeds it, and the retry that works revives it
        self.assertEqual((self.row(ident)["status"], self.row(ident)["book_id"]), ("kept", book))
        self.assertEqual(self.names(book).count("crawl_found"), 1)

    def test_an_orphan_whose_fetch_never_worked_is_weeded_at_the_start_and_one_whose_payload_was_filed_is_left_to_be_adopted(self):
        dead = capture_url.capture(self.store, self.ident, "http://a.test/dead", policy=self.build().policy, auto_filed=True)       # a 404: the book is made and the process died before it was weeded
        self.doc("/filed")
        filed = capture_url.capture(self.store, self.ident, "http://a.test/filed", policy=self.build().policy, auto_filed=True)
        self.assertEqual((dead["status"], filed["status"]), ("failed", "filed"))
        self.assertEqual(crawlbooks.filed_count(self.store), 2)
        self.run_step()
        self.assertEqual(self.store.read_book(dead["book_id"])["state"], "weeded")
        self.assertIn("capture_failed", self.names(dead["book_id"]))
        self.assertEqual(self.store.read_book(filed["book_id"])["state"], "active")
        self.assertNotIn("capture_failed", self.names(filed["book_id"]))
        self.assertEqual(crawlbooks.filed_count(self.store), 1)

    def test_an_orphan_whose_payload_was_filed_but_not_marked_done_is_weeded_by_the_sweep_and_the_retry_revives_and_adopts_it(self):
        # the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment C
        self.doc("/p")
        ident = self.add("/p")
        real = stages.mark

        def died_at_the_done_mark(store, book, version, stage, status, **kw):
            if (stage, status) == ("fetched", "done"):
                raise Boom()                                   # the process dies after the payload is filed, before its stage is marked
            return real(store, book, version, stage, status, **kw)
        with mock.patch.object(capture_url.stages, "mark", side_effect=died_at_the_done_mark), self.assertRaises(Boom):
            self.run_step()
        (book,) = self.store.list_books()
        version = self.store.read_book(book)["current_version"]
        self.assertIsNotNone(self.store.payload_dir(book, version, "original"))
        self.assertNotEqual(stages.read(self.store, book, version)["stages"]["fetched"]["status"], "done")
        self.later(minutes=31)
        crawlstate.requeue_stale(self.conn, self.plan, self.now)
        self.later(hours=2)
        hits = len(self.srv.hits)
        self.run_step()                                       # the sweep weeds the orphan, and the retry revives it and adopts its payload
        self.assertEqual(len(self.srv.hits), hits)            # adopted, not fetched again
        failed = [e for e in self.store.read_events(book) if e["event"] == "capture_failed"]
        self.assertEqual([e.get("reason") for e in failed], ["the capture did not finish"])     # the sweep's reason
        self.assertEqual((self.row(ident)["status"], self.row(ident)["book_id"]), ("kept", book))
        self.assertEqual(self.store.read_book(book)["state"], "active")
        self.assertEqual(stages.read(self.store, book, version)["stages"]["fetched"]["status"], "done")
        self.assertEqual(self.names(book).count("filed"), 1)
        self.assertEqual(self.store.list_books(), [book])

    def test_a_book_found_for_another_candidate_is_not_taken_over(self):
        self.doc("/p")
        first = self.add("/p")
        self.run_step()
        book = self.row(first)["book_id"]
        other = self.add("/p?x=1", host="a.test")
        self.conn.execute("UPDATE candidates SET address = 'http://a.test/p', identity_key = 'second' WHERE id = ?", (other,))
        self.run_step()
        self.assertEqual((self.row(other)["status"], self.row(other)["reason"], self.row(other)["book_id"]), ("rejected", "already held", book))
        self.assertEqual(self.names(book).count("crawl_found"), 1)

    def test_a_book_the_owner_filed_without_auto_filed_is_never_given_a_found_event(self):
        self.doc("/mine")
        mine = capture_url.capture(self.store, self.ident, "http://a.test/mine", policy=self.build().policy)["book_id"]
        ident = self.add("/mine")
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "rejected")
        self.assertNotIn("crawl_found", self.names(mine))

    def test_an_error_that_is_not_a_fetch_error_ends_the_step_and_leaves_the_row_for_the_stale_sweep(self):
        self.doc("/p")
        ident = self.add("/p")
        ctx = self.ctx()
        with mock.patch.object(capture_url, "capture", side_effect=RuntimeError("boom")), self.assertRaises(RuntimeError):
            self.run_step(ctx)
        self.assertEqual(self.row(ident)["status"], "fetching")
        self.assertEqual(ctx.fetch_report["ended"], "the step failed")


class Redirects(StepCase):
    def redirectors(self, n, target="http://victim.test/p"):
        self.dns.setdefault("victim.test", [ALL_PUBLIC])
        for i in range(n):
            self.srv.routes[f"/r{i}"] = redirect(target)
        return [self.add(f"/r{i}", host=f"r{i}.test") for i in range(n)]

    def test_a_redirect_to_a_site_that_refuses_is_charged_to_that_site_and_the_site_is_then_left_alone_by_every_redirector(self):
        self.plan.update(per_domain_per_day=1, domain_refusals=1)
        self.srv.routes["/p"] = reply(403, body=b"no")
        rows = self.redirectors(4)
        self.run_step()
        self.assertEqual(len([1 for p, _ in self.srv.hits if p == "/p"]), 1)           # one request reached the victim; the other three were not made
        counters = self.counters()
        self.assertEqual(counters[("2026-11-16", "refusal:victim.test")], 1)
        self.assertEqual(counters[("2026-11-16", "hop:victim.test")], 1)                 # counted apart from the units of the site's own candidates
        self.assertNotIn(("2026-11-16", "fetch:victim.test"), counters)
        later = [self.row(r) for r in rows[1:]]
        self.assertEqual([(r["status"], r["tries"]) for r in later], [("queued", 1)] * 3)
        self.assertTrue(all(r["reason"] == "the site it leads to is stopped for the day" for r in later))
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [])       # deferred, not failed: nothing for the breaker

    def test_a_refusal_by_the_site_a_redirect_led_to_is_not_counted_against_the_site_that_led_to_it(self):
        self.plan.update(per_domain_per_day=5, domain_refusals=3, batch=10, fetches_per_day=10)
        for n in range(3):                                   # three different publishers, each reached through one resolver, each refusing
            host = f"pub{n}.test"
            self.dns.setdefault(host, [ALL_PUBLIC])
            self.srv.routes[f"/r{n}"] = redirect(f"http://{host}/p{n}")
            self.srv.routes[f"/p{n}"] = reply(403, body=b"no")
        rows = [self.add(f"/r{n}", host="resolver.test") for n in range(3)]
        self.run_step()
        counters = self.counters()
        self.assertEqual([counters.get(("2026-11-16", f"refusal:pub{n}.test")) for n in range(3)], [1, 1, 1])
        self.assertNotIn(("2026-11-16", "refusal:resolver.test"), counters)                  # the resolver is not stopped by what its publishers do
        self.assertEqual([self.row(r)["status"] for r in rows], ["queued"] * 3)
        later = {self.row(r)["next_try"] for r in rows}
        self.assertTrue(all(later))                                                            # each still waits before its next try

    def test_a_refusal_by_the_first_site_itself_is_counted_against_it_once(self):
        self.plan.update(per_domain_per_day=5, domain_refusals=3)
        self.srv.routes["/p"] = reply(403, body=b"no")
        ident = self.add("/p", host="a.test")
        self.run_step()
        counters = self.counters()
        self.assertEqual(counters[("2026-11-16", "refusal:a.test")], 1)
        self.assertEqual(self.row(ident)["status"], "queued")

    def test_redirects_to_a_site_cannot_use_the_units_that_its_own_candidates_would_have_used(self):
        self.plan.update(per_domain_per_day=2, batch=10, fetches_per_day=10)
        self.dns.setdefault("victim.test", [ALL_PUBLIC])
        redirectors = []
        for i in range(3):
            self.doc(f"/page{i}", f"distinct text number {i} of the page")
            self.srv.routes[f"/r{i}"] = redirect(f"http://victim.test/page{i}")
            redirectors.append(self.add(f"/r{i}", host=f"r{i}.test"))
        self.doc("/own", "the victim's own page, with its own words")
        own = self.add("/own", host="victim.test")                                       # a real candidate of the victim's own, queued after the redirectors
        self.run_step()
        rows = [self.row(r) for r in redirectors]
        self.assertEqual([r["status"] for r in rows[:2]], ["kept", "kept"])              # two hops were let through
        self.assertEqual((rows[2]["status"], rows[2]["reason"]), ("queued", "the site it leads to is at its limit for the day"))     # the third was refused: the hop count is the limit
        self.assertEqual(self.row(own)["status"], "kept")                                 # and the site's own candidate still had its units
        counters = self.counters()
        self.assertEqual((counters[("2026-11-16", "hop:victim.test")], counters[("2026-11-16", "fetch:victim.test")]), (2, 1))

    def chain(self, *steps, first="r0.test", limit=None):
        """A candidate at `first` whose address redirects through `steps` (full addresses, the last the page) and the row of it."""
        if limit is not None:
            self.plan.update(per_domain_per_day=limit)
        hosts = {urlsplit(s).hostname for s in steps}
        for host in hosts:
            self.dns.setdefault(host, [ALL_PUBLIC])
        self.srv.routes["/r0"] = redirect(steps[0])
        for here, there in zip(steps, steps[1:]):
            self.srv.routes[urlsplit(here).path] = redirect(there)
        self.doc(urlsplit(steps[-1]).path, "the page at the end of the chain with its own words")
        return self.add("/r0", host=first)

    def hops(self):
        return {k[4:]: n for (_d, k), n in self.counters().items() if k.startswith("hop:")}

    def test_two_requests_to_one_other_site_take_one_unit_and_the_candidate_is_kept_where_it_was_deferred_before(self):
        ident = self.chain("http://victim.test/m1", "http://www.victim.test/m2", "http://victim.test/page", limit=1)
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "kept")
        self.assertEqual(self.hops(), {"victim.test": 1})

    def test_a_chain_through_two_other_sites_takes_one_unit_for_each(self):
        ident = self.chain("http://victim.test/m1", "http://other.test/m2", "http://third.test/page", limit=1)
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "kept")
        self.assertEqual(self.hops(), {"victim.test": 1, "other.test": 1, "third.test": 1})

    def test_a_chain_that_returns_to_a_site_it_left_takes_one_unit_for_it_and_the_first_site_is_never_charged(self):
        ident = self.chain("http://victim.test/m1", "http://other.test/m2", "http://victim.test/m3", "http://r0.test/m4", "http://other.test/page", limit=1)
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "kept")
        self.assertEqual(self.hops(), {"victim.test": 1, "other.test": 1})

    def test_a_site_already_at_its_hop_limit_is_still_refused_at_the_first_visit_of_the_next_candidate(self):
        first = self.chain("http://victim.test/m1", "http://victim.test/page", limit=1)
        self.run_step()
        self.assertEqual(self.row(first)["status"], "kept")
        self.srv.routes["/r1"] = redirect("http://victim.test/m1")
        second = self.add("/r1", host="r1.test")
        self.run_step()
        self.assertEqual((self.row(second)["status"], self.row(second)["reason"]), ("queued", "the site it leads to is at its limit for the day"))
        self.assertEqual(self.hops(), {"victim.test": 1})

    def test_a_refusal_after_two_requests_to_a_site_is_one_hop_and_one_refusal_of_that_site(self):
        self.plan.update(per_domain_per_day=3, domain_refusals=3)
        self.dns.setdefault("victim.test", [ALL_PUBLIC])
        self.dns.setdefault("www.victim.test", [ALL_PUBLIC])
        self.srv.routes["/r0"] = redirect("http://victim.test/m1")
        self.srv.routes["/m1"] = redirect("http://www.victim.test/p")
        self.srv.routes["/p"] = reply(403, body=b"no")
        ident = self.add("/r0", host="r0.test")
        self.run_step()
        counters = self.counters()
        self.assertEqual((counters[("2026-11-16", "hop:victim.test")], counters[("2026-11-16", "refusal:victim.test")]), (1, 1))
        self.assertEqual(self.row(ident)["status"], "queued")

    def test_a_hostile_chain_between_two_sites_makes_at_most_the_redirect_limit_of_requests_and_charges_each_site_once(self):
        self.dns.setdefault("victim.test", [ALL_PUBLIC])
        self.dns.setdefault("other.test", [ALL_PUBLIC])
        self.srv.routes["/r0"] = redirect("http://victim.test/a")
        self.srv.routes["/a"] = redirect("http://other.test/b")
        self.srv.routes["/b"] = redirect("http://victim.test/a")
        ident = self.add("/r0", host="r0.test")
        before = len(self.srv.hits)
        self.run_step()
        self.assertLessEqual(len(self.srv.hits) - before, capture_url.MAX_REDIRECTS + 1)
        self.assertEqual(self.hops(), {"victim.test": 1, "other.test": 1})
        self.assertNotEqual(self.row(ident)["status"], "kept")

    def test_a_public_address_that_is_an_ip_is_its_own_site_and_is_counted_once_however_often_it_is_asked(self):
        self.srv.routes["/r0"] = redirect("http://8.8.8.8/m1")
        self.srv.routes["/m1"] = redirect("http://8.8.8.8/page")
        self.doc("/page", "the page at a public address, with its own words")
        ident = self.add("/r0", host="r0.test")
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "kept")
        self.assertEqual(self.hops(), {"8.8.8.8": 1})

    def test_a_redirect_to_a_site_at_its_daily_limit_is_deferred_with_its_own_reason(self):
        self.plan.update(per_domain_per_day=1)
        self.doc("/p")
        rows = self.redirectors(2)
        self.run_step()
        self.assertEqual(self.row(rows[0])["status"], "kept")
        self.assertEqual((self.row(rows[1])["status"], self.row(rows[1])["reason"]), ("queued", "the site it leads to is at its limit for the day"))
        self.assertEqual(len([1 for p, _ in self.srv.hits if p == "/p"]), 1)

    def test_a_redirect_inside_the_same_site_is_not_charged_as_another_site(self):
        self.plan.update(per_domain_per_day=1)
        self.srv.routes["/old"] = redirect("http://www.a.test/new")
        self.doc("/new")
        ident = self.add("/old", host="a.test")
        self.run_step()
        self.assertEqual(self.row(ident)["status"], "kept")
        self.assertEqual({k for _d, k in self.counters()}, {"fetch", "fetch:a.test"})

    def test_the_sites_of_the_hops_are_found_with_the_public_suffix_list(self):
        self.plan.update(per_domain_per_day=1)
        self.dns.setdefault("victim.co.uk", [ALL_PUBLIC])
        self.srv.routes["/ra"] = redirect("http://victim.co.uk/p")
        self.srv.routes["/rb"] = redirect("http://victim.co.uk/p")
        self.doc("/p")
        first, second = self.add("/ra", host="ra.co.uk", domain="ra.co.uk"), self.add("/rb", host="rb.co.uk", domain="rb.co.uk")
        self.run_step()
        self.assertEqual((self.row(first)["status"], self.row(second)["status"]), ("kept", "queued"))
        self.assertEqual(self.row(second)["reason"], "the site it leads to is at its limit for the day")

    def test_a_redirect_to_an_address_with_no_usable_site_name_is_a_block_and_not_a_failure_for_the_breaker(self):
        self.srv.routes["/v6"] = redirect("http://[2606:4700:4700::1111]/p")
        ident = self.add("/v6")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "the address is not usable"))
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [])
        self.assertEqual(self.store.list_books(), [])

    def test_a_refusal_at_the_first_hop_is_charged_once_to_that_site_and_not_twice(self):
        self.srv.routes["/no"] = reply(429, body=b"slow")
        self.add("/no", host="a.test")
        self.run_step()
        self.assertEqual(self.counters()[("2026-11-16", "refusal:a.test")], 1)

    def test_a_deferred_row_is_not_a_reason_to_end_the_batch(self):
        self.plan.update(per_domain_per_day=1)
        self.doc("/p")
        self.doc("/mine")
        self.redirectors(2)
        other = self.add("/mine", host="m.test")
        self.run_step()
        self.assertEqual(self.row(other)["status"], "kept")


    def test_a_put_off_hop_waits_a_day_with_its_try_counted_and_charges_no_site_and_nothing_for_the_breaker(self):
        self.plan.update(per_domain_per_day=1)
        self.doc("/p")
        rows = self.redirectors(2)
        self.run_step()
        row = self.row(rows[1])
        self.assertEqual((row["status"], row["tries"], row["next_try"]), ("queued", 1, "2026-11-17T12:00:00Z"))          # a day after the try, not an hour
        self.assertEqual([k for _d, k in self.counters() if k.startswith("refusal:")], [])
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [True])                                     # only the page that was kept

    def test_a_hop_to_a_stopped_site_waits_a_day_too_and_only_the_site_that_refused_is_charged(self):
        self.plan.update(per_domain_per_day=1, domain_refusals=1)
        self.doc("/p")
        self.srv.routes["/p"] = reply(403, body=b"no")
        rows = self.redirectors(3)
        self.run_step()
        self.assertEqual({self.row(r)["next_try"] for r in rows}, {"2026-11-17T12:00:00Z"})
        self.assertEqual({k for _d, k in self.counters() if k.startswith("refusal:")}, {"refusal:victim.test"})

    def test_a_put_off_candidate_is_not_taken_again_the_same_day_and_is_kept_when_its_wait_is_over_and_the_site_allows_it(self):
        self.plan.update(per_domain_per_day=1)
        self.dns.setdefault("victim.test", [ALL_PUBLIC])
        rows = []
        for i in range(2):                                                                 # two redirectors to two different pages of one publisher (the same page would be a duplicate)
            self.doc(f"/p{i}")
            self.srv.routes[f"/r{i}"] = redirect(f"http://victim.test/p{i}")
            rows.append(self.add(f"/r{i}", host=f"r{i}.test"))
        self.run_step()
        self.later(hours=23)
        self.run_step()                                                                    # 23 hours on: not due yet
        self.assertEqual((self.row(rows[1])["status"], self.row(rows[1])["tries"]), ("queued", 1))
        self.later(hours=2)
        self.run_step()                                                                    # 25 hours on, a new day: the site's limit is counted afresh
        self.assertEqual((self.row(rows[1])["status"], self.row(rows[1])["tries"]), ("kept", 2))

    def test_a_candidate_put_off_on_each_of_retries_days_fails_with_the_count_of_its_tries_and_not_after_hours(self):
        self.plan.update(domain_refusals=1, retries=3)
        self.doc("/p")
        (row,) = self.redirectors(1)
        seen = []
        for _ in range(3):
            crawlstate.note_refusal(self.conn, self.plan, self.now, "victim.test")                  # the publisher is stopped on this day
            self.run_step()
            seen.append((self.row(row)["status"], self.row(row)["tries"]))
            if self.row(row)["status"] == "queued":                                            # each put-off waits a day from its own try
                self.assertEqual(self.row(row)["next_try"], (self.now + datetime.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ"))
            self.later(hours=25)
        self.assertEqual(seen, [("queued", 1), ("queued", 2), ("failed", 3)])
        self.assertIn("failed 3 times", self.row(row)["reason"])


class NotTheCrawls(StepCase):
    def test_an_unfinished_capture_of_the_owners_is_not_fetched_into_by_the_crawl(self):
        owners = capture_url.capture(self.store, self.ident, "http://a.test/half", policy=self.build().policy)       # the owner's own capture, which failed and left its book
        self.assertEqual(owners["status"], "failed")
        self.doc("/half")
        hits = len(self.srv.hits)
        ident = self.add("/half")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"], row["book_id"]), ("rejected", "already held", owners["book_id"]))
        self.assertEqual(len(self.srv.hits), hits)
        self.assertEqual(self.names(owners["book_id"]), ["found"])

    def test_a_crawl_book_weeded_by_someone_else_is_not_revived(self):
        self.doc("/w")
        made = capture_url.capture(self.store, self.ident, "http://a.test/w", policy=self.build().policy, auto_filed=True)["book_id"]
        self.store.set_state(made, "weeded")
        ident = self.add("/w")
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", "already held"))
        self.assertEqual(self.store.read_book(made)["state"], "weeded")
        self.assertNotIn("crawl_found", self.names(made))

    def test_a_body_that_is_binary_data_under_a_page_type_is_rejected_as_not_a_web_page_and_leaves_no_active_book(self):
        self.srv.routes["/bin"] = reply(200, body=b"<html>\x00\x01\x02 binary</html>")
        ident = self.add("/bin")
        self.run_step()
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", "not a web page"))
        self.assertEqual(self.active_books(), [])

    def test_the_report_of_the_step_counts_what_happened_and_what_ended_it(self):
        self.doc("/ok")
        self.add("/ok", host="a.test")
        self.add("/dead", host="b.test")
        ctx = self.run_step()
        self.assertEqual(ctx.fetch_report, {"ok": 1, "failed": 1, "filed": 1, "ended": "nothing is queued that can be taken now"})
        closing = [x for x in self.lines() if x["step"] == "fetch" and x["candidate"] is None]
        self.assertEqual([(x["outcome"], x["n"], x["reason"]) for x in closing], [("skipped", 2, "nothing is queued that can be taken now")])


class ClassifyMore(Case):
    def test_the_messages_of_a_capture_that_failed_after_the_client_gave_a_response_have_their_classes(self):
        for text, kind, reason in (("the page is larger than 5 bytes", "rejected", "over the size limit"),
                                   ("the response looks like binary or compressed data, not a web page", "rejected", "not a web page"),
                                   ("the final address is not usable: x", "failed", "the fetch failed")):
            with self.subTest(text):
                got = crawlfetch.classify(FetchError(text))
                self.assertEqual((got.kind, got.reason), (kind, reason))


class ClassifyDeferred(Case):
    def test_a_hop_refused_for_the_day_is_deferred_and_the_texts_are_the_policys_own(self):
        for text in ("refused: the site is stopped for the day", "refused: the site is at its limit for the day"):
            got = crawlfetch.classify(webclient.Refused(text))
            self.assertEqual((got.kind, got.retry), ("deferred", True))
        self.assertEqual(crawlfetch.classify(webclient.Refused("refused: the site is stopped for the day")).reason, "the site it leads to is stopped for the day")
        self.assertEqual(crawlfetch.classify(webclient.Refused("refused: the site is at its limit for the day")).reason, "the site it leads to is at its limit for the day")
        self.assertEqual(crawlfetch.classify(webclient.Refused("refused: owner")).kind, "blocked")


class Preconditions(StepCase):
    def test_the_step_needs_the_matcher_and_the_plan_digest_of_the_run(self):
        for missing in ("matcher", "plan_digest"):
            with self.subTest(missing):
                ctx = self.ctx()
                setattr(ctx, missing, None)
                with self.assertRaises(crawlrun.StepRefused):
                    self.run_step(ctx)

    def test_a_missing_public_suffix_list_is_said_loudly_in_the_log_and_the_step_goes_on(self):
        self.doc("/p")
        ident = self.add("/p")
        ctx = self.ctx()
        ctx.suffixes = None
        self.run_step(ctx)
        self.assertEqual(self.row(ident)["status"], "kept")
        self.assertTrue([x for x in self.lines() if x["step"] == "list_update" and x["outcome"] == "failed" and "Public Suffix List" in x["reason"]])

    def test_the_policy_is_built_once_for_the_step_from_the_approved_plan_the_matcher_and_the_suffix_list(self):
        self.doc("/p")
        self.add("/p")
        built = []
        real = crawlfetch.build

        def spy(*a, **k):
            built.append((a, k))
            return real(*a, **k)

        with mock.patch.object(crawlfetch, "build", spy):
            self.run_step()
        self.assertEqual(len(built), 1)
        plan, matcher, suffixes, index_root = built[0][0]
        self.assertEqual((plan is self.plan, matcher is self.matcher, suffixes, index_root), (True, True, SUFFIXES, self.index))

    def test_a_plan_the_policy_refuses_is_a_refusal_of_the_run(self):
        self.plan["user_agent"] = "neither"
        self.add("/p")
        with self.assertRaises(crawlrun.StepRefused):
            self.run_step()

    def test_the_default_step_opens_the_library_and_the_identity_index_by_itself(self):
        self.doc("/p")
        ident = self.add("/p")
        with mock.patch.object(crawlguard, "check_disk"):
            crawlfetch.step(self.ctx())
        self.assertEqual(self.row(ident)["status"], "kept")



def held_registry(*hosts):
    """The registry with a test fetcher, after `github-repo`, that holds `hosts` exclusively and takes none of their addresses."""
    from kb import fetchers
    from kb.fetchers import arxiv, github_repo, web
    site = fetchers.Fetcher(name="held-site", claim=lambda a: None, call=lambda *a, **k: {"status": "filed"}, exclusive_hosts=hosts)
    return (arxiv.FETCHER, github_repo.FETCHER, site, web.FETCHER)


class FetcherName(StepCase):
    """A crawl step made with no capture passed files through the web fetcher's own capture, which names it (the plan
    `2026-12-24-one-owner-command-captures-any-address-through-the-fetchers`, Increment A); a capture a test passes in is not given the name."""

    def test_a_filed_page_records_the_web_fetcher(self):
        self.doc("/p")
        ident = self.add("/p")
        self.run_step()
        row = self.row(ident)
        self.assertEqual(row["status"], "kept")
        version = self.store.read_book(row["book_id"])["current_version"]
        self.assertEqual(self.store.read_version(row["book_id"], version)["source"]["fetcher"], "web")

    def test_a_capture_passed_in_is_not_given_the_name(self):
        seen = []

        def fake(store, ident, address, **kw):
            seen.append(kw)
            return capture_url.capture(store, ident, address, **kw)        # the module's capture, given what the step gave the override

        self.doc("/p")
        ident = self.add("/p")
        self.run_step(capture=fake)
        self.assertEqual(len(seen), 1)
        self.assertNotIn("fetcher", seen[0])
        row = self.row(ident)
        version = self.store.read_book(row["book_id"])["current_version"]
        self.assertNotIn("fetcher", self.store.read_version(row["book_id"], version)["source"])

    def test_the_fetch_line_names_the_fetcher_and_a_line_before_a_choice_names_none(self):
        self.doc("/p")
        kept = self.add("/p")
        self.srv.routes["/gone"] = reply(503, body=b"x")
        failed = self.add("/gone")
        bad = self.add("/doc.pdf")                                   # PDFs are off: rejected before any fetcher is chosen
        self.run_step()
        by_row = {line["candidate"]: line for line in self.lines() if line["step"] == "fetch" and line["candidate"] is not None}
        self.assertEqual((by_row[kept]["outcome"], by_row[kept]["fetcher"]), ("ok", "web"))
        self.assertEqual((by_row[failed]["outcome"], by_row[failed]["fetcher"]), ("failed", "web"))
        self.assertIsNone(by_row[bad]["fetcher"])
        for line in self.lines():
            if line["step"] != "fetch":
                self.assertIsNone(line["fetcher"], line)


class HeldHosts(StepCase):
    """A host that a fetcher holds exclusively (the plan `2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers`, Increment B): refused to every other fetcher, as an address and at a hop."""

    def test_a_queued_address_on_a_held_host_is_rejected_and_makes_no_request(self):
        from kb import fetchers
        self.dns["held.test"] = [ALL_PUBLIC]
        self.doc("/p")
        ident = self.add("/p", host="held.test")
        self.run_step(registry=held_registry("held.test"))
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", fetchers.HELD))
        self.assertEqual((self.srv.hits, self.dials), ([], []))
        self.assertEqual(self.store.list_books(), [])
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [])

    def test_a_redirect_to_a_held_host_is_refused_before_its_site_is_charged(self):
        from kb import fetchers
        self.dns["held.test"] = [ALL_PUBLIC]
        self.srv.routes["/go"] = redirect("http://held.test/page")
        self.doc("/page")
        ident = self.add("/go")
        self.run_step(registry=held_registry("HELD.test."))
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", fetchers.HELD))
        self.assertEqual([p for p, _h in self.srv.hits], ["/go"])
        self.assertNotIn("hop:held.test", {k for (_d, k) in self.counters()})
        self.assertFalse(any(k.startswith("refus") for (_d, k) in self.counters()), self.counters())
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [])
        self.assertEqual(self.active_books(), [])

    def test_the_reason_is_told_apart_and_request_news_shows_its_text(self):
        from kb import crawlworks, fetchers
        self.assertEqual(crawlworks._FETCH_REASONS[fetchers.HELD], "the address is blocked")
        for text in ("refused: " + fetchers.HELD, fetchers.HELD):
            self.assertEqual(crawlfetch.classify(webclient.Refused(text)), crawlfetch.Outcome("rejected", fetchers.HELD, False), text)

    def test_the_listed_reasons_gain_the_held_reason_only_once_a_host_is_held(self):
        from kb import fetchers
        self.assertIn(fetchers.HELD, crawlfetch.REASONS)                     # liquipedia-api holds liquipedia.net (the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`), so the registry's own reasons are listed
        self.assertIn(fetchers.HELD, {r.reason for r in fetchers.listed_reasons(held_registry("held.test"))})
        self.assertLessEqual({r.reason for r in fetchers.listed_reasons()}, crawlfetch.REASONS)

    def test_without_a_held_host_the_registry_changes_nothing(self):
        self.doc("/p")
        ident = self.add("/p")
        self.run_step(registry=held_registry("elsewhere.test"))
        self.assertEqual(self.row(ident)["status"], "kept")


class HeldHostsOfRepositories(Repositories):
    def test_a_redirect_to_a_held_archive_host_is_refused_with_the_held_reason(self):
        from kb import fetchers
        self.serve()
        ident = self.add_repo()
        self.go(registry=held_registry("codeload.github.com"))
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", fetchers.HELD))
        self.assertEqual([p for p, _h in self.srv.hits], ["/Owner/Repo/archive/HEAD.tar.gz"])
        self.assertEqual(self.active_books(), [])

    def test_an_arxiv_row_with_a_repository_root_is_still_taken_as_a_repository(self):
        self.plan.update(pdf_max_mb=5)
        self.serve()
        ident = self.add_repo()
        self.conn.execute("UPDATE candidates SET source = 'arxiv' WHERE id = ?", (ident,))
        self.go()
        row = self.row(ident)
        self.assertEqual(row["status"], "kept", row)
        self.assertEqual(self.store.read_book(row["book_id"])["kind"], "repository")



def fetchers_reason():
    from kb import fetchers
    return fetchers.NOT_TURNED_ON


def named_registry(calls):
    """The registry with a test fetcher, after `github-repo`, that holds `named.test`, takes its addresses and waits for the plan to name it."""
    from kb import fetchers
    from kb.fetchers import arxiv, github_repo, web

    def call(*a, **k):
        calls.append(a[2])
        raise webclient.Refused("the test fetcher refuses")

    site = fetchers.Fetcher(name="named-site", claim=lambda a: a if "named.test" in a else None, call=call, named_only=True, exclusive_hosts=("named.test",),
                            prepare=lambda limits, row, pdf_only: {})
    return (arxiv.FETCHER, github_repo.FETCHER, site, web.FETCHER)


class NamedOnlyFetchers(StepCase):
    """A fetcher taken only when the crawl plan names it (the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`, Increment B)."""

    def test_a_row_for_a_fetcher_the_plan_does_not_name_is_rejected_with_no_request(self):
        from kb import fetchers
        self.dns["named.test"] = [ALL_PUBLIC]
        calls = []
        ident = self.add("/p", host="named.test")
        self.run_step(registry=named_registry(calls))
        row = self.row(ident)
        self.assertEqual((row["status"], row["reason"]), ("rejected", fetchers.NOT_TURNED_ON))
        self.assertEqual((calls, self.srv.hits, self.dials), ([], [], []))
        self.assertEqual(crawlguard.load_state(self.index)[0]["history"], [])

    def test_a_row_for_a_fetcher_the_plan_names_is_taken_by_it(self):
        self.dns["named.test"] = [ALL_PUBLIC]
        self.plan = dict(self.plan, fetchers=["named-site"])
        calls = []
        ident = self.add("/p", host="named.test")
        self.run_step(registry=named_registry(calls))
        self.assertEqual(calls, ["http://named.test/p"])
        out = crawlfetch.classify(webclient.Refused("the test fetcher refuses"))         # the row ends as the fetcher's own refusal says, not as a fetcher that is off
        row = self.row(ident)
        self.assertEqual(row["reason"], out.reason)
        self.assertNotEqual(row["reason"], fetchers_reason())

    def test_the_reason_is_told_apart(self):
        from kb import crawlworks, fetchers
        self.assertEqual(crawlfetch.classify(webclient.Refused(fetchers.NOT_TURNED_ON)), crawlfetch.Outcome("rejected", fetchers.NOT_TURNED_ON, False))
        self.assertEqual(crawlworks._FETCH_REASONS[fetchers.NOT_TURNED_ON], "the address is blocked")


LQ_ADDRESS = "https://liquipedia.net/starcraft2/Rush_Defense"
LQ_NAME, LQ_MAIL = "Testa Ownerly", "testa.owner-91@example.test"          # a made-up contact: no test reads git


class LiquipediaRows(StepCase):
    """The crawl's fetch step with the real registry and `liquipedia-api` (the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`,
    Increment D). Its capture is replaced, so no request is made; what is shown is the choice, the gate of the plan key, its prepare and the log's secrets."""

    def setUp(self):
        super().setUp()
        from kb.fetchers import liquipedia
        self.lq = liquipedia
        self.calls = []
        contact = liquipedia.Contact(LQ_NAME, LQ_MAIL, f"{LQ_NAME} <{LQ_MAIL}>")
        for patch in (mock.patch.object(liquipedia, "read_contact", lambda runner=None, cwd=None: contact),
                      mock.patch.object(liquipedia, "capture", self.fake)):
            patch.start()
            self.addCleanup(patch.stop)

    def fake(self, store, ident, address, claim_, **kw):
        self.calls.append((address, claim_, kw.get("auto_filed"), kw.get("fetcher")))
        raise webclient.Refused(self.lq.NO_PAGE)

    def add_page(self):
        self.dns["liquipedia.net"] = [ALL_PUBLIC]
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, found_from, topic, domain, weight, status, added, updated) VALUES (?,?,?,?,?,?,?,?,?,?)",
                          (LQ_ADDRESS, LQ_ADDRESS, "openalex", "openalex:W1", "verification", "liquipedia.net", 1, "queued", "2026-11-16T10:00:00Z", "2026-11-16T10:00:00Z"))
        return self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (LQ_ADDRESS,)).fetchone()[0]

    def test_a_row_is_not_taken_while_the_plan_does_not_name_the_fetcher(self):
        from kb import fetchers
        ident = self.add_page()
        self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", fetchers.NOT_TURNED_ON))
        self.assertEqual((self.calls, self.srv.hits), ([], []))

    def test_a_row_is_taken_by_the_fetcher_once_the_plan_names_it_and_the_contact_is_a_secret_of_the_log(self):
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        ident = self.add_page()
        ctx = self.run_step()
        self.assertEqual(self.calls, [(LQ_ADDRESS, ("starcraft2", "Rush Defense"), True, "liquipedia-api")])
        self.assertEqual(self.row(ident)["reason"], crawlfetch.classify(webclient.Refused(self.lq.NO_PAGE)).reason)
        kept = ctx.log._secrets
        for value in (LQ_NAME, LQ_MAIL):
            self.assertIn("".join(value.split()).casefold(), kept)
        self.assertEqual(self.srv.hits, [])

    def test_another_address_of_the_host_and_a_host_below_it_are_refused_as_held(self):
        from kb import fetchers
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        self.dns["www.liquipedia.net"] = [ALL_PUBLIC]
        self.dns["liquipedia.net"] = [ALL_PUBLIC]
        rows = []
        for n, address in enumerate(("https://liquipedia.net/starcraft2/index.php?title=Rush_Defense", "https://www.liquipedia.net/starcraft2/Rush_Defense")):
            self.conn.execute("INSERT INTO candidates(identity_key, address, source, found_from, topic, domain, weight, status, added, updated) VALUES (?,?,?,?,?,?,?,?,?,?)",
                              (address, address, "openalex", "openalex:W1", "verification", "liquipedia.net", 1, "queued", f"2026-11-16T10:00:0{n}Z", f"2026-11-16T10:00:0{n}Z"))
            rows.append(self.conn.execute("SELECT id FROM candidates WHERE identity_key = ?", (address,)).fetchone()[0])
        self.run_step()
        for ident in rows:
            self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", fetchers.HELD))
        self.assertEqual((self.calls, self.srv.hits), ([], []))

    def test_a_busy_or_unusable_pacing_file_puts_the_row_off_and_keeps_its_try(self):
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        for reason, wait in ((self.lq.PACING_BUSY, "2026-11-16T12:10:00Z"), (self.lq.PACING_BAD, "2026-11-17T12:00:00Z")):
            with self.subTest(reason):
                self.conn.execute("DELETE FROM candidates")
                ident = self.add_page()
                self.calls.clear()
                with mock.patch.object(self.lq, "capture", side_effect=webclient.Refused(reason)):
                    self.run_step()
                got = self.row(ident)
                self.assertEqual((got["status"], got["tries"], got["reason"]), ("queued", 0, reason))
                self.assertEqual(got["next_try"][:13], wait[:13])          # a busy lock waits out the hold, an unusable file a day
                used = dict(self.conn.execute("SELECT key, n FROM counters").fetchall())
                self.assertEqual((used.get("fetch", 0), used.get("fetch:liquipedia.net", 0)), (0, 0))     # and the day's units are given back

    def test_a_put_off_after_the_query_was_sent_keeps_its_try_and_the_day_s_units(self):
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        sent = webclient.Refused(self.lq.PACING_BUSY)
        sent.sent = True                                             # as the fetcher marks a put-off after a request went out
        ident = self.add_page()
        with mock.patch.object(self.lq, "capture", side_effect=sent):
            self.run_step()
        got = self.row(ident)
        self.assertEqual((got["status"], got["tries"]), ("queued", 1))
        used = dict(self.conn.execute("SELECT key, n FROM counters").fetchall())
        self.assertEqual((used.get("fetch", 0), used.get("fetch:liquipedia.net", 0)), (1, 1))

    def test_a_held_key_that_refuses_rejects_the_row_and_the_run_goes_on(self):
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        ident = self.add_page()
        with mock.patch.object(self.lq, "page_address", side_effect=webclient.Refused(self.lq.BAD_ANSWER)):
            self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", self.lq.BAD_ANSWER))
        self.assertEqual(self.calls, [])

    def test_with_no_contact_the_row_is_rejected_and_nothing_is_asked(self):
        def missing(runner=None, cwd=None):
            raise webclient.Refused(self.lq.NO_CONTACT)
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        ident = self.add_page()
        with mock.patch.object(self.lq, "read_contact", missing):
            self.run_step()
        self.assertEqual((self.row(ident)["status"], self.row(ident)["reason"]), ("rejected", self.lq.NO_CONTACT))
        self.assertEqual(self.calls, [])


# ---- the plan `2026-12-25-serve-a-request-from-a-book-whose-fetch-failed`, Increment B: a requested row takes over an owner's empty book

TAKE_BOUND = {"requests_per_day": 10, "request_lookups_per_day": 30, "requests_open": 30}


class TakesOver:
    """What the take-over tests share: an owner's book left by a failed capture, a request linked to a row, and a fake capture that
    fills the book it finds."""

    def owners_empty(self, key, kind="web page", versions=("failed",)):
        from kb import stages
        book = self.store.create_book(title="", kind=kind, auto_filed=False)
        self.ident.register(key[0], key[1], book)
        self.store.append_event(book, "found")
        for how in versions:
            version = self.store.add_version(book)
            if how == "failed":
                stages.mark(self.store, book, version, "fetched", "failed", reason="HTTP 404")
            elif how == "filed":
                stages.mark(self.store, book, version, "fetched", "done")
            elif how == "payload":
                self.store.file_payload(book, version, "original", {"page.html": b"<p>x</p>"}, primary="page.html", tool="test")
                stages.mark(self.store, book, version, "fetched", "failed", reason="stopped")
        return book

    def ask_for(self, row, kind="address", value="http://a.test/p"):
        from kb import agentworks
        ident = agentworks.add(self.index, kind=kind, value=value, reason="cited", project="sc2bot", bound=TAKE_BOUND, now=self.now,
                               admit=lambda address: None)["id"]
        crawlstate.link_work(self.conn, ident, row, made=True)
        return ident

    def fill(self, store_, book):
        """File a page into the book a capture found, as the capture resumes the crawl's own unfinished books."""
        from kb import stages
        version = store_.read_book(book)["current_version"]
        store_.file_payload(book, version, "original", {"page.html": b"<html><body>words</body></html>"}, primary="page.html", tool="test")
        stages.mark(store_, book, version, "fetched", "done")
        return {"status": "filed", "book_id": book, "version_id": version}

    def events(self, book):
        return [e["event"] for e in self.store.read_events(book)]

    def auto(self, book):
        return self.store.read_book(book)["auto_filed"]


class TakeOver(TakesOver, StepCase):
    def setUp(self):
        super().setUp()
        self.dns["a.test"] = [ALL_PUBLIC]

    def owners_failed_capture(self, path="/p"):
        said = capture_url.capture(self.store, self.ident, f"http://a.test{path}", policy=self.build().policy)       # the owner's own capture, which fails (no page there yet)
        self.assertEqual(said["status"], "failed")
        return said["book_id"]

    def test_a_row_of_a_request_by_address_fills_the_owners_empty_book(self):
        book = self.owners_failed_capture()
        self.doc("/p")
        row = self.add("/p", source="request")
        self.ask_for(row)
        books = len(self.store.list_books())
        self.run_step()
        got = self.row(row)
        self.assertEqual((got["status"], got["book_id"]), ("kept", book))
        self.assertEqual(self.events(book), ["found", "crawl_took_empty", "filed", "crawl_found"])
        self.assertEqual((self.auto(book), self.store.read_book(book)["state"]), (True, "active"))
        self.assertEqual(len(self.store.list_books()), books)
        took = next(e for e in self.store.read_events(book) if e["event"] == "crawl_took_empty")
        self.assertEqual((took["candidate"], took["run"]), (row, "run-1"))

    def test_a_row_no_request_names_is_still_refused_as_already_held(self):
        book = self.owners_failed_capture()
        self.doc("/p")
        hits = len(self.srv.hits)
        row = self.add("/p")
        self.run_step()
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", "already held"))
        self.assertEqual((self.events(book), self.auto(book), len(self.srv.hits)), (["found"], False, hits))

    def test_a_capture_that_fails_gives_the_book_back_and_does_not_weed_it(self):
        book = self.owners_failed_capture()
        row = self.add("/p", source="request")                 # still no page there
        self.ask_for(row)
        self.run_step()
        self.assertEqual(self.events(book), ["found", "crawl_took_empty", "crawl_gave_back"])
        self.assertEqual((self.auto(book), self.store.read_book(book)["state"]), (False, "active"))

    def test_a_capture_that_is_refused_gives_the_book_back(self):
        book = self.owners_failed_capture()
        row = self.add("/p", source="request")
        self.ask_for(row)
        with mock.patch.object(capture_url, "capture", side_effect=webclient.Refused("refused: the address is blocked")):
            self.run_step()
        self.assertEqual(self.events(book), ["found", "crawl_took_empty", "crawl_gave_back"])
        self.assertEqual((self.auto(book), self.store.read_book(book)["state"]), (False, "active"))

    def test_a_held_or_duplicate_answer_naming_another_book_gives_back_only_the_taken_one(self):
        book = self.owners_failed_capture()
        other = self.store.create_book(title="Another", kind="web page", auto_filed=True)
        for status in ("duplicate", "held"):
            with self.subTest(status):
                self.conn.execute("DELETE FROM candidates")
                row = self.add("/p", source="request")
                self.ask_for(row, value="http://a.test/p" if status == "duplicate" else "http://a.test/p?held")
                self.conn.execute("UPDATE candidates SET identity_key = ?, address = ? WHERE id = ?", ("http://a.test/p", "http://a.test/p", row))
                before = self.events(other)
                with mock.patch.object(capture_url, "capture", return_value={"status": status, "book_id": other, "version_id": None}):
                    self.run_step()
                self.assertEqual(self.events(book)[-2:], ["crawl_took_empty", "crawl_gave_back"])
                self.assertFalse(self.auto(book))
                self.assertEqual(self.auto(other), True)
                self.assertNotIn("crawl_gave_back", self.events(other))
                self.assertEqual(self.events(other)[:len(before)], before)

    def test_a_death_after_the_take_over_with_no_file_is_given_back_by_the_next_sweep(self):
        book = self.owners_failed_capture()
        row = self.add("/p", source="request")
        self.ask_for(row)
        with mock.patch.object(capture_url, "capture", side_effect=Boom()):
            with self.assertRaises(Boom):
                self.run_step()
        self.assertEqual((self.auto(book), self.events(book)[-1]), (True, "crawl_took_empty"))
        self.run_step()
        self.assertEqual((self.auto(book), self.events(book)[-1], self.store.read_book(book)["state"]), (False, "crawl_gave_back", "active"))

    def test_a_death_after_the_file_is_filed_leaves_the_book_the_crawls_for_the_retry(self):
        book = self.owners_failed_capture()
        row = self.add("/p", source="request")
        self.ask_for(row)

        def filed_then_dies(store_, ident, address, **kw):
            self.fill(store_, book)
            raise Boom()
        with mock.patch.object(capture_url, "capture", side_effect=filed_then_dies):
            with self.assertRaises(Boom):
                self.run_step()
        self.run_step()
        self.assertEqual((self.auto(book), self.store.read_book(book)["state"]), (True, "active"))
        self.assertNotIn("crawl_gave_back", self.events(book))
        self.assertNotIn("capture_failed", self.events(book))

    def test_a_stop_between_the_two_writes_of_a_give_back_is_finished_by_the_sweep_and_the_book_is_not_weeded(self):
        book = self.owners_failed_capture()
        self.store.append_event(book, "crawl_took_empty", candidate=1, run="run-0")
        self.store.take_empty(book)
        self.store.append_event(book, "crawl_gave_back", candidate=1, run="run-0")      # the event was written, the mark not
        self.run_step()
        self.assertEqual((self.auto(book), self.store.read_book(book)["state"]), (False, "active"))
        self.assertNotIn("capture_failed", self.events(book))
        self.assertEqual(self.events(book).count("crawl_gave_back"), 1)

    def test_a_taken_book_a_capture_made_a_duplicate_before_a_stop_is_given_back(self):
        from kb import stages
        for state in ("duplicate", "active"):
            with self.subTest(state):
                book = self.owners_empty(("url", f"http://a.test/{state}"))
                self.store.append_event(book, "crawl_took_empty", candidate=1, run="run-0")
                self.store.take_empty(book)
                version = self.store.read_book(book)["current_version"]
                with open(self.store.stages_file(book, version)) as f:
                    state_file = json.load(f)
                state_file["stages"]["fetched"].update(status="skipped", reason="the page is held by another book")    # as a sighting marks it
                with open(self.store.stages_file(book, version), "w") as f:
                    json.dump(state_file, f)
                if state == "duplicate":
                    self.store.set_state(book, "duplicate")
                self.run_step()
                self.assertFalse(self.auto(book))
                self.assertEqual(self.store.read_book(book)["state"], state)
                self.assertEqual(self.events(book)[-1], "crawl_gave_back")

    def test_books_that_hold_a_file_or_may_be_in_use_are_not_taken(self):
        for versions in (("payload",), ("filed", "failed"), ("pending",)):
            with self.subTest(versions):
                self.conn.execute("DELETE FROM candidates")
                path = "/" + "-".join(versions)
                book = self.owners_empty(("url", f"http://a.test{path}"), versions=versions)
                self.doc(path)
                row = self.add(path, source="request")
                self.ask_for(row, value=f"http://a.test{path}")
                self.run_step()
                self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", "already held"))
                self.assertEqual((self.events(book), self.auto(book)), (["found"], False))

    def test_a_book_with_a_crawl_found_is_not_taken(self):
        book = self.owners_empty(("url", "http://a.test/p"))
        self.store.append_event(book, "crawl_found", candidate=999, source="openalex", found_from=None, topic=None, run="run-0", plan_digest=DIGEST)
        self.doc("/p")
        row = self.add("/p", source="request")
        self.ask_for(row)
        self.run_step()
        self.assertEqual(self.row(row)["reason"], "already held")
        self.assertFalse(self.auto(book))
        self.assertNotIn("crawl_took_empty", self.events(book))

    def test_an_openalex_copy_of_a_doi_request_does_not_take_the_book(self):
        self.plan.update(pdf_max_mb=5)                  # a copy of a work is taken as a PDF only: with PDF files on, it reaches the gate of the owner's book
        book = self.owners_failed_capture()
        self.doc("/p")
        row = self.add("/p")
        self.ask_for(row, kind="doi", value="10.1609/aiide.v11i1.12780")
        self.run_step(rss_reader=readable)
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", "already held"))
        self.assertEqual((self.events(book), self.auto(book)), (["found"], False))


class TakeOverBeforeTheCapture(TakesOver, LiquipediaRows):
    """A row the step ends before any capture takes nothing over; a Liquipedia row fills the book by the held key."""

    def owners_page(self):
        return self.owners_empty(("url", LQ_ADDRESS))

    def test_a_row_ended_before_the_capture_takes_nothing(self):
        book = self.owners_page()
        row = self.add_page()
        self.ask_for(row, value=LQ_ADDRESS)
        self.run_step()                                 # the plan does not name the fetcher: rejected before any capture
        self.assertEqual(self.events(book), ["found"])
        self.assertFalse(self.auto(book))
        self.assertEqual(self.calls, [])

    def test_a_liquipedia_row_fills_the_owners_empty_page(self):
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        book = self.owners_page()
        row = self.add_page()
        self.ask_for(row, value=LQ_ADDRESS)
        seen = []

        def capture(store_, ident, address, claim_, **kw):
            seen.append(store_.read_book(book)["auto_filed"])
            return self.fill(store_, book)
        with mock.patch.object(self.lq, "capture", capture):
            self.run_step()
        self.assertEqual(seen, [True])
        self.assertEqual((self.row(row)["status"], self.row(row)["book_id"]), ("kept", book))
        self.assertEqual(self.events(book), ["found", "crawl_took_empty", "crawl_found"])

    def test_a_held_key_naming_another_owners_book_takes_nothing(self):
        self.plan = dict(self.plan, fetchers=["liquipedia-api"])
        book = self.owners_page()
        other = self.store.create_book(title="Owner's", kind="web page", auto_filed=False)
        row = self.add_page()
        self.ask_for(row, value=LQ_ADDRESS)
        import dataclasses
        from kb import fetchers
        self.ident.register("url", "https://liquipedia.net/starcraft2/Other", other)
        keyed = [dataclasses.replace(f, held_key=lambda claim: ("url", "https://liquipedia.net/starcraft2/Other")) if f.name == "liquipedia-api" else f
                 for f in fetchers.registry()]
        self.run_step(registry=keyed)
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", "already held"))
        self.assertEqual((self.events(book), self.auto(book), self.auto(other)), (["found"], False, False))


class TakeOverPapers(TakesOver, ArxivPapers):
    def test_the_row_of_an_arxiv_request_fills_the_owners_empty_paper(self):
        book = self.owners_empty(("arxiv", "2101.00001"), kind="preprint")
        row = self.add("/abs/2101.00001", host="arxiv.org", source="arxiv")
        self.conn.execute("UPDATE candidates SET identity_key = 'arxiv:2101.00001' WHERE id = ?", (row,))
        self.ask_for(row, kind="arxiv", value="2101.00001")
        seen = []

        def capture(library_, ident, arxiv_id, **kw):
            seen.append(library_.read_book(book)["auto_filed"])
            return self.fill(library_, book)
        self.run_step(capture_paper=capture, rss_reader=readable)
        self.assertEqual(seen, [True])
        self.assertEqual((self.row(row)["status"], self.row(row)["book_id"]), ("kept", book))
        self.assertIn("crawl_took_empty", self.events(book))

    def test_a_doi_of_an_arxiv_paper_is_a_request_by_arxiv_id(self):
        book = self.owners_empty(("arxiv", "2101.00001"), kind="preprint")
        row = self.add("/abs/2101.00001", host="arxiv.org", source="arxiv")
        self.conn.execute("UPDATE candidates SET identity_key = 'arxiv:2101.00001' WHERE id = ?", (row,))
        self.ask_for(row, kind="doi", value="10.48550/arXiv.2101.00001")
        self.run_step(capture_paper=lambda library_, ident, arxiv_id, **kw: self.fill(library_, book), rss_reader=readable)
        self.assertEqual((self.row(row)["status"], self.row(row)["book_id"]), ("kept", book))


class TakeOverRepositories(TakesOver, Repositories):
    def test_a_requested_repository_root_fills_the_owners_empty_repository_book(self):
        book = self.owners_empty(("url", "https://github.com/owner/repo"), kind="repository")
        self.serve()
        row = self.add_repo()
        self.ask_for(row, value="https://github.com/Owner/Repo")
        self.go()
        got = self.row(row)
        self.assertEqual((got["status"], got["book_id"]), ("kept", book), got)
        self.assertIn("crawl_took_empty", self.events(book))
        self.assertTrue(self.auto(book))

    def test_a_repository_fetch_on_an_owners_empty_web_page_book_answers_duplicate_and_gives_it_back(self):
        book = self.owners_empty(("url", "https://github.com/owner/repo"), kind="web page")
        self.serve()
        row = self.add_repo()
        self.ask_for(row, value="https://github.com/Owner/Repo")
        self.go()
        self.assertEqual((self.row(row)["status"], self.row(row)["reason"]), ("rejected", "already held"))
        self.assertEqual(self.events(book), ["found", "crawl_took_empty", "crawl_gave_back"])
        self.assertEqual((self.auto(book), self.store.read_book(book)["state"]), (False, "active"))


for _taker, _base in ((TakeOverBeforeTheCapture, LiquipediaRows), (TakeOverPapers, ArxivPapers), (TakeOverRepositories, Repositories)):
    for _name in [n for n in dir(_base) if n.startswith("test") and n not in vars(_taker)]:
        setattr(_taker, _name, None)        # the base's own tests run once, in the base


class Titles(StepCase):
    """The fetch step gives a paper the crawl filed with no title the title a refill pass found for its work (plan `2026-12-28-fill-in-the-titles-of-crawled-papers-from-openalex`, Increment B)."""

    class Unwritable:
        """The library, except that the title of the books named cannot be written."""

        def __init__(self, real, broken):
            self.real, self.broken = real, broken

        def set_metadata(self, book_id, /, **fields):
            if book_id in self.broken:
                raise KbError("the book cannot be written")
            return self.real.set_metadata(book_id, **fields)

        def __getattr__(self, name):
            return getattr(self.real, name)

    def paper(self, title="", kind="paper", auto_filed=True, state="active"):
        book = self.store.create_book(title=title, kind=kind, auto_filed=auto_filed)
        self.store.append_event(book, "crawl_found", candidate=1, source="openalex", run="run-0")
        if state != "active":
            self.store.set_state(book, state)
        return book

    def kept(self, number, book, title=None):
        self.rows_added += 1
        address = f"https://repo.example.org/{self.rows_added}.pdf"
        self.conn.execute("INSERT INTO candidates(identity_key, address, source, source_id, domain, status, book_id, added, updated) VALUES (?,?,?,?,?,?,?,?,?)",
                          (address, address, "openalex", f"openalex:{number}", "example.org", "kept", book, "2026-11-10T10:00:00Z", "2026-11-10T10:00:00Z"))
        ident = self.conn.execute("SELECT max(id) FROM candidates").fetchone()[0]
        crawlstate.record_titles(self.conn, {number: (title, [ident])})
        return ident

    def title(self, book):
        return self.store.read_book(book)["title"]

    def test_the_title_of_its_row_is_given_to_the_book_and_the_work_is_settled(self):
        book = self.paper()
        self.kept("W1", book, "The found title")
        before = {k: v for k, v in self.store.read_book(book).items() if k != "title"}
        self.run_step()
        self.assertEqual(self.title(book), "The found title")
        self.assertEqual({k: v for k, v in self.store.read_book(book).items() if k != "title"}, before)
        self.assertEqual(self.names(book), ["crawl_found"])
        self.assertEqual(crawlstate.titles_due(self.conn, 10), [])

    def test_a_book_that_has_a_title_or_is_not_such_a_paper_keeps_what_it_has_and_the_work_is_settled(self):
        books = {"titled": self.paper(title="Its own"), "page": self.paper(kind="web page"), "owner": self.paper(auto_filed=False),
                 "weeded": self.paper(state="weeded")}
        for n, book in enumerate(books.values(), 1):
            self.kept(f"W{n}", book, "New")
        self.run_step()
        self.assertEqual(self.title(books["titled"]), "Its own")
        for name in ("page", "owner", "weeded"):
            with self.subTest(name):
                self.assertEqual(self.title(books[name]), "")
        self.assertEqual(crawlstate.titles_due(self.conn, 10), [])

    def test_a_work_with_no_title_found_is_settled_and_its_book_left(self):
        book = self.paper()
        self.kept("W1", book, None)
        self.run_step()
        self.assertEqual(self.title(book), "")
        self.assertEqual(crawlstate.titles_due(self.conn, 10), [])

    def test_a_book_that_cannot_be_written_is_tried_three_times_then_settled_and_a_later_work_is_reached(self):
        stuck, later = self.paper(), self.paper()
        self.kept("W1", stuck, "Stuck")
        self.kept("W2", later, "Later")
        wrapped = lambda: self.Unwritable(store.Store.open(), {stuck})
        self.run_step(open_store=wrapped)
        self.assertEqual(self.title(later), "Later")
        self.assertEqual(crawlstate.titles_due(self.conn, 10), ["W1"])
        self.run_step(open_store=wrapped)
        self.assertEqual(crawlstate.titles_due(self.conn, 10), ["W1"])
        self.run_step(open_store=wrapped)
        self.assertEqual(crawlstate.titles_due(self.conn, 10), [])
        self.assertEqual(self.title(stuck), "")
        self.assertEqual(self.counters()[("permanent", "title_tries:W1")], 3)

    def test_at_most_a_hundred_works_a_step(self):
        for n in range(1, 103):
            self.kept(f"W{n}", self.paper(), f"T{n}")
        self.run_step()
        self.assertEqual(crawlstate.titles_due(self.conn, 10), ["W101", "W102"])


def agenttopics_listed(reason):
    from kb import agenttopics
    return agenttopics.listed_reason(reason)


class LookupFailuresOfARequestByAddress(StepCase):
    """The plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment C: only a definite answer ends a request by
    address. An ending answer (a name that does not exist, or one that resolves only to addresses that are not fetched) ends it at its
    second try in a row with the control lookup succeeding; a lookup failure while the control fails gives its try back."""

    def setUp(self):
        super().setUp()
        self.plan.update(retries=1, requests_per_day=100)          # many tries of requested rows in one day
        self.control = True
        self.controls = 0

        def control(timeout):
            self.controls += 1
            return self.control
        patcher = mock.patch.object(crawlfetch, "control_lookup", control)
        patcher.start()
        self.addCleanup(patcher.stop)

    def request(self, host="a.test"):
        from kb import agentworks
        row = self.add("/p", host=host, source="request")
        ident = agentworks.add(self.index, kind="address", value=f"http://{host}/p", reason="cited", project="sc2bot", bound=TAKE_BOUND, now=self.now,
                               admit=lambda address: None)["id"]
        crawlstate.link_work(self.conn, ident, row, made=True)
        return row

    def fails(self, error):
        def get(*a, **k):
            raise error
        return mock.patch.object(webclient, "get", get)

    def tries(self, row, error, n=1):
        for _ in range(n):
            self.conn.execute("UPDATE candidates SET next_try = NULL WHERE id = ?", (row,))
            with self.fails(error):
                self.run_step()
        got = self.row(row)
        return got["status"], got["reason"], got["tries"]

    MISSING = FetchError(capture_url.NO_SUCH_NAME + ": a.test")
    PRIVATE = webclient.PrivateAnswer("a.test is a private or local address (10.0.0.5)")
    RESOLVER = FetchError("cannot resolve a.test: try again")
    LOOKUP_SLOW = FetchError(capture_url.LOOKUP_TIMED_OUT)
    SLOW = FetchError("timed out")

    def test_the_new_texts_are_marks_on_the_outcome_and_store_the_reasons_of_today(self):
        # no new text joins `REASONS`: the agents' helper keeps a copy of it
        for error, stored, ending in ((self.MISSING, ("failed", crawlfetch.RESOLVE, True), True), (self.RESOLVER, ("failed", crawlfetch.RESOLVE, True), False),
                                      (self.LOOKUP_SLOW, ("failed", crawlfetch.TIMED_OUT, True), False), (self.PRIVATE, ("blocked", crawlfetch.NOT_ALLOWED, False), True)):
            with self.subTest(error=str(error)):
                out = crawlfetch.classify(error)
                self.assertEqual((out[:3], out.ending, out.lookup), (stored, ending, True))
        for error in (self.SLOW, webclient.Refused("refused: the owner blocks this host"), FetchError("cannot connect to a.test: refused")):
            out = crawlfetch.classify(error)
            self.assertEqual((out.ending, out.lookup), (False, False), str(error))
        self.assertNotIn(crawlfetch.ENDING_ANSWER, crawlfetch.REASONS)
        self.assertEqual(agenttopics_listed(crawlfetch.ENDING_ANSWER), "another reason")

    def test_a_row_of_the_crawls_own_retries_a_name_that_does_not_exist(self):
        self.plan.update(retries=3)
        row = self.add("/p")
        self.assertEqual(self.tries(row, self.MISSING), ("queued", crawlfetch.RESOLVE, 1))
        self.assertEqual(self.controls, 0)                      # the control is made only for a request by address

    def test_a_first_ending_answer_gives_its_try_back_and_the_second_ends_the_row(self):
        row = self.request()
        self.assertEqual(self.tries(row, self.MISSING), ("queued", crawlfetch.ENDING_ANSWER, 0))
        self.assertEqual(self.tries(row, self.MISSING), ("rejected", crawlfetch.ENDING_ANSWER, 1))

    def test_another_result_between_two_ending_answers_starts_the_count_again(self):
        self.plan.update(retries=3)
        row = self.request()
        self.tries(row, self.MISSING)
        self.assertEqual(self.tries(row, self.RESOLVER)[0], "queued")
        self.assertEqual(self.tries(row, self.MISSING), ("queued", crawlfetch.ENDING_ANSWER, 1))
        self.assertEqual(self.tries(row, self.MISSING)[0], "rejected")

    def test_with_the_control_failing_no_lookup_failure_ends_a_request(self):
        self.control = False
        for error in (self.MISSING, self.PRIVATE, self.RESOLVER, self.LOOKUP_SLOW):
            with self.subTest(error=str(error)):
                row = self.request(f"h{self.rows_added}.test")
                status, reason, tries = self.tries(row, error, n=10)
                self.assertEqual((status, tries), ("queued", 0))
                self.assertNotEqual(reason, crawlfetch.ENDING_ANSWER)

    def test_an_outage_between_two_ending_answers_starts_the_count_again(self):
        row = self.request()
        self.tries(row, self.MISSING)
        self.control = False
        self.tries(row, self.MISSING)
        self.control = True
        self.assertEqual(self.tries(row, self.MISSING), ("queued", crawlfetch.ENDING_ANSWER, 0))

    def test_a_resolver_failure_or_a_slow_lookup_with_the_control_succeeding_counts(self):
        self.plan.update(retries=2)
        for error, reason in ((self.RESOLVER, crawlfetch.RESOLVE), (self.LOOKUP_SLOW, crawlfetch.TIMED_OUT)):
            with self.subTest(reason=reason):
                row = self.request(f"h{self.rows_added}.test")
                self.assertEqual(self.tries(row, error), ("queued", reason, 1))
                status, said, tries = self.tries(row, error)
                self.assertEqual((status, tries), ("failed", 2))
                self.assertIn(reason, said)

    def test_a_timeout_of_the_connection_counts_whatever_the_control_says(self):
        for control in (True, False):
            with self.subTest(control=control):
                self.control = control
                row = self.request(f"h{self.rows_added}.test")
                status, _said, tries = self.tries(row, self.SLOW)
                self.assertEqual((status, tries), ("failed", 1))

    def test_the_control_is_made_once_a_batch(self):
        rows = [self.request(f"h{n}.test") for n in range(3)]
        with self.fails(self.MISSING):
            self.run_step()
        self.assertEqual(self.controls, 1)
        self.assertEqual({self.row(r)["status"] for r in rows}, {"queued"})

    def test_a_private_name_and_a_missing_name_follow_the_same_steps(self):
        # finding 4 of the 2026-12-24 security review stays closed: one listing cannot tell whether an internal name exists
        for controls in ((True, True), (False, False), (True, False, True, True), (False, True, True)):
            seen = []
            for error in (self.MISSING, self.PRIVATE):
                row = self.request(f"h{self.rows_added}.test")
                steps = []
                for control in controls:
                    self.control = control
                    steps.append(self.tries(row, error))
                seen.append(steps)
            with self.subTest(controls=controls):
                self.assertEqual(seen[0], seen[1])

    def test_the_control_asks_the_resolver_for_a_known_public_name(self):
        asked = []

        def resolve(host, port, allow_private):
            asked.append((host, port, allow_private))
            return ["93.184.216.71"]
        with mock.patch.object(capture_url, "resolve_checked", resolve):
            self.assertTrue(crawlfetch.__dict__["_control_lookup"](1))
        self.assertEqual(asked, [(crawlfetch.CONTROL_HOST, 443, False)])
        with mock.patch.object(capture_url, "resolve_checked", side_effect=FetchError("cannot resolve arxiv.org: x")):
            self.assertFalse(crawlfetch.__dict__["_control_lookup"](1))


if __name__ == "__main__":
    unittest.main()
