"""Hermetic test configuration for the StudyForge backend.

Environment variables are configured *before* importing ``app`` so that the
import-time ``Base.metadata.create_all`` in ``app.main`` can only ever touch a
scratch SQLite database below ``backend/tests/.tmp``.  The preserved
``backend/studyforge.db`` and ``backend/uploads`` tree are never used by tests.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from uuid import uuid4

import pytest

TESTS_DIR = Path(__file__).resolve().parent
BACKEND_DIR = TESTS_DIR.parent
TMP_DIR = TESTS_DIR / ".tmp"
DB_PATH = TMP_DIR / "studyforge-test.sqlite3"
UPLOAD_DIR = TMP_DIR / "uploads"

PRESERVED_DB = BACKEND_DIR / "studyforge.db"
PRESERVED_UPLOADS = BACKEND_DIR / "uploads"

if TESTS_DIR.name not in ("tests", "forge_tests") or TMP_DIR.parent != TESTS_DIR:
    raise RuntimeError("Refusing to run with a scratch directory outside the test folder")


def _within_tmp(path: Path) -> bool:
    try:
        path.resolve().relative_to(TMP_DIR.resolve())
    except ValueError:
        return False
    return True


def _snapshot_file(path: Path) -> tuple[int, int, int] | None:
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    return (stat.st_size, stat.st_mtime_ns, stat.st_ino)


def _snapshot_tree(root: Path) -> tuple[tuple[str, bool, int, int], ...] | None:
    if not root.exists():
        return None
    entries: list[tuple[str, bool, int, int]] = []
    for entry in sorted(root.rglob("*")):
        try:
            stat = entry.stat()
        except FileNotFoundError:
            continue
        entries.append(
            (
                entry.relative_to(root).as_posix(),
                entry.is_dir(),
                stat.st_size,
                stat.st_mtime_ns,
            )
        )
    return tuple(entries)


def _snapshot_preserved() -> dict[str, object]:
    return {
        "database": _snapshot_file(PRESERVED_DB),
        "uploads": _snapshot_tree(PRESERVED_UPLOADS),
    }


def _clean_tmp() -> None:
    # Refuse symlinks before cleanup; shutil.rmtree on a symlink or a replaced
    # scratch path must never reach outside backend/tests.
    if TMP_DIR.is_symlink():
        raise RuntimeError(f"Refusing to clean symlinked scratch directory: {TMP_DIR}")
    resolved_tests = TESTS_DIR.resolve()
    resolved_tmp = TMP_DIR.resolve()
    if not resolved_tmp.is_relative_to(resolved_tests) or resolved_tmp == resolved_tests:
        raise RuntimeError(f"Refusing to clean scratch directory outside backend/tests: {TMP_DIR}")
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    for entry in list(TMP_DIR.iterdir()):
        if entry.is_dir():
            shutil.rmtree(entry, ignore_errors=True)
        else:
            entry.unlink(missing_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


_clean_tmp()

# Must happen before importing app.config / app.database / app.main.
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH}"
os.environ["UPLOAD_DIR"] = str(UPLOAD_DIR)
os.environ["AI_REQUEST_TIMEOUT_SECONDS"] = "5"

# An empty environment value overrides any value loaded from backend/.env.
# Keeping the provider key unset ensures the normal test run never reads a
# real credential or reaches OpenAI. The single opt-in live test restores
# the normal application settings for itself only.
os.environ["OPENAI_API_KEY"] = ""
os.environ["OPENAI_BASE_URL"] = "http://127.0.0.1:9/v1"
os.environ["OPENAI_CHAT_MODEL"] = "test/disabled"
os.environ["OPENAI_EMBEDDING_MODEL"] = "test/disabled"
os.environ["OPENAI_REASONING_EFFORT"] = "low"

PRESERVED_BASELINE = _snapshot_preserved()

from fastapi.testclient import TestClient  # noqa: E402

from app import models  # noqa: E402,F401  (register ORM metadata)
from app.config import settings  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


def _assert_scratch_environment() -> None:
    db_file = Path(engine.url.database).resolve()
    upload_dir = Path(settings.upload_dir).resolve()

    assert db_file == DB_PATH.resolve(), f"tests targeted {db_file}, not scratch {DB_PATH}"
    assert upload_dir == UPLOAD_DIR.resolve(), (
        f"tests targeted {upload_dir}, not scratch {UPLOAD_DIR}"
    )
    assert db_file.is_relative_to(TMP_DIR.resolve())
    assert upload_dir.is_relative_to(TMP_DIR.resolve())
    assert db_file != PRESERVED_DB.resolve()
    assert upload_dir != PRESERVED_UPLOADS.resolve()


def _reset_scratch_storage() -> None:
    engine.dispose()
    _clean_tmp()
    Base.metadata.create_all(bind=engine)


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--run-live-provider",
        action="store_true",
        default=False,
        help="Run tests marked 'live' against the configured OpenAI account.",
    )
    parser.addoption(
        "--run-pending",
        action="store_true",
        default=False,
        help="Run staged 'pending' tests whose exact API policy is still being decided.",
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if not config.getoption("--run-live-provider"):
        skip_live = pytest.mark.skip(
            reason="live provider test; opt in with --run-live-provider",
        )
        for item in items:
            if "live" in item.keywords:
                item.add_marker(skip_live)

    if not config.getoption("--run-pending"):
        skip_pending = pytest.mark.skip(
            reason="staged pending test; run with --run-pending to inspect the intended contract",
        )
        for item in items:
            if "pending" in item.keywords:
                item.add_marker(skip_pending)


@pytest.fixture(scope="session", autouse=True)
def scratch_environment_guard() -> None:
    _assert_scratch_environment()
    yield
    engine.dispose()
    assert _snapshot_preserved() == PRESERVED_BASELINE, (
        "Tests modified backend/studyforge.db or backend/uploads. "
        "The hermetic test environment is broken."
    )
    shutil.rmtree(TMP_DIR, ignore_errors=True)


@pytest.fixture(autouse=True)
def isolated_storage() -> None:
    """Give every test a fresh scratch database and upload directory."""

    _reset_scratch_storage()
    yield
    engine.dispose()


@pytest.fixture
def client(isolated_storage: None) -> TestClient:
    # Return explicit 5xx responses instead of re-raising application errors;
    # safety regressions assert that bad input never becomes a 500.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def db_session(isolated_storage: None):
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def unique_user_id() -> str:
    return f"test-user-{uuid4().hex}"


@pytest.fixture
def headers(unique_user_id: str) -> dict[str, str]:
    return {"X-User-Id": unique_user_id}


@pytest.fixture
def upload_root() -> Path:
    return UPLOAD_DIR


@pytest.fixture
def tmp_root() -> Path:
    return TMP_DIR


@pytest.fixture
def preserved_state_baseline() -> dict[str, object]:
    return PRESERVED_BASELINE


@pytest.fixture
def preserved_state_current() -> dict[str, object]:
    return _snapshot_preserved()


@pytest.fixture
def run_live_provider(request: pytest.FixtureRequest) -> bool:
    return bool(request.config.getoption("--run-live-provider"))
