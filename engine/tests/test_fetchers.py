"""The list of fetchers (the plan `2026-12-24-choose-how-to-fetch-an-address-from-one-list-of-fetchers`, Increment A): the order, what each fetcher claims and declares,
the held hosts, the contacts, the limits and the overrides. No test makes a request.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_fetchers`."""
import socket
import unittest
from collections import namedtuple
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)

from kb import capture_arxiv, capture_repo, capture_url, fetchers, webclient
from kb.fetchers import arxiv, github_repo, liquipedia, web

Limits = namedtuple("Limits", "max_bytes timeout total_timeout pdf_bytes text_bytes repo_bytes page_bytes")
ON = Limits(20_000_000, 10.0, 30.0, 40_000_000, 1_000_000, 50_000_000, capture_url.MAX_BYTES)
OFF = Limits(20_000_000, 10.0, 30.0, None, None, None, capture_url.MAX_BYTES)


def site(name="site", hosts=("held.example",), claims=True, contacts=None, prepare=None):
    """A test fetcher that holds `hosts` exclusively."""
    return fetchers.Fetcher(name=name, claim=(lambda a: a) if claims else (lambda a: None), call=lambda *a, **k: {"status": "filed"},
                            exclusive_hosts=hosts, contacts=contacts, prepare=prepare or (lambda limits, row, pdf_only: {}))


class RegistryTest(unittest.TestCase):
    def test_order(self):
        self.assertEqual([f.name for f in fetchers.registry()], ["arxiv", "github-repo", "liquipedia-api", "web"])
        self.assertEqual([f.general for f in fetchers.registry()], [False, False, False, True])

    def test_declarations(self):
        a, g, lq, w = fetchers.registry()
        self.assertEqual((lq.exclusive_hosts, lq.contacts, lq.kinds, lq.types), (("liquipedia.net",), ("liquipedia.net",), ("web page",), ("application/json",)))
        self.assertEqual(lq.limits, fetchers.Limits(max_bytes=liquipedia.MAX_BYTES, gap=liquipedia.GAP_S))
        self.assertTrue(lq.named_only)
        self.assertIn("git", lq.needs)
        self.assertTrue(lq.crawl_note)
        self.assertEqual((a.exclusive_hosts, g.exclusive_hosts, w.exclusive_hosts), ((), (), ()))
        self.assertEqual((a.contacts, g.contacts, w.contacts), (None, None, None))
        self.assertEqual((a.needs, g.needs, w.needs), (None, None, None))
        self.assertEqual(a.limits, fetchers.Limits(max_bytes=capture_arxiv.PDF_MAX_BYTES))
        self.assertEqual((g.limits, w.limits), (fetchers.Limits(), fetchers.Limits()))
        self.assertEqual((a.duplicate_requested, g.duplicate_requested, w.duplicate_requested), (True, False, True))
        self.assertEqual((a.kinds, g.kinds, w.kinds), (("preprint",), ("repository",), ("web page", "paper", "text")))

    def test_types_equal_those_the_captures_set(self):
        a, g, _lq, w = fetchers.registry()
        self.assertEqual(set(a.types), set(capture_arxiv.METADATA_TYPES) | {"application/pdf"})
        self.assertEqual(set(g.types), set(webclient.ARCHIVE_TYPES))
        self.assertEqual(set(w.types), set(capture_url.PAGE_TYPES) | set(capture_url.TEXT_TYPES) | {"application/pdf"})

    def test_reasons(self):
        texts = {r.text: r.reason for r in fetchers.reasons()}
        self.assertEqual(texts[capture_repo.NOT_PINNED], github_repo.NO_COMMIT)
        self.assertEqual(texts[capture_repo.NOT_ARCHIVE], github_repo.NOT_ARCHIVE)
        for own in (fetchers.HELD, fetchers.OFF_CONTACTS, fetchers.UNREADABLE):
            self.assertIn(own, texts)

    def test_names_are_unique_and_held_hosts_do_not_overlap(self):
        reg = fetchers.registry()
        self.assertEqual(len({f.name for f in reg}), len(reg))
        held = [(f.name, h) for f in reg for h in fetchers._declared(f.exclusive_hosts)]
        for name, host in held:
            for other, over in held:
                if other != name:
                    self.assertFalse(host == over or host.endswith("." + over), (name, host, other, over))

    def test_a_declared_host_with_no_canonical_form_fails_closed(self):
        bad = site(hosts=("bad%2ehost",))
        with self.assertRaises(fetchers.KbError):
            fetchers.holder("bad.host", (bad, web.FETCHER))
        self.assertEqual(fetchers.refusal(web.FETCHER, "https://bad.host/", (bad, web.FETCHER)), fetchers.UNREADABLE)

    def test_by_name(self):
        self.assertIs(fetchers.by_name("web"), web.FETCHER)
        with self.assertRaises(fetchers.KbError):
            fetchers.by_name("nothing")


