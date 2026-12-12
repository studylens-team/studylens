"""Demo-mode tools for live mode: the scripted equation scenario in fixtures/demo/scenario.json.

Same six functions as backend/tools/mocks.py (signatures agreed on Slack). Only check_work and
the page differ: each check in a session moves one step through the scenario (an inattention
slip, yesterday's habit, a method mistake, then correct work). /ask keeps the derivatives demo
in mocks.py.
"""

from backend.tools import mocks

_load = mocks._load


def transcribe(audio: bytes) -> str:
    return _load("scenario")["transcript"]


def read_photo(photo: bytes) -> str:
    return _load("scenario")["page"]


def check_work(page_text: str, question: str, attempt: int = 0) -> dict:
    checks = _load("scenario")["checks"]
    return dict(checks[min(attempt, len(checks) - 1)])


def write_hint(page_text: str, question: str, detected: dict) -> str:
    return _load("scenario")["hint"]


new_exercise = mocks.new_exercise
speak = mocks.speak
