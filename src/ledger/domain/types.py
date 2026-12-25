"""Shared domain types and the metadata rule."""

from collections.abc import Mapping
from typing import Any, Final

from ledger.domain.errors import ValidationFailed

JsonObject = dict[str, Any]
Metadata = dict[str, str]

MAX_METADATA_KEYS: Final = 50
MAX_METADATA_KEY_LENGTH: Final = 40
MAX_METADATA_VALUE_LENGTH: Final = 500


def validate_metadata(raw: Mapping[str, object]) -> Metadata:
    """Return raw as flat string metadata or raise ValidationFailed."""
    if len(raw) > MAX_METADATA_KEYS:
        raise ValidationFailed(
            "validation_error", f"metadata has more than {MAX_METADATA_KEYS} keys"
        )
    result: Metadata = {}
    for key, value in raw.items():
        if not 1 <= len(key) <= MAX_METADATA_KEY_LENGTH:
            raise ValidationFailed(
                "validation_error", f"metadata key must be 1-{MAX_METADATA_KEY_LENGTH} characters"
            )
        if not isinstance(value, str) or len(value) > MAX_METADATA_VALUE_LENGTH:
            raise ValidationFailed(
                "validation_error",
                f"metadata value for '{key}' must be a string of at most "
                f"{MAX_METADATA_VALUE_LENGTH} characters",
            )
        result[key] = value
    return result
