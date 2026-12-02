import uuid
from datetime import datetime
from enum import StrEnum

from sqlalchemy import CHAR, Enum, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class EmailTokenPurpose(StrEnum):
    # Member names match the database values, which SQLAlchemy stores.
    email_verification = "email_verification"
    password_reset = "password_reset"  # noqa: S105  (an enum label, not a password)


class EmailToken(TimestampMixin, Base):
    """A single-use link token for email verification or password reset."""

    __tablename__ = "email_tokens"
    __table_args__ = (Index("ix_email_tokens_user_id_purpose", "user_id", "purpose"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    purpose: Mapped[EmailTokenPurpose] = mapped_column(
        Enum(EmailTokenPurpose, name="email_token_purpose")
    )
    # SHA-256 hex of the token in the emailed link; the token itself is never stored.
    token_hash: Mapped[str] = mapped_column(CHAR(64), unique=True)
    expires_at: Mapped[datetime]
    used_at: Mapped[datetime | None]
