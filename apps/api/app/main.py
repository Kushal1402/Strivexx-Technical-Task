from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.routes import admin, auth, dashboard, health, sessions, users
from app.core.config import API_PREFIX, settings
from app.core.errors import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import (
    access_log_middleware,
    origin_check_middleware,
    request_id_middleware,
    security_headers_middleware,
)

API_DESCRIPTION = """
Authentication API for the Next.js app.

**Authentication uses httpOnly cookies only.** No endpoint returns a token in its JSON body.

To use "Try it out" here: call `POST /api/v1/auth/login` first. The browser stores the cookies,
and because this page is served by the API itself (same origin), it sends them with every later
request automatically.

Every error response is an RFC 9457 problem (`application/problem+json`) with a stable `code`.
"""

OPENAPI_TAGS = [
    {"name": "auth", "description": "Register, login, token refresh, logout, email flows."},
    {"name": "users", "description": "The current user."},
    {"name": "dashboard", "description": "Dashboard data (verified email required)."},
    {"name": "sessions", "description": "Active sessions and device logout."},
    {"name": "admin", "description": "Admin-only user list."},
    {"name": "health", "description": "Liveness and database check."},
]


def create_app() -> FastAPI:
    configure_logging(settings.LOG_LEVEL)

    app = FastAPI(
        title="Auth API",
        version="1.0.0",
        description=API_DESCRIPTION,
        openapi_tags=OPENAPI_TAGS,
    )
    register_exception_handlers(app)

    app.add_middleware(
        CORSMiddleware, allow_origins=settings.ALLOWED_ORIGINS, allow_credentials=True
    )
    app.add_middleware(BaseHTTPMiddleware, dispatch=security_headers_middleware)
    app.add_middleware(BaseHTTPMiddleware, dispatch=origin_check_middleware)
    app.add_middleware(BaseHTTPMiddleware, dispatch=access_log_middleware)
    app.add_middleware(BaseHTTPMiddleware, dispatch=request_id_middleware)

    app.include_router(health.router)
    app.include_router(auth.router, prefix=API_PREFIX)
    app.include_router(users.router, prefix=API_PREFIX)
    app.include_router(dashboard.router, prefix=API_PREFIX)
    app.include_router(sessions.router, prefix=API_PREFIX)
    app.include_router(admin.router, prefix=API_PREFIX)
    return app


app = create_app()
