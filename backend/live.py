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

The tutor also speaks first (Mouad, Dec 12 10:48): when nobody has spoken for a few seconds,
the server checks the latest frame on its own, at most every 15 s and never while the student
talks or the tutor answers. If the Harness finds a mistake not raised yet in this session, the
tutor says it. A page that looks right changes nothing (no mastery points for silent checks).
The tutor speaks English by default (or the language set on /settings), follows the error grid and the 3-hint rule from the
Harness (backend/harness/flow.py), and the teacher's course the student uploaded, if any.

Demo mode (USE_MOCKS=1, no key) plays the equation scenario in fixtures/demo/scenario.json
(backend/tools/mocks_scenario.py), with a small loudness detector in place of the Realtime
API's voice detection. It sends `reply_text` with no audio, and the app reads it aloud with the
relay app's own voice, as it does for /ask in demo mode.

A clear photo when the camera can't read the sheet (Mouad, Dec 12 13:03): live frames are often
too poor to read. When the Harness can't read the page (or, in real mode, the model can't read
the frames), the tutor says so out loud and the server sends `photo_request`. The app then sends
one full-resolution `photo`. For the next PHOTO_KEEP_S seconds the tools read that photo instead
of the live frames, the tutor answers the question that was waiting, and live mode carries on.
"""

import asyncio
import base64
import binascii
import json
import logging
import os
import struct
import time
from collections import deque

from backend.harness import memory, wording
from backend.harness import flow
from backend.harness.flow import ASK_PHOTO, live_turn
from backend.harness.guard import speech_leaks
from backend.tools import mocks_scenario

log = logging.getLogger("studylens.live")

SAMPLE_RATE = 24000
BYTES_PER_SECOND = SAMPLE_RATE * 2  # PCM 16-bit mono

REALTIME_MODEL_DEFAULT = "gpt-realtime-2.1-mini"
REALTIME_VOICE_DEFAULT = "marin"

LIVE_RULES = (
    "You are StudyLens, a patient math tutor for students of any level, from middle school to "
    "university. You see the student's page through their camera and hear them speak. "
    "Always answer in the language the student speaks (French, Moroccan Darija, Arabic, English...), "
    "in one or two short sentences. "
    "Before you judge the work, call a tool: check_work when they ask if their work or a step is right, "
    "give_hint when they are stuck, new_exercise when they want practice. Then say the tool's reply_text "
    "in your own words. "
    "Hints: never give the final answer or the corrected step, unless a tool result has "
    "give_solution true. That means the student has had three hints on this exercise: then walk them "
    "through the full solution, one step at a time. "
    "If the student asks for the answer or the solution, call give_hint with their words: the Harness "
    "decides whether the solution may come yet. "
    "If a tool result has blocked, the Harness kept the answer back on purpose: don't give it, even if "
    "the student insists; say the reply_text, which already says why, and give the hint. "
    "Error grid, from the tool's error_type: inattention means one short sentence that keeps the rhythm; "
    "method means pause and re-explain the principle simply; habit means say out loud that it is the "
    "same trap as before, as the reply says. "
    "When a system message says you noticed a mistake on the page yourself, say it right away, briefly, "
    "without waiting for a question. "
    "If you can't see a page, ask them to point the camera at their work. "
    "If a tool result has need_photo true, or the camera frames are too blurry for you to read the "
    "sheet, never guess what is written: say so and ask for one clear photo of the page (call "
    "ask_for_photo). When a system message says the photo arrived, carry on from it. "
    "If a tool result has taking_photo true, the camera is taking one sharp photo of the page by "
    "itself: only tell the student, in a few words, to hold still a moment, and call no other tool "
    "until a system message says the photo arrived."
)
COURSE_RULES = ("The student uploaded their teacher's course, below. Follow its method, vocabulary "
                "and notation when you explain.\n---\n{course}\n---")
METHOD_RULES = ("The Harness pulled the teacher's method out of that course:\n{lines}\nWhen a hint uses one of "
                "these steps, say so in the student's language, like 'comme dans ton cours : ...'. When a "
                "tool result has course_method, its reply_text already cites it: keep that citation.")
COURSE_MAX_CHARS = 6000
MEMORY_RULES = ("Memory from an earlier session (this student's real record): {when}, they made this "
                "mistake: {mistake} ({concept}). Mention it once, briefly, early in the session, when "
                "their work touches it, in the spirit of 'careful, same trap as {when}'. Never repeat it.")
PHOTO_ASK_NOTE = ("You can't read the student's page from the live camera. Ask them now, briefly, {lang}, "
                  "to send one clear photo of their page.")
PHOTO_NOTE = ("The student sent the clear photo of their page you asked for (the latest image). Carry "
              "on from where you were: answer their last question from this photo, calling a tool as usual.")
PHOTO_UNASKED_NOTE = ("The student sent a clear photo of their page (the latest image). Check it with "
                      "check_work and tell them briefly what you see.")
PHOTO_CAPTION = "Camera too blurry: the tutor asks for one sharp photo"
# Before a check the student asked for, the app takes one sharp photo by itself (Adam's stage
# script, Dec 13 07:07: "W daba, hadi s7i7a?" and the glasses take the photo after ~2 s). That
# photo is read for one check only, so a line written just after is read from the live frames.
CHECK_PHOTO = "I'm taking a clear photo of your page to check it. Hold still for two seconds."
CHECK_PHOTO_CAPTION = "Checking: the tutor takes one sharp photo of the page"
CHECK_PHOTO_KEEP_S = 15.0
PHOTO_KEEP_S = 45.0  # how long the tools read the photo instead of the live frames
MAX_PHOTO_BYTES = 8 * 1024 * 1024
SPOKEN_BLOCK = ("spoken_answer", "blocked: the tutor was about to say the answer, a hint instead",
                "bloqué : le tuteur allait dire la réponse, un indice à la place")
CUT_NOTE = ("The Harness stopped your last reply: it gave the answer before the student had their hints. "
            "Don't give the answer. Say this instead, briefly, {lang}, in your own words: {reply}")
PROACTIVE_NOTE = ("You noticed this on the student's page yourself (error_type: {error_type}), without "
                  "being asked. Say it now, briefly, {lang}, in your own words, without giving the "
                  "answer: {reply}")


def _on(name: str) -> bool:
    """An on/off setting from .env, on unless set to 0, false, no or off."""
    return (os.getenv(name) or "1").strip().lower() not in ("0", "false", "no", "off")


def follow_student() -> bool:
    """TUTOR_FOLLOW_STUDENT (on by default): the set language is only the default, and the tutor
    answers in the language the student speaks, Moroccan Darija included (Adam's stage script,
    Dec 13 07:07). Set it to 0 to always speak the set language."""
    return _on("TUTOR_FOLLOW_STUDENT")


def check_photo_on() -> bool:
    """LIVE_CHECK_PHOTO (on by default): a sharp photo before each check the student asks for."""
    return _on("LIVE_CHECK_PHOTO")


def speak_in(settings: dict = None) -> str:
    """'in French' (the default, or the language a parent set), or 'in the student's language'
    when the setting was cleared. With TUTOR_FOLLOW_STUDENT on, the student's language comes first."""
    language = ((settings or {}).get("language") or "").strip()
    if not language:
        return "in the student's language"
    if follow_student():
        return f"in the language the student speaks ({language} until they have spoken)"
    return f"in {language}"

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
    {"type": "function", "name": "ask_for_photo",
     "description": "The camera frames are too blurry to read the student's sheet: ask the app for one "
                    "clear, high-quality photo of the page. Then ask the student out loud to take it.",
     "parameters": {"type": "object", "properties": {}}},
]
TOOL_MODES = {"check_work": "check", "give_hint": "hint", "new_exercise": "exercise"}


