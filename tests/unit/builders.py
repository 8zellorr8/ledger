"""Object Mothers for unit tests: sensible defaults, tests state only what matters."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from ledger.domain.accounts import Account
from ledger.domain.money import Currency, Money
from ledger.domain.transactions import (
    Entry,
    EntryLine,
    Transaction,
    TransactionDraft,
    TransactionKind,
)

KZT = Currency("KZT")
NOW = datetime(2026, 1, 1, tzinfo=UTC)


def an_account(**overrides: Any) -> Account:
    """Build an Account (KZT, zero balance, no overdraft) with the given overrides."""
    fields: dict[str, Any] = {
        "id": uuid4(),
        "tenant_id": uuid4(),
        "currency": KZT,
        "external_ref": None,
        "allow_negative": False,
        "posted_balance": 0,
        "held_amount": 0,
        "metadata": {},
        "created_by_key_id": None,
        "created_at": NOW,
    }
    return Account(**{**fields, **overrides})


def a_draft(
    *lines: tuple[UUID, int],
    currency: str = "KZT",
    kind: TransactionKind = TransactionKind.TRANSFER,
) -> TransactionDraft:
    """Build a TransactionDraft from (account_id, amount) pairs in one currency."""
    money_lines = tuple(EntryLine(acc, Money(amount, Currency(currency))) for acc, amount in lines)
    return TransactionDraft(kind=kind, lines=money_lines, description=None, metadata={})


def a_transaction(**overrides: Any) -> Transaction:
    """Build a balanced two-entry KZT transfer with the given overrides."""
    fields: dict[str, Any] = {
        "id": uuid4(),
        "tenant_id": uuid4(),
        "kind": TransactionKind.TRANSFER,
        "reverses_id": None,
        "description": None,
        "metadata": {},
        "created_by_key_id": None,
        "created_at": NOW,
        "entries": (
            Entry(1, uuid4(), Money(-100, KZT)),
            Entry(2, uuid4(), Money(100, KZT)),
        ),
    }
    return Transaction(**{**fields, **overrides})
