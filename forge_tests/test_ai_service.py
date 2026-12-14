import json
from types import SimpleNamespace

import httpx
import pytest
from openai import (
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)

from app.config import settings
from app.services.ai_service import (
    AIAuthError,
    AIInvalidResponseError,
    AINetworkError,
    AIRateLimitError,
    AIService,
    AITimeoutError,
)


def _completion(content):
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content))]
    )


def _stream_chunks(content):
    return [
        SimpleNamespace(
            choices=[SimpleNamespace(delta=SimpleNamespace(content=content))]
        )
    ]


class _FakeCompletions:
    def __init__(self, responses) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, list):
            return item
        if isinstance(item, str):
            content = item
        elif hasattr(item, "choices"):
            content = item.choices[0].message.content
        else:
            content = None
        if kwargs.get("stream"):
            return _stream_chunks(content)
        return _completion(content)


class _FakeClient:
    def __init__(self, responses) -> None:
        self.chat = SimpleNamespace(completions=_FakeCompletions(responses))


def _make_service(monkeypatch: pytest.MonkeyPatch, responses) -> AIService:
    monkeypatch.setattr(settings, "openai_api_key", None)
    service = AIService()
    service.client = _FakeClient(responses)
    return service


def _chunk(content: str = "Entropy is a measure of disorder.", source: str = "thermo.pdf", page: int = 2):
    return SimpleNamespace(
        content=content,
        metadata_json={"source": source, "page": page},
    )


def _exam_payload(*, flat: bool = False, question_count: int = 1) -> str:
    exam = {
        "title": "DS Blanc — Thermodynamics",
        "duration_minutes": 45,
        "difficulty": "hard",
        "instructions": "Answer all questions. Show your reasoning.",
        "questions": [
            {
                "question": "What is entropy?" if index == 0 else f"What is entropy? ({index + 1})",
                "options": ["A measure of disorder", "A measure of pressure", "A constant", "A temperature"],
                "correct_answer": "A measure of disorder",
                "explanation": "Entropy measures disorder.",
                "source": {"document": "thermo.pdf", "page": 2},
            }
            for index in range(question_count)
        ],
    }
    return json.dumps(exam if flat else {"exam": exam})


def _request() -> httpx.Request:
    return httpx.Request("POST", "https://api.openai.com/v1/chat/completions")


def _status_error(error_class, status_code: int):
    response = httpx.Response(
        status_code,
        request=_request(),
        json={"error": {"message": "provider error"}},
    )
    return error_class(
        "provider error",
        response=response,
        body={"error": {"message": "provider error"}},
    )


def test_ai_service_demo_mode_without_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "openai_api_key", None)
    ai_service = AIService()

    assert ai_service.client is None
    result = ai_service.generate_summary(SimpleNamespace(title="Demo module"), [])
    assert result["mode"] == "demo"

    ds_result = ai_service.generate_ds_blanc(
        SimpleNamespace(title="Demo module"),
        [],
        num_questions=3,
        duration_minutes=30,
    )
    assert ds_result["mode"] == "demo"
    assert ds_result["exam"]["title"].startswith("[Demo Mode]")
    assert len(ds_result["exam"]["questions"]) == 3


def test_generate_ds_blanc_parses_nested_json(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_service(monkeypatch, [_exam_payload(flat=False, question_count=2)])

    result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        difficulty="hard",
        num_questions=2,
        duration_minutes=45,
        topics="entropy",
    )

    assert result["mode"] == "generated"
    assert result["exam"]["title"] == "DS Blanc — Thermodynamics"
    assert result["exam"]["duration_minutes"] == 45
    assert result["exam"]["difficulty"] == "hard"
    assert result["exam"]["questions"][0]["question"] == "What is entropy?"
    assert result["exam"]["questions"][0]["source"] == {"document": "thermo.pdf", "page": 2}
    assert len(service.client.chat.completions.calls) == 1
    call = service.client.chat.completions.calls[0]
    assert call["stream"] is True
    assert call["response_format"]["type"] == "json_schema"
    assert call["reasoning_effort"] == settings.openai_reasoning_effort
    assert "extra_body" not in call


