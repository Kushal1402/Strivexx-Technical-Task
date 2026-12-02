import logging

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)


def check_database(db: Session) -> None:
    """Run `SELECT 1`. Raise SERVICE_UNAVAILABLE (503) if the database cannot answer."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.warning("Database health check failed: %s", type(exc).__name__)
        raise ServiceUnavailableError(
            "SERVICE_UNAVAILABLE", "The database is unreachable."
        ) from exc
