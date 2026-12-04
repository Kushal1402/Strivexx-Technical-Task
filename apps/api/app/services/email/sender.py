"""The EmailSender interface, the email a service asks to send, and the factory that picks the
sender from configuration (HANDOVER §7.8, D-12)."""

from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings
from app.services.email.console import ConsoleEmailSender
from app.services.email.smtp import SmtpEmailSender


class EmailSender(Protocol):
    def send(self, to: str, subject: str, text: str, html: str) -> None: ...


@dataclass(frozen=True)
class OutgoingEmail:
    """An email a service wants sent. The route hands it to an EmailSender in a background task,
    so services stay free of FastAPI and the response isn't held up by SMTP."""

    to: str
    subject: str
    text: str
    html: str


def get_email_sender(settings: Settings) -> EmailSender:
    if settings.EMAIL_BACKEND == "smtp":
        return SmtpEmailSender(settings)
    return ConsoleEmailSender(show_links=settings.APP_ENV != "production")
