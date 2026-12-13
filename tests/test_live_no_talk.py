"""Live mode when the student never talks (Adam, Dec 12 18:18): the camera is on, the tutor
watches the page and says a mistake by itself as soon as it sees one, in French by default.

Run: USE_MOCKS=1 python -m pytest -q tests/test_live_no_talk.py
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too
_os.environ.setdefault("TUTOR_FOLLOW_STUDENT", "0")
_os.environ.setdefault("LIVE_CHECK_PHOTO", "0")

import asyncio
import base64
from unittest import mock

from backend import live
from backend.harness import memory
from tests.test_tutor_rules import TempDb

MISTAKE = {"reply_text": "Let's pause on step 2: the 3 only multiplies the x.", "speak": True,
           "detected": {"concept": "linear equations", "mistake": "distribution", "step": "2"},
           "memory_updated": True, "error_type": "method"}
RIGHT = {"reply_text": "", "speak": False, "memory_updated": False,
         "detected": {"concept": None, "mistake": None, "step": None}}


class NoTalkTest(TempDb):
    def setUp(self):
        super().setUp()
        self.sent, self.to_app, self.now = [], [], 1000.0

        class Conn:
            async def send(inner, event):
                self.sent.append(event)

        async def send(msg):
            self.to_app.append(msg)

        self.session = live.RealtimeLive(send, "s1", "nt-1", Conn())
        self.session.clock = lambda: self.now
        self.session.last_activity = self.now  # the session just opened: nobody has said anything
        french = mock.patch.dict(memory.DEFAULT_SETTINGS, {"language": "French"})  # the shipped default
        french.start()
        self.addCleanup(french.stop)

    def frame(self, n):
        return {"type": "frame", "data": base64.b64encode(b"\xff\xd8sheet-%d" % n).decode()}

    def notes(self):
        return [e["item"]["content"][0]["text"] for e in self.sent
                if e["type"] == "conversation.item.create" and e["item"]["role"] == "system"]

    def test_the_page_alone_starts_the_tutor_in_french(self):
        results = iter([RIGHT, MISTAKE])

        async def scenario():
            # frames only, about one a second, no audio at all
            for n in range(1, 15):
                self.now += 1
                await self.session.on_message(self.frame(n))
                task = self.session.proactive_task
                if task is not None and not task.done():
                    await task

        with mock.patch.object(live, "live_turn", side_effect=lambda *a, **k: next(results)) as turn:
            asyncio.run(scenario())
        # first look 2.5 s after opening (page right: silent), the next 8 s later finds the mistake
        self.assertEqual(turn.call_count, 2)
        self.assertTrue(all(c.kwargs["proactive"] for c in turn.call_args_list))
        self.assertEqual(len(self.notes()), 1)
        note = self.notes()[0]
        self.assertIn("in French", note)
        self.assertIn("without being asked", note)
        self.assertIn("the 3 only multiplies the x", note)
        self.assertEqual(self.sent[-1]["type"], "response.create")  # the tutor speaks now
        detected = [m for m in self.to_app if m["type"] == "detected"]
        self.assertTrue(detected[0]["proactive"])

    def test_a_language_set_by_a_parent_wins(self):
        memory.save_settings("s1", {"language": "Arabic"})

        async def scenario():
            self.now += 3
            await self.session.on_message(self.frame(1))
            await self.session.proactive_task

        with mock.patch.object(live, "live_turn", return_value=MISTAKE):
            asyncio.run(scenario())
        self.assertIn("in Arabic", self.notes()[0])
        self.assertIn("Always speak Arabic", live.instructions(None, memory.get_settings("s1")))
