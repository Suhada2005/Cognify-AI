from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.config import settings
from backend.app.db.session import get_db
from backend.app.core.security import get_optional_user
from backend.app.models.user import User
from backend.app.schemas.ai import (
    AIStatusResponse,
    AIProviderInfo,
    AIProviderUpdateRequest,
    AIChatRequest,
    AIChatResponse,
)
from backend.app.schemas.document import ExtractedPage
from backend.app.routers.documents import _verify_document_ownership, _load_or_reconstruct_pages
from backend.app.services.quiz_service import DEMO_DOCUMENT_CONTENTS
from backend.app.services.ai.factory import (
    get_llm_service,
    get_active_provider,
    set_active_provider,
    is_provider_configured,
    get_provider_model,
    get_provider_catalog,
)
from backend.app.services.ai.exceptions import (
    AIConfigurationError,
    AIRateLimitError,
    AITimeoutError,
    AIServiceError,
)

router = APIRouter(prefix="/api/ai", tags=["AI Configuration"])


def _build_ai_status_response() -> AIStatusResponse:
    provider = get_active_provider()
    is_configured = is_provider_configured(provider)
    model = get_provider_model(provider)
    catalog = [AIProviderInfo(**p) for p in get_provider_catalog()]

    if is_configured:
        message = f"AI service operational using {provider.title()} ({model})."
    else:
        key_name = "GEMINI_API_KEY" if provider == "gemini" else "OPENAI_API_KEY"
        message = (
            f"No API key configured for provider '{provider}'. "
            f"Please set {key_name} in backend/.env to enable live AI summaries and notes."
        )

    return AIStatusResponse(
        provider=provider,
        model=model,
        is_configured=is_configured,
        message=message,
        providers=catalog,
    )


@router.get(
    "/status",
    response_model=AIStatusResponse,
    summary="Get AI Service Configuration Status",
    description="Returns the active LLM provider, supported providers, and readiness status without exposing secret API keys.",
)
async def get_ai_status():
    return _build_ai_status_response()


@router.put(
    "/provider",
    response_model=AIStatusResponse,
    summary="Switch Active AI Provider",
    description="Validates and switches the active AI provider between 'gemini' and 'openai' on the backend.",
)
async def update_ai_provider(request: AIProviderUpdateRequest):
    try:
        set_active_provider(request.provider)
    except AIServiceError as se:
        raise HTTPException(status_code=se.status_code, detail=se.message)
    return _build_ai_status_response()


@router.post(
    "/chat",
    response_model=AIChatResponse,
    summary="Chat with Document Context",
    description="Answers student questions strictly grounded in the selected document's extracted text.",
)
async def chat_with_document(
    request: AIChatRequest,
    current_user: Optional[User] = Depends(get_optional_user),
    db: AsyncSession = Depends(get_db),
):
    if request.document_id in DEMO_DOCUMENT_CONTENTS:
        demo = DEMO_DOCUMENT_CONTENTS[request.document_id]
        doc_title = demo["title"]
        text = demo["text"]
        pages = [
            ExtractedPage(
                page_number=1,
                text=text,
                char_count=len(text),
                word_count=len(text.split()),
                has_images=False,
            )
        ]
    else:
        await _verify_document_ownership(request.document_id, current_user, db)
        doc_title, pages = _load_or_reconstruct_pages(request.document_id)

    try:
        llm = get_llm_service()
        history_dicts = [{"role": m.role, "content": m.content} for m in request.history]
        return await llm.chat_with_document(
            document_title=doc_title,
            pages=pages,
            user_message=request.message,
            history=history_dicts,
        )
    except AIConfigurationError as ce:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "error": "AI_KEY_NOT_CONFIGURED",
                "message": ce.message,
                "provider": ce.provider,
                "env_variable": ce.env_var,
                "setup_guide": f"Add {ce.env_var}=\"your_key\" to backend/.env and restart backend.",
            },
        )
    except AIRateLimitError as re:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=re.message)
    except AITimeoutError as te:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=te.message)
    except AIServiceError as se:
        raise HTTPException(status_code=se.status_code, detail=se.message)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error during AI chat: {str(e)}")
