import re
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, EmailStr, Field

from app.schemas.user import UserOut

NAME_MAX_LENGTH = 100
# Email link tokens are 43 characters (secrets.token_urlsafe(32)); anything far longer is junk.
EMAIL_TOKEN_MAX_LENGTH = 128
EXAMPLE_TOKEN = "Zk3vT0q2xY8bN1mR5wL7cD9hJ4sA6gE0uI2oP8kF3tQ"  # noqa: S105  (a made-up example)
# D-09, the same rule as the frontend's zod passwordSchema. 72 is a cap against very long inputs.
PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 72


def normalize_email(value: object) -> object:
    """Trim and lower-case before validation, so "  Jane@Example.com" is "jane@example.com"."""
    return value.strip().lower() if isinstance(value, str) else value


def clean_name(value: str) -> str:
    name = value.strip()
    if not name:
        raise ValueError("Name is required")
    if len(name) > NAME_MAX_LENGTH:
        raise ValueError(f"Name must be at most {NAME_MAX_LENGTH} characters")
    return name


def check_password_rule(value: str) -> str:
    """Never trims: spaces are part of the password."""
    if len(value) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Password must be at least {PASSWORD_MIN_LENGTH} characters")
    if len(value) > PASSWORD_MAX_LENGTH:
        raise ValueError(f"Password must be at most {PASSWORD_MAX_LENGTH} characters")
    if not re.search(r"[A-Za-z]", value):
        raise ValueError("Password must contain a letter")
    if not re.search(r"[0-9]", value):
        raise ValueError("Password must contain a number")
    return value


Email = Annotated[EmailStr, BeforeValidator(normalize_email)]
Name = Annotated[str, AfterValidator(clean_name)]
NewPassword = Annotated[str, AfterValidator(check_password_rule)]


class RegisterIn(BaseModel):
    # Unknown fields (e.g. "role": "admin") are rejected with 422 instead of silently ignored.
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {"name": "Jane Doe", "email": "jane@example.com", "password": "s3cretpass"}
            ]
        },
    )

    name: Name
    email: Email
    password: NewPassword


class LoginIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"email": "jane@example.com", "password": "s3cretpass"}]},
    )

    email: Email
    # Not checked against D-09 here: a wrong password must get the same 401 as any other.
    password: str = Field(min_length=1, max_length=PASSWORD_MAX_LENGTH)


class LoginOut(BaseModel):
    """The tokens are in the Set-Cookie headers, never in this body."""

    user: UserOut
    access_expires_at: datetime


class RefreshOut(BaseModel):
    access_expires_at: datetime


LinkToken = Annotated[str, Field(min_length=1, max_length=EMAIL_TOKEN_MAX_LENGTH)]


class VerifyEmailIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"examples": [{"token": EXAMPLE_TOKEN}]}
    )

    token: LinkToken


class VerifyEmailOut(BaseModel):
    user: UserOut
    # True when the email was already verified before this request (the link was clicked again).
    already_verified: bool


class ForgotPasswordIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid", json_schema_extra={"examples": [{"email": "jane@example.com"}]}
    )

    email: Email


class ResetPasswordIn(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={"examples": [{"token": EXAMPLE_TOKEN, "new_password": "n3wpassword"}]},
    )

    token: LinkToken
    new_password: NewPassword
