"""Security primitives: password hashing, access JWTs and opaque refresh tokens.

No HTTP or database code here. Callers decide what a failed check means for the request.
"""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

ACCESS_TOKEN_TYPE = "access"  # noqa: S105  (the JWT `type` claim value, not a secret)
# Tolerated clock difference when checking `exp` and `iat`.
JWT_LEEWAY_SECONDS = 10
REQUIRED_CLAIMS = ["exp", "iat", "sub", "sid", "type"]

# Argon2id with the library's default (RFC 9106) parameters.
_password_hasher = PasswordHasher()

# Verified against when a login names an unknown email, so that a request for an unknown email
# takes as long as one with a wrong password (no user enumeration through timing).
DUMMY_HASH = _password_hasher.hash(secrets.token_urlsafe(16))


class TokenExpired(Exception):
    """The access token was valid but its `exp` has passed."""


class TokenInvalid(Exception):
    """The access token is malformed, tampered with, or not an access token."""


@dataclass(frozen=True)
class AccessClaims:
    user_id: uuid.UUID
    session_id: uuid.UUID


@dataclass(frozen=True)
class AuthTokens:
    """What a login or refresh hands back to the route, which puts it into cookies."""

    access_token: str
    access_expires_at: datetime
    refresh_token: str
    refresh_expires_at: datetime


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        # VerifyMismatchError (wrong password) is a VerificationError.
        return False


def needs_rehash(password_hash: str) -> bool:
    """True when the hash was made with older parameters than the current defaults."""
    return _password_hasher.check_needs_rehash(password_hash)


def create_access_token(user_id: uuid.UUID, session_id: uuid.UUID) -> tuple[str, datetime]:
    """Return a signed access JWT and its expiry time."""
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_TTL_MINUTES)
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "type": ACCESS_TOKEN_TYPE,
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": expires_at,
    }
    token = jwt.encode(
        claims, settings.JWT_SECRET.get_secret_value(), algorithm=settings.JWT_ALGORITHM
    )
    return token, expires_at


def decode_access_token(token: str) -> AccessClaims:
    """Verify the signature, expiry and claims. Raise TokenExpired or TokenInvalid."""
    try:
        claims = jwt.decode(
            token,
            settings.JWT_SECRET.get_secret_value(),
            # Pinned: a token signed with any other algorithm (including "none") is rejected.
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": REQUIRED_CLAIMS},
            leeway=JWT_LEEWAY_SECONDS,
        )
    except jwt.ExpiredSignatureError as exc:
        raise TokenExpired from exc
    except jwt.InvalidTokenError as exc:
        raise TokenInvalid from exc

    if claims["type"] != ACCESS_TOKEN_TYPE:
        raise TokenInvalid
    try:
        return AccessClaims(user_id=uuid.UUID(claims["sub"]), session_id=uuid.UUID(claims["sid"]))
    except (ValueError, TypeError, AttributeError) as exc:
        raise TokenInvalid from exc


def generate_opaque_token() -> str:
    """A random refresh token (256 bits). Only its hash is stored."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 hex digest. Enough for random tokens: there is nothing to brute-force."""
    return hashlib.sha256(token.encode()).hexdigest()
