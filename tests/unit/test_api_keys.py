import hashlib
import re
from uuid import uuid4

import pytest

from ledger.domain.api_keys import StoredApiKey, generate_api_key, parse_prefix
from ledger.domain.errors import AuthenticationFailed


def test_generated_key_format_and_hash() -> None:
    issued = generate_api_key()
    assert issued.full_key.startswith("lk_")
    assert re.fullmatch(r"[0-9a-f]{8}", issued.prefix)
    assert issued.full_key.startswith(f"lk_{issued.prefix}_")
    assert issued.key_hash == hashlib.sha256(issued.full_key.encode()).hexdigest()
    assert parse_prefix(issued.full_key) == issued.prefix


@pytest.mark.parametrize("raw", ["garbage", "lk__x", "", "lk_abc_x", "xx_12345678_s"])
def test_parse_prefix_rejects_garbage(raw: str) -> None:
    with pytest.raises(AuthenticationFailed):
        parse_prefix(raw)


def test_stored_key_matches_only_exact_key() -> None:
    issued = generate_api_key()
    stored = StoredApiKey(uuid4(), uuid4(), issued.key_hash)
    assert stored.matches(issued.full_key)
    assert not stored.matches(issued.full_key + "x")
