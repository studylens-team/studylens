"""Student memory in SQLite: which mistakes each student makes, per concept.

Record shape (same as GET /student/{id}/memory and the dashboard):
    {"concept", "mistake_type", "count", "last_seen", "mastered"}
Mastery rule (contracts/ask.json): a concept is mastered after 3 correct answers in a row,
and a new mistake on it resets that.
"""

import os
import sqlite3
from datetime import datetime, timezone

MASTERY_STREAK = 3

_SCHEMA = """
CREATE TABLE IF NOT EXISTS mistakes (
    student_id TEXT NOT NULL, concept TEXT NOT NULL, mistake_type TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0, last_seen TEXT NOT NULL,
    PRIMARY KEY (student_id, concept, mistake_type));
CREATE TABLE IF NOT EXISTS concepts (
    student_id TEXT NOT NULL, concept TEXT NOT NULL,
    streak INTEGER NOT NULL DEFAULT 0, mastered INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (student_id, concept));
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY, checks INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS exercises (
    student_id TEXT PRIMARY KEY, expected_answer TEXT);
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(os.getenv("DATABASE_PATH") or "studylens.db")
    con.row_factory = sqlite3.Row
    con.executescript(_SCHEMA)
    return con


def get_records(student_id: str) -> list:
    with _db() as con:
        rows = con.execute(
            """SELECT m.concept, m.mistake_type, m.count, m.last_seen,
                      COALESCE(c.mastered, 0) AS mastered
               FROM mistakes m LEFT JOIN concepts c
                 ON c.student_id = m.student_id AND c.concept = m.concept
               WHERE m.student_id = ? ORDER BY m.count DESC, m.last_seen DESC""",
            (student_id,)).fetchall()
    return [dict(r, mastered=bool(r["mastered"])) for r in rows]


def find(student_id: str, concept: str, mistake_type: str):
    for r in get_records(student_id):
        if r["concept"] == concept and r["mistake_type"] == mistake_type:
            return r
    return None


def record_mistake(student_id: str, concept: str, mistake_type: str, when: str = None) -> dict:
    """Count a mistake and reset the concept's streak. Returns the updated record."""
    when = when or _now()
    with _db() as con:
        con.execute(
            """INSERT INTO mistakes VALUES (?, ?, ?, 1, ?)
               ON CONFLICT(student_id, concept, mistake_type)
               DO UPDATE SET count = count + 1, last_seen = excluded.last_seen""",
            (student_id, concept, mistake_type, when))
        con.execute(
            """INSERT INTO concepts VALUES (?, ?, 0, 0)
               ON CONFLICT(student_id, concept) DO UPDATE SET streak = 0, mastered = 0""",
            (student_id, concept))
    return find(student_id, concept, mistake_type)


def record_correct(student_id: str, concept: str) -> dict:
    """Count a correct answer. Returns {"streak", "mastered"} for the concept."""
    with _db() as con:
        con.execute(
            """INSERT INTO concepts VALUES (?, ?, 1, 0)
               ON CONFLICT(student_id, concept) DO UPDATE SET streak = streak + 1""",
            (student_id, concept))
        con.execute(
            # Mastery stays until a new mistake (record_mistake resets it).
            "UPDATE concepts SET mastered = (mastered OR streak >= ?) WHERE student_id = ? AND concept = ?",
            (MASTERY_STREAK, student_id, concept))
        row = con.execute(
            "SELECT streak, mastered FROM concepts WHERE student_id = ? AND concept = ?",
            (student_id, concept)).fetchone()
    return {"streak": row["streak"], "mastered": bool(row["mastered"])}


def weakest(student_id: str):
    """The not-yet-mastered record with the most mistakes, or None."""
    for r in get_records(student_id):
        if not r["mastered"]:
            return r
    return None


def next_check_attempt(session_id: str) -> int:
    """How many checks this session had before this one (0 for the first)."""
    with _db() as con:
        row = con.execute("SELECT checks FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
        before = row["checks"] if row else 0
        con.execute(
            """INSERT INTO sessions VALUES (?, 1)
               ON CONFLICT(session_id) DO UPDATE SET checks = checks + 1""", (session_id,))
    return before


def seed(data: dict) -> int:
    """Load {"student_id", "records": [...]} (fixtures/demo/memory_seed.json). Returns rows added."""
    student_id = data["student_id"]
    with _db() as con:
        for r in data["records"]:
            con.execute(
                """INSERT INTO mistakes VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(student_id, concept, mistake_type)
                   DO UPDATE SET count = excluded.count, last_seen = excluded.last_seen""",
                (student_id, r["concept"], r["mistake_type"], r["count"], r["last_seen"]))
            con.execute(
                """INSERT INTO concepts VALUES (?, ?, 0, ?)
                   ON CONFLICT(student_id, concept) DO UPDATE SET mastered = excluded.mastered""",
                (student_id, r["concept"], int(bool(r.get("mastered")))))
    return len(data["records"])


def save_expected_answer(student_id: str, expected_answer) -> None:
    """Keep the answer of the student's latest exercise on the server, for the hint check."""
    with _db() as con:
        con.execute(
            """INSERT INTO exercises VALUES (?, ?)
               ON CONFLICT(student_id) DO UPDATE SET expected_answer = excluded.expected_answer""",
            (student_id, expected_answer or None))


def last_expected_answer(student_id: str):
    with _db() as con:
        row = con.execute("SELECT expected_answer FROM exercises WHERE student_id = ?",
                          (student_id,)).fetchone()
    return row["expected_answer"] if row else None
