"""Domain events recorded by use cases and written to the outbox on commit."""

from dataclasses import dataclass
from enum import StrEnum

from ledger.domain.types import JsonObject


class EventType(StrEnum):
    """Event names as published to webhooks."""

    ACCOUNT_CREATED = "account.created"
    TRANSACTION_POSTED = "transaction.posted"
    TRANSACTION_REVERSED = "transaction.reversed"


@dataclass(frozen=True, slots=True)
class DomainEvent:
    """Something that happened, with its JSON payload."""

    type: EventType
    data: JsonObject
