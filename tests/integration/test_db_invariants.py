import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine


async def _seed(engine: AsyncEngine) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """Insert a tenant with KZT accounts `cash` (may go negative) and `wallet` (may not)."""
    tenant, cash, wallet = uuid.uuid7(), uuid.uuid7(), uuid.uuid7()
    async with engine.begin() as connection:
        await connection.execute(
            text("INSERT INTO tenants (id, name) VALUES (:id, 'acme')"), {"id": tenant}
        )
        for account_id, allow_negative in ((cash, True), (wallet, False)):
            await connection.execute(
                text(
                    "INSERT INTO accounts (id, tenant_id, currency, allow_negative) "
                    "VALUES (:id, :tenant, 'KZT', :neg)"
                ),
                {"id": account_id, "tenant": tenant, "neg": allow_negative},
            )
    return tenant, cash, wallet


async def _insert_transaction(connection: AsyncConnection, tenant: uuid.UUID) -> uuid.UUID:
    transaction = uuid.uuid7()
    await connection.execute(
        text("INSERT INTO transactions (id, tenant_id, kind) VALUES (:id, :tenant, 'transfer')"),
        {"id": transaction, "tenant": tenant},
    )
    return transaction


async def _insert_entry(  # noqa: PLR0913
    connection: AsyncConnection,
    tenant: uuid.UUID,
    transaction: uuid.UUID,
    *,
    account: uuid.UUID,
    amount: int,
    currency: str = "KZT",
) -> None:
    await connection.execute(
        text(
            "INSERT INTO entries (tenant_id, transaction_id, account_id, amount, currency) "
            "VALUES (:tenant, :tx, :account, :amount, :currency)"
        ),
        {
            "tenant": tenant,
            "tx": transaction,
            "account": account,
            "amount": amount,
            "currency": currency,
        },
    )


async def test_unbalanced_transaction_is_rejected_at_commit(app_engine: AsyncEngine) -> None:
    tenant, cash, _ = await _seed(app_engine)

    async with app_engine.connect() as connection:
        transaction = await _insert_transaction(connection, tenant)
        await _insert_entry(connection, tenant, transaction, account=cash, amount=100)
        with pytest.raises(DBAPIError, match="unbalanced"):
            await connection.commit()


async def test_balanced_transaction_commits(app_engine: AsyncEngine) -> None:
    tenant, cash, wallet = await _seed(app_engine)

    async with app_engine.connect() as connection:
        transaction = await _insert_transaction(connection, tenant)
        await _insert_entry(connection, tenant, transaction, account=cash, amount=-100)
        await _insert_entry(connection, tenant, transaction, account=wallet, amount=100)
        await connection.commit()


async def test_app_role_cannot_update_entries(app_engine: AsyncEngine) -> None:
    async with app_engine.connect() as connection:
        with pytest.raises(DBAPIError, match="permission denied"):
            await connection.execute(text("UPDATE entries SET amount = 1"))


async def test_app_role_cannot_delete_transactions(app_engine: AsyncEngine) -> None:
    async with app_engine.connect() as connection:
        with pytest.raises(DBAPIError, match="permission denied"):
            await connection.execute(text("DELETE FROM transactions"))


async def test_available_balance_cannot_go_negative(app_engine: AsyncEngine) -> None:
    _, _, wallet = await _seed(app_engine)

    async with app_engine.connect() as connection:
        with pytest.raises(IntegrityError):
            await connection.execute(
                text("UPDATE accounts SET posted_balance = -1 WHERE id = :id"), {"id": wallet}
            )


async def test_entry_currency_must_match_account(app_engine: AsyncEngine) -> None:
    tenant, cash, _ = await _seed(app_engine)

    async with app_engine.connect() as connection:
        transaction = await _insert_transaction(connection, tenant)
        with pytest.raises(IntegrityError):
            await _insert_entry(
                connection, tenant, transaction, account=cash, amount=100, currency="USD"
            )
