"""Upload safety regressions: traversal, duplicates, size, corruption, cleanup."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.config import settings
from app.models import Chunk, Document
from forge_tests.support import (
    CORRUPT_PDF_BYTES,
    create_module,
    files_under,
    is_within,
    sample_pdf_bytes,
    stored_file_for_module,
    upload_pdf,
)


def _module_upload_dir(upload_root: Path, module_id: int) -> Path:
    return upload_root / str(module_id)


def _configured_upload_limit() -> int | None:
    for name in (
        "max_upload_bytes",
        "upload_max_bytes",
        "max_upload_size_bytes",
        "upload_max_size_bytes",
        "max_pdf_bytes",
    ):
        value = getattr(settings, name, None)
        if value:
            return int(value)
    return None


def test_upload_filename_traversal_cannot_escape_the_module_directory(
    client,
    headers: dict[str, str],
    upload_root: Path,
) -> None:
    module = create_module(client, headers, title="Traversal upload")

    response = upload_pdf(
        client,
        headers,
        module["id"],
        filename="../../escape.pdf",
    )

    assert response.status_code < 500, response.text
    # The traversal target would be backend/tests/.tmp/escape.pdf.
    assert not (upload_root.parent / "escape.pdf").exists()

    if response.status_code == 200:
        assert "storage_path" not in response.json()
        stored = stored_file_for_module(upload_root, module["id"])
        assert is_within(stored, upload_root)
        assert is_within(stored, _module_upload_dir(upload_root, module["id"]))
    else:
        assert response.status_code in (400, 409, 422)
        assert client.get(f"/api/modules/{module['id']}/documents/", headers=headers).json() == []
        assert files_under(upload_root) == []


def test_duplicate_filename_does_not_silently_overwrite_existing_upload(
    client,
    headers: dict[str, str],
    upload_root: Path,
) -> None:
    module = create_module(client, headers, title="Duplicate upload")
    first_content = sample_pdf_bytes()
    second_content = first_content + b"\n% distinct second upload\n"

    first = upload_pdf(
        client,
        headers,
        module["id"],
        filename="duplicate.pdf",
        content=first_content,
    )
    assert first.status_code == 200, first.text

    second = upload_pdf(
        client,
        headers,
        module["id"],
        filename="duplicate.pdf",
        content=second_content,
    )

    assert second.status_code < 500, second.text
    if second.status_code in (400, 409, 422):
        documents = client.get(
            f"/api/modules/{module['id']}/documents/",
            headers=headers,
        ).json()
        assert len(documents) == 1
        return

    assert second.status_code == 200, second.text
    assert second.json()["id"] != first.json()["id"]

    assert "storage_path" not in first.json()
    assert "storage_path" not in second.json()
    stored = files_under(_module_upload_dir(upload_root, module["id"]))
    assert len(stored) == 2
    first_path = next(path for path in stored if path.read_bytes() == first_content)
    second_path = next(path for path in stored if path.read_bytes() == second_content)
    assert is_within(first_path, upload_root)
    assert is_within(second_path, upload_root)
    assert first_path != second_path
    assert first_path.read_bytes() == first_content
    assert second_path.read_bytes() == second_content


def test_corrupt_pdf_is_rejected_without_leaving_state_behind(
    client,
    headers: dict[str, str],
    upload_root: Path,
    db_session,
) -> None:
    module = create_module(client, headers, title="Corrupt upload")

    response = upload_pdf(
        client,
        headers,
        module["id"],
        filename="corrupt.pdf",
        content=CORRUPT_PDF_BYTES,
    )

    assert 400 <= response.status_code < 500, response.text
    assert client.get(f"/api/modules/{module['id']}/documents/", headers=headers).json() == []
    assert db_session.query(Document).count() == 0
    assert db_session.query(Chunk).count() == 0
    assert files_under(upload_root) == []


def test_upload_size_limit_is_enforced_when_configured(
    client,
    headers: dict[str, str],
    upload_root: Path,
) -> None:
    limit = _configured_upload_limit()
    if limit is None:
        pytest.skip("the application does not expose a configurable upload size limit")

    module = create_module(client, headers, title="Oversize upload")
    payload = b"%PDF-1.4\n" + b"0" * (limit + 1) + b"\n%%EOF\n"

    response = upload_pdf(
        client,
        headers,
        module["id"],
        filename="oversize.pdf",
        content=payload,
    )

    assert response.status_code in (400, 413)
    assert client.get(f"/api/modules/{module['id']}/documents/", headers=headers).json() == []
    assert files_under(upload_root) == []


def test_delete_document_removes_the_stored_file_and_database_row(
    client,
    headers: dict[str, str],
    upload_root: Path,
    db_session,
) -> None:
    module = create_module(client, headers, title="Document cleanup")
    upload = upload_pdf(client, headers, module["id"], filename="cleanup.pdf")
    assert upload.status_code == 200, upload.text

    document = upload.json()
    assert "storage_path" not in document
    stored = stored_file_for_module(upload_root, module["id"])
    assert is_within(stored, upload_root)
    assert stored.is_file()

    response = client.delete(
        f"/api/modules/{module['id']}/documents/{document['id']}",
        headers=headers,
    )

    assert response.status_code == 204
    assert not stored.exists()
    assert client.get(f"/api/modules/{module['id']}/documents/", headers=headers).json() == []

    db_session.expire_all()
    assert db_session.query(Document).filter(Document.id == document["id"]).first() is None
    assert db_session.query(Chunk).filter(Chunk.document_id == document["id"]).count() == 0


def test_delete_module_removes_all_uploaded_files(
    client,
    headers: dict[str, str],
    upload_root: Path,
    db_session,
) -> None:
    module = create_module(client, headers, title="Module cleanup")
    upload = upload_pdf(client, headers, module["id"], filename="module-cleanup.pdf")
    assert upload.status_code == 200, upload.text

    module_dir = _module_upload_dir(upload_root, module["id"])
    assert files_under(module_dir)

    response = client.delete(f"/api/modules/{module['id']}", headers=headers)

    assert response.status_code == 204
    assert files_under(module_dir) == []
    assert client.get(f"/api/modules/{module['id']}", headers=headers).status_code == 404

    db_session.expire_all()
    assert db_session.query(Document).filter(Document.module_id == module["id"]).count() == 0
