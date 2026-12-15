"""The web app's shell: its page and the favicon that page links are both served by the backend."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("shell")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


def test_the_web_app_page_is_english(client):
    r = client.get("/")
    assert r.status_code == 200
    assert '<html lang="en">' in r.text
    assert 'href="/favicon.svg"' in r.text


def test_the_favicon_the_page_links_is_served(client):
    r = client.get("/favicon.svg")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("image/svg+xml")
    assert "<svg" in r.text
