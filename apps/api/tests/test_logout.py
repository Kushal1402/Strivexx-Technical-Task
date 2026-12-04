"""Logout: revokes the session, so nothing issued for it works afterwards; always 204."""

from collections.abc import Callable
from http.cookies import Morsel

import httpx
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserSession

LOGOUT = "/api/v1/auth/logout"
REFRESH = "/api/v1/auth/refresh"
ME = "/api/v1/users/me"


def test_logout_then_refresh_401(
    client: TestClient,
    db: Session,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
) -> None:
    user = user_factory()
    login(client, user)
    access_token = client.cookies["access_token"]
    refresh_token = client.cookies["refresh_token"]

    response = client.post(LOGOUT)

    assert response.status_code == 204
    assert response.content == b""
    # The deletions used the same paths as the originals, so the jar really dropped them.
    assert not client.cookies

    assert client.post(REFRESH).json()["code"] == "REFRESH_TOKEN_INVALID"
    # Even a copy of the old cookies is useless now.
    replay = client.post(REFRESH, headers={"Cookie": f"refresh_token={refresh_token}"})
    assert replay.status_code == 401
    assert replay.json()["code"] == "REFRESH_TOKEN_INVALID"
    me = client.get(ME, headers={"Cookie": f"access_token={access_token}"})
    assert me.status_code == 401
    assert me.json()["code"] == "SESSION_REVOKED"

    db.expire_all()
    session = db.scalars(select(UserSession).where(UserSession.user_id == user.id)).one()
    assert session.revoked_reason == "logout"


def test_logout_with_only_access_cookie_revokes_session(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    login(client, user_factory())
    access_token = client.cookies["access_token"]

    response = client.post(LOGOUT, headers={"Cookie": f"access_token={access_token}"})

    assert response.status_code == 204
    assert client.get(ME, headers={"Cookie": f"access_token={access_token}"}).status_code == 401


def test_logout_without_cookies_is_idempotent_204(
    client: TestClient, set_cookies: Callable[[httpx.Response], dict[str, Morsel[str]]]
) -> None:
    for _ in range(2):
        response = client.post(LOGOUT)

        assert response.status_code == 204
        cookies = set_cookies(response)
        assert {name: cookie["path"] for name, cookie in cookies.items()} == {
            "access_token": "/",
            "refresh_token": "/api/v1/auth",
            "session_hint": "/",
        }
        assert all(cookie["max-age"] == "0" for cookie in cookies.values())
