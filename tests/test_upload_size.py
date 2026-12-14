"""Course uploads over the size cap are refused with 413 before they are parsed."""

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("upload")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


@pytest.fixture()
def small_cap(monkeypatch):
    import backend.main

    monkeypatch.setattr(backend.main, "COURSE_MAX_BYTES", 10)


def test_glasses_course_upload_refuses_a_file_over_the_cap(client, small_cap):
    r = client.post("/courses/upload", data={"student_id": "cap"},
                    files={"file": ("course.txt", b"x" * 11, "text/plain")})
    assert r.status_code == 413


def test_platform_course_upload_refuses_a_file_over_the_cap(client, small_cap):
    r = client.post("/api/talk/upload", data={"student_id": "cap"},
                    files={"file": ("course.txt", b"x" * 11, "text/plain")})
    assert r.status_code == 413


def test_a_file_at_the_cap_is_still_read(client, small_cap):
    r = client.post("/courses/upload", data={"student_id": "cap", "title": "Short"},
                    files={"file": ("course.txt", b"x" * 10, "text/plain")})
    assert r.status_code == 200
