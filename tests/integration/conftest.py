import os
import subprocess
import sys
from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from ledger.entrypoints.config import Settings
from ledger.entrypoints.web import create_app
from ledger.infrastructure.db import make_engine
from ledger.infrastructure.models import Base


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


@pytest.fixture(scope="session", autouse=True)
def migrated_db(settings: Settings) -> None:
    """Apply migrations to the test database once per session."""
    # Subprocess: env.py calls asyncio.run, which must not share the test event loop.
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        check=True,
        env={**os.environ, "LEDGER_MIGRATOR_DATABASE_URL": settings.migrator_database_url},
    )


@pytest.fixture(scope="session")
async def app_engine(settings: Settings) -> AsyncIterator[AsyncEngine]:
    """Engine connecting as the restricted application role."""
    engine = make_engine(settings.database_url)
    yield engine
    await engine.dispose()


@pytest.fixture(scope="session")
async def migrator_engine(settings: Settings) -> AsyncIterator[AsyncEngine]:
    """Engine connecting as the table owner."""
    engine = make_engine(settings.migrator_database_url)
    yield engine
    await engine.dispose()


@pytest.fixture(autouse=True)
async def clean_db(migrated_db: None, migrator_engine: AsyncEngine) -> None:  # noqa: ARG001
    """Empty every table before each test."""
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    async with migrator_engine.begin() as connection:
        await connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
