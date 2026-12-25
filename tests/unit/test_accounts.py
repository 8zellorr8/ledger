import pytest

from ledger.domain.errors import BusinessRuleViolation, ValidationFailed
from ledger.domain.money import Currency
from tests.unit.builders import an_account


def test_with_posted_returns_new_account() -> None:
    original = an_account(posted_balance=100)
    updated = original.with_posted(-40)
    assert (original.posted_balance, updated.posted_balance) == (100, 60)


def test_with_posted_rejects_overdraft() -> None:
    with pytest.raises(BusinessRuleViolation) as exc:
        an_account(posted_balance=100).with_posted(-101)
    assert exc.value.code == "insufficient_funds"


def test_with_posted_respects_held_amount() -> None:
    account = an_account(posted_balance=100, held_amount=50)
    assert account.available_balance == 50
    with pytest.raises(BusinessRuleViolation) as exc:
        account.with_posted(-60)
    assert exc.value.code == "insufficient_funds"


def test_negative_allowed_account_can_go_below_zero() -> None:
    assert an_account(allow_negative=True).with_posted(-5).posted_balance == -5


def test_ensure_currency_mismatch() -> None:
    account = an_account()
    account.ensure_currency(account.currency)
    with pytest.raises(ValidationFailed) as exc:
        account.ensure_currency(Currency("USD"))
    assert exc.value.code == "currency_mismatch"
