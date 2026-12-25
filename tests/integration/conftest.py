from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI

from ledger.entrypoints.config import Settings
from ledger.entrypoints.web import create_app


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Settings pointing at the throwaway test database."""
    return Settings(
        database_url="postgresql+asyncpg://ledger_app:ledger_app@localhost:5432/ledger_test",
        migrator_database_url="postgresql+asyncpg://postgres:postgres@localhost:5432/ledger_test",
    )


@pytest.fixture
async def app(settings: Settings) -> AsyncIterator[FastAPI]:
    """Application built from the test settings; its engine is disposed afterwards."""
    application = create_app(settings)
    yield application
    await application.state.engine.dispose()


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """HTTP client bound to the app in-process."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as http_client:
        yield http_client
