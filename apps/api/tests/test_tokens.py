"""Access tokens and refresh rotation: expiry, tampering, reuse detection, the race grace window
and the session's absolute cap.

Tokens replayed "by an attacker" or after a time jump are sent in an explicit Cookie header:
the client's cookie jar drops cookies whose Max-Age has passed, and the API must be tested on
what it receives, not on what a well-behaved browser would still send.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from http.cookies import Morsel

import httpx
import jwt
import pytest
import time_machine
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.logging import configure_logging
from app.models import RefreshToken, User, UserSession

ME = "/api/v1/users/me"
REFRESH = "/api/v1/auth/refresh"
PAST_GRACE = timedelta(seconds=settings.REFRESH_REUSE_GRACE_SECONDS + 1)


def with_access(token: str) -> dict[str, str]:
    return {"Cookie": f"access_token={token}"}


def with_refresh(token: str) -> dict[str, str]:
    return {"Cookie": f"refresh_token={token}"}


def test_me_without_cookie_401(client: TestClient) -> None:
    response = client.get(ME)

    assert response.status_code == 401
    assert response.json()["code"] == "NOT_AUTHENTICATED"


def test_expired_access_token_401_token_expired(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    user = user_factory()
    login(client, user)
    me = client.get(ME)
    assert me.status_code == 200
    assert me.json()["email"] == user.email
    access_token = client.cookies["access_token"]

    expired_at = datetime.now(UTC) + timedelta(
        minutes=settings.ACCESS_TOKEN_TTL_MINUTES, seconds=11
    )
    with time_machine.travel(expired_at, tick=False):
        response = client.get(ME, headers=with_access(access_token))

    assert response.status_code == 401
    assert response.json()["code"] == "TOKEN_EXPIRED"


def test_tampered_jwt_401(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    login(client, user_factory())
    valid = client.cookies["access_token"]
    claims = jwt.decode(valid, options={"verify_signature": False})
    secret = settings.JWT_SECRET.get_secret_value()
    header, payload, signature = valid.split(".")
    without_sid = {key: value for key, value in claims.items() if key != "sid"}

    forged = {
        "bad signature": f"{header}.{payload}.{signature[::-1]}",
        "alg none": jwt.encode(claims, None, algorithm="none"),
        "other secret": jwt.encode(claims, "x" * 40, algorithm="HS256"),
        "other algorithm": jwt.encode(claims, secret, algorithm="HS512"),
        "not an access token": jwt.encode({**claims, "type": "refresh"}, secret, "HS256"),
        "missing claim": jwt.encode(without_sid, secret, algorithm="HS256"),
        "not a jwt": "not-a-jwt",
    }
    for case, token in forged.items():
        response = client.get(ME, headers=with_access(token))
        assert response.status_code == 401, case
        assert response.json()["code"] == "TOKEN_INVALID", case


def test_refresh_rotates_token_and_old_token_is_rejected(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    login(client, user_factory())
    old_access = client.cookies["access_token"]
    old_refresh = client.cookies["refresh_token"]

    response = client.post(REFRESH)

    assert response.status_code == 200
    assert set(response.json()) == {"access_expires_at"}
    assert response.headers["Cache-Control"] == "no-store"
    new_access = client.cookies["access_token"]
    new_refresh = client.cookies["refresh_token"]
    assert new_access != old_access
    assert new_refresh != old_refresh
    assert new_refresh not in response.text
    assert client.get(ME).status_code == 200

    with time_machine.travel(datetime.now(UTC) + PAST_GRACE, tick=False):
        replay = client.post(REFRESH, headers=with_refresh(old_refresh))

    assert replay.status_code == 401
    assert replay.json()["code"] == "REFRESH_TOKEN_REUSED"


def test_refresh_token_reuse_revokes_session(
    capsys: pytest.CaptureFixture[str],
    client: TestClient,
    db: Session,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
    set_cookies: Callable[[httpx.Response], dict[str, Morsel[str]]],
) -> None:
    # The client fixture configured logging before capsys took over stderr; point the log
    # handler at the captured stderr so the WARN line can be asserted on.
    configure_logging(settings.LOG_LEVEL)
    user = user_factory()
    login(client, user)
    stolen = client.cookies["refresh_token"]
    assert client.post(REFRESH).status_code == 200  # the real user rotates; `stolen` is now old
    current_access = client.cookies["access_token"]
    current_refresh = client.cookies["refresh_token"]

    with time_machine.travel(datetime.now(UTC) + PAST_GRACE, tick=False):
        replay = client.post(
            REFRESH, headers={**with_refresh(stolen), "X-Request-ID": "reuse-test-1"}
        )

    assert replay.status_code == 401
    assert replay.json()["code"] == "REFRESH_TOKEN_REUSED"
    assert {cookie["max-age"] for cookie in set_cookies(replay).values()} == {"0"}

    # The whole session is revoked: the legitimate user's newest tokens stop working too.
    db.expire_all()
    session = db.scalars(select(UserSession).where(UserSession.user_id == user.id)).one()
    assert session.revoked_reason == "reuse_detected"
    tokens = db.scalars(select(RefreshToken).where(RefreshToken.session_id == session.id)).all()
    assert all(token.revoked_at is not None for token in tokens)
    newest = client.post(REFRESH, headers=with_refresh(current_refresh))
    assert newest.json()["code"] == "REFRESH_TOKEN_INVALID"
    me = client.get(ME, headers=with_access(current_access))
    assert me.status_code == 401
    assert me.json()["code"] == "SESSION_REVOKED"

    logs = capsys.readouterr().err
    assert (
        "WARNING app.services.auth_service [request_id=reuse-test-1] Refresh token reuse "
        f"detected; session revoked user_id={user.id} session_id={session.id}"
    ) in logs
    assert stolen not in logs


def test_refresh_within_grace_window_returns_stale_without_revoking(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    login(client, user_factory())
    old_refresh = client.cookies["refresh_token"]
    assert client.post(REFRESH).status_code == 200  # tab A wins the race
    new_refresh = client.cookies["refresh_token"]

    # Tab B sent the same (now rotated) token a moment later.
    late = client.post(REFRESH, headers=with_refresh(old_refresh))

    assert late.status_code == 401
    assert late.json()["code"] == "REFRESH_TOKEN_STALE"
    assert "set-cookie" not in late.headers  # tab A's new cookies are kept
    # The session is still alive: the newer token refreshes normally.
    assert client.post(REFRESH, headers=with_refresh(new_refresh)).status_code == 200
    assert client.get(ME).status_code == 200


def test_session_absolute_expiry_rejects_refresh(
    client: TestClient,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
    set_cookies: Callable[[httpx.Response], dict[str, Morsel[str]]],
) -> None:
    logged_in_at = datetime.now(UTC)
    login(client, user_factory())
    cap = timedelta(days=settings.SESSION_MAX_AGE_DAYS)  # 30 days

    # Refreshing every 6 days keeps the session going past the 7-day refresh-token lifetime...
    for day in (6, 12, 18, 24):
        with time_machine.travel(logged_in_at + timedelta(days=day), tick=False):
            response = client.post(REFRESH)
        assert response.status_code == 200, f"day {day}"

    # ...but the token issued on day 24 lives only until the cap (6 days), not for 7 days.
    max_age = int(set_cookies(response)["refresh_token"]["max-age"])
    assert max_age <= (cap - timedelta(days=24)).total_seconds()
    last_refresh = client.cookies["refresh_token"]

    with time_machine.travel(logged_in_at + cap + timedelta(minutes=1), tick=False):
        response = client.post(REFRESH, headers=with_refresh(last_refresh))

    assert response.status_code == 401
    assert response.json()["code"] == "REFRESH_TOKEN_INVALID"
