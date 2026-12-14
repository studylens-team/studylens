"""Additive, idempotent SQLite migrations (no Alembic in this project).

``Base.metadata.create_all`` only creates missing tables, never columns, so the
P0 "assessment integrity" columns are added here.  Each migration runs once and
is recorded in ``schema_migrations``.  This module deliberately has no imports
from the rest of the app and performs no backups: ``scripts/migrate_db.py`` is
responsible for backing a real database up before calling it.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any, Callable

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

logger = logging.getLogger(__name__)

DEMO_PREFIX = "[Demo Mode]"

SCHEMA_MIGRATION_ID = "2026_12_p0_schema"
BACKFILL_MIGRATION_ID = "2026_12_provenance_backfill"

_COLUMNS: list[tuple[str, str, str]] = [
    ("quizzes", "mode", "TEXT NULL"),
    ("quizzes", "progress_claimed", "BOOLEAN NOT NULL DEFAULT 0"),
    ("generated_ds_blancs", "progress_claimed", "BOOLEAN NOT NULL DEFAULT 0"),
    ("quiz_attempts", "attempt_kind", "TEXT NULL"),
    ("ds_blanc_attempts", "attempt_kind", "TEXT NULL"),
    ("ds_blanc_attempts", "session_id", "INTEGER NULL"),
]

_SESSIONS_DDL = [
    """
    CREATE TABLE IF NOT EXISTS ds_blanc_sessions (
        id INTEGER NOT NULL PRIMARY KEY,
        exam_id INTEGER NOT NULL REFERENCES generated_ds_blancs (id),
        module_id INTEGER NOT NULL,
        user_id VARCHAR NOT NULL,
        started_at DATETIME NOT NULL,
        deadline_at DATETIME NOT NULL,
        submitted_at DATETIME,
        attempt_id INTEGER
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_ds_blanc_sessions_id ON ds_blanc_sessions (id)",
    "CREATE INDEX IF NOT EXISTS ix_ds_blanc_sessions_exam_id ON ds_blanc_sessions (exam_id)",
    "CREATE INDEX IF NOT EXISTS ix_ds_blanc_sessions_user_id ON ds_blanc_sessions (user_id)",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_ds_blanc_sessions_active "
    "ON ds_blanc_sessions (exam_id, user_id) WHERE submitted_at IS NULL",
]


def _table_exists(conn: Connection, table: str) -> bool:
    return (
        conn.execute(
            text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:n"), {"n": table}
        ).first()
        is not None
    )


def _columns(conn: Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(text(f"PRAGMA table_info({table})"))}


def _migrate_schema(conn: Connection, summary: dict[str, Any]) -> None:
    added: list[str] = []
    for table, column, ddl in _COLUMNS:
        if not _table_exists(conn, table):
            continue
        if column not in _columns(conn, table):
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
            added.append(f"{table}.{column}")
    if _table_exists(conn, "generated_ds_blancs"):
        for statement in _SESSIONS_DDL:
            conn.execute(text(statement))
    summary["columns_added"] = added


def _is_demo_quiz(questions_json: Any) -> bool:
    try:
        questions = json.loads(questions_json) if isinstance(questions_json, str) else questions_json
    except (TypeError, ValueError):
        return False
    if not isinstance(questions, list) or not questions:
        return False
    for question in questions:
        if not isinstance(question, dict):
            return False
        value = question.get("question")
        if not isinstance(value, str) or not value.lstrip().startswith(DEMO_PREFIX):
            return False
    return True


def recompute_module_mastery_sql(conn: Connection, module_id: int) -> float:
    """Mastery = max percentage over OFFICIAL graded attempts (0.0 when none)."""
    quiz_best = conn.execute(
        text(
            "SELECT MAX(percentage) FROM quiz_attempts "
            "WHERE module_id=:m AND attempt_kind='official'"
        ),
        {"m": module_id},
    ).scalar()
    ds_best = None
    if _table_exists(conn, "ds_blanc_attempts"):
        ds_best = conn.execute(
            text(
                "SELECT MAX(percentage) FROM ds_blanc_attempts "
                "WHERE module_id=:m AND attempt_kind='official' AND percentage IS NOT NULL"
            ),
            {"m": module_id},
        ).scalar()
    best = max(float(quiz_best or 0.0), float(ds_best or 0.0))
    return round(best / 100.0, 4)


