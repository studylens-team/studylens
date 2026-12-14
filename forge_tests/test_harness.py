"""Regressions for the hermetic test harness itself."""

from __future__ import annotations

from pathlib import Path

from app.config import settings
from app.database import engine


TESTS_DIR = Path(__file__).resolve().parent
TMP_DIR = TESTS_DIR / ".tmp"
PRESERVED_DB = TESTS_DIR.parent / "studyforge.db"
PRESERVED_UPLOADS = TESTS_DIR.parent / "uploads"


def test_database_and_uploads_target_only_scratch_storage() -> None:
    db_file = Path(engine.url.database).resolve()
    upload_dir = Path(settings.upload_dir).resolve()

    assert db_file == (TMP_DIR / "studyforge-test.sqlite3").resolve()
    assert upload_dir == (TMP_DIR / "uploads").resolve()
    assert db_file.is_relative_to(TMP_DIR.resolve())
    assert upload_dir.is_relative_to(TMP_DIR.resolve())
    assert db_file != PRESERVED_DB.resolve()
    assert upload_dir != PRESERVED_UPLOADS.resolve()


def test_provider_is_disabled_and_local_by_default() -> None:
    assert not settings.openai_api_key
    assert settings.openai_base_url.startswith("http://127.0.0.1:9")


def test_preserved_database_and_uploads_are_untouched(
    preserved_state_baseline: dict[str, object],
    preserved_state_current: dict[str, object],
) -> None:
    assert preserved_state_current == preserved_state_baseline


def test_each_test_starts_with_an_empty_scratch_database(
    client,
    headers: dict[str, str],
) -> None:
    response = client.get("/api/modules/", headers=headers)
    assert response.status_code == 200
    assert response.json() == []