def test_generate_ds_blanc_parses_flat_json_in_code_fence(monkeypatch: pytest.MonkeyPatch) -> None:
    fenced = "Here is the exam:\n```json\n" + _exam_payload(flat=True, question_count=2) + "\n```"
    service = _make_service(monkeypatch, [fenced])

    result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        num_questions=2,
        duration_minutes=45,
    )

    assert result["mode"] == "generated"
    assert result["exam"]["title"] == "DS Blanc — Thermodynamics"
    assert result["exam"]["questions"][0]["options"][0] == "A measure of disorder"
    assert len(service.client.chat.completions.calls) == 1


def test_generate_ds_blanc_regenerates_once_after_invalid_structure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _make_service(monkeypatch, ["this is not JSON", _exam_payload(flat=True, question_count=2)])

    result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        num_questions=2,
        duration_minutes=45,
    )

    assert result["mode"] == "generated"
    assert result["exam"]["title"] == "DS Blanc — Thermodynamics"
    assert len(service.client.chat.completions.calls) == 2


def test_generate_ds_blanc_falls_back_to_demo_after_two_invalid_responses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _make_service(
        monkeypatch,
        ["not JSON at all", json.dumps({"exam": {"title": "Missing fields"}})],
    )

    result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        difficulty="hard",
        num_questions=4,
        duration_minutes=45,
    )

    assert result["mode"] == "demo"
    assert result["exam"]["title"].startswith("[Demo Mode]")
    assert result["exam"]["difficulty"] == "hard"
    assert len(result["exam"]["questions"]) == 4
    assert len(service.client.chat.completions.calls) == 2


def test_generate_ds_blanc_rejects_flat_payload_missing_required_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    invalid = json.dumps(
        {
            "title": "Incomplete exam",
            "difficulty": "hard",
            "questions": [{"question": "Q?", "options": ["A", "B"]}],
        }
    )
    service = _make_service(monkeypatch, [invalid, invalid])

    result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        num_questions=2,
        duration_minutes=45,
    )

    assert result["mode"] == "demo"
    assert result["exam"]["title"].startswith("[Demo Mode]")
    assert len(service.client.chat.completions.calls) == 2


def test_generate_quiz_invalid_json_is_labelled_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_service(monkeypatch, ["not JSON"])

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [_chunk()])

    assert result["mode"] == "demo"
    assert result["questions"][0]["question"].startswith("[Demo Mode]")


def test_generate_quiz_valid_json_is_generated(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_service(
        monkeypatch,
        [
            json.dumps(
                {
                    "questions": [
                        {
                            "question": "What is entropy?",
                            "options": ["Disorder", "Pressure"],
                            "correct_answer": "Disorder",
                            "explanation": "Entropy measures disorder.",
                        }
                    ]
                }
            )
        ],
    )

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [_chunk()], num_questions=1)

    assert result["mode"] == "generated"
    assert result["questions"][0]["correct_answer"] == "Disorder"
    assert result["questions"][0]["source"] == {"document": "thermo.pdf", "page": 2}


def test_generate_quiz_accepts_nested_quiz_list(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_service(
        monkeypatch,
        [
            json.dumps(
                {
                    "quiz": [
                        {
                            "question": "What is entropy?",
                            "options": ["Disorder", "Pressure"],
                            "correct_answer": "A",
                        }
                    ]
                }
            )
        ],
    )

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [_chunk()], num_questions=1)

    assert result["mode"] == "generated"
    # Letter "A" is normalized to the option text expected by the frontend.
    assert result["questions"][0]["correct_answer"] == "Disorder"


