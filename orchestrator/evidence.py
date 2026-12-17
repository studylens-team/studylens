"""Shared student memory for the whole platform: the "seen is not mastered" proof rule.

One SQLite file holds everything (the glasses' memory tables, StudyForge's tables, and these).
Every piece of evidence about a concept is one row, with its kind:

- mastery  : proof. An exercise solved ALONE in the glasses (no solution given), or a right answer
             on the FIRST official attempt of a QCM / DS Blanc. Earns official XP.
- gap      : a mistake (glasses) or a wrong answer on an official attempt. A lacuna to work on.
- practice : useful work that is not proof (solved after the solution, a retry). Counts for the
             daily streak only, never for mastery or XP.
- progress : an exercise solved ALONE in the glasses, but the streak is not at 3 yet
             ("1 of 3 to master"). Earns official XP, the concept is "en progrès".
- coverage : a course uploaded, a summary read. "Seen", shown apart from mastery.

Demo content (StudyForge demo mode) is never recorded.
A concept's status = its latest decisive row (mastery or gap); with none, "seen".
"""

import json
import logging
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timedelta, timezone

log = logging.getLogger(__name__)

KINDS = ("mastery", "gap", "progress", "practice", "coverage")
SOLO_XP = 10  # official XP for an exercise solved alone in the glasses

_SCHEMA = """
CREATE TABLE IF NOT EXISTS concept_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id TEXT NOT NULL, module_id INTEGER, concept TEXT NOT NULL,
    kind TEXT NOT NULL, source TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '',
    session_id TEXT NOT NULL DEFAULT '', xp INTEGER NOT NULL DEFAULT 0, at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS ix_evidence_student ON concept_evidence(student_id, concept);
CREATE TABLE IF NOT EXISTS session_summaries (
    student_id TEXT NOT NULL, session_id TEXT NOT NULL, source TEXT NOT NULL,
    module_id INTEGER, data TEXT NOT NULL, at TEXT NOT NULL,
    PRIMARY KEY (student_id, session_id));
CREATE TABLE IF NOT EXISTS platform_state (
    student_id TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
    PRIMARY KEY (student_id, key));
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class _ClosingConnection(sqlite3.Connection):
    """`with` commits (or rolls back) and then closes, so no connection is left open."""

    def __exit__(self, *exc):
        try:
            return super().__exit__(*exc)
        finally:
            self.close()


def db() -> sqlite3.Connection:
    con = sqlite3.connect(os.getenv("DATABASE_PATH") or "studylens.db", factory=_ClosingConnection)
    con.row_factory = sqlite3.Row
    con.executescript(_SCHEMA)
    return con


def norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return " ".join(text.lower().split())


# The model names the same notion differently from one turn to the next ("linear equations",
# "Équation linéaire (réduction et transposition)"...). One notion = one line on the map.
CANONICAL = (
    (("equation", "lineaire", "linear", "premier degre", "1er degre", "transpos"), "équations du premier degré"),
    (("deriv",), "dérivées"),
)


# The canonical names above stay the stored keys; this is only how they read in English.
ENGLISH = {"équations du premier degré": "linear equations", "dérivées": "derivatives"}


def label(concept: str, lang: str) -> str:
    """The concept as the student reads it in the tutor's language ("fr" or "en")."""
    return ENGLISH.get(concept, concept) if lang == "en" else concept


def canonical(concept: str) -> str:
    n = norm(concept)
    for keys, name in CANONICAL:
        if any(k in n for k in keys):
            return name
    return (concept or "").strip()


# --- small per-student state (current module, pending proposal...) -------------------------

def get_state(student_id: str, key: str, default=None):
    with db() as con:
        row = con.execute("SELECT value FROM platform_state WHERE student_id=? AND key=?",
                          (student_id, key)).fetchone()
    return json.loads(row["value"]) if row else default


def set_state(student_id: str, key: str, value) -> None:
    with db() as con:
        if value is None:
            con.execute("DELETE FROM platform_state WHERE student_id=? AND key=?", (student_id, key))
        else:
            con.execute("""INSERT INTO platform_state VALUES (?, ?, ?)
                           ON CONFLICT(student_id, key) DO UPDATE SET value=excluded.value""",
                        (student_id, key, json.dumps(value)))


def current_module(student_id: str):
    return get_state(student_id, "current_module")


# --- evidence ---------------------------------------------------------------------------------

