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

from engine.tests.test_store import StoreCase
from kb import KbError, capture_any, capture_url, fetchers, identity, stages, webclient
from kb.fetchers import liquipedia as lq

NAME = "Testa Ownerly"
MAIL = "testa.owner-91@example.test"
IDENTITY = {"user.name": NAME.encode() + b"\n", "user.email": MAIL.encode() + b"\n"}


def runner(values=None):
    values = IDENTITY if values is None else values
    return lambda key, cwd: values.get(key)


CONTACT = lq.read_contact(runner())
REAL_PACING = lq.Pacing                  # the class itself, before a test wraps it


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

    def test_a_title_with_a_dot_segment_is_not_claimed_and_makes_no_address(self):
        for address in ("https://liquipedia.net/starcraft2/%2E%2E/dota2/Heroes", "https://liquipedia.net/starcraft2/%2e%2e", "https://liquipedia.net/starcraft2/%2E",
                        "https://liquipedia.net/starcraft2/Protoss/%2E%2E/Zerg", "https://liquipedia.net/starcraft2/Protoss/%2E", "https://liquipedia.net/starcraft2/.%2E/X",
                        "https://liquipedia.net/starcraft2/%2E/Protoss"):
            with self.subTest(address):
                self.assertIsNone(lq.claim(address))
        for title in ("..", ".", "../dota2/Heroes", "Protoss/../Zerg", "Protoss/.", "./Protoss", "Protoss/..", "A/./B"):
            with self.subTest(title):
                with self.assertRaises(webclient.Refused) as caught:
                    lq.page_address("starcraft2", title)
                self.assertEqual(str(caught.exception), lq.BAD_ANSWER)

    def test_an_odd_title_makes_an_address_that_claims_it_back(self):
        for title in ("A?B", "100%", "C++", "Q&A", "...", "A..B", ".hidden", "Protoss/.Build", "Mr. X", "A/B.", "Caf\u00e9 \u2013 Cup", "A=B", "~Tilde"):
            with self.subTest(title):
                self.assertEqual(lq.claim(lq.page_address("starcraft2", title)), ("starcraft2", title))
        for title in ("A  B", " A", "A_B", "A|B", "A#B"):          # not a canonical title: a server that gives one gives no usable answer
            with self.subTest(title):
                with self.assertRaises(webclient.Refused):
                    lq.page_address("starcraft2", title)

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
        lq._reset_pacing()
        self.addCleanup(lq._reset_pacing)

    def seed(self, last=0.0, last_parse=0.0):
        path = os.path.join(self.root, lq.PACING_FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(json.dumps({"last": last, "last_parse": last_parse}))

    def pacing(self):
        def sleep(s):
            self.waits.append(s)
            self.now += s
        return lq.Pacing(self.root, clock=lambda: self.now, sleep=sleep)

    def test_a_request_waits_two_seconds_and_a_parse_thirty_after_the_last(self):
        self.seed()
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
        self.seed()
        p = self.pacing()
        with p.turn("parse"):
            other = os.open(os.path.join(self.root, lq.LOCK_FILE), os.O_RDWR | os.O_CREAT)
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
        holder = os.open(os.path.join(self.root, lq.LOCK_FILE), os.O_RDWR | os.O_CREAT)
        try:
            lq.fcntl.flock(holder, lq.fcntl.LOCK_EX)
            with self.assertRaises(webclient.Refused) as caught:
                with p.turn("query"):
                    self.fail("a request was made")
            self.assertEqual(str(caught.exception), lq.PACING_BUSY)
        finally:
            os.close(holder)

    def test_after_a_busy_lock_the_next_turns_do_not_wait_for_it(self):
        import time as _time
        self.seed()
        p = lq.Pacing(self.root, clock=lambda: self.now, sleep=self.waits.append, lock_wait=0.3)
        holder = os.open(os.path.join(self.root, lq.LOCK_FILE), os.O_RDWR | os.O_CREAT)
        try:
            lq.fcntl.flock(holder, lq.fcntl.LOCK_EX)
            with self.assertRaises(webclient.Refused):
                with p.turn("query"):
                    self.fail("a request was made")
            began = _time.monotonic()
            for _ in range(3):
                with self.assertRaises(webclient.Refused) as caught:
                    with lq.Pacing(self.root, clock=lambda: self.now, sleep=self.waits.append, lock_wait=60).turn("query"):
                        self.fail("a request was made")
                self.assertEqual(str(caught.exception), lq.PACING_BUSY)
            self.assertLess(_time.monotonic() - began, 5)          # a row after a busy lock is put off at once, not after another long wait
        finally:
            os.close(holder)
        with lq.Pacing(self.root, clock=lambda: self.now, sleep=self.waits.append, lock_wait=60).turn("query"):
            pass                                                   # once the lock is free, the next turn takes it
        self.assertEqual(lq._busy, {})
        path = os.path.join(self.root, lq.PACING_FILE)
        holder = os.open(os.path.join(self.root, lq.LOCK_FILE), os.O_RDWR | os.O_CREAT)
        try:
            lq.fcntl.flock(holder, lq.fcntl.LOCK_EX)
            lq._busy[path] = _time.monotonic() - lq.BUSY_HOLD_S - 1    # a busy lock long ago: the lock is waited for again
            began = _time.monotonic()
            with self.assertRaises(webclient.Refused):
                with lq.Pacing(self.root, clock=lambda: self.now, sleep=self.waits.append, lock_wait=0.3).turn("query"):
                    self.fail("a request was made")
            self.assertGreaterEqual(_time.monotonic() - began, 0.3)
        finally:
            os.close(holder)

    def test_a_busy_lock_puts_the_row_off_for_as_long_as_the_hold_and_an_unusable_file_for_a_day(self):
        self.assertEqual(lq.PUT_OFF_MINUTES, {lq.PACING_BUSY: lq.BUSY_HOLD_S / 60, lq.PACING_BAD: 24 * 60})

    def test_a_busy_lock_puts_the_row_off_for_a_later_try(self):
        from kb import crawlfetch
        got = crawlfetch.classify(webclient.Refused(lq.PACING_BUSY))
        self.assertEqual((got.kind, got.reason), ("stopped", lq.PACING_BUSY))
        self.assertEqual(crawlfetch.classify(webclient.Refused(lq.PACING_BAD)).kind, "stopped")         # an unusable file puts rows off too

    def test_a_new_an_empty_or_a_deleted_file_is_read_as_a_request_just_now(self):
        with self.pacing().turn("parse"):
            pass
        self.assertEqual(self.waits, [lq.PARSE_GAP_S])             # no file yet: as if a parse had just ended
        path = os.path.join(self.root, lq.PACING_FILE)
        open(path, "w").close()
        self.waits.clear()
        with self.pacing().turn("query"):
            pass
        self.assertEqual(self.waits, [lq.GAP_S])                   # an emptied file is no clean slate
        self.now += 0.5
        os.remove(path)
        self.waits.clear()
        with self.pacing().turn("parse"):
            pass
        self.assertAlmostEqual(self.waits[-1], lq.PARSE_GAP_S)     # a deleted file is no clean slate either

    def test_this_process_keeps_its_own_last_times_as_a_floor(self):
        self.seed()
        with self.pacing().turn("parse"):
            pass
        self.seed()                                                # the file says no request was ever made
        self.waits.clear()
        with self.pacing().turn("parse"):
            pass
        self.assertAlmostEqual(self.waits[-1], lq.PARSE_GAP_S)

    def test_a_write_that_fails_leaves_the_last_record_and_not_an_empty_file(self):
        self.seed(last=self.now - 100, last_parse=self.now - 100)
        path = os.path.join(self.root, lq.PACING_FILE)
        with mock.patch.object(lq.os, "write", side_effect=OSError("no space left")):
            with self.assertRaises(webclient.Refused) as caught:
                with self.pacing().turn("query"):
                    pass
        self.assertEqual(str(caught.exception), lq.PACING_BAD)
        with open(path) as f:
            self.assertEqual(json.load(f), {"last": self.now - 100, "last_parse": self.now - 100})

    def test_a_file_replaced_while_a_turn_waits_for_the_lock_is_read_again(self):
        self.seed()
        path = os.path.join(self.root, lq.PACING_FILE)
        real = lq.fcntl.flock
        replaced = []

        def flock(fd, op):
            if not replaced:
                replaced.append(True)
                other = path + ".new"
                with open(other, "w") as f:
                    f.write(json.dumps({"last": self.now, "last_parse": self.now}))     # another process's file, made while this one waited
                os.replace(other, path)
            return real(fd, op)
        with mock.patch.object(lq.fcntl, "flock", flock):
            with self.pacing().turn("query"):
                pass
        self.assertEqual(self.waits, [lq.GAP_S])                   # the times of the file now at the name are kept to, not those of the old one
        with open(path) as f:
            self.assertEqual(json.load(f)["last"], self.now)

    def test_a_data_file_deleted_or_put_in_place_while_a_turn_holds_the_lock_gives_no_other_turn_an_earlier_start(self):
        path = os.path.join(self.root, lq.PACING_FILE)
        for change in ("deleted", "an old record"):
            with self.subTest(change):
                lq._reset_pacing()
                self.waits.clear()
                with self.pacing().turn("parse"):
                    if change == "deleted":
                        os.remove(path)
                    else:
                        with open(path + ".new", "w") as f:
                            f.write(json.dumps({"last": 0.0, "last_parse": 0.0}))
                        os.replace(path + ".new", path)
                lq._reset_pacing()                                 # the next turn as another process, with no floor of its own
                self.waits.clear()
                with self.pacing().turn("parse"):
                    pass
                self.assertEqual(self.waits, [lq.PARSE_GAP_S])     # the first turn's end is at the name: the full gap is waited

    def test_a_lock_file_that_is_not_a_regular_file_is_refused(self):
        os.makedirs(os.path.join(self.root, "capture"), exist_ok=True)
        os.mkfifo(os.path.join(self.root, lq.LOCK_FILE))
        with self.assertRaises(webclient.Refused) as caught:
            with self.pacing().turn("query"):
                self.fail("a request was made")
        self.assertEqual(str(caught.exception), lq.PACING_BAD)

    def test_a_lock_file_put_in_place_while_a_turn_waits_reads_the_record_as_now(self):
        self.seed()
        lq._reset_pacing()                                         # as another process, which has no floor of its own
        path = os.path.join(self.root, lq.PACING_FILE)
        lock = os.path.join(self.root, lq.LOCK_FILE)
        real = lq.fcntl.flock
        replaced = []

        def flock(fd, op):
            if not replaced:
                replaced.append(True)
                with open(path, "w") as f:
                    f.write(json.dumps({"last": 0.0, "last_parse": 0.0}))     # a record of long ago
                open(lock + ".new", "w").close()
                os.replace(lock + ".new", lock)                               # and a lock file put at the name while this turn waited
            return real(fd, op)
        self.waits.clear()
        with mock.patch.object(lq.fcntl, "flock", flock):
            with self.pacing().turn("parse"):
                pass
        self.assertEqual(self.waits, [lq.PARSE_GAP_S])             # read as a parse just now: the full gap is waited

    def test_a_record_with_a_missing_time_reads_it_as_now(self):
        for record, kind, wait in (({}, "query", lq.GAP_S), ({"last": 0.0}, "parse", lq.PARSE_GAP_S), ({"last_parse": 0.0}, "query", lq.GAP_S)):
            with self.subTest(record):
                lq._reset_pacing()
                path = os.path.join(self.root, lq.PACING_FILE)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w") as f:
                    f.write(json.dumps(record))
                self.waits.clear()
                with self.pacing().turn(kind):
                    pass
                self.assertEqual(self.waits, [wait])

    def test_a_write_cut_short_before_the_file_is_cut_leaves_a_usable_record(self):
        path = os.path.join(self.root, lq.PACING_FILE)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write('{"last": 0.0000000000000000000000000000001, "last_parse": 0.0000000000000000000000000000001}')   # a longer record of before
        with mock.patch.object(lq.os, "ftruncate", lambda fd, n: None):          # a stop between the write and the cut
            with self.pacing().turn("query"):
                pass
        with self.pacing().turn("query"):
            pass                                                   # not PACING_BAD: no tail of the older record is left
        with open(path, "rb") as f:
            self.assertEqual(len(f.read()), lq.RECORD_BYTES)

    def test_a_linked_folder_is_refused(self):
        elsewhere = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__("shutil").rmtree(elsewhere, ignore_errors=True))
        os.symlink(elsewhere, os.path.join(self.root, "capture"))
        with self.assertRaises(webclient.Refused) as caught:
            with self.pacing().turn("query"):
                self.fail("a request was made")
        self.assertEqual(str(caught.exception), lq.PACING_BAD)
        self.assertEqual(os.listdir(elsewhere), [])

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
        self.seed()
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

    def test_a_large_page_with_references_tags_and_hidden_characters_is_checked_quickly(self):
        import time as _time
        chunk = "<p>Caf\u00e9 &amp; <b>build</b> order\u00ad\u200b %41 \uff21 text</p>\n"
        text = chunk * (3_000_000 // len(json.dumps(chunk)))
        self.route("parse", parse_json(text=text))
        began = _time.monotonic()
        lq.parse("starcraft2", 123, **self.kw())
        self.assertLess(_time.monotonic() - began, 15)

    def test_an_answer_built_to_be_costly_is_checked_within_a_bound(self):
        import time as _time
        import tracemalloc
        text = "&amp;%41<b>" + "\ufdfa" * 1_500_000                  # each raw form distinct, and compatibility folding makes each 18 times longer
        for data in ({"parse": {"title": "T", "pageid": 7, "text": text}}, {"parse": {"title": "T", "pageid": 7, "text": text + MAIL}}):
            began = _time.monotonic()
            found = lq._repeats(data, CONTACT)
            self.assertLess(_time.monotonic() - began, 15)             # timed untraced: tracing makes every allocation slow
            self.assertEqual(found, MAIL in data["parse"]["text"])
        tracemalloc.start()
        try:
            lq._repeats({"parse": {"title": "T", "pageid": 7, "text": text[:500_000]}}, CONTACT)      # a third of it: the memory grows with the text
            _now, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        self.assertLess(peak, 200_000_000)

    def test_an_answer_with_more_strings_than_the_api_needs_is_refused_before_its_check(self):
        import time as _time
        many = {"parse": {"title": "T", "pageid": 7, "text": "x", "more": ["&lt;%41<b>"] * (lq.MAX_STRINGS)}}
        self.route("parse", json.dumps(many).encode())
        called = []
        with mock.patch.object(lq, "_repeats", side_effect=lambda *a: called.append(1) or False):
            with self.assertRaises(webclient.Refused) as caught:
                lq.parse("starcraft2", 123, **self.kw())
        self.assertEqual((str(caught.exception), called), (lq.BAD_ANSWER, []))
        self.assertGreaterEqual(lq.MAX_STRINGS, 40)                    # what the two answers need, keys included
        short = [f"&lt;%41<b>{n}" for n in range(lq.MAX_STRINGS)]
        began = _time.monotonic()
        lq._repeats({"query": short}, CONTACT)
        self.assertLess(_time.monotonic() - began, 3)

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
            # what the library's own cleaning (`textutil.clean`, `textutil.title`) or a converter's reading of tags would join again
            "the name split by a soft hyphen, in the title": (page_json(title=NAME[:3] + "\u00ad" + NAME[3:]), [], "query"),
            "the email split by a zero-width space": (parse_json(text=MAIL[:5] + "\u200b" + MAIL[5:]), [], "parse"),
            "the email split by a word joiner": (parse_json(text=MAIL[:5] + "\u2060" + MAIL[5:]), [], "parse"),
            "the email split by a joining mark": (parse_json(text=MAIL[:5] + "\u034f" + MAIL[5:]), [], "parse"),
            "the email split by a variation selector": (parse_json(text=MAIL[:5] + "\ufe0f" + MAIL[5:]), [], "parse"),
            "the email split by a control character": (parse_json(text=MAIL[:5] + "\u0001" + MAIL[5:]), [], "parse"),
            "the email split by a soft hyphen reference": (parse_json(text=MAIL[:5] + "&shy;" + MAIL[5:]), [], "parse"),
            "the name split by a line break tag": (parse_json(text=NAME.replace(" ", "<br>")), [], "parse"),
            "the name split across table cells": (parse_json(text="<table><tr><td>" + NAME.replace(" ", "</td><td>") + "</td></tr></table>"), [], "parse"),
            "the email in fullwidth letters": (parse_json(text="".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in MAIL)), [], "parse"),
            "a tag, a reference and a hidden character together": (parse_json(text=MAIL[:3] + "<i>&#8203;</i>" + MAIL[3:6] + "\u00ad" + MAIL[6:]), [], "parse"),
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

    def test_a_header_the_cleaning_would_join_again_keeps_neither_value(self):
        from kb import textutil
        for split in (NAME[:3] + "\u00ad" + NAME[3:], MAIL[:5] + "\u00ad" + MAIL[5:]):          # a header is latin-1
            with self.subTest(split):
                self.route("query", page_json(), headers=[("ETag", split)])
                try:
                    _page, answer = lq.query("starcraft2", "Rush Defense", **self.kw())
                except webclient.Refused as e:
                    self.assertEqual(str(e), lq.ECHOED)
                    continue
                kept = textutil.clean(json.dumps(answer.result[1], ensure_ascii=False), 10_000).casefold()
                for value in (NAME, MAIL):
                    self.assertNotIn(value.casefold(), kept)       # the shared client cleans a kept header and then scrubs the contact out of it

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