def test_generate_quiz_accepts_single_question_object(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_service(
        monkeypatch,
        [
            json.dumps(
                {
                    "question": "What is entropy?",
                    "options": ["Disorder", "Pressure"],
                    "correct_answer": 1,
                }
            )
        ],
    )

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [_chunk()], num_questions=1)

    assert result["mode"] == "generated"
    assert len(result["questions"]) == 1
    assert result["questions"][0]["correct_answer"] == "Disorder"


def test_summary_empty_model_response_raises_invalid_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _make_service(monkeypatch, [_completion(None)])

    with pytest.raises(AIInvalidResponseError) as exc_info:
        service.generate_summary(SimpleNamespace(title="Thermodynamics"), [_chunk()])

    assert exc_info.value.status_code == 502


def test_chat_enforces_wall_clock_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_service(monkeypatch, ["a response that arrives too late"])
    monkeypatch.setattr(settings, "ai_request_timeout_seconds", -1.0)

    with pytest.raises(AITimeoutError) as exc_info:
        service.generate_summary(SimpleNamespace(title="Thermodynamics"), [_chunk()])

    assert exc_info.value.status_code == 504


def test_provider_errors_are_mapped_to_meaningful_http_statuses(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = [
        (_status_error(RateLimitError, 429), AIRateLimitError, 429),
        (APITimeoutError(request=_request()), AITimeoutError, 504),
        (APIConnectionError(request=_request()), AINetworkError, 502),
        (_status_error(AuthenticationError, 401), AIAuthError, 503),
    ]

    for provider_error, expected_error, expected_status in cases:
        service = _make_service(monkeypatch, [provider_error])
        with pytest.raises(expected_error) as exc_info:
            service.generate_summary(
                SimpleNamespace(title="Thermodynamics"),
                [_chunk()],
            )
        assert exc_info.value.status_code == expected_status
        assert exc_info.value.detail


def test_generate_ds_blanc_rejects_non_positive_duration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    invalid = json.dumps(
        {
            "title": "Invalid duration",
            "duration_minutes": 0,
            "difficulty": "hard",
            "instructions": "Show your reasoning.",
            "questions": [{"question": "Q?", "options": ["A", "B"]}],
        }
    )
    service = _make_service(monkeypatch, [invalid, invalid])

    result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        num_questions=2,
        duration_minutes=45,
    )

    assert result["mode"] == "demo"
    assert result["exam"]["title"].startswith("[Demo Mode]")
    assert len(service.client.chat.completions.calls) == 2


def test_generated_ds_blanc_with_wrong_question_count_falls_back_to_demo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    exam = {
        "title": "Too many questions",
        "duration_minutes": 45,
        "difficulty": "hard",
        "instructions": "Answer all questions.",
        "questions": [
            {
                "question": f"Question {index}",
                "options": ["A", "B"],
                "correct_answer": "A",
                "explanation": "",
            }
            for index in range(20)
        ],
    }
    # DS Blanc retries once after an invalid structure, so provide both
    # responses with the same wrong question count.
    service = _make_service(
        monkeypatch,
        [json.dumps({"exam": exam}), json.dumps({"exam": exam})],
    )

    result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        num_questions=3,
        duration_minutes=45,
    )

    # A provider response with the wrong number of questions must never be
    # returned as a generated exam; demo fallback uses the requested count.
    assert len(service.client.chat.completions.calls) == 2
    assert result["mode"] == "demo"
    assert len(result["exam"]["questions"]) == 3


def test_generated_quiz_with_wrong_question_count_falls_back_to_demo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    payload = json.dumps(
        {
            "questions": [
                {
                    "question": f"Question {index}",
                    "options": ["A", "B"],
                    "correct_answer": "A",
                }
                for index in range(2)
            ]
        }
    )
    service = _make_service(monkeypatch, [payload])

    result = service.generate_quiz(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        num_questions=1,
    )

    assert result["mode"] == "demo"
    assert len(result["questions"]) == 1


