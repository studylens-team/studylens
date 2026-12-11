"""Mock tools for USE_MOCKS=1: fixed sample output, no API calls, no keys.

Placeholder until the Tools side writes the real wrappers (vision, STT, TTS, Codex).
Same derivatives demo as the Slack plan: f(x) = x^2 * sin(x), product rule forgotten.
"""


def transcribe(audio: bytes) -> str:
    return "I don't get where I went wrong in step 2, can you help me?"


def read_photo(photo: bytes) -> str:
    return "Step 1: f(x) = x^2 * sin(x)\nStep 2: f'(x) = 2x * cos(x)"


def check_work(page_text: str, question: str) -> dict:
    return {"concept": "derivatives", "mistake": "product rule forgotten", "step": "2"}


def write_hint(page_text: str, question: str, detected: dict) -> str:
    return ("Look at step 2 again: f is a product of two functions. "
            "Which rule do you need for the derivative of a product?")


def new_exercise(detected: dict) -> str:
    return "Try this one: find the derivative of g(x) = x^3 * cos(x)."


def speak(text: str, session_id: str) -> str:
    """Return the URL of the spoken reply. The mock has no audio file yet."""
    return f"/audio/{session_id}-mock.mp3"
