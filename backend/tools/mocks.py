"""Mock tools for USE_MOCKS=1: fixed sample output read from fixtures/demo/, no API calls, no keys.

Placeholder until the Tools side writes the real wrappers (vision, STT, TTS, Codex).
Demo: f(x) = x^2 * sin(x), product rule forgotten. See fixtures/README.md.
"""

import json
from functools import lru_cache
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures" / "demo"


@lru_cache(maxsize=None)
def _load(name: str) -> dict:
    with open(FIXTURES / f"{name}.json", encoding="utf-8") as f:
        return json.load(f)


def transcribe(audio: bytes) -> str:
    return _load("stt")["transcript"]


def read_photo(photo: bytes) -> str:
    return _load("vision")["text"]


def check_work(page_text: str, question: str) -> dict:
    """{"concept", "mistake", "step"}; mistake is None when the work is correct."""
    found = _load("codex_check")
    return {k: found[k] for k in ("concept", "mistake", "step")}


def write_hint(page_text: str, question: str, detected: dict) -> str:
    return _load("hint")["reply_text"]


def new_exercise(detected: dict) -> str:
    return _load("codex_exercise")["exercise"]


def speak(text: str, session_id: str) -> str:
    """Return the URL of the spoken reply. /audio serves the silent demo file."""
    return f"/audio/{session_id}-mock.mp3"


# Demo script only, not one of the six tool functions: after the first check in a
# session, the mock "sees" the corrected work so the demo can reach mastery.
def check_fixed_work() -> dict:
    return {"concept": _load("codex_check")["concept"], "mistake": None, "step": None}