ERROR_LABELS = {"inattention": "Inattention slip", "method": "Method error",
                "habit": "Same trap as before (habit)"}
# The same captions in French, the tutor's default language (the /live/test page is in French).
ERROR_LABELS_FR = {"inattention": "Étourderie", "method": "Erreur de méthode",
                   "habit": "Même piège qu'avant (habitude)"}
BLOCKED_LEAD = {"en": "Blocked by the Harness: ", "fr": "Bloqué par le Harness : "}


def _caption_lang(settings: dict) -> str:
    return wording.lang_of(settings)


def caption(tool: str, result: dict, proactive: bool = False, settings: dict = None) -> str:
    """One short line that shows the tutor's rules on screen (contracts/live_captions.json), for the
    demo video: "Hint 1 of 3, no answer given", "Method error: distributing", "Steps in after a
    silence: ...", "Blocked by the Harness: ...". In French when the tutor speaks French (the
    default), in English otherwise. "" when there is nothing to show."""
    settings = settings or memory.DEFAULT_SETTINGS
    fr = _caption_lang(settings) == "fr"
    limit = settings.get("max_hints", memory.MAX_HINTS)
    detected = result.get("detected") or {}
    concept = (detected.get("concept") or "").strip()
    labels = ERROR_LABELS_FR if fr else ERROR_LABELS
    if tool == "new_exercise":
        text = "Nouvel exercice sur le point le plus faible" if fr else "New exercise on the weakest topic"
    elif result.get("give_solution"):
        plural = "s" if limit >= 2 else ""
        text = f"Solution après {limit} indice{plural}" if fr else f"Solution after {limit} hint{plural}"
    elif "hints_given" in result:
        n = result["hints_given"]
        if settings.get("allow_solution", True):
            text = f"Indice {n} sur {limit}, sans la réponse" if fr else f"Hint {n} of {limit}, no answer given"
        else:
            text = (f"Indice {n}, sans la réponse (solution désactivée par le parent)" if fr
                    else f"Hint {n}, no answer given (solution off by parent setting)")
    elif result.get("error_type") in labels:
        text = labels[result["error_type"]] + (f" : {concept}" if fr and concept else f": {concept}" if concept else "")
        if result.get("memory_updated"):
            text += ", gardé en mémoire" if fr else ", remembered for next time"
    elif detected.get("mistake"):
        text = ("Erreur trouvée" if fr else "Mistake found") + (
            (f" : {concept}" if fr else f": {concept}") if concept else "")
    elif tool == "check_work":
        text = "Pas d'erreur sur cette étape" if fr else "No mistake on this step"
    else:
        text = ""
    if result.get("course_method"):
        text += (" · " if text else "") + ("Méthode du cours utilisée" if fr else "Teacher's method used")
    blocked = result.get("blocked")
    if blocked:
        # The guard comes first: it is what the jury should see on that turn.
        text = BLOCKED_LEAD["fr" if fr else "en"] + _reason(blocked, fr) + (" · " + text if text else "")
    if proactive and text:
        text = ("Intervient après un silence. " if fr else "Steps in after a silence. ") + text
    return text


