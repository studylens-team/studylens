"""Aggregated dashboard payload built from the same services as the per-module routes."""

from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.orm import Session

from app.models import DSBlancAttempt, GeneratedDSBlanc, Module, QuizAttempt
from app.schemas import (
    DashboardActivity,
    DashboardModule,
    DashboardPlanSession,
    DashboardResponse,
    ExamRead,
    ModuleProgress,
    ModuleRead,
    ModuleXP,
)
from app.services.exam_service import list_exams, plan_for_module
from app.services.module_service import list_modules
from app.services.quiz_service import get_module_progress, get_module_xp, list_module_attempts

RECENT_ACTIVITY_LIMIT = 10
PLAN_HORIZON_DAYS = 60
PLAN_MAX_HOURS = 30


def _recent_activity(db: Session, user_id: str, titles: dict[int, str]) -> list[DashboardActivity]:
    quiz_rows = (
        db.query(QuizAttempt)
        .filter(QuizAttempt.user_id == user_id)
        .order_by(QuizAttempt.created_at.desc(), QuizAttempt.id.desc())
        .limit(RECENT_ACTIVITY_LIMIT)
        .all()
    )
    ds_rows = (
        db.query(DSBlancAttempt, GeneratedDSBlanc.title)
        .join(GeneratedDSBlanc, DSBlancAttempt.exam_id == GeneratedDSBlanc.id)
        .filter(DSBlancAttempt.user_id == user_id)
        .order_by(DSBlancAttempt.submitted_at.desc(), DSBlancAttempt.id.desc())
        .limit(RECENT_ACTIVITY_LIMIT)
        .all()
    )
    entries: list[tuple[datetime, int, DashboardActivity]] = []
    for attempt in quiz_rows:
        entries.append(
            (
                attempt.created_at,
                attempt.id,
                DashboardActivity(
                    kind="quiz",
                    module_id=attempt.module_id,
                    module_title=titles.get(attempt.module_id, ""),
                    title="QCM quiz",
                    score=attempt.score,
                    possible=attempt.total,
                    percentage=attempt.percentage,
                    # NULL = unknown provenance: pass it through, never relabel it.
                    attempt_kind=attempt.attempt_kind,
                    submitted_at=attempt.created_at,
                ),
            )
        )
    for attempt, exam_title in ds_rows:
        entries.append(
            (
                attempt.submitted_at,
                attempt.id,
                DashboardActivity(
                    kind="ds_blanc",
                    module_id=attempt.module_id,
                    module_title=titles.get(attempt.module_id, ""),
                    title=exam_title,
                    score=attempt.score,
                    possible=attempt.possible_points,
                    percentage=attempt.percentage,
                    attempt_kind=attempt.attempt_kind,
                    submitted_at=attempt.submitted_at,
                ),
            )
        )
    entries.sort(key=lambda entry: (entry[0], entry[2].kind, entry[1]), reverse=True)
    return [entry[2] for entry in entries[:RECENT_ACTIVITY_LIMIT]]


def _today_plan(
    db: Session, module: Module, user_id: str, exams: list, today: date
) -> list[DashboardPlanSession]:
    upcoming = [exam for exam in exams if exam.exam_date >= today]
    if not upcoming:
        return []
    exam = min(upcoming, key=lambda e: (e.exam_date, e.id))
    days_left = (exam.exam_date - today).days
    if days_left > PLAN_HORIZON_DAYS:
        return []
    plan = plan_for_module(
        db, module, user_id, exam.exam_date, float(min(days_left, PLAN_MAX_HOURS)) or 1.0, "", today
    )
    return [
        DashboardPlanSession(
            **session.model_dump(),
            module_id=module.id,
            module_title=module.title,
            exam_title=exam.title,
            exam_date=exam.exam_date,
            days_left=days_left,
        )
        for session in plan.sessions
        if session.date == today
    ]


def build_dashboard(db: Session, user_id: str, today: date) -> DashboardResponse:
    modules = list_modules(db, user_id)
    titles = {module.id: module.title for module in modules}
    entries: list[DashboardModule] = []
    plan: list[DashboardPlanSession] = []
    for module in modules:
        exams = list_exams(db, module.id, user_id)
        entries.append(
            DashboardModule(
                module=ModuleRead.model_validate(module, from_attributes=True),
                xp=ModuleXP(**get_module_xp(db, module.id, user_id)),
                progress=ModuleProgress(**get_module_progress(db, module.id, user_id)),
                exams=[ExamRead.model_validate(e, from_attributes=True) for e in exams],
                attempts=list_module_attempts(db, module.id, user_id),
            )
        )
        plan.extend(_today_plan(db, module, user_id, exams, today))
    return DashboardResponse(
        today=today,
        modules=entries,
        recent_activity=_recent_activity(db, user_id, titles),
        today_plan=plan,
    )
