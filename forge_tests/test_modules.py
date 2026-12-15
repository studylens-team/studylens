"""Functional API regressions, running against the hermetic scratch storage."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pytest

from app.services.ai_service import (
    AIAuthError,
    AIInvalidResponseError,
    AINetworkError,
    AIRateLimitError,
    AIService,
    AITimeoutError,
)
from forge_tests.support import create_module, upload_pdf


def test_health(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_module_crud_flow(client, headers: dict[str, str]) -> None:
    create_response = client.post(
        "/api/modules/",
        json={"title": "C Programming", "description": "Intro C course"},
        headers=headers,
    )
    assert create_response.status_code == 200
    module_id = create_response.json()["id"]

    list_response = client.get("/api/modules/", headers=headers)
    assert list_response.status_code == 200
    assert any(module["id"] == module_id for module in list_response.json())

    update_response = client.patch(
        f"/api/modules/{module_id}",
        json={"title": "C Programming II"},
        headers=headers,
    )
    assert update_response.status_code == 200
    assert update_response.json()["title"] == "C Programming II"

    delete_response = client.delete(f"/api/modules/{module_id}", headers=headers)
    assert delete_response.status_code == 204

    get_after_delete = client.get(f"/api/modules/{module_id}", headers=headers)
    assert get_after_delete.status_code == 404


def test_module_quiz_generation_with_uploaded_pdf(client, headers: dict[str, str]) -> None:
    module = create_module(client, headers, title="C Programming")

    upload_response = upload_pdf(client, headers, module["id"])
    assert upload_response.status_code == 200
    assert upload_response.json()["status"] == "processed"

    quiz_response = client.post(
        f"/api/modules/{module['id']}/quizzes/",
        headers=headers,
    )
    assert quiz_response.status_code == 200
    quiz_body = quiz_response.json()
    assert quiz_body["mode"] == "demo"
    assert isinstance(quiz_body["questions"], list)
    assert quiz_body["sources"][0]["document"] == "sample.pdf"
    assert quiz_body["sources"][0]["page"] == 1

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def test_non_pdf_upload_is_rejected(client, headers: dict[str, str]) -> None:
    module = create_module(client, headers, title="Algorithms")

    upload_response = client.post(
        f"/api/modules/{module['id']}/documents/",
        files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
        headers=headers,
    )
    assert upload_response.status_code == 400
    assert upload_response.json()["detail"] == "Only PDF files are supported"

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def test_uploaded_pdf_generates_source_grounded_summary(client, headers: dict[str, str]) -> None:
    module = create_module(client, headers, title="C Programming")

    upload_response = upload_pdf(client, headers, module["id"])
    assert upload_response.status_code == 200
    assert upload_response.json()["status"] == "processed"

    summary_response = client.post(
        f"/api/modules/{module['id']}/summaries/",
        headers=headers,
    )
    assert summary_response.status_code == 200
    summary_body = summary_response.json()
    assert summary_body["mode"] == "demo"
    assert len(summary_body["sources"]) > 0
    assert summary_body["sources"][0]["page"] >= 1

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def _mark_quiz_generated(db_session, quiz_id: int) -> None:
    """The offline test provider yields demo quizzes; promote one to a real quiz."""
    from app.models import Quiz

    quiz = db_session.query(Quiz).filter_by(id=quiz_id).one()
    quiz.mode = "generated"
    db_session.commit()


def test_quiz_answer_submission_success(client, headers: dict[str, str]) -> None:
    module = create_module(client, headers, title="Data Structures")
    assert upload_pdf(client, headers, module["id"]).status_code == 200

    quiz_response = client.post(
        f"/api/modules/{module['id']}/quizzes/",
        headers=headers,
    )
    assert quiz_response.status_code == 200
    quiz_body = quiz_response.json()
    quiz_id = quiz_body["quiz_id"]
    assert quiz_body["mode"] == "demo"
    assert len(quiz_body["questions"]) == 1

    submit_response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz_id}/attempts/",
        json={"answers": [{"question_index": 0, "chosen_answer": "A"}]},
        headers=headers,
    )
    assert submit_response.status_code == 200
    attempt_body = submit_response.json()
    assert attempt_body["quiz_id"] == quiz_id
    assert attempt_body["score"] == 1
    assert attempt_body["total"] == 1
    assert attempt_body["percentage"] == 100.0
    assert attempt_body["results"][0]["is_correct"] is True
    assert attempt_body["results"][0]["correct_answer"] == "A"

    submit_wrong_response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz_id}/attempts/",
        json={"answers": [{"question_index": 0, "chosen_answer": "B"}]},
        headers=headers,
    )
    assert submit_wrong_response.status_code == 200
    wrong_body = submit_wrong_response.json()
    assert wrong_body["score"] == 0
    assert wrong_body["total"] == 1
    assert wrong_body["percentage"] == 0.0
    assert wrong_body["results"][0]["is_correct"] is False
    assert wrong_body["results"][0]["chosen_answer"] == "B"
    assert wrong_body["results"][0]["correct_answer"] == "A"

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def test_module_progress_reflects_quiz_attempts(client, headers: dict[str, str], db_session) -> None:
    module = create_module(client, headers, title="Thermodynamics")
    assert upload_pdf(client, headers, module["id"]).status_code == 200

    quiz_response = client.post(
        f"/api/modules/{module['id']}/quizzes/",
        headers=headers,
    )
    assert quiz_response.status_code == 200
    quiz_id = quiz_response.json()["quiz_id"]
    _mark_quiz_generated(db_session, quiz_id)

    submit_response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz_id}/attempts/",
        json={"answers": [{"question_index": 0, "chosen_answer": "A"}]},
        headers=headers,
    )
    assert submit_response.status_code == 200

    submit_wrong_response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz_id}/attempts/",
        json={"answers": [{"question_index": 0, "chosen_answer": "B"}]},
        headers=headers,
    )
    assert submit_wrong_response.status_code == 200

    progress_response = client.get(
        f"/api/modules/{module['id']}/progress/",
        headers=headers,
    )
    assert progress_response.status_code == 200
    progress_body = progress_response.json()
    assert progress_body["module_id"] == module["id"]
    assert progress_body["quizzes"] == 1
    assert progress_body["attempts"] == 2
    assert progress_body["best_percentage"] == 100.0
    assert progress_body["official_attempts"] == 1
    assert progress_body["practice_attempts"] == 1
    # CHANGED (P0): only the official first attempt counts toward statistics.
    assert progress_body["average_percentage"] == 100.0

    module_response = client.get(f"/api/modules/{module['id']}", headers=headers)
    assert module_response.status_code == 200
    assert module_response.json()["mastery_score"] == 1.0

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def test_module_ds_blanc_generation_with_uploaded_pdf(client, headers: dict[str, str]) -> None:
    module = create_module(client, headers, title="Thermodynamics")

    upload_response = upload_pdf(client, headers, module["id"])
    assert upload_response.status_code == 200

    generate_response = client.post(
        f"/api/modules/{module['id']}/exams/generate/",
        json={"difficulty": "hard", "duration_minutes": 45, "num_questions": 5, "topics": "entropy"},
        headers=headers,
    )
    assert generate_response.status_code == 200
    ds_body = generate_response.json()
    assert ds_body["mode"] == "demo"
    assert ds_body["exam"]["difficulty"] == "hard"
    assert ds_body["exam"]["duration_minutes"] == 45
    assert len(ds_body["exam"]["questions"]) == 5
    assert ds_body["exam"]["questions"][0]["question"]
    assert ds_body["exam"]["title"].startswith("[Demo Mode]")
    assert len(ds_body["sources"]) > 0

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


@pytest.mark.parametrize(
    ("error_class", "expected_status"),
    [
        (AIRateLimitError, 429),
        (AITimeoutError, 504),
        (AINetworkError, 502),
        (AIAuthError, 503),
        (AIInvalidResponseError, 502),
    ],
)
def test_ai_provider_errors_return_meaningful_http_status(
    client,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    error_class: type[Exception],
    expected_status: int,
) -> None:
    module = create_module(client, headers, title="AI error handling")
    assert upload_pdf(client, headers, module["id"]).status_code == 200

    def raise_ai_error(self, module, chunks):
        raise error_class("AI provider failure detail")

    monkeypatch.setattr(AIService, "generate_summary", raise_ai_error)

    response = client.post(
        f"/api/modules/{module['id']}/summaries/",
        headers=headers,
    )
    assert response.status_code == expected_status
    assert response.json()["detail"] == "AI provider failure detail"

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def test_module_exam_crud_and_study_plan_generation(client, headers: dict[str, str]) -> None:
    module = create_module(client, headers, title="Thermodynamics")
    exam_date = (date.today() + timedelta(days=30)).isoformat()

    create_exam_response = client.post(
        f"/api/modules/{module['id']}/exams/",
        json={"title": "Final exam", "exam_date": exam_date, "notes": ""},
        headers=headers,
    )
    assert create_exam_response.status_code == 200
    exam_body = create_exam_response.json()
    assert exam_body["module_id"] == module["id"]
    assert exam_body["title"] == "Final exam"

    list_exams_response = client.get(
        f"/api/modules/{module['id']}/exams/",
        headers=headers,
    )
    assert list_exams_response.status_code == 200
    assert len(list_exams_response.json()) == 1

    delete_exam_response = client.delete(
        f"/api/modules/{module['id']}/exams/{exam_body['id']}",
        headers=headers,
    )
    assert delete_exam_response.status_code == 204

    plan_response = client.post(
        f"/api/modules/{module['id']}/study-plan/",
        json={"exam_date": exam_date, "available_hours": 3.0, "weak_topics": "entropy"},
        headers=headers,
    )
    assert plan_response.status_code == 200
    plan_body = plan_response.json()
    assert plan_body["module_id"] == module["id"]
    assert plan_body["exam_date"] == exam_date
    assert len(plan_body["sessions"]) > 0
    assert plan_body["total_hours"] > 0

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def test_module_xp_and_badges_reflect_quiz_attempts(client, headers: dict[str, str], db_session) -> None:
    module = create_module(client, headers, title="Thermodynamics")
    assert upload_pdf(client, headers, module["id"]).status_code == 200

    quiz_response = client.post(
        f"/api/modules/{module['id']}/quizzes/",
        headers=headers,
    )
    assert quiz_response.status_code == 200
    quiz_id = quiz_response.json()["quiz_id"]
    _mark_quiz_generated(db_session, quiz_id)

    submit_response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz_id}/attempts/",
        json={"answers": [{"question_index": 0, "chosen_answer": "A"}]},
        headers=headers,
    )
    assert submit_response.status_code == 200
    submit_body = submit_response.json()
    assert submit_body["xp"] > 0

    xp_response = client.get(
        f"/api/modules/{module['id']}/xp/",
        headers=headers,
    )
    assert xp_response.status_code == 200
    xp_body = xp_response.json()
    assert xp_body["module_id"] == module["id"]
    assert xp_body["total_xp"] > 0
    assert xp_body["level"] >= 1
    assert "first_quiz_completed" in xp_body["badges"]
    assert "perfect_score" in xp_body["badges"]

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


def test_module_attempts_list_reflects_submissions(client, headers: dict[str, str]) -> None:
    module = create_module(client, headers, title="Signals and Systems")
    assert upload_pdf(client, headers, module["id"]).status_code == 200

    quiz_response = client.post(
        f"/api/modules/{module['id']}/quizzes/",
        headers=headers,
    )
    assert quiz_response.status_code == 200
    quiz_id = quiz_response.json()["quiz_id"]

    submit_response = client.post(
        f"/api/modules/{module['id']}/quizzes/{quiz_id}/attempts/",
        json={"answers": [{"question_index": 0, "chosen_answer": "A"}]},
        headers=headers,
    )
    assert submit_response.status_code == 200

    attempts_response = client.get(
        f"/api/modules/{module['id']}/attempts/",
        headers=headers,
    )
    assert attempts_response.status_code == 200
    attempts_body = attempts_response.json()
    assert len(attempts_body) == 1
    assert attempts_body[0]["module_id"] == module["id"]
    assert attempts_body[0]["score"] == 1

    delete_response = client.delete(f"/api/modules/{module['id']}", headers=headers)
    assert delete_response.status_code == 204


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
def test_module_and_exam_titles_must_be_real(client, headers: dict[str, str], title: str) -> None:
    assert client.post("/api/modules/", json={"title": title}, headers=headers).status_code == 422
    module_id = client.post("/api/modules/", json={"title": "Algebra"}, headers=headers).json()["id"]
    assert client.patch(f"/api/modules/{module_id}", json={"title": title}, headers=headers).status_code == 422
    exam = {"title": title, "exam_date": (date.today() + timedelta(days=10)).isoformat()}
    assert client.post(f"/api/modules/{module_id}/exams/", json=exam, headers=headers).status_code == 422


def test_titles_are_trimmed(client, headers: dict[str, str]) -> None:
    response = client.post("/api/modules/", json={"title": "  Algebra  "}, headers=headers)
    assert response.status_code == 200
    assert response.json()["title"] == "Algebra"


@pytest.mark.parametrize("field", ["description", "professor_instructions", "important_topics", "excluded_topics"])
def test_module_text_fields_have_a_length_cap(client, headers: dict[str, str], field: str) -> None:
    from app.schemas import TEXT_MAX

    too_long = {"title": "Algebra", field: "x" * (TEXT_MAX + 1)}
    assert client.post("/api/modules/", json=too_long, headers=headers).status_code == 422
    at_cap = {"title": "Algebra", field: "x" * TEXT_MAX}
    module = client.post("/api/modules/", json=at_cap, headers=headers)
    assert module.status_code == 200
    patch = {field: "x" * (TEXT_MAX + 1)}
    assert client.patch(f"/api/modules/{module.json()['id']}", json=patch, headers=headers).status_code == 422