class ClaimTest(unittest.TestCase):
    def chosen(self, address, limits=ON, pdf_only=False, registry=None):
        f, claim, _ = fetchers.choose(address, lambda f, c: f.prepare(limits, {}, pdf_only), registry)
        return f.name if f else None, claim

    def test_what_each_claims(self):
        self.assertEqual(self.chosen("https://arxiv.org/abs/2101.00001v2"), ("arxiv", "2101.00001"))
        self.assertEqual(self.chosen("https://arxiv.org/pdf/2101.00001.pdf"), ("arxiv", "2101.00001"))
        self.assertEqual(self.chosen("https://arxiv.org/abs/cs/0112017"), ("arxiv", "cs/0112017"))
        self.assertEqual(self.chosen("https://github.com/owner/repo"), ("github-repo", ("owner", "repo")))
        self.assertEqual(self.chosen("https://github.com/owner/repo/blob/main/README.md")[0], "web")
        self.assertEqual(self.chosen("https://github.com/settings/profile")[0], "web")
        self.assertEqual(self.chosen("https://example.org/a/page?p=1"), ("web", "https://example.org/a/page?p=1"))
        self.assertEqual(self.chosen("http://example.org/x"), ("web", "http://example.org/x"))
        for address in ("https://github.com/owner/repo/blob/main/README.md", "https://github.com/settings/profile", "https://example.org/"):
            self.assertIsNone(github_repo.FETCHER.claim(address), address)
        self.assertIsNone(arxiv.FETCHER.claim("https://example.org/abs/2101.00001"))

    def test_arxiv_claims_a_paper_on_its_mirror_hosts(self):
        # plan `2026-12-30-fix-the-crawls-handling-of-requests-in-one-approval`, increment B
        for address in ("https://xxx.lanl.gov/abs/2101.00001", "https://lanl.arxiv.org/pdf/2101.00001v2", "https://de.arxiv.org/abs/2101.00001"):
            self.assertEqual(self.chosen(address), ("arxiv", "2101.00001"), address)
        self.assertEqual(self.chosen("https://notarxiv.org/abs/2101.00001")[0], "web")

    def test_the_version_an_address_names_is_read_only_by_named_version(self):
        self.assertEqual(arxiv.named_version("https://arxiv.org/abs/2101.00001v2"), "2101.00001v2")
        self.assertEqual(arxiv.named_version("https://de.arxiv.org/pdf/2101.00001v1.pdf"), "2101.00001v1")
        for address in ("https://arxiv.org/abs/2101.00001", "https://arxiv.org/abs/2101.00001?v=2", "https://example.org/abs/2101.00001v2",
                        "https://arxiv.org/abs/2101.00001v0", "https://arxiv.org/list/cs.AI/recent"):
            self.assertIsNone(arxiv.named_version(address), address)

    def test_a_claim_makes_no_request(self):
        with mock.patch.object(socket, "getaddrinfo", side_effect=AssertionError("a request")), mock.patch.object(socket, "create_connection", side_effect=AssertionError("a request")):
            for address in ("https://arxiv.org/abs/2101.00001", "https://github.com/owner/repo", "https://example.org/"):
                for f in fetchers.registry():
                    f.claim(address)

    def test_an_off_fetcher_passes_the_address_on(self):
        self.assertEqual(self.chosen("https://github.com/owner/repo", limits=OFF)[0], "web")
        self.assertEqual(self.chosen("https://github.com/owner/repo", pdf_only=True)[0], "web")

    def test_arxiv_with_no_pdf_limit_rejects(self):
        f, _, prepared = fetchers.choose("https://arxiv.org/abs/2101.00001", lambda f, c: f.prepare(OFF, {}, False))
        self.assertEqual((f.name, prepared), ("arxiv", fetchers.Rejected(fetchers.PDF_OFF)))

    def test_a_held_host_goes_only_to_its_holder(self):
        reg = (arxiv.FETCHER, site(hosts=("github.com",)), github_repo.FETCHER, web.FETCHER)
        self.assertEqual(self.chosen("https://github.com/owner/repo", registry=reg)[0], "site")      # not github-repo, which is asked first
        later = (arxiv.FETCHER, github_repo.FETCHER, web.FETCHER, site(hosts=("github.com",)))
        self.assertEqual(self.chosen("https://github.com/owner/repo", registry=later)[0], "site")

    def test_a_held_host_its_holder_does_not_take_is_refused(self):
        for held in (site(claims=False), site(prepare=lambda limits, row, pdf_only: fetchers.PASS)):
            reg = (arxiv.FETCHER, held, web.FETCHER)
            ask = lambda f, c: f.prepare(ON, {}, False)        # noqa: E731
            self.assertEqual(fetchers.choose("https://held.example/x", ask, reg), (None, None, fetchers.Rejected(fetchers.HELD)))
            self.assertEqual(fetchers.choose("https://www.held.example/x", ask, reg)[2], fetchers.Rejected(fetchers.HELD))


