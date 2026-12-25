import pytest

from ledger.domain.errors import ValidationFailed
from ledger.domain.types import validate_metadata


def test_metadata_accepts_flat_strings() -> None:
    assert validate_metadata({"order_id": "1042"}) == {"order_id": "1042"}


@pytest.mark.parametrize(
    "raw",
    [
        {f"k{i}": "v" for i in range(51)},
        {"k" * 41: "v"},
        {"": "v"},
        {"k": "v" * 501},
    ],
)
def test_metadata_rejects_limits(raw: dict[str, str]) -> None:
    with pytest.raises(ValidationFailed):
        validate_metadata(raw)


def test_metadata_accepts_exact_limits() -> None:
    raw = {f"{i:040d}": "v" * 500 for i in range(50)}
    assert validate_metadata(raw) == raw


@pytest.mark.parametrize("raw", [{"n": 1}, {"x": {"y": "z"}}])
def test_metadata_rejects_non_string_values(raw: dict[str, object]) -> None:
    with pytest.raises(ValidationFailed):
        validate_metadata(raw)
