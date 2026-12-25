import pytest

from ledger.domain.errors import ValidationFailed
from ledger.domain.money import MAX_AMOUNT, Currency, Money

KZT = Currency("KZT")


def test_currency_rejects_lowercase() -> None:
    with pytest.raises(ValidationFailed):
        Currency("kzt")


def test_money_rejects_bool_and_over_limit() -> None:
    with pytest.raises(ValidationFailed):
        Money(True, KZT)
    with pytest.raises(ValidationFailed):
        Money(MAX_AMOUNT + 1, KZT)
    assert Money(MAX_AMOUNT, KZT).amount == MAX_AMOUNT


def test_money_negated_keeps_currency() -> None:
    assert Money(5, KZT).negated() == Money(-5, KZT)
    assert Money(0, KZT).is_zero()
