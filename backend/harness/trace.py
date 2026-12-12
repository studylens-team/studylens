"""What the Harness did on each turn: which tools it called, how long each took, what each found,
and what it decided to do (hint, solution, correction, exercise...). Kept per student in SQLite
and shown on the dashboard (GET /student/{id}/trace, contracts/trace.json), so a teacher, or a
jury, can see the harness at work behind one spoken reply.

Never kept: photo or audio bytes, the key, an exercise's expected answer, or check_work's
explanation (it may name the fix).
"""

import contextvars
import time

CURRENT = contextvars.ContextVar("studylens_trace", default=None)
TOOL_NAMES = ("transcribe", "read_photo", "check_work", "write_hint", "new_exercise", "speak")
MAX_TEXT = 160


def _short(text) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= MAX_TEXT else text[:MAX_TEXT - 1] + "…"


def summarize(name: str, result) -> str:
    """One line on what a tool gave back, without anything that must stay on the server."""
    if name == "transcribe":
        return f'heard "{_short(result)}"'
    if name == "read_photo":
        lines = [l for l in str(result or "").splitlines() if l.strip()]
        return f"read {len(lines)} line(s): {_short(lines[0]) if lines else ''}"
    if name == "check_work" and isinstance(result, dict):
        if result.get("correct"):
            return f"correct ({result.get('concept') or 'no concept named'})"
        where = f" at step {result['step']}" if result.get("step") else ""
        kind = f", {result['error_type']}" if result.get("error_type") else ""
        return f"mistake{where}{kind}: {_short(result.get('mistake'))} ({result.get('concept')})"
    if name == "write_hint":
        return f'hint: "{_short(result)}"'
    if name == "new_exercise" and isinstance(result, dict):
        return f'exercise on {result.get("target_mistake")}: "{_short(result.get("exercise"))}"'
    if name == "speak":
        return "voice ready" if result else "no voice (the app reads the text)"
    return _short(result)


class Trace:
    def __init__(self, student_id: str, session_id: str, route: str, mode: str):
        self.student_id, self.session_id, self.route, self.mode = student_id, session_id, route, mode
        self.steps, self.decision = [], ""
        self.started = time.monotonic()

    def add(self, tool: str, ms: int, ok: bool, summary: str) -> None:
        self.steps.append({"tool": tool, "ms": ms, "ok": ok, "summary": summary})

    def total_ms(self) -> int:
        return int((time.monotonic() - self.started) * 1000)


def decide(text: str) -> None:
    """Note what the Harness chose to do on this turn (no-op outside a traced turn)."""
    trace = CURRENT.get()
    if trace is not None:
        trace.decision = text


class TracedTools:
    """The same tools, with each call noted in the turn's trace."""

    def __init__(self, tools, trace: Trace):
        self._tools, self._trace = tools, trace

    def __getattr__(self, name):
        fn = getattr(self._tools, name)
        if name not in TOOL_NAMES or not callable(fn):
            return fn

        def traced(*args, **kwargs):
            start = time.monotonic()
            try:
                result = fn(*args, **kwargs)
            except Exception as exc:
                self._trace.add(name, int((time.monotonic() - start) * 1000), False,
                                _short(f"{type(exc).__name__}: {exc}"))
                raise
            self._trace.add(name, int((time.monotonic() - start) * 1000), True, summarize(name, result))
            return result

        return traced
