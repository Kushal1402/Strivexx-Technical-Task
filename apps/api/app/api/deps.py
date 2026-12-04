"""Shared route dependencies."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.cookies import ACCESS_COOKIE
from app.db.session import get_db
from app.services import auth_service
from app.services.auth_service import CurrentAuth

# Routes declare `db: DbSession` and hand it to a service; they never query it themselves.
DbSession = Annotated[Session, Depends(get_db)]


def get_current_auth(request: Request, db: DbSession) -> CurrentAuth:
    """401 NOT_AUTHENTICATED / TOKEN_EXPIRED / TOKEN_INVALID / SESSION_REVOKED, or the caller."""
    return auth_service.authenticate(db, request.cookies.get(ACCESS_COOKIE))


CurrentAuthDep = Annotated[CurrentAuth, Depends(get_current_auth)]