def _reason(blocked: dict, fr: bool) -> str:
    reason = blocked.get("reason")
    if reason == "solution_too_early":
        return "réponse demandée trop tôt" if fr else "answer asked for too early"
    if reason == "spoken_answer":
        return "le tuteur allait dire la réponse" if fr else "the tutor was about to say the answer"
    if reason == "solution_off":
        return "solution désactivée par le parent" if fr else "solution off by parent setting"
    return "l'indice donnait la réponse" if fr else "the hint gave the answer away"


def detected_message(tool: str, result: dict, proactive: bool = False, settings: dict = None) -> dict:
    """The `detected` message for the app, with the extra fields of contracts/live_captions.json
    and contracts/live_harness_visible.json (all optional, so an app that ignores them still works)."""
    settings = settings or memory.DEFAULT_SETTINGS
    msg = {"type": "detected", "tool": tool, "detected": result["detected"],
           "memory_updated": result["memory_updated"], "proactive": bool(proactive),
           "max_hints": settings.get("max_hints", memory.MAX_HINTS),
           "caption": caption(tool, result, proactive, settings)}
    for key in ("error_type", "hints_given", "give_solution", "blocked", "course_method"):
        if key in result:
            msg[key] = result[key]
    return msg


def realtime_settings() -> dict:
    """Model and voice from .env, with defaults when unset or blank (same rule as the tools)."""
    return {
        "model": (os.getenv("OPENAI_REALTIME_MODEL") or "").strip() or REALTIME_MODEL_DEFAULT,
        "voice": (os.getenv("OPENAI_REALTIME_VOICE") or "").strip() or REALTIME_VOICE_DEFAULT,
        "transcribe": (os.getenv("OPENAI_STT_MODEL") or "").strip() or "gpt-4o-mini-transcribe",
    }


FAMILY_RULES_HEAD = ("Rules set by the student's parent or teacher. Where they differ from the rules "
                     "above, follow these:")


def family_rules(settings: dict = None) -> str:
    """The parent or teacher settings (contracts/settings.json) as tutor rules, or "" when they
    are all the defaults."""
    s = settings or {}
    lines = []
    hints = s.get("max_hints", memory.MAX_HINTS)
    allow = s.get("allow_solution", True)
    if not allow:
        lines.append("- Never give the final answer or the full solution, even after many hints. "
                     "Keep giving hints, one step at a time. If they insist, say kindly that their "
                     "parent or teacher asked you to help them find it themselves.")
    elif hints != memory.MAX_HINTS:
        lines.append(f"- The full solution comes after {hints} hints on one exercise, not three: "
                     f"give_solution true in a tool result means they have had {hints}.")
    subjects = [x for x in (s.get("subjects") or []) if x]
    if subjects:
        lines.append("- Only help with these subjects: " + ", ".join(subjects) + ". If the student "
                     "asks about another subject, say kindly, in one sentence, that their parent or "
                     "teacher set you up for " + ", ".join(subjects) + " only.")
    language = (s.get("language") or "").strip()
    if language:
        if follow_student():
            lines.append(f"- Speak {language} by default. When the student speaks another language, "
                         "answer in that language, the way they speak it. In Moroccan Darija, answer in "
                         "short, natural Darija and keep the maths words in French, like 'bda b les "
                         "parenthèses'.")
        else:
            lines.append(f"- Always speak {language}, whatever language the student speaks.")
    return FAMILY_RULES_HEAD + "\n" + "\n".join(lines) if lines else ""


