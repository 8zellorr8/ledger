from uuid import uuid4

import pytest

from ledger.domain.errors import BusinessRuleViolation, ValidationFailed
from ledger.domain.money import Currency, Money
from ledger.domain.transactions import (
    MAX_ENTRIES,
    EntryLine,
    TransactionDraft,
    TransactionKind,
)
from tests.unit.builders import KZT, a_draft, a_transaction

USD = Currency("USD")


def test_draft_requires_zero_sum_per_currency() -> None:
    with pytest.raises(ValidationFailed):
        a_draft((uuid4(), -100), (uuid4(), 90))


def test_draft_accepts_balanced_multi_currency() -> None:
    a, b, c, d = uuid4(), uuid4(), uuid4(), uuid4()
    lines = (
        EntryLine(a, Money(-500, KZT)),
        EntryLine(b, Money(500, KZT)),
        EntryLine(c, Money(-7, USD)),
        EntryLine(d, Money(7, USD)),
    )
    draft = TransactionDraft(TransactionKind.TRANSFER, lines, None, {})
    assert draft.delta_for(c) == -7


def test_draft_rejects_duplicate_account() -> None:
    a, b = uuid4(), uuid4()
    with pytest.raises(ValidationFailed):
        a_draft((a, -50), (a, -50), (b, 100))


def test_draft_rejects_one_or_more_than_100_lines() -> None:
    with pytest.raises(ValidationFailed):
        a_draft((uuid4(), 1))
    many = [(uuid4(), 1 if i % 2 else -1) for i in range(MAX_ENTRIES + 1)]
    with pytest.raises(ValidationFailed):
        a_draft(*many)
    assert len(a_draft(*many[:MAX_ENTRIES]).lines) == MAX_ENTRIES


def test_entry_line_rejects_zero() -> None:
    with pytest.raises(ValidationFailed):
        EntryLine(uuid4(), Money(0, KZT))


def test_draft_account_ids_are_sorted() -> None:
    ids = [uuid4() for _ in range(4)]
    draft = a_draft((ids[0], -1), (ids[1], 1), (ids[2], -1), (ids[3], 1))
    assert draft.account_ids() == sorted(ids)


def test_reversal_draft_mirrors_lines() -> None:
    tx = a_transaction()
    draft = tx.reversal_draft("oops")
    assert draft.kind is TransactionKind.REVERSAL
    assert draft.reverses_id == tx.id
    assert draft.description == "oops"
    assert [(line.account_id, line.money.amount) for line in draft.lines] == [
        (e.account_id, -e.money.amount) for e in tx.entries
    ]


def test_reversal_of_reversal_is_rejected() -> None:
    tx = a_transaction(kind=TransactionKind.REVERSAL, reverses_id=uuid4())
    with pytest.raises(BusinessRuleViolation) as exc:
        tx.reversal_draft(None)
    assert exc.value.code == "cannot_reverse_reversal"
