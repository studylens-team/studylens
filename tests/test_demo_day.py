"""Day-of-demo pieces: on-screen captions in live mode (contracts/live_captions.json), the error
grid for parents (contracts/errors.json), the dashboard served by the backend, and
scripts/start_demo.py.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import asyncio
import io
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend import live  # noqa: E402
from backend.harness import memory  # noqa: E402
from backend.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import start_demo  # noqa: E402

HINT = {"reply_text": "h", "detected": {"concept": "distributing", "mistake": "m", "step": "1"},
        "memory_updated": False}


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "day.db")
        self.client = TestClient(app)

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db


class CaptionTest(unittest.TestCase):
    def test_hints_solution_and_settings(self):
        self.assertEqual(live.caption("give_hint", dict(HINT, hints_given=1, give_solution=False)),
                         "Hint 1 of 3, no answer given")
        self.assertEqual(live.caption("give_hint", dict(HINT, hints_given=3, give_solution=True)),
                         "Solution after 3 hints")
        off = dict(memory.DEFAULT_SETTINGS, allow_solution=False)
        self.assertIn("solution off", live.caption("give_hint", dict(HINT, hints_given=5), settings=off))
        five = dict(memory.DEFAULT_SETTINGS, max_hints=5)
        self.assertEqual(live.caption("give_hint", dict(HINT, hints_given=2), settings=five),
                         "Hint 2 of 5, no answer given")
        one = dict(memory.DEFAULT_SETTINGS, max_hints=1)
        self.assertEqual(live.caption("give_hint", dict(HINT, hints_given=1, give_solution=True), settings=one),
                         "Solution after 1 hint")
        for n, expected in ((1, "Solution après 1 indice"), (3, "Solution après 3 indices")):
            fr = dict(memory.DEFAULT_SETTINGS, max_hints=n, language="French")
            self.assertEqual(live.caption("give_hint", dict(HINT, hints_given=n, give_solution=True), settings=fr),
                             expected)

    def test_error_grid_and_stepping_in(self):
        method = dict(HINT, error_type="method", memory_updated=True)
        self.assertEqual(live.caption("check_work", method),
                         "Method error: distributing, remembered for next time")
        self.assertEqual(live.caption("check_work", dict(HINT, error_type="habit"), proactive=True),
                         "Steps in after a silence. Same trap as before (habit): distributing")
        ok = {"reply_text": "", "detected": {"concept": None, "mistake": None, "step": None}, "memory_updated": False}
        self.assertEqual(live.caption("check_work", ok), "No mistake on this step")
        self.assertEqual(live.caption("new_exercise", ok), "New exercise on the weakest topic")

    def test_detected_message_keeps_the_old_fields(self):
        msg = live.detected_message("give_hint", dict(HINT, hints_given=2, give_solution=False))
        for key in ("type", "tool", "detected", "memory_updated"):
            self.assertIn(key, msg)
        self.assertEqual((msg["hints_given"], msg["max_hints"], msg["proactive"]), (2, 3, False))
        self.assertEqual(msg["caption"], "Hint 2 of 3, no answer given")


class LiveCaptionTest(TempDb):
    def test_demo_session_sends_a_caption_with_the_hint(self):
        sent = []

        async def send(msg):
            sent.append(msg)

        session = live.MockLive(send, "s1", "c-1")
        session.frame = b"jpeg"

        async def go():
            await session._answer()

        asyncio.run(go())
        detected = [m for m in sent if m["type"] == "detected"]
        self.assertEqual(len(detected), 1)
        self.assertEqual(detected[0]["caption"], "Hint 1 of 3, no answer given")


class ErrorsAndDashboardTest(TempDb):
    def test_error_grid_endpoint(self):
        memory.log_mistake("s1", "distributing", "m", "method", "a")
        memory.log_mistake("s1", "distributing", "m", "habit", "b")
        memory.log_mistake("s1", "signs", "m2", "inattention", "b")
        body = self.client.get("/student/s1/errors").json()
        self.assertEqual(body["totals"], {"inattention": 1, "method": 1, "habit": 1})
        self.assertEqual(body["concepts"]["distributing"]["habit"], 1)
        self.assertEqual(self.client.get("/student/nobody/errors").json()["totals"],
                         {"inattention": 0, "method": 0, "habit": 0})

    def test_dashboard_is_served_by_the_backend(self):
        r = self.client.get("/dashboard/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("StudyLens", r.text)
        self.assertEqual(self.client.get("/dashboard/app.js").status_code, 200)
        self.assertIn("/dashboard/", self.client.get("/dashboard", follow_redirects=False).headers["location"])


class StartScriptTest(unittest.TestCase):
    def test_lan_ip_is_an_address(self):
        self.assertEqual(len(start_demo.lan_ip().split(".")), 4)

    def test_checks_flag_a_missing_key(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(os.environ, {"OPENAI_API_KEY": "", "USE_MOCKS": "0"}):
            env = Path(d) / ".env"
            env.write_text("USE_MOCKS=0\n", encoding="utf-8")
            lines = start_demo.check_env(demo=False, env_file=env)
        self.assertTrue(any(line.startswith("!") and "OPENAI_API_KEY" in line for line in lines))
        self.assertFalse(any("sk-" in line for line in lines))

    def test_check_only_in_demo_mode_starts_nothing(self):
        out = io.StringIO()
        with redirect_stdout(out), mock.patch.object(start_demo.subprocess, "Popen") as popen:
            code = start_demo.main(["--demo", "--check"])
        self.assertEqual(code, 0)
        popen.assert_not_called()
        self.assertIn("studylens.server_url=http://", out.getvalue())


if __name__ == "__main__":
    unittest.main()
