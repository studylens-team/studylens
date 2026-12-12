"""The tool execution trace: what the Harness did on each turn (contracts/trace.json).

Run: USE_MOCKS=1 python -m pytest -q tests/test_trace.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import types
from pathlib import Path
from unittest import mock

from backend.harness import flow, memory, trace as tracing
from tests.test_tutor_rules import TempDb

ROOT = Path(__file__).resolve().parent.parent
TOOLS = {"transcribe", "read_photo", "check_work", "write_hint", "new_exercise", "speak"}


class TraceOverHttpTest(TempDb):
    def trace(self, limit=10):
        r = self.client.get(f"/student/s1/trace?limit={limit}")
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_each_ask_leaves_one_turn_with_its_tools_and_decision(self):
        for mode in ("hint", "check", "exercise"):
            self.ask(mode)
        body = self.trace()
        self.assertEqual(body["student_id"], "s1")
        turns = body["turns"]
        self.assertEqual([t["mode"] for t in turns], ["exercise", "check", "hint"])  # newest first
        for t in turns:
            self.assertEqual(t["route"], "ask")
            self.assertTrue(t["decision"], t)
            self.assertTrue(t["reply"])
            self.assertIsInstance(t["total_ms"], int)
            self.assertTrue(t["steps"])
            for step in t["steps"]:
                self.assertEqual(set(step), {"tool", "ms", "ok", "summary"})
                self.assertIn(step["tool"], TOOLS)
                self.assertTrue(step["ok"])
        self.assertIn("check_work", [s["tool"] for s in turns[1]["steps"]])
        self.assertIn("new_exercise", [s["tool"] for s in turns[0]["steps"]])
        self.assertIn("exercise", turns[0]["decision"])

    def test_the_trace_keeps_no_expected_answer_or_explanation(self):
        self.ask("check")
        self.ask("exercise")
        stored = json.dumps(self.trace())
        expected = json.loads((ROOT / "fixtures/demo/codex_exercise.json").read_text())["expected_answer"]
        self.assertNotIn(str(expected), stored)
        self.assertNotIn("expected_answer", stored)
        self.assertNotIn("explanation", stored)
        self.assertNotIn("fake-jpeg", stored)

    def test_limit_is_clamped_and_unknown_student_is_empty(self):
        for _ in range(3):
            self.ask("hint")
        self.assertEqual(len(self.trace(limit=2)["turns"]), 2)
        self.assertEqual(len(self.trace(limit=0)["turns"]), 1)
        self.assertEqual(self.client.get("/student/nobody/trace").json(), {"student_id": "nobody", "turns": []})

    def test_a_failing_tool_is_in_the_trace(self):
        broken = types.SimpleNamespace(transcribe=mock.Mock(side_effect=RuntimeError("404 model not found")))
        with mock.patch.object(flow, "_tools", return_value=broken), self.assertLogs("studylens.ask", "ERROR"):
            flow.handle_ask(b"photo", b"audio", "s1", "s-1", "check", False)
        turn = self.trace()["turns"][0]
        self.assertEqual(turn["steps"][0]["tool"], "transcribe")
        self.assertFalse(turn["steps"][0]["ok"])
        self.assertIn("404 model not found", turn["steps"][0]["summary"])
        self.assertIn("a tool failed", turn["decision"])

    def test_the_contract_lists_the_route(self):
        contract = json.loads((ROOT / "contracts" / "trace.json").read_text())
        self.assertIn("GET /student/{student_id}/trace", contract["endpoints"])


class LiveTraceTest(TempDb):
    def test_a_live_turn_is_traced_and_a_quiet_proactive_turn_is_not(self):
        flow.live_turn("check", b"photo", "is this right?", "s1", "live-1", True)
        turns = memory.get_traces("s1")
        self.assertEqual(len(turns), 1)
        self.assertEqual(turns[0]["route"], "live")
        right = types.SimpleNamespace(
            read_photo=lambda photo: "f(x) = x^2\nf'(x) = 2x",
            check_work=lambda page, question, attempt=1: {"correct": True, "concept": "derivatives", "mistake": None,
                                               "step": None, "error_type": None, "explanation": ""})
        quiet = flow.live_turn("check", b"photo", "", "s1", "live-1", True, proactive=True, tools=right)
        self.assertFalse(quiet["speak"])
        self.assertEqual(len(memory.get_traces("s1")), 1)

    def test_decide_outside_a_turn_does_nothing(self):
        self.assertIsNone(tracing.CURRENT.get())
        tracing.decide("nothing to note")
        self.assertIsNone(tracing.CURRENT.get())


class SummaryTest(TempDb):
    def test_summaries_are_short_and_safe(self):
        long = "x" * 500
        self.assertLessEqual(len(tracing.summarize("transcribe", long)), tracing.MAX_TEXT + 10)
        line = tracing.summarize("new_exercise", {"exercise": "Derive x^2", "expected_answer": "2x",
                                                   "target_mistake": "power rule"})
        self.assertNotIn("2x", line)
        check = tracing.summarize("check_work", {"correct": False, "step": "2", "error_type": "method",
                                                 "mistake": "sign", "concept": "derivatives",
                                                 "explanation": "the answer is 6x"})
        self.assertNotIn("6x", check)
        self.assertIn("step 2", check)
