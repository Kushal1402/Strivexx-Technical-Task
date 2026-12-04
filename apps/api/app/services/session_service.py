"""Sessions (one per login per device): listing them, and every way of revoking them.

Revoking a session also revokes all of its refresh tokens, and get_current_auth checks the
session on every request, so a revoked device is locked out at once, even with an unexpired
access token. Logout, reuse detection and password reset revoke through here too.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.models import UserSession
from app.repositories import refresh_tokens, sessions


@dataclass(frozen=True)
class SessionInfo:
    session: UserSession
    current: bool


def list_sessions(
    db: Session, *, user_id: uuid.UUID, current_session_id: uuid.UUID
) -> list[SessionInfo]:
    return [
        SessionInfo(session=session, current=session.id == current_session_id)
        for session in sessions.list_active(db, user_id, datetime.now(UTC))
    ]


def revoke_one(
    db: Session, *, user_id: uuid.UUID, current_session_id: uuid.UUID, session_id: uuid.UUID
) -> bool:
    """Revoke one of the user's active sessions. Return True if it was the caller's own, so the
    route also clears the cookies. 404 if it doesn't exist, isn't theirs, or has already ended."""
    now = datetime.now(UTC)
    found = sessions.get_with_user(db, session_id, user_id)
    if found is None or not is_active(found[0], now):
        raise NotFoundError("NOT_FOUND", "Session not found.")
    revoke_session(db, found[0], "revoked_by_user", now)
    db.commit()
    return session_id == current_session_id


def revoke_others(db: Session, *, user_id: uuid.UUID, current_session_id: uuid.UUID) -> None:
    """Log out other devices: every session except the one making the request."""
    revoke_user_sessions(
        db, user_id, "logout_others", datetime.now(UTC), keep_session_id=current_session_id
    )
    db.commit()


def revoke_session(db: Session, session: UserSession, reason: str, now: datetime) -> None:
    """Revoke the session (keeping the first reason if it already was) and all its tokens.
    The caller commits."""
    if session.revoked_at is None:
        session.revoked_at = now
        session.revoked_reason = reason
    refresh_tokens.revoke_all_for_session(db, session.id, now)


def revoke_user_sessions(
    db: Session,
    user_id: uuid.UUID,
    reason: str,
    now: datetime,
    *,
    keep_session_id: uuid.UUID | None = None,
) -> None:
    """Revoke all of the user's active sessions, except `keep_session_id`. The caller commits."""
    for session in sessions.list_active(db, user_id, now):
        if session.id != keep_session_id:
            revoke_session(db, session, reason, now)


def is_active(session: UserSession, now: datetime) -> bool:
    return session.revoked_at is None and session.expires_at > now