def test_structured_output_models_send_strict_json_schema(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "openai_chat_model", "gpt-6.2-sol")
    service = _make_service(
        monkeypatch,
        [
            json.dumps(
                {
                    "questions": [
                        {
                            "question": "What is entropy?",
                            "options": ["Disorder", "Pressure", "Mass", "Time"],
                            "correct_answer": "Disorder",
                            "explanation": "Entropy measures disorder.",
                            "source": {"document": "thermo.pdf", "page": 2},
                        }
                    ]
                }
            )
        ],
    )

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [_chunk()], num_questions=1)

    assert result["mode"] == "generated"
    call = service.client.chat.completions.calls[0]
    assert call["response_format"]["type"] == "json_schema"
    assert call["response_format"]["json_schema"]["strict"] is True
    assert service.last_generation_meta["citation_fallback_count"] == 0


def test_parameter_400_retries_once_without_schema_or_reasoning(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "openai_chat_model", "gpt-6.2-sol")
    monkeypatch.setattr(settings, "ai_request_timeout_seconds", 30.0)
    service = _make_service(
        monkeypatch,
        [
            _status_error(BadRequestError, 400),
            json.dumps(
                {
                    "questions": [
                        {
                            "question": "What is entropy?",
                            "options": ["Disorder", "Pressure", "Mass", "Time"],
                            "correct_answer": "Disorder",
                            "explanation": "Entropy measures disorder.",
                            "source": {"document": "thermo.pdf", "page": 2},
                        }
                    ]
                }
            ),
        ],
    )

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [_chunk()], num_questions=1)

    assert result["mode"] == "generated"
    assert len(service.client.chat.completions.calls) == 2
    first_call, second_call = service.client.chat.completions.calls
    assert first_call["response_format"]["type"] == "json_schema"
    assert first_call["reasoning_effort"] == settings.openai_reasoning_effort
    assert first_call["stream_options"] == {"include_usage": True}
    assert second_call["response_format"] == {"type": "json_object"}
    assert "reasoning_effort" not in second_call
    assert "stream_options" not in second_call
    assert "extra_body" not in second_call


def test_reasoning_only_length_truncation_raises_invalid_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reasoning_chunks = [
        SimpleNamespace(
            choices=[
                SimpleNamespace(
                    finish_reason="length",
                    delta=SimpleNamespace(content=None, reasoning="thinking..."),
                )
            ],
            usage=SimpleNamespace(prompt_tokens=10, completion_tokens=1600, total_tokens=1610),
        )
    ]

    class _ReasoningCompletions(_FakeCompletions):
        def create(self, **kwargs):
            self.calls.append(kwargs)
            return reasoning_chunks

    monkeypatch.setattr(settings, "openai_api_key", None)
    service = AIService()
    service.client = SimpleNamespace(chat=SimpleNamespace(completions=_ReasoningCompletions([])))

    with pytest.raises(AIInvalidResponseError) as exc_info:
        service.generate_summary(SimpleNamespace(title="Thermodynamics"), [_chunk()])

    assert "token limit" in exc_info.value.detail
    assert service.last_call_stats["finish_reason"] == "length"
    assert service.last_call_stats["reasoning_chars"] == len("thinking...")
    assert service.last_call_stats["usage"]["completion_tokens"] == 1600


def test_missing_citation_increments_fallback_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _make_service(
        monkeypatch,
        [
            json.dumps(
                {
                    "questions": [
                        {
                            "question": "What is entropy?",
                            "options": ["Disorder", "Pressure"],
                            "correct_answer": "Disorder",
                        }
                    ]
                }
            )
        ],
    )

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [_chunk()], num_questions=1)

    assert result["mode"] == "generated"
    assert result["questions"][0]["source"] == {"document": "thermo.pdf", "page": 2}
    assert service.last_generation_meta["citation_fallback_count"] == 1


