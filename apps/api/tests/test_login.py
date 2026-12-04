"""Login: cookie attributes, no difference between a wrong password and an unknown email, and
rate limiting of failed attempts per email and per IP.

Rate-limit tests freeze the clock with time_machine and move it per attempt, so every attempt has
its own time and Retry-After is exact.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from http.cookies import Morsel

import httpx
import pytest
import time_machine
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.models import LoginAttempt, User
from tests.conftest import DEFAULT_PASSWORD

LOGIN = "/api/v1/auth/login"
SEVEN_DAYS = 7 * 24 * 60 * 60
WRONG_PASSWORD = "wrong-pass-1"  # noqa: S105  (a test-only password)
WINDOW = timedelta(minutes=settings.LOGIN_WINDOW_MINUTES)
MAX_PER_EMAIL = settings.LOGIN_MAX_FAILURES_PER_EMAIL


def attempt(client: TestClient, email: str, password: str, at: datetime) -> httpx.Response:
    with time_machine.travel(at, tick=False):
        return client.post(LOGIN, json={"email": email, "password": password})


def test_login_sets_httponly_cookies_with_expected_attributes(
    client: TestClient,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
    set_cookies: Callable[[httpx.Response], dict[str, Morsel[str]]],
) -> None:
    user = user_factory()

    response = login(client, user)

    body = response.json()
    assert set(body) == {"user", "access_expires_at"}
    assert body["user"]["email"] == user.email
    assert response.headers["Cache-Control"] == "no-store"

    cookies = set_cookies(response)
    assert set(cookies) == {"access_token", "refresh_token", "session_hint"}
    for name, cookie in cookies.items():
        assert cookie["httponly"] is True, name
        assert cookie["domain"] == "", f"{name} must be host-only"
        assert bool(cookie["secure"]) is settings.COOKIE_SECURE, name

    access, refresh, hint = (
        cookies["access_token"],
        cookies["refresh_token"],
        cookies["session_hint"],
    )
    assert (access["path"], access["samesite"]) == ("/", "lax")
    assert access["max-age"] == str(settings.ACCESS_TOKEN_TTL_MINUTES * 60)
    assert (refresh["path"], refresh["samesite"]) == ("/api/v1/auth", "strict")
    assert SEVEN_DAYS - 5 <= int(refresh["max-age"]) <= SEVEN_DAYS
    assert (hint.value, hint["path"], hint["samesite"]) == ("1", "/", "lax")
    assert hint["max-age"] == refresh["max-age"]

    # The tokens travel only in cookies, never in the JSON body.
    assert access.value not in response.text
    assert refresh.value not in response.text


def test_login_wrong_password_and_unknown_email_return_identical_401(
    client: TestClient, user_factory: Callable[..., User], monkeypatch: pytest.MonkeyPatch
) -> None:
    user = user_factory()
    # Record which hash each login verifies against, to prove the unknown email does the same
    # Argon2 work (against the dummy hash) as a wrong password does.
    verified_hashes: list[str] = []
    real_verify = security.verify_password

    def spy_verify(password_hash: str, password: str) -> bool:
        verified_hashes.append(password_hash)
        return real_verify(password_hash, password)

    monkeypatch.setattr(security, "verify_password", spy_verify)

    wrong_password = client.post(LOGIN, json={"email": user.email, "password": "wrong-pass-1"})
    unknown_email = client.post(
        LOGIN, json={"email": "nobody@example.com", "password": "wrong-pass-1"}
    )

    for response in (wrong_password, unknown_email):
        assert response.status_code == 401
        assert response.json()["code"] == "INVALID_CREDENTIALS"
        assert response.json()["detail"] == "Invalid email or password."
        assert "set-cookie" not in response.headers

    def without_request_id(response: httpx.Response) -> dict[str, object]:
        return {key: value for key, value in response.json().items() if key != "request_id"}

    assert without_request_id(wrong_password) == without_request_id(unknown_email)
    assert verified_hashes == [user.password_hash, security.DUMMY_HASH]


@pytest.mark.parametrize("known_email", [True, False], ids=["known email", "unknown email"])
def test_login_rate_limit_returns_429_with_retry_after(
    client: TestClient, db: Session, user_factory: Callable[..., User], known_email: bool
) -> None:
    # Unknown emails are limited exactly like real accounts, so a 429 reveals nothing (E08).
    email = user_factory().email if known_email else "nobody@example.com"
    start = datetime.now(UTC)
    for minute in range(MAX_PER_EMAIL):  # one failure per minute: 0, 1, 2, 3, 4
        failed = attempt(client, email, WRONG_PASSWORD, start + timedelta(minutes=minute))
        assert failed.status_code == 401, f"attempt {minute + 1}"

    limited = attempt(client, email, WRONG_PASSWORD, start + timedelta(minutes=5))

    assert limited.status_code == 429
    assert limited.json()["code"] == "TOO_MANY_ATTEMPTS"
    # The oldest failure (minute 0) leaves the 15-minute window 10 minutes from now.
    assert limited.headers["Retry-After"] == str(10 * 60)
    # Nothing is recorded while limited, so retrying doesn't extend the lockout.
    assert db.scalar(select(func.count()).select_from(LoginAttempt)) == MAX_PER_EMAIL

    # Once the oldest failure is out of the window, the next attempt is checked again.
    unlocked = attempt(client, email, WRONG_PASSWORD, start + WINDOW + timedelta(seconds=1))
    assert unlocked.status_code == 401


def test_login_locked_out_even_with_correct_password(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    user = user_factory()
    start = datetime.now(UTC)
    for second in range(MAX_PER_EMAIL):
        attempt(client, user.email, WRONG_PASSWORD, start + timedelta(seconds=second))

    response = attempt(client, user.email, DEFAULT_PASSWORD, start + timedelta(minutes=1))

    # E09: the attacker can't use the lockout to confirm a guessed password.
    assert response.status_code == 429
    assert response.json()["code"] == "TOO_MANY_ATTEMPTS"
    assert "set-cookie" not in response.headers


def test_login_success_resets_the_email_failure_count(
    client: TestClient, user_factory: Callable[..., User]
) -> None:
    # Only failures after the most recent success count: a user who mistypes now and then is
    # never locked out by failures from before their last good login.
    user = user_factory()
    start = datetime.now(UTC)
    for second in range(MAX_PER_EMAIL - 1):
        attempt(client, user.email, WRONG_PASSWORD, start + timedelta(seconds=second))
    success = attempt(client, user.email, DEFAULT_PASSWORD, start + timedelta(seconds=10))
    assert success.status_code == 200
    for second in range(MAX_PER_EMAIL - 1):
        failed = attempt(client, user.email, WRONG_PASSWORD, start + timedelta(seconds=20 + second))
        assert failed.status_code == 401

    still_allowed = attempt(client, user.email, DEFAULT_PASSWORD, start + timedelta(seconds=30))

    assert still_allowed.status_code == 200


def test_login_rate_limit_per_ip_429(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    # E10: one IP trying many different emails. The limit is lowered so the test stays fast.
    monkeypatch.setattr(settings, "LOGIN_MAX_FAILURES_PER_IP", 3)
    start = datetime.now(UTC)
    for index in range(3):
        failed = attempt(
            client, f"victim{index}@example.com", WRONG_PASSWORD, start + timedelta(seconds=index)
        )
        assert failed.status_code == 401

    # A fresh email, with no failures of its own, is still refused: the IP is limited.
    limited = attempt(client, "fresh@example.com", WRONG_PASSWORD, start + timedelta(seconds=3))

    assert limited.status_code == 429
    assert limited.json()["code"] == "TOO_MANY_ATTEMPTS"
    assert limited.headers["Retry-After"] == str(int(WINDOW.total_seconds()) - 3)
