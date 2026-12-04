import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import User


def get(db: Session, user_id: uuid.UUID) -> User:
    """The user with this id. Only for ids that must exist (e.g. a token's foreign key)."""
    return db.get_one(User, user_id)


def get_by_email(db: Session, email: str) -> User | None:
    """`email` must already be normalised (trimmed, lower-cased), as it is stored that way."""
    return db.scalar(select(User).where(User.email == email))


def create(db: Session, *, name: str, email: str, password_hash: str) -> User:
    """Insert a user. The flush runs the INSERT now, so a duplicate email raises IntegrityError
    here, and server defaults (role, created_at) are loaded."""
    user = User(name=name, email=email, password_hash=password_hash)
    db.add(user)
    db.flush()
    return user


def count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(User)) or 0


def list_page(db: Session, *, offset: int, limit: int) -> list[User]:
    """Newest accounts first; `id` breaks ties so pages never overlap or skip a user."""
    return list(
        db.scalars(
            select(User).order_by(User.created_at.desc(), User.id).offset(offset).limit(limit)
        )
    )
