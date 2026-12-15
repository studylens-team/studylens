"""End-of-session summary: what the student worked on, the mistakes and their kind, what was solved
alone, the lacunae, and the next step. Written when a glasses session ends (the live socket closes)
or when a QCM is finished, and read back by both sides: the glasses recall it at the next session,
the platform shows it and plans with it."""

import json
import re

from orchestrator import evidence


def end_session(student_id: str, session_id: str, source: str = "glasses") -> dict:
    if not session_id:
        return {}
    with evidence.db() as con:
        ev = [dict(r) for r in con.execute(
            "SELECT * FROM concept_evidence WHERE student_id=? AND session_id=? ORDER BY id",
            (student_id, session_id)).fetchall()]
        try:
            errors = [dict(r) for r in con.execute(
                "SELECT concept, mistake_type, error_type FROM mistake_log WHERE student_id=? AND session_id=?",
                (student_id, session_id)).fetchall()]
        except Exception:
            errors = []
    if not ev and not errors:
        return {}
    for e in ev + errors:
        e["concept"] = evidence.canonical(e["concept"])
    worked = sorted({e["concept"] for e in ev} | {e["concept"] for e in errors})
    mastered = {e["concept"] for e in ev if e["kind"] == "mastery"}
    alone = sorted(mastered | {e["concept"] for e in ev if e["kind"] == "progress"})
    lacunae = sorted({e["concept"] for e in ev if e["kind"] == "gap"} - mastered) or \
        sorted({e["concept"] for e in errors} - mastered)
    progress = [e for e in ev if e["kind"] == "progress"]
    if progress:
        last = progress[-1]
        m = re.search(r"(\d+) sur (\d+)", last["detail"] or "")
        left = max(1, int(m.group(2)) - int(m.group(1))) if m else 2
        wins = "1 réussite" if left == 1 else f"{left} réussites"
        next_step = (f"Encore {wins} seul sur « {last['concept']} » pour la maîtriser : "
                     "l'exercice ciblé maintenant, puis un QCM dans 2 jours (répétition espacée).")
    elif lacunae:
        next_step = f"Refaire un exercice sur « {lacunae[0]} », puis un QCM ciblé."
    elif alone:
        next_step = "Passer à la notion suivante du module, et un QCM de révision dans 2 jours (répétition espacée)."
    else:
        next_step = "Reprendre l'exercice là où il s'est arrêté."
    data = {"source": source, "module_id": evidence.current_module(student_id),
            "concepts_worked": worked,
            "errors": [{"concept": e["concept"], "mistake": e["mistake_type"], "type": e["error_type"]} for e in errors],
            "solved_alone": alone, "lacunae": lacunae, "open_questions": [], "next_step": next_step}
    with evidence.db() as con:
        con.execute("""INSERT INTO session_summaries VALUES (?, ?, ?, ?, ?, ?)
                       ON CONFLICT(student_id, session_id) DO UPDATE SET data=excluded.data, at=excluded.at""",
                    (student_id, session_id, source, data["module_id"], json.dumps(data, ensure_ascii=False),
                     evidence.now()))
    return data


def latest(student_id: str, limit: int = 5) -> list:
    with evidence.db() as con:
        rows = con.execute("SELECT session_id, source, at, data FROM session_summaries WHERE student_id=? "
                           "ORDER BY at DESC LIMIT ?", (student_id, limit)).fetchall()
    return [{"session_id": r["session_id"], "source": r["source"], "at": r["at"], **json.loads(r["data"])}
            for r in rows]
