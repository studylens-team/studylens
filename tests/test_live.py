"""Live mode (/live): demo mode over a real WebSocket, and the Realtime bridge with a fake connection.

Run: python -m unittest discover -s tests -v
"""

import os as _os

_os.environ.setdefault("TUTOR_LANGUAGE", "English")  # what tests/conftest.py does, for python -m unittest too
_os.environ.setdefault("TUTOR_FOLLOW_STUDENT", "0")
_os.environ.setdefault("LIVE_CHECK_PHOTO", "0")

import asyncio
import contextlib
import base64
import json
import os
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["USE_MOCKS"] = "1"

from fastapi.testclient import TestClient  # noqa: E402

from backend import live  # noqa: E402
from backend.harness import memory  # noqa: E402
from backend.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SEED = json.loads((ROOT / "fixtures" / "demo" / "memory_seed.json").read_text(encoding="utf-8"))
EXPECTED = json.loads((ROOT / "fixtures" / "demo" / "codex_exercise.json").read_text(encoding="utf-8"))["expected_answer"]
CONTRACT = json.loads((ROOT / "contracts" / "live.json").read_text(encoding="utf-8"))


def pcm(seconds: float, amplitude: int) -> str:
    """Base64 PCM 16-bit, 24 kHz: a square wave at `amplitude` (0 = silence)."""
    n = int(live.SAMPLE_RATE * seconds)
    samples = [amplitude if (i // 20) % 2 else -amplitude for i in range(n)]
    return base64.b64encode(struct.pack(f"<{n}h", *samples)).decode("ascii")


def speak_then_pause(ws):
    """About a second of talking, then a second of silence, in 100 ms chunks like the app."""
    for _ in range(10):
        ws.send_text(json.dumps({"type": "audio", "data": pcm(0.1, 3000)}))
    for _ in range(10):
        ws.send_text(json.dumps({"type": "audio", "data": pcm(0.1, 0)}))


def silence(ws, seconds):
    """Seconds of silence in 100 ms chunks, like the app's open mic."""
    for _ in range(int(seconds * 10)):
        ws.send_text(json.dumps({"type": "audio", "data": pcm(0.1, 0)}))


def until(ws, kind):
    seen = []
    while True:
        msg = ws.receive_json()
        seen.append(msg)
        if msg["type"] == kind:
            return msg, seen


class TempDb(unittest.TestCase):
    def setUp(self):
        self._old_db = os.environ.get("DATABASE_PATH")
        os.environ["DATABASE_PATH"] = os.path.join(tempfile.mkdtemp(), "live.db")
        memory.seed(SEED)
        self.student = SEED["student_id"]
        # The recall of a past mistake at the start of a session has its own tests
        # (tests/test_visible_memory.py); these tests count the messages of a turn without it.
        recall = mock.patch.object(live.LiveSession, "load_recall", return_value=None)
        recall.start()
        self.addCleanup(recall.stop)

    def tearDown(self):
        if self._old_db is None:
            os.environ.pop("DATABASE_PATH", None)
        else:
            os.environ["DATABASE_PATH"] = self._old_db


class LiveDemoModeTest(TempDb):
    def test_talk_with_the_camera_on_and_get_answers_without_a_button(self):
        """The equation scenario: a hint, a checked slip, then the tutor speaks first twice."""
        client = TestClient(app)
        with client.websocket_connect(f"/live?student_id={self.student}&session_id=live-1") as ws:
            ready = ws.receive_json()
            self.assertEqual(ready, {"type": "ready", "mocks": True, "sample_rate": 24000})
            ws.send_text(json.dumps({"type": "frame", "data": base64.b64encode(b"\xff\xd8jpeg").decode()}))

            speak_then_pause(ws)  # first question: a hint, no answer given
            reply, seen = until(ws, "reply_text")
            kinds = [m["type"] for m in seen]
            self.assertEqual(kinds[:3], ["speech_started", "speech_stopped", "transcript"])
            detected = next(m for m in seen if m["type"] == "detected")
            self.assertEqual(detected["tool"], "give_hint")
            self.assertFalse(detected["memory_updated"])
            self.assertIn("equals sign", reply["text"])
            until(ws, "reply_done")

            speak_then_pause(ws)  # second question: checked, an inattention slip, said briefly
            reply, seen = until(ws, "reply_text")
            detected = next(m for m in seen if m["type"] == "detected")
            self.assertEqual(detected["tool"], "check_work")
            self.assertTrue(detected["memory_updated"])
            self.assertTrue(reply["text"].startswith("Small slip in step 2"))
            until(ws, "reply_done")

            silence(ws, 5)  # nobody talks: the tutor speaks first, yesterday's trap
            reply, seen = until(ws, "reply_text")
            self.assertIn("exactly the same trap as yesterday", reply["text"])
            until(ws, "reply_done")

            silence(ws, 16)  # 15 s later: a method mistake, the principle again
            reply, _ = until(ws, "reply_text")
            self.assertTrue(reply["text"].startswith("Let's pause on step 5"))
            until(ws, "reply_done")

            silence(ws, 16)  # the work is right now: the tutor stays quiet
            ws.send_text(json.dumps({"type": "commit"}))  # then a question, to end the test
            _, seen = until(ws, "reply_text")
            self.assertFalse(any("Small slip" in m.get("text", "") for m in seen))

        counts = memory.error_counts(self.student)["linear equations"]
        self.assertEqual(counts, {"inattention": 1, "method": 1, "habit": 1})
        habit = memory.find(self.student, "linear equations", "sign not changed when moving a term to the other side")
        self.assertEqual(habit["count"], 2)  # the dashboard sees it

    def test_commit_ends_the_turn_and_noise_alone_does_not(self):
        client = TestClient(app)
        with client.websocket_connect("/live") as ws:
            ws.receive_json()
            for _ in range(10):  # a click (50 ms) then silence: too short to be a question
                ws.send_text(json.dumps({"type": "audio", "data": pcm(0.05 if _ == 0 else 0.1, 3000 if _ == 0 else 0)}))
            ws.send_text(json.dumps({"type": "commit"}))
            _, seen = until(ws, "reply_text")
            self.assertEqual(sum(m["type"] == "transcript" for m in seen), 1)
            detected = next(m for m in seen if m["type"] == "detected")
            self.assertEqual(detected["detected"], {"concept": None, "mistake": None, "step": None})

    def test_broken_messages_are_skipped(self):
        client = TestClient(app)
        with client.websocket_connect("/live") as ws:
            ws.receive_json()
            ws.send_text("not json")
            ws.send_text(json.dumps({"type": "audio", "data": "%%%"}))
            ws.send_text(json.dumps({"type": "frame"}))
            ws.send_text(json.dumps({"type": "commit"}))
            reply, _ = until(ws, "reply_text")
            self.assertTrue(reply["text"])

    def test_no_frame_yet_asks_for_the_page(self):
        client = TestClient(app)
        with client.websocket_connect("/live") as ws:
            ws.receive_json()
            ws.send_text(json.dumps({"type": "commit"}))
            reply, _ = until(ws, "reply_text")
            self.assertIn("Point the camera", reply["text"])

    def test_contract_lists_every_message_the_server_sends(self):
        sent = {"ready", "speech_started", "speech_stopped", "transcript", "detected",
                "audio", "reply_text", "reply_done", "error", "photo_request"}
        self.assertEqual(set(CONTRACT["server_to_client"]), sent)
        self.assertEqual(set(CONTRACT["client_to_server"]), {"audio", "frame", "commit", "photo"})


class FakeConn:
    """Stands in for an open OpenAI Realtime connection: records what we send, replays events."""

    def __init__(self, events):
        self.sent = []
        self.events = events

    async def send(self, event):
        self.sent.append(event)

    def __aiter__(self):
        return self._gen()

    replayed = False

    async def _gen(self):
        for event in self.events:
            await asyncio.sleep(0.01)
            yield event
        self.replayed = True


class RealtimeBridgeTest(TempDb):
    def run_session(self, events, from_app):
        conn = FakeConn(events)
        to_app = []
        queue = list(from_app)

        async def receive():
            if queue:
                return queue.pop(0)
            while not conn.replayed:  # the app stays connected until the events are replayed
                await asyncio.sleep(0.01)
            raise AppGone()  # then it leaves (OpenAI closing first would start the demo fallback)

        async def send(msg):
            to_app.append(msg)

        class Connect:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *exc):
                return False

        tool_reply = {"reply_text": "Step 2 has a mistake: product rule forgotten. Try that step again.",
                      "detected": {"concept": "derivatives", "mistake": "product rule forgotten", "step": "2"},
                      "memory_updated": True}
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "test", "OPENAI_REALTIME_MODEL": ""}), \
                mock.patch.object(live, "live_turn", return_value=tool_reply) as turn:
            with self.assertRaises(AppGone), self.assertLogs("studylens.live", "ERROR"):
                asyncio.run(live.run(receive, send, self.student, "rt-1", use_mocks=False, connect=Connect))
        self.assertEqual(to_app[-2]["error"], "realtime_unavailable")  # OpenAI closed: demo mode takes over
        self.assertTrue(to_app[-1]["mocks"])
        del to_app[-2:]
        return conn, to_app, turn

    def test_full_turn_frame_tool_call_and_voice(self):
        frame = base64.b64encode(b"\xff\xd8page").decode()
        events = [
            {"type": "input_audio_buffer.speech_started"},
            {"type": "input_audio_buffer.speech_stopped"},
            {"type": "input_audio_buffer.committed"},
            {"type": "conversation.item.input_audio_transcription.completed", "transcript": "Is step 2 right?"},
            {"type": "response.function_call_arguments.done", "name": "check_work", "call_id": "c1",
             "arguments": json.dumps({"question": "Is step 2 right?"})},
            {"type": "response.done"},
            {"type": "response.output_audio.delta", "delta": "QUJD"},
            {"type": "response.output_audio_transcript.done", "transcript": "Look at step 2 again."},
            {"type": "response.done"},
        ]
        conn, to_app, turn = self.run_session(events, [{"type": "frame", "data": frame},
                                                       {"type": "audio", "data": pcm(0.1, 3000)}])
        kinds = [e["type"] for e in conn.sent]
        session = conn.sent[0]["session"]
        self.assertEqual(session["audio"]["input"]["format"], {"type": "audio/pcm", "rate": 24000})
        self.assertFalse(session["audio"]["input"]["turn_detection"]["create_response"])
        self.assertTrue(session["audio"]["input"]["turn_detection"]["interrupt_response"])
        self.assertEqual({t["name"] for t in session["tools"]}, {"check_work", "give_hint", "new_exercise", "ask_for_photo"})
        self.assertIn("input_audio_buffer.append", kinds)
        # After the turn is committed: the latest frame, then the request for an answer.
        image = next(e for e in conn.sent if e["type"] == "conversation.item.create"
                     and e["item"]["type"] == "message")
        self.assertEqual(image["item"]["content"][0]["image_url"], "data:image/jpeg;base64," + frame)
        self.assertLess(kinds.index("conversation.item.create"), kinds.index("response.create"))
        # The tool ran through the Harness with the frame and the question, and its result went back.
        args = turn.call_args.args
        self.assertEqual(args[:5], ("check", b"\xff\xd8page", "Is step 2 right?", self.student, "rt-1"))
        self.assertFalse(args[5])
        output = next(e for e in conn.sent if e["type"] == "conversation.item.create"
                      and e["item"]["type"] == "function_call_output")
        self.assertEqual(output["item"]["call_id"], "c1")
        self.assertNotIn(EXPECTED, output["item"]["output"])
        self.assertEqual(kinds.count("response.create"), 2)  # the answer, then the follow-up after the tool
        app_kinds = [m["type"] for m in to_app]
        self.assertEqual(app_kinds[0], "ready")
        for kind in ("speech_started", "speech_stopped", "transcript", "detected", "audio", "reply_text", "reply_done"):
            self.assertIn(kind, app_kinds)
        self.assertEqual(next(m for m in to_app if m["type"] == "audio")["data"], "QUJD")

    def test_same_frame_is_not_sent_twice(self):
        frame = base64.b64encode(b"\xff\xd8page").decode()
        events = [{"type": "input_audio_buffer.committed"}, {"type": "input_audio_buffer.committed"}]
        conn, _, _ = self.run_session(events, [{"type": "frame", "data": frame}])
        images = [e for e in conn.sent if e["type"] == "conversation.item.create"]
        self.assertEqual(len(images), 1)

    def test_default_model_when_blank(self):
        with mock.patch.dict(os.environ, {"OPENAI_REALTIME_MODEL": " ", "OPENAI_REALTIME_VOICE": ""}):
            settings = live.realtime_settings()
        self.assertEqual(settings["model"], live.REALTIME_MODEL_DEFAULT)
        self.assertEqual(settings["voice"], live.REALTIME_VOICE_DEFAULT)

    def test_real_mode_without_a_key_says_so_then_runs_the_demo(self):
        sent, receive = self._app(["commit"])
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": ""}):
            with self.assertRaises(AppGone):
                asyncio.run(live.run(receive, send_to(sent), "s1", "x", use_mocks=False))
        self.assertEqual(sent[0]["error"], "no_api_key")
        self.assertEqual(sent[1], {"type": "ready", "mocks": True, "sample_rate": live.SAMPLE_RATE})
        self.assertTrue(any(m["type"] == "reply_text" for m in sent))

    def test_realtime_failure_falls_back_to_the_demo(self):
        @contextlib.asynccontextmanager
        async def connect():
            raise OSError("401 invalid api key")
            yield  # pragma: no cover

        sent, receive = self._app(["commit"])
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
            with self.assertLogs("studylens.live", "ERROR") as logs:
                with self.assertRaises(AppGone):
                    asyncio.run(live.run(receive, send_to(sent), "s1", "x", use_mocks=False, connect=connect))
        self.assertIn("401 invalid api key", logs.output[0])
        self.assertEqual(sent[0]["error"], "realtime_unavailable")
        self.assertIn("demo mode", sent[0]["message"])
        self.assertTrue(sent[1]["mocks"])
        self.assertTrue(any(m["type"] == "reply_text" for m in sent))

    def test_realtime_closing_mid_session_falls_back_to_the_demo(self):
        class Conn:
            async def send(self, event):
                pass

            def __aiter__(self):
                return self

            async def __anext__(self):
                raise StopAsyncIteration  # OpenAI closed the session

        @contextlib.asynccontextmanager
        async def connect():
            yield Conn()

        gate = asyncio.Event()
        sent = []

        async def receive():  # the app is quiet until the fallback is announced
            if not any(m.get("error") == "realtime_unavailable" for m in sent):
                await gate.wait()
            raise AppGone()

        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
            with self.assertRaises(AppGone):
                asyncio.run(live.run(receive, send_to(sent), "s1", "x", use_mocks=False, connect=connect))
        errors = [m for m in sent if m["type"] == "error"]
        self.assertEqual(errors[-1]["error"], "realtime_unavailable")
        self.assertTrue(sent[-1]["mocks"])

    def test_no_fallback_when_the_app_left(self):
        class Conn:
            async def send(self, event):
                pass

            def __aiter__(self):
                return self

            async def __anext__(self):
                await asyncio.sleep(3600)

        @contextlib.asynccontextmanager
        async def connect():
            yield Conn()

        sent, receive = self._app([])
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}):
            with self.assertRaises(AppGone):
                asyncio.run(live.run(receive, send_to(sent), "s1", "x", use_mocks=False, connect=connect))
        self.assertFalse(any(m["type"] == "error" for m in sent))
        self.assertFalse(any(m.get("mocks") for m in sent))

    @staticmethod
    def _app(kinds):
        """The app: some audio, then the given messages, then it disconnects."""
        sent = []
        queue = [{"type": "audio", "data": pcm(1.0, 3000)}] + [{"type": k} for k in kinds] if kinds else []

        async def receive():
            if queue:
                return queue.pop(0)
            raise AppGone()

        return sent, receive


