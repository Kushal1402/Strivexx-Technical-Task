"""Email verification and password reset (HANDOVER §7.6, B1, B4).

Each link carries a random single-use token; only its SHA-256 hash is stored. Issuing a new token
deletes the user's older unused ones, so only the newest link works (E34). Functions that send an
email return it as an OutgoingEmail; the route sends it in a background task.
"""

import math
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import BadRequestError, ConflictError, TooManyRequestsError
from app.models import EmailToken, EmailTokenPurpose, User
from app.repositories import email_tokens, users
from app.services import session_service
from app.services.email import templates
from app.services.email.sender import OutgoingEmail

VERIFICATION = EmailTokenPurpose.email_verification
PASSWORD_RESET = EmailTokenPurpose.password_reset


def verify_email(db: Session, token: str) -> tuple[User, bool]:
    """Mark the user's email verified. Return (user, already_verified). Idempotent: clicking the
    link again returns 200 with already_verified=True (E36)."""
    now = datetime.now(UTC)
    email_token = _find_usable_token(db, token, VERIFICATION, now, allow_used=True)
    user = users.get(db, email_token.user_id)
    already_verified = user.email_verified_at is not None
    if email_token.used_at is None:
        email_token.used_at = now
    if not already_verified:
        user.email_verified_at = now
    db.commit()
    return user, already_verified


def resend_verification(db: Session, user: User) -> OutgoingEmail:
    """Send a new verification link to a logged-in, unverified user (cooldown: E37)."""
    if user.email_verified_at is not None:
        raise ConflictError("EMAIL_ALREADY_VERIFIED", "Your email is already verified.")
    now = datetime.now(UTC)
    retry_after = _cooldown_remaining(db, user, VERIFICATION, now)
    if retry_after is not None:
        raise TooManyRequestsError(
            "RESEND_COOLDOWN",
            "A verification email was sent recently. Please wait before asking again.",
            headers={"Retry-After": str(retry_after)},
        )
    email = issue_verification_email(db, user, now)
    db.commit()
    return email


def forgot_password(db: Session, email: str) -> OutgoingEmail | None:
    """Return a reset email to send, or None. The route answers 202 either way, so the response
    never reveals whether the account exists (E33). The cooldown is silent for the same reason."""
    user = users.get_by_email(db, email)
    now = datetime.now(UTC)
    if user is None or _cooldown_remaining(db, user, PASSWORD_RESET, now) is not None:
        return None
    token = _issue_token(
        db, user, PASSWORD_RESET, now, timedelta(minutes=settings.PASSWORD_RESET_TTL_MINUTES)
    )
    db.commit()
    return templates.password_reset_email(to=user.email, name=user.name, token=token)


def reset_password(db: Session, *, token: str, new_password: str) -> None:
    """Set a new password from a reset link, then log the user out everywhere (E22)."""
    now = datetime.now(UTC)
    email_token = _find_usable_token(db, token, PASSWORD_RESET, now, allow_used=False)
    user = users.get(db, email_token.user_id)
    user.password_hash = security.hash_password(new_password)
    email_token.used_at = now
    # The link reached the user's inbox, which proves they own the address (E38).
    if user.email_verified_at is None:
        user.email_verified_at = now
    # Whoever knew the old password may still be logged in somewhere: end every session.
    session_service.revoke_user_sessions(db, user.id, "password_reset", now)
    # This token is now used, so this deletes only the user's other, older reset links.
    email_tokens.delete_unused(db, user.id, PASSWORD_RESET)
    db.commit()


def issue_verification_email(db: Session, user: User, now: datetime) -> OutgoingEmail:
    """Create a verification token for the user and the email that carries it. The caller
    commits. Used at registration and by resend."""
    token = _issue_token(
        db, user, VERIFICATION, now, timedelta(hours=settings.EMAIL_VERIFICATION_TTL_HOURS)
    )
    return templates.verification_email(to=user.email, name=user.name, token=token)


def _issue_token(
    db: Session, user: User, purpose: EmailTokenPurpose, now: datetime, ttl: timedelta
) -> str:
    """Replace the user's unused tokens for this purpose with a new one; return the raw token."""
    email_tokens.delete_unused(db, user.id, purpose)
    token = security.generate_opaque_token()
    email_tokens.create(
        db,
        user_id=user.id,
        purpose=purpose,
        token_hash=security.hash_token(token),
        expires_at=now + ttl,
        created_at=now,
    )
    return token


def _find_usable_token(
    db: Session, token: str, purpose: EmailTokenPurpose, now: datetime, *, allow_used: bool
) -> EmailToken:
    """400 TOKEN_INVALID_OR_EXPIRED if the token is unknown, expired, or (unless allowed) used."""
    email_token = email_tokens.get_by_hash_for_update(db, security.hash_token(token), purpose)
    if (
        email_token is None
        or email_token.expires_at <= now
        or (email_token.used_at is not None and not allow_used)
    ):
        raise BadRequestError(
            "TOKEN_INVALID_OR_EXPIRED", "This link is invalid or has expired. Request a new one."
        )
    return email_token


def _cooldown_remaining(
    db: Session, user: User, purpose: EmailTokenPurpose, now: datetime
) -> int | None:
    """Seconds until another email of this kind may be sent, or None if it may be sent now."""
    latest = email_tokens.latest_created_at(db, user.id, purpose)
    if latest is None:
        return None
    ready_at = latest + timedelta(seconds=settings.EMAIL_RESEND_COOLDOWN_SECONDS)
    if ready_at <= now:
        return None
    return max(1, math.ceil((ready_at - now).total_seconds()))
