"""Shared OpenAI client and settings for the real tools.

The SDK is imported only when a real call runs, so USE_MOCKS=1 works without it.
Model names come from env vars. The defaults were confirmed on Dec 12 with the organisers' key: vision
gpt-4o-mini, stt gpt-4o-mini-transcribe, tts gpt-4o-mini-tts/alloy, codex gpt-5.3-codex, realtime
gpt-realtime-2.1-mini (the realtime default lives in backend/live.py).
"""

import os


def _setting(name: str, default: str) -> str:
    """Env value, or the default when it is unset or blank (a blank line in .env is not a model name)."""
    return (os.getenv(name) or "").strip() or default


def _seconds(name: str, default: float) -> float:
    """A positive number of seconds ("8", "12.5", "8s"); a typo falls back to the default
    instead of stopping the backend on import."""
    try:
        value = float(_setting(name, str(default)).rstrip("sS ").replace(",", "."))
    except ValueError:
        return default
    return value if 0 < value < 600 else default


TIMEOUT_S = _seconds("TOOL_TIMEOUT_S", 8.0)

VISION_MODEL = _setting("OPENAI_VISION_MODEL", "gpt-4o-mini")
STT_MODEL = _setting("OPENAI_STT_MODEL", "gpt-4o-mini-transcribe")
TTS_MODEL = _setting("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
TTS_VOICE = _setting("OPENAI_TTS_VOICE", "alloy")
CODEX_MODEL = _setting("OPENAI_CODEX_MODEL", "gpt-5.3-codex")

_client = None


def get_client():
    """One OpenAI client for all tools: ~8 s timeout, no retries (the harness falls back instead)."""
    global _client
    if _client is None:
        from openai import OpenAI  # lazy: only needed for real calls

        _client = OpenAI(timeout=TIMEOUT_S, max_retries=0)  # reads OPENAI_API_KEY from env
    return _client