def test_default_chat_model_is_openai_balanced_model(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.config import Settings

    monkeypatch.delenv("OPENAI_CHAT_MODEL", raising=False)
    fresh = Settings(_env_file=None)
    assert fresh.openai_chat_model == "gpt-6.2-sol"


def test_ds_blanc_rejects_invalid_correct_answer_and_public_schema_strips_answer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.schemas import DSBlancResponse

    bad_payload = json.dumps(
        {
            "exam": {
                "title": "DS Blanc — Thermodynamics",
                "duration_minutes": 45,
                "difficulty": "medium",
                "instructions": "Answer all questions.",
                "questions": [
                    {
                        "question": "What is entropy?",
                        "options": ["Disorder", "Pressure"],
                        "correct_answer": "Not an option",
                        "source": {"document": "thermo.pdf", "page": 2},
                    }
                ],
            }
        }
    )
    service = _make_service(monkeypatch, [bad_payload, bad_payload])
    bad_result = service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        num_questions=1,
        duration_minutes=45,
    )
    assert bad_result["mode"] == "demo"

    good_service = _make_service(monkeypatch, [_exam_payload(flat=False, question_count=2)])
    good_result = good_service.generate_ds_blanc(
        SimpleNamespace(title="Thermodynamics"),
        [_chunk()],
        difficulty="hard",
        num_questions=2,
        duration_minutes=45,
    )
    assert good_result["mode"] == "generated"
    assert good_result["exam"]["questions"][0]["correct_answer"] == "A measure of disorder"

    public_exam = {
        **good_result["exam"],
        "questions": [
            {"exercise_index": index, **question}
            for index, question in enumerate(good_result["exam"]["questions"])
        ],
    }
    public = DSBlancResponse(
        exam_id=1,
        module_id=1,
        created_at="2026-12-11T12:00:00",
        mode=good_result["mode"],
        exam=public_exam,
        sources=good_result["sources"],
    )
    dumped = public.model_dump()
    assert "correct_answer" not in dumped["exam"]["questions"][0]


def test_ds_blanc_normalizes_open_exercises_with_server_side_rubric(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import settings

    monkeypatch.setattr(settings, "openai_chat_model", "gpt-6.2-sol")
    payload = {
        "exam": {
            "title": "Wave propagation",
            "duration_minutes": 30,
            "difficulty": "medium",
            "instructions": "Show each derivation.",
            "questions": [
                {
                    "question": "Derive the magnetic-field amplitude.",
                    "answer_type": "open",
                    "options": [],
                    "correct_answer": "",
                    "explanation": "Use the vacuum wave relation.",
                    "expected_answer": "B0 = E0/c.",
                    "points": 3,
                    "rubric": [
                        {"criterion": "States the wave relation", "points": 1},
                        {"criterion": "Derives the amplitude", "points": 2},
                    ],
                    "concepts": ["plane waves"],
                    "source": {"document": "thermo.pdf", "page": 2},
                }
            ],
        }
    }
    service = _make_service(monkeypatch, [json.dumps(payload)])
    result = service.generate_ds_blanc(
        SimpleNamespace(title="Waves"), [_chunk()], num_questions=1, duration_minutes=30
    )
    assert result["mode"] == "generated"
    question = result["exam"]["questions"][0]
    assert question["answer_type"] == "open"
    assert question["options"] == []
    assert question["points"] == 3
    assert sum(item["points"] for item in question["rubric"]) == 3
    assert question["expected_answer"] == "B0 = E0/c."
    assert service.client.chat.completions.calls[0]["response_format"]["type"] == "json_schema"


def test_ds_open_grader_validates_schema_confidence_and_score_bounds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.config import settings
    from app.services.ai_service import AIInvalidResponseError

    monkeypatch.setattr(settings, "openai_chat_model", "gpt-6.2-sol")
    exercise = {
        "exercise_index": 1,
        "question": "Derive B0 from E0.",
        "student_answer": "B0 = E0/c",
        "expected_answer": "B0 = E0/c.",
        "rubric": [{"criterion": "Derives the amplitude", "points": 2}],
        "points": 2,
        "source": {"document": "waves.pdf", "page": 2},
    }
    good = {
        "evaluations": [
            {
                "exercise_index": 1,
                "earned_points": 2,
                "confidence": 0.94,
                "needs_manual_review": False,
                "correct_elements": ["Derives the amplitude"],
                "missing_elements": [],
                "explanation": "Correct relation.",
                "weak_concepts": [],
                "recommended_activities": [],
            }
        ]
    }
    service = _make_service(monkeypatch, [json.dumps(good)])
    result = service.grade_ds_open_answers([exercise])
    assert result[1]["earned_points"] == 2
    assert result[1]["confidence"] == 0.94
    assert service.client.chat.completions.calls[0]["response_format"]["type"] == "json_schema"

    bad = {"evaluations": [{**good["evaluations"][0], "earned_points": 3}]}
    invalid_service = _make_service(monkeypatch, [json.dumps(bad)])
    with pytest.raises(AIInvalidResponseError):
        invalid_service.grade_ds_open_answers([exercise])


_QUIZ_JSON = json.dumps(
    {
        "questions": [
            {
                "question": "What is entropy?",
                "options": ["Disorder", "Pressure", "Mass", "Time"],
                "correct_answer": "Disorder",
                "explanation": "Entropy measures disorder.",
                "source": {"document": "thermo.pdf", "page": 2},
            }
        ]
    }
)


def _quiz(service: AIService) -> dict:
    return service.generate_quiz(SimpleNamespace(title="T"), [_chunk()], num_questions=1)


def test_request_uses_openai_chat_completions_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "openai_reasoning_effort", "medium")
    service = _make_service(monkeypatch, [_QUIZ_JSON])
    _quiz(service)

    call = service.client.chat.completions.calls[0]
    assert call["max_completion_tokens"] == 9_000  # 6,000 scaled x1.5 for medium
    assert "max_tokens" not in call
    assert call["reasoning_effort"] == "medium"
    assert call["stream"] is True
    assert call["stream_options"] == {"include_usage": True}
    assert "temperature" not in call
    assert "extra_body" not in call
    assert call["response_format"]["type"] == "json_schema"
    assert call["response_format"]["json_schema"]["strict"] is True