LQ = "https://liquipedia.net/starcraft2/Rush_Defense"
OTHER = "https://liquipedia.net/starcraft2/Rush_defense"         # another spelling of its title, which the query makes canonical


class Capture(Net, StoreCase):
    """Increment D: the page filed through `kb capture` and the fetcher's own capture, with a fake API, a made-up contact and no wait."""

    def setUp(self):
        Net.setUp(self)
        StoreCase.setUp(self)
        self.ident = identity.Identity(self.index)
        self.dns["liquipedia.net"] = ["93.184.216.40"]
        self.dns["a.test"] = ["93.184.216.34"]
        lq._reset_stop()
        self.addCleanup(lq._reset_stop)
        real = lq.Pacing
        for patch in (mock.patch.object(webclient, "_tls_wrap", lambda sock, host: sock),
                      mock.patch.object(lq, "read_contact", lambda runner=None, cwd=None: CONTACT),
                      mock.patch.object(lq, "Pacing", lambda root, **kw: real(root, sleep=lambda s: None, **kw))):
            patch.start()
            self.addCleanup(patch.stop)
        os.makedirs(self.cfg, exist_ok=True)
        for name in ("black.txt", "allow.txt"):
            with open(os.path.join(self.cfg, name), "w") as f:
                f.write("")
            os.chmod(os.path.join(self.cfg, name), 0o600)
        plan = os.path.join(self.cfg, "crawl-plan.txt")
        with open(plan, "w") as f:
            f.write(f"[pacing]\nmin_gap_s = 0\njitter = 0\n[files]\nblacklist = {self.cfg}/black.txt\nallow = {self.cfg}/allow.txt\n")
        os.chmod(plan, 0o600)

    def serve(self, asked="Rush Defense", title="Rush Defense", revid=123, text="<div><p>Hold the ramp.</p></div>"):
        q = "/starcraft2/api.php?" + lq.query_address("starcraft2", asked).split("?", 1)[1]
        r = "/starcraft2/api.php?" + lq.parse_address("starcraft2", revid).split("?", 1)[1]
        self.srv.routes[q] = reply(200, [("Content-Encoding", "gzip"), ("ETag", '"e1"')], gz(page_json(title=title, revid=revid)), ctype="application/json")
        self.srv.routes[r] = reply(200, [("Content-Encoding", "gzip"), ("ETag", '"e2"')], gz(parse_json(title=title, text=text)), ctype="application/json")
        return q, r

    def direct(self, address):
        plan = capture_any.plan_of()
        return capture_any.capture(self.store, self.ident, address, index_root=self.index, plan=plan, limits=capture_any.limits(), allow_private=False,
                                   matcher=capture_any.load_matcher(plan, self.index))

    def paths(self):
        return [path for path, _headers in self.srv.hits]

    def book(self, out):
        return self.store.read_book(out["book_id"])

    def test_the_fetcher_sits_before_web_and_takes_every_address_of_its_host(self):
        self.assertEqual([f.name for f in fetchers.registry()], ["arxiv", "github-repo", "liquipedia-api", "web"])
        lim = capture_any.limits()
        chosen = fetchers.choose(LQ, lambda f, c: f.prepare(lim, {}, False))
        self.assertEqual((chosen[0].name, chosen[1]), ("liquipedia-api", ("starcraft2", "Rush Defense")))
        for address in ("https://liquipedia.net/starcraft2/index.php?title=Rush_Defense", "https://www.liquipedia.net/starcraft2/Rush_Defense",
                        "https://liquipedia.net/", "http://liquipedia.net/starcraft2/Rush_Defense", "https://liquipedia.net/starcraft2/%2E%2E/dota2/Heroes"):
            with self.subTest(address):
                with self.assertRaises(KbError) as caught:
                    self.direct(address)
                self.assertIn(str(caught.exception), (fetchers.HELD, fetchers.OFF_CONTACTS))
        self.assertEqual(self.srv.hits, [])
        self.assertEqual(self.store.list_books(), [])

    def test_a_redirect_from_another_site_to_the_host_is_refused_at_the_hop(self):
        self.srv.routes["/p"] = reply(302, [("Location", LQ)], b"", ctype="text/html")
        with self.assertRaises(KbError) as caught:
            self.direct("https://a.test/p")
        self.assertEqual(str(caught.exception), "refused: " + fetchers.HELD)
        self.assertEqual((self.paths(), self.store.list_books()), (["/p"], []))

    def test_with_no_git_values_nothing_is_asked(self):
        def missing(runner=None, cwd=None):
            raise webclient.Refused(lq.NO_CONTACT)
        self.serve()
        with mock.patch.object(lq, "read_contact", missing):
            with self.assertRaises(KbError) as caught:
                self.direct(LQ)
        self.assertEqual(str(caught.exception), lq.NO_CONTACT)
        self.assertEqual((self.srv.hits, self.store.list_books()), ([], []))

    def test_a_page_is_filed_with_its_source_files_keys_events_and_stage(self):
        q, r = self.serve()
        out = self.direct(LQ)
        self.assertEqual((out["status"], out["fetcher"]), ("filed", "liquipedia-api"))
        self.assertEqual(self.paths(), [q, r])
        for _path, headers in self.srv.hits:
            self.assertIn(CONTACT.text, headers["user-agent"])
        book = self.book(out)
        self.assertEqual((book["kind"], book["title"], book["identity_keys"]["url"]), ("web page", "Rush Defense", LQ))
        version = self.store.read_version(out["book_id"], out["version_id"])
        self.assertEqual(version["label"], "r123")
        source = version["source"]
        self.assertEqual(set(source), {"address_asked", "address_final", "api_address", "api_query_address", "wiki", "page_id", "revision", "retrieved",
                                       "headers", "decoded_bytes", "sha256", "bytes", "licence", "attribution", "fetcher", "title"})
        self.assertEqual(source["title"], "Rush Defense")         # kept for a resume after a stop
        self.assertEqual((source["address_final"], source["wiki"], source["page_id"], source["revision"]), (LQ, "starcraft2", 7, 123))
        self.assertEqual((source["licence"], source["attribution"], source["fetcher"]), ("CC-BY-SA 3.0", "Liquipedia", "liquipedia-api"))
        self.assertEqual(source["api_address"], lq.parse_address("starcraft2", 123))
        self.assertEqual(source["headers"]["etag"], '"e2"')
        with open(self.store.payload_path(out["book_id"], out["version_id"], "original") + "/api.json", "rb") as f:
            body = f.read()
        self.assertEqual(body, parse_json())
        self.assertEqual((source["bytes"], source["sha256"]), (len(body), __import__("hashlib").sha256(body).hexdigest()))
        with open(self.store.payload_path(out["book_id"], out["version_id"], "original") + "/page.html", "rb") as f:
            page = f.read()
        self.assertIn(b"<div><p>Hold the ramp.</p></div>", page)
        self.assertIn(b"<title>Rush Defense</title>", page)
        self.assertEqual(version["primary"], "page.html")
        self.assertEqual([e["event"] for e in self.store.read_events(out["book_id"])][-1], "filed")
        self.assertEqual(stages.read(self.store, out["book_id"], out["version_id"])["stages"]["fetched"]["status"], "done")
        self.assertEqual(self.ident.lookup("url", LQ), out["book_id"])

    def test_a_held_page_sends_no_request(self):
        self.serve()
        first = self.direct(LQ)
        hits = len(self.srv.hits)
        again = self.direct(LQ)
        self.assertEqual((again["status"], again["book_id"], len(self.srv.hits)), ("held", first["book_id"], hits))

    def test_a_redirect_title_is_filed_under_its_canonical_address_with_the_asked_one_as_an_alias(self):
        self.serve(asked="Rush defense")
        out = self.direct(OTHER)
        self.assertEqual(out["status"], "filed")
        keys = self.book(out)["identity_keys"]
        self.assertEqual(keys["url"], LQ)
        self.assertIn(OTHER, keys["url_alias"])
        self.assertEqual((self.ident.lookup("url", OTHER), self.ident.lookup("url", LQ)), (out["book_id"], out["book_id"]))

    def test_a_second_address_of_a_held_page_becomes_an_alias_with_no_parse(self):
        q, r = self.serve()
        first = self.direct(LQ)
        q2, _r2 = self.serve(asked="Rush defense")
        out = self.direct(OTHER)
        self.assertEqual((out["status"], out["book_id"]), ("duplicate", first["book_id"]))
        self.assertEqual(self.paths(), [q, r, q2])
        self.assertIn(OTHER, self.book(out)["identity_keys"]["url_alias"])
        self.assertEqual(self.ident.lookup("url", OTHER), first["book_id"])
        self.assertEqual(self.direct(OTHER)["status"], "held")

    def test_a_book_whose_fetch_failed_in_capture_url_is_filed_into(self):
        with mock.patch.object(capture_url, "fetch", side_effect=webclient.FetchError("timed out")):
            failed = capture_url.capture(self.store, self.ident, LQ)
        self.assertEqual(failed["status"], "failed")
        self.serve()
        out = self.direct(LQ)
        self.assertEqual((out["status"], out["book_id"]), ("filed", failed["book_id"]))
        self.assertEqual(stages.read(self.store, out["book_id"], out["version_id"])["stages"]["fetched"]["status"], "done")

    def test_the_crawl_files_nothing_into_the_owner_s_book(self):
        q, r = self.serve()
        owner = self.direct(LQ)
        q2, _ = self.serve(asked="Rush defense")
        out = lq.FETCHER.capture(self.store, self.ident, OTHER, lq.claim(OTHER), policy=self.policy(), auto_filed=True)
        self.assertEqual((out["status"], out["book_id"]), ("held", owner["book_id"]))
        self.assertEqual(self.paths(), [q, r, q2])
        self.assertNotIn(OTHER, self.book(owner).get("identity_keys", {}).get("url_alias", []))
        self.assertEqual(lq.FETCHER.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy(), auto_filed=True)["status"], "held")

    def test_the_contact_is_in_no_file_of_the_library_and_an_echo_files_nothing(self):
        self.serve()
        out = self.direct(LQ)
        printed = json.dumps(out)
        secrets = [v.lower().encode() for v in (NAME, MAIL)]
        for folder in (self.bulk, self.index):
            for base, _dirs, files in os.walk(folder):
                for name in files:
                    with open(os.path.join(base, name), "rb") as f:
                        data = f.read().lower()
                    for value in secrets:
                        self.assertNotIn(value, data, os.path.join(base, name))
        for value in (NAME, MAIL):
            self.assertNotIn(value, printed)
        self.serve(asked="Echo", title="Echo", revid=9, text=f"<p>{MAIL}</p>")
        with self.assertRaises(KbError) as caught:
            self.direct("https://liquipedia.net/starcraft2/Echo")
        self.assertEqual(str(caught.exception), lq.ECHOED)
        self.assertEqual(len(self.store.list_books()), 1)
        for n, (title, text) in enumerate(((NAME[:3] + "\u00ad" + NAME[3:], "<p>x</p>"), ("Split", "<p>" + NAME.replace(" ", "<br>") + "</p>"))):
            with self.subTest(title):
                self.serve(asked=f"Split {n}", title=title, revid=20 + n, text=text)
                with self.assertRaises(KbError) as caught:
                    self.direct(f"https://liquipedia.net/starcraft2/Split_{n}")
                self.assertEqual(str(caught.exception), lq.ECHOED)
                self.assertEqual(len(self.store.list_books()), 1)       # neither the title the library cleans nor the text a converter reads is filed

    def test_a_repeated_key_is_refused_and_files_nothing(self):
        escaped = "".join(f"\\u{ord(c):04x}" for c in NAME)
        self.serve()
        r = "/starcraft2/api.php?" + lq.parse_address("starcraft2", 123).split("?", 1)[1]
        body = ('{"parse": {"x": "' + escaped + '", "x": "ok", "title": "Rush Defense", "pageid": 7, "text": "<p>t</p>"}}').encode()
        self.srv.routes[r] = reply(200, [("Content-Encoding", "gzip")], gz(body), ctype="application/json")
        with self.assertRaises(KbError) as caught:
            self.direct(LQ)
        self.assertEqual(str(caught.exception), lq.BAD_ANSWER)
        self.assertEqual(self.store.list_books(), [])
        self.srv.routes[r] = reply(200, [("Content-Encoding", "gzip")], gz(b'{"parse": {"title": "Rush Defense", "pageid": 7, "text": "t", "n": NaN}}'), ctype="application/json")
        with self.assertRaises(KbError) as caught:
            self.direct(LQ)
        self.assertEqual(str(caught.exception), lq.BAD_ANSWER)

    def test_a_title_longer_than_mediawiki_s_is_not_claimed(self):
        self.assertIsNone(lq.claim("https://liquipedia.net/starcraft2/" + "%27" * 256))
        self.assertIsNotNone(lq.claim("https://liquipedia.net/starcraft2/" + "%27" * 255))
        long = lq.claim("https://liquipedia.net/starcraft2/" + "%27" * 255)
        self.assertTrue(lq.page_address(*long))
        self.assertEqual(lq.FETCHER.held_key(long)[0], "url")

    def test_a_larger_gap_of_the_crawl_plan_is_kept_by_the_pacing_file(self):
        made = []
        real = REAL_PACING
        self.serve()
        with mock.patch.object(lq, "Pacing", lambda root, **kw: made.append(kw) or real(root, sleep=lambda s: None, **kw)):
            lq.FETCHER.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy(gap=7.0), auto_filed=True)
        self.assertEqual(made, [{"gap": 7.0}])
        self.assertEqual(real(self.index, gap=7.0)._gap, 7.0)
        self.assertEqual(real(self.index, gap=0.5)._gap, lq.GAP_S)
        self.assertEqual(real(self.index, gap=900)._gap, lq.MAX_WAIT_S)

    def test_a_stopped_book_of_the_canonical_address_is_resumed_with_no_parse(self):
        with mock.patch.object(capture_url, "fetch", side_effect=webclient.FetchError("timed out")):
            failed = capture_url.capture(self.store, self.ident, LQ)                  # a book of the canonical address, unfinished
        q2, _ = self.serve(asked="Rush defense")
        adopted = {"status": "held", "book_id": failed["book_id"], "version_id": failed["version_id"]}
        with mock.patch.object(capture_url, "_resume", return_value=adopted) as resume:   # as if its payload was filed before a stop
            out = self.direct(OTHER)
        self.assertEqual((out["status"], out["book_id"]), ("held", failed["book_id"]))
        self.assertEqual(resume.call_args[0][2], failed["book_id"])
        self.assertEqual(self.paths(), [q2])                                         # the query only: no parse is asked
        self.assertIn(OTHER, self.store.read_book(failed["book_id"])["identity_keys"]["url_alias"])
        self.assertEqual(self.ident.lookup("url", OTHER), failed["book_id"])

    def filed_then_stopped(self, address=LQ):
        """A capture of `address` that filed its page and stopped before anything after the filing was written. Returns the book."""
        self.serve()
        real = self.store.file_payload

        def filed(*a, **k):
            real(*a, **k)
            raise OSError("stopped")
        with mock.patch.object(self.store, "file_payload", side_effect=filed), self.assertRaises(OSError):
            lq.capture(self.store, self.ident, address, lq.claim(address), policy=self.policy())
        (book,) = self.store.list_books()
        self.assertEqual(self.store.read_book(book)["title"], "")
        return book

    def finished(self, book, title):
        root = self.store.read_book(book)
        version = root["current_version"]
        digest = self.store.read_version(book, version)["source"]["sha256"]
        self.assertEqual(stages.read(self.store, book, version)["stages"]["fetched"]["status"], "done")
        self.assertEqual((root["kind"], root["title"]), ("web page", title))
        self.assertIn(digest, root["identity_keys"].get("sha256", []))
        self.assertEqual([e["event"] for e in self.store.read_events(book)].count("filed"), 1)

    def set_source_title(self, book, value):
        version = self.store.read_book(book)["current_version"]
        source = dict(self.store.read_version(book, version)["source"])
        if value is None:
            source.pop("title", None)
        else:
            source["title"] = value
        self.store.set_version_source(book, version, source)

    def test_a_resumed_capture_gets_the_page_s_title(self):
        # the plan `2026-12-31-close-what-a-stopped-or-broken-capture-leaves-behind`, Increment B
        book = self.filed_then_stopped()
        out = lq.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy())
        self.assertEqual((out["status"], out["book_id"]), ("held", book))
        self.finished(book, "Rush Defense")

    def test_a_capture_of_another_address_that_resumes_the_page_gets_its_title(self):
        book = self.filed_then_stopped()
        self.set_source_title(book, None)                       # only the query of this capture can give it
        self.serve(asked="Rush defense")
        out = lq.capture(self.store, self.ident, OTHER, lq.claim(OTHER), policy=self.policy())
        self.assertEqual((out["status"], out["book_id"]), ("held", book))
        self.finished(book, "Rush Defense")

    def left_empty(self, value):
        book = self.filed_then_stopped()
        self.set_source_title(book, value)
        out = lq.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy())
        self.assertEqual((out["status"], out["book_id"]), ("held", book))
        self.finished(book, "")

    def test_a_source_with_no_title_leaves_the_title_empty(self):
        self.left_empty(None)                                    # a page filed before the title was kept in its source

    def test_a_source_title_that_is_not_text_leaves_the_title_empty_and_does_not_fail(self):
        self.left_empty(5)

    def test_a_source_title_that_is_a_list_leaves_the_title_empty_and_does_not_fail(self):
        self.left_empty(["Rush Defense"])

    def test_a_payload_that_fails_its_check_gets_no_title(self):
        book = self.filed_then_stopped()
        version = self.store.read_book(book)["current_version"]
        path = self.store.payload_dir(book, version, "original")
        os.chmod(path, 0o700)
        os.chmod(os.path.join(path, "page.html"), 0o600)
        with open(os.path.join(path, "page.html"), "wb") as f:
            f.write(b"damaged")
        out = lq.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy())
        self.assertEqual(out["status"], "failed")
        self.assertEqual(self.store.read_book(book)["title"], "")

    def test_a_put_off_after_the_query_is_marked_as_sent_and_one_before_it_is_not(self):
        self.serve()
        with mock.patch.object(lq, "parse", side_effect=webclient.Refused(lq.PACING_BUSY)):
            with self.assertRaises(webclient.Refused) as caught:
                lq.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy())
        self.assertEqual((str(caught.exception), getattr(caught.exception, "sent", False)), (lq.PACING_BUSY, True))
        with mock.patch.object(lq, "query", side_effect=webclient.Refused(lq.PACING_BUSY)):
            with self.assertRaises(webclient.Refused) as caught:
                lq.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy())
        self.assertEqual((str(caught.exception), getattr(caught.exception, "sent", False)), (lq.PACING_BUSY, False))

    def test_a_canonical_title_whose_stored_form_holds_the_name_s_words_is_refused_and_nothing_is_filed(self):
        for title in ("Testa.Own\u00aderly", "Testa.Own\u200berly", "Testa\u00b7Own\u2060erly", "Testa.Own\ue000erly", "Testa.\uff2fwnerly", "\U0001d413esta.Ownerly"):
            with self.subTest(ascii(title)):
                lq._reset_pacing()
                self.serve(title=title)
                with self.assertRaises(webclient.Refused) as caught:
                    lq.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy())
                self.assertEqual(str(caught.exception), lq.ECHOED)
                self.assertIsNone(self.ident.lookup("url", LQ))

    def test_a_canonical_title_that_holds_the_name_s_words_is_refused_and_nothing_is_filed(self):
        self.serve(title="Testa\u0305Ownerly")
        with self.assertRaises(webclient.Refused) as caught:
            lq.capture(self.store, self.ident, LQ, lq.claim(LQ), policy=self.policy())
        self.assertEqual(str(caught.exception), lq.ECHOED)
        self.assertIsNone(self.ident.lookup("url", LQ))

    def test_with_no_policy_the_capture_refuses(self):
        with self.assertRaises(webclient.Refused) as caught:
            lq.capture(self.store, self.ident, LQ, lq.claim(LQ))
        self.assertEqual(str(caught.exception), lq.NO_POLICY)


