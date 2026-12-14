"""Aggregated dashboard endpoint."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from app.models import DSBlancAttempt, GeneratedDSBlanc, Quiz, QuizAttempt
from forge_tests.support import create_module

QUESTIONS = [{"question": "Q", "options": ["A", "B"], "correct_answer": "A", "explanation": "", "source": None}]


def _server_today() -> date:
    return datetime.now(timezone.utc).date()


def _quiz_attempt(db, module_id, user_id, kind, at, pct=50.0):
    quiz = Quiz(module_id=module_id, user_id=user_id, questions_json=QUESTIONS, mode="generated")
    db.add(quiz)
    db.flush()
    attempt = QuizAttempt(
        quiz_id=quiz.id, module_id=module_id, user_id=user_id, score=1, total=2,
        percentage=pct, xp=2 if kind == "official" else 0, answers_json=[],
        attempt_kind=kind, created_at=at,
    )
    db.add(attempt)
    db.commit()
    return attempt


def _ds_attempt(db, module_id, user_id, kind, at, title="DS Blanc 1"):
    exam = GeneratedDSBlanc(
        module_id=module_id, user_id=user_id, mode="generated", title=title,
        duration_minutes=30, difficulty="medium", instructions="x",
    )
    db.add(exam)
    db.flush()
    attempt = DSBlancAttempt(
        exam_id=exam.id, module_id=module_id, user_id=user_id, possible_points=10, score=6,
        percentage=60.0, xp=5 if kind == "official" else 0, attempt_kind=kind,
        results_json=[], submitted_at=at,
    )
    db.add(attempt)
    db.commit()
    return attempt


def _exam(client, headers, module_id, days, title="Final"):
    r = client.post(
        f"/api/modules/{module_id}/exams/",
        json={"title": title, "exam_date": (_server_today() + timedelta(days=days)).isoformat()},
        headers=headers,
    )
    assert r.status_code == 200
    return r.json()


def test_requires_user_header(client):
    assert client.get("/api/dashboard/").status_code == 422


def test_empty_account(client, headers):
    body = client.get("/api/dashboard/", headers=headers).json()
    assert body["today"] == _server_today().isoformat()
    assert body["modules"] == [] and body["recent_activity"] == [] and body["today_plan"] == []


def test_module_payload_matches_per_module_endpoints(client, headers, unique_user_id, db_session):
    now = datetime.utcnow()
    modules = [create_module(client, headers, title=f"M{i}") for i in range(3)]
    _quiz_attempt(db_session, modules[0]["id"], unique_user_id, "official", now)
    _quiz_attempt(db_session, modules[0]["id"], unique_user_id, "demo", now - timedelta(minutes=1))
    _ds_attempt(db_session, modules[1]["id"], unique_user_id, "official", now)
    _exam(client, headers, modules[2]["id"], 10)
    body = client.get("/api/dashboard/", headers=headers).json()
    expected_order = [m["id"] for m in client.get("/api/modules/", headers=headers).json()]
    assert [e["module"]["id"] for e in body["modules"]] == expected_order
    for entry in body["modules"]:
        base = f"/api/modules/{entry['module']['id']}"
        assert entry["module"] == client.get(f"{base}", headers=headers).json()
        assert entry["xp"] == client.get(f"{base}/xp/", headers=headers).json()
        assert entry["progress"] == client.get(f"{base}/progress/", headers=headers).json()
        assert entry["exams"] == client.get(f"{base}/exams/", headers=headers).json()
        assert entry["attempts"] == client.get(f"{base}/attempts/", headers=headers).json()


def test_other_users_modules_excluded(client, headers, db_session):
    create_module(client, headers, title="Mine")
    other = {"X-User-Id": "someone-else"}
    other_module = create_module(client, other, title="Theirs")
    _quiz_attempt(db_session, other_module["id"], "someone-else", "official", datetime.utcnow())
    body = client.get("/api/dashboard/", headers=headers).json()
    assert [e["module"]["title"] for e in body["modules"]] == ["Mine"]
    assert body["recent_activity"] == []


def test_recent_activity_includes_demo_and_ds_ordered_and_limited(client, headers, unique_user_id, db_session):
    module = create_module(client, headers, title="Physics")
    mid = module["id"]
    base = datetime.utcnow() - timedelta(hours=1)
    _quiz_attempt(db_session, mid, unique_user_id, "demo", base + timedelta(minutes=1))
    _ds_attempt(db_session, mid, unique_user_id, "demo", base + timedelta(minutes=2), title="Demo DS")
    body = client.get("/api/dashboard/", headers=headers).json()
    activity = body["recent_activity"]
    assert [(a["kind"], a["attempt_kind"]) for a in activity] == [("ds_blanc", "demo"), ("quiz", "demo")]
    assert activity[0]["title"] == "Demo DS" and activity[0]["module_title"] == "Physics"
    assert activity[0]["possible"] == 10 and activity[0]["percentage"] == 60.0

    for i in range(8):
        _quiz_attempt(db_session, mid, unique_user_id, "practice", base + timedelta(minutes=10 + i))
    for i in range(8):
        _ds_attempt(db_session, mid, unique_user_id, "official", base + timedelta(minutes=30 + i))
    activity = client.get("/api/dashboard/", headers=headers).json()["recent_activity"]
    assert len(activity) == 10
    stamps = [a["submitted_at"] for a in activity]
    assert stamps == sorted(stamps, reverse=True)
    assert all(a["kind"] == "ds_blanc" for a in activity[:8])


def test_today_validation(client, headers):
    today = _server_today()
    for offset, status in ((0, 200), (1, 200), (-1, 200), (2, 422), (-2, 422)):
        r = client.get("/api/dashboard/", params={"today": (today + timedelta(days=offset)).isoformat()}, headers=headers)
        assert r.status_code == status, offset
    assert client.get("/api/dashboard/", params={"today": "nope"}, headers=headers).status_code == 422


def test_today_plan_is_stable_and_scoped(client, headers):
    near = create_module(client, headers, title="Near", important_topics="A, B")
    far = create_module(client, headers, title="Far", important_topics="C")
    create_module(client, headers, title="NoExam")
    _exam(client, headers, near["id"], 9, title="Later")
    _exam(client, headers, near["id"], 5, title="Nearest")
    _exam(client, headers, far["id"], 90)
    first = client.get("/api/dashboard/", headers=headers).json()
    second = client.get("/api/dashboard/", headers=headers).json()
    assert first["today_plan"] == second["today_plan"]
    plan = first["today_plan"]
    assert plan and all(s["module_id"] == near["id"] for s in plan)
    assert all(s["date"] == first["today"] and s["exam_title"] == "Nearest" and s["days_left"] == 5 for s in plan)
    assert {"topic", "hours", "activity", "reason", "module_title", "exam_date"} <= plan[0].keys()


def test_today_plan_exam_today_is_final_review(client, headers):
    module = create_module(client, headers)
    _exam(client, headers, module["id"], 0)
    plan = client.get("/api/dashboard/", headers=headers).json()["today_plan"]
    assert [s["activity"] for s in plan] == ["final_review"]


def test_today_param_shifts_today_plan(client, headers):
    module = create_module(client, headers, important_topics="A, B")
    _exam(client, headers, module["id"], 5)
    tomorrow = (_server_today() + timedelta(days=1)).isoformat()
    body = client.get(f"/api/dashboard/?today={tomorrow}", headers=headers).json()
    assert body["today"] == tomorrow
    assert body["today_plan"] and all(s["date"] == tomorrow for s in body["today_plan"])
    assert body["today_plan"][0]["days_left"] == 4


def test_recent_activity_excludes_other_users_ds_and_keeps_unknown_provenance(
    client, headers, unique_user_id, db_session
):
    mine = create_module(client, headers)
    other_headers = {"X-User-Id": "someone-else-ds"}
    theirs = create_module(client, other_headers)
    now = datetime.utcnow()
    _ds_attempt(db_session, theirs["id"], "someone-else-ds", "official", now, title="Their DS")
    _quiz_attempt(db_session, mine["id"], unique_user_id, None, now - timedelta(minutes=1))
    activity = client.get("/api/dashboard/", headers=headers).json()["recent_activity"]
    assert [a["title"] for a in activity] == ["QCM quiz"]
    assert activity[0]["attempt_kind"] is None
