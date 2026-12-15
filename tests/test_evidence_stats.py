"""The daily streak and XP in orchestrator/evidence.stats."""

from datetime import datetime, timedelta, timezone

import pytest


@pytest.fixture
def evidence(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "glasses.db"))
    from orchestrator import evidence

    return evidence


def _row(evidence, student, kind, days_ago, xp=0):
    at = (datetime.now(timezone.utc) - timedelta(days=days_ago)).strftime("%Y-%m-%dT12:00:00Z")
    with evidence.db() as con:
        con.execute("INSERT INTO concept_evidence (student_id, concept, kind, source, xp, at) VALUES (?,?,?,?,?,?)",
                    (student, "dérivées", kind, "test", xp, at))


@pytest.mark.parametrize("days,kind,expected", [
    ([0, 1, 2], "mastery", 3),
    ([1, 2], "practice", 2),  # nothing yet today: the streak lives until the end of the day
    ([0, 2], "gap", 1),  # a missed day breaks it
    ([3], "mastery", 0),
    ([0, 1], "coverage", 0),  # reading a course is not work for the streak
])
def test_streak_counts_days_of_real_work(evidence, days, kind, expected):
    for d in days:
        _row(evidence, "s", kind, d)
    assert evidence.stats("s")["streak_days"] == expected


def test_xp_and_level(evidence):
    _row(evidence, "s", "progress", 1, xp=25)  # rows come in the order they happened
    _row(evidence, "s", "mastery", 0, xp=30)
    got = evidence.stats("s")
    assert (got["xp"], got["level"], got["next_level_xp"]) == (55, 2, 100)
    assert got["mastered"] == 1


QUESTIONS = [{"concept": "dérivées", "question": "(x²)' = ?"}, {"concept": "dérivées", "question": "(3x)' = ?"}]
RESULTS = [{"is_correct": True}, {"is_correct": False}]


def _kinds(evidence, student):
    return sorted((r["kind"], r["xp"]) for r in evidence.rows(student))


def test_official_quiz_counts_proof_and_gaps(evidence):
    evidence.from_quiz_attempt("q", 1, "Analyse", QUESTIONS, RESULTS, "official", "normal")
    assert _kinds(evidence, "q") == [("gap", 0), ("mastery", 2)]
    from backend.harness import memory

    # the wrong answer also reaches the glasses memory, so the tutor recalls it
    assert [r["concept"] for r in memory.get_records("q")] == ["dérivées"]


def test_practice_quiz_is_practice_only(evidence):
    evidence.from_quiz_attempt("p", 1, "Analyse", QUESTIONS, RESULTS, "practice", "normal")
    assert _kinds(evidence, "p") == [("practice", 0), ("practice", 0)]
    assert evidence.stats("p")["xp"] == 0


@pytest.mark.parametrize("kind,mode", [("demo", "normal"), ("official", "demo")])
def test_demo_quiz_is_never_recorded(evidence, kind, mode):
    evidence.from_quiz_attempt("d", 1, "Analyse", QUESTIONS, RESULTS, kind, mode)
    assert evidence.rows("d") == []


def test_unknown_kind_or_empty_concept_is_ignored(evidence):
    evidence.add("x", "dérivées", "rumour", "test")
    evidence.add("x", "", "mastery", "test")
    assert evidence.rows("x") == []


def test_glasses_right_answer_after_the_solution_is_practice(evidence, monkeypatch):
    monkeypatch.setattr(evidence, "solution_given_in_session", lambda s, sess: True)
    assert evidence.from_glasses_correct("g", "dérivées", "sess-1") == "practice"
    assert _kinds(evidence, "g") == [("practice", 0)]


def test_glasses_right_answer_alone_is_progress_until_mastered(evidence, monkeypatch):
    assert evidence.from_glasses_correct("g2", "dérivées", "sess-2") == "progress"
    assert _kinds(evidence, "g2") == [("progress", evidence.SOLO_XP)]
    evidence.from_glasses_mistake("g2", "limites", "oubli du signe", "inattention", "sess-2")
    monkeypatch.setattr(evidence, "glasses_streak", lambda s, c: {"streak": 3, "mastered": True, "needed": 3})
    assert evidence.from_glasses_correct("g2", "dérivées", "sess-2") == "mastery"
    statuses = {c["concept"]: c["status"] for c in evidence.concept_map("g2")}
    assert statuses == {"dérivées": "mastered", "limites": "mastered"}  # the gap worked on is overcome too
