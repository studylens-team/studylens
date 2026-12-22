"""End-of-session summary: what the student worked on, the mistakes and their kind, what was solved
alone, the lacunae, and the next step. Written when a glasses session ends (the live socket closes)
or when a QCM is finished, and read back by both sides: the glasses recall it at the next session,
the platform shows it and plans with it."""

import json
import re

from orchestrator import evidence

# "1 of 3" in new progress details, "1 sur 3" in those written by earlier versions.
PROGRESS = re.compile(r"(\d+) (?:sur|of) (\d+)")


def _english(student_id: str) -> bool:
    """The summary is written in the tutor's language, like the chat."""
    from backend.harness import memory, wording
    return wording.lang_of(memory.get_settings(student_id)) == "en"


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
    english = _english(student_id)
    if progress:
        last = progress[-1]
        m = PROGRESS.search(last["detail"] or "")
        left = max(1, int(m.group(2)) - int(m.group(1))) if m else 2
        if english:
            wins = "1 more win" if left == 1 else f"{left} more wins"
            next_step = (f"{wins} alone on “{last['concept']}” to master it: "
                         "the targeted exercise now, then a QCM in 2 days (spaced repetition).")
        else:
            wins = "1 réussite" if left == 1 else f"{left} réussites"
            next_step = (f"Encore {wins} seul sur « {last['concept']} » pour la maîtriser : "
                         "l'exercice ciblé maintenant, puis un QCM dans 2 jours (répétition espacée).")
    elif lacunae:
        next_step = (f"Redo an exercise on “{lacunae[0]}”, then a targeted QCM." if english else
                     f"Refaire un exercice sur « {lacunae[0]} », puis un QCM ciblé.")
    elif alone:
        next_step = ("Move on to the module's next topic, with a review QCM in 2 days (spaced repetition)."
                     if english else
                     "Passer à la notion suivante du module, et un QCM de révision dans 2 jours (répétition espacée).")
    else:
        next_step = ("Pick the exercise up where it stopped." if english else
                     "Reprendre l'exercice là où il s'est arrêté.")
    data = {"source": source, "module_id": evidence.current_module(student_id),
            "concepts_worked": worked,
            "errors": [{"concept": e["concept"], "mistake": e["mistake_type"], "type": e["error_type"]} for e in errors],
            "solved_alone": alone, "lacunae": lacunae, "open_questions": [], "next_step": next_step}
    if english:  # the summary is only ever shown, and shown in the tutor's language
        data = _in_english(data)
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
    english = bool(rows) and _english(student_id)
    out = []
    for r in rows:
        data = json.loads(r["data"])
        out.append({"session_id": r["session_id"], "source": r["source"], "at": r["at"],
                    **(_in_english(data) if english else data)})
    return out


def _in_english(data: dict) -> dict:
    """A summary as an English page shows it: concept keys are stored in French (evidence.CANONICAL)."""
    name = lambda c: evidence.label(c, "en")  # noqa: E731
    for key in ("concepts_worked", "solved_alone", "lacunae"):
        data[key] = [name(c) for c in data.get(key) or []]
    data["errors"] = [dict(e, concept=name(e.get("concept", ""))) for e in data.get("errors") or []]
    step = data.get("next_step") or ""
    for french, english in evidence.ENGLISH.items():
        step = step.replace(french, english)
    data["next_step"] = step
    return data