def instructions(course: str = None, settings: dict = None, reminder: dict = None, method: list = None) -> str:
    """The tutor's rules, plus the parent or teacher settings when they differ from the defaults,
    plus the teacher's course when the student uploaded one, plus the past mistake to recall."""
    parts = [LIVE_RULES]
    if reminder:
        parts.append(MEMORY_RULES.format(**reminder))
    family = family_rules(settings)
    if family:
        parts.append(family)
    course = (course or "").strip()
    if course:
        parts.append(COURSE_RULES.format(course=course[:COURSE_MAX_CHARS]))
        if method:
            parts.append(METHOD_RULES.format(lines="\n".join("- " + step for step in method)))
    return "\n\n".join(parts)


def session_config(voice: str, transcribe_model: str, course: str = None, settings: dict = None,
                   reminder: dict = None, method: list = None) -> dict:
    """The Realtime session: audio in and out at 24 kHz, server voice detection that does not
    answer by itself (we add the frame first), talking over the tutor interrupts it."""
    return {
        "type": "realtime",
        "output_modalities": ["audio"],
        "instructions": instructions(course, settings, reminder, method),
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
        self.clock = time.monotonic  # tests swap in a fake clock
        self.photo = b""  # the last clear photo the student sent
        self.photo_at = None
        self.photo_requested = False  # a photo_request is out and no photo came back yet
        self.pending = None  # (tool, arguments) of the turn that waits for the photo
        self.photo_keep_s = PHOTO_KEEP_S  # how long the last photo is read in place of the frames
        self.next_photo_keep_s = None  # set by a check's photo request: that photo is kept less

    def load_recall(self):
        """The past mistake to recall at the start of this session, or None (flow.session_recall)."""
        try:
            return flow.session_recall(self.student_id, self.session_id)
        except Exception:
            log.warning("live: memory recall failed", exc_info=True)
            return None

    async def show_recall(self, reminder) -> None:
        """Show the recall on screen: a `detected` message with tool "memory_recall"."""
        if not reminder:
            return
        settings = memory.get_settings(self.student_id)
        await self.send({"type": "detected", "tool": "memory_recall",
                         "detected": {"concept": reminder["concept"], "mistake": reminder["mistake"], "step": None},
                         "memory_updated": False, "proactive": False,
                         "max_hints": settings.get("max_hints", memory.MAX_HINTS),
                         "caption": reminder["caption"],
                         "reminder": {k: reminder[k] for k in ("concept", "mistake", "when", "count")}})

    def page(self) -> bytes:
        """What the tools read: the clear photo for PHOTO_KEEP_S after it arrives, else the live frame."""
        if self.photo_fresh():
            return self.photo
        return self.frame

    def photo_fresh(self) -> bool:
        return bool(self.photo) and self.photo_at is not None and \
            self.clock() - self.photo_at < self.photo_keep_s

    async def on_photo(self, msg: dict) -> bool:
        """The app's full-resolution photo. False (and an error to the app) when it's unusable."""
        photo = decode_b64(msg.get("data"))
        if not photo or len(photo) > MAX_PHOTO_BYTES:
            await self.send({"type": "error", "error": "bad_photo",
                             "message": "That photo didn't arrive. Try again (a JPEG under 8 MB)."})
            return False
        self.photo = photo
        self.photo_at = self.clock()
        self.photo_keep_s = self.next_photo_keep_s or PHOTO_KEEP_S
        self.next_photo_keep_s = None
        self.photo_requested = False
        return True

    async def request_check_photo(self, name: str, arguments: dict) -> bool:
        """Before a check the student asked for: ask the app for one sharp photo and keep the check
        waiting for it. False (check the live frame now) when it's off, there's no camera yet, a
        fresh photo is already there, or an earlier request got no photo (an app that can't send one)."""
        if not check_photo_on() or not self.frame or self.photo_fresh() or self.photo_requested:
            return False
        self.pending = (name, dict(arguments or {}))
        self.photo_requested = True
        self.next_photo_keep_s = CHECK_PHOTO_KEEP_S
        await self.send({"type": "photo_request", "reason": "confirm_check", "text": CHECK_PHOTO,
                         "caption": CHECK_PHOTO_CAPTION})
        return True

    async def request_photo(self, proactive: bool) -> bool:
        """Ask the app for a clear photo. A check on its own asks only once until a photo comes;
        an answer to the student asks every time. True when the tutor should say it."""
        if proactive and self.photo_requested:
            return False
        self.photo_requested = True
        self.next_photo_keep_s = None
        await self.send({"type": "photo_request", "reason": "unreadable_page", "text": ASK_PHOTO,
                         "caption": PHOTO_CAPTION})
        return True

    def on_frame(self, msg: dict) -> None:
        frame = decode_b64(msg.get("data"))
        if frame:
            self.frame = frame

    tools = None  # demo mode plays the scenario tools; real mode uses USE_MOCKS's choice

    async def run_tool(self, name: str, arguments: dict, use_mocks: bool, proactive: bool = False,
                       guard_note: tuple = None) -> dict:
        """Run one Harness turn in a worker thread (the tools block) and tell the app what was found.
        A check made on its own tells the app only when it found something to say."""
        mode = TOOL_MODES.get(name, "hint")
        question = str(arguments.get("question") or self.transcript or "")
        frame = self.page()
        kwargs = {"proactive": True} if proactive else {}
        if guard_note:
            kwargs["guard_note"] = guard_note
        if self.tools is not None:
            kwargs["tools"] = self.tools
        result = await asyncio.to_thread(live_turn, mode, frame, question,
                                         self.student_id, self.session_id, use_mocks, **kwargs)
        if result.get("need_photo"):
            self.pending = (name, dict(arguments or {}))
            result["speak"] = await self.request_photo(proactive)
            return result
        if not proactive or result.get("speak"):
            await self.send(detected_message(name, result, proactive,
                                             memory.get_settings(self.student_id)))
        return result


class MockLive(LiveSession):
    """Demo mode: a loudness detector stands in for voice detection; answers come from fixtures."""

    THRESHOLD = 500.0  # RMS above this counts as speech
    MIN_SPEECH_S = 0.3
    END_SILENCE_S = 0.7
    QUIET_S = 4.0  # silence before the tutor may speak first
    PROACTIVE_INTERVAL_S = 15.0  # at most one check on its own per 15 s
    tools = mocks_scenario

    def __init__(self, send, student_id, session_id):
        super().__init__(send, student_id, session_id)
        self.speaking = False
        self.speech_s = 0.0
        self.silence_s = 0.0
        self.turns = 0
        self.quiet_s = 0.0  # time with nobody talking (counted in audio, so tests need no clock)
        self.since_proactive_s = None  # audio time since the last check on its own

    async def start(self) -> None:
        await self.send({"type": "ready", "mocks": True, "sample_rate": SAMPLE_RATE})
        reminder = self.load_recall()
        self.recall_say = reminder["say"] if reminder else ""  # said once, with the first reply
        await self.show_recall(reminder)

    async def on_message(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "frame":
            self.on_frame(msg)
        elif kind == "photo":
            if await self.on_photo(msg):
                await self._after_photo()
        elif kind == "audio":
            await self._on_audio(decode_b64(msg.get("data")))
        elif kind == "commit":
            self._reset()
            await self._answer()

    async def _on_audio(self, pcm: bytes) -> None:
        if not pcm:
            return
        seconds = len(pcm) / BYTES_PER_SECOND
        if self.since_proactive_s is not None:
            self.since_proactive_s += seconds
        if _rms(pcm) >= self.THRESHOLD:
            if not self.speaking:
                self.speaking = True
                await self.send({"type": "speech_started"})
            self.speech_s += seconds
            self.silence_s = 0.0
            self.quiet_s = 0.0
        elif self.speaking:
            self.silence_s += seconds
            if self.silence_s >= self.END_SILENCE_S:
                long_enough = self.speech_s >= self.MIN_SPEECH_S
                self._reset()
                await self.send({"type": "speech_stopped"})
                if long_enough:
                    await self._answer()
        else:
            self.quiet_s += seconds
            await self._maybe_speak_first()

    async def _maybe_speak_first(self) -> None:
        """Nobody has talked for QUIET_S: look at the page on its own, at most every 15 s."""
        if not self.page() or self.quiet_s < self.QUIET_S:
            return
        if self.since_proactive_s is not None and self.since_proactive_s < self.PROACTIVE_INTERVAL_S:
            return
        self.since_proactive_s = 0.0
        result = await self.run_tool("check_work", {}, use_mocks=True, proactive=True)
        if result.get("speak"):
            self.quiet_s = 0.0
            await self.send({"type": "reply_text", "text": result["reply_text"]})
            await self.send({"type": "reply_done"})

    async def _after_photo(self) -> None:
        """Answer the turn that waited for the photo, or check an unasked photo on its own."""
        name, args = self.pending or ("check_work", {})
        proactive = self.pending is None
        self.pending = None
        result = await self.run_tool(name, args, use_mocks=True, proactive=proactive)
        if result.get("speak"):
            self.quiet_s = 0.0
            await self.send({"type": "reply_text", "text": result["reply_text"]})
            await self.send({"type": "reply_done"})

    def _reset(self) -> None:
        self.speaking = False
        self.speech_s = 0.0
        self.silence_s = 0.0

    async def _answer(self) -> None:
        self.transcript = self.tools.transcribe(b"")
        await self.send({"type": "transcript", "text": self.transcript})
        # First question gets a hint, later ones a check (the next step of the scenario).
        tool = "give_hint" if self.turns == 0 else "check_work"
        self.turns += 1
        result = await self.run_tool(tool, {"question": self.transcript}, use_mocks=True)
        self.quiet_s = 0.0
        text, self.recall_say = getattr(self, "recall_say", "") + result["reply_text"], ""
        await self.send({"type": "reply_text", "text": text})
        await self.send({"type": "reply_done"})


class RealtimeLive(LiveSession):
    """Real mode: bridges the app's WebSocket to one OpenAI Realtime session."""

    FRAME_INTERVAL_S = 1.0  # at most one frame per second while the student talks
    MAX_FRAMES = 3  # frames kept in the conversation; older ones are deleted
    # The student may never talk (Adam, Dec 12 18:18: the tutor says the mistake as soon as it
    # sees it): look at the page soon after a pause, and again every few seconds.
    QUIET_S = 2.5  # nobody talking for this long before the tutor may speak first
    PROACTIVE_INTERVAL_S = 8.0  # at most one check on its own per 8 s

    def __init__(self, send, student_id, session_id, conn):
        super().__init__(send, student_id, session_id)
        self.conn = conn  # an open Realtime connection (or a fake in tests)
        self.frame_sent = b""  # last frame added to the conversation
        self.frame_sent_at = None  # clock time it was added
        self.frame_items = deque()  # ids of the frames still in the conversation, oldest first
        self.frame_count = 0
        self.speaking = False  # between speech_started and the end of the turn
        self.photo_item = None  # the clear photo's item in the conversation
        self.after_photo = False  # a photo came during an answer: follow it up once that's done
        self.responding = False  # from response.create until the answer is done
        self.last_activity = self.clock()  # when someone last stopped talking
        self.last_proactive_at = None
        self.proactive_frame = b""  # the frame the last check on its own looked at
        self.proactive_task = None
        self.follow_up = False  # a tool ran during this response: ask for the spoken answer after it
        # Output guard (the Harness checks what the model says, not only the hints it writes):
        self.said = ""  # the model's words so far in the current response
        self.solution_ok = False  # a tool result this turn allowed the answer (solution, or a correct check)
        self.cut = False  # the current response was cut by the guard: drop the rest of it
        self.cut_items = set()  # ids of the cut replies, deleted from the conversation

    async def start(self) -> None:
        settings = realtime_settings()
        course = memory.latest_course(self.student_id)
        reminder = self.load_recall()
        await self.conn.send({"type": "session.update",
                              "session": session_config(settings["voice"], settings["transcribe"],
                                                        course["text"] if course else None,
                                                        memory.get_settings(self.student_id), reminder,
                                                        memory.latest_course_method(self.student_id))})
        await self.send({"type": "ready", "mocks": False, "sample_rate": SAMPLE_RATE})
        await self.show_recall(reminder)

    async def on_message(self, msg: dict) -> None:
        kind = msg.get("type")
        if kind == "frame":
            self.on_frame(msg)
            if self.speaking:
                await self._send_frame(throttle=True)
            else:
                self._maybe_speak_first()
        elif kind == "photo":
            if await self.on_photo(msg):
                await self._add_photo()
                if self.speaking:
                    pass  # their turn ends soon and the answer will see the photo
                elif self.responding:
                    self.after_photo = True
                else:
                    await self._photo_follow_up()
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
            self.last_activity = self.clock()
            await self.send({"type": "speech_stopped"})
        elif kind == "input_audio_buffer.committed":
            self.solution_ok = False  # a new question: the answer is allowed only if a tool says so again
            self.speaking = False
            self.last_activity = self.clock()
            await self._send_frame(throttle=False)  # the page as it is at the end of the question
            await self._respond()
        elif kind == "conversation.item.input_audio_transcription.completed":
            self.transcript = get("transcript") or ""
            await self.send({"type": "transcript", "text": self.transcript})
        elif kind == "response.output_audio.delta":
            if not self.cut:
                await self.send({"type": "audio", "data": get("delta")})
        elif kind == "response.output_audio_transcript.delta":
            if not self.cut:
                self.said += get("delta") or ""
                # the last word may be cut short ("x = 2" of "x = 2x"): judge the words already complete
                done = self.said if self.said[-1:].isspace() else (
                    self.said.rsplit(None, 1)[0] if " " in self.said.strip() else "")
                if self._leaks(done):
                    await self._cut(get("item_id"))
        elif kind == "response.output_audio_transcript.done":
            if not self.cut and self._leaks(get("transcript") or self.said):
                await self._cut(get("item_id"))
            if not self.cut:
                await self.send({"type": "reply_text", "text": get("transcript") or ""})
            self.said = ""
        elif kind == "response.function_call_arguments.done":
            await self._on_function_call(get("name"), get("call_id"), get("arguments"))
        elif kind == "response.done":
            self.said = ""
            if self.cut:
                self.cut = False
                await self._hint_after_cut()
                return
            if self.follow_up:
                self.follow_up = False
                await self._respond()
            else:
                self.responding = False
                self.last_activity = self.clock()
                await self.send({"type": "reply_done"})
                if self.after_photo:
                    self.after_photo = False
                    await self._photo_follow_up()
        elif kind == "error":
            err = get("error")
            message = (err.get("message") if isinstance(err, dict) else getattr(err, "message", None)) or "error"
            if any(i in message for i in self.cut_items) or "cancel" in message.lower():
                return  # cleaning up after the guard (a reply already gone): not the student's concern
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

    async def _add_photo(self) -> None:
        """Put the clear photo in the conversation at full detail, in place of the previous one."""
        self.frame_count += 1
        item_id = f"studylens_photo_{self.frame_count}"
        url = "data:image/jpeg;base64," + base64.b64encode(self.photo).decode("ascii")
        await self.conn.send({"type": "conversation.item.create", "item": {
            "id": item_id, "type": "message", "role": "user",
            "content": [{"type": "input_image", "image_url": url, "detail": "high"}]}})
        if self.photo_item:
            await self.conn.send({"type": "conversation.item.delete", "item_id": self.photo_item})
        self.photo_item = item_id

    async def _photo_follow_up(self) -> None:
        """The photo is in: the tutor answers what was waiting for it, or checks it."""
        note = PHOTO_NOTE if self.pending else PHOTO_UNASKED_NOTE
        self.pending = None
        await self.conn.send({"type": "conversation.item.create", "item": {
            "type": "message", "role": "system", "content": [{"type": "input_text", "text": note}]}})
        await self._respond()

    async def _respond(self) -> None:
        self.responding = True
        await self.conn.send({"type": "response.create"})

    def _leaks(self, text: str) -> bool:
        """The model's own words state the answer while the Harness hasn't allowed it."""
        if self.solution_ok or not text.strip():
            return False
        return speech_leaks(text, self.transcript, memory.last_expected_answer(self.student_id))

    async def _cut(self, item_id) -> None:
        """The output guard: stop the reply that gives the answer, on the model and in the app, and
        forget it, so it is neither heard nor remembered. A hint replaces it once the cancel is done."""
        self.cut = True
        self.follow_up = False
        await self.conn.send({"type": "response.cancel"})
        await self.send({"type": "speech_started"})  # the app stops playing what it already has
        if item_id:
            self.cut_items.add(item_id)
            await self.conn.send({"type": "conversation.item.delete", "item_id": item_id})
        log.info("live: output guard cut a reply that gave the answer")

    async def _hint_after_cut(self) -> None:
        """The Harness's answer to a cut reply: one hint (counted, traced, shown "Bloqué par le
        Harness"), which the model then says instead."""
        result = await self.run_tool("give_hint", {"question": self.transcript}, use_mocks=False,
                                     guard_note=SPOKEN_BLOCK)
        if result.get("give_solution"):
            self.solution_ok = True  # past the hint limit: the Harness itself gives the solution now
        lang = speak_in(memory.get_settings(self.student_id))
        await self.conn.send({"type": "conversation.item.create", "item": {
            "type": "message", "role": "system", "content": [{"type": "input_text",
                "text": CUT_NOTE.format(lang=lang, reply=result["reply_text"])}]}})
        await self._respond()

    def _maybe_speak_first(self) -> None:
        """Nobody is talking: start a check on its own of the latest frame, if it's time."""
        if self.speaking or self.responding or not self.frame or self.frame == self.proactive_frame:
            return
        if self.proactive_task is not None and not self.proactive_task.done():
            return
        now = self.clock()
        if now - self.last_activity < self.QUIET_S:
            return
        if self.last_proactive_at is not None and now - self.last_proactive_at < self.PROACTIVE_INTERVAL_S:
            return
        self.last_proactive_at = now
        self.proactive_frame = self.frame
        self.proactive_task = asyncio.ensure_future(self._speak_first())

    async def _speak_first(self) -> None:
        result = await self.run_tool("check_work", {}, use_mocks=False, proactive=True)
        if not result.get("speak") or self.speaking or self.responding:
            return  # nothing new, or someone started talking meanwhile
        lang = speak_in(memory.get_settings(self.student_id))
        if result.get("need_photo"):
            note = PHOTO_ASK_NOTE.format(lang=lang)
        else:
            await self._send_frame(throttle=False)  # so the tutor sees what it talks about
            note = PROACTIVE_NOTE.format(error_type=result.get("error_type") or "unknown",
                                         reply=result["reply_text"], lang=lang)
        await self.conn.send({"type": "conversation.item.create", "item": {
            "type": "message", "role": "system", "content": [{"type": "input_text", "text": note}]}})
        await self._respond()

    async def _on_function_call(self, name, call_id, arguments) -> None:
        try:
            args = json.loads(arguments or "{}")
        except json.JSONDecodeError:
            args = {}
        if name == "ask_for_photo":  # the model can't read the frames itself
            self.pending = (name, {})
            await self.request_photo(proactive=False)
            result = {"reply_text": ASK_PHOTO, "detected": {"concept": None, "mistake": None, "step": None},
                      "memory_updated": False, "need_photo": True}
        elif name == "check_work" and await self.request_check_photo(name, args if isinstance(args, dict) else {}):
            result = {"reply_text": CHECK_PHOTO, "detected": {"concept": None, "mistake": None, "step": None},
                      "memory_updated": False, "taking_photo": True}
        else:
            result = await self.run_tool(name or "", args if isinstance(args, dict) else {}, use_mocks=False)
        if result.get("give_solution") or (name == "check_work" and not result.get("error")
                                           and not (result.get("detected") or {}).get("mistake")):
            self.solution_ok = True  # the Harness gave the solution, or the work is right: it may be said
        # Only what the model needs to speak: never an expected answer (live_turn never returns one).
        output = {"reply_text": result["reply_text"], "detected": result["detected"],
                  "memory_updated": result["memory_updated"]}
        for key in ("error_type", "hints_given", "give_solution", "need_photo", "taking_photo", "blocked",
                    "course_method"):
            if key in result:
                output[key] = result[key]
        await self.conn.send({"type": "conversation.item.create", "item": {
            "type": "function_call_output", "call_id": call_id, "output": json.dumps(output)}})
        self.follow_up = True


async def run(receive, send, student_id: str, session_id: str, use_mocks: bool, connect=None) -> None:
    """Run one live session until the app disconnects.

    `receive()` returns the app's next message as a dict (raises when it disconnects), `send(dict)`
    sends one. `connect()` opens the Realtime connection as an async context manager; tests pass a fake.

    Real mode never leaves the student without a tutor: with no key, or when the Realtime session
    fails (bad key, wrong model name, no network), the app gets an `error` it can show and the
    session carries on in demo mode (a new `ready` with mocks true), on the same socket.
    """
    lock = asyncio.Lock()

    async def safe_send(msg: dict) -> None:
        async with lock:  # two tasks send in real mode
            await send(msg)

    if not use_mocks and not os.getenv("OPENAI_API_KEY"):
        log.warning("live: no OPENAI_API_KEY, so this session runs in demo mode")
        await safe_send({"type": "error", "error": "no_api_key",
                         "message": "No OpenAI key on the server, so the tutor runs in demo mode."})
        use_mocks = True
    if use_mocks:
        await _demo(receive, safe_send, student_id, session_id)
        return

    if connect is None:
        connect = _openai_connect
    app_gone = False

    async def app_receive() -> dict:
        nonlocal app_gone
        try:
            return await receive()
        except Exception:  # the app left: nothing to fall back for
            app_gone = True
            raise

    try:
        await _bridge(app_receive, safe_send, student_id, session_id, connect)
        reason = "the Realtime session closed"
    except Exception as exc:
        if app_gone:
            raise
        reason = f"the Realtime session failed ({type(exc).__name__}: {exc})"
    if app_gone:
        return
    log.error("live: %s, falling back to demo mode", reason)
    try:  # tell the app why (bad key, model name, no network); stops quietly if the app left
        await safe_send({"type": "error", "error": "realtime_unavailable",
                         "message": "The live tutor lost its connection, so it carries on in demo mode."})
    except Exception:
        return
    await _demo(receive, safe_send, student_id, session_id)


async def _demo(receive, safe_send, student_id, session_id) -> None:
    session = MockLive(safe_send, student_id, session_id)
    await session.start()
    while True:
        await session.on_message(await receive())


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
            if session.proactive_task is not None:
                session.proactive_task.cancel()


def _openai_connect():
    from openai import AsyncOpenAI  # lazy: demo mode needs no SDK

    return AsyncOpenAI().realtime.connect(model=realtime_settings()["model"])
