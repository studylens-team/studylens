"""Live mode with a poor camera (Mouad, Dec 12 13:03): when the sheet can't be read from the live
frames, the tutor asks for one clear photo, reads it, and carries on live.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too
_os.environ.setdefault("TUTOR_FOLLOW_STUDENT", "0")
_os.environ.setdefault("LIVE_CHECK_PHOTO", "0")

import asyncio
import base64
import json
import os
import tempfile
import types
import unittest
from unittest import mock

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend import live  # noqa: E402
from backend.harness import flow, memory  # noqa: E402
from backend.main import app  # noqa: E402
from backend.tools import mocks_scenario  # noqa: E402
from tests.test_live import CONTRACT, pcm, silence, speak_then_pause, until  # noqa: E402

BLUR = b"\xff\xd8blurry live frame"
SHARP = b"\xff\xd8sharp full-resolution photo"


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def camera_tools():
    """The scenario tools, except that the blurry live frame can't be read (the real read_photo
    raises ValueError("photo unreadable") then)."""
    read = []

    def read_photo(photo):
        read.append(photo)
        if photo == BLUR:
            raise ValueError("photo unreadable")
        return mocks_scenario.read_photo(photo)

    tools = types.SimpleNamespace(**{n: getattr(mocks_scenario, n) for n in (
        "transcribe", "check_work", "write_hint", "new_exercise", "speak")}, read_photo=read_photo)
    return tools, read


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "photo.db")

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db


class UnreadablePageTest(TempDb):
    def test_an_unreadable_page_asks_for_a_photo_and_changes_nothing(self):
        tools, _ = camera_tools()
        for mode in ("hint", "check"):
            out = flow.live_turn(mode, BLUR, "help", "s1", "p-1", True, tools=tools)
            self.assertEqual(out["reply_text"], flow.ASK_PHOTO)
            self.assertEqual(out["error"], "unreadable_page")
            self.assertTrue(out["need_photo"])
            self.assertFalse(out["memory_updated"])
        self.assertEqual(memory.hint_keys("s1"), [])  # no hint counted on a page nobody could read
        self.assertEqual(memory.error_counts("s1"), {})

    def test_an_empty_read_counts_as_unreadable(self):
        tools, _ = camera_tools()
        tools.read_photo = lambda _photo: "  \n"
        self.assertTrue(flow.live_turn("hint", BLUR, "help", "s1", "p-1", True, tools=tools)["need_photo"])


class DemoModeTest(TempDb):
    def test_blurry_camera_then_a_clear_photo_then_live_again(self):
        tools, read = camera_tools()
        with mock.patch.object(live.MockLive, "tools", tools), \
                TestClient(app).websocket_connect("/live?student_id=s1&session_id=photo-1") as ws:
            ws.receive_json()  # ready
            ws.send_text(json.dumps({"type": "frame", "data": b64(BLUR)}))
            speak_then_pause(ws)  # "help me": the frame can't be read
            request, seen = until(ws, "photo_request")
            self.assertEqual(request, {"type": "photo_request", "reason": "unreadable_page",
                                       "text": flow.ASK_PHOTO, "caption": live.PHOTO_CAPTION})
            reply, _ = until(ws, "reply_text")
            self.assertEqual(reply["text"], flow.ASK_PHOTO)  # said out loud too
            until(ws, "reply_done")
            self.assertNotIn("detected", [m["type"] for m in seen])

            ws.send_text(json.dumps({"type": "photo", "data": b64(SHARP)}))
            reply, seen = until(ws, "reply_text")  # the question that waited gets its answer now
            detected = next(m for m in seen if m["type"] == "detected")
            self.assertEqual(detected["tool"], "give_hint")
            self.assertEqual(reply["text"], mocks_scenario.write_hint("", "", {}))
            self.assertEqual(read[-1], SHARP)
            until(ws, "reply_done")

            ws.send_text(json.dumps({"type": "frame", "data": b64(BLUR)}))
            speak_then_pause(ws)  # still within PHOTO_KEEP_S: the tools read the photo, not the frame
            reply, seen = until(ws, "reply_text")
            self.assertNotIn("photo_request", [m["type"] for m in seen])
            self.assertTrue(reply["text"].startswith("Small slip in step 2"))
            self.assertEqual(read[-1], SHARP)

    def test_a_broken_photo_gets_an_error_and_the_session_goes_on(self):
        with TestClient(app).websocket_connect("/live?student_id=s1&session_id=photo-2") as ws:
            ws.receive_json()
            ws.send_text(json.dumps({"type": "photo", "data": "not base64!"}))
            self.assertEqual(ws.receive_json()["error"], "bad_photo")
            ws.send_text(json.dumps({"type": "frame", "data": b64(SHARP)}))
            speak_then_pause(ws)
            until(ws, "reply_text")

    def test_a_check_on_its_own_asks_for_the_photo_only_once(self):
        tools, _ = camera_tools()
        with mock.patch.object(live.MockLive, "tools", tools), \
                TestClient(app).websocket_connect("/live?student_id=s1&session_id=photo-3") as ws:
            ws.receive_json()
            ws.send_text(json.dumps({"type": "frame", "data": b64(BLUR)}))
            silence(ws, 5)  # quiet long enough: the tutor looks on its own and can't read the page
            until(ws, "photo_request")
            reply, _ = until(ws, "reply_text")
            self.assertEqual(reply["text"], flow.ASK_PHOTO)
            until(ws, "reply_done")
            silence(ws, 20)  # another check on its own 15 s later stays quiet
            ws.send_text(json.dumps({"type": "commit"}))  # a question, so there's something to wait for
            _, seen = until(ws, "reply_done")
            self.assertEqual([m["type"] for m in seen].count("photo_request"), 1)  # only the asked turn


class RealtimeTest(TempDb):
    def setUp(self):
        super().setUp()
        self.sent, self.to_app, self.now = [], [], 100.0

        class Conn:
            async def send(inner, event):
                self.sent.append(event)

        async def send(msg):
            self.to_app.append(msg)

        self.session = live.RealtimeLive(send, "s1", "rt-photo", Conn())
        self.session.clock = lambda: self.now
        self.session.last_activity = self.now

    def unreadable(self):
        return {"reply_text": flow.ASK_PHOTO, "detected": dict(flow.NO_DETECTION), "memory_updated": False,
                "error": "unreadable_page", "need_photo": True, "speak": True}

    def system_notes(self):
        return [e["item"]["content"][0]["text"] for e in self.sent
                if e["type"] == "conversation.item.create" and e["item"].get("role") == "system"]

    def test_tool_asks_for_the_photo_then_the_photo_resumes_the_turn(self):
        async def scenario():
            await self.session.on_message({"type": "frame", "data": b64(BLUR)})
            await self.session._on_function_call("give_hint", "c1", json.dumps({"question": "help"}))
            await self.session.on_message({"type": "photo", "data": b64(SHARP)})

        with mock.patch.object(live, "live_turn", return_value=self.unreadable()):
            asyncio.run(scenario())
        self.assertEqual(self.to_app[0]["type"], "photo_request")
        output = next(e for e in self.sent if e["item"]["type"] == "function_call_output")
        self.assertTrue(json.loads(output["item"]["output"])["need_photo"])
        image = next(e for e in self.sent if e["type"] == "conversation.item.create"
                     and e["item"]["type"] == "message" and e["item"]["role"] == "user")
        self.assertEqual(image["item"]["content"][0]["detail"], "high")
        self.assertTrue(image["item"]["id"].startswith("studylens_photo_"))
        self.assertEqual(self.system_notes(), [live.PHOTO_NOTE])
        self.assertEqual(self.sent[-1]["type"], "response.create")
        self.assertIsNone(self.session.pending)
        self.assertEqual(self.session.page(), SHARP)
        self.now += live.PHOTO_KEEP_S + 1
        self.assertEqual(self.session.page(), BLUR)  # later, back to the live camera

    def test_the_model_can_ask_itself_and_a_new_photo_replaces_the_old_one(self):
        async def scenario():
            await self.session._on_function_call("ask_for_photo", "c2", "{}")
            await self.session.on_event({"type": "response.done"})  # then the tutor asks out loud
            await self.session.on_event({"type": "response.done"})
            await self.session.on_message({"type": "photo", "data": b64(SHARP)})
            await self.session.on_event({"type": "response.done"})  # the answer from the photo
            await self.session.on_message({"type": "photo", "data": b64(SHARP + b"2")})

        with mock.patch.object(live, "live_turn") as turn:
            asyncio.run(scenario())
        turn.assert_not_called()
        self.assertEqual(self.to_app[0]["type"], "photo_request")
        deleted = [e["item_id"] for e in self.sent if e["type"] == "conversation.item.delete"]
        self.assertEqual(len(deleted), 1)
        self.assertTrue(deleted[0].startswith("studylens_photo_"))
        self.assertEqual(self.system_notes(), [live.PHOTO_NOTE, live.PHOTO_UNASKED_NOTE])

    def test_a_photo_during_an_answer_waits_for_it_to_finish(self):
        async def scenario():
            self.session.responding = True
            await self.session.on_message({"type": "photo", "data": b64(SHARP)})
            self.assertEqual(self.system_notes(), [])
            await self.session.on_event({"type": "response.done"})

        asyncio.run(scenario())
        self.assertEqual(self.system_notes(), [live.PHOTO_UNASKED_NOTE])
        self.assertEqual(self.sent[-1]["type"], "response.create")

    def test_a_check_on_its_own_asks_once(self):
        async def scenario():
            self.now += 5
            await self.session.on_message({"type": "frame", "data": b64(BLUR)})
            await self.session.proactive_task
            await self.session.on_event({"type": "response.done"})
            self.now += 20
            await self.session.on_message({"type": "frame", "data": b64(BLUR + b"x")})
            await self.session.proactive_task

        with mock.patch.object(live, "live_turn", return_value=self.unreadable()) as turn:
            asyncio.run(scenario())
        self.assertEqual(turn.call_count, 2)
        self.assertEqual([m["type"] for m in self.to_app].count("photo_request"), 1)
        self.assertEqual(self.system_notes(), [live.PHOTO_ASK_NOTE.format(lang=live.speak_in(memory.DEFAULT_SETTINGS))])

    def test_events_match_the_realtime_api(self):
        from pydantic import TypeAdapter
        try:
            from openai.types.realtime import ConversationItemCreateEventParam, ConversationItemDeleteEventParam
        except ImportError:
            self.skipTest("openai SDK not installed")

        async def scenario():
            await self.session.on_message({"type": "photo", "data": b64(SHARP)})
            await self.session.on_message({"type": "photo", "data": b64(SHARP + b"2")})

        asyncio.run(scenario())
        for event in self.sent:
            if event["type"] == "conversation.item.create":
                TypeAdapter(ConversationItemCreateEventParam).validate_python(event)
            elif event["type"] == "conversation.item.delete":
                TypeAdapter(ConversationItemDeleteEventParam).validate_python(event)


class ContractTest(unittest.TestCase):
    def test_the_contract_names_the_new_messages(self):
        self.assertIn("photo", CONTRACT["client_to_server"])
        self.assertIn("photo_request", CONTRACT["server_to_client"])
        self.assertIn("bad_photo", CONTRACT["server_to_client"]["error"]["error"])


if __name__ == "__main__":
    unittest.main()
