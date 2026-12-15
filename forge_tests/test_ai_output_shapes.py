"""How the study space reads what the model sends back.

The model does not always answer in the exact shape we ask for. These tests pin down which
shapes are accepted (and turned into one clean form) and which are refused with a clear reason,
so a bad answer never reaches the student as a broken QCM or exam."""

from __future__ import annotations

import httpx
import openai
import pytest

from app.services.ai_service import (
    AIAuthError,
    AINetworkError,
    AIRateLimitError,
    AITimeoutError,
    AIUpstreamError,
    _extract_json_value,
    _InvalidStructureError,
    _map_provider_error,
    _normalize_correct_answer,
    _normalize_ds_blanc,
    _normalize_options,
    _normalize_quiz_questions,
    _normalize_source_reference,
    _payload_shape,
)

SOURCE = {"document": "cours.pdf", "page": 1}
OPTIONS = ["2x", "x^2", "2", "x"]


def _question(text="Derivative of x^2?", answer="2x"):
    return {"question": text, "options": list(OPTIONS), "correct_answer": answer}


# --- reading JSON out of a reply -------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ('{"a": 1}', {"a": 1}),
    ('Here you go:\n```json\n{"a": 1}\n```\nGood luck!', {"a": 1}),
    ('Sure! {"a": [1, 2]} hope it helps', {"a": [1, 2]}),
    ('list: [1, 2, 3] done', [1, 2, 3]),
])
def test_json_is_found_inside_chatty_replies(text, expected):
    assert _extract_json_value(text) == expected


@pytest.mark.parametrize("text", [None, "", "   ", "no json here", '"just a string"', "42"])
def test_replies_without_an_object_or_list_give_nothing(text):
    assert _extract_json_value(text) is None


def test_payload_shape_names_keys_but_never_values():
    shape = _payload_shape({"secret_answer": "2x", "questions": []})
    assert "secret_answer" in shape and "2x" not in shape
    assert _payload_shape([1, 2]) == "list(len=2)"
    assert _payload_shape(3) == "int"


# --- options and answers ---------------------------------------------------------------------

def test_options_given_as_an_object_or_numbers_are_accepted():
    assert _normalize_options({"A": "2x", "B": "x"}) == ["2x", "x"]
    assert _normalize_options([1, 2.5, " 3 "]) == ["1", "2.5", "3"]


@pytest.mark.parametrize("value,reason", [
    ("2x, x", "options must be a list or object"),
    (["2x", True], "only strings or numbers"),
    (["2x", "  "], "blank values"),
    (["2x", "2X"], "duplicates"),
    (["2x"], "at least two options"),
])
def test_bad_options_are_refused(value, reason):
    with pytest.raises(_InvalidStructureError, match=reason):
        _normalize_options(value)


@pytest.mark.parametrize("given,expected", [
    ("2x", "2x"),
    ("X^2", "x^2"),
    ("1", "2x"),
    ("0", "2x"),
    ("4", "x"),
    ("B", "x^2"),
    ("c)", "2"),
    ("Option D", "x"),
    ("choice b", "x^2"),
])
def test_answers_given_as_text_number_or_letter_match_an_option(given, expected):
    assert _normalize_correct_answer(given, OPTIONS) == expected


@pytest.mark.parametrize("given", [None, "", "9", "z", "option z", "3x"])
def test_answers_that_match_no_option_are_empty(given):
    assert _normalize_correct_answer(given, OPTIONS) == ""


def test_a_bad_source_falls_back_and_is_counted():
    diagnostics: dict[str, int] = {}
    assert _normalize_source_reference({"document": "a.pdf", "page": "3"}, SOURCE) == {"document": "a.pdf", "page": 3}
    for bad in ({"document": "a.pdf", "page": 0}, {"document": "", "page": 2},
                {"document": "a.pdf", "page": "x"}, {"document": "a.pdf", "page": True}, "a.pdf"):
        assert _normalize_source_reference(bad, SOURCE, diagnostics=diagnostics) == SOURCE
    assert diagnostics["citation_fallback_count"] == 5


# --- QCM shapes ------------------------------------------------------------------------------

@pytest.mark.parametrize("payload", [
    [_question()],
    _question(),
    {"questions": [_question()]},
    {"qcm": [_question()]},
    {"quiz": {"questions": [_question()]}},
    {"quiz": {"questions": {"1": _question()}}},
    {"QCM_list": [_question()]},
    {"q1": _question()},
])
def test_every_known_qcm_shape_gives_the_same_clean_question(payload):
    (question,) = _normalize_quiz_questions(payload, SOURCE, expected_count=1)
    assert question["question"] == "Derivative of x^2?"
    assert question["options"] == OPTIONS
    assert question["correct_answer"] == "2x"
    assert question["source"] == SOURCE


def test_the_answer_key_may_be_called_answer():
    raw = {"question": "q?", "options": ["a", "b"], "answer": "B"}
    (question,) = _normalize_quiz_questions([raw], None)
    assert question["correct_answer"] == "b"


@pytest.mark.parametrize("payload,reason", [
    ({"note": "sorry"}, "no question list found"),
    ([], "no question list found"),
    ("text", "no question list found"),
    ([_question(answer="3x")], "question 1: correct_answer does not match"),
    (["just text"], "question 1: question must be an object"),
    ([{"options": OPTIONS, "correct_answer": "2x"}], "question 1: question text is missing"),
    ([_question(), _question()], "expected 1 questions, received 2"),
])
def test_unusable_qcm_answers_are_refused_with_a_reason(payload, reason):
    with pytest.raises(_InvalidStructureError, match=reason):
        _normalize_quiz_questions(payload, SOURCE, expected_count=1)


