"""The study space's upload rules, file by file: display names, what may be deleted, and the
uploads that are refused (empty, not a PDF, no text) without leaving anything behind."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services import document_service
from app.services.document_service import _safe_display_filename, _safe_unlink
from forge_tests.support import blank_pdf_bytes, create_module, files_under, upload_pdf


@pytest.mark.parametrize("raw,expected", [
    ("cours.pdf", "cours.pdf"),
    ("../../escape.pdf", "escape.pdf"),
    ("C:\\Users\\me\\notes.pdf", "notes.pdf"),
    ("dir/sub/chapter 1.pdf", "chapter 1.pdf"),
    ("bad\x00name.pdf", "badname.pdf"),
    ("", "document.pdf"),
    (None, "document.pdf"),
    ("..", "document.pdf"),
    ("   ", "document.pdf"),
])
def test_display_names_lose_their_directories(raw, expected):
    assert _safe_display_filename(raw) == expected


def test_a_very_long_display_name_keeps_its_extension():
    name = _safe_display_filename("x" * 400 + ".pdf")
    assert len(name) == 255
    assert name.endswith(".pdf")


def test_only_files_inside_the_upload_root_are_deleted(upload_root: Path):
    module_dir = upload_root / "7"
    module_dir.mkdir(parents=True, exist_ok=True)
    inside = module_dir / "a.pdf"
    inside.write_bytes(b"%PDF-")
    outside = upload_root.parent / "outside.pdf"
    outside.write_bytes(b"%PDF-")
    try:
        _safe_unlink(outside)
        assert outside.exists()
        _safe_unlink(upload_root)  # the root itself
        _safe_unlink(module_dir)  # a directory
        assert module_dir.is_dir()
        _safe_unlink(inside, allowed_root=upload_root / "8")  # another module's folder
        assert inside.exists()
        _safe_unlink(inside, allowed_root=module_dir)
        assert not inside.exists()
        _safe_unlink(inside)  # already gone: no error
        _safe_unlink(None)
        _safe_unlink("")
    finally:
        outside.unlink(missing_ok=True)


@pytest.mark.parametrize("content,detail", [
    (b"", "Uploaded file is empty"),
    (b"hello, not a pdf", "Uploaded file is not a valid PDF"),
])
def test_empty_or_fake_pdfs_are_refused_and_leave_no_file(client, headers, upload_root, content, detail):
    module = create_module(client, headers, title="Refused upload")
    response = upload_pdf(client, headers, module["id"], filename="x.pdf", content=content)
    assert response.status_code == 400
    assert response.json()["detail"] == detail
    assert files_under(upload_root) == []


def test_a_pdf_without_text_is_refused_and_leaves_no_file(client, headers, upload_root):
    module = create_module(client, headers, title="Scanned upload")
    response = upload_pdf(client, headers, module["id"], filename="scan.pdf", content=blank_pdf_bytes())
    assert response.status_code == 400
    assert response.json()["detail"] == "The uploaded PDF does not contain extractable text"
    assert files_under(upload_root) == []


def test_only_pdfs_are_accepted(client, headers, upload_root):
    module = create_module(client, headers, title="Word upload")
    response = upload_pdf(client, headers, module["id"], filename="notes.docx", content=b"PK",
                          content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    assert response.status_code == 400
    assert response.json()["detail"] == "Only PDF files are supported"
    assert files_under(upload_root) == []


def test_the_module_folder_is_always_inside_the_upload_root(upload_root):
    assert document_service._module_directory(12) == (upload_root / "12").resolve()


def test_an_upload_still_works_when_the_shared_memory_fails_and_the_failure_is_logged(
    client, headers, monkeypatch, caplog
):
    from orchestrator import evidence

    def broken(*args, **kwargs):
        raise RuntimeError("memory offline")

    monkeypatch.setattr(evidence, "from_document", broken)
    module = create_module(client, headers, title="Memory down")
    with caplog.at_level("WARNING", logger="app.api.modules"):
        response = upload_pdf(client, headers, module["id"])
    assert response.status_code == 200, response.text
    assert "course upload not recorded in the shared memory" in caplog.text
