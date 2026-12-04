import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models import UserSession


class SessionOut(BaseModel):
    id: uuid.UUID
    user_agent: str | None
    ip_address: str | None
    created_at: datetime
    last_used_at: datetime
    # True for the session making this request ("This device").
    current: bool

    @classmethod
    def from_session(cls, session: UserSession, *, current: bool) -> "SessionOut":
        return cls(
            id=session.id,
            user_agent=session.user_agent,
            ip_address=session.ip_address,
            created_at=session.created_at,
            last_used_at=session.last_used_at,
            current=current,
        )
