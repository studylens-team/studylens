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


def count(n: int, word: str, fr: bool = False, plural: str = None) -> str:
    """ "1 line", "3 lines"; in French the singular also covers 0 ("0 ligne lue")."""
    many = n >= 2 if fr else n != 1
    return f"{n} {(plural or word + 's') if many else word}"


def summarize(name: str, result, lang: str = "en") -> str:
    """One line on what a tool gave back, without anything that must stay on the server.
    In French when the tutor speaks French (the dashboard is in French)."""
    fr = lang == "fr"
    if name == "transcribe":
        return f'{"entendu" if fr else "heard"} "{_short(result)}"'
    if name == "read_photo":
        lines = [line for line in str(result or "").splitlines() if line.strip()]
        first = _short(lines[0]) if lines else ""
        return (f"{count(len(lines), 'ligne lue', True, 'lignes lues')} : {first}" if fr
                else f"read {count(len(lines), 'line')}: {first}")
    if name == "check_work" and isinstance(result, dict):
        if result.get("correct"):
            named = result.get("concept") or ("aucune notion nommée" if fr else "no concept named")
            return f"{'juste' if fr else 'correct'} ({named})"
        if fr:
            where = f" à l'étape {result['step']}" if result.get("step") else ""
            kind = f", {KIND_FR.get(result['error_type'], result['error_type'])}" if result.get("error_type") else ""
            return f"erreur{where}{kind} : {_short(result.get('mistake'))} ({result.get('concept')})"
        where = f" at step {result['step']}" if result.get("step") else ""
        kind = f", {result['error_type']}" if result.get("error_type") else ""
        return f"mistake{where}{kind}: {_short(result.get('mistake'))} ({result.get('concept')})"
    if name == "write_hint":
        return f'indice : "{_short(result)}"' if fr else f'hint: "{_short(result)}"'
    if name == "new_exercise" and isinstance(result, dict):
        if fr:
            return f'exercice sur {result.get("target_mistake")} : "{_short(result.get("exercise"))}"'
        return f'exercise on {result.get("target_mistake")}: "{_short(result.get("exercise"))}"'
    if name == "speak":
        if fr:
            return "voix prête" if result else "pas de voix (l'app lit le texte)"
        return "voice ready" if result else "no voice (the app reads the text)"
    return _short(result)


# The words the trace uses for the three error kinds and the three modes, in French.
KIND_FR = {"inattention": "étourderie", "method": "méthode", "habit": "habitude"}
MODE_FR = {"hint": "indice", "check": "vérification", "exercise": "exercice"}


class Trace:
    def __init__(self, student_id: str, session_id: str, route: str, mode: str, lang: str = "en"):
        self.student_id, self.session_id, self.route, self.mode = student_id, session_id, route, mode
        self.lang = lang  # "fr" when the tutor speaks French: the trace lines are then in French
        self.steps, self.decision = [], ""
        self.blocked = None  # set by block(): the Harness stopped the answer from going out
        self.started = time.monotonic()

    def add(self, tool: str, ms: int, ok: bool, summary: str, fr: str = None) -> None:
        if self.lang == "fr" and fr:
            summary = fr
        self.steps.append({"tool": tool, "ms": ms, "ok": ok, "summary": summary})

    def total_ms(self) -> int:
        return int((time.monotonic() - self.started) * 1000)


def decide(text: str, fr: str = None) -> None:
    """Note what the Harness chose to do on this turn (no-op outside a traced turn),
    in French when the trace is in French and a French text is given."""
    trace = CURRENT.get()
    if trace is not None:
        trace.decision = fr if (trace.lang == "fr" and fr) else text


def block(reason: str, text: str, fr: str = None) -> None:
    """The Harness stopped the answer from going out on this turn (the hint guard caught a leak,
    or the student asked for the answer before the hint limit). Shown as a "guard" step in the
    trace and as "Bloqué par le Harness" on screen (contracts/live_harness_visible.json)."""
    trace = CURRENT.get()
    if trace is not None and reason == "hint_leaked":
        # The trace never keeps an answer: hide the hint that gave it away.
        for step in reversed(trace.steps):
            if step["tool"] == "write_hint":
                step["summary"] = ("indice : [masqué, il donnait la réponse]" if trace.lang == "fr"
                                   else "hint: [hidden, it gave the answer away]")
                break
    if trace is not None and trace.blocked is None:  # one line per turn, even after a retry
        shown = fr if (trace.lang == "fr" and fr) else text
        trace.add("guard", 0, True, shown)
        trace.blocked = {"reason": reason, "text": shown}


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
            self._trace.add(name, int((time.monotonic() - start) * 1000), True, summarize(name, result, self._trace.lang))
            return result

        return traced
