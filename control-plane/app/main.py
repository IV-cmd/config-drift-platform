import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError

from app.api.collection import router as collection_router
from app.api.drift import router as drift_router
from app.api.evidence import router as evidence_router
from app.api.health import router as health_router
from app.api.remediation import router as remediation_router
from app.metrics import install_metrics
from app.settings import Settings

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        engine = create_engine(config.database_url)
        app.state.engine = engine
        try:
            yield
        finally:
            engine.dispose()

    app = FastAPI(
        title="Config-Drift Control Plane",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.state.settings = config
    routers = (
        health_router,
        collection_router,
        drift_router,
        evidence_router,
        remediation_router,
    )
    for router in routers:
        app.include_router(router)
    install_metrics(app, routers)

    @app.exception_handler(SQLAlchemyError)
    async def database_error(_request: Request, error: SQLAlchemyError) -> JSONResponse:
        logger.warning("Database operation failed (%s)", type(error).__name__)
        return JSONResponse(
            {"detail": "Collection storage unavailable"},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    return app
