"""Vision: read the student's handwritten work from the photo, step by step."""

import base64

from backend.tools import _openai

PROMPT = (
    "This is a photo of a student's handwritten math work. Transcribe it exactly as written, "
    "mistakes included, one line per step, labelled 'Step 1:', 'Step 2:' and so on. "
    "Write math in plain text (x^2, sin(x), f'(x)). Do not correct or solve anything. "
    "If the page is unreadable, reply with the single word UNREADABLE."
)


def _is_unreadable(text: str) -> bool:
    """The model's UNREADABLE answer, also with a trailing dot, other casing or spaces."""
    return text.strip().strip(".!").strip().upper() == "UNREADABLE"


def read_photo(photo: bytes) -> str:
    data_url = "data:image/jpeg;base64," + base64.b64encode(photo).decode("ascii")
    result = _openai.get_client().chat.completions.create(
        model=_openai.VISION_MODEL,
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": PROMPT},
                {"type": "image_url", "image_url": {"url": data_url}},
            ],
        }],
    )
    text = (result.choices[0].message.content or "").strip()
    if _is_unreadable(text):
        raise ValueError("photo unreadable")  # the harness turns this into its fallback reply
    return text
