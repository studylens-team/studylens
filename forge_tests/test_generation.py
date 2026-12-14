"""Generation guardrails: empty sources and DS Blanc request bounds."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.models import Document, Quiz
from app.services.ai_service import AIService
from forge_tests.support import blank_pdf_bytes, create_module, files_under, upload_pdf


GENERATION_TARGETS = [
    ("summaries", None),
    ("quizzes", None),
    ("exams/generate", {"difficulty": "medium", "duration_minutes": 60, "num_questions": 5}),
]


@pytest.fixture
def module_with_source(client, headers: dict[str, str]) -> dict:
    module = create_module(client, headers, title="Generation source")
    upload = upload_pdf(client, headers, module["id"])
    assert upload.status_code == 200, upload.text
    return module


@pytest.mark.parametrize(("endpoint", "payload"), GENERATION_TARGETS)
def test_generation_without_sources_is_rejected(
    client,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    db_session,
    endpoint: str,
    payload: dict | None,
) -> None:
    module = create_module(client, headers, title="Empty source module")

    def fail_if_called(*args, **kwargs):
        raise AssertionError("AI provider must not be called when the module has no sources")

    monkeypatch.setattr(AIService, "_chat", fail_if_called)

    url = f"/api/modules/{module['id']}/{endpoint}/"
    response = client.post(url, json=payload, headers=headers) if payload else client.post(url, headers=headers)

    assert response.status_code in (400, 409, 422), response.text
    if endpoint == "quizzes":
        assert db_session.query(Quiz).filter(Quiz.module_id == module["id"]).count() == 0


def test_pdf_without_extractable_text_is_not_treated_as_generated_source(
    client,
    headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    db_session,
    upload_root: Path,
) -> None:
    module = create_module(client, headers, title="Blank PDF module")
    upload = upload_pdf(
        client,
        headers,
        module["id"],
        filename="blank.pdf",
        content=blank_pdf_bytes(),
    )

    # Rejecting a PDF with no extractable text is also acceptable; it must not
    # become a source. If accepted, generation must stay explicit demo or be
    # rejected, never silently claim generated output.
    assert upload.status_code < 500, upload.text
    if upload.status_code >= 400:
        assert upload.status_code in (400, 422)
        assert client.get(f"/api/modules/{module['id']}/documents/", headers=headers).json() == []
        assert db_session.query(Document).count() == 0
        assert files_under(upload_root) == []
        return

    def fail_if_called(*args, **kwargs):
        raise AssertionError("AI provider must not be called without usable source chunks")

    monkeypatch.setattr(AIService, "_chat", fail_if_called)

    response = client.post(f"/api/modules/{module['id']}/summaries/", headers=headers)
    assert response.status_code < 500, response.text
    if response.status_code >= 400:
        assert response.status_code in (400, 409, 422)
        return
    body = response.json()
    assert body["mode"] == "demo"
    assert body["sources"] == []


@pytest.mark.parametrize(
    "payload",
    [
        {"difficulty": "medium", "duration_minutes": 60, "num_questions": 0},
        {"difficulty": "medium", "duration_minutes": 60, "num_questions": -1},
        {"difficulty": "medium", "duration_minutes": 60, "num_questions": 11},
        {"difficulty": "medium", "duration_minutes": 60, "num_questions": 100},
        {"difficulty": "medium", "duration_minutes": 0, "num_questions": 5},
        {"difficulty": "medium", "duration_minutes": -1, "num_questions": 5},
        {"difficulty": "medium", "duration_minutes": 301, "num_questions": 5},
    ],
)
def test_ds_generation_rejects_out_of_bounds_requests(
    client,
    headers: dict[str, str],
    module_with_source: dict,
    payload: dict,
) -> None:
    response = client.post(
        f"/api/modules/{module_with_source['id']}/exams/generate/",
        json=payload,
        headers=headers,
    )

    assert response.status_code in (400, 422), response.text
    assert "exam" not in response.json()


@pytest.mark.parametrize(
    "payload",
    [
        {"difficulty": "easy", "duration_minutes": 1, "num_questions": 1},
        {"difficulty": "hard", "duration_minutes": 300, "num_questions": 10},
    ],
)
def test_ds_generation_accepts_boundary_values(
    client,
    headers: dict[str, str],
    module_with_source: dict,
    payload: dict,
) -> None:
    response = client.post(
        f"/api/modules/{module_with_source['id']}/exams/generate/",
        json=payload,
        headers=headers,
    )

    assert response.status_code == 200, response.text
    exam = response.json()["exam"]
    assert exam["difficulty"] == payload["difficulty"]
    assert exam["duration_minutes"] == payload["duration_minutes"]
    assert len(exam["questions"]) == payload["num_questions"]


@pytest.mark.parametrize("difficulty", ["", "   "])
def test_ds_generation_rejects_blank_difficulty(
    client,
    headers: dict[str, str],
    module_with_source: dict,
    difficulty: str,
) -> None:
    response = client.post(
        f"/api/modules/{module_with_source['id']}/exams/generate/",
        json={"difficulty": difficulty, "duration_minutes": 60, "num_questions": 5},
        headers=headers,
    )

    assert response.status_code in (400, 422)
