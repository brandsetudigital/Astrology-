"""FastAPI application entry point for the Internal AI Astrology CRM Backend."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse

from app.api.v1 import api_v1_router
from app.core.config import settings
from app.core.database import engine
from app.core.exceptions import register_exception_handlers
from app.core.logging import RequestLoggingMiddleware, get_logger, setup_logging
from app.core.test_ui import TEST_UI_HTML

setup_logging(settings.LOG_LEVEL)
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application startup and graceful shutdown."""
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    logger.info("startup", project=settings.PROJECT_NAME, version=settings.VERSION)
    yield
    await engine.dispose()
    logger.info("shutdown", project=settings.PROJECT_NAME)


def create_application() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    prefix = settings.effective_api_prefix
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        openapi_url=f"{prefix}/openapi.json",
        docs_url=f"{prefix}/docs",
        redoc_url=f"{prefix}/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RequestLoggingMiddleware, quiet_success=settings.APP_ENV == "development")

    register_exception_handlers(app)
    app.include_router(api_v1_router, prefix=prefix)

    @app.get("/", tags=["System"])
    async def root() -> dict[str, object]:
        """Root service status endpoint."""
        return {
            "success": True,
            "message": "Astrology CRM Backend is running",
            "project": settings.PROJECT_NAME,
            "version": settings.VERSION,
            "status": "active",
            "documentation": f"{prefix}/docs",
        }

    @app.get("/health", tags=["System"])
    async def root_health_check() -> dict[str, str]:
        """Root liveness check endpoint."""
        return {
            "status": "healthy",
            "service": settings.PROJECT_NAME,
        }

    @app.get("/docs", include_in_schema=False)
    async def docs_redirect() -> RedirectResponse:
        """Redirect root /docs to versioned Swagger UI."""
        return RedirectResponse(url=f"{prefix}/docs")

    @app.get("/redoc", include_in_schema=False)
    async def redoc_redirect() -> RedirectResponse:
        """Redirect root /redoc to versioned ReDoc UI."""
        return RedirectResponse(url=f"{prefix}/redoc")

    if settings.APP_ENV != "production":
        @app.get("/test-ui", response_class=HTMLResponse, include_in_schema=False)
        async def internal_test_ui() -> HTMLResponse:
            """Serve internal QA & Kundli visual testing console in non-production environments."""
            return HTMLResponse(content=TEST_UI_HTML)

    return app


app = create_application()
