from __future__ import annotations

import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi.responses import JSONResponse, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import correlation_id

logger = logging.getLogger(__name__)


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Attach a safe request ID to logs and every API response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        inbound = request.headers.get("x-correlation-id", "")
        request_id = inbound if inbound.isascii() and 1 <= len(inbound) <= 128 else str(uuid4())
        token = correlation_id.set(request_id)
        request.state.correlation_id = request_id
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("unhandled_request_error", extra={"path": request.url.path})
            response = JSONResponse(status_code=500, content={"detail": "Internal server error."})
        finally:
            elapsed_ms = round((perf_counter() - started) * 1000)
        response.headers["X-Correlation-ID"] = request_id
        logger.info(
            "request_completed path=%s method=%s status=%s duration_ms=%s",
            request.url.path,
            request.method,
            response.status_code,
            elapsed_ms,
        )
        correlation_id.reset(token)
        return response