def _migrate_backfill(conn: Connection, summary: dict[str, Any]) -> None:
    quizzes_demo: list[int] = []
    for quiz_id, questions in conn.execute(
        text("SELECT id, questions_json FROM quizzes WHERE mode IS NULL")
    ).fetchall():
        if _is_demo_quiz(questions):
            quizzes_demo.append(int(quiz_id))
            conn.execute(text("UPDATE quizzes SET mode='demo' WHERE id=:i"), {"i": quiz_id})

    counts = {
        "quiz_attempts": {"official": 0, "practice": 0, "demo": 0},
        "ds_blanc_attempts": {"official": 0, "practice": 0, "demo": 0},
    }
    affected_modules: set[int] = set()

    # Quiz attempts.
    seen: set[tuple[int, str]] = set()
    rows = conn.execute(
        text(
            "SELECT a.id, a.quiz_id, a.user_id, a.module_id, q.mode FROM quiz_attempts a "
            "JOIN quizzes q ON q.id = a.quiz_id WHERE a.attempt_kind IS NULL "
            "ORDER BY a.created_at, a.id"
        )
    ).fetchall()
    for attempt_id, quiz_id, user_id, module_id, mode in rows:
        if mode == "demo":
            kind = "demo"
            affected_modules.add(int(module_id))
        elif (quiz_id, user_id) not in seen:
            kind = "official"
            seen.add((quiz_id, user_id))
            conn.execute(text("UPDATE quizzes SET progress_claimed=1 WHERE id=:i"), {"i": quiz_id})
        else:
            kind = "practice"
        counts["quiz_attempts"][kind] += 1
        conn.execute(
            text("UPDATE quiz_attempts SET attempt_kind=:k WHERE id=:i"), {"k": kind, "i": attempt_id}
        )

    # DS Blanc attempts (absent on databases that predate DS Blanc).
    seen = set()
    has_ds = _table_exists(conn, "ds_blanc_attempts") and _table_exists(conn, "generated_ds_blancs")
    rows = [] if not has_ds else conn.execute(
        text(
            "SELECT a.id, a.exam_id, a.user_id, a.module_id, e.mode FROM ds_blanc_attempts a "
            "JOIN generated_ds_blancs e ON e.id = a.exam_id WHERE a.attempt_kind IS NULL "
            "ORDER BY a.submitted_at, a.id"
        )
    ).fetchall()
    for attempt_id, exam_id, user_id, module_id, mode in rows:
        if mode == "demo":
            kind = "demo"
            affected_modules.add(int(module_id))
        elif (exam_id, user_id) not in seen:
            kind = "official"
            seen.add((exam_id, user_id))
            conn.execute(
                text("UPDATE generated_ds_blancs SET progress_claimed=1 WHERE id=:i"), {"i": exam_id}
            )
        else:
            kind = "practice"
        counts["ds_blanc_attempts"][kind] += 1
        conn.execute(
            text("UPDATE ds_blanc_attempts SET attempt_kind=:k WHERE id=:i"),
            {"k": kind, "i": attempt_id},
        )

    recomputed: list[dict[str, Any]] = []
    for module_id in sorted(affected_modules):
        old = conn.execute(
            text("SELECT mastery_score FROM modules WHERE id=:i"), {"i": module_id}
        ).scalar()
        new = recompute_module_mastery_sql(conn, module_id)
        conn.execute(text("UPDATE modules SET mastery_score=:s WHERE id=:i"), {"s": new, "i": module_id})
        recomputed.append({"module_id": module_id, "old_mastery": old, "new_mastery": new})

    summary["quizzes_marked_demo"] = quizzes_demo
    summary["attempts"] = counts
    summary["modules_recomputed"] = recomputed


MIGRATIONS: list[tuple[str, Callable[[Connection, dict[str, Any]], None]]] = [
    (SCHEMA_MIGRATION_ID, _migrate_schema),
    (BACKFILL_MIGRATION_ID, _migrate_backfill),
]


def run_migrations_with_summary(engine: Engine) -> tuple[list[str], dict[str, dict[str, Any]]]:
    """Apply pending migrations; return (applied ids, per-migration summaries)."""
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE IF NOT EXISTS schema_migrations "
                "(id TEXT PRIMARY KEY, applied_at TEXT)"
            )
        )
    applied: list[str] = []
    summaries: dict[str, dict[str, Any]] = {}
    for migration_id, func in MIGRATIONS:
        with engine.begin() as conn:
            done = conn.execute(
                text("SELECT 1 FROM schema_migrations WHERE id=:i"), {"i": migration_id}
            ).first()
            if done:
                continue
            summary: dict[str, Any] = {}
            func(conn, summary)
            conn.execute(
                text("INSERT INTO schema_migrations (id, applied_at) VALUES (:i, :t)"),
                {"i": migration_id, "t": datetime.utcnow().isoformat()},
            )
        applied.append(migration_id)
        summaries[migration_id] = summary
        logger.info("Applied migration %s: %s", migration_id, summary)
    return applied, summaries


def run_migrations(engine: Engine) -> list[str]:
    return run_migrations_with_summary(engine)[0]
