"""Course uploads in the study space (/api/talk/upload): text, PDF, and refusals in the tutor's language."""

import pytest
from fastapi.testclient import TestClient


def tiny_pdf(text: str) -> bytes:
    """A one-page PDF whose text pypdf can read (an empty text = a page with nothing to read, like a scan)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"]
    out, offsets = b"%PDF-1.4\n", []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("upload")
    patch = pytest.MonkeyPatch()
    patch.setenv("USE_MOCKS", "1")
    patch.setenv("DATABASE_PATH", str(tmp / "glasses.db"))
    patch.setenv("DATABASE_URL", f"sqlite:///{tmp / 'forge.db'}")
    import server
    from app.config import settings

    patch.setattr(settings, "upload_dir", str(tmp / "uploads"))  # keep test PDFs out of the repo
    with TestClient(server.app) as c:
        yield c
    patch.undo()


def upload(client, name, data, kind, student="up"):
    return client.post("/api/talk/upload", data={"student_id": student}, files={"file": (name, data, kind)})


def test_a_pdf_course_is_read(client):
    r = upload(client, "cours.pdf", tiny_pdf("Derivees : on derive terme a terme."), "application/pdf")
    assert r.status_code == 200, r.text
    assert r.json()["card"]["type"] == "course"
    assert "cours.pdf" in r.json()["reply"]


@pytest.mark.parametrize("name,data,kind,detail", [
    ("vide.txt", b"   ", "text/plain", "Ce cours est vide."),
    ("casse.pdf", b"%PDF-1.4 pas un vrai PDF", "application/pdf", "Je n'arrive pas à lire ce PDF."),
    ("scan.pdf", tiny_pdf(""), "application/pdf", "Ce PDF n'a pas de texte"),
])
def test_unusable_courses_are_refused_in_french(client, name, data, kind, detail, monkeypatch):
    from backend.harness import memory

    monkeypatch.setitem(memory.DEFAULT_SETTINGS, "language", "French")
    r = upload(client, name, data, kind)
    assert r.status_code == 422
    assert r.json()["detail"].startswith(detail)


@pytest.mark.parametrize("name,data,kind,detail", [
    ("empty.txt", b"   ", "text/plain", "This course is empty."),
    ("broken.pdf", b"%PDF-1.4 not a real PDF", "application/pdf", "Couldn't read that PDF."),
    ("scan.pdf", tiny_pdf(""), "application/pdf", "This PDF has no text"),
])
def test_unusable_courses_are_refused_in_english(client, name, data, kind, detail):
    r = upload(client, name, data, kind, student="english")
    assert r.status_code == 422
    assert r.json()["detail"].startswith(detail)


def test_the_upload_reply_follows_the_tutor_language(client, monkeypatch):
    from backend.harness import memory

    english = upload(client, "notes.txt", b"Fractions: simplify by the GCD.", "text/plain", student="lang-en").json()
    assert english["reply"].startswith("I read “notes.txt”")
    assert english["suggestions"][0] == "Yes, give me a QCM"
    monkeypatch.setitem(memory.DEFAULT_SETTINGS, "language", "French")
    french = upload(client, "notes.txt", b"Les fractions.", "text/plain", student="lang-fr").json()
    assert french["reply"].startswith("J'ai lu « notes.txt »")
    assert french["suggestions"][0] == "Oui, fais-moi un QCM"


def test_the_glasses_route_keeps_english_errors(client):
    r = client.post("/courses/upload", data={"student_id": "g"},
                    files={"file": ("scan.pdf", tiny_pdf(""), "application/pdf")})
    assert r.status_code == 422
    assert r.json()["detail"].startswith("This PDF has no text")


def test_a_refused_course_creates_no_module(client):
    for name, data, kind in (("vide.txt", b"  ", "text/plain"), ("scan.pdf", tiny_pdf(""), "application/pdf")):
        assert upload(client, name, data, kind, student="nothing-yet").status_code == 422
    assert client.get("/api/overview/nothing-yet").json()["modules"] == []
