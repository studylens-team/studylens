"""Student memory in SQLite: which mistakes each student makes, per concept.

Record shape (same as GET /student/{id}/memory and the dashboard):
    {"concept", "mistake_type", "count", "last_seen", "mastered"}
Mastery rule (contracts/ask.json): a concept is mastered after 3 correct answers in a row,
and a new mistake on it resets that.

Also kept here (Harness only, not in contracts/memory.json):
- mistake_log: every mistake with its session and its kind (inattention, method, habit), per
  student and per concept. A mistake already logged in an earlier session makes a habit.
- hints: how many hints a student has had on one exercise (3 hints, then the solution).
- courses: the teacher's course a student uploaded (POST /courses/upload).
- settings: the rules a parent or teacher set for the tutor (contracts/settings.json).
- traces: what the Harness did on each turn, tool by tool (contracts/trace.json, backend/harness/trace.py).
"""

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone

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
CREATE TABLE IF NOT EXISTS mistake_log (
    student_id TEXT NOT NULL, concept TEXT NOT NULL, mistake_type TEXT NOT NULL,
    error_type TEXT NOT NULL, session_id TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS hints (
    student_id TEXT NOT NULL, exercise_key TEXT NOT NULL, count INTEGER NOT NULL DEFAULT 0,
    session_id TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (student_id, exercise_key));
CREATE TABLE IF NOT EXISTS courses (
    student_id TEXT NOT NULL, title TEXT NOT NULL, text TEXT NOT NULL, uploaded_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS course_methods (
    student_id TEXT NOT NULL, uploaded_at TEXT NOT NULL, title TEXT NOT NULL, method TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings (
    student_id TEXT PRIMARY KEY, data TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS traces (
    student_id TEXT NOT NULL, session_id TEXT NOT NULL, at TEXT NOT NULL, route TEXT NOT NULL,
    mode TEXT NOT NULL, decision TEXT NOT NULL, reply TEXT NOT NULL, total_ms INTEGER NOT NULL,
    steps TEXT NOT NULL);
"""

TRACES_KEPT = 100  # per student: the dashboard shows the latest few

MAX_HINTS = 3  # hints on one exercise before the tutor gives the solution
ERROR_TYPES = ("inattention", "method", "habit")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _ClosingConnection(sqlite3.Connection):
    """`with` commits (or rolls back) and then closes, so no connection is left open."""

    def __exit__(self, *exc):
        try:
            return super().__exit__(*exc)
        finally:
            self.close()


def _db() -> sqlite3.Connection:
    con = sqlite3.connect(os.getenv("DATABASE_PATH") or "studylens.db", factory=_ClosingConnection)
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


def _seed_time(r: dict) -> str:
    """A record's last_seen, or, with "days_ago", that many days before now (so a demo seeded
    the morning of the pitch still says "yesterday")."""
    days = r.get("days_ago")
    if isinstance(days, (int, float)) and not isinstance(days, bool) and days >= 0:
        return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return r["last_seen"]


def seed(data: dict) -> int:
    """Load {"student_id", "records": [...]} (fixtures/demo/memory_seed.json). Returns rows added."""
    student_id = data["student_id"]
    with _db() as con:
        for r in data["records"]:
            r = dict(r, last_seen=_seed_time(r))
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


def log_mistake(student_id: str, concept: str, mistake_type: str, error_type: str,
                session_id: str, when: str = None) -> None:
    """Remember one mistake with its kind and session (the error grid, per student and concept)."""
    with _db() as con:
        con.execute("INSERT INTO mistake_log VALUES (?, ?, ?, ?, ?, ?)",
                    (student_id, concept, mistake_type, error_type, session_id, when or _now()))


def session_mistakes(student_id: str, session_id: str) -> list:
    """[(concept, mistake_type)] logged in this session (for a reworded repeat, backend/harness/similar.py)."""
    with _db() as con:
        rows = con.execute("""SELECT DISTINCT concept, mistake_type FROM mistake_log
                              WHERE student_id = ? AND session_id = ?""", (student_id, session_id)).fetchall()
    return [(r["concept"], r["mistake_type"]) for r in rows]


def seen_in_session(student_id: str, concept: str, mistake_type: str, session_id: str) -> bool:
    with _db() as con:
        row = con.execute(
            """SELECT 1 FROM mistake_log WHERE student_id = ? AND concept = ? AND mistake_type = ?
               AND session_id = ? LIMIT 1""", (student_id, concept, mistake_type, session_id)).fetchone()
    return row is not None


def error_counts(student_id: str) -> dict:
    """{concept: {"inattention": n, "method": n, "habit": n}} from the log."""
    counts = {}
    with _db() as con:
        rows = con.execute(
            """SELECT concept, error_type, COUNT(*) AS n FROM mistake_log WHERE student_id = ?
               GROUP BY concept, error_type""", (student_id,)).fetchall()
    for r in rows:
        counts.setdefault(r["concept"], dict.fromkeys(ERROR_TYPES, 0))[r["error_type"]] = r["n"]
    return counts


def add_hint(student_id: str, exercise_key: str, session_id: str = "") -> int:
    """Count one more hint on this exercise. Returns how many hints it has had, this one included."""
    with _db() as con:
        con.execute(
            """INSERT INTO hints VALUES (?, ?, 1, ?, ?)
               ON CONFLICT(student_id, exercise_key) DO UPDATE
               SET count = count + 1, session_id = excluded.session_id, updated_at = excluded.updated_at""",
            (student_id, exercise_key, session_id, _now()))
        row = con.execute("SELECT count FROM hints WHERE student_id = ? AND exercise_key = ?",
                          (student_id, exercise_key)).fetchone()
    return row["count"]


def hint_keys(student_id: str) -> list:
    """The exercises this student has had hints on, newest first: [(exercise_key, session_id)]."""
    with _db() as con:
        rows = con.execute(
            """SELECT exercise_key, session_id FROM hints WHERE student_id = ?
               ORDER BY updated_at DESC, rowid DESC""", (student_id,)).fetchall()
    return [(r["exercise_key"], r["session_id"]) for r in rows]


def save_course(student_id: str, title: str, text: str) -> dict:
    """Keep the teacher's course a student uploaded. The latest one is the one the tutor follows."""
    when = _now()
    with _db() as con:
        con.execute("INSERT INTO courses VALUES (?, ?, ?, ?)", (student_id, title, text, when))
    return {"student_id": student_id, "title": title, "chars": len(text), "uploaded_at": when}


def save_course_method(student_id: str, uploaded_at: str, title: str, lines: list) -> None:
    """The method lines extracted from one uploaded course (backend/harness/course_method.py)."""
    with _db() as con:
        con.execute("INSERT INTO course_methods VALUES (?, ?, ?, ?)",
                    (student_id, uploaded_at, title, json.dumps(list(lines), ensure_ascii=False)))


def latest_course_method(student_id: str) -> list:
    """The method lines of the course the tutor follows now (the latest upload), or []."""
    latest = latest_course(student_id)
    if not latest:
        return []
    with _db() as con:
        row = con.execute(
            """SELECT method FROM course_methods WHERE student_id = ? AND uploaded_at = ? AND title = ?
               ORDER BY rowid DESC LIMIT 1""", (student_id, latest["uploaded_at"], latest["title"])).fetchone()
    return json.loads(row["method"]) if row else []


def latest_course(student_id: str):
    with _db() as con:
        row = con.execute(
            """SELECT title, text, uploaded_at FROM courses WHERE student_id = ?
               ORDER BY uploaded_at DESC, rowid DESC LIMIT 1""", (student_id,)).fetchone()
    return dict(row) if row else None


# Parent and teacher settings (contracts/settings.json). The pitch says parents set the rules:
# how many hints before the solution, whether the full solution is given at all, which subjects
# the tutor helps with, and the language it speaks. Only the /settings page changes them; the
# app has no call for it.
# The tutor speaks French unless a parent or teacher sets another language on /settings (Adam, Dec 12
# 18:18). An empty language there means: answer in the student's own language. TUTOR_LANGUAGE in .env
# changes the default for every student (the test suite sets English, see tests/conftest.py).
def default_language(env=None) -> str:
    return str((env if env is not None else os.environ).get("TUTOR_LANGUAGE") or "").strip()[:40] or "French"


DEFAULT_LANGUAGE = default_language()
DEFAULT_SETTINGS = {"max_hints": MAX_HINTS, "allow_solution": True, "subjects": [], "language": DEFAULT_LANGUAGE}
HINTS_RANGE = (1, 10)


def clean_settings(data: dict, base: dict = None) -> dict:
    """Merge `data` over `base` (the defaults when None), keeping only known keys with sane values.
    Raises ValueError with a short reason for a value that can't be used."""
    out = dict(base or DEFAULT_SETTINGS)
    data = data or {}
    if "max_hints" in data:
        try:
            n = int(data["max_hints"])
        except (TypeError, ValueError) as exc:
            raise ValueError("max_hints must be a whole number") from exc
        if not HINTS_RANGE[0] <= n <= HINTS_RANGE[1]:
            raise ValueError(f"max_hints must be between {HINTS_RANGE[0]} and {HINTS_RANGE[1]}")
        out["max_hints"] = n
    if "allow_solution" in data:
        v = data["allow_solution"]
        if isinstance(v, str):
            v = v.strip().lower() in ("1", "true", "yes", "on", "oui")
        out["allow_solution"] = bool(v)
    if "subjects" in data:
        v = data["subjects"]
        if isinstance(v, str):
            v = v.split(",")
        if not isinstance(v, (list, tuple)):
            raise ValueError("subjects must be a list of names")
        subjects = []
        for item in v:
            name = str(item).strip()[:40]
            if name and name.lower() not in (x.lower() for x in subjects):
                subjects.append(name)
        out["subjects"] = subjects[:12]
    if "language" in data:
        out["language"] = str(data["language"] or "").strip()[:40]
    return out


def get_settings(student_id: str) -> dict:
    """The student's settings, with the defaults for anything not set."""
    with _db() as con:
        row = con.execute("SELECT data, updated_at FROM settings WHERE student_id = ?",
                          (student_id,)).fetchone()
    if not row:
        return dict(DEFAULT_SETTINGS, updated_at=None)
    try:
        stored = json.loads(row["data"])
    except ValueError:
        stored = {}
    try:
        settings = clean_settings(stored)
    except ValueError:
        settings = dict(DEFAULT_SETTINGS)
    settings["updated_at"] = row["updated_at"]
    return settings


def save_settings(student_id: str, data: dict) -> dict:
    """Change some settings (the keys sent), keep the others. Raises ValueError on a bad value."""
    current = get_settings(student_id)
    current.pop("updated_at", None)
    settings = clean_settings(data, current)
    when = _now()
    with _db() as con:
        con.execute("INSERT OR REPLACE INTO settings VALUES (?, ?, ?)",
                    (student_id, json.dumps(settings), when))
    return dict(settings, updated_at=when)


def save_trace(trace, reply: str) -> None:
    """Keep one turn's trace (backend/harness/trace.py) and drop the oldest past TRACES_KEPT."""
    with _db() as con:
        con.execute("INSERT INTO traces VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (trace.student_id, trace.session_id, _now(), trace.route, trace.mode,
                     trace.decision or "", reply or "", trace.total_ms(), json.dumps(trace.steps)))
        con.execute("""DELETE FROM traces WHERE student_id = ? AND rowid NOT IN (
                         SELECT rowid FROM traces WHERE student_id = ? ORDER BY rowid DESC LIMIT ?)""",
                    (trace.student_id, trace.student_id, TRACES_KEPT))


def get_traces(student_id: str, limit: int = 10) -> list:
    """The latest turns first, as contracts/trace.json describes them."""
    with _db() as con:
        rows = con.execute("""SELECT session_id, at, route, mode, decision, reply, total_ms, steps
                              FROM traces WHERE student_id = ? ORDER BY rowid DESC LIMIT ?""",
                           (student_id, max(1, min(int(limit), 50)))).fetchall()
    return [dict(r, steps=json.loads(r["steps"])) for r in rows]
