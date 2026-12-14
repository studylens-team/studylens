"""Explicitly opt-in live-provider smoke test.

Never runs as part of the normal suite. It is skipped unless the caller passes
``--run-live-provider``. The test itself never reads, prints or asserts any
secret value; it only lets a fresh application ``Settings`` instance load the
normal provider configuration for these opted-in checks. The quiz check makes
one small paid request (about 1k tokens).
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app import config as app_config
from app.services.ai_service import AIService

pytestmark = pytest.mark.live

PROVIDER_ENV_VARS = (
    "OPENAI_API_KEY",
    "OPENAI_BASE_URL",
    "OPENAI_CHAT_MODEL",
    "OPENAI_EMBEDDING_MODEL",
    "OPENAI_REASONING_EFFORT",
)


def _live_service(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> AIService:
    if not request.config.getoption("--run-live-provider"):
        pytest.skip("live provider test is opt-in with --run-live-provider")

    for name in PROVIDER_ENV_VARS:
        monkeypatch.delenv(name, raising=False)

    live_settings = app_config.Settings()
    for name in (
        "openai_api_key",
        "openai_base_url",
        "openai_chat_model",
        "openai_embedding_model",
        "openai_reasoning_effort",
        "ai_request_timeout_seconds",
    ):
        monkeypatch.setattr(app_config.settings, name, getattr(live_settings, name))

    service = AIService()
    if service.client is None:
        pytest.skip("no live provider credentials are configured")
    return service


def test_openai_models_endpoint_is_reachable(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = _live_service(request, monkeypatch)
    models = service.client.models.list(timeout=15)
    assert models is not None


def test_openai_generates_one_strict_schema_question(
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One tiny paid call (~1k tokens) proving the strict quiz schema is accepted."""
    service = _live_service(request, monkeypatch)
    chunk = SimpleNamespace(
        content="Entropy is a state function that measures the dispersal of energy.",
        metadata_json={"source": "live_smoke.pdf", "page": 1},
    )

    result = service.generate_quiz(SimpleNamespace(title="Thermodynamics"), [chunk], num_questions=1)

    assert result["mode"] == "generated", service.last_generation_meta.get("fallback_reason")
    assert len(result["questions"]) == 1
    assert service.last_call_stats["response_format"] == "json_schema"
    assert service.last_call_stats["provider_calls"] == 1