class HeldHostTest(unittest.TestCase):
    reg = (site(hosts=("held.example", "bücher.example")), web.FETCHER)

    def test_holder_in_canonical_form(self):
        for host in ("held.example", "HELD.Example", "held.example.", "a.b.held.example", "xn--bcher-kva.example", "BÜCHER.example", "bücher.example."):
            self.assertEqual(fetchers.holder(host, self.reg).name, "site", host)
        for host in ("example", "notheld.example", "held.example.org"):
            self.assertIsNone(fetchers.holder(host, self.reg), host)

    def test_an_unreadable_host_fails_closed(self):
        for host in ("", None, "a b", "bad..label", "-x-.example"):
            with self.assertRaises(fetchers.KbError):
                fetchers.holder(host, self.reg)
        check = fetchers.hop_check(web.FETCHER, None, self.reg)
        self.assertEqual(check("https://bad..label/"), fetchers.UNREADABLE)

    def test_with_nothing_guarded_a_host_is_not_read(self):
        check = fetchers.hop_check(web.FETCHER, None, (arxiv.FETCHER, github_repo.FETCHER, web.FETCHER))
        for address in ("http://my_host.example/", "http://127.1/", "https://bad..label/"):
            self.assertIsNone(check(address), address)

    def test_hop_check(self):
        seen = []
        base = lambda address: seen.append(address) or None       # noqa: E731
        other = fetchers.hop_check(web.FETCHER, base, self.reg)
        for address in ("https://held.example/x", "https://HELD.example./x", "https://xn--bcher-kva.example/", "https://bücher.example/"):
            self.assertEqual(other(address), fetchers.HELD, address)
        self.assertEqual(seen, [])                                                   # refused before the caller's check is asked
        self.assertIsNone(other("https://free.example/"))
        self.assertEqual(seen, ["https://free.example/"])
        own = fetchers.hop_check(self.reg[0], base, self.reg)
        self.assertIsNone(own("https://held.example/x"))
        self.assertEqual(fetchers.hop_check(web.FETCHER, lambda a: "the caller says no", self.reg)("https://free.example/"), "the caller says no")


