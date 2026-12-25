"""The API client of the fetcher `liquipedia-api` (the plan `2026-12-25-take-liquipedia-pages-through-a-site-fetcher`, Increment C): what it claims, the
title-to-address rule, the contact, the policy, the pacing and the two requests. A fake API server answers on `127.0.0.1` through the seams of
`test_webclient`, and a fake git runner gives a made-up identity: no test runs git on the checkout or touches the real network.
Run them with `python3 -W error::ResourceWarning -m unittest engine.tests.test_fetcher_liquipedia`."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine folder on the import path)
from engine.tests.test_webclient import Net, gz, reply

from kb import webclient
from kb.fetchers import liquipedia as lq

NAME = "Testa Ownerly"
MAIL = "testa.owner-91@example.test"
IDENTITY = {"user.name": NAME.encode() + b"\n", "user.email": MAIL.encode() + b"\n"}


def runner(values=None):
    values = IDENTITY if values is None else values
    return lambda key, cwd: values.get(key)


CONTACT = lq.read_contact(runner())


class Claims(unittest.TestCase):
    def test_a_page_address_is_claimed_as_its_wiki_and_title(self):
        cases = {
            "https://liquipedia.net/starcraft2/Walling": ("starcraft2", "Walling"),
            "https://liquipedia.net/starcraft2/Rush_Defense": ("starcraft2", "Rush Defense"),
            "https://liquipedia.net/starcraft2/Rush__Defense_": ("starcraft2", "Rush Defense"),
            "https://LIQUIPEDIA.net./starcraft2/Rush_Defense": ("starcraft2", "Rush Defense"),
            "https://liquipedia.net/dota2/Category:Heroes": ("dota2", "Category:Heroes"),
            "https://liquipedia.net/starcraft2/Protoss/Strategy": ("starcraft2", "Protoss/Strategy"),
            "https://liquipedia.net/counterstrike/S1mple%27s_page": ("counterstrike", "S1mple's page"),
            "https://liquipedia.net/starcraft2/Zerg_vs._Terran_%E2%80%93_Guide": ("starcraft2", "Zerg vs. Terran \u2013 Guide"),
        }
        for address, expected in cases.items():
            with self.subTest(address):
                self.assertEqual(lq.claim(address), expected)

    def test_other_addresses_are_not_claimed(self):
        for address in ("http://liquipedia.net/starcraft2/Walling", "https://www.liquipedia.net/starcraft2/Walling", "https://tl.net/starcraft2/Walling",
                        "https://liquipedia.net/starcraft2/index.php", "https://liquipedia.net/starcraft2/api.php", "https://liquipedia.net/starcraft2/Walling?action=edit",
                        "https://liquipedia.net/starcraft2/Walling#Top", "https://liquipedia.net/starcraft2/", "https://liquipedia.net/starcraft2", "https://liquipedia.net/",
                        "https://liquipedia.net/api/Walling", "https://liquipedia.net/StarCraft2/Walling", "https://liquipedia.net/star_craft/Walling",
                        "https://liquipedia.net/starcraft2/A%7CB", "https://liquipedia.net/starcraft2/A%23B", "https://liquipedia.net/starcraft2/%3Cb%3E",
                        "https://liquipedia.net/starcraft2/A%5BB%5D", "https://liquipedia.net/starcraft2/A%7BB%7D", "https://liquipedia.net/starcraft2/A%00B",
                        "https://liquipedia.net/starcraft2/A%0AB", "https://liquipedia.net/starcraft2/%FF%FE", "https://liquipedia.net/starcraft2/___",
                        "https://liquipedia.net:8443/starcraft2/Walling", "not an address", None, 42):
            with self.subTest(address):
                self.assertIsNone(lq.claim(address))

    def test_a_title_becomes_its_page_address(self):
        cases = {("starcraft2", "Rush Defense"): "https://liquipedia.net/starcraft2/Rush_Defense",
                 ("dota2", "Category:Heroes"): "https://liquipedia.net/dota2/Category:Heroes",
                 ("counterstrike", "S1mple's page"): "https://liquipedia.net/counterstrike/S1mple%27s_page",
                 ("starcraft2", "Protoss/Strategy"): "https://liquipedia.net/starcraft2/Protoss/Strategy",
                 ("starcraft2", "Caf\u00e9 \u2013 Cup"): "https://liquipedia.net/starcraft2/Caf%C3%A9_%E2%80%93_Cup"}
        for (wiki, title), expected in cases.items():
            with self.subTest(title):
                address = lq.page_address(wiki, title)
                self.assertEqual(address, expected)
                self.assertEqual(lq.claim(address), (wiki, title))

    def test_the_request_addresses(self):
        self.assertEqual(lq.query_address("starcraft2", "Rush Defense"), "https://liquipedia.net/starcraft2/api.php?action=query&prop=info%7Crevisions&rvprop=ids&redirects=1"
                         "&titles=Rush+Defense&format=json&formatversion=2")
        self.assertEqual(lq.parse_address("starcraft2", 123), "https://liquipedia.net/starcraft2/api.php?action=parse&oldid=123&prop=text&format=json&formatversion=2")


class Contacts(unittest.TestCase):
    def test_the_git_name_and_email_make_the_contact(self):
        self.assertEqual(CONTACT, (NAME, MAIL, f"{NAME} <{MAIL}>"))
        self.assertIn(CONTACT.text, lq.user_agent(CONTACT))

    def test_a_missing_or_unusable_value_is_refused_and_the_reason_holds_no_value(self):
        bad = {
            "no name": {"user.email": IDENTITY["user.email"]},
            "no email": {"user.name": IDENTITY["user.name"]},
            "git failed": {},
            "a short name": dict(IDENTITY, **{"user.name": b"Ann\n"}),
            "a name under 8": dict(IDENTITY, **{"user.name": b"Ann Lee\n"}),
            "a long name": dict(IDENTITY, **{"user.name": b"x" * 101 + b"\n"}),
            "a doubled space": dict(IDENTITY, **{"user.name": b"Testa  Ownerly\n"}),
            "a space at an end": dict(IDENTITY, **{"user.name": b" Testa Ownerly\n"}),
            "an angle bracket": dict(IDENTITY, **{"user.name": b"Testa <Ownerly>\n"}),
            "a parenthesis": dict(IDENTITY, **{"user.name": b"Testa (Ownerly)\n"}),
            "not ASCII": dict(IDENTITY, **{"user.name": "Test\u00e4 Ownerly\n".encode()}),
            "a control character": dict(IDENTITY, **{"user.name": b"Testa\tOwnerly\n"}),
            "two lines": dict(IDENTITY, **{"user.name": b"Testa Ownerly\nmore\n"}),
            "an email with no at": dict(IDENTITY, **{"user.email": b"owner.example.test\n"}),
            "an email with no dot": dict(IDENTITY, **{"user.email": b"owner@examplelocal\n"}),
            "an email with a space": dict(IDENTITY, **{"user.email": b"owner one@example.test\n"}),
            "a short email": dict(IDENTITY, **{"user.email": b"a@b.c\n"}),
        }
        for what, values in bad.items():
            with self.subTest(what):
                with self.assertRaises(webclient.Refused) as caught:
                    lq.read_contact(runner(values))
                said = str(caught.exception)
                self.assertEqual(said, lq.NO_CONTACT)
                for value in values.values():
                    self.assertNotIn(value.decode("utf-8", "replace").strip(), said)

    def test_git_is_run_with_a_fixed_argument_list_and_no_shell(self):
        seen = []

        def run(args, **kw):
            seen.append((args, kw.get("shell"), kw.get("timeout")))
            return subprocess.CompletedProcess(args, 0, b"value of git\n", b"")

        with mock.patch.object(lq.subprocess, "run", run):
            self.assertEqual(lq._git("user.name", "/somewhere"), b"value of git\n")
        self.assertEqual(seen, [(["git", "config", "--get", "user.name"], None, lq.GIT_TIMEOUT_S)])
        with mock.patch.object(lq.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 5)):
            self.assertIsNone(lq._git("user.name", "/somewhere"))
        with mock.patch.object(lq.subprocess, "run", side_effect=OSError("no git")):
            self.assertIsNone(lq._git("user.name", "/somewhere"))
        with mock.patch.object(lq.subprocess, "run", lambda args, **kw: subprocess.CompletedProcess(args, 1, b"", b"")):
            self.assertIsNone(lq._git("user.name", "/somewhere"))

    def test_git_is_run_without_the_variables_that_point_it_at_other_configuration(self):
        seen = []

        def run(args, **kw):
            seen.append(kw.get("env"))
            return subprocess.CompletedProcess(args, 0, b"v\n", b"")

        with mock.patch.dict(os.environ, {"GIT_DIR": "/elsewhere", "GIT_CONFIG_GLOBAL": "/other", "GIT_CONFIG_PARAMETERS": "'user.name=X'", "HOME": "/home/test"}):
            with mock.patch.object(lq.subprocess, "run", run):
                lq._git("user.name", "/somewhere")
        self.assertFalse([k for k in seen[0] if k.startswith("GIT_")])
        self.assertEqual(seen[0]["HOME"], "/home/test")


class Policy(unittest.TestCase):
    def test_the_policy_carries_the_contact_for_liquipedia_only(self):
        base = webclient.Policy(gap=8, jitter=1, check=lambda a: None)
        own = lq.policy(base, CONTACT)
        self.assertIsNot(own, base)
        self.assertEqual((own.secret_hosts, own.accept_gzip, own.follow_redirects, own.types), (("liquipedia.net",), True, False, ("application/json",)))
        self.assertEqual(set(own.secret_values), {NAME, MAIL, CONTACT.text})
        self.assertIs(own.check, base.check)
        self.assertEqual((base.accept_gzip, base.secret_values, base.follow_redirects), (False, (), True))


class Pacing(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.root, ignore_errors=True))
        self.now = 1000.0
        self.waits = []

    def pacing(self):
        def sleep(s):
            self.waits.append(s)
            self.now += s
        return lq.Pacing(self.root, clock=lambda: self.now, sleep=sleep)

    def test_a_request_waits_two_seconds_and_a_parse_thirty_after_the_last(self):
        p = self.pacing()
        with p.turn("query"):
            pass
        self.assertEqual(self.waits, [])
        self.now += 0.5
        with p.turn("query"):
            pass
        self.assertAlmostEqual(self.waits[-1], 1.5)
        with p.turn("parse"):
            pass
        self.assertAlmostEqual(self.waits[-1], 2.0)
        self.now += 5
        with p.turn("query"):
            pass
        self.assertEqual(len(self.waits), 2)                       # 5 seconds after: a query need not wait
        with p.turn("parse"):
            pass
        self.assertAlmostEqual(self.waits[-1], 25.0)               # a parse waits for 30 seconds since the last parse ended

    def test_the_lock_is_held_through_the_request_and_the_time_kept_is_when_it_ended(self):
        p = self.pacing()
        with p.turn("parse"):
            other = os.open(os.path.join(self.root, lq.PACING_FILE), os.O_RDWR)
            try:
                with self.assertRaises(BlockingIOError):
                    lq.fcntl.flock(other, lq.fcntl.LOCK_EX | lq.fcntl.LOCK_NB)   # no other turn while the request runs
            finally:
                os.close(other)
            self.now += 7                                          # a slow answer
        with open(os.path.join(self.root, lq.PACING_FILE)) as f:
            self.assertEqual(json.load(f), {"last": self.now, "last_parse": self.now})
        with self.assertRaises(ValueError):
            with p.turn("query"):
                raise ValueError("the request failed")
        with open(os.path.join(self.root, lq.PACING_FILE)) as f:
            self.assertEqual(json.load(f)["last"], self.now)       # a failed request is kept as one too

    def test_a_request_s_times_are_bounded_while_it_holds_the_lock(self):
        seen = {}

        def get(address, policy, **kw):
            seen.update(kw)
            raise webclient.FetchError("timed out")
        with self.assertRaises(webclient.Refused):
            lq.query("starcraft2", "A", policy=lq.policy(None, CONTACT), contact=CONTACT, pacing=self.pacing(), get=get, timeout=600, total_timeout=600)
        self.assertEqual((seen["timeout"], seen["total_timeout"]), (lq.REQUEST_TIMEOUT_S, lq.REQUEST_TOTAL_S))
        self.assertGreater(lq.LOCK_WAIT_S, lq.MAX_WAIT_S + 2 * lq.REQUEST_TOTAL_S + 10)

    def test_a_lock_held_too_long_is_refused_and_no_request_is_made(self):
        p = lq.Pacing(self.root, clock=lambda: self.now, sleep=self.waits.append, lock_wait=0.3)
        with p.turn("query"):
            pass
        holder = os.open(os.path.join(self.root, lq.PACING_FILE), os.O_RDWR)
        try:
            lq.fcntl.flock(holder, lq.fcntl.LOCK_EX)
            with self.assertRaises(webclient.Refused) as caught:
                with p.turn("query"):
                    self.fail("a request was made")
            self.assertEqual(str(caught.exception), lq.PACING_BUSY)
        finally:
            os.close(holder)

    def test_a_file_that_cannot_be_made_or_is_not_a_file_is_refused(self):
        with open(os.path.join(self.root, "capture"), "w") as f:
            f.write("a file where the folder goes")
        with self.assertRaises(webclient.Refused) as caught:
            with self.pacing().turn("query"):
                self.fail("a request was made")
        self.assertEqual(str(caught.exception), lq.PACING_BAD)
        os.remove(os.path.join(self.root, "capture"))
        os.makedirs(os.path.join(self.root, "capture"))
        os.mkfifo(os.path.join(self.root, lq.PACING_FILE))
        with self.assertRaises(webclient.Refused) as caught:
            with self.pacing().turn("query"):
                self.fail("a request was made")
        self.assertEqual(str(caught.exception), lq.PACING_BAD)

    def test_a_bad_or_future_file_is_refused_and_the_wait_is_capped(self):
        path = os.path.join(self.root, lq.PACING_FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        for text in ("not json", "[]", '{"last": "x"}', '{"last": 1, "other": 2}', '{"last": NaN}', '{"last": -1}', '{"last": true}', json.dumps({"last": self.now + 31}), '{"last": ' + "9" * 400 + "}"):
            with self.subTest(text):
                with open(path, "w") as f:
                    f.write(text)
                with self.assertRaises(webclient.Refused) as caught:
                    with self.pacing().turn("query"):
                        self.fail("a request was made")
                self.assertEqual(str(caught.exception), lq.PACING_BAD)
        with open(path, "w") as f:
            f.write(json.dumps({"last": self.now + 29, "last_parse": self.now + 29}))
        with self.pacing().turn("parse"):
            pass
        self.assertEqual(self.waits, [lq.MAX_WAIT_S])

    def test_two_processes_share_the_pacing(self):
        script = ("import sys, time; sys.path.insert(0, sys.argv[1]); from kb.fetchers import liquipedia as lq\n"
                  "with lq.Pacing(sys.argv[2]).turn('parse'):\n    pass\n")
        subprocess.run([sys.executable, "-I", "-c", script, ENGINE_DIR, self.root], check=True, timeout=60)
        waits = []
        with lq.Pacing(self.root, sleep=waits.append).turn("query"):
            pass
        self.assertEqual(len(waits), 1)
        self.assertGreater(waits[0], 0.5)                          # the other process's request ended a moment ago: nearly 2 seconds are left
        self.assertLessEqual(waits[0], 2.0)
        waits.clear()
        with lq.Pacing(self.root, sleep=waits.append).turn("parse"):
            pass
        self.assertGreater(waits[0], 20)                           # and its parse is kept for the next parse


def page_json(title="Rush Defense", pageid=7, revid=123, **extra):
    return json.dumps({"batchcomplete": True, "query": {"pages": [dict({"pageid": pageid, "ns": 0, "title": title, "revisions": [{"revid": revid, "parentid": 1}]}, **extra)]}}).encode()


def parse_json(title="Rush Defense", pageid=7, text="<div><p>Hold the ramp.</p></div>"):
    return json.dumps({"parse": {"title": title, "pageid": pageid, "text": text}}).encode()


class Requests(Net):
    def setUp(self):
        super().setUp()
        self.dns["liquipedia.net"] = ["93.184.216.40"]
        self.root = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(self.root, ignore_errors=True))
        lq._reset_stop()
        self.addCleanup(lq._reset_stop)
        tls = mock.patch.object(webclient, "_tls_wrap", lambda sock, host: sock)
        tls.start()
        self.addCleanup(tls.stop)
        self.waits = []

    def kw(self):
        return dict(policy=lq.policy(self.policy(), CONTACT), contact=CONTACT, pacing=lq.Pacing(self.root, sleep=self.waits.append))

    def route(self, kind, body, status=200, headers=(), gzip=True):
        path = "/starcraft2/api.php?" + (lq.query_address("starcraft2", "Rush Defense") if kind == "query" else lq.parse_address("starcraft2", 123)).split("?", 1)[1]
        data = gz(body) if gzip else body
        self.srv.routes[path] = reply(status, [("Content-Encoding", "gzip")] + list(headers) if gzip else list(headers), data, ctype="application/json")

    def test_a_query_and_a_parse_are_asked_with_the_contact_and_read(self):
        self.route("query", page_json())
        self.route("parse", parse_json())
        page, _answer = lq.query("starcraft2", "Rush Defense", **self.kw())
        self.assertEqual(page, ("Rush Defense", 7, 123))
        title, pageid, text, answer = lq.parse("starcraft2", 123, **self.kw())
        self.assertEqual((title, pageid, text), ("Rush Defense", 7, "<div><p>Hold the ramp.</p></div>"))
        self.assertTrue(answer.result.decoded)
        for _path, headers in self.srv.hits:
            self.assertIn(CONTACT.text, headers["user-agent"])
            self.assertEqual(headers["accept-encoding"], "gzip")
        self.assertEqual(len(self.srv.hits), 2)

    def test_a_missing_page_an_error_and_a_bad_answer_are_refused_with_fixed_reasons(self):
        cases = [
            (page_json(missing=True), lq.NO_PAGE),
            (page_json(invalid=True), lq.NO_PAGE),
            (json.dumps({"error": {"code": "missingtitle", "info": "x"}}).encode(), lq.NO_PAGE),
            (json.dumps({"error": {"code": "ratelimited", "info": "slow down"}}).encode(), lq.API_REFUSED),
            (json.dumps({"query": {"pages": []}}).encode(), lq.BAD_ANSWER),
            (page_json(pageid=0), lq.BAD_ANSWER),
            (page_json(revid="123"), lq.BAD_ANSWER),
            (page_json(revid=True), lq.BAD_ANSWER),
            (page_json(title=""), lq.BAD_ANSWER),
            (b"[1, 2]", lq.BAD_ANSWER),
            (b"{not json", lq.BAD_ANSWER),
            (b'{"a": "\\ud800"}' + b"\xff", lq.BAD_ANSWER),
        ]
        for body, reason in cases:
            with self.subTest(body[:40]):
                self.route("query", body)
                with self.assertRaises(webclient.Refused) as caught:
                    lq.query("starcraft2", "Rush Defense", **self.kw())
                self.assertEqual(str(caught.exception), reason)
        for body in (parse_json(text=7), parse_json(pageid=-1), json.dumps({"parse": []}).encode()):
            with self.subTest(body[:40]):
                self.route("parse", body)
                with self.assertRaises(webclient.Refused) as caught:
                    lq.parse("starcraft2", 123, **self.kw())
                self.assertEqual(str(caught.exception), lq.BAD_ANSWER)

    def test_an_answer_that_cannot_be_read_is_a_fixed_refusal_never_a_failure_that_is_retried(self):
        for what, body, headers in (("not gzip", b"{}", [("Content-Encoding", "gzip")]), ("too large", gz(b"[" + b"0" * (lq.MAX_BYTES + 5) + b"]"), [("Content-Encoding", "gzip")])):
            with self.subTest(what):
                path = "/starcraft2/api.php?" + lq.query_address("starcraft2", "Rush Defense").split("?", 1)[1]
                self.srv.routes[path] = reply(200, headers, body, ctype="application/json")
                with self.assertRaises(webclient.Refused) as caught:
                    lq.query("starcraft2", "Rush Defense", **self.kw())
                self.assertEqual(str(caught.exception), lq.UNREAD)

    def test_a_refusal_of_the_site_stops_every_later_request(self):
        for status in lq.SITE_STATUSES:
            with self.subTest(status):
                lq._reset_stop()
                self.route("query", b"", status=status, gzip=False)
                with self.assertRaises(webclient.Refused) as caught:
                    lq.query("starcraft2", "Rush Defense", **self.kw())
                self.assertEqual(str(caught.exception), lq.SITE_REFUSED)
                hits = len(self.srv.hits)
                self.route("parse", parse_json())
                with self.assertRaises(webclient.Refused) as caught:
                    lq.parse("starcraft2", 123, **self.kw())
                self.assertEqual((str(caught.exception), len(self.srv.hits)), (lq.STOPPED, hits))
        lq._reset_stop()
        self.route("query", b"", status=500, gzip=False)
        with self.assertRaises(webclient.Refused) as caught:
            lq.query("starcraft2", "Rush Defense", **self.kw())
        self.assertEqual(str(caught.exception), lq.API_REFUSED)
        self.assertFalse(lq.stopped())

    def test_a_refusal_of_the_answer_by_the_client_becomes_a_fixed_reason(self):
        escaped = NAME.replace(" ", "%20")
        cases = [
            reply(200, [], b'{"a": 1}', ctype="x/" + escaped),                 # a type that is not taken, with the name in it
            reply(200, [], b'<html>' + escaped.encode() + b'</html>', ctype="application/json"),
            reply(301, [("Location", "https://liquipedia.net/starcraft2/Other")], b"", ctype="text/html"),
        ]
        for case in cases:
            with self.subTest(case=case):
                path = "/starcraft2/api.php?" + lq.query_address("starcraft2", "Rush Defense").split("?", 1)[1]
                self.srv.routes[path] = case
                with self.assertRaises(webclient.Refused) as caught:
                    lq.query("starcraft2", "Rush Defense", **self.kw())
                self.assertEqual(str(caught.exception), lq.UNREAD)

    def test_the_caller_s_check_of_the_address_is_passed_on(self):
        kw = self.kw()
        kw["policy"].check = lambda address: "blocked by the owner's blacklist"
        with self.assertRaises(webclient.Refused) as caught:
            lq.query("starcraft2", "Rush Defense", **kw)
        self.assertEqual(str(caught.exception), "refused: blocked by the owner's blacklist")
        self.assertEqual(self.srv.hits, [])

    def test_a_long_run_of_open_brackets_is_checked_quickly(self):
        import time as _time
        self.route("parse", parse_json(text="<" * 400_000))
        began = _time.monotonic()
        lq.parse("starcraft2", 123, **self.kw())
        self.assertLess(_time.monotonic() - began, 10)

    def test_a_lone_surrogate_is_not_a_usable_answer(self):
        self.route("query", b'{"query": {"pages": [{"pageid": 7, "title": "A\\ud800", "revisions": [{"revid": 1}]}]}}')
        with self.assertRaises(webclient.Refused) as caught:
            lq.query("starcraft2", "Rush Defense", **self.kw())
        self.assertEqual(str(caught.exception), lq.BAD_ANSWER)
        for wiki, title in (("starcraft2", "A\ud800"), ("api", "A"), (None, "A")):
            with self.assertRaises(webclient.Refused):
                lq.page_address(wiki, title)
        with self.assertRaises(webclient.Refused):
            lq.query_address("Star Craft", "A")

    def test_the_policy_sends_no_extra_header_or_credential_of_the_caller(self):
        base = self.policy(headers={"X-Mine": "value-of-mine"})
        own = lq.policy(base, CONTACT)
        self.assertEqual((own.headers, own.credential_headers, own.credential_host), (None, None, None))
        slow = lq.policy(self.policy(gap=600, jitter=60, site_gaps={"liquipedia.net": (900, 30)}), CONTACT)
        self.assertEqual((slow.gap, slow.jitter, slow.site_gaps), (0.0, 0.0, {}))
        self.assertEqual(base.headers, {"X-Mine": "value-of-mine"})

    def test_an_echo_of_the_contact_in_any_form_is_refused_and_held_in_nothing_raised(self):
        def json_escaped(s):
            return "".join(f"\\u{ord(c):04x}" for c in s)

        def refs(s, hexa=False):
            return "".join((f"&#x{ord(c):x};" if hexa else f"&#{ord(c)};") for c in s)

        def split(s):
            return s[:4] + "<b></b>" + s[4:]

        echoes = {
            "a header": (page_json(), [("ETag", MAIL)], "query"),
            "a header, percent-escaped": (page_json(), [("ETag", NAME.replace(" ", "%20"))], "query"),
            "a header, as references": (page_json(), [("ETag", "".join(f"&#{ord(c)};" for c in MAIL))], "query"),
            "the name in the title, as references": (page_json(title=refs(NAME)), [], "query"),
            "the name with a no-break space": (parse_json(text=NAME.replace(" ", "&nbsp;")), [], "parse"),
            "the name with two spaces": (parse_json(text=NAME.replace(" ", "  ")), [], "parse"),
            "the name with a newline": (parse_json(text=NAME.replace(" ", "\n")), [], "parse"),
            "the name with an underscore": (parse_json(text=NAME.replace(" ", "_")), [], "parse"),
            "the name as references": (parse_json(text=refs(NAME, True)), [], "parse"),
            "the title": (page_json(title=f"Page of {NAME}"), [], "query"),
            "a key": (json.dumps({"query": {"pages": [{"pageid": 7, "title": "T", "revisions": [{"revid": 1}], MAIL: 1}]}}).encode(), [], "query"),
            "the name alone in the text": (parse_json(text=f"<p>{NAME}</p>"), [], "parse"),
            "the email alone": (parse_json(text=f"<p>{MAIL}</p>"), [], "parse"),
            "the whole contact": (parse_json(text=CONTACT.text), [], "parse"),
            "JSON escapes": (b'{"parse": {"title": "T", "pageid": 7, "text": "' + json_escaped(MAIL).encode() + b'"}}', [], "parse"),
            "decimal references": (parse_json(text=refs(MAIL)), [], "parse"),
            "hex references": (parse_json(text=refs(MAIL, True)), [], "parse"),
            "percent escapes": (parse_json(text='<a href="mailto:' + MAIL.replace("@", "%40").replace(".", "%2E") + '">x</a>'), [], "parse"),
            "split by a tag": (parse_json(text=split(MAIL)), [], "parse"),
            "another case": (parse_json(text=MAIL.upper()), [], "parse"),
            "the name in another case": (parse_json(text=NAME.swapcase()), [], "parse"),
        }
        for what, (body, headers, kind) in echoes.items():
            with self.subTest(what):
                self.route(kind, body, headers=headers)
                with self.assertRaises(webclient.Refused) as caught:
                    if kind == "query":
                        lq.query("starcraft2", "Rush Defense", **self.kw())
                    else:
                        lq.parse("starcraft2", 123, **self.kw())
                self.assertEqual(str(caught.exception), lq.ECHOED)
                stack, seen = [caught.exception], set()
                while stack:
                    e = stack.pop()
                    if e is None or id(e) in seen:
                        continue
                    seen.add(id(e))
                    for text in (str(e), repr(e), repr(e.args)):
                        for value in (NAME, MAIL):
                            self.assertNotIn(value.casefold(), text.casefold())
                    stack += [e.__cause__, e.__context__]

    def test_a_held_host_or_a_list_refusal_of_the_callers_check_keeps_its_reason(self):
        policy = lq.policy(self.policy(check=lambda a: "listed by a test list"), CONTACT)
        with self.assertRaises(webclient.Refused) as caught:
            lq.query("starcraft2", "Rush Defense", policy=policy, contact=CONTACT, pacing=lq.Pacing(self.root, sleep=self.waits.append))
        self.assertEqual(str(caught.exception), "refused: listed by a test list")
        self.assertEqual(self.srv.hits, [])

    def test_every_reason_is_fixed_and_holds_no_value(self):
        for reason in lq.ALL_REASONS:
            for value in (NAME, MAIL):
                self.assertNotIn(value, reason)


if __name__ == "__main__":
    unittest.main()
