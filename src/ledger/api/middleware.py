"""Request id propagation and access logging."""

import logging
import re
import time
from contextvars import ContextVar
from typing import Final
from uuid import uuid7

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

REQUEST_ID_HEADER: Final = "X-Request-Id"
request_id_var: ContextVar[str | None] = ContextVar("request_id", default=None)

_VALID_REQUEST_ID: Final = re.compile(r"[\x20-\x7e]{1,128}")
_MILLISECONDS: Final = 1000
_access_logger = logging.getLogger("ledger.access")
_error_logger = logging.getLogger("ledger.error")


async def _plain_500(send: Send) -> None:
    """Send a minimal 500; the problem+json handler replaces it in a later task."""
    body = b"Internal Server Error"
    headers = [(b"content-type", b"text/plain"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": 500, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class RequestIdMiddleware:
    """Gives every request an id, echoes it in the response and logs one access line."""

    def __init__(self, app: ASGIApp) -> None:
        """Wrap the downstream ASGI app."""
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handle one ASGI call; non-HTTP scopes pass through untouched."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = self._request_id(scope)
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_var.set(request_id)
        status = 500  # stays 500 if the app raises before sending a response
        started_response = False
        started = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status, started_response
            if message["type"] == "http.response.start":
                status = message["status"]
                started_response = True
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = request_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            # Answer here: ServerErrorMiddleware sits outside us and would omit the id header.
            _error_logger.exception("unhandled exception")
            if not started_response:
                await _plain_500(send_with_id)
        finally:
            _access_logger.info(
                "request handled",
                extra={
                    # explicit: tests format the record after the request ends
                    "request_id": request_id,
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started) * _MILLISECONDS, 2),
                },
            )
            request_id_var.reset(token)

    @staticmethod
    def _request_id(scope: Scope) -> str:
        """Return the client's id if it is 1-128 printable ASCII, else a fresh one."""
        for name, value in scope["headers"]:
            if name == b"x-request-id":
                candidate: str = value.decode("latin-1")
                if _VALID_REQUEST_ID.fullmatch(candidate):
                    return candidate
        return uuid7().hex
