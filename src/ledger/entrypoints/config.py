"""Environment-driven settings."""

import os
from dataclasses import dataclass

DEFAULT_DATABASE_URL = "postgresql+asyncpg://ledger_app:ledger_app@localhost:5432/ledger"
DEFAULT_MIGRATOR_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/ledger"


@dataclass(frozen=True, slots=True)
class Settings:
    """Runtime configuration; the migrator URL uses the table-owner role."""

    database_url: str
    migrator_database_url: str


def load_settings() -> Settings:
    """Read settings from LEDGER_* environment variables, falling back to local defaults."""
    return Settings(
        database_url=os.environ.get("LEDGER_DATABASE_URL", DEFAULT_DATABASE_URL),
        migrator_database_url=os.environ.get(
            "LEDGER_MIGRATOR_DATABASE_URL", DEFAULT_MIGRATOR_DATABASE_URL
        ),
    )
