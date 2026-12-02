"""Importing this package registers every table on Base.metadata (Alembic and tests need it)."""

from app.models.email_token import EmailToken, EmailTokenPurpose
from app.models.login_attempt import LoginAttempt
from app.models.refresh_token import RefreshToken
from app.models.session import UserSession
from app.models.user import User, UserRole

__all__ = [
    "EmailToken",
    "EmailTokenPurpose",
    "LoginAttempt",
    "RefreshToken",
    "User",
    "UserRole",
    "UserSession",
]
