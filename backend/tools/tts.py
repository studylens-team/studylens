"""Text-to-speech: save the spoken reply as an mp3 and return its /audio URL."""

import os
import re
import uuid
from pathlib import Path

from backend.tools import _openai

AUDIO_DIR = Path(os.getenv("AUDIO_DIR", "audio_out"))


def speak(text: str, session_id: str) -> str:
    result = _openai.get_client().audio.speech.create(
        model=_openai.TTS_MODEL,
        voice=_openai.TTS_VOICE,
        input=text,
        response_format="mp3",
    )
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    safe_session = re.sub(r"[^A-Za-z0-9_-]", "", session_id)[:40] or "s"
    name = f"{safe_session}-{uuid.uuid4().hex[:8]}.mp3"
    (AUDIO_DIR / name).write_bytes(result.content)
    return f"/audio/{name}"  # served by GET /audio/{file} from AUDIO_DIR