@pytest.mark.parametrize("model", ["gpt-6-luna", "gpt-6.3-astra", "anything/else"])
def test_json_schema_sent_for_any_model(monkeypatch: pytest.MonkeyPatch, model: str) -> None:
    monkeypatch.setattr(settings, "openai_chat_model", model)
    service = _make_service(monkeypatch, [_QUIZ_JSON])
    _quiz(service)

    call = service.client.chat.completions.calls[0]
    assert call["model"] == model
    assert call["response_format"]["type"] == "json_schema"


def test_empty_reasoning_effort_omits_param(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "openai_reasoning_effort", "")
    service = _make_service(monkeypatch, [_QUIZ_JSON])
    _quiz(service)

    assert "reasoning_effort" not in service.client.chat.completions.calls[0]


def test_usage_reasoning_and_cached_tokens_are_recorded(monkeypatch: pytest.MonkeyPatch) -> None:
    chunks = [
        SimpleNamespace(
            choices=[SimpleNamespace(delta=SimpleNamespace(content=_QUIZ_JSON), finish_reason="stop")],
            usage=None,
        ),
        SimpleNamespace(
            choices=[],
            usage=SimpleNamespace(
                prompt_tokens=100,
                completion_tokens=900,
                total_tokens=1000,
                completion_tokens_details=SimpleNamespace(reasoning_tokens=700),
                prompt_tokens_details=SimpleNamespace(cached_tokens=64),
            ),
        ),
    ]
    service = _make_service(monkeypatch, [chunks])
    _quiz(service)

    usage = service.last_call_stats["usage"]
    assert usage["reasoning_tokens"] == 700
    assert usage["cached_tokens"] == 64
    assert usage["completion_tokens"] == 900


