"""Engine, session factory and readiness probe."""

from collections.abc import Awaitable, Callable

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def make_engine(url: str) -> AsyncEngine:
    """Create the async engine with the project's pool sizing."""
    return create_async_engine(url, pool_size=20, max_overflow=10)


def make_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Create a session factory; objects stay readable after commit."""
    return async_sessionmaker(engine, expire_on_commit=False)


def make_readiness_probe(engine: AsyncEngine) -> Callable[[], Awaitable[bool]]:
    """Build a probe that reports whether the database answers `SELECT 1`."""

    async def probe() -> bool:
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except SQLAlchemyError, OSError:
            return False
        return True

    return probe