# --- DS blanc shapes -------------------------------------------------------------------------

def _exam(**overrides):
    exam = {
        "title": "DS blanc: derivatives",
        "duration_minutes": 60,
        "difficulty": "medium",
        "instructions": "No calculator.",
        "questions": [{
            "question": "Differentiate x^3.",
            "answer_type": "open",
            "expected_answer": "3x^2",
            "points": 4,
            "rubric": [{"criterion": "power rule", "points": 3}, {"criterion": "result", "points": 1}],
            "concepts": ["power rule", " "],
        }],
    }
    exam.update(overrides)
    return exam


def test_a_flat_or_wrapped_exam_is_accepted():
    for payload in (_exam(), {"exam": _exam()}):
        exam = _normalize_ds_blanc(payload, fallback_source=SOURCE, expected_questions=1)
        assert exam["duration_minutes"] == 60
        (question,) = exam["questions"]
        assert question["points"] == 4
        assert question["concepts"] == ["power rule"]
        assert question["source"] == SOURCE


def test_an_exam_question_without_rubric_gets_one_worth_its_points():
    question = dict(_exam()["questions"][0])
    del question["rubric"]
    exam = _normalize_ds_blanc(_exam(questions=[question]), fallback_source=None)
    assert exam["questions"][0]["rubric"] == [{"criterion": "Correct solution", "points": 4}]


def _with(**changes):
    question = dict(_exam()["questions"][0])
    question.update(changes)
    return _exam(questions=[question])


@pytest.mark.parametrize("payload,reason", [
    ([], "payload must be a JSON object"),
    (_exam(title=" "), "title is missing"),
    (_exam(duration_minutes="an hour"), "duration_minutes must be an integer"),
    (_exam(duration_minutes=0), "duration_minutes must be positive"),
    (_exam(difficulty=None), "difficulty is missing"),
    (_exam(instructions=""), "instructions are missing"),
    (_exam(questions=[]), "questions must be a non-empty list"),
    (_exam(questions=["text"]), "question 1: item must be an object"),
    (_with(answer_type="essay"), "answer_type must be choice or open"),
    (_with(points=True), "points must be a positive integer"),
    (_with(points=2.5), "points must be a positive integer"),
    (_with(points="four"), "points must be a positive integer"),
    (_with(points=101), "points must be between 1 and 100"),
    (_with(rubric="all of it"), "rubric must be a list"),
    (_with(rubric=["x"]), "rubric entries must be objects"),
    (_with(rubric=[{"criterion": "a", "points": 1.5}]), "rubric points must be positive integers"),
    (_with(rubric=[{"criterion": "a", "points": "x"}]), "rubric points must be positive integers"),
    (_with(rubric=[{"criterion": "", "points": 4}]), "rubric criteria need text"),
    (_with(rubric=[{"criterion": "a", "points": 3}]), "rubric points must sum"),
    (_with(concepts="power rule"), "concepts must be a list"),
    (_with(question=""), "question text is missing"),
    (_with(options=["a", "b"]), "open exercises must not include choice options"),
    (_with(expected_answer=""), "open exercise expected_answer is missing"),
    (_with(answer_type="choice", options=["a", "b"], correct_answer="a"), "exactly four options"),
    (_exam(questions=_exam()["questions"] * 2), "expected 1 questions, received 2"),
])
def test_broken_exams_are_refused_with_a_reason(payload, reason):
    with pytest.raises(_InvalidStructureError, match=reason):
        _normalize_ds_blanc(payload, fallback_source=None, expected_questions=1)


def test_a_choice_exercise_without_expected_answer_uses_the_explanation():
    exam = _normalize_ds_blanc(_with(
        answer_type="choice", options=OPTIONS, correct_answer="A", expected_answer="",
        explanation="Power rule.",
    ), fallback_source=None)
    question = exam["questions"][0]
    assert question["correct_answer"] == "2x"
    assert question["expected_answer"] == "Power rule."


# --- provider errors -------------------------------------------------------------------------

def _response(status: int) -> httpx.Response:
    return httpx.Response(status, request=httpx.Request("POST", "https://api.openai.com/v1/x"))


@pytest.mark.parametrize("error,kind", [
    (openai.APITimeoutError(request=httpx.Request("POST", "https://api.openai.com")), AITimeoutError),
    (openai.RateLimitError("slow down", response=_response(429), body=None), AIRateLimitError),
    (openai.APIConnectionError(request=httpx.Request("POST", "https://api.openai.com")), AINetworkError),
    (openai.AuthenticationError("bad key", response=_response(401), body=None), AIAuthError),
    (openai.PermissionDeniedError("no", response=_response(403), body=None), AIAuthError),
    (openai.BadRequestError("bad", response=_response(400), body=None), AIUpstreamError),
    (openai.InternalServerError("boom", response=_response(503), body=None), AIUpstreamError),
    (openai.OpenAIError("odd"), AIUpstreamError),
    (RuntimeError("anything"), AIUpstreamError),
])
def test_provider_errors_become_messages_a_student_can_read(error, kind):
    mapped = _map_provider_error(error)
    assert isinstance(mapped, kind)
    assert "bad key" not in str(mapped)


def test_a_503_names_its_status():
    error = openai.InternalServerError("boom", response=_response(503), body=None)
    assert "HTTP 503" in str(_map_provider_error(error))
