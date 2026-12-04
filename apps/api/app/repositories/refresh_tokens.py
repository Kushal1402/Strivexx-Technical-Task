import uuid
from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import RefreshToken, UserSession


def create(
    db: Session,
    *,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    token_hash: str,
    expires_at: datetime,
) -> RefreshToken:
    token = RefreshToken(
        user_id=user_id, session_id=session_id, token_hash=token_hash, expires_at=expires_at
    )
    db.add(token)
    db.flush()
    return token


def get_with_session_for_update(
    db: Session, token_hash: str
) -> tuple[RefreshToken, UserSession] | None:
    """The token and its session, locked (SELECT ... FOR UPDATE) until the transaction ends.

    Two refreshes with the same token are serialised: the second waits for the first to commit,
    then sees `rotated_at` already set.
    """
    row = db.execute(
        select(RefreshToken, UserSession)
        .join(UserSession, RefreshToken.session_id == UserSession.id)
        .where(RefreshToken.token_hash == token_hash)
        .with_for_update()
    ).one_or_none()
    return None if row is None else (row[0], row[1])


def revoke_all_for_session(db: Session, session_id: uuid.UUID, now: datetime) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.session_id == session_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