class ContactsAndLimitsTest(unittest.TestCase):
    def test_contacts(self):
        f = site(name="api", hosts=(), contacts=("api.example",))
        check = fetchers.hop_check(f, None, (f, web.FETCHER))
        self.assertIsNone(check("https://api.example/x"))
        self.assertEqual(check("https://eu.api.example/x"), fetchers.OFF_CONTACTS)         # exact hosts only
        self.assertIsNone(check("https://API.example./x"))
        self.assertEqual(check("https://elsewhere.example/x"), fetchers.OFF_CONTACTS)

    def fetcher(self, **limits):
        return fetchers.Fetcher(name="t", claim=lambda a: a, call=None, limits=fetchers.Limits(**limits), types=("text/html", "application/pdf"))

    def policy(self):
        return webclient.Policy(gap=2.0, jitter=1.0, types=("text/html", "text/plain", "application/pdf"), site_gaps={"arxiv.org": (3.0, 1.0)})

    def test_the_tighter_limit_wins(self):
        policy, kw = self.policy(), {"max_bytes": 100, "timeout": 10.0, "total_timeout": 30.0}
        gaps = policy.site_gaps
        fetchers.apply_limits(self.fetcher(max_bytes=50, timeout=20.0, total_timeout=5.0, gap=2.5), policy, kw)
        self.assertEqual(kw, {"max_bytes": 50, "timeout": 10.0, "total_timeout": 5.0})
        self.assertEqual((policy.gap, policy.site_gaps), (2.5, {"arxiv.org": (3.0, 1.0)}))
        self.assertIsNot(policy.site_gaps, gaps)
        fetchers.apply_limits(self.fetcher(gap=4.0), policy, kw)
        self.assertEqual(policy.site_gaps, {"arxiv.org": (4.0, 1.0)})

    def test_a_fetchers_gap_raises_the_gaps_by_host_too(self):
        # Increment D of the 2026-12-30 plan: a gap by host is asked before the gap by site, so it is raised as that one is
        policy = webclient.Policy(gap=2.0, jitter=1.0, types=("text/html",), host_gaps=webclient.arxiv_host_gaps(3.0, 1.0))
        shared = policy.host_gaps
        fetchers.apply_limits(self.fetcher(gap=4.0), policy, {})
        self.assertEqual(policy.host_gaps, webclient.arxiv_host_gaps(4.0, 1.0))
        self.assertIsNot(policy.host_gaps, shared)
        self.assertEqual(shared, webclient.arxiv_host_gaps(3.0, 1.0))               # replaced, not changed

    def test_a_caller_with_no_limit_takes_the_fetchers(self):
        kw = {"timeout": None}
        fetchers.apply_limits(self.fetcher(max_bytes=50, timeout=5.0), None, kw)
        self.assertEqual(kw, {"max_bytes": 50, "timeout": 5.0})

    def test_types_are_cut_with_no_policy_too(self):
        kw = {"types": ("text/html", "text/plain")}
        fetchers.apply_limits(self.fetcher(), None, kw)
        self.assertEqual(kw["types"], ("text/html",))

    def test_none_changes_nothing(self):
        policy, kw = self.policy(), {"max_bytes": 100, "timeout": 10.0, "total_timeout": 30.0}
        fetchers.apply_limits(self.fetcher(), policy, kw)
        self.assertEqual(kw, {"max_bytes": 100, "timeout": 10.0, "total_timeout": 30.0})
        self.assertEqual((policy.gap, policy.site_gaps), (2.0, {"arxiv.org": (3.0, 1.0)}))

    def test_types_are_cut_to_the_declared(self):
        policy, kw = self.policy(), {"types": None}
        fetchers.apply_limits(self.fetcher(), policy, kw)
        self.assertEqual((policy.types, kw["types"]), (("text/html", "application/pdf"), ("text/html", "application/pdf")))
        policy, kw = self.policy(), {"types": ("application/pdf",)}
        fetchers.apply_limits(self.fetcher(), policy, kw)
        self.assertEqual((policy.types, kw["types"]), (("application/pdf",), ("application/pdf",)))
        policy, kw = self.policy(), {}
        fetchers.apply_limits(self.fetcher(), policy, kw)
        self.assertEqual((policy.types, kw), (("text/html", "application/pdf"), {}))

    def test_arxiv_size_is_its_own_cap(self):
        kw = arxiv.FETCHER.prepare(ON._replace(pdf_bytes=capture_arxiv.PDF_MAX_BYTES * 2), {}, False)
        fetchers.apply_limits(arxiv.FETCHER, None, kw)
        self.assertEqual(kw["max_bytes"], capture_arxiv.PDF_MAX_BYTES)


class PrepareTest(unittest.TestCase):
    def test_web_arguments(self):
        self.assertEqual(web.FETCHER.prepare(OFF, {"title": "T"}, False), {"max_bytes": 20_000_000, "timeout": 10.0, "total_timeout": 30.0, "types": None})
        self.assertEqual(web.FETCHER.prepare(ON, {"title": "T"}, True),
                         {"max_bytes": 20_000_000, "timeout": 10.0, "total_timeout": 30.0, "types": ("application/pdf",), "pdf_max_bytes": 40_000_000,
                          "page_max_bytes": capture_url.MAX_BYTES, "title": "T", "text_max_bytes": 1_000_000})
        self.assertNotIn("title", web.FETCHER.prepare(ON, {"title": b"blob"}, False))

    def test_repository_arguments(self):
        self.assertEqual(github_repo.FETCHER.prepare(ON, {}, False), {"max_bytes": 50_000_000, "timeout": 10.0, "total_timeout": 30.0})
        self.assertIs(github_repo.FETCHER.prepare(OFF, {}, False), fetchers.PASS)


class OverrideTest(unittest.TestCase):
    def test_an_override_is_called(self):
        calls = []
        out = web.FETCHER.capture("store", "ident", "https://example.org/", "https://example.org/", override=lambda *a, **k: calls.append((a, k)) or {"status": "filed"}, policy="p")
        self.assertEqual((out, calls), ({"status": "filed"}, [(("store", "ident", "https://example.org/"), {"policy": "p"})]))

    def test_the_module_capture_is_looked_up_at_call_time(self):
        for fetcher, module, args in ((web.FETCHER, capture_url, ("s", "i", "https://example.org/")), (arxiv.FETCHER, capture_arxiv, ("s", "i", "2101.00001")),
                                      (github_repo.FETCHER, capture_repo, ("s", "i", "https://github.com/o/r"))):
            seen = []
            with mock.patch.object(module, "capture", lambda *a, **k: seen.append(a) or {"status": "held"}):
                out = fetcher.capture("s", "i", args[2] if fetcher is not arxiv.FETCHER else "https://arxiv.org/abs/2101.00001", args[2] if fetcher is arxiv.FETCHER else None)
            self.assertEqual((out, seen), ({"status": "held"}, [args]), fetcher.name)


