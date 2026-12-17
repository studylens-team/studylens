"""P0 migrations: old-schema DB upgrade, backfill classification, idempotency."""

from __future__ import annotations

import json
import sqlite3

from sqlalchemy import create_engine

from app.migrations import BACKFILL_MIGRATION_ID, SCHEMA_MIGRATION_ID, run_migrations, run_migrations_with_summary

OLD_SCHEMA = """
CREATE TABLE modules (id INTEGER PRIMARY KEY, user_id VARCHAR NOT NULL, title VARCHAR NOT NULL,
  description TEXT, professor_instructions VARCHAR, important_topics VARCHAR, excluded_topics VARCHAR,
  mastery_score FLOAT, created_at DATETIME NOT NULL);
CREATE TABLE quizzes (id INTEGER PRIMARY KEY, module_id INTEGER NOT NULL, user_id VARCHAR NOT NULL,
  questions_json JSON NOT NULL, created_at DATETIME NOT NULL);
CREATE TABLE quiz_attempts (id INTEGER PRIMARY KEY, quiz_id INTEGER NOT NULL, module_id INTEGER NOT NULL,
  user_id VARCHAR NOT NULL, score INTEGER NOT NULL, total INTEGER NOT NULL, percentage FLOAT NOT NULL,
  xp INTEGER NOT NULL, answers_json JSON NOT NULL, created_at DATETIME NOT NULL);
CREATE TABLE generated_ds_blancs (id INTEGER PRIMARY KEY, module_id INTEGER NOT NULL, user_id VARCHAR NOT NULL,
  mode VARCHAR NOT NULL, title VARCHAR NOT NULL, duration_minutes INTEGER NOT NULL, difficulty VARCHAR NOT NULL,
  instructions TEXT NOT NULL, questions_json JSON NOT NULL, answer_key_json JSON NOT NULL,
  sources_json JSON NOT NULL, xp_awarded BOOLEAN NOT NULL, created_at DATETIME NOT NULL);
CREATE TABLE ds_blanc_attempts (id INTEGER PRIMARY KEY, exam_id INTEGER NOT NULL, module_id INTEGER NOT NULL,
  user_id VARCHAR NOT NULL, answers_json JSON NOT NULL, results_json JSON NOT NULL, score FLOAT,
  possible_points FLOAT NOT NULL, percentage FLOAT, manual_review_required BOOLEAN NOT NULL,
  xp INTEGER NOT NULL, submitted_at DATETIME NOT NULL);
"""

T = "2026-01-01 10:00:00.000000"


def _q(text_value: str) -> str:
    return json.dumps([{"question": text_value, "options": ["A", "B"], "correct_answer": "A"}])


