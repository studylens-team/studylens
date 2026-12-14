import logging
import shutil
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Module
from app.schemas import ModuleCreate, ModuleUpdate

logger = logging.getLogger(__name__)


def create_module(db: Session, payload: ModuleCreate, user_id: str) -> Module:
    data = payload.model_dump()
    data["user_id"] = user_id
    module = Module(**data)
    db.add(module)
    db.commit()
    db.refresh(module)
    return module


def list_modules(db: Session, user_id: str) -> list[Module]:
    return (
        db.query(Module)
        .filter(Module.user_id == user_id)
        .order_by(Module.created_at.desc())
        .all()
    )


def get_module(db: Session, module_id: int, user_id: str) -> Module:
    module = (
        db.query(Module)
        .filter(Module.id == module_id, Module.user_id == user_id)
        .first()
    )
    if module is None:
        raise HTTPException(status_code=404, detail="Module not found")
    return module


def update_module(
    db: Session, module_id: int, user_id: str, payload: ModuleUpdate
) -> Module:
    module = get_module(db, module_id, user_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        setattr(module, key, value)
    db.commit()
    db.refresh(module)
    return module


def _remove_module_upload_directory(module_id: int) -> None:
    """Remove only the upload directory that belongs to this module."""
    try:
        root = Path(settings.upload_dir).expanduser().resolve()
        module_dir = (root / str(int(module_id))).resolve()
    except (OSError, RuntimeError, ValueError):
        return

    try:
        module_dir.relative_to(root)
    except ValueError:
        return

    if module_dir == root or not module_dir.is_dir():
        return

    try:
        shutil.rmtree(module_dir)
    except OSError:
        logger.warning(
            "Could not remove module upload directory %s", module_dir, exc_info=True
        )


def delete_module(db: Session, module_id: int, user_id: str) -> None:
    module = get_module(db, module_id, user_id)
    stored_module_id = module.id

    db.delete(module)
    db.commit()

    _remove_module_upload_directory(stored_module_id)
