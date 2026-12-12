"""Shared OpenAI client and settings for the real tools.

The SDK is imported only when a real call runs, so USE_MOCKS=1 works without it.
Model names come from env vars; the defaults are placeholders to confirm at 9:00 Dec 12.
"""

import os



def _setting(name: str, default: str) -> str:
    """Env value, or the default when it is unset or blank (a blank line in .env is not a model name)."""
    return (os.getenv(name) or "").strip() or default


TIMEOUT_S = float(os.getenv("TOOL_TIMEOUT_S", "8"))

VISION_MODEL = _setting("OPENAI_VISION_MODEL", "gpt-4o-mini")
STT_MODEL = _setting("OPENAI_STT_MODEL", "gpt-4o-mini-transcribe")
TTS_MODEL = _setting("OPENAI_TTS_MODEL", "gpt-4o-mini-tts")
TTS_VOICE = _setting("OPENAI_TTS_VOICE", "alloy")
CODEX_MODEL = _setting("OPENAI_CODEX_MODEL", "gpt-5-codex")

_client = None


def get_client():
    """One OpenAI client for all tools: ~8 s timeout, no retries (the harness falls back instead)."""
    global _client
    if _client is None:
        from openai import OpenAI  # lazy: only needed for real calls

        _client = OpenAI(timeout=TIMEOUT_S, max_retries=0)  # reads OPENAI_API_KEY from env
    return _client
