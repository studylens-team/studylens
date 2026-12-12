"""How the error grid words a real model's answer: "Step 2" and a trailing full stop.

Run: python -m pytest -q tests/test_ask_wording.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import types
from unittest import mock

from backend.harness import flow
from tests.test_tutor_rules import TempDb

REAL = {"concept": "linear equations", "mistake": "the 3 only multiplies the x: 3x - 4.", "step": "Step 2"}


class WhereAndMistakeTest(TempDb):
    def test_where_keeps_a_step_word_the_model_already_gave(self):
        self.assertEqual(flow._where("Step 2"), "step 2")
        self.assertEqual(flow._where("STEP 3"), "step 3")
        self.assertEqual(flow._where(2), "step 2")
        self.assertEqual(flow._where("2"), "step 2")
        self.assertEqual(flow._where(None), "your last step")
        self.assertEqual(flow._where(""), "your last step")

    def test_trailing_punctuation_is_dropped(self):
        self.assertEqual(flow._no_end_punctuation("3x - 4."), "3x - 4")
        self.assertEqual(flow._no_end_punctuation("sign changed!  "), "sign changed")
        self.assertEqual(flow._no_end_punctuation("x = -2"), "x = -2")

    def test_the_three_replies_read_cleanly(self):
        tools = types.SimpleNamespace(write_hint=lambda page, q, detected: "Which terms does the 3 multiply?")
        replies = [flow._diagnosis(tools, "inattention", "page", "q", REAL, "s1"),
                   flow._diagnosis(tools, "habit", "page", "q", REAL, "s1", {"count": 1, "last_seen": None}),
                   flow._diagnosis(tools, "method", "page", "q", REAL, "s1")]
        for reply in replies:
            self.assertNotIn("step Step", reply)
            self.assertNotIn("..", reply)
            self.assertIn("3x - 4", reply)
        self.assertTrue(replies[0].startswith("Small slip in step 2: the 3 only multiplies the x: 3x - 4. Fix"))
        self.assertTrue(replies[2].startswith("Let's pause on step 2: the 3 only multiplies the x: 3x - 4. Which"))


class ToolErrorIsLoggedTest(TempDb):
    def test_a_failing_tool_is_logged_and_the_app_gets_the_fallback(self):
        broken = types.SimpleNamespace(transcribe=mock.Mock(side_effect=RuntimeError("404 model not found")))
        with mock.patch.object(flow, "_tools", return_value=broken), \
                self.assertLogs("studylens.ask", level="ERROR") as logs:
            reply = flow.handle_ask(b"\xff\xd8photo-bytes", b"audio", "s1", "s-1", "check", False)
        self.assertIn("ask: tool failed", logs.output[0])
        self.assertIn("404 model not found", logs.output[0])
        self.assertNotIn("photo-bytes", "\n".join(logs.output))
        self.assertEqual(reply, flow._fallback("tool_error"))
