from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.app.config import settings
from backend.app.db.session import init_db
from backend.app.routers import health, auth, documents, ai, youtube, quizzes
from backend.app.services.ocr_service import signal_ocr_shutdown


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: ensure storage directories exist
    settings.storage_path
    # Initialize database tables
    await init_db()
    yield
    # Shutdown: signal any active background OCR loops to exit cleanly
    signal_ocr_shutdown()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "Cognify AI Backend Service — Ingests academic PDFs, validates documents, "
        "extracts page-by-page text with PyMuPDF, and generates grounded study summaries "
        "and structured notes using LLMs."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# Configure CORS for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API Routers
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(documents.router)
app.include_router(ai.router)
app.include_router(youtube.router)
app.include_router(quizzes.router)


@app.get("/", include_in_schema=False)
async def root_redirect():
    return {
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "docs_url": "/docs",
        "health_check": "/health",
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "backend.app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
    )
