import json
import logging
import re

import httpx
import pytest

from ledger.entrypoints.logging import JsonFormatter

HEADER = "X-Request-Id"


async def test_request_id_is_generated_when_absent(client: httpx.AsyncClient) -> None:
    response = await client.get("/healthz")

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers[HEADER])


async def test_client_request_id_is_echoed(client: httpx.AsyncClient) -> None:
    response = await client.get("/healthz", headers={HEADER: "req-123"})

    assert response.headers[HEADER] == "req-123"


@pytest.mark.parametrize("invalid", ["x" * 129, "bad\nid"])
async def test_invalid_request_id_is_replaced(client: httpx.AsyncClient, invalid: str) -> None:
    response = await client.get("/healthz", headers={HEADER: invalid})

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers[HEADER])


async def test_access_log_line_is_json_with_request_id(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO, logger="ledger.access"):
        response = await client.get("/healthz")

    records = [r for r in caplog.records if r.name == "ledger.access"]
    assert len(records) == 1
    line = json.loads(JsonFormatter().format(records[0]))
    assert line["method"] == "GET"
    assert line["path"] == "/healthz"
    assert line["status"] == 200
    assert line["request_id"] == response.headers[HEADER]
    assert "duration_ms" in line
