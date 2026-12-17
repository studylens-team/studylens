"""Concept names on English pages: the stored keys stay French, the page and the chat read English."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("labels")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    patch.delenv("SETTINGS_PIN", raising=False)
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


def test_label_translates_only_in_english():
    from orchestrator import evidence
    assert evidence.label("dérivées", "en") == "derivatives"
    assert evidence.label("équations du premier degré", "en") == "linear equations"
    assert evidence.label("dérivées", "fr") == "dérivées"
    assert evidence.label("limits", "en") == "limits"


def test_overview_concepts_carry_english_labels(client):
    from backend.harness import memory
    from orchestrator import evidence
    evidence.add("lab-en", "linear equation", "gap", "glasses", "sign")
    memory.save_settings("lab-en", {"language": "English"})
    concepts = client.get("/api/overview/lab-en").json()["concepts"]
    assert concepts[0]["concept"] == "équations du premier degré"  # the stored key is unchanged
    assert concepts[0]["label"] == "linear equations"


def test_overview_concepts_stay_french_for_a_french_tutor(client):
    from backend.harness import memory
    from orchestrator import evidence
    evidence.add("lab-fr", "derivative", "gap", "glasses", "sign")
    memory.save_settings("lab-fr", {"language": "French"})
    assert client.get("/api/overview/lab-fr").json()["concepts"][0]["label"] == "dérivées"


def test_english_chat_names_the_weak_spot_in_english(client):
    from backend.harness import memory
    from orchestrator import evidence
    evidence.add("lab-chat", "linear equation", "gap", "glasses", "sign")
    memory.save_settings("lab-chat", {"language": "English"})
    out = client.post("/api/talk", json={"student_id": "lab-chat", "text": "how am I doing?"}).json()
    traces = client.get("/student/lab-chat/trace").json()
    assert "équations" not in out["reply"]
    assert "plateforme" not in str(traces)


def test_old_french_route_name_reads_in_english(client):
    from backend.harness import memory
    with memory._db() as con:
        con.execute("""INSERT INTO traces (student_id, session_id, at, route, mode, decision, reply, total_ms, steps)
                       VALUES ('lab-old', 's', '2026-12-14T10:00:00', 'plateforme (voix)', 'talk', '', '', 1, '[]')""")
    assert memory.get_traces("lab-old")[0]["route"] == "platform (voice)"


def test_english_revision_plan_names_weak_topics_in_english(client, monkeypatch):
    from backend.harness import memory
    from orchestrator import evidence, talk
    import app.services.exam_service as exam_service
    seen = {}

    def fake_plan(db, module, student_id, exam_date, hours, weak_topics, today):
        seen["weak_topics"] = weak_topics
        raise RuntimeError("stop here")  # the reply is still built without a plan

    monkeypatch.setattr(exam_service, "plan_for_module", fake_plan)
    headers = {"X-User-Id": "lab-plan"}
    module = client.post("/api/modules/", json={"title": "Algebra"}, headers=headers).json()
    client.post(f"/api/modules/{module['id']}/exams/", json={"title": "Exam", "exam_date": "2099-01-10"}, headers=headers)
    evidence.add("lab-plan", "linear equation", "gap", "glasses", "sign")
    memory.save_settings("lab-plan", {"language": "English"})
    talk._plan("lab-plan", "what should I work on first?")
    assert seen["weak_topics"] == "linear equations"

