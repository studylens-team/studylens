"""P0 assessment integrity: provenance, official-vs-practice, DS deadline."""

from __future__ import annotations

from datetime import timedelta

from app.models import DSBlancAttempt, DSBlancSession, GeneratedDSBlanc, Module, Quiz, QuizAttempt
from app.services import ds_blanc_service
from app.services.quiz_service import save_attempt
from app.schemas import QuizSubmitAnswer
from forge_tests.support import create_module
from forge_tests.test_ds_blanc_experience import _create_module_with_pdf, _exam_payload, _generate

ONE_Q = [{"question": "Q", "options": ["A", "B"], "correct_answer": "A", "explanation": "", "source": None}]
RIGHT = {"answers": [{"question_index": 0, "chosen_answer": "A"}]}
WRONG = {"answers": [{"question_index": 0, "chosen_answer": "B"}]}


def _quiz(db, module_id, user_id, mode="generated"):
    quiz = Quiz(module_id=module_id, user_id=user_id, questions_json=ONE_Q, mode=mode)
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return quiz


def _submit_quiz(client, headers, module_id, quiz_id, body):
    r = client.post(f"/api/modules/{module_id}/quizzes/{quiz_id}/attempts/", json=body, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_save_quiz_persists_mode_from_payload(client, headers, db_session, unique_user_id) -> None:
    from app.services.quiz_service import save_quiz

    module = create_module(client, headers)
    assert save_quiz(db_session, module["id"], unique_user_id, {"questions": [], "mode": "generated"}).mode == "generated"
    assert save_quiz(db_session, module["id"], unique_user_id, {"questions": []}).mode == "demo"


def test_demo_quiz_attempt_counts_for_nothing(client, headers, db_session, unique_user_id) -> None:
    module = create_module(client, headers)
    quiz = _quiz(db_session, module["id"], unique_user_id, mode="demo")
    body = _submit_quiz(client, headers, module["id"], quiz.id, RIGHT)
    assert body["attempt_kind"] == "demo" and body["xp"] == 0 and body["counts_toward_progress"] is False
    assert body["results"][0]["correct_answer"] == "A"  # still graded and shown
    xp = client.get(f"/api/modules/{module['id']}/xp/", headers=headers).json()
    assert xp["total_xp"] == 0 and xp["badges"] == []
    progress = client.get(f"/api/modules/{module['id']}/progress/", headers=headers).json()
    assert progress["attempts"] == 0 and progress["demo_attempts"] == 1 and progress["best_percentage"] == 0.0
    assert client.get(f"/api/modules/{module['id']}", headers=headers).json()["mastery_score"] == 0.0
    listed = client.get(f"/api/modules/{module['id']}/attempts/", headers=headers).json()
    assert listed[0]["attempt_kind"] == "demo" and listed[0]["quiz_mode"] == "demo"


def test_quiz_first_attempt_official_retakes_practice_blank_allowed(client, headers, db_session, unique_user_id) -> None:
    module = create_module(client, headers)
    quiz = _quiz(db_session, module["id"], unique_user_id)
    first = _submit_quiz(client, headers, module["id"], quiz.id, WRONG)  # scores 0, still official
    assert first["attempt_kind"] == "official" and first["counts_toward_progress"] and first["xp"] == 0
    second = _submit_quiz(client, headers, module["id"], quiz.id, RIGHT)
    assert second["attempt_kind"] == "practice" and second["xp"] == 0 and second["percentage"] == 100.0
    assert client.get(f"/api/modules/{module['id']}", headers=headers).json()["mastery_score"] == 0.0
    xp = client.get(f"/api/modules/{module['id']}/xp/", headers=headers).json()
    assert xp["total_xp"] == 0 and "perfect_score" not in xp["badges"]
    assert "first_quiz_completed" in xp["badges"]
    progress = client.get(f"/api/modules/{module['id']}/progress/", headers=headers).json()
    assert (progress["attempts"], progress["official_attempts"], progress["practice_attempts"]) == (2, 1, 1)
    assert progress["best_percentage"] == 0.0


def test_quiz_atomic_claim_only_one_official(client, headers, db_session, unique_user_id) -> None:
    module = create_module(client, headers)
    quiz = _quiz(db_session, module["id"], unique_user_id)
    stale = db_session.get(Quiz, quiz.id)  # both "requests" hold an unclaimed in-memory quiz
    answers = [QuizSubmitAnswer(question_index=0, chosen_answer="A")]
    a = save_attempt(db_session, stale, unique_user_id, 1, 1, 100.0, answers)
    b = save_attempt(db_session, stale, unique_user_id, 1, 1, 100.0, answers)
    assert (a.attempt_kind, b.attempt_kind) == ("official", "practice")
    assert (a.xp, b.xp) == (2, 0)
    assert db_session.query(QuizAttempt).filter_by(attempt_kind="official").count() == 1


def test_legacy_null_mode_quiz_counts_as_non_demo(client, headers, db_session, unique_user_id) -> None:
    module = create_module(client, headers)
    quiz = _quiz(db_session, module["id"], unique_user_id, mode=None)
    assert _submit_quiz(client, headers, module["id"], quiz.id, RIGHT)["attempt_kind"] == "official"
    assert client.get(f"/api/modules/{module['id']}", headers=headers).json()["mastery_score"] == 1.0


# ---------------------------------------------------------------- DS Blanc

def _setup_exam(client, headers, monkeypatch, payload=None, duration=30):
    module = _create_module_with_pdf(client, headers)
    gen = _generate(client, headers, module, monkeypatch, payload)
    assert gen.status_code == 200, gen.text
    return module, gen.json()["exam_id"]


def _grader(monkeypatch, points=3):
    monkeypatch.setattr(
        "app.services.ai_service.AIService.grade_ds_open_answers",
        lambda self, exercises: {
            i["exercise_index"]: {
                "earned_points": points if i["student_answer"] else 0, "confidence": 0.95, "needs_manual_review": False,
                "correct_elements": [], "missing_elements": [], "explanation": "ok",
                "weak_concepts": [], "recommended_activities": [],
            }
            for i in exercises
        },
    )


GOOD = [{"exercise_index": 0, "answer": "E and B are transverse"}, {"exercise_index": 1, "answer": "B0=E0/c"}]
BLANK = [{"exercise_index": 0, "answer": ""}, {"exercise_index": 1, "answer": ""}]


def _start(client, headers, module, exam_id):
    r = client.post(f"/api/modules/{module['id']}/ds-blancs/{exam_id}/sessions/", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def _submit(client, headers, module, exam_id, answers=GOOD):
    return client.post(
        f"/api/modules/{module['id']}/ds-blancs/{exam_id}/attempts/", json={"answers": answers}, headers=headers
    )


def test_ds_submit_without_session_is_409(client, headers, monkeypatch, db_session) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    r = _submit(client, headers, module, exam_id)
    assert r.status_code == 409
    assert r.json()["detail"] == "Start this DS Blanc before submitting it."
    assert db_session.query(DSBlancAttempt).count() == 0


def test_ds_requested_duration_is_stored_not_models(client, headers, monkeypatch, db_session) -> None:
    module = _create_module_with_pdf(client, headers)
    payload = _exam_payload()
    payload["exam"]["duration_minutes"] = 999
    monkeypatch.setattr("app.services.ai_service.AIService.generate_ds_blanc", lambda self, *a, **k: payload)
    r = client.post(
        f"/api/modules/{module['id']}/exams/generate/",
        json={"difficulty": "medium", "duration_minutes": 45, "num_questions": 2},
        headers=headers,
    )
    assert r.json()["exam"]["duration_minutes"] == 45
    assert db_session.query(GeneratedDSBlanc).one().duration_minutes == 45


def test_ds_session_start_resume_and_active(client, headers, monkeypatch) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    url = f"/api/modules/{module['id']}/ds-blancs/{exam_id}/sessions/active/"
    assert client.get(url, headers=headers).json() == {"session": None}
    first = _start(client, headers, module, exam_id)
    assert first["grace_seconds"] == 120 and first["submitted"] is False
    assert 0 < first["seconds_remaining"] <= 30 * 60
    second = _start(client, headers, module, exam_id)
    assert second["session_id"] == first["session_id"] and second["deadline_at"] == first["deadline_at"]
    assert client.get(url, headers=headers).json()["session"]["session_id"] == first["session_id"]


def test_ds_on_time_official_scaled_xp_and_progress(client, headers, monkeypatch, db_session) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    _grader(monkeypatch, points=4)  # 6/6 -> 100%
    session = _start(client, headers, module, exam_id)
    body = _submit(client, headers, module, exam_id).json()
    assert body["attempt_kind"] == "official" and body["counts_toward_progress"] and not body["is_late"]
    assert body["session_id"] == session["session_id"] and body["percentage"] == 100.0
    assert body["xp"] == 5  # base 5 (6 points / 2 = 3 -> min 5) * 100%
    assert db_session.query(GeneratedDSBlanc).one().xp_awarded is True
    assert client.get(f"/api/modules/{module['id']}", headers=headers).json()["mastery_score"] == 1.0
    xp = client.get(f"/api/modules/{module['id']}/xp/", headers=headers).json()
    assert xp["total_xp"] == 5 and "first_ds_blanc_completed" in xp["badges"] and "perfect_score" in xp["badges"]
    active = client.get(f"/api/modules/{module['id']}/ds-blancs/{exam_id}/sessions/active/", headers=headers).json()
    assert active == {"session": None}


def test_ds_blank_answers_allowed_score_zero_and_retake_cannot_improve(client, headers, monkeypatch, db_session) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    _grader(monkeypatch, points=4)
    _start(client, headers, module, exam_id)
    blank = _submit(client, headers, module, exam_id, BLANK)
    assert blank.status_code == 200, blank.text
    b = blank.json()
    assert b["attempt_kind"] == "official" and b["percentage"] == 0.0 and b["xp"] == 0
    assert b["results"][0]["expected_answer"]  # correction is revealed
    _start(client, headers, module, exam_id)
    retake = _submit(client, headers, module, exam_id).json()
    assert retake["attempt_kind"] == "practice" and retake["percentage"] == 100.0 and retake["xp"] == 0
    assert client.get(f"/api/modules/{module['id']}", headers=headers).json()["mastery_score"] == 0.0
    xp = client.get(f"/api/modules/{module['id']}/xp/", headers=headers).json()
    assert xp["total_xp"] == 0 and "perfect_score" not in xp["badges"]
    progress = client.get(f"/api/modules/{module['id']}/progress/", headers=headers).json()
    assert progress["ds_blanc_official_attempts"] == 1 and progress["ds_blanc_practice_attempts"] == 1
    assert progress["best_ds_blanc_percentage"] == 0.0


def test_ds_late_first_is_not_counted_and_blocks_on_time_retake(client, headers, monkeypatch, db_session) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    _grader(monkeypatch, points=4)
    session = _start(client, headers, module, exam_id)
    row = db_session.get(DSBlancSession, session["session_id"])
    row.deadline_at = ds_blanc_service._utcnow() - timedelta(seconds=121)
    db_session.commit()
    late = _submit(client, headers, module, exam_id).json()
    assert late["attempt_kind"] == "late" and late["is_late"] is True
    assert late["counts_toward_progress"] is False and late["xp"] == 0
    assert late["results"][1]["expected_answer"]  # still graded with feedback
    assert client.get(f"/api/modules/{module['id']}", headers=headers).json()["mastery_score"] == 0.0

    _start(client, headers, module, exam_id)  # fresh, on-time sitting
    retake = _submit(client, headers, module, exam_id).json()
    assert retake["attempt_kind"] == "practice" and retake["is_late"] is False and retake["xp"] == 0
    assert client.get(f"/api/modules/{module['id']}/xp/", headers=headers).json()["total_xp"] == 0
    progress = client.get(f"/api/modules/{module['id']}/progress/", headers=headers).json()
    assert progress["ds_blanc_late_attempts"] == 1


def test_ds_within_grace_is_still_official(client, headers, monkeypatch, db_session) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    _grader(monkeypatch)
    session = _start(client, headers, module, exam_id)
    row = db_session.get(DSBlancSession, session["session_id"])
    row.deadline_at = ds_blanc_service._utcnow() - timedelta(seconds=60)
    db_session.commit()
    assert _submit(client, headers, module, exam_id).json()["attempt_kind"] == "official"


def test_ds_manual_review_first_on_time_is_official_without_score(client, headers, monkeypatch) -> None:
    from app.services.ai_service import AIAuthError

    module, exam_id = _setup_exam(client, headers, monkeypatch)
    monkeypatch.setattr(
        "app.services.ai_service.AIService.grade_ds_open_answers",
        lambda self, exercises: (_ for _ in ()).throw(AIAuthError("down")),
    )
    _start(client, headers, module, exam_id)
    body = _submit(client, headers, module, exam_id).json()
    assert body["status"] == "manual_review" and body["attempt_kind"] == "official"
    assert body["xp"] == 0 and body["percentage"] is None
    assert client.get(f"/api/modules/{module['id']}", headers=headers).json()["mastery_score"] == 0.0


def test_ds_demo_exam_never_counts(client, headers, monkeypatch, db_session) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    db_session.query(GeneratedDSBlanc).update({"mode": "demo"})
    db_session.commit()
    _start(client, headers, module, exam_id)
    body = _submit(client, headers, module, exam_id).json()
    assert body["attempt_kind"] == "demo" and body["xp"] == 0 and body["counts_toward_progress"] is False
    assert db_session.query(GeneratedDSBlanc).one().progress_claimed is False


def test_ds_double_submit_same_session_second_is_rejected(client, headers, monkeypatch) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    _grader(monkeypatch)
    _start(client, headers, module, exam_id)
    assert _submit(client, headers, module, exam_id).status_code == 200
    assert _submit(client, headers, module, exam_id).status_code == 409


def test_correction_hidden_before_submission(client, headers, monkeypatch) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    started = _start(client, headers, module, exam_id)
    for secret in ("correct_answer", "expected_answer", "rubric"):
        assert secret not in str(started)
    fetched = client.get(f"/api/modules/{module['id']}/ds-blancs/{exam_id}", headers=headers)
    assert "expected_answer" not in fetched.text and "correct_answer" not in fetched.text


def test_ds_only_one_active_session_per_exam_and_race_resumes(client, headers, monkeypatch, db_session) -> None:
    import pytest
    from sqlalchemy.exc import IntegrityError

    module, exam_id = _setup_exam(client, headers, monkeypatch)
    first = _start(client, headers, module, exam_id)
    exam = db_session.get(GeneratedDSBlanc, exam_id)
    now = ds_blanc_service._utcnow()

    # The partial unique index rejects a second unsubmitted sitting outright.
    db_session.add(DSBlancSession(exam_id=exam_id, module_id=exam.module_id, user_id=exam.user_id,
                                  started_at=now, deadline_at=now + timedelta(minutes=30)))
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # A start that loses the race (it saw no active session) resumes the winner.
    monkeypatch.setattr(ds_blanc_service, "get_active_ds_blanc_session",
                        _first_call_returns_none(ds_blanc_service.get_active_ds_blanc_session))
    resumed = ds_blanc_service.start_ds_blanc_session(db_session, exam, exam.user_id)
    assert resumed.id == first["session_id"]
    assert db_session.query(DSBlancSession).count() == 1

    # Once submitted, a new sitting may start (retakes are practice).
    _grader(monkeypatch)
    monkeypatch.undo()
    _grader(monkeypatch)
    assert _submit(client, headers, module, exam_id).status_code == 200
    assert _start(client, headers, module, exam_id)["session_id"] != first["session_id"]


def _first_call_returns_none(real):
    calls = {"n": 0}

    def wrapper(*args, **kwargs):
        calls["n"] += 1
        return None if calls["n"] == 1 else real(*args, **kwargs)

    return wrapper


def test_ds_blank_open_answer_scores_zero_without_ai_grading(client, headers, monkeypatch) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    graded: list[int] = []

    def generous_grader(self, exercises):  # adversarial: would award full marks
        graded.extend(item["exercise_index"] for item in exercises)
        return {
            item["exercise_index"]: {
                "earned_points": item["points"], "confidence": 0.99, "needs_manual_review": False,
                "correct_elements": [], "missing_elements": [], "explanation": "ok",
                "weak_concepts": [], "recommended_activities": [],
            }
            for item in exercises
        }

    monkeypatch.setattr("app.services.ai_service.AIService.grade_ds_open_answers", generous_grader)
    _start(client, headers, module, exam_id)
    body = _submit(client, headers, module, exam_id, BLANK).json()
    assert graded == []  # the grader was never asked about a blank answer
    open_result = body["results"][1]
    assert open_result["status"] == "graded" and open_result["earned_points"] == 0.0
    assert body["manual_review_required"] is False and body["score"] == 0.0


def test_deleting_module_removes_its_ds_sessions(client, headers, monkeypatch, db_session) -> None:
    module, exam_id = _setup_exam(client, headers, monkeypatch)
    _start(client, headers, module, exam_id)  # abandoned sitting
    assert db_session.query(DSBlancSession).count() == 1
    assert client.delete(f"/api/modules/{module['id']}", headers=headers).status_code == 204
    db_session.expire_all()
    assert db_session.query(DSBlancSession).count() == 0
