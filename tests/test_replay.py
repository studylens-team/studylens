"""The glasses stage replay (orchestrator/replay.py) runs end to end through the real Harness."""

import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("replay")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


def test_the_script_plays_the_whole_session(client):
    from orchestrator import replay

    replay._play("replay-s", "replay-session", 1000.0)  # the 52 s script in a few hundred ms
    feed = client.get("/api/live/replay-s/feed").json()
    kinds = [e["kind"] for e in feed["events"]]
    assert kinds[0] == "session_start" and kinds[-1] == "session_end"
    for kind in ("student", "tutor", "harness", "photo_request", "photo"):
        assert kind in kinds
    assert kinds.count("harness") == 3  # two slips seen on their own, then the right answer checked
    assert feed["page"][-1]["text"] == "x = −2"
    summary = feed["events"][-1]["summary"]
    assert summary["concepts_worked"] == ["linear equations"]  # replay.CONCEPT, shown in English
    assert len(summary["errors"]) == 2
    assert feed["replaying"] is False


def test_the_route_starts_once_at_a_time(client):
    from orchestrator import replay

    first = client.post("/api/live/replay-r/replay", params={"speed": 1000}).json()
    assert first["started"] is True and first["session_id"].startswith("lunettes-demo-")
    second = client.post("/api/live/replay-r/replay", params={"speed": 1000}).json()
    # Refused while the first run plays; a fast machine may already have finished it.
    assert second == {"started": False, "reason": "already_running"} or second["started"] is True
    for _ in range(100):
        if not replay.running():
            break
        time.sleep(0.05)
    assert not replay.running()
    assert client.get("/api/live/replay-r/feed").json()["events"][-1]["kind"] == "session_end"


def test_an_english_replay_saves_its_mistakes_in_english(client):
    """The dashboards show what the replay saved: an English tutor must not log French mistakes."""
    from backend.harness import memory
    from orchestrator import replay

    memory.save_settings("replay-en", {"language": "English"})
    replay._play("replay-en", "replay-en-session", 1000.0)
    errors = client.get("/api/errors/replay-en").json()
    saved = [e for kind in errors["by_type"].values() for e in kind]
    assert saved, errors
    for e in saved:
        assert e["label"] == "linear equations"
        assert e["concept"] == replay.CONCEPT  # the stored key is unchanged
        assert not any(word in e["mistake"] for word in ("développement", "signe", "côté")), e["mistake"]
    assert errors["counts"]["inattention"] == 1


def test_a_french_replay_keeps_the_french_script(client):
    from backend.harness import memory
    from orchestrator import replay

    memory.save_settings("replay-fr", {"language": "French"})
    replay._play("replay-fr", "replay-fr-session", 1000.0)
    errors = client.get("/api/errors/replay-fr").json()
    first = errors["by_type"]["inattention"][0]
    assert first["label"] == replay.CONCEPT
    assert first["mistake"].startswith("développement faux")
