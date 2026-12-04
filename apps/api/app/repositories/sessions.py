import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserSession


def create(
    db: Session,
    *,
    user_id: uuid.UUID,
    user_agent: str | None,
    ip_address: str | None,
    last_used_at: datetime,
    expires_at: datetime,
) -> UserSession:
    session = UserSession(
        user_id=user_id,
        user_agent=user_agent,
        ip_address=ip_address,
        last_used_at=last_used_at,
        expires_at=expires_at,
    )
    db.add(session)
    db.flush()
    return session


def get_with_user(
    db: Session, session_id: uuid.UUID, user_id: uuid.UUID
) -> tuple[UserSession, User] | None:
    """The session and its user, only if the session belongs to `user_id`."""
    row = db.execute(
        select(UserSession, User)
        .join(User, UserSession.user_id == User.id)
        .where(UserSession.id == session_id, UserSession.user_id == user_id)
    ).one_or_none()
    return None if row is None else (row[0], row[1])


def list_active(db: Session, user_id: uuid.UUID, now: datetime) -> list[UserSession]:
    """The user's sessions that are neither revoked nor past their cap, most recently used first."""
    return list(
        db.scalars(
            select(UserSession)
            .where(
                UserSession.user_id == user_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
            .order_by(UserSession.last_used_at.desc())
        )
    )
