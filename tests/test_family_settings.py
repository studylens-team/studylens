"""Parent and teacher settings (contracts/settings.json): hints before the solution, the
solution on or off, allowed subjects and the tutor's language. Read by the Harness and by the
live tutor's rules; changed only through /settings.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too
_os.environ.setdefault("TUTOR_FOLLOW_STUDENT", "0")
_os.environ.setdefault("LIVE_CHECK_PHOTO", "0")

import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend import live  # noqa: E402
from backend.harness import flow, memory  # noqa: E402
from backend.main import app  # noqa: E402
from backend.tools import mocks  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EXPLANATION = json.loads((ROOT / "fixtures" / "demo" / "codex_check.json").read_text(encoding="utf-8"))["explanation"]
FILES = {"photo": ("page.jpg", b"fake-jpeg", "image/jpeg"), "audio": ("q.m4a", b"fake-audio", "audio/m4a")}


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "settings.db")
        self.client = TestClient(app)

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db

    def hints(self, n):
        out = []
        for _ in range(n):
            r = self.client.post("/ask", files=FILES, data={"student_id": "s1", "session_id": "s-1", "mode": "hint"})
            self.assertEqual(r.status_code, 200)
            out.append(r.json()["reply_text"])
        return out


class StoreTest(TempDb):
    def test_defaults_then_partial_changes_keep_the_rest(self):
        s = self.client.get("/settings/s1").json()
        self.assertEqual((s["max_hints"], s["allow_solution"], s["subjects"], s["language"]), (3, True, [], memory.DEFAULT_LANGUAGE))  # English in tests, French shipped (see below)
        self.assertFalse(s["pin_required"])
        r = self.client.post("/settings/s1", json={"max_hints": 5, "subjects": "maths, Maths , physique"})
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/settings/s1", json={"language": "French"})
        s = self.client.get("/settings/s1").json()
        self.assertEqual((s["max_hints"], s["subjects"], s["language"]), (5, ["maths", "physique"], "French"))
        self.assertTrue(s["allow_solution"])
        self.assertEqual(self.client.get("/settings/other").json()["max_hints"], 3)  # per student

    def test_bad_values_are_refused(self):
        self.assertEqual(self.client.post("/settings/s1", json={"max_hints": 0}).status_code, 422)
        self.assertEqual(self.client.post("/settings/s1", json={"max_hints": "lots"}).status_code, 422)
        self.assertEqual(self.client.post("/settings/s1", json={"subjects": 3}).status_code, 422)
        self.assertEqual(memory.get_settings("s1")["max_hints"], 3)

    def _store_raw(self, data):
        memory.save_settings("s1", {})  # makes the row
        with memory._db() as con:
            con.execute("UPDATE settings SET data = ? WHERE student_id = ?", (data, "s1"))

    def test_one_bad_stored_value_keeps_the_others(self):
        self._store_raw(json.dumps({"max_hints": 99, "allow_solution": False, "language": "French"}))
        s = memory.get_settings("s1")
        self.assertEqual((s["max_hints"], s["allow_solution"], s["language"]), (3, False, "French"))

    def test_unreadable_stored_settings_fall_back_to_the_defaults(self):
        for raw in ("not json", "[1, 2]", "null"):
            self._store_raw(raw)
            s = memory.get_settings("s1")
            self.assertEqual((s["max_hints"], s["allow_solution"]), (3, True), raw)

    def test_pin_when_set(self):
        with mock.patch.dict(os.environ, {"SETTINGS_PIN": "4321"}):
            self.assertTrue(self.client.get("/settings/s1").json()["pin_required"])
            self.assertEqual(self.client.post("/settings/s1", json={"max_hints": 2}).status_code, 403)
            self.assertEqual(self.client.post("/settings/s1", json={"max_hints": 2, "pin": "0000"}).status_code, 403)
            self.assertEqual(self.client.post("/settings/s1", json={"max_hints": 2, "pin": "4321"}).status_code, 200)
        self.assertEqual(memory.get_settings("s1")["max_hints"], 2)

    def test_too_many_wrong_pins_wait(self):
        from backend import main
        main._PIN_FAILS.clear()
        with mock.patch.dict(os.environ, {"SETTINGS_PIN": "4321"}):
            for _ in range(main.PIN_MAX_TRIES):
                self.assertEqual(self.client.post("/settings/s1", json={"pin": "0000"}).status_code, 403)
            # Locked: even the right PIN waits, so trying all 10,000 PINs isn't possible.
            self.assertEqual(self.client.post("/settings/s1", json={"pin": "4321"}).status_code, 429)
            with mock.patch.object(main.time, "monotonic", return_value=main.time.monotonic() + main.PIN_WINDOW + 1):
                self.assertEqual(self.client.post("/settings/s1", json={"max_hints": 4, "pin": "4321"}).status_code, 200)
        self.assertEqual(main._PIN_FAILS, [])

    def test_page(self):
        r = self.client.get("/settings")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Réglages du tuteur", r.text)


class HarnessTest(TempDb):
    def test_two_hints_then_the_solution(self):
        memory.save_settings("s1", {"max_hints": 2})
        replies = self.hints(3)
        hint = mocks.write_hint("", "", {})
        self.assertEqual(replies[0], hint)
        self.assertEqual(replies[1], hint + flow.last_hint_note(2))
        self.assertIn("2 of 2", replies[1])
        self.assertEqual(replies[2], "You've had two hints, so let's go through it together. " + EXPLANATION)

    def test_one_hint_then_the_solution(self):
        memory.save_settings("s1", {"max_hints": 1})
        replies = self.hints(2)
        self.assertIn("1 of 1", replies[0])
        self.assertEqual(replies[1], "You've had your hint, so let's go through it together. " + EXPLANATION)
        self.assertEqual(flow.wording.TEXTS["fr"]["solution_1"], "Tu as eu ton indice, alors faisons-le ensemble. ")

    def test_no_solution_keeps_giving_hints(self):
        memory.save_settings("s1", {"allow_solution": False})
        hint = mocks.write_hint("", "", {})
        self.assertEqual(self.hints(6), [hint] * 6)  # never the explanation, never "ask me again"

    def test_live_turn_reports_no_solution(self):
        memory.save_settings("s1", {"max_hints": 1, "allow_solution": False})
        for _ in range(3):
            out = flow.live_turn("hint", b"jpeg", "help", "s1", "l-1", use_mocks=True)
        self.assertFalse(out["give_solution"])
        self.assertNotIn(EXPLANATION, out["reply_text"])


class LiveRulesTest(TempDb):
    def test_shipped_default_is_french(self):
        self.assertEqual(memory.default_language({}), "French")
        self.assertEqual(memory.default_language({"TUTOR_LANGUAGE": " "}), "French")
        self.assertEqual(memory.default_language({"TUTOR_LANGUAGE": "Arabic"}), "Arabic")

    def test_defaults_add_only_french(self):
        with mock.patch.dict(memory.DEFAULT_SETTINGS, {"language": "French"}):
            rules = live.instructions(None, memory.get_settings("s1"))
        self.assertTrue(rules.startswith(live.LIVE_RULES))
        self.assertIn("- Always speak French, whatever language the student speaks.", rules)
        self.assertEqual(live.family_rules(None), "")

    def test_a_cleared_language_means_the_students_own(self):
        memory.save_settings("s1", {"language": ""})
        self.assertEqual(live.instructions(None, memory.get_settings("s1")), live.LIVE_RULES)
        self.assertEqual(live.speak_in(memory.get_settings("s1")), "in the student's language")
        self.assertEqual(live.speak_in({"language": "French"}), "in French")

    def test_live_session_carries_the_settings(self):
        memory.save_settings("s1", {"max_hints": 4, "subjects": ["maths"], "language": "Arabic"})
        memory.save_course("s1", "Cours", "Convention du prof : x en premier.")
        sent = []

        class Conn:
            async def send(self, event):
                sent.append(event)

        async def to_app(msg):
            pass

        asyncio.run(live.RealtimeLive(to_app, "s1", "c-1", Conn()).start())
        rules = sent[0]["session"]["instructions"]
        self.assertTrue(rules.startswith(live.LIVE_RULES))
        self.assertIn(live.FAMILY_RULES_HEAD, rules)
        self.assertIn("after 4 hints", rules)
        self.assertIn("Only help with these subjects: maths", rules)
        self.assertIn("Always speak Arabic", rules)
        self.assertIn("x en premier", rules)  # the course still follows

    def test_no_solution_rule(self):
        rules = live.family_rules(memory.save_settings("s1", {"allow_solution": False}))
        self.assertIn("Never give the final answer or the full solution", rules)
        self.assertNotIn("after 3 hints", rules)


if __name__ == "__main__":
    unittest.main()