class NameTest(unittest.TestCase):
    """A fetcher gives its module's capture its name, and gives an override none (the plan `2026-12-24-one-owner-command-captures-any-address-through-the-fetchers`, Increment A)."""

    def test_the_module_capture_is_given_the_name(self):
        for fetcher, module, address, claim in ((web.FETCHER, capture_url, "https://example.org/", "https://example.org/"),
                                                (arxiv.FETCHER, capture_arxiv, "https://arxiv.org/abs/2101.00001", "2101.00001"),
                                                (github_repo.FETCHER, capture_repo, "https://github.com/o/r", ("o", "r"))):
            seen = []
            with mock.patch.object(module, "capture", lambda *a, **k: seen.append(k) or {"status": "held"}):
                fetcher.capture("s", "i", address, claim, policy="p")
            self.assertEqual(seen, [{"policy": "p", "fetcher": fetcher.name}], fetcher.name)

    def test_every_name_has_the_form_the_crawl_log_takes(self):
        from kb import crawllog
        for fetcher in fetchers.registry():
            self.assertRegex(fetcher.name, crawllog.FETCHER_NAME.pattern + r"\Z")

    def test_an_override_is_not_given_the_name(self):
        for fetcher in (web.FETCHER, arxiv.FETCHER, github_repo.FETCHER):
            seen = []
            fetcher.capture("s", "i", "https://example.org/", "c", override=lambda *a, **k: seen.append(k) or {"status": "held"}, policy="p")
            self.assertEqual(seen, [{"policy": "p"}], fetcher.name)



class NamedOnlyTest(unittest.TestCase):
    """A fetcher taken only when the crawl plan names it (the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`, Increment B)."""

    def test_the_fetchers_of_today_are_not_named_only(self):
        self.assertEqual([f.named_only for f in fetchers.registry()], [False, False, True, False])        # liquipedia-api waits to be named

    def test_gated_refuses_a_named_only_fetcher_the_names_leave_out_and_asks_the_rest(self):
        named = fetchers.Fetcher(name="site", claim=lambda a: a, call=None, named_only=True, exclusive_hosts=("held.example",))
        reg = (named, web.FETCHER)
        asked = []

        def prepare(f, c):
            asked.append(f.name)
            return {}

        off = fetchers.choose("https://held.example/p", fetchers.gated(prepare, ()), reg)
        self.assertEqual(off, (named, "https://held.example/p", fetchers.Rejected(fetchers.NOT_TURNED_ON)))
        self.assertEqual(asked, [])
        on = fetchers.choose("https://held.example/p", fetchers.gated(prepare, ("site",)), reg)
        self.assertEqual((on[0], on[2]), (named, {}))
        self.assertEqual(fetchers.choose("https://other.example/p", fetchers.gated(prepare, ()), (fetchers.Fetcher(name="site", claim=lambda a: None, call=None, named_only=True), web.FETCHER))[0], web.FETCHER)

    def test_the_reason_is_listed_only_once_a_fetcher_is_named_only(self):
        self.assertNotIn(fetchers.NOT_TURNED_ON, {r.reason for r in fetchers.listed_reasons((arxiv.FETCHER, web.FETCHER))})
        self.assertIn(fetchers.NOT_TURNED_ON, {r.reason for r in fetchers.listed_reasons()})
        reg = (fetchers.Fetcher(name="site", claim=lambda a: None, call=None, named_only=True), web.FETCHER)
        self.assertIn(fetchers.NOT_TURNED_ON, {r.reason for r in fetchers.listed_reasons(reg)})
        said = {r.text: r for r in fetchers.reasons()}[fetchers.NOT_TURNED_ON]
        self.assertEqual((said.kind, said.agent), ("rejected", "the address is blocked"))

    def test_named_only_names_the_fetchers_a_plan_may_name(self):
        reg = (fetchers.Fetcher(name="one", claim=lambda a: None, call=None, named_only=True), web.FETCHER)
        self.assertEqual(fetchers.named_only(reg), ("one",))
        self.assertEqual(fetchers.named_only(), ("liquipedia-api",))


if __name__ == "__main__":
    unittest.main()