def add(student_id: str, concept: str, kind: str, source: str, detail: str = "",
        module_id=None, session_id: str = "", xp: int = 0) -> None:
    if kind not in KINDS or not concept:
        return
    concept = canonical(concept)
    if module_id is None:
        module_id = current_module(student_id)
    with db() as con:
        con.execute("""INSERT INTO concept_evidence
                       (student_id, module_id, concept, kind, source, detail, session_id, xp, at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (student_id, module_id, concept.strip()[:120], kind, source,
                     str(detail or "")[:300], session_id or "", int(xp), now()))


def solution_given_in_session(student_id: str, session_id: str) -> bool:
    """True when the glasses tutor showed a full solution in this session (hints past the limit)."""
    from backend.harness import memory
    limit = int(memory.get_settings(student_id).get("max_hints") or memory.MAX_HINTS)
    with memory._db() as con:
        row = con.execute("SELECT MAX(count) AS n FROM hints WHERE student_id=? AND session_id=?",
                          (student_id, session_id)).fetchone()
    return bool(row and row["n"] and row["n"] > limit)


def glasses_streak(student_id: str, concept: str) -> dict:
    """{"streak", "mastered", "needed"} of the glasses memory for this concept (3 in a row = mastered)."""
    from backend.harness import memory
    with memory._db() as con:
        row = con.execute("SELECT streak, mastered FROM concepts WHERE student_id=? AND concept=?",
                          (student_id, concept)).fetchone()
    return {"streak": int(row["streak"]) if row else 0, "mastered": bool(row and row["mastered"]),
            "needed": memory.MASTERY_STREAK}


def from_glasses_correct(student_id: str, concept: str, session_id: str) -> str:
    """The glasses confirmed a right answer. After the solution = practice. Solved alone = progress
    (+XP, "1 of 3"), and mastery once the glasses count 3 in a row: seen is not mastered."""
    if solution_given_in_session(student_id, session_id):
        add(student_id, concept, "practice", "glasses", "solved after the solution was shown",
            session_id=session_id)
        return "practice"
    source = "platform" if session_id.startswith("talk-") else "glasses"
    st = glasses_streak(student_id, concept)
    if not st["mastered"]:
        add(student_id, concept, "progress", source,
            f"solved alone, no solution · {st['streak']} of {st['needed']} to master",
            session_id=session_id, xp=SOLO_XP)
        return "progress"
    add(student_id, concept, "mastery", source,
        f"{st['streak']} solved alone in a row: mastered", session_id=session_id, xp=SOLO_XP)
    # The exercise was solved alone: the lacunae worked on in it this session are overcome too.
    with db() as con:
        worked = {r["concept"] for r in con.execute(
            "SELECT DISTINCT concept FROM concept_evidence WHERE student_id=? AND session_id=? AND kind='gap'",
            (student_id, session_id)).fetchall()}
    for other in worked - {canonical(concept)}:
        add(student_id, other, "mastery", source, f"overcome in an exercise solved alone ({concept})",
            session_id=session_id)
    return "mastery"


def from_glasses_mistake(student_id: str, concept: str, mistake: str, kind: str, session_id: str) -> None:
    source = "platform" if session_id.startswith("talk-") else "glasses"
    add(student_id, concept, "gap", source, f"{kind}: {mistake}", session_id=session_id)


def from_quiz_attempt(student_id: str, module_id: int, module_title: str, questions: list,
                      results: list, attempt_kind: str, quiz_mode: str, source: str = "qcm") -> None:
    """A QCM attempt. Official: each right answer is proof, each wrong one a gap (and goes to the
    glasses memory so the tutor recalls it). Practice: practice. Demo: never counted."""
    if quiz_mode == "demo" or attempt_kind == "demo":
        return
    for q, r in zip(questions or [], results or []):
        concept = (q.get("concept") or module_title or "module").strip()
        right = bool(r.get("is_correct"))
        question = str(q.get("question") or "")[:90]
        if attempt_kind == "official":
            add(student_id, concept, "mastery" if right else "gap", source,
                ("first official attempt, right: " if right else "first official attempt, wrong: ") + question,
                module_id=module_id, xp=2 if right else 0)
            if not right:
                try:
                    from backend.harness import memory
                    memory.record_mistake(student_id, concept, f"QCM : {question}")
                except Exception:
                    log.warning("QCM mistake not saved to the glasses memory", exc_info=True)
        else:
            add(student_id, concept, "practice", source, "retry: " + question, module_id=module_id)


def from_document(student_id: str, module_id: int, module_title: str, filename: str) -> None:
    add(student_id, module_title or "module", "coverage", "course", f"course uploaded: {filename}",
        module_id=module_id)


# --- reading it back --------------------------------------------------------------------------

def rows(student_id: str, limit: int = 500) -> list:
    with db() as con:
        return [dict(r) for r in con.execute(
            "SELECT * FROM concept_evidence WHERE student_id=? ORDER BY id DESC LIMIT ?",
            (student_id, limit)).fetchall()]


def concept_map(student_id: str) -> list:
    """[{concept, status: mastered|gap|seen, module_id, last_detail, last_at, proofs, gaps, sources}]

    Glasses mistakes saved before this platform existed (the memory tables) count as gaps too."""
    concepts: dict = {}
    for r in reversed(rows(student_id)):  # oldest first
        r["concept"] = canonical(r["concept"])
        key = norm(r["concept"])
        c = concepts.setdefault(key, {"concept": r["concept"], "status": "seen", "module_id": r["module_id"],
                                      "last_detail": "", "last_at": r["at"], "proofs": 0, "gaps": 0,
                                      "practice": 0, "coverage": 0, "progress": 0, "streak": 0,
                                      "sources": []})
        if r["source"] not in c["sources"]:
            c["sources"].append(r["source"])
        c["last_at"], c["module_id"] = r["at"], r["module_id"] or c["module_id"]
        if r["kind"] == "mastery":
            c["status"], c["proofs"], c["last_detail"] = "mastered", c["proofs"] + 1, r["detail"]
        elif r["kind"] == "gap":
            c["status"], c["gaps"], c["last_detail"] = "gap", c["gaps"] + 1, r["detail"]
        elif r["kind"] == "progress":
            c["status"], c["progress"], c["last_detail"] = "progress", c["progress"] + 1, r["detail"]
            m = re.search(r"(\d+) (?:sur|of) (\d+)", r["detail"])
            if m:
                c["streak"] = int(m.group(1))
        else:
            c[r["kind"]] += 1
            if not c["last_detail"]:
                c["last_detail"] = r["detail"]
    try:
        from backend.harness import memory
        for rec in memory.get_records(student_id):
            name = canonical(rec["concept"])
            key = norm(name)
            if key not in concepts:
                concepts[key] = {"concept": name, "status": "mastered" if rec["mastered"] else "gap",
                                 "module_id": current_module(student_id), "last_detail": rec["mistake_type"],
                                 "last_at": rec["last_seen"], "proofs": 0, "gaps": rec["count"], "practice": 0,
                                 "coverage": 0, "progress": 0, "streak": 0, "sources": ["glasses"]}
    except Exception:
        log.warning("glasses mistakes left out of the concept map", exc_info=True)
    lang = "fr"
    try:
        from backend.harness import memory, wording
        lang = wording.lang_of(memory.get_settings(student_id))
    except Exception:
        log.warning("tutor language unknown: concept names left as stored", exc_info=True)
    for c in concepts.values():
        c["label"] = label(c["concept"], lang)  # what the page shows; "concept" stays the key
    order = {"gap": 0, "progress": 1, "seen": 2, "mastered": 3}
    return sorted(concepts.values(), key=lambda c: (order[c["status"]], c["last_at"]), reverse=False)


def gaps(student_id: str) -> list:
    return [c for c in concept_map(student_id) if c["status"] == "gap"]


def stats(student_id: str) -> dict:
    """XP (official only), level, streak of days with real work, counts per status."""
    all_rows = rows(student_id, 5000)
    xp = sum(r["xp"] for r in all_rows)
    try:  # official DS Blanc XP, counted by StudyForge (QCM XP is already mirrored above, +2 per right answer)
        with db() as con:
            d = con.execute("SELECT COALESCE(SUM(xp),0) AS n FROM ds_blanc_attempts WHERE user_id=? AND attempt_kind='official'",
                            (student_id,)).fetchone()["n"]
        xp += int(d or 0)
    except sqlite3.Error:
        pass
    days = sorted({r["at"][:10] for r in all_rows if r["kind"] in ("mastery", "gap", "progress", "practice")}, reverse=True)
    streak, day = 0, datetime.now(timezone.utc).date()  # rows are stamped in UTC
    if days and days[0] != day.isoformat():
        day = day - timedelta(days=1)  # a streak stays alive until the end of today
    for d in days:
        if d == day.isoformat():
            streak += 1
            day -= timedelta(days=1)
        elif d < day.isoformat():
            break
    cmap = concept_map(student_id)
    level = 1 + xp // 50
    return {"xp": xp, "level": level, "next_level_xp": level * 50, "streak_days": streak,
            "mastered": sum(c["status"] == "mastered" for c in cmap),
            "gaps": sum(c["status"] == "gap" for c in cmap),
            "progress": sum(c["status"] == "progress" for c in cmap),
            "seen": sum(c["status"] == "seen" for c in cmap)}
