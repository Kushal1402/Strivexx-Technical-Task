"""Active sessions ("devices"): listing, revoking one, and logging out every other device.

Two devices are two TestClients on the same app, each with its own cookie jar.
"""

from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from http.cookies import Morsel

import httpx
import pytest
import time_machine
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserSession

SESSIONS = "/api/v1/sessions"
ME = "/api/v1/users/me"
REFRESH = "/api/v1/auth/refresh"


@pytest.fixture
def other_device(client: TestClient) -> Iterator[TestClient]:
    with TestClient(client.app) as second_client:
        yield second_client


def log_in_as(
    device: TestClient, login: Callable[..., httpx.Response], user: User, agent: str, at: datetime
) -> None:
    device.headers["User-Agent"] = agent
    with time_machine.travel(at, tick=False):
        login(device, user)


def test_list_sessions_marks_current(
    client: TestClient,
    other_device: TestClient,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
) -> None:
    user = user_factory()
    now = datetime.now(UTC)
    log_in_as(client, login, user_factory(), "Stranger", now - timedelta(minutes=3))
    log_in_as(other_device, login, user, "Phone", now - timedelta(minutes=2))
    log_in_as(client, login, user, "Laptop", now - timedelta(minutes=1))
    log_in_as(client, login, user, "Laptop", now)  # the laptop's cookies are now this session's

    response = client.get(SESSIONS)

    assert response.status_code == 200
    sessions = response.json()
    # Only this user's sessions, newest last_used_at first; the earlier laptop login is still
    # active too.
    assert [(item["user_agent"], item["current"]) for item in sessions] == [
        ("Laptop", True),
        ("Laptop", False),
        ("Phone", False),
    ]
    assert set(sessions[0]) == {
        "id",
        "user_agent",
        "ip_address",
        "created_at",
        "last_used_at",
        "current",
    }
    assert sessions[0]["ip_address"] == "testclient"


def test_revoke_other_sessions_invalidates_other_device_immediately(
    client: TestClient,
    other_device: TestClient,
    db: Session,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
) -> None:
    user = user_factory()
    login(other_device, user)
    login(client, user)
    phone_refresh = other_device.cookies["refresh_token"]

    response = client.delete(SESSIONS)

    assert response.status_code == 204
    # The phone's access token hasn't expired, but its session has: locked out on the next call.
    me = other_device.get(ME)
    assert me.status_code == 401
    assert me.json()["code"] == "SESSION_REVOKED"
    refresh = other_device.post(REFRESH, headers={"Cookie": f"refresh_token={phone_refresh}"})
    assert refresh.json()["code"] == "REFRESH_TOKEN_INVALID"
    # This device keeps working and is the only session left.
    assert client.get(ME).status_code == 200
    assert [item["current"] for item in client.get(SESSIONS).json()] == [True]
    db.expire_all()
    reasons = db.scalars(select(UserSession.revoked_reason).where(UserSession.user_id == user.id))
    assert set(reasons) == {None, "logout_others"}  # this device kept, the phone revoked


def test_revoke_one_session(
    client: TestClient,
    other_device: TestClient,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
    set_cookies: Callable[[httpx.Response], dict[str, Morsel[str]]],
) -> None:
    login(client, user_factory())
    stranger_session = client.get(SESSIONS).json()[0]["id"]
    user = user_factory()
    login(other_device, user)
    login(client, user)
    sessions = client.get(SESSIONS).json()
    current_id = next(item["id"] for item in sessions if item["current"])
    phone_id = next(item["id"] for item in sessions if not item["current"])

    # Another user's session, or one that doesn't exist, is "not found" (no information leak).
    for session_id in (stranger_session, "00000000-0000-0000-0000-000000000000"):
        missing = client.delete(f"{SESSIONS}/{session_id}")
        assert missing.status_code == 404
        assert missing.json()["code"] == "NOT_FOUND"
    assert client.delete(f"{SESSIONS}/not-a-uuid").status_code == 422

    phone = client.delete(f"{SESSIONS}/{phone_id}")
    assert phone.status_code == 204
    assert "set-cookie" not in phone.headers
    assert other_device.get(ME).json()["code"] == "SESSION_REVOKED"
    assert client.delete(f"{SESSIONS}/{phone_id}").status_code == 404  # already ended

    # Revoking the caller's own session is a logout: the cookies are cleared too.
    own = client.delete(f"{SESSIONS}/{current_id}")
    assert own.status_code == 204
    assert {cookie["max-age"] for cookie in set_cookies(own).values()} == {"0"}
    assert client.get(ME).status_code == 401
