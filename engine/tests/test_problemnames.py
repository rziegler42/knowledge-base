"""Names that fields use for a sub-problem (plan `2026-12-16-suggest-what-other-fields-call-a-problem`, Increment A)."""

import json
import os
import unittest
from unittest import mock

from engine.tests import ENGINE_DIR  # noqa: F401  (puts the engine on the path)

from kb import KbError, models, problemnames


def entry(server="home", **kw):
    return {"bridge": "ask-ollama", "server": server, "model": "some:8b", **kw}


def config(task="chatty", chat_server="home", **kw):
    tasks = {"card-embed": "emb"}
    if task:
        tasks["problem-names"] = task
    return {"models_on": True, "tasks": tasks,
            "models": {"chatty": entry(chat_server, **kw), "emb": entry(kind="embedding", dimension=4)}}


class ProposeTest(unittest.TestCase):
    def propose(self, values=None, subs=("first", "second"), seconds=30, cfg=None, error=None):
        self.calls = []

        def run_job(cfg, name, prompt, job, launcher=None, root=None, wait=None):
            self.calls.append({"cfg": cfg, "name": name, "prompt": prompt, "job": job, "wait": wait})
            if error:
                raise error
            return {"values": values or {}}

        with mock.patch.object(models, "run_job", run_job):
            return problemnames.propose(config() if cfg is None else cfg, list(subs), seconds)

    def test_names_come_back_by_the_number_of_their_sub_problem(self):
        got = self.propose({"sub_1": ["censored survival time", "right censoring"], "sub_2": ["anytime algorithm"]})
        self.assertEqual(got, ({1: ["censored survival time", "right censoring"], 2: ["anytime algorithm"]}, None))

    def test_one_call_is_made_with_the_sub_problems_in_the_prompt(self):
        self.propose({"sub_1": ["anytime algorithm"]}, subs=("meet a deadline", "share an income"))
        self.assertEqual(len(self.calls), 1)
        self.assertIn("1. meet a deadline", self.calls[0]["prompt"])
        self.assertIn("2. share an income", self.calls[0]["prompt"])
        self.assertEqual(self.calls[0]["name"], "chatty")

    def test_a_line_break_in_a_sub_problem_does_not_make_a_line_of_the_prompt(self):
        self.propose(subs=("one\n2. forged",))
        self.assertIn("1. one 2. forged", self.calls[0]["prompt"])

    def test_the_time_given_is_the_entrys_timeout_and_the_wait(self):
        cfg = config(timeout=600)
        self.propose(seconds=41.7, cfg=cfg)
        self.assertEqual(self.calls[0]["cfg"]["models"]["chatty"]["timeout"], 41)
        self.assertEqual(self.calls[0]["wait"], 41.7)
        self.assertEqual(cfg["models"]["chatty"]["timeout"], 600)

    def test_a_shorter_timeout_of_the_entry_stays(self):
        self.propose(seconds=50, cfg=config(timeout=20))
        self.assertEqual(self.calls[0]["cfg"]["models"]["chatty"]["timeout"], 20)

    def test_what_is_not_a_plain_name_of_two_to_six_words_is_dropped(self):
        for bad in ("censoring", "one two three four five six seven", "see http://example.org", "rm -rf; echo", "a/b testing", "x" * 50 + " " + "y" * 40, "it's late"):
            with self.subTest(bad):
                self.assertEqual(self.propose({"sub_1": [bad, "anytime algorithm"]}, subs=("s",))[0], {1: ["anytime algorithm"]})

    def test_hyphens_and_digits_are_allowed_and_spaces_are_folded(self):
        self.assertEqual(self.propose({"sub_1": ["  multi-armed   bandit ", "2 sample test"]}, subs=("s",))[0], {1: ["multi-armed bandit", "2 sample test"]})

    def test_at_most_three_names_and_a_name_once_whatever_its_case(self):
        got = self.propose({"sub_1": ["anytime algorithm", "Anytime Algorithm", "deadline scheduling", "imprecise computation", "bounded rationality"]}, subs=("s",))
        self.assertEqual(got[0], {1: ["anytime algorithm", "deadline scheduling", "imprecise computation"]})

    def test_names_for_a_sub_problem_that_was_not_asked_are_dropped(self):
        self.assertEqual(self.propose({"sub_1": ["anytime algorithm"], "sub_3": ["queueing theory"]}, subs=("s",))[0], {1: ["anytime algorithm"]})

    def test_no_usable_name_is_a_reason(self):
        names, reason = self.propose({"sub_1": ["censoring"]}, subs=("s",))
        self.assertEqual(names, {})
        self.assertIn("no name", reason)

    def test_an_unset_task_makes_no_call(self):
        names, reason = self.propose(cfg=config(task=None))
        self.assertEqual((names, self.calls), ({}, []))
        self.assertIn("problem-names", reason)

    def test_a_chat_model_on_another_server_than_the_embedding_model_makes_no_call(self):
        names, reason = self.propose(cfg=config(chat_server="elsewhere"))
        self.assertEqual((names, self.calls), ({}, []))
        self.assertIn("same server", reason)

    def test_a_failed_call_is_a_reason_without_the_words_of_the_failure(self):
        names, reason = self.propose(error=KbError("the bridge said SECRET"))
        self.assertEqual(names, {})
        self.assertIn("did not answer", reason)
        self.assertNotIn("SECRET", reason)

    def test_a_refused_answer_is_a_reason_without_the_answer(self):
        names, reason = self.propose(error=models.AnswerRefused("bad", "SECRET", {}, "problem-names"))
        self.assertEqual(names, {})
        self.assertIn("could not be read", reason)
        self.assertNotIn("SECRET", reason)

    def test_one_overlong_name_does_not_cost_the_others(self):
        answer = json.dumps({"sub_1": ["anytime algorithm", "word " * 100]})
        with mock.patch.object(models, "call", lambda *a, **k: {"model": "m", "reply": answer, "usage": {"input_tokens": 1, "output_tokens": 1}}):
            self.assertEqual(problemnames.propose(config(), ["s"], 30), ({1: ["anytime algorithm"]}, None))

    def test_the_schema_file_holds_the_fields_of_the_job(self):
        with open(os.path.join(ENGINE_DIR, "kb", "schemas", problemnames.JOB.schema)) as f:
            schema = json.load(f)
        self.assertEqual(set(schema["properties"]), set(problemnames.JOB.shape))


class WaitTest(unittest.TestCase):
    def limit_of(self, **kw):
        seen = []

        def run(argv, data, root, limit):
            seen.append(limit)
            return 0, b"", b"", "time"

        with mock.patch.object(models, "_run", run), mock.patch.object(models, "_launcher", lambda p: "/wb"), self.assertRaises(KbError):
            models.call(config(timeout=100), "chatty", "hello", root="/", **kw)
        return seen[0]

    def test_a_wait_shortens_how_long_the_engine_waits_for_the_bridge(self):
        self.assertEqual(self.limit_of(wait=30), 30)

    def test_a_wait_never_lengthens_it(self):
        self.assertEqual(self.limit_of(wait=1000), 100 + models.GRACE)

    def test_without_a_wait_it_is_as_before(self):
        self.assertEqual(self.limit_of(), 100 + models.GRACE)


if __name__ == "__main__":
    unittest.main()
