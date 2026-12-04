"""Single-use email link tokens (verification and password reset). Only their hash is stored.

`created_at` is passed in from Python's clock (see repositories/login_attempts.py): the resend
cooldown compares it with the current time.
"""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import EmailToken, EmailTokenPurpose


def create(
    db: Session,
    *,
    user_id: uuid.UUID,
    purpose: EmailTokenPurpose,
    token_hash: str,
    expires_at: datetime,
    created_at: datetime,
) -> EmailToken:
    token = EmailToken(
        user_id=user_id,
        purpose=purpose,
        token_hash=token_hash,
        expires_at=expires_at,
        created_at=created_at,
    )
    db.add(token)
    db.flush()
    return token


def get_by_hash_for_update(
    db: Session, token_hash: str, purpose: EmailTokenPurpose
) -> EmailToken | None:
    """The token, locked until the transaction ends, so two requests can't both use it."""
    return db.scalar(
        select(EmailToken)
        .where(EmailToken.token_hash == token_hash, EmailToken.purpose == purpose)
        .with_for_update()
    )


def latest_created_at(
    db: Session, user_id: uuid.UUID, purpose: EmailTokenPurpose
) -> datetime | None:
    return db.scalar(
        select(func.max(EmailToken.created_at)).where(
            EmailToken.user_id == user_id, EmailToken.purpose == purpose
        )
    )


def delete_unused(db: Session, user_id: uuid.UUID, purpose: EmailTokenPurpose) -> None:
    """Delete the user's not-yet-used tokens for this purpose, so only the newest link works."""
    db.execute(
        delete(EmailToken).where(
            EmailToken.user_id == user_id,
            EmailToken.purpose == purpose,
            EmailToken.used_at.is_(None),
        )
    )
