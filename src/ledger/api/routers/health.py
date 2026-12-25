"""Liveness and readiness probes."""

from fastapi import APIRouter, Request, Response, status

router = APIRouter(tags=["service"])


@router.get("/healthz", operation_id="healthz", status_code=200)
async def healthz() -> dict[str, str]:
    """Report that the process is alive."""
    return {"status": "ok"}


@router.get(
    "/readyz",
    operation_id="readyz",
    status_code=200,
    responses={503: {"description": "Database unreachable.", "model": dict[str, str]}},
)
async def readyz(request: Request, response: Response) -> dict[str, str]:
    """Report whether the database is reachable."""
    if await request.app.state.readiness_probe():
        return {"status": "ok"}
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "unavailable"}
