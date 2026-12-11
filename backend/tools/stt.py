"""Speech-to-text: the student's spoken question (m4a) to text."""

from backend.tools import _openai


def transcribe(audio: bytes) -> str:
    result = _openai.get_client().audio.transcriptions.create(
        model=_openai.STT_MODEL,
        file=("question.m4a", audio, "audio/m4a"),
    )
    return (result.text or "").strip()
