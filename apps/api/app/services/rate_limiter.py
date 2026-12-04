"""Login rate limiting against brute force (HANDOVER §7.7, D-10). Stored in Postgres.

Only *failed* attempts count, per email and per IP, inside a sliding window:
- email: the failures since that email's most recent successful login (so a user who gets their
  password right starts again from zero) -> limited at LOGIN_MAX_FAILURES_PER_EMAIL;
- IP: every failure from that address, whatever the email -> limited at LOGIN_MAX_FAILURES_PER_IP.
Unknown emails are counted exactly like real accounts, so the limit reveals nothing.
"""

import math
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import TooManyRequestsError
from app.repositories import login_attempts


def check(db: Session, *, email: str, ip_address: str | None, now: datetime) -> None:
    """Raise 429 TOO_MANY_ATTEMPTS, with Retry-After, if this email or IP is limited."""
    window = timedelta(minutes=settings.LOGIN_WINDOW_MINUTES)
    window_start = now - window
    # Each limit that is hit yields the time its oldest counted failure leaves the window.
    unlock_times: list[datetime] = []

    last_success = login_attempts.latest_success_at(db, email)
    since = max(window_start, last_success) if last_success else window_start
    count, oldest = login_attempts.failures_by_email(db, email, since)
    if count >= settings.LOGIN_MAX_FAILURES_PER_EMAIL and oldest is not None:
        unlock_times.append(oldest + window)

    if ip_address is not None:
        count, oldest = login_attempts.failures_by_ip(db, ip_address, window_start)
        if count >= settings.LOGIN_MAX_FAILURES_PER_IP and oldest is not None:
            unlock_times.append(oldest + window)

    if unlock_times:
        retry_after = max(1, math.ceil((max(unlock_times) - now).total_seconds()))
        raise TooManyRequestsError(
            "TOO_MANY_ATTEMPTS",
            "Too many failed login attempts. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )


def record(
    db: Session, *, email: str, ip_address: str | None, succeeded: bool, now: datetime
) -> None:
    login_attempts.create(
        db, email=email, ip_address=ip_address, succeeded=succeeded, created_at=now
    )
