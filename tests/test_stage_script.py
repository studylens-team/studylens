"""Adam's stage script (Dec 13 07:07): the student speaks Darija while the app is set to French, and
"W daba, hadi s7i7a?" makes the camera take one sharp photo by itself before the check.

Both switches are on by default (backend/live.py); tests/conftest.py turns them off for the older
tests, so each test here sets them itself.

Run: USE_MOCKS=1 python3 -m pytest -q tests/test_stage_script.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")

import asyncio
import json
import os
from unittest import mock

from backend import live
from backend.harness import flow, memory
from tests.test_hq_photo import BLUR, SHARP, TempDb, b64

ON = {"TUTOR_FOLLOW_STUDENT": "1", "LIVE_CHECK_PHOTO": "1"}
CORRECT = {"reply_text": "Correct.", "detected": dict(flow.NO_DETECTION), "memory_updated": True}


class SwitchesTest(TempDb):
    def test_both_are_on_unless_turned_off(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TUTOR_FOLLOW_STUDENT", None)
            os.environ.pop("LIVE_CHECK_PHOTO", None)
            self.assertTrue(live.follow_student())
            self.assertTrue(live.check_photo_on())
        for off in ("0", "false", "No", " off "):
            with mock.patch.dict(os.environ, {"TUTOR_FOLLOW_STUDENT": off, "LIVE_CHECK_PHOTO": off}):
                self.assertFalse(live.follow_student())
                self.assertFalse(live.check_photo_on())


class DarijaTest(TempDb):
    def test_french_is_the_default_and_the_student_s_language_wins(self):
        with mock.patch.dict(os.environ, ON):
            rules = live.family_rules({"language": "French"})
            lang = live.speak_in({"language": "French"})
        self.assertIn("Speak French by default", rules)
        self.assertIn("Moroccan Darija", rules)
        self.assertNotIn("Always speak", rules)
        self.assertEqual(lang, "in the language the student speaks (French until they have spoken)")

    def test_turned_off_the_set_language_always_wins(self):
        with mock.patch.dict(os.environ, {"TUTOR_FOLLOW_STUDENT": "0"}):
            self.assertIn("- Always speak French, whatever language the student speaks.",
                          live.family_rules({"language": "French"}))
            self.assertEqual(live.speak_in({"language": "French"}), "in French")

    def test_a_cleared_language_is_unchanged(self):
        with mock.patch.dict(os.environ, ON):
            self.assertEqual(live.family_rules({"language": ""}), "")
            self.assertEqual(live.speak_in({"language": ""}), "in the student's language")


class CheckPhotoTest(TempDb):
    def setUp(self):
        super().setUp()
        self.sent, self.to_app, self.now = [], [], 100.0

        class Conn:
            async def send(inner, event):
                self.sent.append(event)

        async def send(msg):
            self.to_app.append(msg)

        self.session = live.RealtimeLive(send, "s1", "rt-stage", Conn())
        self.session.clock = lambda: self.now
        self.session.last_activity = self.now

    def outputs(self):
        return [json.loads(e["item"]["output"]) for e in self.sent
                if e["type"] == "conversation.item.create" and e["item"]["type"] == "function_call_output"]

    def test_asked_check_takes_a_photo_then_checks_it(self):
        async def scenario():
            await self.session.on_message({"type": "frame", "data": b64(BLUR)})
            await self.session._on_function_call("check_work", "c1", json.dumps({"question": "hadi s7i7a?"}))
            await self.session.on_event({"type": "response.done"})  # follow-up: "hold still"
            await self.session.on_event({"type": "response.done"})
            await self.session.on_message({"type": "photo", "data": b64(SHARP)})
            await self.session._on_function_call("check_work", "c2", json.dumps({"question": "hadi s7i7a?"}))

        with mock.patch.dict(os.environ, ON), \
                mock.patch.object(live, "live_turn", return_value=dict(CORRECT)) as turn:
            asyncio.run(scenario())
        request = self.to_app[0]
        self.assertEqual(request["type"], "photo_request")
        self.assertEqual(request["reason"], "confirm_check")
        self.assertEqual(request["caption"], live.CHECK_PHOTO_CAPTION)
        first, second = self.outputs()
        self.assertTrue(first["taking_photo"])
        self.assertNotIn("need_photo", first)
        self.assertEqual(turn.call_count, 1)  # the check ran once, on the sharp photo
        self.assertEqual(turn.call_args.args[1], SHARP)
        self.assertEqual(second["reply_text"], "Correct.")
        self.assertIn(live.PHOTO_NOTE, [e["item"]["content"][0]["text"] for e in self.sent
                                        if e["type"] == "conversation.item.create"
                                        and e["item"].get("role") == "system"])

    def test_the_check_photo_is_kept_briefly_so_the_next_line_is_read_live(self):
        async def scenario():
            await self.session.on_message({"type": "frame", "data": b64(BLUR)})
            await self.session._on_function_call("check_work", "c1", "{}")
            await self.session.on_message({"type": "photo", "data": b64(SHARP)})

        with mock.patch.dict(os.environ, ON), mock.patch.object(live, "live_turn", return_value=dict(CORRECT)):
            asyncio.run(scenario())
        self.assertEqual(self.session.page(), SHARP)
        self.now += live.CHECK_PHOTO_KEEP_S + 1
        self.assertEqual(self.session.page(), BLUR)

    def test_no_photo_came_so_the_next_ask_checks_the_live_frame(self):
        async def scenario():
            await self.session.on_message({"type": "frame", "data": b64(BLUR)})
            await self.session._on_function_call("check_work", "c1", "{}")
            await self.session._on_function_call("check_work", "c2", "{}")

        with mock.patch.dict(os.environ, ON), \
                mock.patch.object(live, "live_turn", return_value=dict(CORRECT)) as turn:
            asyncio.run(scenario())
        self.assertEqual([m["type"] for m in self.to_app].count("photo_request"), 1)
        self.assertEqual(turn.call_count, 1)
        self.assertEqual(turn.call_args.args[1], BLUR)

    def test_off_or_no_camera_or_a_hint_checks_at_once(self):
        async def scenario():
            await self.session._on_function_call("check_work", "c1", "{}")  # no camera yet
            await self.session.on_message({"type": "frame", "data": b64(BLUR)})
            await self.session._on_function_call("give_hint", "c2", "{}")

        with mock.patch.dict(os.environ, ON), \
                mock.patch.object(live, "live_turn", return_value=dict(CORRECT)) as turn:
            asyncio.run(scenario())
        self.assertEqual(turn.call_count, 2)
        self.assertNotIn("photo_request", [m["type"] for m in self.to_app])

        async def off():
            await self.session._on_function_call("check_work", "c3", "{}")

        with mock.patch.dict(os.environ, {"LIVE_CHECK_PHOTO": "0"}), \
                mock.patch.object(live, "live_turn", return_value=dict(CORRECT)) as turn:
            asyncio.run(off())
        turn.assert_called_once()
        self.assertNotIn("photo_request", [m["type"] for m in self.to_app])

    def test_a_check_on_its_own_never_takes_a_photo(self):
        async def scenario():
            self.now += 5
            await self.session.on_message({"type": "frame", "data": b64(BLUR)})
            await self.session.proactive_task

        with mock.patch.dict(os.environ, ON), \
                mock.patch.object(live, "live_turn", return_value=dict(CORRECT, speak=False)) as turn:
            asyncio.run(scenario())
        turn.assert_called_once()
        self.assertNotIn("photo_request", [m["type"] for m in self.to_app])


if __name__ == "__main__":
    import unittest
    unittest.main()
