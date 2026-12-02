import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class UserSession(TimestampMixin, Base):
    """One login on one device. Groups a family of refresh tokens; the access JWT carries its id
    as `sid`. Named UserSession so it never shadows SQLAlchemy's own Session class."""

    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    user_agent: Mapped[str | None] = mapped_column(String(255))
    ip_address: Mapped[str | None] = mapped_column(String(45))
    last_used_at: Mapped[datetime]
    # Absolute cap: created_at + SESSION_MAX_AGE_DAYS, however often the session refreshes.
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]
    # logout | logout_others | revoked_by_user | reuse_detected | password_reset
    revoked_reason: Mapped[str | None] = mapped_column(String(32))
