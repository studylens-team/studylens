"""The POST /ask flow. The Harness side owns and grows this file.

Shape of the reply: contracts/ask.json (response). Always returns a reply, never raises:
on failure the reply is a short fallback and `error` says what failed.

Modes:
- hint: a hint on the student's work, no final answer. Memory is not changed.
- check: finds the mistake, links it to the same mistake seen before, updates memory.
  A correct answer counts toward mastery (3 in a row).
- exercise: a new exercise on the student's weakest concept.

Tools: mocks when USE_MOCKS=1, otherwise the real wrappers in backend/tools/real.py
(same six functions, agreed on Slack).
"""

from backend.harness import memory
from backend.harness.guard import guarded_hint
from backend.tools import mocks

MODES = ("hint", "check", "exercise")
FALLBACK = "I couldn't see the page clearly, can you hold it closer?"
UNCLEAR_MISTAKE = ("Something in your work doesn't look right, but I couldn't tell which step. "
                   "Can you point at the step you're unsure about and ask me again?")
LOOKS_RIGHT = "Looks right to me. Keep going."
NO_DETECTION = {"concept": None, "mistake": None, "step": None}


def handle_ask(photo: bytes, audio: bytes, student_id: str, session_id: str,
               mode: str, use_mocks: bool) -> dict:
    if mode not in MODES:
        mode = "hint"  # agreed default when the mode is unclear
    try:
        tools = _tools(use_mocks)
    except ImportError:
        return _fallback("tools_not_available")
    try:
        transcript = tools.transcribe(audio)
        reply, detected, updated = _run(tools, mode, photo, transcript, student_id, session_id)
    except Exception:  # keep the app talking even if a tool breaks
        return _fallback("tool_error")
    # The reply is ready: if only text-to-speech fails, keep it with no audio URL
    # (the contract allows null, and the app then reads reply_text aloud itself).
    audio_url = _speak_or_none(tools, reply, session_id)

    return {
        "transcript": transcript,
        "reply_text": reply,
        "reply_audio_url": audio_url,
        "detected": detected,
        "memory_updated": updated,
    }


def _run(tools, mode, photo, transcript, student_id, session_id):
    """One turn of the Harness once the question is known: (reply, detected, memory_updated)."""
    if mode == "exercise":
        return _exercise(tools, student_id)
    page = tools.read_photo(photo)
    if mode == "check":
        return _check(tools, page, transcript, student_id, session_id)
    found = tools.check_work(page, transcript)
    detected = {k: found.get(k) for k in NO_DETECTION}
    reply = guarded_hint(tools.write_hint, page, transcript, detected,
                         expected_answer=memory.last_expected_answer(student_id))
    return reply, detected, False


NO_PAGE = "I can't see your page yet. Point the camera at your work and ask again."


def live_turn(mode: str, photo, question: str, student_id: str, session_id: str,
              use_mocks: bool) -> dict:
    """One Harness turn for live mode (backend/live.py): the question is already text and the
    photo is the latest camera frame. Same rules as /ask: memory, mastery, hint guard, and the
    expected answer never leaves the server. No speech here, the live session speaks."""
    if mode not in MODES:
        mode = "hint"
    if not photo and mode != "exercise":
        return {"reply_text": NO_PAGE, "detected": dict(NO_DETECTION), "memory_updated": False,
                "error": "no_frame"}
    try:
        tools = _tools(use_mocks)
        reply, detected, updated = _run(tools, mode, photo, question, student_id, session_id)
    except Exception:
        return {"reply_text": FALLBACK, "detected": dict(NO_DETECTION), "memory_updated": False,
                "error": "tool_error"}
    return {"reply_text": reply, "detected": detected, "memory_updated": updated}


