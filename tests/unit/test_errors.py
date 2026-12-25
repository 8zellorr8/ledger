import pytest

from ledger.domain.errors import ERROR_TITLES, LedgerError, NotFound

STAGE_1_CODES = [
    "unauthorized",
    "idempotency_key_required",
    "validation_error",
    "idempotency_key_reused",
    "currency_mismatch",
    "account_not_found",
    "transaction_not_found",
    "insufficient_funds",
    "external_ref_taken",
    "already_reversed",
    "cannot_reverse_reversal",
    "internal_error",
]


@pytest.mark.parametrize("code", STAGE_1_CODES)
def test_every_error_code_has_title(code: str) -> None:
    assert ERROR_TITLES[code]


def test_error_exposes_code_title_detail() -> None:
    error = NotFound("account_not_found", "no such account")
    assert (error.code, error.title, error.detail) == (
        "account_not_found",
        ERROR_TITLES["account_not_found"],
        "no such account",
    )


def test_unknown_error_code_is_rejected() -> None:
    with pytest.raises(KeyError):
        LedgerError("nope")
