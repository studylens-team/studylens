"""Typed or spoken maths in the platform chat (/api/talk): the exercise goes to the Maths sub-agent,
stays the page of the next turns, and a reply that states the answer never goes out."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _french_chat(monkeypatch):
    """These tests check the chat's French replies, the tutor's default language (the suite runs in English)."""
    from backend.harness import memory
    monkeypatch.setitem(memory.DEFAULT_SETTINGS, "language", "French")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("maths")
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


def test_an_equation_goes_to_the_maths_agent_and_stays_the_page(client):
    from orchestrator import evidence

    out = say(client, "typed", "aide-moi : 2x + 3 = 7")
    assert out.get("agent") == "maths"
    assert out["reply"]
    assert "Vérifie mon étape" in out["suggestions"]
    assert evidence.get_state("typed", "typed_page") == "aide-moi : 2x + 3 = 7"

    out = say(client, "typed", "je bloque")  # no equation: the page stays the one read out before
    assert out.get("agent") == "maths"
    assert evidence.get_state("typed", "typed_page") == "aide-moi : 2x + 3 = 7"


def test_checking_a_step_uses_the_check_mode(client, monkeypatch):
    from backend.harness import flow

    seen = {}

    def fake_turn(mode, photo, text, student_id, session_id, mocks, tools=None):
        seen["mode"], seen["page"] = mode, tools.read_photo(photo)
        return {"reply_text": "Regarde le signe à ta deuxième ligne.", "hints_given": 1}

    monkeypatch.setattr(flow, "live_turn", fake_turn)
    out = say(client, "check", "j'ai trouvé x = 5 pour 2x + 3 = 7, c'est juste ?")
    assert seen == {"mode": "check", "page": "j'ai trouvé x = 5 pour 2x + 3 = 7, c'est juste ?"}
    assert out["reply"] == "Regarde le signe à ta deuxième ligne." and out["hints_given"] == 1


def test_a_reply_that_gives_the_answer_is_blocked(client, monkeypatch):
    from backend.harness import flow

    monkeypatch.setattr(flow, "live_turn", lambda *a, **k: {"reply_text": "La réponse est x = 2."})
    out = say(client, "leak", "aide-moi avec 2x + 3 = 7")
    assert "x = 2" not in out["reply"]
    assert out["reply"].startswith("Je ne peux pas te donner la réponse directement.")
    assert out.get("blocked")


def test_confirming_the_value_the_student_said_is_allowed(client, monkeypatch):
    from backend.harness import flow

    monkeypatch.setattr(flow, "live_turn", lambda *a, **k: {"reply_text": "Oui, x = 2, bravo."})
    out = say(client, "confirm", "j'ai trouvé x = 2 pour 2x + 3 = 7, vérifie")
    assert out["reply"] == "Oui, x = 2, bravo."


@pytest.mark.parametrize("text", ["je bloque", "je suis bloqué sur mon exercice", "je bloque sur la deuxième ligne"])
def test_being_stuck_asks_the_maths_agent(client, text):
    assert say(client, "stuck", text).get("agent") == "maths"


@pytest.mark.parametrize("text", ["qu'est-ce qui a été bloqué ?", "montre la trace"])
def test_asking_what_was_blocked_opens_the_trace(client, text):
    assert (say(client, "stuck", text).get("card") or {}).get("type") == "trace"
