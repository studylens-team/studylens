"""Harness with real tools (faked here, no network), real audio and replies to partial tool output.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from backend import main
from backend.harness import flow, memory
from backend.harness.guard import leaks_answer

FILES = {"photo": ("page.jpg", b"jpeg", "image/jpeg"), "audio": ("q.m4a", b"m4a", "audio/m4a")}


def fake_real(check_result, exercise=None):
    """A stand-in for backend/tools/real.py with the six agreed functions."""
    m = types.ModuleType("backend.tools.real")
    m.transcribe = lambda audio: "Is step 2 right?"
    m.read_photo = lambda photo: "f'(x) = 2x cos(x)"
    m.check_work = lambda page, question, attempt=0: dict(check_result)
    m.write_hint = lambda page, question, detected: "Which rule applies to a product?"
    m.new_exercise = lambda concept, mistake: dict(exercise or {
        "concept": concept, "target_mistake": mistake, "exercise": "Differentiate x^3 cos(x).",
        "expected_answer": "3x^2 cos(x) - x^3 sin(x)", "hint": "Use the product rule."})
    m.speak = lambda text, session_id: f"/audio/{session_id}-real.mp3"
    return m


SEED = {"student_id": "s1", "records": [
    {"concept": "derivatives", "mistake_type": "product rule forgotten", "count": 1,
     "last_seen": "2026-12-11T17:30:00Z", "mastered": False}]}
MISTAKE_NO_STEP = {"concept": "derivatives", "mistake": "product rule forgotten", "step": None,
                   "correct": False, "explanation": ""}
EMPTY_EXERCISE = {"concept": "derivatives", "target_mistake": "product rule forgotten",
                  "exercise": "", "expected_answer": "x", "hint": ""}


class RealModeTest(unittest.TestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {
            "USE_MOCKS": "0", "DATABASE_PATH": os.path.join(tempfile.mkdtemp(), "real.db")})
        self._env.start()
        self.client = TestClient(main.app)

    def tearDown(self):
        self._env.stop()
        sys.modules.pop("backend.tools.real", None)
        import backend.tools
        if hasattr(backend.tools, "real"):
            del backend.tools.real

    def use_real(self, module):
        sys.modules["backend.tools.real"] = module
        import backend.tools
        backend.tools.real = module

    def ask(self, mode):
        r = self.client.post("/ask", files=FILES,
                             data={"student_id": "s1", "session_id": "r1", "mode": mode})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_real_tools_are_used_when_mocks_are_off(self):
        self.use_real(fake_real({"concept": "derivatives", "mistake": "product rule forgotten",
                                 "step": "2", "correct": False, "explanation": "server only"}))
        body = self.ask("check")
        self.assertEqual(body["reply_audio_url"], "/audio/r1-real.mp3")
        self.assertTrue(body["memory_updated"])
        self.assertNotIn("server only", json.dumps(body))

    def test_mistake_without_concept_gets_a_clear_reply(self):
        self.use_real(fake_real({"concept": None, "mistake": None, "step": None,
                                 "correct": False, "explanation": ""}))
        body = self.ask("check")
        self.assertEqual(body["reply_text"], flow.UNCLEAR_MISTAKE)
        self.assertFalse(body["memory_updated"])
        self.assertNotIn("error", body)
        self.assertEqual(memory.get_records("s1"), [])

    def test_correct_without_concept_says_looks_right(self):
        memory.seed({"student_id": "s1", "records": [
            {"concept": "derivatives", "mistake_type": "product rule forgotten", "count": 1,
             "last_seen": "2026-12-11T17:30:00Z", "mastered": False}]})
        before = memory.get_records("s1")
        self.use_real(fake_real({"concept": None, "mistake": None, "step": None,
                                 "correct": True, "explanation": ""}))
        body = self.ask("check")
        self.assertEqual(body["reply_text"], flow.LOOKS_RIGHT)
        self.assertFalse(body["memory_updated"])
        self.assertNotIn("error", body)
        self.assertEqual(memory.get_records("s1"), before)

    def test_exercise_answer_stays_on_server_and_blocks_leaking_hints(self):
        leaky = fake_real({"concept": "derivatives", "mistake": "product rule forgotten",
                           "step": "2", "correct": False, "explanation": ""})
        self.use_real(leaky)
        self.ask("check")
        ex = self.client.post("/exercises", json={"student_id": "s1"}).json()
        self.assertNotIn("3x^2 cos(x) - x^3 sin(x)", json.dumps(ex))
        self.assertEqual(memory.last_expected_answer("s1"), "3x^2 cos(x) - x^3 sin(x)")
        # A hint that repeats the stored answer is replaced.
        leaky.write_hint = lambda page, question, detected: "It's 3x² cos(x) − x³ sin(x)... almost: 3x^2 cos(x) - x^3 sin(x)"
        hint = self.ask("hint")["reply_text"]
        self.assertFalse(leaks_answer(hint, "3x^2 cos(x) - x^3 sin(x)"))

    def test_real_audio_is_served_from_audio_dir_only(self):
        main.AUDIO_DIR.mkdir(parents=True, exist_ok=True)
        f = main.AUDIO_DIR / "r1-test.mp3"
        f.write_bytes(b"ID3")
        try:
            self.assertEqual(self.client.get("/audio/r1-test.mp3").status_code, 200)
            self.assertEqual(self.client.get("/audio/missing.mp3").status_code, 404)
            self.assertEqual(self.client.get("/audio/..%2F.env").status_code, 404)
        finally:
            f.unlink()

    def test_missing_real_tools_fall_back(self):
        import backend.tools
        if hasattr(backend.tools, "real"):
            del backend.tools.real
        sys.modules["backend.tools.real"] = None  # makes the import fail
        body = self.ask("hint")
        self.assertEqual(body["error"], "tools_not_available")

    def test_mistake_without_step_points_at_last_step(self):
        self.use_real(fake_real(MISTAKE_NO_STEP))
        reply = self.ask("check")["reply_text"]
        self.assertNotIn("None", reply)
        self.assertTrue(reply.startswith("Let's pause on your last step: product rule forgotten."))

    def test_empty_exercise_in_ask_is_a_tool_error(self):
        memory.seed(SEED)
        self.use_real(fake_real(MISTAKE_NO_STEP, exercise=EMPTY_EXERCISE))
        body = self.ask("exercise")
        self.assertEqual(body["reply_text"], flow.FALLBACK)
        self.assertEqual(body["error"], "tool_error")
        self.assertIsNone(memory.last_expected_answer("s1"))

    def test_empty_exercise_in_exercises_route_returns_fallback(self):
        memory.seed(SEED)
        self.use_real(fake_real(MISTAKE_NO_STEP, exercise=EMPTY_EXERCISE))
        r = self.client.post("/exercises", json={"student_id": "s1"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["reply_text"], flow.FALLBACK)
        for key in ("concept", "target_mistake", "exercise", "hint", "reply_audio_url"):
            self.assertIsNone(body[key])
        self.assertIsNone(memory.last_expected_answer("s1"))


class LeakWithAnswerTest(unittest.TestCase):
    def test_expected_answer_in_hint_leaks(self):
        self.assertTrue(leaks_answer("Try 3x^2 * cos(x) - x^3 * sin(x)", "g'(x) = 3x^2 cos(x) - x^3 sin(x)"))
        self.assertFalse(leaks_answer("Which rule applies here?", "g'(x) = 3x^2 cos(x) - x^3 sin(x)"))


if __name__ == "__main__":
    unittest.main()
