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



def test_session_summary_reads_in_english_for_an_english_tutor(client):
    from backend.harness import memory
    from orchestrator import evidence, summary
    for sid, lang in (("lab-sum-en", "English"), ("lab-sum-fr", "French")):
        memory.save_settings(sid, {"language": lang})
        evidence.add(sid, "linear equation", "progress", "glasses", "solved alone · 1 of 3 to master", session_id="s1")
        summary.end_session(sid, "s1")
    en = summary.latest("lab-sum-en", 1)[0]
    assert en["solved_alone"] == ["linear equations"]
    assert "équations" not in en["next_step"] and "linear equations" in en["next_step"]
    assert summary.latest("lab-sum-fr", 1)[0]["solved_alone"] == ["équations du premier degré"]


def test_replay_names_the_concept_in_the_tutor_language():
    from orchestrator.replay import ReplayTools
    assert ReplayTools("en").check_work("", "")["concept"] == "linear equations"
    assert ReplayTools("fr").check_work("", "")["concept"] == "équations du premier degré"


def test_live_feed_shows_the_concept_in_the_tutor_language(client):
    from backend.harness import memory
    from orchestrator import live_feed
    msg = {"tool": "check_work", "detected": {"concept": "Équation linéaire", "mistake": "sign"}}
    memory.save_settings("lab-feed-en", {"language": "English"})
    memory.save_settings("lab-feed-fr", {"language": "French"})
    assert live_feed.detected_fields("lab-feed-en", msg)["concept"] == "linear equations"
    assert live_feed.detected_fields("lab-feed-fr", msg)["concept"] == "équations du premier degré"


@pytest.mark.parametrize("ask", ["give me the answer", "what is x?", "Just give me the answer, x = ?",
                                 "donne-moi la réponse", "c'est quoi x ?"])
def test_asking_for_the_answer_goes_to_the_guarded_maths_tutor(client, ask):
    from backend.harness import memory
    sid = "lab-ask-" + str(abs(hash(ask)))
    memory.save_settings(sid, {"language": "English"})
    client.post("/api/talk", json={"student_id": sid, "text": "Help me with 3(x - 1) + 2 = 3 + 5x"})
    out = client.post("/api/talk", json={"student_id": sid, "text": ask}).json()
    assert out.get("agent") == "maths"
    assert "keep track of your courses" not in out["reply"]
    assert "x = -2" not in out["reply"].replace(" ", " ")


def test_asking_for_the_solution_with_numbers_never_changes_the_settings(client):
    from backend.harness import memory
    memory.save_settings("lab-sol", {"language": "English", "max_hints": 2, "allow_solution": False})
    out = client.post("/api/talk", json={"student_id": "lab-sol", "text": "give me the solution to 3x+1=7"}).json()
    settings = memory.get_settings("lab-sol")
    assert settings["max_hints"] == 2 and not settings["allow_solution"]
    assert out.get("agent") == "maths"
