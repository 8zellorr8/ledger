"""Domain errors: one class per HTTP-status family, one code per failure."""

from typing import Final

# Titles stay constant per code (RFC 9457 `title`); `detail` is free text.
ERROR_TITLES: Final[dict[str, str]] = {
    "unauthorized": "Unauthorized",
    "idempotency_key_required": "Idempotency key required",
    "validation_error": "Validation error",
    "idempotency_key_reused": "Idempotency key reused",
    "currency_mismatch": "Currency mismatch",
    "account_not_found": "Account not found",
    "transaction_not_found": "Transaction not found",
    "insufficient_funds": "Insufficient funds",
    "external_ref_taken": "External reference taken",
    "already_reversed": "Transaction already reversed",
    "cannot_reverse_reversal": "Cannot reverse a reversal",
    "internal_error": "Internal error",
}


class LedgerError(Exception):
    """Base class of every error the domain raises on purpose."""

    def __init__(self, code: str, detail: str | None = None) -> None:
        self._title = ERROR_TITLES[code]  # unknown code is a programming error: KeyError
        self._code = code
        self._detail = detail
        super().__init__(detail or self._title)

    @property
    def code(self) -> str:
        """Machine-readable code from docs/errors.md."""
        return self._code

    @property
    def title(self) -> str:
        """Human title, fixed for a given code."""
        return self._title

    @property
    def detail(self) -> str | None:
        """Free-text explanation for this occurrence."""
        return self._detail


class AuthenticationFailed(LedgerError):
    """The API key is missing, malformed, unknown or revoked."""


class BadRequest(LedgerError):
    """The request is malformed outside its body."""


class ValidationFailed(LedgerError):
    """The input violates a validation rule."""


class NotFound(LedgerError):
    """The resource does not exist or belongs to another tenant."""


class BusinessRuleViolation(LedgerError):
    """The request is valid but conflicts with the current state."""