def _check(tools, page, transcript, student_id, session_id):
    attempt = memory.next_check_attempt(session_id)
    found = tools.check_work(page, transcript, attempt)
    concept = found.get("concept")
    detected = {k: found.get(k) for k in NO_DETECTION}

    if found.get("correct") and concept:
        state = memory.record_correct(student_id, concept)
        if state["mastered"]:
            reply = f"Correct! That's {state['streak']} in a row, you've mastered {concept}."
        else:
            reply = (f"Correct, well done. {state['streak']} in a row on {concept}, "
                     f"{memory.MASTERY_STREAK - state['streak']} more to master it.")
        return reply, detected, True

    if found.get("correct"):
        # Correct but no concept named: we can't count it toward mastery,
        # so just say it's right and leave memory alone.
        return LOOKS_RIGHT, detected, False

    if not concept or not found.get("mistake"):
        # The model says the work is wrong but can't name the concept or the mistake:
        # say so plainly and leave memory alone.
        return UNCLEAR_MISTAKE, detected, False

    before = memory.find(student_id, concept, found["mistake"])
    memory.record_mistake(student_id, concept, found["mistake"])
    step = found.get("step")
    where = f"Step {step}" if step else "Your last step"  # same wording as safe_hint
    reply = f"{where} has a mistake: {found['mistake']}."
    if before:
        times = before["count"] + 1
        reply += f" That's the same slip as last time, {times} times now. Let's fix it for good."
    reply += " Try that step again."
    return reply, detected, True


def _exercise(tools, student_id):
    weak = memory.weakest(student_id)
    if weak is None:
        return "No weak spots yet. Ask me to check your work first.", dict(NO_DETECTION), False
    ex = tools.new_exercise(weak["concept"], weak["mistake_type"])
    if not _has_exercise(ex):
        raise ValueError("empty exercise")  # handled as a tool error by handle_ask
    memory.save_expected_answer(student_id, ex.get("expected_answer"))  # stays on the server
    reply = f"Here's one to practise {weak['mistake_type']}: {ex['exercise']}"
    detected = {"concept": weak["concept"], "mistake": weak["mistake_type"], "step": None}
    return reply, detected, False


def new_exercise(student_id: str, use_mocks: bool = True) -> dict:
    """POST /exercises: a targeted exercise on the weakest concept.

    Shape agreed on Slack (contracts/exercises.json): student_id, concept, target_mistake,
    exercise, hint, reply_text, reply_audio_url (nullable). The expected answer stays on the
    server and is never sent to the app.
    """
    weak = memory.weakest(student_id)
    if weak is None:
        return {"student_id": student_id, "concept": None, "target_mistake": None,
                "exercise": None, "hint": None,
                "reply_text": "No weak spots yet. Ask me to check your work first.",
                "reply_audio_url": None}
    try:
        tools = _tools(use_mocks)
        ex = tools.new_exercise(weak["concept"], weak["mistake_type"])
    except Exception:  # a failing tool gets the same fallback as an empty exercise, never a 500
        ex = None
    if not _has_exercise(ex):
        # Same fallback text as /ask on a tool error; null exercise fields as in the contract.
        return {"student_id": student_id, "concept": None, "target_mistake": None,
                "exercise": None, "hint": None, "reply_text": FALLBACK,
                "reply_audio_url": None}
    memory.save_expected_answer(student_id, ex.get("expected_answer"))  # stays on the server
    reply = f"Here's one to practise {ex['target_mistake']}: {ex['exercise']}"
    return {"student_id": student_id, "concept": ex["concept"],
            "target_mistake": ex["target_mistake"], "exercise": ex["exercise"],
            "hint": ex.get("hint"), "reply_text": reply,
            "reply_audio_url": _speak_or_none(tools, reply, student_id)}


def _speak_or_none(tools, text: str, session_id: str):
    try:
        return tools.speak(text, session_id)
    except Exception:
        return None


def _has_exercise(ex) -> bool:
    return isinstance(ex, dict) and isinstance(ex.get("exercise"), str) and bool(ex["exercise"].strip())


def _tools(use_mocks: bool):
    if use_mocks:
        return mocks
    from backend.tools import real  # imported only when needed: the SDK isn't required for mocks
    return real


def _fallback(error: str) -> dict:
    return {
        "transcript": "",
        "reply_text": FALLBACK,
        "reply_audio_url": None,
        "detected": dict(NO_DETECTION),
        "memory_updated": False,
        "error": error,
    }
