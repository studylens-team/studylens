"""The platform chat (/api/talk) shows the progress map for the usual ways of asking "where am I?"."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def french_chat(monkeypatch):
    """The chat's French replies (the tutor's default language; the suite runs in English)."""
    from backend.harness import memory
    monkeypatch.setitem(memory.DEFAULT_SETTINGS, "language", "French")


@pytest.fixture
def french_words():
    """For the helpers called outside a turn: the French wording."""
    from backend.harness import wording
    token = wording.LANG.set("fr")
    yield
    wording.LANG.reset(token)


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    # The study-space database engine is built when `server` is first imported, so the paths are set
    # once for the whole module, before that import.
    tmp = tmp_path_factory.mktemp("talk")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


@pytest.mark.parametrize("text", [
    "Où j'en suis ?",
    "où en suis-je ?",
    "Where am I?",
    "How am I doing?",
    "Show my progress",
])
def test_progress_phrasings_open_the_progress_map(client, text):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": text}).json()
    assert (out.get("card") or {}).get("type") == "progress", out.get("reply")


@pytest.mark.usefixtures("french_chat")
def test_unknown_sentence_still_gets_the_help_reply(client):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": "blablabla"}).json()
    assert out.get("card") is None
    assert "où j'en suis" in out["reply"]


@pytest.mark.parametrize("text,expected", [
    ("examen le 20 decembre", (12, 20)),
    ("exam on 20 december", (12, 20)),
    ("exam on december 20", (12, 20)),
    ("exam on march 3rd", (3, 3)),
    ("examen en mai 2027", None),
    ("examen dans 3 jours", (12, 17)),
    ("examen dans 2 semaines", (12, 28)),
    ("exam in 3 days", (12, 17)),
    ("exam in 1 week", (12, 21)),
    ("examen vendredi", (12, 18)),
    ("exam on friday", (12, 18)),
    ("exam on monday", (12, 21)),
    ("examen demain", (12, 15)),
    ("examen apres-demain", (12, 16)),
    ("le lendemain du cours", None),
    ("examen le 20/12", (12, 20)),
    ("examen le 20-12", (12, 20)),
    ("examen le 3/1", (1, 3)),
    ("examen le 20.12.2026", (12, 20)),
    ("examen le 31/02", None),
    ("examen le 31 fevrier", None),
    ("un ds de 1.5 heures", None),
    ("exam on the 20th of december", (12, 20)),
    ("exam dec 20", (12, 20)),
    ("exam 20 dec", (12, 20)),
    ("exam on jan 5th", (1, 5)),
    ("exam on march the 3rd", (3, 3)),
    ("examen le 3 fevr.", (2, 3)),
    ("examen le 7 sept", (9, 7)),
    ("examen mardi 3", (12, 15)),  # "mar" inside "mardi" is not March
    ("decision le 2", None),
])
def test_parse_date_reads_day_and_month_in_either_order(text, expected):
    from datetime import date

    from orchestrator.talk import parse_date

    got = parse_date(text, today=date(2026, 12, 14))
    assert (None if got is None else (got.month, got.day)) == expected


def test_english_exam_sentence_saves_the_exam(client):
    out = client.post("/api/talk", json={"student_id": "exam-en", "text": "I have an algebra exam on December 20"}).json()
    assert (out.get("card") or {}).get("type") == "plan", out.get("reply")


@pytest.mark.parametrize("text,decision", [
    ("Qu'est-ce que je dois réviser ?", "plan the revision"),
    ("What should I review?", "plan the revision"),
    ("Make me a study plan", "plan the revision"),
    ("donne-moi un exercice", "exercise"),
    ("Give me an exercise", "exercise"),
    ("I want to practice", "exercise"),
])
def test_review_and_exercise_asks_in_french_and_english(client, text, decision):
    # The suite runs with TUTOR_LANGUAGE=English (tests/conftest.py), so the decision is in English.
    out = client.post("/api/talk", json={"student_id": "asks", "text": text}).json()
    assert decision in str(out.get("decision")), out.get("reply")


@pytest.mark.parametrize("text,expected", [
    ("examen le 10/12", (2027, 12, 10)),  # already past this year: next year
    ("examen le 20/12/27", (2027, 12, 20)),  # a two-digit year
    ("examen le 10/12/2026", (2026, 12, 10)),  # a year given stays as given
])
def test_parse_date_years(text, expected):
    from datetime import date

    from orchestrator.talk import parse_date

    got = parse_date(text, today=date(2026, 12, 14))
    assert (got.year, got.month, got.day) == expected


@pytest.mark.parametrize("days,expected", [(0, "aujourd'hui"), (1, "demain"), (2, "dans 2 jours"), (12, "dans 12 jours")])
def test_exam_delay_reads_naturally(days, expected, french_words):
    from orchestrator.talk import _when

    assert _when(days) == expected


def test_day_counts_take_french_plural(french_words):
    from orchestrator.talk import _days

    assert [_days(n) for n in (0, 1, 2)] == ["0 jour", "1 jour", "2 jours"]


@pytest.mark.usefixtures("french_chat")
def test_exam_tomorrow_says_demain(client):
    out = client.post("/api/talk", json={"student_id": "exam-tomorrow", "text": "j'ai un examen d'algèbre demain"}).json()
    assert (out.get("card") or {}).get("type") == "plan", out.get("reply")
    assert ", demain." in out["reply"] and "jour(s)" not in out["reply"]


@pytest.mark.usefixtures("french_chat")
def test_exam_date_in_the_past_is_not_saved(client):
    out = client.post("/api/talk", json={"student_id": "exam-past", "text": "j'ai un examen le 10/12/2020"}).json()
    assert "déjà passé" in out["reply"]
    assert client.get("/api/overview/exam-past").json()["exams"] == []


def test_create_a_module_in_english(client):
    out = client.post("/api/talk", json={"student_id": "phrasing-mod", "text": "create a module called algebra"}).json()
    assert (out.get("card") or {}).get("type") == "upload", out.get("reply")
    assert "“Algebra”" in out["reply"]  # the suite runs in English


@pytest.mark.usefixtures("french_chat")
@pytest.mark.parametrize("text", ["What was my last mistake?", "c'était quoi ma dernière erreur ?", "my last session"])
def test_last_mistake_reads_the_last_session(client, text):
    out = client.post("/api/talk", json={"student_id": "phrasing-new", "text": text}).json()
    assert "première" in out["reply"] or "Dernière" in out["reply"], out.get("reply")


@pytest.mark.usefixtures("french_chat")
@pytest.mark.parametrize("text", ["merci", "Merci beaucoup !", "thanks", "choukran"])
def test_thanks_gets_a_short_reply(client, text):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": text}).json()
    assert out["reply"].startswith("Avec plaisir"), out.get("reply")


def test_thanks_does_not_hide_a_maths_step(client):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": "merci, et pour 2x + 3 = 7 ?"}).json()
    assert not out["reply"].startswith("Avec plaisir")


@pytest.mark.usefixtures("french_chat")
def test_exam_countdown_without_and_with_an_exam(client):
    sid = "phrasing-exam"
    out = client.post("/api/talk", json={"student_id": sid, "text": "how many days until my exam?"}).json()
    assert "pas encore d'examen" in out["reply"], out.get("reply")
    client.post("/api/talk", json={"student_id": sid, "text": "j'ai un examen d'algèbre dans 5 jours"})
    out = client.post("/api/talk", json={"student_id": sid, "text": "c'est quand mon examen ?"}).json()
    assert "dans 5 jours" in out["reply"], out.get("reply")
    assert (out.get("card") or {}).get("type") == "plan"


@pytest.mark.usefixtures("french_chat")
def test_exercise_without_a_weak_spot_is_a_real_exercise(client):
    out = client.post("/api/talk", json={"student_id": "phrasing-ex", "text": "give me an exercise"}).json()
    assert out["reply"].startswith("Voici un exercice de départ : Résous"), out.get("reply")
    assert out["card"]["data"]["exercise"].startswith("Résous")


@pytest.mark.parametrize("text", ["why don't you give me the answer?", "how do you help me?"])
def test_why_no_answer_in_english_explains_the_research(client, text):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": text}).json()
    assert (out.get("card") or {}).get("type") == "research", out.get("reply")


@pytest.mark.parametrize("text", ["here is my course", "add my course"])
def test_course_upload_in_english(client, text):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": text}).json()
    assert (out.get("card") or {}).get("type") == "upload", out.get("reply")


def test_settings_in_english(client, monkeypatch):
    monkeypatch.delenv("SETTINGS_PIN", raising=False)
    sid = "phrasing-settings"
    out = client.post("/api/talk", json={"student_id": sid, "text": "set hints to 2"}).json()
    assert out["card"]["data"]["max_hints"] == 2, out.get("reply")
    out = client.post("/api/talk", json={"student_id": sid, "text": "turn off the solution"}).json()
    assert out["card"]["data"]["allow_solution"] is False
    out = client.post("/api/talk", json={"student_id": sid, "text": "allow the solution"}).json()
    assert out["card"]["data"]["allow_solution"] is True


@pytest.mark.parametrize("text", ["help", "what can you do?"])
def test_help_lists_what_can_be_said(client, text):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": text}).json()
    assert "not understood" not in str(out["decision"]) and "list what the student can say" in str(out["decision"])
    assert "how am I doing?" in out["reply"]


def test_i_need_a_hint_goes_to_the_maths(client):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": "I need a hint"}).json()
    assert out.get("agent") == "maths", out.get("reply")


def test_english_wording_of_counts_and_delays():
    from orchestrator.talk import _days, _when
    assert [_days(n) for n in (0, 1, 2)] == ["0 days", "1 day", "2 days"]
    assert [_when(n) for n in (0, 1, 12)] == ["today", "tomorrow", "in 12 days"]


def test_the_chat_replies_in_english_when_the_tutor_speaks_english(client):
    sid = "english-chat"
    out = client.post("/api/talk", json={"student_id": sid, "text": "thanks"}).json()
    assert out["reply"].startswith("You're welcome"), out.get("reply")
    out = client.post("/api/talk", json={"student_id": sid, "text": "give me an exercise"}).json()
    assert out["reply"].startswith("Here's a starter exercise: Solve"), out.get("reply")
    assert out["suggestions"] == ["Give me a hint", "Check my step"]
    out = client.post("/api/talk", json={"student_id": sid, "text": "I have an algebra exam in 5 days"}).json()
    assert "in 5 days" in out["reply"] and "Got it" in out["reply"], out.get("reply")
    out = client.post("/api/talk", json={"student_id": sid, "text": "blablabla"}).json()
    assert "how am I doing?" in out["reply"]
    assert all(not any(ch in r for ch in "éèàç«") for r in out["suggestions"]), out["suggestions"]


@pytest.mark.parametrize("text", ["Hello!", "How am I doing?", "What should I review?", "Give me a QCM on my weak spot",
                                  "Sum up my last session", "Check my step", "Give me a hint",
                                  "I have an exam in 2 weeks", "Why don't you give me the answer?"])
def test_every_english_suggestion_is_understood(client, text):
    out = client.post("/api/talk", json={"student_id": "english-sugg", "text": text}).json()
    assert "not understood" not in str(out.get("decision")), out.get("reply")
