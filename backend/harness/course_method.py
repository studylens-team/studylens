"""The teacher's method, pulled out of the course the student uploaded (vote item 7).

POST /courses/upload keeps the whole course (backend/harness/course.py finds the passages that fit
each question). On top of that, the Harness now extracts the method once, at upload: the few steps
and notation conventions the teacher wants followed. Real mode asks Codex for them
(backend/tools/codex.py extract_method); demo mode, or a Codex failure, uses plain line rules.
The lines are kept in SQLite with the course. On a hint, when a method line fits the mistake or
the page, the Harness adds it to the hint ("Comme dans ton cours : ..."), notes a "course_method"
step in the trace, and live mode shows "Méthode du cours utilisée".
"""

import re

from backend.harness import course

MAX_LINES = 6
MAX_LINE_CHARS = 160
MIN_SCORE = 1.0

# A line that reads like a step or a convention of a method.
_STEP = re.compile(r"^\s*(\d+\s*[.)]|[-•*–]\s+|(é|e)tape\s*\d*|step\s*\d*|m(é|e)thode|method|r(è|e)gle|rule|"
                   r"convention|on note|toujours|always|il faut|on (passe|isole|d(é|e)veloppe|divise|"
                   r"regroupe|v(é|e)rifie|change|r(é|e)duit|factorise|remplace)|attention)", re.I)


def _clean(line: str) -> str:
    line = re.sub(r"^\s*(#+|\d+\s*[.)]|[-•*–])\s*", "", line).strip()
    return line if len(line) <= MAX_LINE_CHARS else line[:MAX_LINE_CHARS - 1].rstrip() + "…"


def by_rules(course_text: str) -> list:
    """Demo mode and fallback: the lines of the course that read like method steps or conventions."""
    out = []
    for raw in str(course_text or "").splitlines():
        if len(raw.strip()) < 8 or not _STEP.search(raw) or raw.rstrip().endswith(":"):
            continue  # a heading like "Méthode :" names the method, it isn't a step of it
        line = _clean(raw)
        if line and line not in out:
            out.append(line)
        if len(out) >= MAX_LINES:
            break
    return out


def extract(course_text: str, use_mocks: bool) -> tuple:
    """(lines, how): the method lines and where they came from ("codex" or "rules")."""
    if not use_mocks:
        try:
            from backend.tools import codex  # only in real mode: the SDK isn't needed for mocks
            lines = [_clean(str(step)) for step in codex.extract_method(course_text) if str(step).strip()]
            if lines:
                return lines[:MAX_LINES], "codex"
        except Exception:
            pass  # the upload must never fail because of this: fall back to the line rules
    return by_rules(course_text), "rules"


def best_line(lines: list, *about: str):
    """The method line that fits best, or None. `about` comes most telling first: the hint and the
    mistake weigh 2, the concept and the page 1."""
    wanted = {}
    for i, text in enumerate(about):
        for w in course._words(text):
            wanted[w] = max(wanted.get(w, 0), 2.0 if i < 2 else 1.0)
    if not wanted:
        return None
    best, score = None, 0.0
    for line in lines or []:
        s = sum(wanted.get(w, 0) for w in set(course._words(line)))
        if s > score:
            best, score = line, s
    return best if score >= MIN_SCORE else None
