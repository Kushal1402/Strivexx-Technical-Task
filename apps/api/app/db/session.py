"""Database engine and the per-request session dependency."""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

# Without a timeout a connection attempt to an unreachable database can hang indefinitely, so
# /healthz would never answer 503.
CONNECT_TIMEOUT_SECONDS = 5

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
)

# expire_on_commit=False: objects stay readable after commit, e.g. when the response is built
# or a background task sends an email after the session has closed.
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db() -> Iterator[Session]:
    """One session per request. Services commit; the session is always closed afterwards."""
    with SessionLocal() as db:
        yield db
