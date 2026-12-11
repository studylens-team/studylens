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


def check_work(page_text: str, question: str, attempt: int = 0) -> dict:
    """First check in a session finds the demo mistake; later ones see the fixed work."""
    result = dict(_load("codex_check"))
    if attempt > 0:
        result.update(correct=True, mistake=None, step=None,
                      explanation="The product rule is applied correctly this time.")
    return result


def write_hint(page_text: str, question: str, detected: dict) -> str:
    return _load("hint")["reply_text"]


def new_exercise(concept: str, mistake: str) -> dict:
    exercise = dict(_load("codex_exercise"))
    exercise.update(concept=concept, target_mistake=mistake)
    return exercise


def speak(text: str, session_id: str) -> str:
    """Return the URL of the spoken reply. /audio serves the silent demo file."""
    return f"/audio/{session_id}-mock.mp3"
