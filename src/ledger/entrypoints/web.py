"""Application factory and composition root."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from ledger.api.middleware import RequestIdMiddleware
from ledger.api.routers import health
from ledger.entrypoints.config import Settings, load_settings
from ledger.entrypoints.logging import configure_logging
from ledger.infrastructure.db import make_engine, make_readiness_probe


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app; the engine is created here because tests skip lifespan."""
    configure_logging()
    settings = settings or load_settings()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = FastAPI(title="Ledger", lifespan=lifespan)
    app.state.engine = engine
    app.state.readiness_probe = make_readiness_probe(engine)
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health.router)
    return app


app = create_app()
