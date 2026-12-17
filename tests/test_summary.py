"""End-of-session summaries (orchestrator/summary.py): what was worked on and the next step,
in the tutor's language."""

import pytest


@pytest.fixture
def ev(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "glasses.db"))
    from orchestrator import evidence, summary

    return evidence, summary


@pytest.fixture
def french(monkeypatch):
    from backend.harness import memory

    monkeypatch.setitem(memory.DEFAULT_SETTINGS, "language", "French")


def test_no_session_or_nothing_done_gives_no_summary(ev):
    _, summary = ev
    assert summary.end_session("s", "") == {}
    assert summary.end_session("s", "empty-session") == {}
    assert summary.latest("s") == []


@pytest.mark.parametrize("detail,expected", [
    ("solved alone, no solution · 1 of 3 to master", "2 more wins alone on “derivatives”"),
    ("solved alone, no solution · 2 of 3 to master", "1 more win alone on “derivatives”"),
    ("réussi seul, sans solution · 1 sur 3 pour maîtriser", "2 more wins alone"),  # written before Dec 15
])
def test_progress_counts_the_wins_left(ev, detail, expected):
    evidence, summary = ev
    evidence.add("s", "dérivées", "progress", "glasses", detail, session_id="sess")
    data = summary.end_session("s", "sess")
    assert data["next_step"].startswith(expected)
    assert data["solved_alone"] == ["derivatives"]  # stored as "dérivées", shown in English


@pytest.mark.parametrize("detail,expected", [
    ("solved alone, no solution · 1 of 3 to master", "Encore 2 réussites seul"),
    ("réussi seul, sans solution · 2 sur 3 pour maîtriser", "Encore 1 réussite seul"),
])
def test_progress_counts_the_wins_left_in_french(ev, french, detail, expected):
    evidence, summary = ev
    evidence.add("s", "dérivées", "progress", "glasses", detail, session_id="sess")
    assert summary.end_session("s", "sess")["next_step"].startswith(expected)


def test_a_gap_left_open_points_to_an_exercise(ev):
    evidence, summary = ev
    evidence.add("s", "limites", "gap", "glasses", "inattention: signe", session_id="sess")
    data = summary.end_session("s", "sess")
    assert data["lacunae"] == ["limites"]
    assert data["next_step"] == "Redo an exercise on “limites”, then a targeted QCM."


def test_a_gap_left_open_points_to_an_exercise_in_french(ev, french):
    evidence, summary = ev
    evidence.add("s", "limites", "gap", "glasses", "inattention: signe", session_id="sess")
    assert summary.end_session("s", "sess")["next_step"] == "Refaire un exercice sur « limites », puis un QCM ciblé."


def test_mastery_moves_on_and_is_read_back(ev):
    evidence, summary = ev
    evidence.add("s", "limites", "gap", "glasses", "inattention: signe", session_id="sess")
    evidence.add("s", "limites", "mastery", "glasses", "3 solved alone in a row", session_id="sess")
    data = summary.end_session("s", "sess", "glasses")
    assert data["lacunae"] == [] and data["solved_alone"] == ["limites"]
    assert data["next_step"].startswith("Move on to the module's next topic")
    summary.end_session("s", "sess", "glasses")  # ending twice keeps one summary
    back = summary.latest("s")
    assert len(back) == 1 and back[0]["session_id"] == "sess" and back[0]["next_step"] == data["next_step"]


def test_the_map_reads_the_streak_in_old_and_new_details(ev):
    evidence, _ = ev
    evidence.add("s", "dérivées", "progress", "glasses", "réussi seul, sans solution · 1 sur 3 pour maîtriser")
    evidence.add("s", "limites", "progress", "glasses", "solved alone, no solution · 2 of 3 to master")
    streaks = {c["concept"]: c["streak"] for c in evidence.concept_map("s")}
    assert streaks == {"dérivées": 1, "limites": 2}
