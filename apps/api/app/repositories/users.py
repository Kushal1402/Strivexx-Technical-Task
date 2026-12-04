from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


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
