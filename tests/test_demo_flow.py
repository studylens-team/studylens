"""The whole derivatives demo through the API, with mocks and a fresh database.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import os
import tempfile
import unittest
from pathlib import Path

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend.harness import memory  # noqa: E402
from backend.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = json.loads((ROOT / "contracts" / "ask.json").read_text(encoding="utf-8"))["response"]["required"]
SEED = json.loads((ROOT / "fixtures" / "demo" / "memory_seed.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((ROOT / "fixtures" / "demo" / "codex_exercise.json").read_text(encoding="utf-8"))["expected_answer"]
FILES = {"photo": ("page.jpg", b"fake-jpeg", "image/jpeg"), "audio": ("q.m4a", b"fake-audio", "audio/m4a")}


class DemoFlowTest(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "demo.db")
        self.client = TestClient(app)
        self.student = SEED["student_id"]

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db

    def ask(self, mode, session="demo-1"):
        r = self.client.post("/ask", files=FILES,
                             data={"student_id": self.student, "session_id": session, "mode": mode})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        for key in REQUIRED:
            self.assertIn(key, body)
        self.assertNotIn("error", body)
        return body

    def records(self):
        body = self.client.get(f"/student/{self.student}/memory").json()
        self.assertEqual(body["student_id"], self.student)
        return body["records"]

    def test_full_demo_story(self):
        # Yesterday's mistake is pre-loaded.
        memory.seed(SEED)
        self.assertEqual(self.records()[0]["count"], 1)

        # 1. The student asks for a hint: no answer given, memory unchanged.
        hint = self.ask("hint")
        self.assertIn("product", hint["reply_text"])
        self.assertFalse(hint["memory_updated"])
        self.assertEqual(hint["detected"]["mistake"], "product rule forgotten")

        # 2. Check: the mistake is caught and linked to yesterday's.
        check = self.ask("check")
        self.assertNotIn("explanation", json.dumps(check))
        self.assertTrue(check["memory_updated"])
        self.assertIn("exactly the same trap as", check["reply_text"])
        rec = self.records()[0]
        self.assertEqual((rec["mistake_type"], rec["count"], rec["mastered"]),
                         ("product rule forgotten", 2, False))

        # 3. A targeted exercise on that weak spot, by /ask and by /exercises.
        exercise_reply = self.ask("exercise")
        self.assertIn("derivative", exercise_reply["reply_text"])
        self.assertNotIn(EXPECTED, json.dumps(exercise_reply))
        ex = self.client.post("/exercises", json={"student_id": self.student}).json()
        self.assertEqual(ex["target_mistake"], "product rule forgotten")
        self.assertTrue(ex["exercise"])
        self.assertEqual(set(ex), {"student_id", "concept", "target_mistake", "exercise",
                                   "hint", "reply_text", "reply_audio_url"})
        self.assertNotIn("expected_answer", json.dumps(ex))
        self.assertNotIn(EXPECTED, json.dumps(ex))

        # 4. Three correct answers in a row: the concept is mastered.
        for streak in (1, 2, 3):
            reply = self.ask("check")["reply_text"]
            self.assertIn(f"{streak} in a row", reply)
        self.assertTrue(self.records()[0]["mastered"])
        weak = memory.weakest(self.student)  # the live scenario's equation record may remain
        self.assertTrue(weak is None or weak["concept"] != "derivatives")

        # 5. A new mistake resets mastery.
        self.ask("check", session="demo-2")
        rec = self.records()[0]
        self.assertEqual((rec["count"], rec["mastered"]), (3, False))

    def test_memory_shape_matches_dashboard(self):
        memory.seed(SEED)
        rec = self.records()[0]
        self.assertEqual(set(rec), {"concept", "mistake_type", "count", "last_seen", "mastered"})

    def test_exercise_with_no_weak_spots(self):
        body = self.client.post("/exercises", json={"student_id": "nobody"}).json()
        self.assertIsNone(body["exercise"])
        self.assertIsNone(body["reply_audio_url"])


if __name__ == "__main__":
    unittest.main()
