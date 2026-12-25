"""API key generation, parsing and verification (ADR 0003)."""

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass
from typing import Final
from uuid import UUID

from ledger.domain.errors import AuthenticationFailed

KEY_PREFIX: Final = "lk"
_PREFIX_BYTES: Final = 4  # token_hex(4) -> 8 hex characters
_SECRET_BYTES: Final = 32  # 256 bits of entropy
_KEY_PATTERN: Final = re.compile(rf"{KEY_PREFIX}_([0-9a-f]{{8}})_.+", re.DOTALL)


@dataclass(frozen=True, slots=True)
class IssuedApiKey:
    """A freshly generated key; full_key is shown once and never stored."""

    full_key: str
    prefix: str
    key_hash: str


def _hash(raw_key: str) -> str:
    return hashlib.sha256(raw_key.encode()).hexdigest()


def generate_api_key() -> IssuedApiKey:
    """Generate a new key with its lookup prefix and storable hash."""
    prefix = secrets.token_hex(_PREFIX_BYTES)
    full_key = f"{KEY_PREFIX}_{prefix}_{secrets.token_urlsafe(_SECRET_BYTES)}"
    return IssuedApiKey(full_key, prefix, _hash(full_key))


def parse_prefix(raw_key: str) -> str:
    """Return the lookup prefix of a raw key or raise AuthenticationFailed."""
    match = _KEY_PATTERN.fullmatch(raw_key)
    if match is None:
        # Same error for every failure so the response does not reveal which part was wrong.
        raise AuthenticationFailed("unauthorized")
    return match.group(1)


@dataclass(frozen=True, slots=True)
class StoredApiKey:
    """An API key as stored: identity, owner and hash."""

    id: UUID
    tenant_id: UUID
    key_hash: str

    def matches(self, raw_key: str) -> bool:
        """Compare the raw key against the stored hash in constant time."""
        return hmac.compare_digest(_hash(raw_key), self.key_hash)
