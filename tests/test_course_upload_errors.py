"""POST /courses/upload answers a bad course with a clear 4xx, never a 500: an unreadable photo,
a file type it can't read, an empty course, a PDF without pypdf on the server."""

import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("course-errors")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server

    with TestClient(server.app) as c:
        yield c
    patch.undo()


def upload(client, name, data, kind, text=""):
    return client.post("/courses/upload", data={"student_id": "errors", "title": "T", "text": text},
                       files={"file": (name, data, kind)})


def test_an_unreadable_photo_asks_for_a_clearer_one(client, monkeypatch):
    from backend.tools import mocks

    def fail(_data):
        raise ValueError("blurry")

    monkeypatch.setattr(mocks, "read_photo", fail)
    r = upload(client, "page.jpg", b"not-an-image", "image/jpeg")
    assert r.status_code == 422
    assert "clearer" in r.json()["detail"]


def test_a_file_type_it_cannot_read_is_refused(client):
    r = upload(client, "course.docx", b"PK\x03\x04", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert r.status_code == 415
    assert "PDF" in r.json()["detail"]


def test_an_empty_course_is_refused(client):
    r = client.post("/courses/upload", data={"student_id": "errors", "text": "   "})
    assert r.status_code == 400
    r = upload(client, "empty.txt", b"  \n ", "text/plain")
    assert r.status_code == 400


def test_a_pdf_without_pypdf_on_the_server_says_what_to_send(client, monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)  # import pypdf now raises ImportError
    r = upload(client, "course.pdf", b"%PDF-1.4", "application/pdf")
    assert r.status_code == 415
    assert "pypdf" in r.json()["detail"]
