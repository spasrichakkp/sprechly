"""Liveness check used by scripts and the handoff checks (``curl /health``)."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.core.limiter import limiter

router = APIRouter(tags=["health"])


@router.get("/health")
@limiter.limit("60/minute")
async def health(request: Request) -> JSONResponse:  # noqa: ARG001 - required by the limiter
    return JSONResponse({"status": "ok"})
