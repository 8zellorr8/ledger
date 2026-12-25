"""Currency and Money value objects."""

import re
from dataclasses import dataclass
from typing import Final

from ledger.domain.errors import ValidationFailed

# 10**15 minor units keeps sums of 100 entries far inside BIGINT (ADR 0001).
MAX_AMOUNT: Final = 10**15
_CURRENCY_PATTERN: Final = re.compile(r"[A-Z]{3}")


@dataclass(frozen=True, slots=True)
class Currency:
    """Three-letter uppercase currency code."""

    code: str

    def __post_init__(self) -> None:
        if not _CURRENCY_PATTERN.fullmatch(self.code):
            raise ValidationFailed("validation_error", "currency must match ^[A-Z]{3}$")


@dataclass(frozen=True, slots=True)
class Money:
    """Integer amount in minor units, always paired with its currency."""

    amount: int
    currency: Currency

    def __post_init__(self) -> None:
        # `type is int` also rejects bool, which is an int subclass.
        if type(self.amount) is not int:
            raise ValidationFailed("validation_error", "amount must be an integer")
        if abs(self.amount) > MAX_AMOUNT:
            raise ValidationFailed("validation_error", f"amount must not exceed {MAX_AMOUNT}")

    def negated(self) -> Money:
        """Return the same amount with the opposite sign."""
        return Money(-self.amount, self.currency)

    def is_zero(self) -> bool:
        """Return True when the amount is zero."""
        return self.amount == 0
