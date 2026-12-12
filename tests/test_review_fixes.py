"""Fixes from the global check of main: .env loading, kept mastery, /exercises and TTS
failures, and a server that keeps answering during a slow /ask.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from backend import main
from backend.harness import memory

ROOT = Path(__file__).resolve().parent.parent
FILES = {"photo": ("page.jpg", b"jpeg", "image/jpeg"), "audio": ("q.m4a", b"m4a", "audio/m4a")}
SEED = {"student_id": "s1", "records": [
    {"concept": "derivatives", "mistake_type": "product rule forgotten", "count": 1,
     "last_seen": "2026-12-11T17:30:00Z", "mastered": False}]}


def fake_real(**overrides):
    m = types.ModuleType("backend.tools.real")
    m.transcribe = lambda audio: "Is step 2 right?"
    m.read_photo = lambda photo: "f'(x) = 2x cos(x)"
    m.check_work = lambda page, question, attempt=0: {
        "concept": "derivatives", "mistake": "product rule forgotten", "step": "2",
        "correct": False, "explanation": ""}
    m.write_hint = lambda page, question, detected: "Which rule applies to a product?"
    m.new_exercise = lambda concept, mistake: {
        "concept": concept, "target_mistake": mistake, "exercise": "Differentiate x^3 cos(x).",
        "expected_answer": "3x^2 cos(x) - x^3 sin(x)", "hint": "Use the product rule."}
    m.speak = lambda text, session_id: f"/audio/{session_id}-real.mp3"
    for name, fn in overrides.items():
        setattr(m, name, fn)
    return m


def boom(*args, **kwargs):
    raise TimeoutError("tool timed out")


class LoadEnvTest(unittest.TestCase):
    def test_reads_env_file_and_shell_wins(self):
        env = Path(tempfile.mkdtemp()) / ".env"
        env.write_text("# comment\n\nSL_A=from_file\nSL_B='quoted'\nSL_EMPTY=\nSL_SHELL=from_file\nnot a line\n",
                       encoding="utf-8")
        with mock.patch.dict(os.environ, {"SL_SHELL": "from_shell"}):
            main.load_env(env)
            self.assertEqual(os.environ["SL_A"], "from_file")
            self.assertEqual(os.environ["SL_B"], "quoted")
            self.assertNotIn("SL_EMPTY", os.environ)
            self.assertEqual(os.environ["SL_SHELL"], "from_shell")
        for key in ("SL_A", "SL_B"):
            os.environ.pop(key, None)

    def test_server_reads_dot_env_at_startup(self):
        # A copy of the backend next to a .env, imported in a clean process.
        tmp = Path(tempfile.mkdtemp())
        shutil.copytree(ROOT / "backend", tmp / "backend",
                        ignore=shutil.ignore_patterns("__pycache__"))
        (tmp / ".env").write_text("USE_MOCKS=0\nOPENAI_API_KEY=test-not-a-key\nAUDIO_DIR=from_env\n",
                                  encoding="utf-8")
        env = {k: v for k, v in os.environ.items()
               if k not in ("USE_MOCKS", "OPENAI_API_KEY", "AUDIO_DIR")}
        out = subprocess.run(
            [sys.executable, "-c",
             "import os, backend.main as m; print(m.use_mocks(), bool(os.environ.get('OPENAI_API_KEY')), m.AUDIO_DIR.name)"],
            cwd=tmp, env=env, capture_output=True, text=True, check=True).stdout.split()
        self.assertEqual(out, ["False", "True", "from_env"])


class ServerFixesTest(unittest.TestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {
            "USE_MOCKS": "0", "DATABASE_PATH": os.path.join(tempfile.mkdtemp(), "fix.db")})
        self._env.start()
        memory.seed(SEED)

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

    def test_mastery_stays_until_a_new_mistake(self):
        memory.seed({"student_id": "s1", "records": [dict(SEED["records"][0], mastered=True)]})
        self.assertTrue(memory.record_correct("s1", "derivatives")["mastered"])
        self.assertTrue(memory.get_records("s1")[0]["mastered"])
        memory.record_mistake("s1", "derivatives", "product rule forgotten")
        self.assertFalse(memory.get_records("s1")[0]["mastered"])

    def test_exercises_tool_error_returns_fallback_not_500(self):
        self.use_real(fake_real(new_exercise=boom))
        r = TestClient(main.app, raise_server_exceptions=False).post("/exercises", json={"student_id": "s1"})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIsNone(body["exercise"])
        self.assertIsNone(body["reply_audio_url"])
        self.assertIsNone(memory.last_expected_answer("s1"))

    def test_tts_failure_keeps_the_reply(self):
        self.use_real(fake_real(speak=boom))
        body = TestClient(main.app).post(
            "/ask", files=FILES, data={"student_id": "s1", "session_id": "t", "mode": "check"}).json()
        self.assertIn("exactly the same trap", body["reply_text"])  # seeded: a habit
        self.assertIsNone(body["reply_audio_url"])
        self.assertNotIn("error", body)
        self.assertTrue(body["memory_updated"])

    def test_server_answers_while_ask_is_slow(self):
        def slow_speak(text, session_id):
            time.sleep(1.0)
            return "/audio/slow.mp3"
        self.use_real(fake_real(speak=slow_speak))
        with TestClient(main.app) as client:
            t = threading.Thread(target=client.post, args=("/ask",),
                                 kwargs={"files": FILES, "data": {"student_id": "s1", "session_id": "slow", "mode": "hint"}})
            t.start()
            time.sleep(0.2)
            start = time.monotonic()
            self.assertEqual(client.get("/health").status_code, 200)
            waited = time.monotonic() - start
            t.join()
        self.assertLess(waited, 0.5)


if __name__ == "__main__":
    unittest.main()