from engine.tests.test_convert import ConvertCase  # noqa: E402  (here: its helpers only, no test of its own)
from engine.tests.test_convert_run import approve  # noqa: E402


@unittest.skipUnless(os.path.isdir(__import__("kb").convert_html.VENV), "engine/.venv is not built")
class ConvertPage(ConvertCase):
    """The page the capture builds is scanned and converted as any page: by the real scan tool and both real extractors."""

    def test_the_built_page_is_scanned_and_converted_by_both_extractors(self):
        from kb import approvals, convert, convert_html, scan
        article = ("<div class='mw-parser-output'><h2>Overview</h2>"
                   + "".join(f"<p>Paragraph {n} of the guide says how to hold the ramp against an early rush, with the units and the timings it needs.</p>" for n in range(8))
                   + "<ul><li>Build a wall at the top of the ramp.</li><li>Keep a unit at the gap.</li></ul></div>")
        approve([approvals.builtin_scan_entry(), convert_html.trafilatura_entry(), convert_html.std_entry()])
        book, version = self.file_original(data=lq.page_html("Rush Defense", article), scanned=None)
        self.assertEqual(scan.scan_version(self.store, book, version)["status"], "done")
        self.assertEqual(convert.convert_version(self.store, book, version)["status"], "done")
        v = self.store.read_version(book, version)
        self.assertEqual(sorted(c["tool"] for c in v["conversions"]), ["kb-html-std", "trafilatura"])
        _, conversion, _ = convert.load_in_use(self.store, book, version)
        self.assertIn("Paragraph 7 of the guide", conversion.text)

    def test_what_a_converter_would_join_again_is_refused_before_it_is_filed(self):
        from kb import approvals, convert, convert_html, scan, textutil
        approve([approvals.builtin_scan_entry(), convert_html.trafilatura_entry(), convert_html.std_entry()])
        filler = "".join(f"<p>Paragraph {n} of the guide says how to hold the ramp against an early rush, with the units and the timings it needs.</p>" for n in range(8))
        fullwidth = "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in MAIL)
        splits = {"soft hyphen": MAIL[:5] + "\u00ad" + MAIL[5:], "zero-width space": MAIL[:5] + "\u200b" + MAIL[5:], "word joiner": NAME[:3] + "\u2060" + NAME[3:],
                  "reference": MAIL[:5] + "&shy;" + MAIL[5:], "line break": NAME.replace(" ", "<br>"), "cells": "<table><tr><td>" + NAME.replace(" ", "</td><td>") + "</td></tr></table>",
                  "span": MAIL[:4] + "<span>" + MAIL[4:9] + "</span>" + MAIL[9:], "fullwidth": fullwidth, "control": MAIL[:5] + "\u0001" + MAIL[5:]}
        joined = []
        for what, split in splits.items():
            with self.subTest(what):
                article = f"<div class='mw-parser-output'><h2>Overview</h2>{filler}<p>Ask {split} for the replays.</p></div>"
                book, version = self.file_original(data=lq.page_html("Rush Defense", article), scanned=None)
                if scan.scan_version(self.store, book, version)["status"] != "done" or convert.convert_version(self.store, book, version)["status"] != "done":
                    continue
                _, conversion, _ = convert.load_in_use(self.store, book, version)
                folded = " ".join(conversion.text.split()).casefold()
                if any(v.casefold() in folded for v in (NAME, MAIL)):
                    joined.append(what)
                    self.assertTrue(lq._repeats({"parse": {"text": article}}, CONTACT), what)   # what the converter joins again, the check of the answer refuses
                self.assertTrue(lq._repeats({"parse": {"text": article}}, CONTACT), what)
                self.assertTrue(lq._repeats({"parse": {"title": textutil.clean(split, 300)}}, CONTACT), what)
        self.assertTrue(joined)                                    # the converter does join some of them: the check is of something real

    def test_a_conversion_that_joins_the_contact_again_is_not_kept(self):
        from kb import approvals, convert, convert_html, index, scan
        approve([approvals.builtin_scan_entry(), convert_html.trafilatura_entry(), convert_html.std_entry()])
        patch = mock.patch.object(lq, "read_contact", lambda runner=None, cwd=None: CONTACT)
        patch.start()
        self.addCleanup(patch.stop)
        filler = "".join(f"<p>Paragraph {n} of the guide says how to hold the ramp against an early rush, with the units and the timings it needs.</p>" for n in range(8))
        splits = {"style": MAIL[:5] + "<style>x</style>" + MAIL[5:], "script": NAME[:3] + "<script>x</script>" + NAME[3:],
                  "hidden": MAIL[:5] + '<span style="display:none">x</span>' + MAIL[5:], "aria-hidden": NAME[:3] + '<span aria-hidden="true">x</span>' + NAME[3:],
                  "template": MAIL[:5] + "<template>x</template>" + MAIL[5:], "time": NAME[:3] + "<time>x</time>" + NAME[3:],
                  "a comment holding >": MAIL[:5] + "<!-- > -->" + MAIL[5:], "an attribute holding >": NAME[:3] + '<i title=">"></i>' + NAME[3:],
                  "a reference and a style": MAIL[:3] + "&shy;" + MAIL[3:6] + "<style>x</style>" + MAIL[6:], "noscript": MAIL[:5] + "<noscript>x</noscript>" + MAIL[5:],
                  "a style and a line break after the @": "testa.owner-91@<style>q</style><br>example.test",
                  "a style before a spaced @": "testa.owner-91<style>q</style> @example.test",
                  "a hidden element before a dot": 'Testa<span aria-hidden="true">q</span>.Ownerly'}
        for mark in ("\u0305", "\u0903", "\u20dd", "\u2100", "\u2122", "\u19b0"):
            splits[f"a mark {ord(mark):04x} between the words"] = f"Testa{mark}Ownerly"
        splits["a mark and an accent"] = "Te\u0301sta\u0305Ownerly"
        splits["a mark in the email"] = "testa\u0305owner-91@example.test"
        third = ("a style and a line break after the @", "a style before a spaced @", "a hidden element before a dot") + tuple(w for w in splits if w.startswith("a mark"))
        refused = []
        for what, split in splits.items():
            with self.subTest(what):
                article = f"<div class='mw-parser-output'><h2>Overview</h2>{filler}<p>Ask {split} for the replays.</p></div>"
                book, version = self.file_original(data=lq.page_html("Rush Defense", article), scanned=None, title="")
                self.store.set_version_source(book, version, {"fetcher": "liquipedia-api"})
                self.assertEqual(scan.scan_version(self.store, book, version)["status"], "done")
                result = convert.convert_version(self.store, book, version)
                v = self.store.read_version(book, version)
                if result["status"] == "failed":
                    self.assertEqual(result["reason"], convert.SENT_VALUE)
                    self.assertEqual((v["conversions"], v["conversion_in_use"], self.store.read_book(book)["title"]), ([], None, ""))
                    with self.assertRaises(KbError):
                        index.index_version(self.store, book, version)    # nothing of it reaches the index
                    refused.append(what)
                    continue
                self.assertEqual(result["status"], "done")                 # what no converter joined is kept, and holds neither value
                for record in v["conversions"]:
                    conversion = convert.load_conversion(self.store, book, version, record)
                    folded = " ".join(" ".join(b.text for b in conversion.blocks).split()).casefold()
                    for value in (NAME, MAIL):
                        self.assertNotIn(value.casefold(), folded, what)
        self.assertIn("style", refused)                                    # the second look's splits are joined by the converters, and refused
        self.assertIn("a comment holding >", refused)
        for what in third:
            self.assertIn(what, refused)                                   # the third look's: the words in order, as the index reads them

    def test_the_words_of_a_value_in_an_answer_are_refused_at_the_fetch(self):
        spellings = {"a space before the @": "testa.owner-91 @example.test", "a line break after the @": "testa.owner-91@\nexample.test",
                     "a space inside": "testa.owner -91@example.test", "a table cell": "<td>testa.owner-91@</td><td>example.test</td>",
                     "the name joined by a dot": "Testa.Ownerly", "a precomposed accent": "T\u00e9sta Ownerly",
                     "a combining accent": "Te\u0301sta Ownerly", "an accent in the email": "t\u00e9sta.owner-91@example.test",
                     "a reference for the dot": "Testa&#46;Ownerly"}
        for what, text in spellings.items():
            with self.subTest(what):
                self.assertTrue(lq._repeats({"parse": {"text": f"<p>Ask {text} for the replays.</p>"}}, CONTACT))
        for mark in ("\u0305", "\u0903", "\u20dd", "\u2100", "\u2122", "\u19b0"):
            with self.subTest(hex(ord(mark))):
                self.assertTrue(lq._repeats({"parse": {"text": f"<p>Ask Testa{mark}Ownerly for the replays.</p>"}}, CONTACT))
                self.assertTrue(lq._repeats({"query": {"pages": [{"title": f"Testa{mark}Ownerly"}]}}, CONTACT))      # the title a capture stores
        for text in ("Testa.\uff2fwnerly", "\U0001d413esta.Ownerly", "\uff34\uff45\uff53\uff54\uff41.Ownerly", "Testa.Own&shy;erly"):
            with self.subTest(ascii(text)):
                self.assertTrue(lq._repeats({"parse": {"text": f"<p>Ask {text} for the replays.</p>"}}, CONTACT))     # folded and cleaned forms, as words
        for text in ("testa.owner-911@example.test", "Testa met an Ownerly"):
            with self.subTest(text):
                self.assertFalse(lq._repeats({"parse": {"text": f"<p>{text}</p>"}}, CONTACT))


if __name__ == "__main__":
    unittest.main()
