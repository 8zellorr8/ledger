"""Alembic environment: async engine, owner-role URL from LEDGER_MIGRATOR_DATABASE_URL."""

import asyncio

from alembic import context
from sqlalchemy.engine import Connection

from ledger.entrypoints.config import load_settings
from ledger.infrastructure.db import make_engine
from ledger.infrastructure.models import Base

target_metadata = Base.metadata
url = load_settings().migrator_database_url


def run_offline() -> None:
    """Render SQL without a database connection."""
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _run_sync(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_online() -> None:
    """Run migrations over an async connection."""
    engine = make_engine(url)
    async with engine.connect() as connection:
        await connection.run_sync(_run_sync)
    await engine.dispose()


if context.is_offline_mode():
    run_offline()
else:
    asyncio.run(run_online())
