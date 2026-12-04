"""The two emails the app sends: plain text plus minimal inline HTML.

Links point at the frontend pages, which POST the token to the API. Opening a link changes
nothing by itself, so email scanners that prefetch links can't verify or reset anything (E31).
"""

from html import escape
from urllib.parse import urlencode

from app.core.config import settings
from app.services.email.sender import OutgoingEmail


def verification_email(*, to: str, name: str, token: str) -> OutgoingEmail:
    link = _frontend_link("/verify-email", token)
    hours = settings.EMAIL_VERIFICATION_TTL_HOURS
    return _email(
        to=to,
        subject="Verify your email address",
        greeting=f"Hi {name},",
        body="Please confirm your email address to unlock your dashboard.",
        link=link,
        action="Verify email",
        expiry=f"This link expires in {hours} hours.",
    )


def password_reset_email(*, to: str, name: str, token: str) -> OutgoingEmail:
    link = _frontend_link("/reset-password", token)
    minutes = settings.PASSWORD_RESET_TTL_MINUTES
    return _email(
        to=to,
        subject="Reset your password",
        greeting=f"Hi {name},",
        body="We received a request to reset your password. If it wasn't you, ignore this email.",
        link=link,
        action="Reset password",
        expiry=f"This link expires in {minutes} minutes and works once.",
    )


def _frontend_link(path: str, token: str) -> str:
    return f"{settings.FRONTEND_URL}{path}?{urlencode({'token': token})}"


def _email(
    *, to: str, subject: str, greeting: str, body: str, link: str, action: str, expiry: str
) -> OutgoingEmail:
    text = f"{greeting}\n\n{body}\n\n{action}: {link}\n\n{expiry}\n"
    # The name is user input: escape it (and everything else) before putting it into HTML.
    html = (
        f"<p>{escape(greeting)}</p>"
        f"<p>{escape(body)}</p>"
        f'<p><a href="{escape(link)}">{escape(action)}</a></p>'
        f"<p>{escape(expiry)}</p>"
    )
    return OutgoingEmail(to=to, subject=subject, text=text, html=html)
