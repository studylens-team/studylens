"""End-to-end backend contracts for persisted DS Blanc exam attempts."""

from __future__ import annotations

from app.models import DSBlancAttempt, GeneratedDSBlanc, Module
from app.services.ai_service import AIAuthError
from forge_tests.support import create_module, upload_pdf


def _exam_payload(module_id: int | None = None) -> dict:
    return {
        "mode": "generated",
        "sources": [{"document": "sample.pdf", "page": 1}],
        "exam": {
            "title": "Maxwell equations DS Blanc",
            "duration_minutes": 30,
            "difficulty": "medium",
            "instructions": "Answer both exercises and show your reasoning.",
            "questions": [
                {
                    "question": "Which option describes a transverse vacuum wave?",
                    "answer_type": "choice",
                    "options": ["E and B are transverse", "E is longitudinal", "B is longitudinal", "Both are parallel"],
                    "correct_answer": "E and B are transverse",
                    "explanation": "The fields are perpendicular to the propagation direction.",
                    "expected_answer": "Both E and B are perpendicular to the propagation direction.",
                    "points": 2,
                    "rubric": [{"criterion": "Selects the transverse-field relation", "points": 2}],
                    "concepts": ["electromagnetic waves", "transversality"],
                    "source": {"document": "sample.pdf", "page": 1},
                },
                {
                    "question": "Derive the magnetic-field amplitude from the electric-field amplitude.",
                    "answer_type": "open",
                    "options": [],
                    "correct_answer": "",
                    "explanation": "Use the vacuum plane-wave relation.",
                    "expected_answer": "For a plane wave in vacuum, E0 = c B0, so B0 = E0/c. The vectors E, B, and propagation direction are mutually perpendicular.",
                    "points": 4,
                    "rubric": [
                        {"criterion": "States E0 = c B0", "points": 2},
                        {"criterion": "Rearranges to B0 = E0/c", "points": 1},
                        {"criterion": "Identifies the field orientation", "points": 1},
                    ],
                    "concepts": ["plane waves", "wave speed"],
                    "source": {"document": "sample.pdf", "page": 1},
                },
            ],
        },
    }


def _create_module_with_pdf(client, headers: dict[str, str]) -> dict:
    module = create_module(client, headers, title="DS Blanc test module")
    uploaded = upload_pdf(client, headers, module["id"])
    assert uploaded.status_code == 200, uploaded.text
    return module


def _generate(client, headers, module, monkeypatch, payload=None):
    value = payload or _exam_payload()
    monkeypatch.setattr(
        "app.services.ai_service.AIService.generate_ds_blanc",
        lambda self, *args, **kwargs: value,
    )
    return client.post(
        f"/api/modules/{module['id']}/exams/generate/",
        json={"difficulty": "medium", "duration_minutes": 30, "num_questions": 2},
        headers=headers,
    )


