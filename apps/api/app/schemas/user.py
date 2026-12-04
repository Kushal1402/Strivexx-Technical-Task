import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models import User, UserRole


class UserOut(BaseModel):
    """The only shape a user is ever returned in. It has no password_hash field, so the hash
    cannot leak through a response even by accident."""

    id: uuid.UUID
    name: str
    email: str
    role: UserRole
    email_verified: bool
    created_at: datetime

    @classmethod
    def from_user(cls, user: User) -> "UserOut":
        return cls(
            id=user.id,
            name=user.name,
            email=user.email,
            role=user.role,
            email_verified=user.email_verified_at is not None,
            created_at=user.created_at,
        )
