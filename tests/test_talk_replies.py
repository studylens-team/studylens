"""What the platform chat (/api/talk) says for a greeting, "where am I?", a revision plan and a
settings change: French counts in the singular for 0 and 1, the plural from 2."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _french_chat(monkeypatch):
    """These tests check the chat's French replies, the tutor's default language (the suite runs in English)."""
    from backend.harness import memory
    monkeypatch.setitem(memory.DEFAULT_SETTINGS, "language", "French")


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("replies")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    patch.delenv("SETTINGS_PIN", raising=False)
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


@pytest.mark.parametrize("n,word,expected", [
    (0, "lacune", "0 lacune"), (1, "lacune", "1 lacune"), (2, "lacune", "2 lacunes"), (12, "jour", "12 jours"),
])
def test_count(n, word, expected):
    from backend.harness import wording
    from orchestrator.talk import _count

    token = wording.LANG.set("fr")  # outside a turn the wording is English
    try:
        assert _count(n, word) == expected
    finally:
        wording.LANG.reset(token)


def test_progress_with_nothing_measured_yet(client):
    out = say(client, "empty", "où j'en suis ?")
    assert card(out) == "progress"
    assert "Rien de mesuré" in out["reply"]


def test_progress_counts_read_naturally(client):
    from orchestrator import evidence

    evidence.add("counts", "dérivées", "gap", "glasses", "sign")
    evidence.add("counts", "équations", "mastery", "platform")
    evidence.add("counts", "limites", "coverage", "platform")
    evidence.add("counts", "suites", "coverage", "platform")
    reply = say(client, "counts", "où j'en suis ?")["reply"]
    assert "Tu maîtrises 1 notion, 1 lacune à travailler, 2 notions seulement vues." in reply
    assert "(s)" not in reply


def test_progress_names_the_concept_on_its_way(client):
    from orchestrator import evidence

    evidence.add("onway", "dérivées", "progress", "glasses", "2 sur 3 réussies seul")
    reply = say(client, "onway", "où j'en suis ?")["reply"]
    assert "« dérivées » est en progrès : 2 réussites seul sur 3." in reply


def test_greeting_offers_a_quiz_on_the_top_gap(client):
    from orchestrator import evidence

    evidence.add("greet", "dérivées", "gap", "glasses", "sign")
    out = say(client, "greet", "bonjour")
    assert "« dérivées »" in out["reply"] and "QCM" in out["reply"]
    assert evidence.get_state("greet", "pending")["action"] == "quiz"


def test_greeting_with_no_gap_gives_the_streak(client):
    out = say(client, "fresh", "salut")
    assert "Série de 0 jour." in out["reply"]


def test_plan_puts_the_first_gap_first(client):
    from orchestrator import evidence

    evidence.add("plan", "dérivées", "gap", "glasses", "sign")
    evidence.add("plan", "équations", "gap", "glasses", "transpose")
    out = say(client, "plan", "qu'est-ce que je dois réviser ?")
    assert card(out) == "plan"
    assert out["reply"].startswith("Priorité : « dérivées »")
    assert "Ensuite : « équations du premier degré »" in out["reply"]


def test_plan_with_nothing_asks_for_the_exam_date(client):
    out = say(client, "noplan", "qu'est-ce que je dois réviser ?")
    assert "Aucune lacune mesurée" in out["reply"] and "date de ton prochain examen" in out["reply"]


def test_plan_before_an_exam(client):
    when = date.today() + timedelta(days=5)
    say(client, "exam", f"j'ai un examen le {when.strftime('%d/%m/%Y')}")
    out = say(client, "exam", "qu'est-ce que je dois réviser ?")
    assert "Ton examen est dans 5 jours" in out["reply"]


@pytest.mark.parametrize("n,expected", [(1, "1 indice avant"), (3, "3 indices avant")])
def test_settings_reply(client, n, expected):
    out = say(client, f"settings{n}", f"mets {n} indice avant la solution")
    assert card(out) == "settings"
    assert out["reply"].startswith(f"Réglé : {expected}")


# The confirmation is in the language just chosen.
@pytest.mark.parametrize("said,expected", [("le tuteur parle en anglais", "The tutor speaks English."),
                                           ("parle-moi en français maintenant", "Le tuteur parle français."),
                                           ("speak english please", "The tutor speaks English."),
                                           ("change la langue en français", "Le tuteur parle français.")])
def test_settings_reply_confirms_the_language(client, said, expected):
    out = say(client, "settingslang", said)
    assert card(out) == "settings"
    assert expected in out["reply"]


def test_settings_reply_without_a_language_change_says_nothing_about_it(client):
    out = say(client, "settingsnolang", "mets 2 indices avant la solution")
    assert "parle" not in out["reply"]