class AppGone(Exception):
    """Stands in for WebSocketDisconnect."""


def send_to(sent):
    async def send(msg):
        sent.append(msg)
    return send


class FrameStreamTest(unittest.TestCase):
    """While the student talks, frames go to the Realtime session about once a second, bounded."""

    def setUp(self):
        self.sent = []
        self.to_app = []
        self.now = 0.0

        class Conn:
            async def send(inner, event):
                self.sent.append(event)

        async def send(msg):
            self.to_app.append(msg)

        self.session = live.RealtimeLive(send, "s1", "f-1", Conn())
        self.session.clock = lambda: self.now

    def frame(self, n):
        return {"type": "frame", "data": base64.b64encode(b"\xff\xd8page-%d" % n).decode()}

    def images(self):
        return [e for e in self.sent if e["type"] == "conversation.item.create"]

    def test_frames_stream_while_the_student_talks(self):
        async def scenario():
            await self.session.on_message(self.frame(0))  # camera on, student silent: nothing sent yet
            self.assertEqual(self.images(), [])
            await self.session.on_event({"type": "input_audio_buffer.speech_started"})
            self.assertEqual(len(self.images()), 1)  # the frame as they start talking
            for i in range(1, 11):  # 10 frames over 2.5 s of talking, one every 0.25 s
                self.now += 0.25
                await self.session.on_message(self.frame(i))
            self.assertEqual(len(self.images()), 1 + 2)  # about one per second, not ten
            self.now += 0.1
            await self.session.on_event({"type": "input_audio_buffer.committed"})
            self.assertEqual(self.sent[-1], {"type": "response.create"})
            last = self.images()[-1]["item"]["content"][0]["image_url"]
            self.assertTrue(last.endswith(base64.b64encode(b"\xff\xd8page-10").decode()))
            # Silent again (the tutor answers): frames are not forwarded.
            count = len(self.images())
            self.now += 2
            await self.session.on_message(self.frame(11))
            self.assertEqual(len(self.images()), count)

        asyncio.run(scenario())

    def test_only_the_last_frames_stay_in_the_conversation(self):
        async def scenario():
            await self.session.on_event({"type": "input_audio_buffer.speech_started"})
            for i in range(8):  # 8 seconds of talking with a changing page
                await self.session.on_message(self.frame(i))
                self.now += 1.0
            created = [e["item"]["id"] for e in self.images()]
            deleted = [e["item_id"] for e in self.sent if e["type"] == "conversation.item.delete"]
            self.assertEqual(len(created), 8)
            self.assertEqual(deleted, created[:8 - live.RealtimeLive.MAX_FRAMES])
            self.assertEqual(list(self.session.frame_items), created[-live.RealtimeLive.MAX_FRAMES:])

        asyncio.run(scenario())

    def test_an_unchanged_page_is_not_sent_again(self):
        async def scenario():
            await self.session.on_message(self.frame(1))
            await self.session.on_event({"type": "input_audio_buffer.speech_started"})
            for _ in range(5):
                self.now += 1.0
                await self.session.on_message(self.frame(1))
            await self.session.on_event({"type": "input_audio_buffer.committed"})
            self.assertEqual(len(self.images()), 1)

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
