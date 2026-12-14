"""Persistence, private answer-key handling, grading, and progress for DS Blancs."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.exc import IntegrityError
from app.timeutil import utcnow
from sqlalchemy.orm import Session

from app.models import DSBlancAttempt, DSBlancSession, GeneratedDSBlanc
from app.schemas import DSBlancAnswerItem
from app.services.ai_service import AIService, AIServiceError
from app.services.quiz_service import recompute_module_mastery

OPEN_REVIEW_CONFIDENCE = 0.75
GRACE_SECONDS = 120


def _utcnow() -> datetime:
    """Naive UTC now (the codebase stores naive UTC); patchable in tests."""
    return utcnow()


def _public_exam(exam: GeneratedDSBlanc) -> dict[str, Any]:
    return {
        "exam_id": exam.id,
        "module_id": exam.module_id,
        "mode": exam.mode,
        "title": exam.title,
        "duration_minutes": exam.duration_minutes,
        "difficulty": exam.difficulty,
        "instructions": exam.instructions,
        "questions": exam.questions_json or [],
        "sources": exam.sources_json or [],
        "created_at": exam.created_at,
    }


def _generation_response(exam: GeneratedDSBlanc) -> dict[str, Any]:
    public = _public_exam(exam)
    return {
        "exam_id": public["exam_id"],
        "module_id": public["module_id"],
        "mode": public["mode"],
        "exam": {
            "title": public["title"],
            "duration_minutes": public["duration_minutes"],
            "difficulty": public["difficulty"],
            "instructions": public["instructions"],
            "questions": public["questions"],
        },
        "sources": public["sources"],
        "created_at": public["created_at"],
    }


def persist_generated_ds_blanc(
    db: Session,
    module_id: int,
    user_id: str,
    generation: dict[str, Any],
    duration_minutes: int,
) -> GeneratedDSBlanc:
    """Store a generated exam; the REQUESTED duration wins over the model's."""
    exam_data = generation["exam"]
    public_questions = []
    answer_key = []
    for index, question in enumerate(exam_data.get("questions") or []):
        public_questions.append(
            {
                "exercise_index": index,
                "question": question["question"],
                "answer_type": question["answer_type"],
                "options": list(question.get("options") or []),
                "points": int(question["points"]),
                "concepts": list(question.get("concepts") or []),
                "source": question.get("source"),
            }
        )
        answer_key.append(
            {
                "exercise_index": index,
                "correct_answer": question.get("correct_answer") or "",
                "expected_answer": question.get("expected_answer") or "",
                "explanation": question.get("explanation") or "",
                "rubric": list(question.get("rubric") or []),
                "concepts": list(question.get("concepts") or []),
                "source": question.get("source"),
            }
        )

    saved = GeneratedDSBlanc(
        module_id=module_id,
        user_id=user_id,
        mode=generation.get("mode") or "demo",
        title=exam_data["title"],
        duration_minutes=int(duration_minutes),
        difficulty=exam_data["difficulty"],
        instructions=exam_data["instructions"],
        questions_json=public_questions,
        answer_key_json=answer_key,
        sources_json=list(generation.get("sources") or []),
    )
    db.add(saved)
    db.commit()
    db.refresh(saved)
    return saved


def list_ds_blancs(db: Session, module_id: int, user_id: str) -> list[dict[str, Any]]:
    exams = (
        db.query(GeneratedDSBlanc)
        .filter(
            GeneratedDSBlanc.module_id == module_id,
            GeneratedDSBlanc.user_id == user_id,
        )
        .order_by(GeneratedDSBlanc.created_at.desc(), GeneratedDSBlanc.id.desc())
        .all()
    )
    return [_public_exam(exam) for exam in exams]


def get_ds_blanc(db: Session, module_id: int, exam_id: int, user_id: str) -> GeneratedDSBlanc:
    exam = (
        db.query(GeneratedDSBlanc)
        .filter(
            GeneratedDSBlanc.id == exam_id,
            GeneratedDSBlanc.module_id == module_id,
            GeneratedDSBlanc.user_id == user_id,
        )
        .first()
    )
    if exam is None:
        raise HTTPException(status_code=404, detail="DS Blanc not found")
    return exam


def _session_is_late(session: DSBlancSession | None, at: datetime) -> bool:
    return session is not None and at > session.deadline_at + timedelta(seconds=GRACE_SECONDS)


