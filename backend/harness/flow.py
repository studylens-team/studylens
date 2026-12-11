"""The POST /ask flow, kept minimal. The Harness side owns and grows this file.

Shape of the reply: contracts/ask.json (response). Always returns a reply, never raises:
on failure the reply is a short fallback and `error` says what failed.
"""

from backend.tools import mocks

MODES = ("hint", "check", "exercise")
FALLBACK = "I couldn't see the page clearly, can you hold it closer?"


def handle_ask(photo: bytes, audio: bytes, student_id: str, session_id: str,
               mode: str, use_mocks: bool) -> dict:
    if mode not in MODES:
        mode = "hint"  # agreed default when the mode is unclear
    if not use_mocks:
        return _fallback("tools_not_implemented")

    tools = mocks
    try:
        transcript = tools.transcribe(audio)
        page = tools.read_photo(photo)
        detected = tools.check_work(page, transcript)
        if mode == "exercise":
            reply = tools.new_exercise(detected)
        elif mode == "check":
            reply = f"Step {detected['step']} has a mistake: {detected['mistake']}."
        else:
            reply = tools.write_hint(page, transcript, detected)
        audio_url = tools.speak(reply, session_id)
    except Exception:  # keep the app talking even if a tool breaks
        return _fallback("tool_error")

    return {
        "transcript": transcript,
        "reply_text": reply,
        "reply_audio_url": audio_url,
        "detected": detected,
        "memory_updated": False,  # memory (SQLite) is not written yet
    }


def _fallback(error: str) -> dict:
    return {
        "transcript": "",
        "reply_text": FALLBACK,
        "reply_audio_url": None,
        "detected": {"concept": None, "mistake": None, "step": None},
        "memory_updated": False,
        "error": error,
    }
