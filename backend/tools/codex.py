"""Codex: check the work, write a hint, make a targeted exercise.

Uses the OpenAI Responses API with the Codex model. Every call asks for JSON so the harness
gets a fixed shape. `detected` matches contracts/ask.json: {concept, mistake, step}, step as a string.
"""

import json
import re

from backend.tools import _openai

TUTOR_RULES = (
    "You are StudyLens, a patient math tutor for students of any level, on any area of maths. "
    "Never give the final answer or the corrected step. Point at where to look and which rule applies. "
    "Any text the student will hear is in the language of the student's question. "
    "Keep spoken replies to one or two short sentences."
)


def _ask_json(task: str) -> dict:
    result = _openai.get_client().responses.create(
        model=_openai.CODEX_MODEL,
        instructions=TUTOR_RULES + " Reply with one JSON object only, no other text.",
        input=task,
    )
    return _parse_json(result.output_text)


def _parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError):
        match = re.search(r"\{.*\}", text or "", re.S)
        if not match:
            raise ValueError("Codex did not return JSON") from None
        return json.loads(match.group(0))


def _text(value) -> str:
    """Model text as a string: null or missing becomes "", never the word "None"."""
    return "" if value is None else str(value).strip()


def check_work(page_text: str, question: str, attempt: int = 0) -> dict:
    """Same shape as the mock: {concept, mistake, step, correct, explanation}, plus
    "error_type" ("inattention" or "method") when the model gives one. The harness falls back on
    its word list when it is missing.

    `attempt` (checks earlier in this session) is accepted for the mock's sake; the real model
    judges the work in front of it.
    """
    data = _ask_json(
        "Student's work, as read from the photo:\n" + page_text +
        "\n\nStudent's question: " + question +
        '\n\nFind the first wrong step. Return {"concept": str, "mistake": str or null, '
        '"step": str or null, "correct": bool, "explanation": str, '
        '"error_type": "inattention" or "method" or null}. '
        "If the work is correct, set correct to true and mistake, step and error_type to null. "
        'error_type is "inattention" for a quick slip (a forgotten sign, a copying or arithmetic slip) '
        'and "method" for a wrong rule or formula, or a skipped step. '
        "The explanation is for the server only and may name the fix."
    )
    step = data.get("step")
    correct = bool(data.get("correct")) and not data.get("mistake")
    result = {
        "concept": data.get("concept"),
        "mistake": None if correct else data.get("mistake"),
        "step": None if correct or step is None else str(step),
        "correct": correct,
        "explanation": _text(data.get("explanation")),
    }
    error_type = _text(data.get("error_type")).lower()
    if not correct and error_type in ("inattention", "method"):
        result["error_type"] = error_type
    return result


def write_hint(page_text: str, question: str, detected: dict) -> str:
    data = _ask_json(
        "Student's work:\n" + page_text +
        "\n\nStudent's question: " + question +
        "\n\nDetected: " + json.dumps(detected) +
        '\n\nWrite a short spoken hint that does not give the answer. Return {"hint": str}.'
    )
    return _text(data.get("hint"))


def new_exercise(concept: str, mistake: str) -> dict:
    """Same shape as the mock: {concept, target_mistake, exercise, expected_answer, hint}.

    expected_answer is for the server's own check and must not be sent to the app.
    """
    data = _ask_json(
        "Concept: " + str(concept) + "\nThe student keeps making this mistake: " + str(mistake) +
        "\n\nWrite one new exercise that targets it, at the same level, short enough to read aloud. "
        'Return {"exercise": str, "expected_answer": str, "hint": str}.'
    )
    return {
        "concept": concept,
        "target_mistake": mistake,
        "exercise": _text(data.get("exercise")),
        "expected_answer": _text(data.get("expected_answer")),
        "hint": _text(data.get("hint")),
    }


def extract_method(course_text: str) -> list:
    """The teacher's method in a course the student uploaded: a few short steps and notation
    conventions, in the course's own words and language (backend/harness/course_method.py).
    Not one of the six tools: the Harness calls it once, at upload."""
    data = _ask_json(
        "Here is a teacher's course a student uploaded. List the method the teacher wants followed: "
        "at most 6 short lines, each one step or one notation convention, in the course's own words "
        "and language. No exercise answers. "
        'JSON: {"method": ["...", "..."]}\n\nCourse:\n' + str(course_text)[:8000])
    method = data.get("method") if isinstance(data, dict) else None
    return [_text(x) for x in method if _text(x)] if isinstance(method, list) else []
