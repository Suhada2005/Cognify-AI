import json
import logging
import os
from pathlib import Path
from typing import Optional, List, Dict, Any
from backend.app.config import settings
from backend.app.services.ai.base import BaseLLMService
from backend.app.services.ai.openai_provider import OpenAILLMService
from backend.app.services.ai.gemini_provider import GeminiLLMService, resolve_gemini_model
from backend.app.services.ai.exceptions import AIConfigurationError, AIServiceError

logger = logging.getLogger(__name__)

SUPPORTED_PROVIDERS = ("gemini", "openai")
_PROVIDER_STATE_FILE = settings.storage_path.parent / "ai_provider_config.json"


def get_active_provider() -> str:
    """Returns the currently selected AI provider ('gemini' or 'openai'), defaulting to Gemini."""
    if _PROVIDER_STATE_FILE.exists():
        try:
            data = json.loads(_PROVIDER_STATE_FILE.read_text(encoding="utf-8"))
            p = str(data.get("provider", "")).lower().strip()
            if p in SUPPORTED_PROVIDERS:
                return p
        except Exception:
            pass
    default_p = (settings.LLM_PROVIDER or "gemini").lower().strip()
    return default_p if default_p in SUPPORTED_PROVIDERS else "gemini"


def set_active_provider(provider: str) -> str:
    """Validates and atomically persists the selected AI provider (never stores API keys)."""
    clean = (provider or "").lower().strip()
    if clean not in SUPPORTED_PROVIDERS:
        raise AIServiceError(
            f"Unsupported AI provider '{provider}'. Allowed providers: gemini, openai.",
            status_code=400,
        )
    _PROVIDER_STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp_path = _PROVIDER_STATE_FILE.with_suffix(".json.tmp")
    temp_path.write_text(json.dumps({"provider": clean}), encoding="utf-8")
    os.replace(temp_path, _PROVIDER_STATE_FILE)
    logger.info("Active AI provider persisted: provider=%s model=%s", clean, get_provider_model(clean))
    return clean


def is_provider_configured(provider: str) -> bool:
    clean = provider.lower().strip()
    if clean == "gemini":
        return bool(settings.GEMINI_API_KEY and settings.GEMINI_API_KEY.strip())
    if clean == "openai":
        return bool(settings.OPENAI_API_KEY and settings.OPENAI_API_KEY.strip())
    return False


def get_provider_model(provider: str) -> str:
    clean = provider.lower().strip()
    if clean == "gemini":
        return resolve_gemini_model(settings.GEMINI_MODEL)
    return settings.OPENAI_MODEL


def get_provider_catalog() -> List[Dict[str, Any]]:
    """Returns metadata for supported providers without exposing any API keys."""
    return [
        {
            "id": "gemini",
            "label": "Google Gemini",
            "model": resolve_gemini_model(settings.GEMINI_MODEL),
            "is_configured": is_provider_configured("gemini"),
        },
        {
            "id": "openai",
            "label": "OpenAI",
            "model": settings.OPENAI_MODEL,
            "is_configured": is_provider_configured("openai"),
        },
    ]


def get_llm_service(provider_override: Optional[str] = None) -> BaseLLMService:
    """
    Factory function returning the selected LLM provider service.
    Enforces strict provider selection — never silently falls back to another provider.
    """
    provider = (provider_override or get_active_provider()).lower().strip()
    if provider not in SUPPORTED_PROVIDERS:
        raise AIServiceError(
            f"Unsupported AI provider '{provider}'. Allowed providers: gemini, openai.",
            status_code=400,
        )

    if provider == "gemini":
        if not is_provider_configured("gemini"):
            raise AIConfigurationError(
                message="Google Gemini API key is not configured. Set GEMINI_API_KEY in backend/.env.",
                provider="gemini",
                env_var="GEMINI_API_KEY",
            )
        resolved_model = resolve_gemini_model(settings.GEMINI_MODEL)
        logger.info("Dispatching AI request: provider=gemini model=%s", resolved_model)
        return GeminiLLMService(api_key=settings.GEMINI_API_KEY, model=resolved_model)

    if not is_provider_configured("openai"):
        raise AIConfigurationError(
            message="OpenAI API key is not configured. Set OPENAI_API_KEY in backend/.env.",
            provider="openai",
            env_var="OPENAI_API_KEY",
        )

    logger.info("Dispatching AI request: provider=openai model=%s", settings.OPENAI_MODEL)
    return OpenAILLMService(
        api_key=settings.OPENAI_API_KEY,
        base_url=settings.OPENAI_BASE_URL,
        model=settings.OPENAI_MODEL,
        provider_name="openai",
        env_var_name="OPENAI_API_KEY",
    )
