import sys
import logging
from typing import AsyncGenerator
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from backend.app.config import settings
from backend.app.db.base import Base

logger = logging.getLogger(__name__)

db_url = settings.effective_database_url

# Configure connect_args & pooling based on database dialect and runtime
connect_args = {}
engine_kwargs = {
    "echo": False,
    "future": True,
}

if db_url.startswith("sqlite"):
    connect_args["check_same_thread"] = False
else:
    engine_kwargs["pool_pre_ping"] = True

# In test suites (Starlette TestClient creates new event loops per client),
# NullPool prevents asyncpg connections from being reused across closed loops.
if "unittest" in sys.modules or "pytest" in sys.modules or settings.ENVIRONMENT == "test":
    engine_kwargs["poolclass"] = NullPool
    engine_kwargs.pop("pool_pre_ping", None)

async_engine = create_async_engine(
    db_url,
    connect_args=connect_args,
    **engine_kwargs,
)

async_session_maker = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI Dependency for providing an async database session."""
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db() -> None:
    """Create all registered database tables if they do not already exist."""
    # Ensure all models are imported into metadata before create_all
    import backend.app.models  # noqa: F401

    try:
        async with async_engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database schema initialized successfully at %s", db_url)
    except Exception as e:
        logger.error("Failed to initialize database schema: %s", e)
        raise

