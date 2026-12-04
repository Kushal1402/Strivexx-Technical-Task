"""Email verification and password reset: limited access while unverified, single-use expiring
link tokens, the resend cooldown, no account enumeration, and logout everywhere on reset.

Expired or replayed access tokens are sent in an explicit Cookie header (see test_tokens.py).
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx
import time_machine
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_token
from app.models import EmailToken, User, UserSession
from tests.conftest import DEFAULT_PASSWORD, Outbox

REGISTER = "/api/v1/auth/register"
LOGIN = "/api/v1/auth/login"
REFRESH = "/api/v1/auth/refresh"
VERIFY = "/api/v1/auth/verify-email"
RESEND = "/api/v1/auth/verify-email/resend"
FORGOT = "/api/v1/auth/password/forgot"
RESET = "/api/v1/auth/password/reset"
DASHBOARD = "/api/v1/dashboard"
ME = "/api/v1/users/me"
NEW_PASSWORD = "brand-new-pass-2"  # noqa: S105  (a test-only password)


def test_unverified_user_gets_403_on_dashboard(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    login(client, user_factory(verified=False))

    response = client.get(DASHBOARD)

    # E42: limited access, not no access (D-11).
    assert response.status_code == 403
    assert response.json()["code"] == "EMAIL_NOT_VERIFIED"
    assert client.get(ME).status_code == 200
    assert client.get("/api/v1/sessions").status_code == 200


def test_verify_email_marks_verified_and_is_idempotent(
    client: TestClient, db: Session, email_outbox: Outbox
) -> None:
    client.post(
        REGISTER, json={"name": "Jane", "email": "jane@example.com", "password": "s3cretpass"}
    )
    token = email_outbox.token()

    first = client.post(VERIFY, json={"token": token})

    assert first.status_code == 200
    assert first.json()["already_verified"] is False
    assert first.json()["user"]["email_verified"] is True
    user = db.scalar(select(User).where(User.email == "jane@example.com"))
    assert user is not None
    verified_at = user.email_verified_at
    assert verified_at is not None

    # E36: the link clicked again (or opened on another device) still succeeds.
    second = client.post(VERIFY, json={"token": token})

    assert second.status_code == 200
    assert second.json()["already_verified"] is True
    db.refresh(user)
    assert user.email_verified_at == verified_at  # unchanged

    # The now-verified user gets the dashboard.
    client.post(LOGIN, json={"email": "jane@example.com", "password": "s3cretpass"})
    assert client.get(DASHBOARD).status_code == 200

    unknown = client.post(VERIFY, json={"token": "not-a-real-token"})
    assert unknown.status_code == 400
    assert unknown.json()["code"] == "TOKEN_INVALID_OR_EXPIRED"


def test_resend_verification_cooldown_429(
    client: TestClient,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
    email_outbox: Outbox,
) -> None:
    login(client, user_factory(verified=False))
    start = datetime.now(UTC)

    with time_machine.travel(start, tick=False):
        first = client.post(RESEND)
    with time_machine.travel(start + timedelta(seconds=20), tick=False):
        spam = client.post(RESEND)

    assert first.status_code == 202
    # E37: a second request inside the 60-second cooldown is refused, with the wait time.
    assert spam.status_code == 429
    assert spam.json()["code"] == "RESEND_COOLDOWN"
    assert spam.headers["Retry-After"] == str(settings.EMAIL_RESEND_COOLDOWN_SECONDS - 20)
    assert len(email_outbox.sent) == 1
    old_token = email_outbox.token()

    with time_machine.travel(start + timedelta(seconds=61), tick=False):
        again = client.post(RESEND)

    assert again.status_code == 202
    assert len(email_outbox.sent) == 2
    # E34: the new link replaced the old one; only the newest works.
    assert client.post(VERIFY, json={"token": old_token}).status_code == 400
    assert client.post(VERIFY, json={"token": email_outbox.token()}).status_code == 200

    # Once verified there is nothing to resend.
    already = client.post(RESEND)
    assert already.status_code == 409
    assert already.json()["code"] == "EMAIL_ALREADY_VERIFIED"


def test_forgot_password_same_response_for_unknown_email(
    client: TestClient, user_factory: Callable[..., User], email_outbox: Outbox
) -> None:
    user = user_factory()

    known = client.post(FORGOT, json={"email": user.email})
    unknown = client.post(FORGOT, json={"email": "nobody@example.com"})
    # Asking again inside the cooldown is silently ignored: no 429 that would reveal the account.
    repeat = client.post(FORGOT, json={"email": user.email})

    # E33: identical responses, so the endpoint can't be used to find out who has an account.
    for response in (known, unknown, repeat):
        assert response.status_code == 202
        assert response.json() == {
            "detail": "If an account exists for that email, a reset link has been sent."
        }
    assert [email.to for email in email_outbox.sent] == [user.email]
    assert email_outbox.link().startswith(f"{settings.FRONTEND_URL}/reset-password?token=")


def test_reset_password_changes_password_and_revokes_all_sessions(
    client: TestClient,
    db: Session,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
    email_outbox: Outbox,
) -> None:
    user = user_factory(verified=False)
    # Logged in on two devices before the reset (E22).
    login(client, user)
    device_a = (client.cookies["access_token"], client.cookies["refresh_token"])
    login(client, user)
    device_b = (client.cookies["access_token"], client.cookies["refresh_token"])
    client.post(FORGOT, json={"email": user.email})

    response = client.post(
        RESET, json={"token": email_outbox.token(), "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 204
    for access_token, refresh_token in (device_a, device_b):
        me = client.get(ME, headers={"Cookie": f"access_token={access_token}"})
        assert me.json()["code"] == "SESSION_REVOKED"
        refresh = client.post(REFRESH, headers={"Cookie": f"refresh_token={refresh_token}"})
        assert refresh.json()["code"] == "REFRESH_TOKEN_INVALID"
    db.expire_all()
    reasons = db.scalars(select(UserSession.revoked_reason).where(UserSession.user_id == user.id))
    assert list(reasons) == ["password_reset", "password_reset"]
    # E38: the reset link proved the user owns the address.
    assert db.get_one(User, user.id).email_verified_at is not None

    old = client.post(LOGIN, json={"email": user.email, "password": DEFAULT_PASSWORD})
    assert old.status_code == 401
    new = client.post(LOGIN, json={"email": user.email, "password": NEW_PASSWORD})
    assert new.status_code == 200


def test_reset_token_single_use_and_expiry_400(
    client: TestClient, db: Session, user_factory: Callable[..., User], email_outbox: Outbox
) -> None:
    user = user_factory()
    start = datetime.now(UTC)
    with time_machine.travel(start, tick=False):
        client.post(FORGOT, json={"email": user.email})
    first_token = email_outbox.token()
    with time_machine.travel(start + timedelta(minutes=2), tick=False):
        client.post(FORGOT, json={"email": user.email})  # after the cooldown: a new link
    token = email_outbox.token()

    def reset(token: str, at: datetime) -> httpx.Response:
        with time_machine.travel(at, tick=False):
            return client.post(RESET, json={"token": token, "new_password": NEW_PASSWORD})

    # E34: requesting a new link deleted the older unused one.
    superseded = reset(first_token, start + timedelta(minutes=3))
    assert superseded.status_code == 400
    assert superseded.json()["code"] == "TOKEN_INVALID_OR_EXPIRED"

    # E35: an expired link (30 minutes) fails...
    expired_at = start + timedelta(minutes=2 + settings.PASSWORD_RESET_TTL_MINUTES, seconds=1)
    assert reset(token, expired_at).status_code == 400
    # ...a fresh one works once...
    assert reset(token, start + timedelta(minutes=3)).status_code == 204
    # ...and a used one fails.
    used = reset(token, start + timedelta(minutes=4))
    assert used.status_code == 400
    assert used.json()["code"] == "TOKEN_INVALID_OR_EXPIRED"
    # The used token is kept (marked used), not deleted with the user's other unused tokens.
    stored = db.scalar(select(EmailToken).where(EmailToken.token_hash == hash_token(token)))
    assert stored is not None
    assert stored.used_at is not None

    # The same rules hold for verification links: one past its 24 hours is rejected.
    unverified = user_factory(verified=False)
    client.post(LOGIN, json={"email": unverified.email, "password": DEFAULT_PASSWORD})
    with time_machine.travel(start + timedelta(minutes=5), tick=False):
        client.post(RESEND)
    late = start + timedelta(minutes=5, hours=settings.EMAIL_VERIFICATION_TTL_HOURS, seconds=1)
    with time_machine.travel(late, tick=False):
        expired_verify = client.post(VERIFY, json={"token": email_outbox.token()})
    assert expired_verify.status_code == 400
    assert expired_verify.json()["code"] == "TOKEN_INVALID_OR_EXPIRED"
