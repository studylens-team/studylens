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
