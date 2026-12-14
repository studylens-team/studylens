"""Small helpers shared by the hermetic backend tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

CORRUPT_PDF_BYTES = b"%PDF-1.4\nthis is not a real PDF document\n%%EOF\n"


def _test_pdf_bytes(text: str | None = None) -> bytes:
    """Build a tiny valid PDF in memory so no PDF fixture needs committing."""
    if text is None:
        stream = b""
        resources = b"<< >>"
    else:
        safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("ascii")
        resources = b"<< /Font << /F1 5 0 R >> >>"

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
        + resources
        + b" /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n"
        + stream
        + b"\nendstream",
    ]
    if text is not None:
        objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode("ascii"))
        pdf.extend(body)
        pdf.extend(b"\nendobj\n")

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    pdf.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(pdf)


def sample_pdf_bytes() -> bytes:
    return _test_pdf_bytes("Hello StudyForge")


def blank_pdf_bytes() -> bytes:
    return _test_pdf_bytes()


def create_module(
    client: TestClient,
    headers: dict[str, str],
    *,
    title: str = "Test module",
    description: str = "Created by the backend test harness",
    **extra: Any,
) -> dict[str, Any]:
    payload = {"title": title, "description": description, **extra}
    response = client.post("/api/modules/", json=payload, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def upload_pdf(
    client: TestClient,
    headers: dict[str, str],
    module_id: int,
    *,
    filename: str = "sample.pdf",
    content: bytes | None = None,
    content_type: str = "application/pdf",
) -> Any:
    return client.post(
        f"/api/modules/{module_id}/documents/",
        files={"file": (filename, content if content is not None else sample_pdf_bytes(), content_type)},
        headers=headers,
    )


def resolve_storage_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.resolve()


def is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
    except ValueError:
        return False
    return True


def files_under(root: Path) -> list[Path]:
    if not root.exists():
        return []
    return sorted(path for path in root.rglob("*") if path.is_file())


def stored_file_for_module(upload_root: Path, module_id: int) -> Path:
    files = files_under(upload_root / str(module_id))
    assert len(files) == 1, f"expected one stored file, found {len(files)}"
    return files[0]
