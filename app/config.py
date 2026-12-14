import logging

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

REASONING_EFFORTS = ("none", "low", "medium", "high", "xhigh", "max")
DEFAULT_REASONING_EFFORT = "low"


class Settings(BaseSettings):
    openai_api_key: str | None = None
    # Configurable only so tests can point at localhost; production uses OpenAI.
    openai_base_url: str = "https://api.openai.com/v1"
    openai_chat_model: str = "gpt-6.2-sol"
    openai_embedding_model: str = "text-embedding-3-small"
    # low|medium|high|xhigh|max (luna also accepts none). Empty = do not send.
    openai_reasoning_effort: str = DEFAULT_REASONING_EFFORT
    ai_request_timeout_seconds: float = 150.0
    database_url: str = "sqlite:///./studyforge.db"
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    upload_dir: str = "uploads"
    max_upload_bytes: int = 20 * 1024 * 1024

    @field_validator("openai_reasoning_effort", mode="before")
    @classmethod
    def _normalize_reasoning_effort(cls, value: object) -> str:
        effort = str(value or "").strip().lower()
        if effort and effort not in REASONING_EFFORTS:
            logger.warning(
                "Unknown OPENAI_REASONING_EFFORT=%r; using %r. Allowed: %s (or empty).",
                effort,
                DEFAULT_REASONING_EFFORT,
                ", ".join(REASONING_EFFORTS),
            )
            return DEFAULT_REASONING_EFFORT
        return effort

    model_config = SettingsConfigDict(
        env_file=(".env", ".env.local"), extra="ignore"
    )


settings = Settings()
