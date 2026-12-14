"""The platform chat (/api/talk) shows the progress map for the usual ways of asking "where am I?"."""

import pytest
from fastapi.testclient import TestClient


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


def test_unknown_sentence_still_gets_the_help_reply(client):
    out = client.post("/api/talk", json={"student_id": "phrasing", "text": "blablabla"}).json()
    assert out.get("card") is None
    assert "où j'en suis" in out["reply"]
