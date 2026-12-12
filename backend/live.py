"""Live mode: the student films and talks at the same time and hears the answer, like Gemini Live.

One WebSocket per session (`/live` in backend/main.py, messages in contracts/live.json).
The phone streams microphone audio (PCM 16-bit, 24 kHz, mono, base64) and about one camera
frame per second (JPEG, base64). There is no button per question: when the student stops
talking, the tutor answers out loud. If the student talks over the answer, the server sends
`speech_started` and the app stops playing.

Real mode (USE_MOCKS=0) bridges to the OpenAI Realtime API: speech in, speech out, server voice
detection. The Harness tools (check_work, give_hint, new_exercise) are declared as Realtime
functions, so memory, mastery, the hint guard and the dashboard work as with /ask. When the
student stops talking, the server adds the latest frame to their turn and then asks for the
answer, so the model sees the page as it was at the end of the question (one image per
question, not one per second).

Demo mode (USE_MOCKS=1, no key) answers from fixtures/demo, with a small loudness detector in
place of the Realtime API's voice detection. It sends `reply_text` with no audio, and the app
reads it aloud with the phone's own voice, as it does for /ask in demo mode.
"""

import asyncio
import base64
import binascii
import json
import os
import struct
import time
from collections import deque

from backend.harness.flow import live_turn
from backend.tools import mocks

SAMPLE_RATE = 24000
BYTES_PER_SECOND = SAMPLE_RATE * 2  # PCM 16-bit mono

REALTIME_MODEL_DEFAULT = "gpt-realtime-2.1-mini"
REALTIME_VOICE_DEFAULT = "marin"

LIVE_RULES = (
    "You are StudyLens, a patient math tutor for high school and first-year students, working on "
    "derivatives. You see the student's page through their camera and hear them speak. "
    "Never give the final answer or the corrected step: point at where to look and which rule applies. "
    "Before you judge the work, call a tool: check_work when they ask if their work or a step is right, "
    "give_hint when they are stuck, new_exercise when they want practice. Then say the tool's reply_text "
    "in your own short words, one or two sentences, in the language the student speaks. "
    "If you can't see a page, ask them to point the camera at their work."
)

TOOLS = [
    {"type": "function", "name": "check_work",
     "description": "Check the student's work on the page they are showing, find the first wrong step, "
                    "and record the result in their memory. Use when they ask if their work or a step is right.",
     "parameters": {"type": "object", "properties": {
         "question": {"type": "string", "description": "The student's question, in their words."}},
         "required": ["question"]}},
    {"type": "function", "name": "give_hint",
     "description": "Get a hint for the work on the page. The hint never gives the answer. "
                    "Use when the student is stuck or asks for help.",
     "parameters": {"type": "object", "properties": {
         "question": {"type": "string", "description": "The student's question, in their words."}},
         "required": ["question"]}},
    {"type": "function", "name": "new_exercise",
     "description": "Give the student a new practice exercise on their weakest concept.",
     "parameters": {"type": "object", "properties": {}}},
]
TOOL_MODES = {"check_work": "check", "give_hint": "hint", "new_exercise": "exercise"}


def realtime_settings() -> dict:
    """Model and voice from .env, with defaults when unset or blank (same rule as the tools)."""
    return {
        "model": (os.getenv("OPENAI_REALTIME_MODEL") or "").strip() or REALTIME_MODEL_DEFAULT,
        "voice": (os.getenv("OPENAI_REALTIME_VOICE") or "").strip() or REALTIME_VOICE_DEFAULT,
        "transcribe": (os.getenv("OPENAI_STT_MODEL") or "").strip() or "gpt-4o-mini-transcribe",
    }


def session_config(voice: str, transcribe_model: str) -> dict:
    """The Realtime session: audio in and out at 24 kHz, server voice detection that does not
    answer by itself (we add the frame first), talking over the tutor interrupts it."""
    return {
        "type": "realtime",
        "output_modalities": ["audio"],
        "instructions": LIVE_RULES,
        "audio": {
            "input": {
                "format": {"type": "audio/pcm", "rate": SAMPLE_RATE},
                "transcription": {"model": transcribe_model},
                "turn_detection": {"type": "server_vad", "create_response": False,
                                   "interrupt_response": True, "silence_duration_ms": 600},
            },
            "output": {"format": {"type": "audio/pcm", "rate": SAMPLE_RATE}, "voice": voice},
        },
        "tools": TOOLS,
        "tool_choice": "auto",
    }


def decode_b64(value) -> bytes:
    """Base64 from the app, or b"" when it's missing or broken (a bad chunk never ends the session)."""
    if not isinstance(value, str) or not value:
        return b""
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        return b""


def _rms(pcm: bytes) -> float:
    """Loudness of a PCM 16-bit little-endian chunk."""
    count = len(pcm) // 2
    if count == 0:
        return 0.0
    samples = struct.unpack(f"<{count}h", pcm[: count * 2])
    return (sum(s * s for s in samples) / count) ** 0.5


