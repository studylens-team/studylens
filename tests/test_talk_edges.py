"""The platform chat (/api/talk) when something is missing: no module or course for a quiz, no
finished session yet, the exercise tool failing, and a settings change behind the parent PIN."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _french_chat(monkeypatch):
    """These tests check the chat's French replies, the tutor's default language (the suite runs in English)."""
    from backend.harness import memory
    monkeypatch.setitem(memory.DEFAULT_SETTINGS, "language", "French")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("edges")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


def say(client, student, text):
    r = client.post("/api/talk", json={"student_id": student, "text": text})
    assert r.status_code == 200, r.text
    return r.json()


def card(out):
    return (out.get("card") or {}).get("type")


def test_a_quiz_with_no_module_asks_for_the_course(client):
    out = say(client, "nomodule", "fais-moi un QCM")
    assert out["reply"].startswith("Il me faut d'abord ton cours.")
    assert out["card"] is None


def test_a_quiz_on_a_module_with_no_course_offers_the_upload(client):
    say(client, "nocourse", "crée le module Géométrie")
    out = say(client, "nocourse", "fais-moi un QCM")
    assert card(out) == "upload"
    assert "« Géométrie »" in out["reply"]


def test_last_session_before_any(client):
    out = say(client, "nosession", "c'était quoi ma dernière séance ?")
    assert out["reply"] == "Pas encore de séance terminée. Mets tes lunettes pour la première !"


def test_last_session_falls_back_to_the_last_mistake_in_memory(client):
    from backend.harness import memory

    memory.record_mistake("remembered", "dérivées", "oubli de la dérivée de u")
    out = say(client, "remembered", "résume ma dernière séance")
    assert "« oubli de la dérivée de u » (dérivées)" in out["reply"]
    assert card(out) == "progress"


def test_an_exercise_still_comes_when_the_tool_fails(client, monkeypatch):
    from backend.harness import flow

    def broken(*args, **kwargs):
        raise RuntimeError("tool down")

    monkeypatch.setattr(flow, "new_exercise", broken)
    out = say(client, "broken", "donne-moi un exercice")
    assert card(out) == "exercise"
    assert out["card"]["data"]["exercise"] == "Résous 3(x − 1) + 2 = 3 + 5x."


def test_settings_behind_the_parent_pin(client, monkeypatch):
    from backend.harness import memory

    monkeypatch.setenv("SETTINGS_PIN", "1234")
    out = say(client, "pin", "mets 5 indices avant la solution")
    assert card(out) == "settings"
    assert "code parent" in out["reply"]
    assert memory.get_settings("pin")["max_hints"] == memory.MAX_HINTS  # nothing changed
