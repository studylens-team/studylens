"""Codex: check the work, write a hint, make a targeted exercise.

Uses the OpenAI Responses API with the Codex model. Every call asks for JSON so the harness
gets a fixed shape. `detected` matches contracts/ask.json: {concept, mistake, step}, step as a string.
"""

import json
import re

from backend.tools import _openai

TUTOR_RULES = (
    "You are StudyLens, a patient math tutor for high school and first-year students, working on derivatives. "
    "Never give the final answer or the corrected step. Point at where to look and which rule applies. "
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
            raise ValueError("Codex did not return JSON")
        return json.loads(match.group(0))


def check_work(page_text: str, question: str) -> dict:
    data = _ask_json(
        "Student's work, as read from the photo:\n" + page_text +
        "\n\nStudent's question: " + question +
        '\n\nFind the first wrong step. Return {"concept": str or null, "mistake": str or null, '
        '"step": str or null}. Use null for all three if the work is correct.'
    )
    step = data.get("step")
    return {
        "concept": data.get("concept"),
        "mistake": data.get("mistake"),
        "step": None if step is None else str(step),
    }


def write_hint(page_text: str, question: str, detected: dict) -> str:
    data = _ask_json(
        "Student's work:\n" + page_text +
        "\n\nStudent's question: " + question +
        "\n\nDetected: " + json.dumps(detected) +
        '\n\nWrite a short spoken hint that does not give the answer. Return {"hint": str}.'
    )
    return str(data.get("hint", "")).strip()


def new_exercise(detected: dict) -> str:
    data = _ask_json(
        "The student keeps making this mistake: " + json.dumps(detected) +
        '\n\nWrite one new exercise that targets it, at the same level. '
        'Return {"exercise": str, "expected_answer": str}. The exercise text is read aloud to the student.'
    )
    return str(data.get("exercise", "")).strip()
