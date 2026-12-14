from fastapi import HTTPException
from sqlalchemy import func, update
from sqlalchemy.orm import Session

from app.models import DSBlancAttempt, GeneratedDSBlanc, Module, Quiz, QuizAttempt
from app.schemas import (
    QuizAttemptRead,
    QuizAttemptResponse,
    QuizGenerateResponse,
    QuizPublicQuestion,
    QuizSubmitAnswer,
)


def save_quiz(db: Session, module_id: int, user_id: str, quiz_payload: dict) -> Quiz:
    quiz = Quiz(
        module_id=module_id,
        user_id=user_id,
        questions_json=quiz_payload.get("questions") or [],
        mode=quiz_payload.get("mode") or "demo",
        progress_claimed=False,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return quiz


def get_quiz(db: Session, quiz_id: int, module_id: int, user_id: str) -> Quiz:
    quiz = (
        db.query(Quiz)
        .filter(Quiz.id == quiz_id, Quiz.module_id == module_id, Quiz.user_id == user_id)
        .first()
    )
    if quiz is None:
        raise HTTPException(status_code=404, detail="Quiz not found")
    return quiz


def public_questions(questions: list) -> list[QuizPublicQuestion]:
    result: list[QuizPublicQuestion] = []
    for question in questions or []:
        result.append(
            QuizPublicQuestion(
                question=question.get("question") or "",
                options=list(question.get("options") or []),
                source=question.get("source"),
            )
        )
    return result


def evaluate_quiz(quiz: Quiz, answers: list[QuizSubmitAnswer]) -> QuizAttemptResponse:
    questions = quiz.questions_json or []
    if len(answers) != len(questions):
        raise HTTPException(
            status_code=400,
            detail="The number of submitted answers must match the number of quiz questions",
        )

    indexes = [answer.question_index for answer in answers]
    if len(set(indexes)) != len(questions) or any(
        index < 0 or index >= len(questions) for index in indexes
    ):
        raise HTTPException(
            status_code=400,
            detail="Each quiz question must have exactly one answer",
        )
    answers_by_index = {answer.question_index: answer for answer in answers}

    results = []
    score = 0
    for question_index, question in enumerate(questions):
        answer = answers_by_index[question_index]
        correct_answer = str(question.get("correct_answer") or "")
        is_correct = str(answer.chosen_answer).strip() == correct_answer.strip()
        if is_correct:
            score += 1
        results.append(
            {
                "question": question.get("question") or "",
                "chosen_answer": answer.chosen_answer,
                "correct_answer": correct_answer,
                "is_correct": is_correct,
                "explanation": str(question.get("explanation") or ""),
                "source": question.get("source"),
            }
        )

    total = len(questions)
    percentage = round((score / total * 100), 2) if total else 0.0

    return QuizAttemptResponse(
        mode="completed",
        quiz_id=quiz.id,
        score=score,
        total=total,
        percentage=percentage,
        results=results,
        xp=int(score * 2),
    )


def recompute_module_mastery(db: Session, module_id: int, user_id: str) -> None:
    """Mastery = max percentage over OFFICIAL graded attempts (quiz + DS Blanc).

    Recomputed from scratch (never max-with-previous). Does not commit.
    """
    module = (
        db.query(Module).filter(Module.id == module_id, Module.user_id == user_id).first()
    )
    if module is None:
        return
    quiz_best = (
        db.query(func.max(QuizAttempt.percentage))
        .filter(
            QuizAttempt.module_id == module_id,
            QuizAttempt.user_id == user_id,
            QuizAttempt.attempt_kind == "official",
        )
        .scalar()
    )
    ds_best = (
        db.query(func.max(DSBlancAttempt.percentage))
        .filter(
            DSBlancAttempt.module_id == module_id,
            DSBlancAttempt.user_id == user_id,
            DSBlancAttempt.attempt_kind == "official",
            DSBlancAttempt.percentage.isnot(None),
        )
        .scalar()
    )
    best = max(float(quiz_best or 0.0), float(ds_best or 0.0))
    module.mastery_score = round(best / 100.0, 4)


def save_attempt(
    db: Session,
    quiz: Quiz,
    user_id: str,
    score: int,
    total: int,
    percentage: float,
    answers: list[QuizSubmitAnswer],
) -> QuizAttempt:
    """Classify, store and (if official) count one quiz attempt in ONE commit.

    The first non-demo attempt wins an atomic claim on ``quizzes.progress_claimed``
    and is the only one that can earn XP/mastery/badges.  Demo quizzes are never
    claimed.  Legacy quizzes with NULL mode are treated as non-demo.
    """
    try:
        if quiz.mode == "demo":
            kind = "demo"
        else:
            claimed = db.execute(
                update(Quiz)
                .where(Quiz.id == quiz.id, Quiz.progress_claimed.is_(False))
                .values(progress_claimed=True)
            ).rowcount
            kind = "official" if claimed == 1 else "practice"
        attempt = QuizAttempt(
            quiz_id=quiz.id,
            module_id=quiz.module_id,
            user_id=user_id,
            score=score,
            total=total,
            percentage=percentage,
            xp=int(score * 2) if kind == "official" else 0,
            attempt_kind=kind,
            answers_json=[answer.model_dump() for answer in answers],
        )
        db.add(attempt)
        db.flush()
        if kind == "official":
            recompute_module_mastery(db, quiz.module_id, user_id)
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(attempt)
    return attempt


def _quiz_attempts(db: Session, module_id: int, user_id: str) -> list[QuizAttempt]:
    return (
        db.query(QuizAttempt)
        .filter(QuizAttempt.module_id == module_id, QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
        .all()
    )


def _ds_attempts(db: Session, module_id: int, user_id: str) -> list[DSBlancAttempt]:
    return (
        db.query(DSBlancAttempt)
        .join(GeneratedDSBlanc, DSBlancAttempt.exam_id == GeneratedDSBlanc.id)
        .filter(DSBlancAttempt.module_id == module_id, DSBlancAttempt.user_id == user_id)
        .all()
    )


def _kind(attempt) -> str:
    # Migrations always run at startup and classify every legacy row, so a NULL
    # kind should not occur; if one does it is conservatively treated as practice.
    return attempt.attempt_kind or "practice"


def get_module_progress(db: Session, module_id: int, user_id: str) -> dict:
    module_quizzes = (
        db.query(Quiz)
        .filter(Quiz.module_id == module_id, Quiz.user_id == user_id)
        .count()
    )
    attempts = _quiz_attempts(db, module_id, user_id)
    ds_exam_count = (
        db.query(GeneratedDSBlanc.id)
        .filter(
            GeneratedDSBlanc.module_id == module_id,
            GeneratedDSBlanc.user_id == user_id,
            GeneratedDSBlanc.mode == "generated",
        )
        .count()
    )
    ds_attempts = _ds_attempts(db, module_id, user_id)

    official_quiz = [a for a in attempts if _kind(a) == "official"]
    official_ds = [a for a in ds_attempts if _kind(a) == "official"]
    ds_percentages = [float(a.percentage) for a in official_ds if a.percentage is not None]
    all_percentages = [float(a.percentage) for a in official_quiz] + ds_percentages

    best_percentage = max(all_percentages, default=0.0)
    average_percentage = (
        round(sum(all_percentages) / len(all_percentages), 2) if all_percentages else 0.0
    )
    average_ds_percentage = (
        round(sum(ds_percentages) / len(ds_percentages), 2) if ds_percentages else 0.0
    )

    def count(items, kind):
        return sum(1 for item in items if _kind(item) == kind)

    return {
        "module_id": module_id,
        "quizzes": module_quizzes,
        "attempts": sum(1 for a in attempts if _kind(a) != "demo"),
        "official_attempts": len(official_quiz),
        "practice_attempts": count(attempts, "practice"),
        "demo_attempts": count(attempts, "demo"),
        "average_percentage": average_percentage,
        "best_percentage": best_percentage,
        "ds_blanc_exams": ds_exam_count,
        "ds_blanc_attempts": sum(1 for a in ds_attempts if _kind(a) != "demo"),
        "ds_blanc_official_attempts": len(official_ds),
        "ds_blanc_practice_attempts": count(ds_attempts, "practice"),
        "ds_blanc_late_attempts": count(ds_attempts, "late"),
        "ds_blanc_demo_attempts": count(ds_attempts, "demo"),
        "average_ds_blanc_percentage": average_ds_percentage,
        "best_ds_blanc_percentage": max(ds_percentages, default=0.0),
    }


def list_module_attempts(db: Session, module_id: int, user_id: str, limit: int = 10) -> list[QuizAttemptRead]:
    attempts = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.module_id == module_id, QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
        .limit(limit)
        .all()
    )
    modes = {
        quiz_id: mode
        for quiz_id, mode in db.query(Quiz.id, Quiz.mode)
        .filter(Quiz.id.in_({a.quiz_id for a in attempts}))
        .all()
    } if attempts else {}
    return [
        QuizAttemptRead(
            id=attempt.id,
            quiz_id=attempt.quiz_id,
            module_id=attempt.module_id,
            user_id=attempt.user_id,
            score=attempt.score,
            total=attempt.total,
            percentage=attempt.percentage,
            answers=attempt.answers_json or [],
            created_at=attempt.created_at,
            xp=attempt.xp,
            attempt_kind=_kind(attempt),
            counts_toward_progress=_kind(attempt) == "official",
            quiz_mode=modes.get(attempt.quiz_id),
        )
        for attempt in attempts
    ]


def get_module_xp(db: Session, module_id: int, user_id: str) -> dict:
    """XP, level and badges are derived from OFFICIAL attempts only."""
    attempts = [a for a in _quiz_attempts(db, module_id, user_id) if _kind(a) == "official"]
    ds_attempts = [a for a in _ds_attempts(db, module_id, user_id) if _kind(a) == "official"]

    ds_blanc_xp = sum(int(attempt.xp) for attempt in ds_attempts)
    total_xp = sum(int(attempt.xp) for attempt in attempts) + ds_blanc_xp
    level = int(total_xp // 50) + 1
    badges: list[str] = []
    if attempts:
        badges.append("first_quiz_completed")
    if ds_attempts:
        badges.append("first_ds_blanc_completed")
    all_scores = [float(attempt.percentage) for attempt in attempts] + [
        float(attempt.percentage) for attempt in ds_attempts if attempt.percentage is not None
    ]
    if all_scores and max(all_scores) >= 100.0:
        badges.append("perfect_score")

    return {
        "module_id": module_id,
        "total_xp": total_xp,
        "level": level,
        "badges": badges,
        "ds_blanc_xp": ds_blanc_xp,
        "first_ds_blanc_completed": bool(ds_attempts),
    }