class LiveSession:
    """State shared by both modes. `send` is an async function that sends one JSON message."""

    def __init__(self, send, student_id: str, session_id: str):
        self.send = send
        self.student_id = student_id
        self.session_id = session_id
        self.frame = b""  # latest camera frame
        self.transcript = ""  # the student's last words

    def on_frame(self, msg: dict) -> None:
        frame = decode_b64(msg.get("data"))
        if frame:
            self.frame = frame

    async def run_tool(self, name: str, arguments: dict, use_mocks: bool) -> dict:
        """Run one Harness turn in a worker thread (the tools block) and tell the app what was found."""
        mode = TOOL_MODES.get(name, "hint")
        question = str(arguments.get("question") or self.transcript or "")
        result = await asyncio.to_thread(live_turn, mode, self.frame, question,
                                         self.student_id, self.session_id, use_mocks)
        await self.send({"type": "detected", "tool": name, "detected": result["detected"],
                         "memory_updated": result["memory_updated"]})
        return result


class MockLive(LiveSession):
    """Demo mode: a loudness detector stands in for voice detection; answers come from fixtures."""

    THRESHOLD = 500.0  # RMS above this counts as speech
    MIN_SPEECH_S = 0.3
    END_SILENCE_S = 0.7

    def __init__(self, send, student_id, session_id):
        super().__init__(send, student_id, session_id)
        self.speaking = False
        self.speech_s = 0.0
        self.silence_s = 0.0
        self.turns = 0

    async def start(self) -> None:
        await self.send({"type": "ready", "mocks": True, "sample_rate": SAMPLE_RATE})

    async def on_message(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "frame":
            self.on_frame(msg)
        elif kind == "audio":
            await self._on_audio(decode_b64(msg.get("data")))
        elif kind == "commit":
            self._reset()
            await self._answer()

    async def _on_audio(self, pcm: bytes) -> None:
        if not pcm:
            return
        seconds = len(pcm) / BYTES_PER_SECOND
        if _rms(pcm) >= self.THRESHOLD:
            if not self.speaking:
                self.speaking = True
                await self.send({"type": "speech_started"})
            self.speech_s += seconds
            self.silence_s = 0.0
        elif self.speaking:
            self.silence_s += seconds
            if self.silence_s >= self.END_SILENCE_S:
                long_enough = self.speech_s >= self.MIN_SPEECH_S
                self._reset()
                await self.send({"type": "speech_stopped"})
                if long_enough:
                    await self._answer()

    def _reset(self) -> None:
        self.speaking = False
        self.speech_s = 0.0
        self.silence_s = 0.0

    async def _answer(self) -> None:
        self.transcript = mocks.transcribe(b"")
        await self.send({"type": "transcript", "text": self.transcript})
        # First question gets a hint, later ones a check: the demo story of /ask.
        tool = "give_hint" if self.turns == 0 else "check_work"
        self.turns += 1
        result = await self.run_tool(tool, {"question": self.transcript}, use_mocks=True)
        await self.send({"type": "reply_text", "text": result["reply_text"]})
        await self.send({"type": "reply_done"})


class RealtimeLive(LiveSession):
    """Real mode: bridges the app's WebSocket to one OpenAI Realtime session."""

    FRAME_INTERVAL_S = 1.0  # at most one frame per second while the student talks
    MAX_FRAMES = 3  # frames kept in the conversation; older ones are deleted

    def __init__(self, send, student_id, session_id, conn):
        super().__init__(send, student_id, session_id)
        self.conn = conn  # an open Realtime connection (or a fake in tests)
        self.frame_sent = b""  # last frame added to the conversation
        self.frame_sent_at = None  # clock time it was added
        self.frame_items = deque()  # ids of the frames still in the conversation, oldest first
        self.frame_count = 0
        self.speaking = False  # between speech_started and the end of the turn
        self.clock = time.monotonic  # tests swap in a fake clock
        self.follow_up = False  # a tool ran during this response: ask for the spoken answer after it

    async def start(self) -> None:
        settings = realtime_settings()
        await self.conn.send({"type": "session.update",
                              "session": session_config(settings["voice"], settings["transcribe"])})
        await self.send({"type": "ready", "mocks": False, "sample_rate": SAMPLE_RATE})

    async def on_message(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "frame":
            self.on_frame(msg)
            if self.speaking:
                await self._send_frame(throttle=True)
        elif kind == "audio":
            pcm = decode_b64(msg.get("data"))
            if pcm:
                await self.conn.send({"type": "input_audio_buffer.append",
                                      "audio": base64.b64encode(pcm).decode("ascii")})
        elif kind == "commit":
            await self.conn.send({"type": "input_audio_buffer.commit"})

    async def on_event(self, event) -> None:
        """One server event from the Realtime API (an SDK model or a dict)."""
        get = (lambda k, d=None: event.get(k, d)) if isinstance(event, dict) else \
              (lambda k, d=None: getattr(event, k, d))
        kind = get("type")
        if kind == "input_audio_buffer.speech_started":
            await self.send({"type": "speech_started"})  # the app stops playing at once
            self.speaking = True
            await self._send_frame(throttle=False)  # what the camera shows as they start
        elif kind == "input_audio_buffer.speech_stopped":
            self.speaking = False
            await self.send({"type": "speech_stopped"})
        elif kind == "input_audio_buffer.committed":
            self.speaking = False
            await self._send_frame(throttle=False)  # the page as it is at the end of the question
            await self.conn.send({"type": "response.create"})
        elif kind == "conversation.item.input_audio_transcription.completed":
            self.transcript = get("transcript") or ""
            await self.send({"type": "transcript", "text": self.transcript})
        elif kind == "response.output_audio.delta":
            await self.send({"type": "audio", "data": get("delta")})
        elif kind == "response.output_audio_transcript.done":
            await self.send({"type": "reply_text", "text": get("transcript") or ""})
        elif kind == "response.function_call_arguments.done":
            await self._on_function_call(get("name"), get("call_id"), get("arguments"))
        elif kind == "response.done":
            if self.follow_up:
                self.follow_up = False
                await self.conn.send({"type": "response.create"})
            else:
                await self.send({"type": "reply_done"})
        elif kind == "error":
            err = get("error")
            message = (err.get("message") if isinstance(err, dict) else getattr(err, "message", None)) or "error"
            await self.send({"type": "error", "error": "realtime_error", "message": message})

    async def _send_frame(self, throttle: bool) -> None:
        """Add the latest camera frame to the conversation, unless it's the one already there.
        With `throttle`, at most one per FRAME_INTERVAL_S. Keeps only MAX_FRAMES frames."""
        if not self.frame or self.frame == self.frame_sent:
            return  # no camera yet, or the page hasn't changed
        now = self.clock()
        if throttle and self.frame_sent_at is not None and now - self.frame_sent_at < self.FRAME_INTERVAL_S:
            return
        self.frame_sent = self.frame
        self.frame_sent_at = now
        self.frame_count += 1
        item_id = f"studylens_frame_{self.frame_count}"
        url = "data:image/jpeg;base64," + base64.b64encode(self.frame).decode("ascii")
        await self.conn.send({"type": "conversation.item.create", "item": {
            "id": item_id, "type": "message", "role": "user",
            "content": [{"type": "input_image", "image_url": url, "detail": "auto"}]}})
        self.frame_items.append(item_id)
        while len(self.frame_items) > self.MAX_FRAMES:
            await self.conn.send({"type": "conversation.item.delete", "item_id": self.frame_items.popleft()})

    async def _on_function_call(self, name, call_id, arguments) -> None:
        try:
            args = json.loads(arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        result = await self.run_tool(name or "", args if isinstance(args, dict) else {}, use_mocks=False)
        # Only what the model needs to speak: never an expected answer (live_turn never returns one).
        output = {"reply_text": result["reply_text"], "detected": result["detected"],
                  "memory_updated": result["memory_updated"]}
        await self.conn.send({"type": "conversation.item.create", "item": {
            "type": "function_call_output", "call_id": call_id, "output": json.dumps(output)}})
        self.follow_up = True


async def run(receive, send, student_id: str, session_id: str, use_mocks: bool, connect=None) -> None:
    """Run one live session until the app disconnects.

    `receive()` returns the app's next message as a dict (raises when it disconnects), `send(dict)`
    sends one. `connect()` opens the Realtime connection as an async context manager; tests pass a fake.
    """
    lock = asyncio.Lock()

    async def safe_send(msg: dict) -> None:
        async with lock:  # two tasks send in real mode
            await send(msg)

    if use_mocks:
        session = MockLive(safe_send, student_id, session_id)
        await session.start()
        while True:
            await session.on_message(await receive())

    if not os.getenv("OPENAI_API_KEY"):
        await safe_send({"type": "error", "error": "no_api_key",
                         "message": "Real mode needs OPENAI_API_KEY in .env, or set USE_MOCKS=1."})
        return
    if connect is None:
        connect = _openai_connect
    try:
        await _bridge(receive, safe_send, student_id, session_id, connect)
    except Exception:
        try:  # tell the app why it stopped (bad key, no network); fails quietly if the app left
            await safe_send({"type": "error", "error": "realtime_unavailable",
                             "message": "The live tutor stopped. Try again, or use the buttons."})
        except Exception:
            pass
        raise


async def _bridge(receive, safe_send, student_id, session_id, connect) -> None:
    async with connect() as conn:
        session = RealtimeLive(safe_send, student_id, session_id, conn)
        await session.start()

        async def from_app():
            while True:
                await session.on_message(await receive())

        async def from_openai():
            async for event in conn:
                await session.on_event(event)

        tasks = [asyncio.create_task(from_app()), asyncio.create_task(from_openai())]
        try:
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()  # re-raise a disconnect or an API failure
        finally:
            for task in tasks:
                task.cancel()


def _openai_connect():
    from openai import AsyncOpenAI  # lazy: demo mode needs no SDK

    return AsyncOpenAI().realtime.connect(model=realtime_settings()["model"])
