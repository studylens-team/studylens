"""Vote item 5, visible memory: when a live session starts, the Harness reads the student's latest
past mistake (not yet mastered) from SQLite, shows "Rappel : ..." (a `detected` message with tool
"memory_recall", contracts/live_harness_visible.json), puts it in the trace, and the tutor says it
once, early. Nothing at all when memory is empty. The demo's past mistake is loaded only with
scripts/seed_demo.py --recall.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import base64
import json
import os
import struct
import tempfile
import unittest
from pathlib import Path

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend import live  # noqa: E402
from backend.harness import flow, memory  # noqa: E402
from backend.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RECALL = json.loads((ROOT / "fixtures" / "demo" / "recall_seed.json").read_text(encoding="utf-8"))
SEED = json.loads((ROOT / "fixtures" / "demo" / "memory_seed.json").read_text(encoding="utf-8"))


def pcm(seconds, amplitude):
    n = int(live.SAMPLE_RATE * seconds)
    return base64.b64encode(struct.pack(f"<{n}h", *[amplitude if (i // 20) % 2 else -amplitude
                                                     for i in range(n)])).decode("ascii")


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "recall.db")

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db


class SessionRecallTest(TempDb):
    def test_nothing_when_memory_is_empty(self):
        self.assertIsNone(flow.session_recall("new-student", "live-1"))
        self.assertEqual(memory.get_traces("new-student"), [])

    def test_latest_past_mistake_from_the_database(self):
        memory.seed(SEED)
        memory.seed(RECALL)
        r = flow.session_recall("s1", "live-1")
        self.assertEqual(r["mistake"], "signe pas changé en passant un terme de l'autre côté")
        self.assertEqual(r["concept"], "équations du premier degré")
        self.assertEqual(r["count"], 2)
        self.assertIn(r["when"], ("yesterday", "earlier today"))
        self.assertEqual(r["caption"], f"Reminder: {r['mistake']} ({r['when']})")
        turn = memory.get_traces("s1", 1)[0]
        self.assertEqual(turn["mode"], "recall")
        self.assertEqual(turn["steps"][0]["tool"], "memory_recall")
        self.assertIn("signe pas changé", turn["steps"][0]["summary"])

    def test_mastered_concepts_are_not_recalled(self):
        memory.seed({"student_id": "s2", "records": [
            {"concept": "fractions", "mistake_type": "added denominators", "count": 1, "days_ago": 1,
             "mastered": True}]})
        self.assertIsNone(flow.session_recall("s2", "live-1"))

    def test_french(self):
        memory.seed(RECALL)
        memory.save_settings("s1", {"language": "French"})
        r = flow.session_recall("s1", "live-1")
        self.assertTrue(r["caption"].startswith("Rappel : signe pas changé"))
        self.assertTrue(r["say"].startswith("Avant de commencer : "))
        self.assertIn("erreur passée chargée", memory.get_traces("s1", 1)[0]["steps"][0]["summary"])

    def test_realtime_instructions_mention_it_once(self):
        memory.seed(RECALL)
        r = flow.session_recall("s1", "live-1")
        text = live.instructions(None, None, r)
        self.assertIn("signe pas changé", text)
        self.assertIn("Mention it once", text)
        self.assertNotIn("Memory from an earlier session", live.instructions(None, None, None))


class LiveRecallTest(TempDb):
    def test_demo_session_shows_and_says_it_once(self):
        memory.seed(RECALL)
        with TestClient(app).websocket_connect("/live?student_id=s1&session_id=live-r") as ws:
            self.assertEqual(ws.receive_json()["type"], "ready")
            msg = ws.receive_json()
            self.assertEqual(msg["type"], "detected")
            self.assertEqual(msg["tool"], "memory_recall")
            self.assertEqual(msg["reminder"]["count"], 2)
            self.assertTrue(msg["caption"].startswith("Reminder: signe pas changé"))
            replies = []
            for _ in range(2):
                ws.send_text(json.dumps({"type": "frame", "data": base64.b64encode(b"jpeg").decode()}))
                ws.send_text(json.dumps({"type": "audio", "data": pcm(0.5, 3000)}))
                ws.send_text(json.dumps({"type": "commit"}))
                while True:
                    m = ws.receive_json()
                    if m["type"] == "reply_text":
                        replies.append(m["text"])
                        break
        self.assertTrue(replies[0].startswith("Before we start: "))
        self.assertNotIn("Before we start", replies[1])

    def test_no_history_no_message(self):
        with TestClient(app).websocket_connect("/live?student_id=nobody&session_id=live-n") as ws:
            self.assertEqual(ws.receive_json()["type"], "ready")
            ws.send_text(json.dumps({"type": "frame", "data": base64.b64encode(b"jpeg").decode()}))
            ws.send_text(json.dumps({"type": "commit"}))
            seen = []
            while True:
                m = ws.receive_json()
                seen.append(m)
                if m["type"] == "reply_text":
                    break
        self.assertNotIn("memory_recall", [m.get("tool") for m in seen])
        self.assertFalse(seen[-1]["text"].startswith("Before we start"))

    def test_page_and_dashboard(self):
        page = (ROOT / "backend" / "static" / "live_test.html").read_text(encoding="utf-8")
        self.assertIn("msg.reminder", page)
        self.assertIn("#caption.recall", page)
        self.assertIn("memory_recall:", (ROOT / "dashboard" / "app.js").read_text(encoding="utf-8"))
        self.assertIn("DEMO ONLY", RECALL["$comment"])


if __name__ == "__main__":
    unittest.main()
