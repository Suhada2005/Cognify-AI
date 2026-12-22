from backend.app.config import settings
from backend.app.services.ai.openai_provider import OpenAILLMService
from backend.app.services.ai.exceptions import AIConfigurationError


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
_RETIRED_GEMINI_MODELS = {"gemini-1.5-flash", "gemini-1.5-flash-latest", "gemini-1.5-pro"}


def resolve_gemini_model(model: str | None = None) -> str:
    """
    Returns the configured Gemini model (defaulting to gemini-3.5-flash-lite when unset),
    without silently overriding a configured model so Settings UI and API calls always match.
    """
    selected_model = (model or settings.GEMINI_MODEL or DEFAULT_GEMINI_MODEL).strip()
    if not selected_model or selected_model in _RETIRED_GEMINI_MODELS:
        return DEFAULT_GEMINI_MODEL
    return selected_model


class GeminiLLMService(OpenAILLMService):
    """
    Google Gemini provider implementation using Gemini's native OpenAI-compatible API.
    Endpoint: https://generativelanguage.googleapis.com/v1beta/openai/
    """

    def __init__(self, api_key: str, model: str | None = None):
        if not api_key or not api_key.strip():
            raise AIConfigurationError(
                message="Gemini API key is missing. Set GEMINI_API_KEY in backend/.env to enable Gemini AI features.",
                provider="gemini",
                env_var="GEMINI_API_KEY",
            )
        selected_model = resolve_gemini_model(model)
        super().__init__(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            model=selected_model,
            provider_name="gemini",
            env_var_name="GEMINI_API_KEY",
        )
