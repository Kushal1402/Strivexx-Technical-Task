import logging
import re

from app.core.logging import mask_email

logger = logging.getLogger(__name__)

LINK = re.compile(r"https?://\S+")


class ConsoleEmailSender:
    """Writes a one-line summary of the email to the log instead of sending it.

    The link (which carries a token) is logged only outside production, so a developer can click
    it; in production the line shows only the masked recipient and the subject.
    """

    def __init__(self, *, show_links: bool) -> None:
        self.show_links = show_links

    def send(self, to: str, subject: str, text: str, html: str) -> None:
        link = LINK.search(text)
        if self.show_links and link is not None:
            logger.info("[email] to=%s subject=%s link=%s", mask_email(to), subject, link.group())
        else:
            logger.info("[email] to=%s subject=%s", mask_email(to), subject)
