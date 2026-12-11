"""Real tools behind the same six functions as backend/tools/mocks.py.

The harness picks one module:  tools = mocks if use_mocks else real
Each call can raise (timeout, bad output); the harness catches it and returns its fallback reply.
"""

from backend.tools.codex import check_work, new_exercise, write_hint  # noqa: F401
from backend.tools.stt import transcribe  # noqa: F401
from backend.tools.tts import speak  # noqa: F401
from backend.tools.vision import read_photo  # noqa: F401

__all__ = ["transcribe", "read_photo", "check_work", "write_hint", "new_exercise", "speak"]
