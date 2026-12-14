"""Deterministic study planner behaviour."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.models import DSBlancAttempt, GeneratedDSBlanc
from app.timeutil import utcnow
from forge_tests.support import create_module


def _plan(client, headers, module_id, *, days=14, hours=10.0, weak=""):
    # Pin the planner's "today" so the tests don't depend on host vs UTC midnight.
    exam = date.today() + timedelta(days=days)
    response = client.post(
        f"/api/modules/{module_id}/study-plan/",
        json={
            "exam_date": exam.isoformat(),
            "available_hours": hours,
            "weak_topics": weak,
            "today": date.today().isoformat(),
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json(), exam


def _add_ds_attempt(db, module_id, user_id, kind, concepts, *, submitted_at=None):
    exam = GeneratedDSBlanc(
        module_id=module_id,
        user_id=user_id,
        mode="generated",
        title="DS",
        duration_minutes=30,
        difficulty="medium",
        instructions="x",
    )
    db.add(exam)
    db.flush()
    db.add(
        DSBlancAttempt(
            exam_id=exam.id,
            module_id=module_id,
            user_id=user_id,
            possible_points=10,
            score=2,
            percentage=20,
            attempt_kind=kind,
            results_json=[{"exercise_index": 0, "weak_concepts": concepts}],
            submitted_at=submitted_at or utcnow(),
        )
    )
    db.commit()


def test_no_consecutive_duplicates_and_dates_in_window(client, headers):
    module = create_module(client, headers, important_topics="Entropy, Carnot cycle, Enthalpy")
    plan, exam = _plan(client, headers, module["id"], days=10, hours=10)
    sessions = plan["sessions"]
    topics = [s["topic"] for s in sessions]
    assert all(a != b for a, b in zip(topics, topics[1:])), topics
    dates = [date.fromisoformat(s["date"]) for s in sessions]
    assert dates == sorted(dates)
    assert all(date.today() <= d < exam for d in dates)
    assert dates[0] == date.today()
    assert plan["days_until_exam"] == 10
    assert abs(plan["total_hours"] - 10) <= 0.01
    assert all(0.5 <= s["hours"] <= 1.5 for s in sessions)


def test_weak_topic_gets_more_sessions_than_core_topic(client, headers):
    module = create_module(client, headers, important_topics="Core A, Core B")
    plan, _ = _plan(client, headers, module["id"], days=20, hours=12, weak="Weak X")
    by_topic = {t["topic"]: t for t in plan["topics"]}
    assert by_topic["Weak X"]["source"] == "listed"
    assert by_topic["Weak X"]["sessions"] > by_topic["Core A"]["sessions"]
    assert by_topic["Core A"]["sessions"] >= 1 and by_topic["Core B"]["sessions"] >= 1


def test_last_session_is_mock_exam_and_activities_vary(client, headers):
    module = create_module(client, headers, important_topics="A, B, C")
    plan, _ = _plan(client, headers, module["id"], days=12, hours=12)
    activities = [s["activity"] for s in plan["sessions"]]
    assert activities[-1] == "mock_exam"
    assert activities[-2] == "final_review"
    assert {"learn", "practice", "review"} <= set(activities)
    # first touch of each topic is a "learn" session
    seen = set()
    for s in plan["sessions"][:-2]:
        assert (s["activity"] == "learn") == (s["topic"] not in seen)
        seen.add(s["topic"])
    assert all(s["reason"] for s in plan["sessions"])


def test_short_plans_have_no_mock_when_fewer_than_three_sessions(client, headers):
    module = create_module(client, headers, important_topics="A, B")
    plan, _ = _plan(client, headers, module["id"], days=5, hours=2)
    assert len(plan["sessions"]) == 2
    assert "mock_exam" not in [s["activity"] for s in plan["sessions"]]


def test_exam_today_or_past_returns_single_final_review(client, headers):
    module = create_module(client, headers)
    for days in (0, -3):
        exam = date.today() + timedelta(days=days)
        response = client.post(
            f"/api/modules/{module['id']}/study-plan/",
            json={"exam_date": exam.isoformat(), "available_hours": 5},
            headers=headers,
        )
        assert response.status_code == 200
        body = response.json()
        assert len(body["sessions"]) == 1
        session = body["sessions"][0]
        assert session["activity"] == "final_review"
        assert session["date"] == date.today().isoformat()
        assert body["days_until_exam"] == 0


def test_tomorrow_exam_single_study_day(client, headers):
    module = create_module(client, headers, important_topics="A, B")
    plan, _ = _plan(client, headers, module["id"], days=1, hours=3)
    assert {s["date"] for s in plan["sessions"]} == {date.today().isoformat()}
    assert abs(plan["total_hours"] - 3) <= 0.01


def test_weak_concepts_only_from_official_ds_attempts(client, headers, unique_user_id, db_session):
    module = create_module(client, headers, important_topics="Core")
    mid = module["id"]
    _add_ds_attempt(db_session, mid, unique_user_id, "official", ["Fourier series"])
    for kind in ("practice", "demo", "late"):
        _add_ds_attempt(db_session, mid, unique_user_id, kind, [f"Ignored {kind}"])
    plan, _ = _plan(client, headers, mid, days=10, hours=8)
    topics = {t["topic"]: t for t in plan["topics"]}
    assert topics["Fourier series"]["source"] == "ds_blanc"
    assert not any(name.startswith("Ignored") for name in topics)
    reasons = {s["topic"]: s["reason"] for s in plan["sessions"]}
    assert reasons["Fourier series"] == "Missed in your DS Blanc"


def test_dedupe_is_case_insensitive_and_capped(client, headers):
    module = create_module(client, headers, important_topics="entropy, " + ", ".join(f"T{i}" for i in range(12)))
    plan, _ = _plan(client, headers, module["id"], days=30, hours=20, weak="Entropy")
    names = [t["topic"] for t in plan["topics"]]
    assert names.count("Entropy") == 1 and "entropy" not in names
    assert len(names) <= 8


def test_plan_is_deterministic(client, headers):
    module = create_module(client, headers, important_topics="A, B, C, D")
    first, _ = _plan(client, headers, module["id"], days=9, hours=7.5, weak="B")
    second, _ = _plan(client, headers, module["id"], days=9, hours=7.5, weak="B")
    assert first == second


def test_fractional_and_large_hours_sum_to_request(client, headers):
    module = create_module(client, headers, important_topics="A, B")
    for hours in (2.3, 7.7, 40.0):
        plan, _ = _plan(client, headers, module["id"], days=7, hours=hours)
        assert abs(plan["total_hours"] - hours) <= 0.01
        assert all(0.4 <= s["hours"] <= 1.6 for s in plan["sessions"])


def test_fallback_to_module_title(client, headers):
    module = create_module(client, headers, title="Thermo")
    plan, _ = _plan(client, headers, module["id"], days=6, hours=2)
    assert {s["topic"] for s in plan["sessions"]} == {"Thermo"}


def test_weights_are_proportional_and_core_topics_are_spread(client, headers):
    module = create_module(client, headers, important_topics="Carnot, Enthalpy, Gibbs, Helmholtz")
    plan, _ = _plan(client, headers, module["id"], days=20, hours=12, weak="Entropy, Maxwell")
    by_topic = {t["topic"]: t["sessions"] for t in plan["topics"]}
    # 10 study sessions, weights 3,3,1,1,1,1 -> 3,3,1,1,1,1: a listed weak topic gets ~3x a core topic.
    assert by_topic["Entropy"] == by_topic["Maxwell"] == 3
    assert all(by_topic[t] == 1 for t in ("Carnot", "Enthalpy", "Gibbs", "Helmholtz"))
    study = [s["topic"] for s in plan["sessions"] if s["activity"] in {"learn", "practice", "review"}]
    assert all(a != b for a, b in zip(study, study[1:])), study
    # Not a front-loaded A,B,A,B,A,B block: a core topic appears within the first four sessions.
    assert any(t in {"Carnot", "Enthalpy", "Gibbs", "Helmholtz"} for t in study[:4]), study


def test_hours_beyond_a_realistic_day_are_capped_with_a_note(client, headers):
    module = create_module(client, headers, important_topics="A, B, C")
    plan, _ = _plan(client, headers, module["id"], days=1, hours=40)
    assert plan["total_hours"] == 6.0
    assert "6 of 40 h" in plan["note"]
    assert len(plan["sessions"]) <= 4
    assert {s["date"] for s in plan["sessions"]} == {date.today().isoformat()}
    normal, _ = _plan(client, headers, module["id"], days=7, hours=10)
    assert normal["note"] is None


def test_client_today_shifts_the_plan_and_is_validated(client, headers):
    module = create_module(client, headers, important_topics="A, B")
    server_today = datetime.now(timezone.utc).date()
    exam = server_today + timedelta(days=10)
    url = f"/api/modules/{module['id']}/study-plan/"
    body = {"exam_date": exam.isoformat(), "available_hours": 5}
    shifted = client.post(url, json={**body, "today": (server_today + timedelta(days=1)).isoformat()}, headers=headers)
    assert shifted.status_code == 200
    assert shifted.json()["sessions"][0]["date"] == (server_today + timedelta(days=1)).isoformat()
    assert shifted.json()["days_until_exam"] == 9
    too_far = client.post(url, json={**body, "today": (server_today + timedelta(days=2)).isoformat()}, headers=headers)
    assert too_far.status_code == 422
