"""Shared route dependencies."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.cookies import ACCESS_COOKIE
from app.core.errors import ForbiddenError
from app.db.session import get_db
from app.models import UserRole
from app.services import auth_service
from app.services.auth_service import CurrentAuth
from app.services.email.sender import EmailSender, get_email_sender

# Routes declare `db: DbSession` and hand it to a service; they never query it themselves.
DbSession = Annotated[Session, Depends(get_db)]


def get_current_auth(request: Request, db: DbSession) -> CurrentAuth:
    """401 NOT_AUTHENTICATED / TOKEN_EXPIRED / TOKEN_INVALID / SESSION_REVOKED, or the caller."""
    return auth_service.authenticate(db, request.cookies.get(ACCESS_COOKIE))


CurrentAuthDep = Annotated[CurrentAuth, Depends(get_current_auth)]


def require_verified(auth: CurrentAuthDep) -> CurrentAuth:
    """403 EMAIL_NOT_VERIFIED for users who haven't confirmed their email (D-11)."""
    if auth.user.email_verified_at is None:
        raise ForbiddenError(
            "EMAIL_NOT_VERIFIED", "Please verify your email address to use this page."
        )
    return auth


VerifiedAuthDep = Annotated[CurrentAuth, Depends(require_verified)]


def require_role(*roles: UserRole) -> Callable[[CurrentAuth], CurrentAuth]:
    """A dependency that allows only these roles: 403 FORBIDDEN otherwise. The role comes from
    the user row get_current_auth loads on every request, so a role change applies at once."""

    def check_role(auth: CurrentAuthDep) -> CurrentAuth:
        if auth.user.role not in roles:
            raise ForbiddenError("FORBIDDEN", "You don't have permission to do this.")
        return auth

    return check_role


def email_sender() -> EmailSender:
    """The configured sender. Tests override this dependency with an in-memory outbox."""
    return get_email_sender(settings)


EmailSenderDep = Annotated[EmailSender, Depends(email_sender)]
