"""StudyLens platform: ONE server, ONE database, the Harness at the centre.

    uvicorn server:app --host 0.0.0.0 --port 8000      (from this folder)

- Glasses (StudyLens): /live (websocket), /ask, /audio, /settings, /student/{id}/..., /live/test
- Academic space (StudyForge): /api/modules/..., /api/dashboard/
- Platform orchestrator: /api/talk, /api/talk/upload, /api/overview/{id}, /api/research
- Web app: / (frontend/dist, built with `npm run build` in frontend/)
"""

import logging
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# One database for both sides. Set before anything reads it.
from backend.main import load_env  # noqa: E402  (reads .env)

load_env(ROOT / ".env")
_db_path = Path(os.getenv("DATABASE_PATH") or (ROOT / "studylens.db"))
_db_path = (_db_path if _db_path.is_absolute() else ROOT / _db_path).resolve()
_db_path.parent.mkdir(parents=True, exist_ok=True)
os.environ["DATABASE_PATH"] = str(_db_path)
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path.as_posix()}"
os.environ.setdefault("UPLOAD_DIR", str((ROOT / "data" / "uploads").resolve()))

from fastapi import Request  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from backend import live  # noqa: E402
from backend.main import app  # noqa: E402  (the glasses' app: the base of the unified server)

from app.api.dashboard import router as forge_dashboard  # noqa: E402
from app.api.modules import router as forge_modules  # noqa: E402
from app.database import Base, engine  # noqa: E402
from app.migrations import run_migrations  # noqa: E402
from app.services.ai_service import AIServiceError  # noqa: E402

from orchestrator import evidence, live_feed, summary  # noqa: E402
from orchestrator.api import router as platform_router  # noqa: E402

Base.metadata.create_all(bind=engine)
run_migrations(engine)
evidence.db().close()

app.title = "StudyLens"
app.include_router(forge_modules)
app.include_router(forge_dashboard)
app.include_router(platform_router)


@app.exception_handler(AIServiceError)
async def _ai_error(request: Request, exc: AIServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# When a glasses session ends, write its summary (lacunae) for both sides.
_live_run = live.run


async def _run_with_summary(receive, send, student_id, session_id, use_mocks, connect=None):
    # Everything the glasses say and hear is also drawn live on the platform (orchestrator/live_feed.py).
    receive, send = live_feed.wrap(student_id, session_id, receive, send)
    data = {}
    try:
        return await _live_run(receive, send, student_id, session_id, use_mocks, connect=connect)
    finally:
        try:
            data = summary.end_session(student_id, session_id, "glasses")
        except Exception:
            logging.getLogger("studylens.server").warning("glasses session summary not written", exc_info=True)
        live_feed.end(student_id, data)


live.run = _run_with_summary

DIST = ROOT / "frontend" / "dist"
if DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(DIST / "index.html")

    @app.get("/favicon.svg", include_in_schema=False)
    def favicon() -> FileResponse:
        return FileResponse(DIST / "favicon.svg", media_type="image/svg+xml")
