"""The three auth cookies (HANDOVER §7.5). Tokens travel only here, never in a JSON body.

All cookies are httpOnly and host-only (no Domain attribute). Each is cleared with the same path
it was set with, otherwise the browser keeps it.
"""

from datetime import UTC, datetime

from starlette.responses import Response

from app.core.config import API_PREFIX, settings
from app.core.security import AuthTokens

ACCESS_COOKIE = "access_token"
REFRESH_COOKIE = "refresh_token"
# Only a routing hint for the Next.js proxy ("probably logged in"). The API never reads it.
SESSION_HINT_COOKIE = "session_hint"

# The browser sends the refresh token only to the auth endpoints, never to the rest of the API.
REFRESH_COOKIE_PATH = f"{API_PREFIX}/auth"
ROOT_PATH = "/"


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def set_auth_cookies(response: Response, tokens: AuthTokens) -> None:
    refresh_max_age = max(int((tokens.refresh_expires_at - datetime.now(UTC)).total_seconds()), 0)

    response.set_cookie(
        ACCESS_COOKIE,
        tokens.access_token,
        max_age=settings.ACCESS_TOKEN_TTL_MINUTES * 60,
        path=ROOT_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    response.set_cookie(
        REFRESH_COOKIE,
        tokens.refresh_token,
        max_age=refresh_max_age,
        path=REFRESH_COOKIE_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="strict",
    )
    response.set_cookie(
        SESSION_HINT_COOKIE,
        "1",
        max_age=refresh_max_age,
        path=ROOT_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    _no_store(response)


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        ACCESS_COOKIE, path=ROOT_PATH, secure=settings.COOKIE_SECURE, httponly=True, samesite="lax"
    )
    response.delete_cookie(
        REFRESH_COOKIE,
        path=REFRESH_COOKIE_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="strict",
    )
    response.delete_cookie(
        SESSION_HINT_COOKIE,
        path=ROOT_PATH,
        secure=settings.COOKIE_SECURE,
        httponly=True,
        samesite="lax",
    )
    _no_store(response)
