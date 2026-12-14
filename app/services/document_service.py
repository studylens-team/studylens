import logging
import uuid
from pathlib import Path

import pdfplumber
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Chunk, Document
from app.services.module_service import get_module

logger = logging.getLogger(__name__)

PDF_SIGNATURE = b"%PDF-"
_UPLOAD_CHUNK_SIZE = 1024 * 1024


def _uploads_root() -> Path:
    return Path(settings.upload_dir).expanduser().resolve()


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _module_directory(module_id: int) -> Path:
    root = _uploads_root()
    module_dir = (root / str(int(module_id))).resolve()
    if not _is_within(module_dir, root):
        raise HTTPException(status_code=400, detail="Invalid module upload directory")
    return module_dir


def _safe_display_filename(filename: str | None) -> str:
    """Return the original file name without any directory components."""
    raw = (filename or "").replace("\x00", "").strip()
    name = Path(raw.replace("\\", "/")).name.strip()
    if not name or name in {".", ".."}:
        return "document.pdf"

    # Keep the stored display name to a sane length without dropping the extension.
    if len(name) > 255:
        suffix = Path(name).suffix[:32]
        stem = Path(name).stem[: max(1, 255 - len(suffix))]
        name = f"{stem}{suffix}"
    return name


def _safe_unlink(path_value: str | Path | None, *, allowed_root: Path | None = None) -> None:
    """Delete a stored file only when it is inside the configured upload root."""
    if not path_value:
        return

    try:
        candidate = Path(path_value).expanduser().resolve()
    except (OSError, RuntimeError, ValueError):
        return

    root = _uploads_root()
    if not _is_within(candidate, root) or candidate == root or candidate.is_dir():
        return

    if allowed_root is not None:
        try:
            allowed = allowed_root.expanduser().resolve()
        except (OSError, RuntimeError, ValueError):
            return
        if not _is_within(candidate, allowed):
            return

    try:
        candidate.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        logger.warning("Could not remove uploaded file %s", candidate, exc_info=True)


def save_and_process_document(
    db: Session, module_id: int, user_id: str, file
) -> Document:
    module = get_module(db, module_id, user_id)

    display_filename = _safe_display_filename(file.filename)
    content_type = (file.content_type or "").lower()
    if content_type != "application/pdf" and not display_filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    module_dir = _module_directory(module.id)
    module_dir.mkdir(parents=True, exist_ok=True)

    # Always use a generated storage name so user-controlled names cannot
    # traverse outside the module directory or overwrite another upload.
    storage_name = f"{uuid.uuid4().hex}.pdf"
    file_path = module_dir / storage_name
    while file_path.exists():
        storage_name = f"{uuid.uuid4().hex}.pdf"
        file_path = module_dir / storage_name

    max_bytes = max(int(settings.max_upload_bytes), 1)
    total_bytes = 0
    header = b""

    try:
        with open(file_path, "xb") as buffer:
            while True:
                data = file.file.read(_UPLOAD_CHUNK_SIZE)
                if not data:
                    break

                total_bytes += len(data)
                if total_bytes > max_bytes:
                    raise HTTPException(
                        status_code=413,
                        detail=(
                            "Uploaded file exceeds the maximum allowed size of "
                            f"{max_bytes} bytes"
                        ),
                    )

                if len(header) < len(PDF_SIGNATURE):
                    header += data[: len(PDF_SIGNATURE) - len(header)]
                buffer.write(data)
    except HTTPException:
        _safe_unlink(file_path)
        raise
    except Exception as exc:
        _safe_unlink(file_path)
        raise HTTPException(
            status_code=400,
            detail="Could not read the uploaded file",
        ) from exc

    if total_bytes == 0:
        _safe_unlink(file_path)
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    if not header.startswith(PDF_SIGNATURE):
        _safe_unlink(file_path)
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid PDF")

    try:
        text_pages = []
        with pdfplumber.open(str(file_path)) as pdf:
            for page_number, page in enumerate(pdf.pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    text_pages.append((page_number, text))
    except Exception as exc:
        _safe_unlink(file_path)
        raise HTTPException(
            status_code=400,
            detail="The uploaded PDF is corrupt or could not be read",
        ) from exc

    if not text_pages:
        _safe_unlink(file_path)
        raise HTTPException(
            status_code=400,
            detail="The uploaded PDF does not contain extractable text",
        )

    document = Document(
        module_id=module.id,
        user_id=user_id,
        filename=display_filename,
        storage_path=str(file_path),
        file_size=total_bytes,
        status="processed",
    )

    # Store the document and its chunks in a single transaction so a parsing or
    # database failure never leaves a partial record behind.
    try:
        db.add(document)
        db.flush()
        chunks = [
            Chunk(
                document_id=document.id,
                content=text,
                metadata_json={"source": display_filename, "page": page_number},
            )
            for page_number, text in text_pages
        ]
        db.add_all(chunks)
        db.commit()
    except Exception:
        db.rollback()
        _safe_unlink(file_path)
        raise

    db.refresh(document)
    return document


def list_documents(db: Session, module_id: int, user_id: str) -> list[Document]:
    return (
        db.query(Document)
        .filter(Document.module_id == module_id, Document.user_id == user_id)
        .order_by(Document.created_at.desc())
        .all()
    )


def delete_document(
    db: Session, document_id: int, user_id: str, module_id: int | None = None
) -> None:
    query = db.query(Document).filter(
        Document.id == document_id,
        Document.user_id == user_id,
    )
    if module_id is not None:
        query = query.filter(Document.module_id == module_id)

    document = query.first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")

    stored_path = document.storage_path
    stored_module_id = document.module_id

    db.delete(document)
    db.commit()

    allowed_root = (_uploads_root() / str(int(stored_module_id))).resolve()
    _safe_unlink(stored_path, allowed_root=allowed_root)
