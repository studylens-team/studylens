"""Mouad's tutor rules (Dec 12 10:48): 3 hints then the solution, the error grid (inattention,
method, habit), the tutor speaking first in live mode, and the teacher's course.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too

import asyncio
import base64
import json
import os
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend import live  # noqa: E402
from backend.harness import flow, memory  # noqa: E402
from backend.main import app  # noqa: E402
from backend.tools import mocks, mocks_scenario  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "fixtures" / "demo" / "memory_seed.json").read_text(encoding="utf-8"))
EXPLANATION = json.loads((ROOT / "fixtures" / "demo" / "codex_check.json").read_text(encoding="utf-8"))["explanation"]
FILES = {"photo": ("page.jpg", b"fake-jpeg", "image/jpeg"), "audio": ("q.m4a", b"fake-audio", "audio/m4a")}
SIGN_HABIT = "sign not changed when moving a term to the other side"


def ago(days: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "rules.db")
        self.client = TestClient(app)

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db

    def ask(self, mode, session="s-1"):
        r = self.client.post("/ask", files=FILES, data={"student_id": "s1", "session_id": session, "mode": mode})
        self.assertEqual(r.status_code, 200)
        return r.json()


class ThreeHintsTest(TempDb):
    def test_three_hints_then_the_solution(self):
        replies = [self.ask("hint")["reply_text"] for _ in range(4)]
        hint = mocks.write_hint("", "", {})
        self.assertEqual(replies[0], hint)
        self.assertEqual(replies[1], hint)
        self.assertEqual(replies[2], hint + flow.THIRD_HINT)  # tells them the next ask gets the solution
        self.assertEqual(replies[3], flow.SOLUTION_INTRO + EXPLANATION)

    def test_hints_count_per_exercise_and_live_says_when_to_give_the_solution(self):
        page = mocks.read_photo(b"")
        key = flow.exercise_key(page, "x")
        self.assertEqual(key, flow._normalise(page.splitlines()[0]))
        for _ in range(3):
            memory.add_hint("s1", key)
        other = flow.live_turn("hint", b"jpeg", "help", "s1", "x", True, tools=mocks_scenario)
        self.assertEqual(other["hints_given"], 1)  # another exercise starts again at 1
        self.assertFalse(other["give_solution"])
        again = flow.live_turn("hint", b"jpeg", "help", "s1", "x", True)
        self.assertTrue(again["give_solution"])
        self.assertEqual(flow.exercise_key("", "abc"), "session:abc")


class NearDuplicateStatementTest(TempDb):
    """Review on Slack: the camera reads the statement a little differently from frame to frame,
    and the hint counter must not restart at zero because of that."""
    READS = [
        "R\u00e9soudre : 3(x \u2212 4) + 2 = 5x \u2212 6\n3x - 12 + 2 = 5x - 6",
        "Resoudre: 3(x-4)+2=5x-6",                      # accents and spaces lost, ASCII minus
        "R\u00e9soudre 3(x - 4) + 2 = 5x - 6.",        # colon gone, a stray full stop
        "R\u00e9soudre : 3(x \u2212 4) + 2 = 5x \u2212 b",  # one character misread
    ]

    def hint(self, page, session="nd-1"):
        tools = types.SimpleNamespace(**{n: getattr(mocks_scenario, n) for n in (
            "transcribe", "check_work", "write_hint", "new_exercise", "speak")},
            read_photo=lambda _photo, page=page: page)
        return flow.live_turn("hint", b"jpeg", "help", "s1", session, True, tools=tools)

    def test_near_duplicate_reads_count_as_one_exercise(self):
        counts = [self.hint(page)["hints_given"] for page in self.READS]
        self.assertEqual(counts, [1, 2, 3, 3])
        self.assertTrue(self.hint(self.READS[1])["give_solution"])  # still the same exercise

    def test_a_frame_with_no_text_asks_for_a_photo_and_keeps_the_count(self):
        self.hint(self.READS[0])
        blank = self.hint("")  # nothing readable: no hint counted, the tutor asks for a clear photo
        self.assertTrue(blank["need_photo"])
        self.assertNotIn("hints_given", blank)
        self.assertEqual(self.hint(self.READS[1])["hints_given"], 2)

    def test_a_really_new_exercise_starts_again(self):
        for page in self.READS[:3]:
            self.hint(page)
        self.assertEqual(self.hint("R\u00e9soudre : 2(x + 1) = 4x \u2212 8")["hints_given"], 1)
        self.assertEqual(self.hint("Exercice 2\nCalculer la d\u00e9riv\u00e9e de f(x) = x\u00b2")["hints_given"], 1)

    def test_the_same_exercise_in_a_later_session_keeps_its_count(self):
        self.hint(self.READS[0], session="day-1")
        self.assertEqual(self.hint(self.READS[1], session="day-2")["hints_given"], 2)


class ErrorGridTest(TempDb):
    def check(self, attempt_order, session="g-1", proactive=False):
        return flow.live_turn("check", b"jpeg", "is it right?", "s1", session, True,
                              proactive=proactive, tools=mocks_scenario)

    def test_the_three_kinds_and_what_the_tutor_says(self):
        memory.seed({"student_id": "s1", "records": [
            {"concept": "linear equations", "mistake_type": SIGN_HABIT, "count": 1,
             "last_seen": "2026-01-01T00:00:00Z", "days_ago": 1, "mastered": False}]})
        slip = self.check(0)
        self.assertEqual(slip["error_type"], "inattention")
        self.assertEqual(slip["reply_text"],
                         "Small slip in step 2: calculation slip: -12 + 2 is not -14. Fix it and carry on.")
        habit = self.check(1)
        self.assertEqual(habit["error_type"], "habit")
        self.assertIn("exactly the same trap as yesterday", habit["reply_text"])
        self.assertIn("2 times now", habit["reply_text"])
        method = self.check(2)
        self.assertEqual(method["error_type"], "method")
        self.assertTrue(method["reply_text"].startswith("Let's pause on step 5: subtracted the coefficient"))
        self.assertIn(mocks_scenario.write_hint("", "", {}), method["reply_text"])  # the principle again
        self.assertEqual(memory.error_counts("s1"),
                         {"linear equations": {"inattention": 1, "method": 1, "habit": 1}})

    def test_without_a_seed_the_same_mistake_is_a_method_mistake_and_counted_once_per_session(self):
        found = {"concept": "c", "mistake": "wrong formula", "step": "1", "correct": False, "explanation": ""}
        tools = mock.Mock(wraps=mocks_scenario)
        tools.check_work = lambda page, question, attempt=0: dict(found)
        first = flow.live_turn("check", b"jpeg", "?", "s1", "one", True, tools=tools)
        again = flow.live_turn("check", b"jpeg", "?", "s1", "one", True, tools=tools)
        self.assertEqual(first["error_type"], "method")
        self.assertTrue(first["memory_updated"])
        self.assertFalse(again["memory_updated"])  # same session: answered, not counted twice
        self.assertEqual(memory.find("s1", "c", "wrong formula")["count"], 1)
        later = flow.live_turn("check", b"jpeg", "?", "s1", "two", True, tools=tools)
        self.assertEqual(later["error_type"], "habit")  # a later session: a habit
        self.assertIn("same trap as earlier today", later["reply_text"])

    def test_classify(self):
        self.assertEqual(flow.classify({"error_type": "inattention", "mistake": "wrong formula"}), "inattention")
        self.assertEqual(flow.classify({"error_type": "habit", "mistake": "calculation slip"}), "inattention")
        self.assertEqual(flow.classify({"mistake": "arithmetic error: 3 x 4 written as 7"}), "inattention")
        self.assertEqual(flow.classify({"mistake": "product rule forgotten"}), "method")

    def test_when(self):
        self.assertEqual(flow._when(ago(1)), "yesterday")
        self.assertEqual(flow._when(ago(0)), "earlier today")
        self.assertEqual(flow._when(ago(5)), "last time")
        self.assertEqual(flow._when(None), "last time")


class SpeakFirstTest(TempDb):
    def test_a_check_on_its_own_speaks_only_about_a_new_mistake(self):
        first = flow.live_turn("check", b"jpeg", "", "s1", "p-1", True, proactive=True, tools=mocks_scenario)
        self.assertTrue(first["speak"])
        self.assertEqual(first["error_type"], "inattention")
        # The same mistake again in this session: quiet.
        tools = mock.Mock(wraps=mocks_scenario)
        tools.check_work = lambda page, question, attempt=0: mocks_scenario.check_work(page, question, 0)
        again = flow.live_turn("check", b"jpeg", "", "s1", "p-1", True, proactive=True, tools=tools)
        self.assertFalse(again["speak"])
        self.assertEqual(again["reply_text"], "")

    def test_correct_work_seen_on_its_own_is_quiet_and_earns_no_mastery(self):
        tools = mock.Mock(wraps=mocks_scenario)
        tools.check_work = lambda page, question, attempt=0: mocks_scenario.check_work(page, question, 3)
        for _ in range(4):
            quiet = flow.live_turn("check", b"jpeg", "", "s1", "p-2", True, proactive=True, tools=tools)
            self.assertFalse(quiet["speak"])
        asked = flow.live_turn("check", b"jpeg", "", "s1", "p-2", True, tools=tools)
        self.assertIn("1 in a row", asked["reply_text"])  # only the asked check counted

    def test_no_frame_on_its_own_is_quiet(self):
        self.assertFalse(flow.live_turn("check", b"", "", "s1", "p-3", True, proactive=True)["speak"])


class RealtimeSpeakFirstTest(unittest.TestCase):
    def setUp(self):
        self.sent, self.to_app, self.now = [], [], 100.0

        class Conn:
            async def send(inner, event):
                self.sent.append(event)

        async def send(msg):
            self.to_app.append(msg)

        self.session = live.RealtimeLive(send, "s1", "rt-p", Conn())
        self.session.clock = lambda: self.now
        self.session.last_activity = self.now

    def frame(self, n):
        return {"type": "frame", "data": base64.b64encode(b"\xff\xd8p%d" % n).decode()}

    def run_with(self, result, scenario):
        with mock.patch.object(live, "live_turn", return_value=result) as turn:
            asyncio.run(scenario())
        return turn

    def test_speaks_first_after_quiet_with_a_new_mistake(self):
        result = {"reply_text": "Small slip in step 2: sign.", "detected": {"concept": "c", "mistake": "sign",
                  "step": "2"}, "memory_updated": True, "speak": True, "error_type": "inattention"}

        async def scenario():
            await self.session.on_message(self.frame(1))  # too soon after the last activity
            self.assertIsNone(self.session.proactive_task)
            self.now += 5
            await self.session.on_message(self.frame(2))
            await self.session.proactive_task
            self.now += 1
            await self.session.on_message(self.frame(3))  # the tutor is answering: no new check
            self.assertTrue(self.session.responding)

        turn = self.run_with(result, scenario)
        self.assertEqual(turn.call_count, 1)
        self.assertTrue(turn.call_args.kwargs["proactive"])
        kinds = [e["type"] for e in self.sent]
        self.assertEqual(kinds[-1], "response.create")
        note = next(e for e in self.sent if e["type"] == "conversation.item.create" and e["item"]["role"] == "system")
        self.assertIn("Small slip in step 2", note["item"]["content"][0]["text"])
        self.assertIn("inattention", note["item"]["content"][0]["text"])
        self.assertEqual(self.to_app[0]["type"], "detected")

    def test_quiet_result_says_nothing_and_waits_8_seconds(self):
        quiet = {"reply_text": "", "detected": {"concept": None, "mistake": None, "step": None},
                 "memory_updated": False, "speak": False}

        async def scenario():
            self.now += 5
            await self.session.on_message(self.frame(1))
            await self.session.proactive_task
            self.now += 5
            await self.session.on_message(self.frame(2))  # only 5 s later: no check
            self.now += 4
            await self.session.on_message(self.frame(3))  # 9 s later: checks again
            await self.session.proactive_task

        turn = self.run_with(quiet, scenario)
        self.assertEqual(turn.call_count, 2)
        self.assertEqual(self.sent, [])
        self.assertEqual(self.to_app, [])

    def test_never_while_the_student_talks(self):
        async def scenario():
            await self.session.on_event({"type": "input_audio_buffer.speech_started"})
            self.now += 30
            await self.session.on_message(self.frame(1))
            self.assertIsNone(self.session.proactive_task)

        self.run_with({}, scenario)

    def test_tool_output_carries_the_grid_and_the_hint_count(self):
        result = {"reply_text": "You've had three hints...", "detected": {"concept": "c", "mistake": "m", "step": "1"},
                  "memory_updated": False, "speak": True, "hints_given": 3, "give_solution": True}

        async def scenario():
            await self.session._on_function_call("give_hint", "c9", "{}")

        self.run_with(result, scenario)
        out = json.loads(self.sent[-1]["item"]["output"])
        self.assertTrue(out["give_solution"])
        self.assertEqual(out["hints_given"], 3)
        self.assertNotIn("speak", out)

    def test_events_match_the_realtime_api(self):
        from pydantic import TypeAdapter
        try:
            from openai.types.realtime import ConversationItemCreateEventParam, ResponseCreateEventParam
        except ImportError:
            self.skipTest("openai SDK not installed")
        TypeAdapter(ConversationItemCreateEventParam).validate_python({
            "type": "conversation.item.create",
            "item": {"type": "message", "role": "system", "content": [{"type": "input_text", "text": "x"}]}})
        TypeAdapter(ResponseCreateEventParam).validate_python({"type": "response.create"})


class CourseTest(TempDb):
    def test_upload_text_and_read_it_back(self):
        r = self.client.post("/courses/upload", data={"student_id": "s1", "title": "Équations",
                                                      "text": "Méthode du prof : on isole x en divisant."})
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual((body["title"], body["chars"]), ("Équations", 41))
        latest = self.client.get("/courses/s1").json()["course"]
        self.assertEqual(latest["title"], "Équations")
        self.assertIn("divisant", latest["preview"])
        self.assertIsNone(self.client.get("/courses/nobody").json()["course"])

    def test_text_file_photo_and_refusals(self):
        r = self.client.post("/courses/upload", data={"student_id": "s1"},
                             files={"file": ("cours.md", "# Cours\nConvention : x en premier.".encode(), "text/markdown")})
        self.assertEqual(r.status_code, 200)
        r = self.client.post("/courses/upload", data={"student_id": "s1"},
                             files={"file": ("page.jpg", b"jpeg", "image/jpeg")})
        self.assertEqual(r.status_code, 200)  # read with read_photo (the demo page in mocks)
        self.assertEqual(memory.latest_course("s1")["text"], mocks.read_photo(b""))
        r = self.client.post("/courses/upload", data={"student_id": "s1"},
                             files={"file": ("cours.pdf", b"%PDF", "application/pdf")})
        self.assertEqual(r.status_code, 422)  # PDFs are read since vote item 7; a broken one is refused
        r = self.client.post("/courses/upload", data={"student_id": "s1"},
                             files={"file": ("cours.docx", b"PK", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        self.assertEqual(r.status_code, 415)
        self.assertEqual(self.client.post("/courses/upload", data={"student_id": "s1"}).status_code, 400)

    def test_live_tutor_follows_the_course(self):
        self.assertEqual(live.instructions(None), live.LIVE_RULES)
        memory.save_course("s1", "Cours", "Convention du prof : toujours vérifier la solution.")
        sent = []

        class Conn:
            async def send(self, event):
                sent.append(event)

        async def to_app(msg):
            pass

        asyncio.run(live.RealtimeLive(to_app, "s1", "c-1", Conn()).start())
        rules = sent[0]["session"]["instructions"]
        self.assertTrue(rules.startswith(live.LIVE_RULES))
        self.assertIn("toujours vérifier la solution", rules)
        self.assertIn("language the student speaks", rules)


class SeedTest(TempDb):
    def test_days_ago_keeps_yesterday_yesterday(self):
        memory.seed(SEED)
        for record in memory.get_records(SEED["student_id"]):
            self.assertEqual(flow._when(record["last_seen"]), "yesterday")
        self.assertEqual(memory.weakest(SEED["student_id"])["concept"], "derivatives")  # /ask demo unchanged


if __name__ == "__main__":
    unittest.main()
