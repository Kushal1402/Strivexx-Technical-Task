"""HTTP middleware, as plain functions. app.main.create_app() registers them so a request passes
through: request ID -> access log -> origin check -> security headers -> CORS -> route.
"""

import logging
import re
import time
import uuid
from http import HTTPStatus

from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings
from app.core.errors import problem_response
from app.core.logging import request_id_var

access_logger = logging.getLogger("app.access")

REQUEST_ID_HEADER = "X-Request-ID"
# Accept a caller's ID only if it is short and harmless to print in a log line.
VALID_REQUEST_ID = re.compile(r"[A-Za-z0-9._-]{1,64}")

UNSAFE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


async def request_id_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    incoming = request.headers.get(REQUEST_ID_HEADER, "")
    request_id = incoming if VALID_REQUEST_ID.fullmatch(incoming) else uuid.uuid4().hex
    request_id_var.set(request_id)
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    return response


async def access_log_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    # Logs the path only: never the query string, headers, cookies or body.
    started = time.perf_counter()
    status = HTTPStatus.INTERNAL_SERVER_ERROR  # kept if the route raises
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        duration_ms = (time.perf_counter() - started) * 1000
        access_logger.info("%s %s %d %.1fms", request.method, request.url.path, status, duration_ms)


async def origin_check_middleware(request: Request, call_next: RequestResponseEndpoint) -> Response:
    origin = request.headers.get("origin")
    if (
        request.method in UNSAFE_METHODS
        and origin is not None
        and origin not in settings.ALLOWED_ORIGINS
    ):
        return problem_response(
            HTTPStatus.FORBIDDEN,
            "ORIGIN_NOT_ALLOWED",
            "Requests from this origin are not allowed.",
        )
    return await call_next(request)


async def security_headers_middleware(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response
