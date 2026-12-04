"""Registration: normalisation, uniqueness, validation, and nothing sensitive in the response."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_token
from app.models import EmailToken, EmailTokenPurpose, User
from app.services import auth_service
from tests.conftest import Outbox

REGISTER = "/api/v1/auth/register"
VALID = {"name": "Jane Doe", "email": "jane@example.com", "password": "s3cretpass"}


def test_register_returns_201_and_never_exposes_password_hash(
    client: TestClient, db: Session
) -> None:
    response = client.post(
        REGISTER, json={**VALID, "name": "  Jane Doe  ", "email": "  Jane@Example.COM "}
    )

    assert response.status_code == 201
    body = response.json()
    assert set(body) == {"id", "name", "email", "role", "email_verified", "created_at"}
    assert body["name"] == "Jane Doe"
    assert body["email"] == "jane@example.com"
    assert body["role"] == "user"
    assert body["email_verified"] is False
    # Neither the password nor its hash appears anywhere in the response.
    assert VALID["password"] not in response.text
    assert "$argon2" not in response.text
    # No auto-login: registering sets no cookies.
    assert "set-cookie" not in response.headers

    user = db.scalar(select(User).where(User.email == "jane@example.com"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")


def test_register_sends_verification_email(
    client: TestClient, db: Session, email_outbox: Outbox
) -> None:
    response = client.post(REGISTER, json=VALID)

    assert response.status_code == 201
    assert len(email_outbox.sent) == 1
    email = email_outbox.sent[0]
    assert email.to == VALID["email"]
    assert email.subject == "Verify your email address"
    assert email_outbox.link().startswith(f"{settings.FRONTEND_URL}/verify-email?token=")
    assert email_outbox.link() in email.html

    # Only the token's hash is stored, and the token itself is never in the API response.
    token = email_outbox.token()
    assert token not in response.text
    stored = db.scalar(select(EmailToken).where(EmailToken.token_hash == hash_token(token)))
    assert stored is not None
    assert stored.purpose == EmailTokenPurpose.email_verification
    assert stored.user_id == db.scalar(select(User.id).where(User.email == VALID["email"]))


def test_register_duplicate_email_is_case_insensitive_409(client: TestClient) -> None:
    assert client.post(REGISTER, json=VALID).status_code == 201

    response = client.post(REGISTER, json={**VALID, "email": "  JANE@example.com"})

    assert response.status_code == 409
    body = response.json()
    assert body["code"] == "EMAIL_ALREADY_REGISTERED"
    assert body["errors"] == [{"field": "email", "message": "Already registered"}]


def test_register_concurrent_duplicate_409(
    client: TestClient, user_factory: Callable[..., User], monkeypatch: pytest.MonkeyPatch
) -> None:
    # Simulate two requests racing: the duplicate check passes ("no user yet"), but the other
    # request's row is already there when this one inserts. The unique constraint decides.
    user_factory(email=VALID["email"])
    monkeypatch.setattr(auth_service.users, "get_by_email", lambda db, email: None)

    response = client.post(REGISTER, json=VALID)

    assert response.status_code == 409
    assert response.json()["code"] == "EMAIL_ALREADY_REGISTERED"


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("short1", "Password must be at least 8 characters"),
        ("a1" * 37, "Password must be at most 72 characters"),
        ("12345678", "Password must contain a letter"),
        ("onlyletters", "Password must contain a number"),
    ],
)
def test_register_rejects_weak_password_422(
    client: TestClient, db: Session, password: str, message: str
) -> None:
    response = client.post(REGISTER, json={**VALID, "password": password})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert body["errors"] == [{"field": "password", "message": message}]
    # The rejected password is never echoed back.
    assert password not in response.text
    assert db.scalar(select(func.count()).select_from(User)) == 0


@pytest.mark.parametrize(
    ("name", "message"),
    [("   ", "Name is required"), ("x" * 101, "Name must be at most 100 characters")],
)
def test_register_rejects_invalid_name_422(client: TestClient, name: str, message: str) -> None:
    response = client.post(REGISTER, json={**VALID, "name": name})

    assert response.status_code == 422
    assert response.json()["errors"] == [{"field": "name", "message": message}]


def test_register_rejects_unknown_fields_422(client: TestClient, db: Session) -> None:
    # Mass assignment: a client must not be able to choose its own role.
    response = client.post(REGISTER, json={**VALID, "role": "admin"})

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert [error["field"] for error in body["errors"]] == ["role"]
    assert db.scalar(select(func.count()).select_from(User)) == 0
