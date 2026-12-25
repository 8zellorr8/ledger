"""Account entity and its overdraft rule."""

from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from ledger.domain.errors import BusinessRuleViolation, ValidationFailed
from ledger.domain.money import Currency
from ledger.domain.types import Metadata


@dataclass(frozen=True, slots=True)
class NewAccount:
    """Input for opening an account."""

    currency: Currency
    external_ref: str | None
    allow_negative: bool
    metadata: Metadata


@dataclass(frozen=True, slots=True)
class Account:
    """A tenant's account with its posted balance and held amount."""

    id: UUID
    tenant_id: UUID
    currency: Currency
    external_ref: str | None
    allow_negative: bool
    posted_balance: int
    held_amount: int
    metadata: Metadata
    created_by_key_id: UUID | None
    created_at: datetime

    @property
    def available_balance(self) -> int:
        """Posted balance minus held amount."""
        return self.posted_balance - self.held_amount

    def ensure_currency(self, currency: Currency) -> None:
        """Raise ValidationFailed unless currency is the account's currency."""
        if currency != self.currency:
            raise ValidationFailed(
                "currency_mismatch", f"account {self.id} holds {self.currency.code}"
            )

    def with_posted(self, delta: int) -> Account:
        """Return a copy with delta applied, or raise if it would overdraw."""
        updated = replace(self, posted_balance=self.posted_balance + delta)
        if not self.allow_negative and updated.available_balance < 0:
            raise BusinessRuleViolation(
                "insufficient_funds",
                f"account {self.id} has {self.available_balance} available, {-delta} required",
            )
        return updated
