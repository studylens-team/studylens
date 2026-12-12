"""End-to-end demo over real HTTP: a uvicorn server with mocks and a fresh database.

Story: yesterday's mistake is pre-loaded, the student asks for a hint, gets the work
checked (same slip as yesterday), makes the same slip again, gets a targeted exercise,
then answers correctly three times and the concept is mastered.

Run: python -m unittest tests.test_e2e_http -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

try:
    import httpx
    import uvicorn  # noqa: F401
except ImportError:  # pragma: no cover
    httpx = None

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = json.loads((ROOT / "contracts" / "ask.json").read_text(encoding="utf-8"))["response"]["required"]
SEED = json.loads((ROOT / "fixtures" / "demo" / "memory_seed.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((ROOT / "fixtures" / "demo" / "codex_exercise.json").read_text(encoding="utf-8"))["expected_answer"]
FILES = {"photo": ("page.jpg", b"fake-jpeg", "image/jpeg"), "audio": ("q.m4a", b"fake-audio", "audio/m4a")}


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@unittest.skipIf(httpx is None, "needs requirements-dev.txt (httpx, uvicorn)")
class EndToEndHttpTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.mkdtemp()
        env = dict(os.environ, USE_MOCKS="1", DATABASE_PATH=os.path.join(tmp, "e2e.db"),
                   AUDIO_DIR=os.path.join(tmp, "audio"))
        subprocess.run([sys.executable, "scripts/seed_demo.py"], cwd=ROOT, env=env,
                       check=True, capture_output=True)
        port = _free_port()
        cls.server = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1",
             "--port", str(port), "--log-level", "warning"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.http = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=5)
        for _ in range(100):
            try:
                if cls.http.get("/health").status_code == 200:
                    return
            except httpx.TransportError:
                pass
            time.sleep(0.1)
        cls.tearDownClass()
        raise RuntimeError("server did not start")

    @classmethod
    def tearDownClass(cls):
        cls.http.close()
        cls.server.terminate()
        cls.server.wait(timeout=5)

    def ask(self, mode, session):
        r = self.http.post("/ask", files=FILES,
                           data={"student_id": SEED["student_id"], "session_id": session, "mode": mode})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        for key in REQUIRED:
            self.assertIn(key, body)
        self.assertNotIn("error", body)
        self.assertNotIn(EXPECTED, json.dumps(body))
        audio = self.http.get(body["reply_audio_url"])
        self.assertEqual(audio.status_code, 200)
        self.assertEqual(audio.headers["content-type"], "audio/mpeg")
        return body

    def record(self):
        body = self.http.get(f"/student/{SEED['student_id']}/memory").json()
        self.assertEqual(body["student_id"], SEED["student_id"])
        mine = [r for r in body["records"] if r["concept"] == SEED["records"][0]["concept"]]
        self.assertEqual(len(mine), 1)  # the derivatives story (the seed also holds the live scenario's record)
        return mine[0]

    def test_full_demo_story(self):
        # Yesterday's mistake is in memory.
        self.assertEqual(self.record()["count"], 1)
        self.assertFalse(self.record()["mastered"])

        # A hint does not write memory.
        hint = self.ask("hint", "morning")
        self.assertFalse(hint["memory_updated"])
        self.assertEqual(self.record()["count"], 1)

        # Check: the same slip as yesterday, linked to it.
        check = self.ask("check", "morning")
        self.assertTrue(check["memory_updated"])
        self.assertIn("exactly the same trap as", check["reply_text"])
        self.assertIn("2 times now", check["reply_text"])
        self.assertEqual(check["detected"]["concept"], SEED["records"][0]["concept"])

        # The same slip again in a new session.
        again = self.ask("check", "afternoon")
        self.assertIn("3 times now", again["reply_text"])
        self.assertEqual(self.record()["count"], 3)

        # A targeted exercise, without the expected answer.
        ex = self.http.post("/exercises", json={"student_id": SEED["student_id"]})
        self.assertEqual(ex.status_code, 200)
        ex = ex.json()
        self.assertEqual(ex["target_mistake"], SEED["records"][0]["mistake_type"])
        self.assertNotIn("expected_answer", ex)
        self.assertNotIn(EXPECTED, json.dumps(ex))

        # Three correct answers in a row: mastered.
        replies = [self.ask("check", "afternoon")["reply_text"] for _ in range(3)]
        self.assertIn("1 in a row", replies[0])
        self.assertIn("2 in a row", replies[1])
        self.assertIn("mastered", replies[2])
        self.assertTrue(self.record()["mastered"])


if __name__ == "__main__":
    unittest.main()
