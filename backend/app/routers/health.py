from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.config import settings
from backend.app.db.session import get_db
from backend.app.schemas.health import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Backend Health Check",
    description="Returns the operational status, version, database connectivity, and engine readiness of the Cognify AI backend.",
)
async def get_health(db: AsyncSession = Depends(get_db)):
    db_ok = False
    try:
        await db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    engine_name = "postgresql" if "postgresql" in settings.effective_database_url else "sqlite"

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        database=db_ok,
        database_engine=engine_name,
        pymupdf_installed=True,
        upload_limit_mb=settings.MAX_UPLOAD_SIZE_MB,
    )
