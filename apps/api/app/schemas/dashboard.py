from datetime import datetime

from pydantic import BaseModel


class DashboardOut(BaseModel):
    member_since: datetime
    email_verified_at: datetime | None
    active_sessions: int
    # The login before the current one, or null on the first login.
    previous_login_at: datetime | None
