"""Dashboard data, the admin user list, and creating the admin account (used by the CLI)."""

from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.core import security
from app.models import User, UserRole
from app.repositories import login_attempts, sessions, users


@dataclass(frozen=True)
class Dashboard:
    member_since: datetime
    email_verified_at: datetime | None
    active_sessions: int
    previous_login_at: datetime | None


@dataclass(frozen=True)
class UserPage:
    users: list[User]
    total: int


def dashboard(db: Session, user: User) -> Dashboard:
    # The most recent successful login is the one that started this session; the one before it
    # is "your previous login".
    recent_logins = login_attempts.recent_success_times(db, user.email, limit=2)
    return Dashboard(
        member_since=user.created_at,
        email_verified_at=user.email_verified_at,
        active_sessions=len(sessions.list_active(db, user.id, datetime.now(UTC))),
        previous_login_at=recent_logins[1] if len(recent_logins) > 1 else None,
    )


def list_users(db: Session, *, page: int, page_size: int) -> UserPage:
    """One page of users, newest first. A page past the end is empty but still has the total."""
    return UserPage(
        users=users.list_page(db, offset=(page - 1) * page_size, limit=page_size),
        total=users.count(db),
    )


def ensure_admin(
    db: Session, *, name: str, email: str, password: str, reset_password: bool
) -> User:
    """Create the admin account, or make an existing account a verified admin. Idempotent: the
    password of an existing account changes only when `reset_password` is set."""
    now = datetime.now(UTC)
    user = users.get_by_email(db, email)
    if user is None:
        user = users.create(
            db, name=name, email=email, password_hash=security.hash_password(password)
        )
    elif reset_password:
        user.password_hash = security.hash_password(password)
    user.role = UserRole.admin
    if user.email_verified_at is None:
        user.email_verified_at = now
    db.commit()
    return user
