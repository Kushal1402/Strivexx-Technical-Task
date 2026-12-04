import logging
import smtplib
from email.message import EmailMessage

from app.core.config import Settings
from app.core.logging import mask_email
from app.services.email.console import ConsoleEmailSender

logger = logging.getLogger(__name__)

SMTP_TIMEOUT_SECONDS = 10


class SmtpEmailSender:
    """Sends through any SMTP server: Mailpit in Docker, or a provider such as AWS SES through
    SMTP_* settings alone. Runs in a background task, so it never raises: a failure is logged and
    the email falls back to the console sender."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.fallback = ConsoleEmailSender(show_links=settings.APP_ENV != "production")

    def send(self, to: str, subject: str, text: str, html: str) -> None:
        message = EmailMessage()
        message["From"] = self.settings.EMAIL_FROM
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        message.add_alternative(html, subtype="html")

        try:
            with smtplib.SMTP(
                self.settings.SMTP_HOST, self.settings.SMTP_PORT, timeout=SMTP_TIMEOUT_SECONDS
            ) as smtp:
                if self.settings.SMTP_STARTTLS:
                    smtp.starttls()
                if self.settings.SMTP_USERNAME:
                    smtp.login(
                        self.settings.SMTP_USERNAME, self.settings.SMTP_PASSWORD.get_secret_value()
                    )
                smtp.send_message(message)
        except (smtplib.SMTPException, OSError) as exc:
            # Only the error type: an SMTP error message can echo back server credentials.
            logger.error(
                "[email] SMTP send failed to=%s error=%s; using the console sender",
                mask_email(to),
                type(exc).__name__,
            )
            self.fallback.send(to, subject, text, html)
