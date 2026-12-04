"""Core auth flows: register, login, refresh (rotation with reuse detection), logout, and the
access-token check behind every protected route. HANDOVER §7.6.

All times come from Python (`datetime.now(UTC)`), never from the database's now(): Postgres
freezes now() for a whole transaction, and tests move the clock with time_machine.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import ConflictError, FieldError, UnauthorizedError
from app.models import User, UserSession
from app.repositories import refresh_tokens, sessions, users
from app.services import email_flows, rate_limiter, session_service
from app.services.email.sender import OutgoingEmail

logger = logging.getLogger(__name__)

USER_AGENT_MAX_LENGTH = 255  # the sessions.user_agent column size


@dataclass(frozen=True)
class RegisterResult:
    user: User
    verification_email: OutgoingEmail


@dataclass(frozen=True)
class LoginResult:
    user: User
    tokens: security.AuthTokens


@dataclass(frozen=True)
class CurrentAuth:
    """The logged-in user and the session their access token belongs to."""

    user: User
    session: UserSession


def register(db: Session, *, name: str, email: str, password: str) -> RegisterResult:
    """Create an account and its email verification link. No session or cookies: the user logs
    in afterwards."""
    if users.get_by_email(db, email) is not None:
        raise _email_already_registered()
    try:
        user = users.create(
            db, name=name, email=email, password_hash=security.hash_password(password)
        )
        verification_email = email_flows.issue_verification_email(db, user, datetime.now(UTC))
        db.commit()
    except IntegrityError as exc:
        # A concurrent request registered the same email between the check and the insert;
        # the unique constraint caught it.
        db.rollback()
        raise _email_already_registered() from exc
    return RegisterResult(user=user, verification_email=verification_email)


def login(
    db: Session, *, email: str, password: str, user_agent: str | None, ip_address: str | None
) -> LoginResult:
    now = datetime.now(UTC)
    # Checked first, so a locked-out email gets 429 even with the right password (E09). Nothing
    # is recorded while limited, so hammering a locked account doesn't extend the lockout.
    rate_limiter.check(db, email=email, ip_address=ip_address, now=now)

    user = users.get_by_email(db, email)
    # For an unknown email, still run one Argon2 verification (against a dummy hash), so the
    # response time doesn't reveal whether the account exists.
    password_hash = user.password_hash if user is not None else security.DUMMY_HASH
    password_ok = security.verify_password(password_hash, password)
    if user is None or not password_ok:
        rate_limiter.record(db, email=email, ip_address=ip_address, succeeded=False, now=now)
        db.commit()
        raise UnauthorizedError("INVALID_CREDENTIALS", "Invalid email or password.")

    rate_limiter.record(db, email=email, ip_address=ip_address, succeeded=True, now=now)
    if security.needs_rehash(user.password_hash):
        user.password_hash = security.hash_password(password)

    session = sessions.create(
        db,
        user_id=user.id,
        user_agent=user_agent[:USER_AGENT_MAX_LENGTH] if user_agent else None,
        ip_address=ip_address,
        last_used_at=now,
        expires_at=now + timedelta(days=settings.SESSION_MAX_AGE_DAYS),
    )
    tokens = _issue_tokens(db, session, now)
    db.commit()
    return LoginResult(user=user, tokens=tokens)


def refresh(db: Session, refresh_token: str | None) -> security.AuthTokens:
    """Swap a refresh token for a new access + refresh token pair (rotation on every call)."""
    if refresh_token is None:
        raise _refresh_token_invalid()
    found = refresh_tokens.get_with_session_for_update(db, security.hash_token(refresh_token))
    if found is None:
        raise _refresh_token_invalid()
    token, session = found
    now = datetime.now(UTC)

    if token.rotated_at is not None:
        grace = timedelta(seconds=settings.REFRESH_REUSE_GRACE_SECONDS)
        if token.revoked_at is None and now - token.rotated_at <= grace:
            # Two tabs refreshed with the same token at once and this request lost the race.
            # The browser already holds the winner's new cookies, so keep them (no clearing).
            raise UnauthorizedError(
                "REFRESH_TOKEN_STALE", "This refresh token was just replaced. Retry the request."
            )
        # An already-rotated token came back: it was probably stolen. End the whole session,
        # so neither the thief nor the user can keep refreshing with this token family.
        session_service.revoke_session(db, session, "reuse_detected", now)
        db.commit()
        logger.warning(
            "Refresh token reuse detected; session revoked user_id=%s session_id=%s",
            session.user_id,
            session.id,
        )
        raise UnauthorizedError(
            "REFRESH_TOKEN_REUSED",
            "This refresh token was already used. Please log in again.",
            clear_cookies=True,
        )

    # Never rotated, but no longer usable: revoked by a logout, expired, or the session is
    # over (revoked, or past its absolute SESSION_MAX_AGE_DAYS cap).
    if (
        token.revoked_at is not None
        or token.expires_at <= now
        or not session_service.is_active(session, now)
    ):
        raise _refresh_token_invalid()

    token.rotated_at = now
    session.last_used_at = now
    tokens = _issue_tokens(db, session, now)
    db.commit()
    return tokens


def logout(db: Session, *, refresh_token: str | None, access_token: str | None) -> None:
    """End the current session if the cookies identify one. Idempotent: never raises."""
    session = _session_from_cookies(db, refresh_token, access_token)
    if session is not None:
        session_service.revoke_session(db, session, "logout", datetime.now(UTC))
        db.commit()


def authenticate(db: Session, access_token: str | None) -> CurrentAuth:
    """Check the access token and that its session is still active. Runs on every protected
    request, so a revoked session is locked out at once, even with an unexpired token."""
    if access_token is None:
        raise UnauthorizedError("NOT_AUTHENTICATED", "You need to log in.")
    try:
        claims = security.decode_access_token(access_token)
    except security.TokenExpired as exc:
        raise UnauthorizedError("TOKEN_EXPIRED", "Your access token has expired.") from exc
    except security.TokenInvalid as exc:
        raise UnauthorizedError("TOKEN_INVALID", "Your access token is invalid.") from exc

    found = sessions.get_with_user(db, claims.session_id, claims.user_id)
    if found is None or not session_service.is_active(found[0], datetime.now(UTC)):
        raise UnauthorizedError("SESSION_REVOKED", "Your session has ended. Please log in again.")
    session, user = found
    return CurrentAuth(user=user, session=session)


def _issue_tokens(db: Session, session: UserSession, now: datetime) -> security.AuthTokens:
    """Store a new refresh token for the session and mint an access token for it."""
    refresh_token = security.generate_opaque_token()
    # A refresh token never outlives its session's absolute cap.
    refresh_expires_at = min(
        now + timedelta(days=settings.REFRESH_TOKEN_TTL_DAYS), session.expires_at
    )
    refresh_tokens.create(
        db,
        user_id=session.user_id,
        session_id=session.id,
        token_hash=security.hash_token(refresh_token),
        expires_at=refresh_expires_at,
    )
    access_token, access_expires_at = security.create_access_token(session.user_id, session.id)
    return security.AuthTokens(
        access_token=access_token,
        access_expires_at=access_expires_at,
        refresh_token=refresh_token,
        refresh_expires_at=refresh_expires_at,
    )


def _session_from_cookies(
    db: Session, refresh_token: str | None, access_token: str | None
) -> UserSession | None:
    if refresh_token is not None:
        found = refresh_tokens.get_with_session_for_update(db, security.hash_token(refresh_token))
        if found is not None:
            return found[1]
    if access_token is not None:
        try:
            claims = security.decode_access_token(access_token)
        except (security.TokenExpired, security.TokenInvalid):
            return None
        found_session = sessions.get_with_user(db, claims.session_id, claims.user_id)
        if found_session is not None:
            return found_session[0]
    return None


def _email_already_registered() -> ConflictError:
    return ConflictError(
        "EMAIL_ALREADY_REGISTERED",
        "An account with this email already exists.",
        errors=[FieldError(field="email", message="Already registered")],
    )


def _refresh_token_invalid() -> UnauthorizedError:
    return UnauthorizedError(
        "REFRESH_TOKEN_INVALID",
        "Your session has expired. Please log in again.",
        clear_cookies=True,
    )