def test_settings_ignore_unknown_env_keys_and_not_use_legacy_provider_key(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.config import Settings

    legacy = "OPEN" + "ROUTER"  # legacy provider prefix, spelled out only here
    for name in ("OPENAI_API_KEY", f"{legacy}_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    env_file = tmp_path / "legacy.env"
    env_file.write_text(
        f"{legacy}_API_KEY=legacy-not-a-real-key\n"
        f"{legacy}_CHAT_MODEL=legacy/model\n"
        "SOMETHING_UNKNOWN=1\n"
    )

    fresh = Settings(_env_file=env_file)

    assert fresh.openai_api_key is None
    monkeypatch.setattr(settings, "openai_api_key", fresh.openai_api_key)
    assert AIService().client is None  # demo mode stays on


@pytest.mark.parametrize(
    ("effort", "quiz", "ds_10", "grading_1"),
    [
        ("", 6_000, 8_000, 4_000),
        ("low", 6_000, 8_000, 4_000),
        ("medium", 9_000, 12_000, 6_000),
        ("high", 12_000, 16_000, 8_000),
        ("xhigh", 18_000, 24_000, 12_000),
        ("max", 18_000, 24_000, 12_000),
    ],
)
def test_completion_budgets_scale_with_effort(
    monkeypatch: pytest.MonkeyPatch, effort: str, quiz: int, ds_10: int, grading_1: int
) -> None:
    from app.services import ai_service

    monkeypatch.setattr(settings, "openai_reasoning_effort", effort)
    assert ai_service._completion_budget(ai_service.QUIZ_MAX_TOKENS) == quiz
    assert ai_service._ds_blanc_budget(10) == ds_10
    assert ai_service._grading_budget(1) == grading_1


def test_budgets_scale_with_item_count(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.services import ai_service

    monkeypatch.setattr(settings, "openai_reasoning_effort", "low")
    assert ai_service._ds_blanc_budget(1) == 4_000  # floor
    assert ai_service._ds_blanc_budget(20) == 14_000
    assert ai_service._grading_budget(20) == 9_000


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("low", "low"),
        (" HIGH ", "high"),
        ("XHigh", "xhigh"),
        ("none", "none"),
        ("", ""),
        ("turbo", "low"),
        ("minimal", "low"),
    ],
)
def test_reasoning_effort_is_normalized(raw: str, expected: str) -> None:
    from app.config import Settings

    assert Settings(_env_file=None, openai_reasoning_effort=raw).openai_reasoning_effort == expected


def _walk_schema(node, path="$"):
    """Yield (path, object-schema) for every object node in a JSON schema."""
    if isinstance(node, dict):
        if node.get("type") == "object":
            yield path, node
        for key, value in node.items():
            yield from _walk_schema(value, f"{path}.{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from _walk_schema(value, f"{path}[{index}]")


def _all_keys(node):
    if isinstance(node, dict):
        for key, value in node.items():
            yield key
            yield from _all_keys(value)
    elif isinstance(node, list):
        for value in node:
            yield from _all_keys(value)


@pytest.mark.parametrize("schema_name", ["quiz", "ds_blanc", "ds_grading"])
def test_json_schemas_satisfy_openai_strict_mode(schema_name: str) -> None:
    """Offline guard for OpenAI strict Structured Outputs requirements."""
    from app.services import ai_service

    builders = {
        "quiz": lambda: ai_service._quiz_json_schema(3),
        "ds_blanc": lambda: ai_service._ds_blanc_json_schema(4),
        "ds_grading": lambda: ai_service._ds_open_grading_json_schema(2),
    }
    schema = builders[schema_name]()
    # The schema may be wrapped as {"name", "schema", "strict"}.
    root = schema.get("schema", schema) if isinstance(schema, dict) else schema

    assert root["type"] == "object"
    objects = list(_walk_schema(root))
    assert objects
    for path, obj in objects:
        assert obj.get("additionalProperties") is False, path
        assert sorted(obj.get("required", [])) == sorted(obj.get("properties", {})), path
    forbidden = {"allOf", "not", "if", "then", "else", "patternProperties"}
    assert not forbidden & set(_all_keys(root))