def _old_db(path):
    con = sqlite3.connect(path)
    con.executescript(OLD_SCHEMA)
    for mid, mastery in ((1, 1.0), (2, 0.5), (3, 0.9)):
        con.execute("INSERT INTO modules VALUES (?,?,?,?,?,?,?,?,?)", (mid, "u", f"m{mid}", "", "", "", "", mastery, T))
    # module 1: demo quiz (marked) + attempt that inflated mastery; also a real quiz with 2 attempts
    con.execute("INSERT INTO quizzes VALUES (1,1,'u',?,?)", (_q("[Demo Mode] What?"), T))
    con.execute("INSERT INTO quizzes VALUES (2,1,'u',?,?)", (_q("Real question"), T))
    # module 2: ambiguous demo-like quiz (no prefix) + attempt
    con.execute("INSERT INTO quizzes VALUES (3,2,'u',?,?)", (json.dumps([{"question": "Looks demo", "options": ["A", "B", "C", "D"], "explanation": "Demo explanation."}]), T))
    # module 3: empty-question quiz must not be demo
    con.execute("INSERT INTO quizzes VALUES (4,3,'u','[]',?)", (T,))
    att = "INSERT INTO quiz_attempts VALUES (?,?,?,?,?,?,?,?,?,?)"
    con.execute(att, (1, 1, 1, "u", 1, 1, 100.0, 2, "[]", "2026-01-01 10:00:01"))
    con.execute(att, (2, 2, 1, "u", 1, 2, 50.0, 2, "[]", "2026-01-01 10:00:02"))
    con.execute(att, (3, 2, 1, "u", 2, 2, 100.0, 0, "[]", "2026-01-01 10:00:03"))
    con.execute(att, (4, 3, 2, "u", 1, 1, 100.0, 2, "[]", "2026-01-01 10:00:04"))
    for eid, mode, mid in ((1, "generated", 3), (2, "demo", 2)):
        con.execute("INSERT INTO generated_ds_blancs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (eid, mid, "u", mode, "t", 30, "medium", "i", "[]", "[]", "[]", 1, T))
    ds = "INSERT INTO ds_blanc_attempts VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"
    con.execute(ds, (1, 1, 3, "u", "[]", "[]", 3, 6, 50.0, 0, 5, "2026-01-01 11:00:00"))
    con.execute(ds, (2, 1, 3, "u", "[]", "[]", 6, 6, 100.0, 0, 0, "2026-01-01 12:00:00"))
    con.execute(ds, (3, 2, 2, "u", "[]", "[]", None, 6, None, 1, 0, "2026-01-01 12:00:00"))
    con.commit()
    con.close()


def _rows(path, sql):
    con = sqlite3.connect(path)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_migration_upgrades_old_schema_and_classifies_conservatively(tmp_path) -> None:
    path = tmp_path / "old.db"
    _old_db(path)
    engine = create_engine(f"sqlite:///{path}")
    applied, summaries = run_migrations_with_summary(engine)
    engine.dispose()
    assert applied == [SCHEMA_MIGRATION_ID, BACKFILL_MIGRATION_ID]

    # Only the strictly [Demo Mode]-prefixed quiz is demo; ambiguous/empty/real stay NULL.
    assert _rows(path, "SELECT id, mode, progress_claimed FROM quizzes ORDER BY id") == [
        (1, "demo", 0), (2, None, 1), (3, None, 1), (4, None, 0),
    ]
    assert _rows(path, "SELECT id, attempt_kind FROM quiz_attempts ORDER BY id") == [
        (1, "demo"), (2, "official"), (3, "practice"), (4, "official"),
    ]
    assert _rows(path, "SELECT id, attempt_kind FROM ds_blanc_attempts ORDER BY id") == [
        (1, "official"), (2, "practice"), (3, "demo"),
    ]
    assert _rows(path, "SELECT id, progress_claimed FROM generated_ds_blancs ORDER BY id") == [(1, 1), (2, 0)]
    # Stored xp values are preserved verbatim.
    assert _rows(path, "SELECT xp FROM quiz_attempts ORDER BY id") == [(2,), (2,), (0,), (2,)]
    assert _rows(path, "SELECT xp FROM ds_blanc_attempts ORDER BY id") == [(5,), (0,), (0,)]

    # Mastery: module 1 (had a demo attempt) recomputed to best OFFICIAL = 50%;
    # module 2 (demo DS attempt) recomputed to 100% from its ambiguous-but-official quiz attempt;
    # module 3 untouched.
    assert _rows(path, "SELECT id, mastery_score FROM modules ORDER BY id") == [(1, 0.5), (2, 1.0), (3, 0.9)]
    summary = summaries[BACKFILL_MIGRATION_ID]
    assert summary["quizzes_marked_demo"] == [1]
    assert {m["module_id"]: (m["old_mastery"], m["new_mastery"]) for m in summary["modules_recomputed"]} == {
        1: (1.0, 0.5), 2: (0.5, 1.0),
    }
    assert summary["attempts"]["quiz_attempts"] == {"official": 2, "practice": 1, "demo": 1}


def test_migration_is_idempotent_and_records_ids(tmp_path) -> None:
    path = tmp_path / "old.db"
    _old_db(path)
    engine = create_engine(f"sqlite:///{path}")
    assert len(run_migrations(engine)) == 2
    before = _rows(path, "SELECT id, attempt_kind FROM quiz_attempts ORDER BY id")
    assert run_migrations(engine) == []
    engine.dispose()
    assert _rows(path, "SELECT id, attempt_kind FROM quiz_attempts ORDER BY id") == before
    assert len(_rows(path, "SELECT id FROM schema_migrations")) == 2
    assert _rows(path, "SELECT name FROM sqlite_master WHERE name='ds_blanc_sessions'")


def test_migration_on_fresh_create_all_database_is_ddl_noop(tmp_path) -> None:
    from app.database import Base

    path = tmp_path / "fresh.db"
    engine = create_engine(f"sqlite:///{path}")
    Base.metadata.create_all(bind=engine)
    applied, summaries = run_migrations_with_summary(engine)
    engine.dispose()
    assert applied == [SCHEMA_MIGRATION_ID, BACKFILL_MIGRATION_ID]
    assert summaries[SCHEMA_MIGRATION_ID]["columns_added"] == []


def test_migration_handles_database_without_ds_blanc_tables(tmp_path) -> None:
    path = tmp_path / "pre_ds.db"
    con = sqlite3.connect(path)
    con.executescript(OLD_SCHEMA.split("CREATE TABLE generated_ds_blancs")[0])
    con.execute("INSERT INTO modules VALUES (1,'u','m',?,?,?,?,1.0,?)", ("", "", "", "", T))
    con.execute("INSERT INTO quizzes VALUES (1,1,'u',?,?)", (_q("[Demo Mode] Q"), T))
    con.execute("INSERT INTO quiz_attempts VALUES (1,1,1,'u',1,1,100.0,2,'[]',?)", (T,))
    con.commit()
    con.close()
    engine = create_engine(f"sqlite:///{path}")
    applied = run_migrations(engine)
    engine.dispose()
    assert BACKFILL_MIGRATION_ID in applied
    assert _rows(path, "SELECT attempt_kind FROM quiz_attempts") == [("demo",)]
    assert _rows(path, "SELECT mastery_score FROM modules") == [(0.0,)]


def test_migrate_db_cli_dry_run_is_byte_identical_and_real_run_backs_up(tmp_path) -> None:
    import hashlib
    import subprocess
    import sys
    from pathlib import Path

    path = tmp_path / "live.db"
    _old_db(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    script = Path(__file__).resolve().parents[1] / "forge_scripts" / "migrate_db.py"

    dry = subprocess.run([sys.executable, str(script), "--db", str(path), "--dry-run"],
                         capture_output=True, text=True, check=True)
    assert "DRY RUN" in dry.stdout
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest

    real = subprocess.run([sys.executable, str(script), "--db", str(path)],
                          capture_output=True, text=True, check=True)
    backups = list((tmp_path / "backups").glob("live-*.db"))
    assert len(backups) == 1 and "Backup written" in real.stdout
    # The backup is a pre-migration snapshot (same rows, old schema), not a byte copy.
    assert _rows(backups[0], "PRAGMA integrity_check") == [("ok",)]
    assert "attempt_kind" not in {row[1] for row in _rows(backups[0], "PRAGMA table_info(quiz_attempts)")}
    assert _rows(backups[0], "SELECT id, percentage FROM quiz_attempts ORDER BY id") == [
        (1, 100.0), (2, 50.0), (3, 100.0), (4, 100.0)
    ]
    assert _rows(path, "SELECT attempt_kind FROM quiz_attempts WHERE id=1") == [("demo",)]
