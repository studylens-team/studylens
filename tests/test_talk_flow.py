"""The study-space conversation end to end (/api/talk and its routes), in demo mode: a module, a
course, a quiz answered by voice, the overview, the research card and the end of a session."""

import pytest
from fastapi.testclient import TestClient

STUDENT = "flow"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("flow")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


def say(client, text, student=STUDENT):
    r = client.post("/api/talk", json={"student_id": student, "text": text})
    assert r.status_code == 200, r.text
    return r.json()


def card(out):
    return (out.get("card") or {}).get("type")


def test_empty_message_is_refused(client):
    assert client.post("/api/talk", json={"student_id": STUDENT, "text": "   "}).status_code in (400, 422)


def test_a_module_then_a_course_then_a_quiz_by_voice(client):
    out = say(client, "crée le module Algèbre")
    assert "Algèbre" in out["reply"]

    course = ("Équations du premier degré. Méthode du professeur : on développe, on regroupe les x "
              "d'un côté, puis on divise par le coefficient de x. Exemple : 2x + 3 = 7 donne x = 2.")
    r = client.post("/api/talk/upload", data={"student_id": STUDENT},
                    files={"file": ("cours.txt", course.encode(), "text/plain")})
    assert r.status_code == 200, r.text
    assert card(r.json()) == "course"

    out = say(client, "oui")  # the upload offered a quiz on the course
    assert card(out) == "quiz", out["reply"]

    out = say(client, "B")
    assert out.get("reply")

    out = say(client, "stop")
    assert out.get("reply")


def test_overview_and_progress(client):
    r = client.get(f"/api/overview/{STUDENT}")
    assert r.status_code == 200
    assert card(say(client, "où j'en suis ?")) == "progress"


def test_research_card_and_route(client):
    assert card(say(client, "pourquoi tu ne me donnes pas la réponse ?")) == "research"
    r = client.get("/api/research")
    assert r.status_code == 200 and r.json()["research"]


def test_glasses_trace_and_settings_cards(client):
    assert card(say(client, "comment je lance les lunettes ?")) == "glasses"
    assert card(say(client, "montre-moi la trace du harness")) == "trace"
    out = say(client, "mets 2 indices avant la solution")
    assert out.get("reply")


def test_session_end_writes_a_summary(client):
    r = client.post(f"/api/sessions/{STUDENT}/demo-session/end")
    assert r.status_code == 200 and "summary" in r.json()
    assert say(client, "résume ma dernière séance").get("reply")


def test_errors_route(client):
    r = client.get(f"/api/errors/{STUDENT}")
    assert r.status_code == 200


def test_upload_without_a_method_reads_cleanly(client):
    r = client.post("/api/talk/upload", data={"student_id": "nomethod"},
                    files={"file": ("notes.txt", "Quelques notes sur les fractions.".encode(), "text/plain")})
    assert r.status_code == 200, r.text
    reply = r.json()["reply"]
    if "The teacher's method I kept" not in reply:
        assert "will follow it" not in reply
        assert "will follow this course" in reply


def test_a_demo_quiz_does_not_claim_errors_were_saved(client):
    say(client, "crée le module Fractions", student="demoquiz")
    client.post("/api/talk/upload", data={"student_id": "demoquiz"},
                files={"file": ("cours.txt", "Les fractions : on simplifie par le PGCD.".encode(), "text/plain")})
    out = say(client, "oui", student="demoquiz")
    for _ in range(10):
        if card(out) != "quiz":
            break
        out = say(client, "A", student="demoquiz")
    assert card(out) == "quiz_result", out["reply"]
    data = out["card"]["data"]
    if data["attempt_kind"] != "official" and data["score"] < data["total"]:
        assert "mémoire" not in out["reply"]
