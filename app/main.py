import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.dashboard import router as dashboard_router
from app.api.modules import router
from app.config import settings
from app.database import Base, engine
from app.migrations import run_migrations
from app.services.ai_service import AIServiceError

logger = logging.getLogger(__name__)

Base.metadata.create_all(bind=engine)
run_migrations(engine)

if not settings.openai_api_key:
    # Never log the key itself; only whether one is configured.
    logger.warning(
        "OPENAI_API_KEY is not set: AI generation is disabled and demo content "
        "will be served. Add it to backend/.env to enable OpenAI."
    )

app = FastAPI(title="StudyForge", version="0.1.0")

app.include_router(router)
app.include_router(dashboard_router)


@app.exception_handler(AIServiceError)
async def ai_service_error_handler(request: Request, exc: AIServiceError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
