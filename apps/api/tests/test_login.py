"""Login: cookie attributes, and no difference between a wrong password and an unknown email."""

from collections.abc import Callable
from http.cookies import Morsel

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core import security
from app.core.config import settings
from app.models import User

LOGIN = "/api/v1/auth/login"
SEVEN_DAYS = 7 * 24 * 60 * 60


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