def session_payload(session: DSBlancSession) -> dict[str, Any]:
    now = _utcnow()
    return {
        "session_id": session.id,
        "exam_id": session.exam_id,
        "started_at": session.started_at,
        "deadline_at": session.deadline_at,
        "grace_seconds": GRACE_SECONDS,
        "server_now": now,
        "seconds_remaining": max(0, int((session.deadline_at - now).total_seconds())),
        "submitted": session.submitted_at is not None,
    }


def get_active_ds_blanc_session(
    db: Session, exam: GeneratedDSBlanc, user_id: str
) -> DSBlancSession | None:
    return (
        db.query(DSBlancSession)
        .filter(
            DSBlancSession.exam_id == exam.id,
            DSBlancSession.module_id == exam.module_id,
            DSBlancSession.user_id == user_id,
            DSBlancSession.submitted_at.is_(None),
        )
        .order_by(DSBlancSession.id.desc())
        .first()
    )


def start_ds_blanc_session(
    db: Session, exam: GeneratedDSBlanc, user_id: str
) -> DSBlancSession:
    """Start the exam clock, or resume the unsubmitted session without resetting it."""
    existing = get_active_ds_blanc_session(db, exam, user_id)
    if existing is not None:
        return existing
    now = _utcnow()
    session = DSBlancSession(
        exam_id=exam.id,
        module_id=exam.module_id,
        user_id=user_id,
        started_at=now,
        deadline_at=now + timedelta(minutes=int(exam.duration_minutes)),
    )
    db.add(session)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent request started the sitting first (unique active-session
        # index); resume that one instead of creating a second clock.
        db.rollback()
        existing = get_active_ds_blanc_session(db, exam, user_id)
        if existing is None:
            raise
        return existing
    db.refresh(session)
    return session


def _stored_attempt(attempt: DSBlancAttempt, session: DSBlancSession | None = None) -> dict[str, Any]:
    kind = attempt.attempt_kind or "practice"
    return {
        "attempt_kind": kind,
        "counts_toward_progress": kind == "official",
        "is_late": kind == "late" or _session_is_late(session, attempt.submitted_at),
        "session_id": attempt.session_id,
        "attempt_id": attempt.id,
        "exam_id": attempt.exam_id,
        "status": "manual_review" if attempt.manual_review_required else "graded",
        "score": attempt.score,
        "possible_points": attempt.possible_points,
        "percentage": attempt.percentage,
        "manual_review_required": attempt.manual_review_required,
        "xp": attempt.xp,
        "answers": attempt.answers_json or [],
        "results": attempt.results_json or [],
        "submitted_at": attempt.submitted_at,
    }


def latest_ds_blanc_attempt(
    db: Session, module_id: int, exam_id: int, user_id: str
) -> dict[str, Any]:
    exam = get_ds_blanc(db, module_id, exam_id, user_id)
    attempt = (
        db.query(DSBlancAttempt)
        .filter(
            DSBlancAttempt.exam_id == exam.id,
            DSBlancAttempt.module_id == module_id,
            DSBlancAttempt.user_id == user_id,
        )
        .order_by(DSBlancAttempt.submitted_at.desc(), DSBlancAttempt.id.desc())
        .first()
    )
    if attempt is None:
        raise HTTPException(status_code=404, detail="No submitted attempt for this DS Blanc")
    session = db.get(DSBlancSession, attempt.session_id) if attempt.session_id else None
    return _stored_attempt(attempt, session)


def _manual_result(
    index: int,
    question: dict[str, Any],
    solution: dict[str, Any],
    explanation: str,
) -> dict[str, Any]:
    return {
        "exercise_index": index,
        "status": "manual_review",
        "earned_points": None,
        "possible_points": float(question["points"]),
        "correct_elements": [],
        "missing_elements": [],
        "explanation": explanation,
        "expected_answer": solution.get("expected_answer") or "",
        "rubric": solution.get("rubric") or [],
        "source": question.get("source"),
        "weak_concepts": list(solution.get("concepts") or question.get("concepts") or []),
        "recommended_activities": ["Ask your instructor to review this answer against the rubric."],
    }


def submit_ds_blanc(
    db: Session,
    exam: GeneratedDSBlanc,
    user_id: str,
    submitted_answers: list[DSBlancAnswerItem],
    ai_service: AIService,
) -> dict[str, Any]:
    questions = exam.questions_json or []
    solutions = exam.answer_key_json or []
    if len(solutions) != len(questions) or not questions:
        raise HTTPException(status_code=409, detail="This DS Blanc has no usable correction key")

    indexes = [answer.exercise_index for answer in submitted_answers]
    if len(indexes) != len(questions) or len(set(indexes)) != len(questions) or set(indexes) != set(range(len(questions))):
        raise HTTPException(
            status_code=400,
            detail="Submit exactly one answer for every exercise in this exam",
        )

    # The server clock, not the client, decides whether the sitting was on time.
    submitted_at = _utcnow()
    session = get_active_ds_blanc_session(db, exam, user_id)
    if session is None:
        raise HTTPException(status_code=409, detail="Start this DS Blanc before submitting it.")
    is_late = _session_is_late(session, submitted_at)

    answer_by_index = {answer.exercise_index: answer.answer.strip() for answer in submitted_answers}
    open_items: list[dict[str, Any]] = []
    for index, question in enumerate(questions):
        if question.get("answer_type") == "open" and answer_by_index[index]:
            solution = solutions[index]
            open_items.append(
                {
                    "exercise_index": index,
                    "question": question["question"],
                    "student_answer": answer_by_index[index],
                    "expected_answer": solution.get("expected_answer") or "",
                    "rubric": solution.get("rubric") or [],
                    "points": question["points"],
                    "source": question.get("source"),
                }
            )

    ai_evaluations: dict[int, dict[str, Any]] = {}
    grading_error = False
    if exam.mode == "generated" and open_items:
        try:
            ai_evaluations = ai_service.grade_ds_open_answers(open_items)
        except AIServiceError:
            grading_error = True

    results: list[dict[str, Any]] = []
    any_manual = exam.mode != "generated"
    earned = 0.0
    possible_points = 0.0

    for index, (question, solution) in enumerate(zip(questions, solutions, strict=True)):
        max_points = float(question["points"])
        possible_points += max_points
        answer = answer_by_index[index]
        source = question.get("source")

        if exam.mode != "generated":
            result = _manual_result(
                index,
                question,
                solution,
                "Demo content is not scored as a real examination. Review it with an instructor.",
            )
            any_manual = True
        elif question.get("answer_type") == "choice":
            # Case-insensitive exact option matching avoids accidental substring matches.
            correct = answer.casefold() == str(solution.get("correct_answer") or "").strip().casefold()
            rubric = list(solution.get("rubric") or [])
            criteria = [str(item.get("criterion") or "") for item in rubric if item.get("criterion")]
            result = {
                "exercise_index": index,
                "status": "graded",
                "earned_points": max_points if correct else 0.0,
                "possible_points": max_points,
                "correct_elements": criteria if correct else [],
                "missing_elements": [] if correct else criteria,
                "explanation": (
                    solution.get("explanation") or "Correct answer."
                    if correct
                    else f"Review the correction: {solution.get('expected_answer') or 'see expected solution below.'}"
                ),
                "expected_answer": solution.get("expected_answer") or "",
                "rubric": rubric,
                "source": source,
                "weak_concepts": [] if correct else list(solution.get("concepts") or question.get("concepts") or []),
                "recommended_activities": [] if correct else ["Revisit the cited course section and retry the underlying concept."],
            }
            earned += float(result["earned_points"])
        elif not answer:
            # A blank answer is valid and deterministically worth 0 points.
            rubric = list(solution.get("rubric") or [])
            result = {
                "exercise_index": index,
                "status": "graded",
                "earned_points": 0.0,
                "possible_points": max_points,
                "correct_elements": [],
                "missing_elements": [str(item.get("criterion") or "") for item in rubric if item.get("criterion")],
                "explanation": "No answer was entered for this exercise. Compare with the expected solution below.",
                "expected_answer": solution.get("expected_answer") or "",
                "rubric": rubric,
                "source": source,
                "weak_concepts": list(solution.get("concepts") or question.get("concepts") or []),
                "recommended_activities": ["Revisit the cited course section and attempt this exercise again."],
            }
        else:
            evaluation = ai_evaluations.get(index)
            if grading_error or evaluation is None:
                result = _manual_result(
                    index,
                    question,
                    solution,
                    "Automatic correction could not reliably evaluate this answer. Manual review is needed.",
                )
                any_manual = True
            elif evaluation["needs_manual_review"] or evaluation["confidence"] < OPEN_REVIEW_CONFIDENCE:
                result = _manual_result(
                    index,
                    question,
                    solution,
                    "The automatic correction was not confident enough to assign a score. Manual review is needed.",
                )
                any_manual = True
            else:
                score = float(evaluation["earned_points"])
                earned += score
                result = {
                    "exercise_index": index,
                    "status": "graded",
                    "earned_points": score,
                    "possible_points": max_points,
                    "correct_elements": evaluation["correct_elements"],
                    "missing_elements": evaluation["missing_elements"],
                    "explanation": evaluation["explanation"],
                    "expected_answer": solution.get("expected_answer") or "",
                    "rubric": list(solution.get("rubric") or []),
                    "source": source,
                    "weak_concepts": evaluation["weak_concepts"],
                    "recommended_activities": evaluation["recommended_activities"],
                }
        results.append(result)

    score = None if any_manual else round(earned, 2)
    percentage = None if any_manual else round((earned / possible_points * 100), 2)
    try:
        if exam.mode != "generated":
            kind = "demo"
        else:
            # Atomic claim: only the first non-demo submission consumes eligibility.
            claimed = db.execute(
                update(GeneratedDSBlanc)
                .where(GeneratedDSBlanc.id == exam.id, GeneratedDSBlanc.progress_claimed.is_(False))
                .values(progress_claimed=True)
            ).rowcount
            if claimed == 1:
                kind = "late" if is_late else "official"
            else:
                kind = "practice"

        xp = 0
        if kind == "official" and percentage is not None:
            base = min(25, max(5, round(possible_points / 2)))
            xp = round(base * percentage / 100)

        attempt = DSBlancAttempt(
            exam_id=exam.id,
            module_id=exam.module_id,
            user_id=user_id,
            answers_json=[
                {"exercise_index": index, "answer": answer_by_index[index]}
                for index in range(len(questions))
            ],
            results_json=results,
            score=score,
            possible_points=possible_points,
            percentage=percentage,
            manual_review_required=any_manual,
            xp=xp,
            attempt_kind=kind,
            session_id=session.id,
            submitted_at=submitted_at,
        )
        db.add(attempt)
        db.flush()

        closed = db.execute(
            update(DSBlancSession)
            .where(DSBlancSession.id == session.id, DSBlancSession.submitted_at.is_(None))
            .values(submitted_at=submitted_at, attempt_id=attempt.id)
        ).rowcount
        if closed != 1:
            raise HTTPException(status_code=409, detail="This DS Blanc session was already submitted.")

        if kind == "official":
            if xp > 0:
                db.execute(
                    update(GeneratedDSBlanc)
                    .where(GeneratedDSBlanc.id == exam.id)
                    .values(xp_awarded=True)
                )
            recompute_module_mastery(db, exam.module_id, user_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(attempt)
    session.submitted_at = submitted_at
    return _stored_attempt(attempt, session)


def get_ds_blanc_progress(db: Session, module_id: int, user_id: str) -> dict[str, Any]:
    exam_count = (
        db.query(GeneratedDSBlanc.id)
        .filter(
            GeneratedDSBlanc.module_id == module_id,
            GeneratedDSBlanc.user_id == user_id,
            GeneratedDSBlanc.mode == "generated",
        )
        .count()
    )
    attempts = (
        db.query(DSBlancAttempt)
        .join(GeneratedDSBlanc, DSBlancAttempt.exam_id == GeneratedDSBlanc.id)
        .filter(DSBlancAttempt.module_id == module_id, DSBlancAttempt.user_id == user_id)
        .filter(GeneratedDSBlanc.mode == "generated")
        .all()
    )
    # NULL kind (should not exist after migrations) is treated as practice.
    kinds = [attempt.attempt_kind or "practice" for attempt in attempts]
    graded = [
        float(attempt.percentage)
        for attempt, kind in zip(attempts, kinds)
        if kind == "official" and attempt.percentage is not None
    ]
    return {
        "exams": exam_count,
        "attempts": sum(1 for kind in kinds if kind != "demo"),
        "official_attempts": kinds.count("official"),
        "practice_attempts": kinds.count("practice"),
        "late_attempts": kinds.count("late"),
        "demo_attempts": kinds.count("demo"),
        "average_percentage": round(sum(graded) / len(graded), 2) if graded else 0.0,
        "best_percentage": max(graded, default=0.0),
    }
