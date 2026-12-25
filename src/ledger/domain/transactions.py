"""Transaction entity, the posting draft and the zero-sum rule."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final
from uuid import UUID

from ledger.domain.errors import BusinessRuleViolation, ValidationFailed
from ledger.domain.money import Money
from ledger.domain.types import Metadata

MIN_ENTRIES: Final = 2
MAX_ENTRIES: Final = 100


class TransactionKind(StrEnum):
    """What produced a transaction."""

    TRANSFER = "transfer"
    HOLD_CAPTURE = "hold_capture"
    REVERSAL = "reversal"


@dataclass(frozen=True, slots=True)
class EntryLine:
    """One requested movement on one account."""

    account_id: UUID
    money: Money

    def __post_init__(self) -> None:
        if self.money.is_zero():
            raise ValidationFailed("validation_error", "entry amount must not be zero")


@dataclass(frozen=True, slots=True)
class TransactionDraft:
    """A validated, balanced set of entries ready to be posted."""

    kind: TransactionKind
    lines: tuple[EntryLine, ...]
    description: str | None
    metadata: Metadata
    reverses_id: UUID | None = None

    def __post_init__(self) -> None:
        if not MIN_ENTRIES <= len(self.lines) <= MAX_ENTRIES:
            raise ValidationFailed(
                "validation_error", f"entries must number {MIN_ENTRIES}-{MAX_ENTRIES}"
            )
        if len({line.account_id for line in self.lines}) != len(self.lines):
            raise ValidationFailed("validation_error", "an account appears more than once")
        sums: defaultdict[str, int] = defaultdict(int)
        for line in self.lines:
            sums[line.money.currency.code] += line.money.amount
        unbalanced = sorted(code for code, total in sums.items() if total != 0)
        if unbalanced:
            raise ValidationFailed(
                "validation_error", f"entries do not sum to zero in {', '.join(unbalanced)}"
            )

    def account_ids(self) -> list[UUID]:
        """Return touched account ids sorted, so row locks are taken in one global order."""
        return sorted(line.account_id for line in self.lines)

    def delta_for(self, account_id: UUID) -> int:
        """Return the signed amount this draft moves on the account (0 if untouched)."""
        return sum(line.money.amount for line in self.lines if line.account_id == account_id)


@dataclass(frozen=True, slots=True)
class Entry:
    """A stored entry of a posted transaction."""

    id: int
    account_id: UUID
    money: Money


@dataclass(frozen=True, slots=True)
class Transaction:
    """A posted, immutable transaction."""

    id: UUID
    tenant_id: UUID
    kind: TransactionKind
    reverses_id: UUID | None
    description: str | None
    metadata: Metadata
    created_by_key_id: UUID | None
    created_at: datetime
    entries: tuple[Entry, ...]

    def reversal_draft(self, description: str | None) -> TransactionDraft:
        """Return the draft that undoes this transaction, or raise for a reversal."""
        if self.kind is TransactionKind.REVERSAL:
            raise BusinessRuleViolation("cannot_reverse_reversal", f"{self.id} is a reversal")
        return TransactionDraft(
            kind=TransactionKind.REVERSAL,
            lines=tuple(EntryLine(e.account_id, e.money.negated()) for e in self.entries),
            description=description,
            metadata={},
            reverses_id=self.id,
        )
