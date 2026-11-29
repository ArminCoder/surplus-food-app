"""FastAPI application entry point.

M1 exposes only the health endpoint and the standard error handlers. Routers for
auth, offers, reservations, partner and admin are added in later milestones.
"""

from fastapi import FastAPI

from app.api.v1 import admin, partner, user
from app.core.config import settings
from app.core.errors import register_error_handlers
from app.core.logging import setup_logging


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0",
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        docs_url=f"{settings.API_V1_PREFIX}/docs",
        redoc_url=None,
    )
    register_error_handlers(app)

    @app.get(f"{settings.API_V1_PREFIX}/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(admin.router, prefix=settings.API_V1_PREFIX)
    app.include_router(partner.router, prefix=settings.API_V1_PREFIX)
    app.include_router(user.router, prefix=settings.API_V1_PREFIX)

    return app


app = create_app()
