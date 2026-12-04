"""Login attempts, kept for rate limiting and the dashboard's "previous login".

`created_at` is passed in from Python's clock rather than left to the database's now(): Postgres
freezes now() for a whole transaction, so rows written in one transaction would all share the
same time and "the failures after the most recent success" could not be told apart.
"""

from datetime import datetime

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.models import LoginAttempt


def create(
    db: Session, *, email: str, ip_address: str | None, succeeded: bool, created_at: datetime
) -> LoginAttempt:
    attempt = LoginAttempt(
        email=email, ip_address=ip_address, succeeded=succeeded, created_at=created_at
    )
    db.add(attempt)
    db.flush()
    return attempt


def latest_success_at(db: Session, email: str) -> datetime | None:
    return db.scalar(
        select(func.max(LoginAttempt.created_at)).where(
            LoginAttempt.email == email, LoginAttempt.succeeded.is_(True)
        )
    )


def failures_by_email(db: Session, email: str, since: datetime) -> tuple[int, datetime | None]:
    """How many failed attempts for this email after `since`, and when the oldest one was."""
    return _failures(db, LoginAttempt.email == email, since)


def failures_by_ip(db: Session, ip_address: str, since: datetime) -> tuple[int, datetime | None]:
    """How many failed attempts from this IP after `since`, and when the oldest one was."""
    return _failures(db, LoginAttempt.ip_address == ip_address, since)


def recent_success_times(db: Session, email: str, limit: int) -> list[datetime]:
    """The times of the most recent successful logins for this email, newest first."""
    return list(
        db.scalars(
            select(LoginAttempt.created_at)
            .where(LoginAttempt.email == email, LoginAttempt.succeeded.is_(True))
            .order_by(LoginAttempt.created_at.desc())
            .limit(limit)
        )
    )


def _failures(
    db: Session, matches: ColumnElement[bool], since: datetime
) -> tuple[int, datetime | None]:
    count, oldest = db.execute(
        select(func.count(), func.min(LoginAttempt.created_at)).where(
            matches, LoginAttempt.succeeded.is_(False), LoginAttempt.created_at > since
        )
    ).one()
    return count, oldest
