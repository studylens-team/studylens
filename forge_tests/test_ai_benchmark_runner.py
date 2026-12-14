"""Offline checks for the low-quota AI benchmark harness."""

from __future__ import annotations

import json

from app.services import ai_service
from forge_scripts import benchmark_ai_models


def _question(**overrides):
    question = {
        "question": "What propagates in an electromagnetic wave?",
        "options": ["Electric and magnetic fields", "Only sound pressure"],
        "correct_answer": "Electric and magnetic fields",
        "source": {"document": "course.pdf", "page": 1},
    }
    question.update(overrides)
    return question


def test_benchmark_assessment_requires_exact_count_and_valid_source_refs() -> None:
    result = benchmark_ai_models.assess_questions(
        [_question() for _ in range(5)],
        expected_count=5,
        source_filename="course.pdf",
        source_pages={1, 2},
    )

    assert result["complete"] is True
    assert result["semantic_grounding_review_required"] is True


def test_benchmark_assessment_rejects_bad_option_answer_and_page() -> None:
    result = benchmark_ai_models.assess_questions(
        [
            _question(
                options=["Same", "same"],
                correct_answer="not an option",
                source={"document": "course.pdf", "page": 99},
            )
        ],
        expected_count=1,
        source_filename="course.pdf",
        source_pages={1, 2},
    )

    assert result["complete"] is False
    assert result["items"][0]["has_options"] is False
    assert result["items"][0]["answer_is_option"] is False
    assert result["items"][0]["source_reference_valid"] is False


def test_benchmark_assessment_rejects_demo_mode_and_fallback_citations() -> None:
    demo_result = benchmark_ai_models.assess_questions(
        [_question() for _ in range(2)],
        expected_count=2,
        source_filename="course.pdf",
        source_pages={1, 2},
        mode="demo",
        citation_fallback_count=0,
    )
    assert demo_result["mode_ok"] is False
    assert demo_result["complete"] is False

    fallback_result = benchmark_ai_models.assess_questions(
        [_question() for _ in range(5)],
        expected_count=5,
        source_filename="course.pdf",
        source_pages={1, 2},
        mode="generated",
        citation_fallback_count=1,
    )
    assert fallback_result["citations_model_provided"] is False
    assert fallback_result["complete"] is False


def test_benchmark_default_is_dry_run_and_makes_no_provider_call(
    monkeypatch, capsys
) -> None:
    monkeypatch.setattr(benchmark_ai_models.sys, "argv", ["benchmark_ai_models.py"])
    monkeypatch.setattr(ai_service.settings, "openai_api_key", None)

    assert benchmark_ai_models.main() == 0
    report = json.loads(capsys.readouterr().out)
    assert report["mode"] == "dry_run"
    assert report["api_calls"] == 0
    assert report["operations_per_model"] == [
        "QCM (5 questions)",
        "DS Blanc (2 exercises)",
    ]