def test_ds_blanc_hides_correction_until_submission_then_persists_scores_and_profile(
    client, headers, monkeypatch, db_session
) -> None:
    module = _create_module_with_pdf(client, headers)
    generated = _generate(client, headers, module, monkeypatch)

    assert generated.status_code == 200, generated.text
    body = generated.json()
    exam_id = body["exam_id"]
    assert body["mode"] == "generated"
    assert len(body["exam"]["questions"]) == 2
    public_json = generated.text
    for secret in ("correct_answer", "expected_answer", "rubric", "E0 = c B0"):
        assert secret not in public_json

    exam_row = db_session.query(GeneratedDSBlanc).filter_by(id=exam_id).one()
    assert len(exam_row.answer_key_json) == 2
    assert "expected_answer" not in str(exam_row.questions_json)

    fetched = client.get(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}", headers=headers
    )
    assert fetched.status_code == 200
    assert "expected_answer" not in fetched.text
    never_submitted = client.get(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/latest/",
        headers=headers,
    )
    assert never_submitted.status_code == 204 and never_submitted.content == b""
    assert client.get(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id + 999}/attempts/latest/",
        headers=headers,
    ).status_code == 404  # an exam that does not exist is still an error

    monkeypatch.setattr(
        "app.services.ai_service.AIService.grade_ds_open_answers",
        lambda self, exercises: {
            1: {
                "earned_points": 3,
                "confidence": 0.96,
                "needs_manual_review": False,
                "correct_elements": ["States E0 = c B0", "Derives B0 = E0/c"],
                "missing_elements": ["Field orientation"],
                "explanation": "The relation is correct; state the vector orientation more clearly.",
                "weak_concepts": ["wave speed"],
                "recommended_activities": ["Review plane-wave field orientation."],
            }
        },
    )
    assert client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/sessions/", headers=headers
    ).status_code == 200
    answers = [
        {"exercise_index": 0, "answer": "E and B are transverse"},
        {"exercise_index": 1, "answer": "In vacuum E0=cB0, therefore B0=E0/c. The fields are perpendicular."},
    ]
    submitted = client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/",
        json={"answers": answers},
        headers=headers,
    )
    assert submitted.status_code == 200, submitted.text
    result = submitted.json()
    assert result["status"] == "graded"
    assert result["manual_review_required"] is False
    assert result["score"] == 5
    assert result["possible_points"] == 6
    assert result["percentage"] == 83.33
    # CHANGED (P0): XP scales with score: round(5 * 83.33 / 100) == 4 (was flat 5).
    assert result["xp"] == 4
    assert result["attempt_kind"] == "official"
    assert result["counts_toward_progress"] is True
    assert result["is_late"] is False
    assert result["answers"] == answers
    assert result["results"][0]["earned_points"] == 2
    assert result["results"][1]["earned_points"] == 3
    assert result["results"][1]["expected_answer"].startswith("For a plane wave")
    assert result["results"][1]["rubric"][0]["points"] == 2
    assert result["results"][1]["source"] == {"document": "sample.pdf", "page": 1}
    assert result["results"][1]["weak_concepts"] == ["wave speed"]

    db_session.expire_all()
    attempt = db_session.query(DSBlancAttempt).filter_by(exam_id=exam_id).one()
    assert attempt.score == 5
    assert attempt.xp == 4
    module_row = db_session.query(Module).filter_by(id=module["id"]).one()
    assert module_row.mastery_score == 0.8333

    progress = client.get(f"/api/modules/{module['id']}/progress/", headers=headers).json()
    assert progress["ds_blanc_exams"] == 1
    assert progress["ds_blanc_attempts"] == 1
    assert progress["best_ds_blanc_percentage"] == 83.33
    assert progress["best_percentage"] == 83.33

    xp = client.get(f"/api/modules/{module['id']}/xp/", headers=headers).json()
    assert xp["ds_blanc_xp"] == 4
    assert xp["total_xp"] == 4
    assert xp["first_ds_blanc_completed"] is True

    latest = client.get(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/latest/",
        headers=headers,
    )
    assert latest.status_code == 200
    assert latest.json()["answers"] == answers
    assert latest.json()["results"][1]["expected_answer"]

    # The sitting is closed: a retake needs a fresh session and is only practice.
    assert client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/",
        json={"answers": answers},
        headers=headers,
    ).status_code == 409
    client.post(f"/api/modules/{module['id']}/ds-blancs/{exam_id}/sessions/", headers=headers)
    repeated = client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/",
        json={"answers": answers},
        headers=headers,
    )
    assert repeated.status_code == 200
    assert repeated.json()["xp"] == 0
    assert repeated.json()["attempt_kind"] == "practice"
    assert db_session.query(DSBlancAttempt).filter_by(exam_id=exam_id).count() == 2
    assert client.get(f"/api/modules/{module['id']}/xp/", headers=headers).json()["total_xp"] == 4


def test_ds_blanc_submission_requires_exactly_one_answer_per_exercise(
    client, headers, monkeypatch, db_session
) -> None:
    module = _create_module_with_pdf(client, headers)
    generated = _generate(client, headers, module, monkeypatch)
    exam_id = generated.json()["exam_id"]

    response = client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/",
        json={"answers": [{"exercise_index": 0, "answer": "one"}, {"exercise_index": 0, "answer": "duplicate"}]},
        headers=headers,
    )
    assert response.status_code == 400
    assert db_session.query(DSBlancAttempt).filter_by(exam_id=exam_id).count() == 0


def test_ds_blanc_unreliable_open_correction_requests_manual_review_without_score(
    client, headers, monkeypatch
) -> None:
    module = _create_module_with_pdf(client, headers)
    generated = _generate(client, headers, module, monkeypatch)
    exam_id = generated.json()["exam_id"]
    client.post(f"/api/modules/{module['id']}/ds-blancs/{exam_id}/sessions/", headers=headers)
    monkeypatch.setattr(
        "app.services.ai_service.AIService.grade_ds_open_answers",
        lambda self, exercises: (_ for _ in ()).throw(AIAuthError("grader unavailable")),
    )

    response = client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/",
        json={"answers": [{"exercise_index": 0, "answer": "E and B are transverse"}, {"exercise_index": 1, "answer": "A complete attempt with reasoning."}]},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["status"] == "manual_review"
    assert result["manual_review_required"] is True
    assert result["score"] is None
    assert result["percentage"] is None
    assert result["results"][0]["status"] == "graded"
    assert result["results"][1]["status"] == "manual_review"
    assert "Manual review" in result["results"][1]["explanation"]


def _submit_with_grader(client, headers, module, exam_id, monkeypatch, evaluation):
    client.post(f"/api/modules/{module['id']}/ds-blancs/{exam_id}/sessions/", headers=headers)
    monkeypatch.setattr(
        "app.services.ai_service.AIService.grade_ds_open_answers",
        lambda self, exercises: {1: evaluation},
    )
    response = client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/",
        json={"answers": [
            {"exercise_index": 0, "answer": "E and B are transverse"},
            {"exercise_index": 1, "answer": "B0 = E0/c."},
        ]},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def _evaluation(**changes):
    evaluation = {
        "earned_points": 4,
        "confidence": 0.95,
        "needs_manual_review": False,
        "correct_elements": [],
        "missing_elements": [],
        "explanation": "ok",
        "weak_concepts": [],
        "recommended_activities": [],
    }
    evaluation.update(changes)
    return evaluation


def test_a_low_confidence_correction_is_sent_to_manual_review_not_scored(
    client, headers, monkeypatch
) -> None:
    module = _create_module_with_pdf(client, headers)
    exam_id = _generate(client, headers, module, monkeypatch).json()["exam_id"]
    result = _submit_with_grader(client, headers, module, exam_id, monkeypatch, _evaluation(confidence=0.5))
    assert result["status"] == "manual_review"
    assert result["score"] is None
    assert result["results"][1]["status"] == "manual_review"
    assert "not confident enough" in result["results"][1]["explanation"]


def test_a_correction_that_asks_for_review_is_not_scored_even_when_confident(
    client, headers, monkeypatch
) -> None:
    module = _create_module_with_pdf(client, headers)
    exam_id = _generate(client, headers, module, monkeypatch).json()["exam_id"]
    result = _submit_with_grader(
        client, headers, module, exam_id, monkeypatch, _evaluation(needs_manual_review=True)
    )
    assert result["results"][1]["status"] == "manual_review"
    assert result["score"] is None


def test_the_list_shows_only_the_students_own_exams_newest_first_without_answers(
    client, headers, monkeypatch
) -> None:
    module = _create_module_with_pdf(client, headers)
    first = _generate(client, headers, module, monkeypatch).json()["exam_id"]
    second = _generate(client, headers, module, monkeypatch).json()["exam_id"]
    listed = client.get(f"/api/modules/{module['id']}/ds-blancs/", headers=headers)
    assert listed.status_code == 200
    assert [item["exam_id"] for item in listed.json()] == [second, first]
    for secret in ("correct_answer", "expected_answer", "rubric", "E0 = c B0"):
        assert secret not in listed.text

    stranger = {"X-User-Id": "test-user-someone-else"}
    assert client.get(f"/api/modules/{module['id']}/ds-blancs/", headers=stranger).status_code == 404
    assert client.get(
        f"/api/modules/{module['id']}/ds-blancs/{first}", headers=stranger
    ).status_code == 404
