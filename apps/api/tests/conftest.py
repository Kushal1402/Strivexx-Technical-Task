"""Test harness: a real Postgres test database, migrated once, with every test rolled back.

Each test runs inside an outer transaction. The app's session joins it through a SAVEPOINT, so
the services can call commit() as usual and the test still leaves no rows behind.
"""

import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from http.cookies import Morsel, SimpleCookie
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.api.deps import email_sender
from app.core.config import API_DIR, settings
from app.core.security import hash_password
from app.db.session import get_db
from app.main import create_app
from app.models import User, UserRole
from app.services.email.console import LINK
from app.services.email.sender import OutgoingEmail


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    config = Config(str(API_DIR / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", settings.TEST_DATABASE_URL)
    return config


@pytest.fixture(scope="session")
def engine(alembic_config: Config) -> Iterator[Engine]:
    command.upgrade(alembic_config, "head")
    engine = create_engine(settings.TEST_DATABASE_URL)
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    yield session
    session.close()
    transaction.rollback()
    connection.close()


class Outbox:
    """An EmailSender that keeps the emails in memory, so tests can read the links in them."""

    def __init__(self) -> None:
        self.sent: list[OutgoingEmail] = []

    def send(self, to: str, subject: str, text: str, html: str) -> None:
        self.sent.append(OutgoingEmail(to=to, subject=subject, text=text, html=html))

    def link(self, index: int = -1) -> str:
        found = LINK.search(self.sent[index].text)
        assert found is not None, "the email has no link"
        return found.group()

    def token(self, index: int = -1) -> str:
        return parse_qs(urlsplit(self.link(index)).query)["token"][0]


@pytest.fixture
def email_outbox() -> Outbox:
    return Outbox()


@pytest.fixture
def client(db: Session, email_outbox: Outbox) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
    # Every test captures emails instead of sending them (BackgroundTasks run before
    # TestClient returns, so the email is in the outbox when the request call returns).
    app.dependency_overrides[email_sender] = lambda: email_outbox
    with TestClient(app) as test_client:
        yield test_client


DEFAULT_PASSWORD = "correct-horse-1"  # noqa: S105  (a test-only password)


@pytest.fixture
def user_factory(db: Session) -> Callable[..., User]:
    """Create a user directly in the database (no API call), e.g. user_factory(verified=False)."""

    def create_user(
        *,
        verified: bool = True,
        role: str = "user",
        password: str = DEFAULT_PASSWORD,
        email: str | None = None,
    ) -> User:
        user = User(
            name="Test User",
            email=email or f"user-{uuid.uuid4().hex[:8]}@example.com",
            password_hash=hash_password(password),
            role=UserRole(role),
            email_verified_at=datetime.now(UTC) if verified else None,
        )
        db.add(user)
        db.commit()  # releases the test's savepoint; the outer transaction still rolls back
        return user

    return create_user


@pytest.fixture
def login() -> Callable[..., httpx.Response]:
    """Log in through the real endpoint, so the client's cookie jar holds the auth cookies."""

    def log_in(client: TestClient, user: User, password: str = DEFAULT_PASSWORD) -> httpx.Response:
        response = client.post(
            "/api/v1/auth/login", json={"email": user.email, "password": password}
        )
        assert response.status_code == 200
        return response

    return log_in


@pytest.fixture
def set_cookies() -> Callable[[httpx.Response], dict[str, Morsel[str]]]:
    """Parse a response's Set-Cookie headers into {name: morsel}, attributes included."""

    def parse(response: httpx.Response) -> dict[str, Morsel[str]]:
        cookies = SimpleCookie()
        for header in response.headers.get_list("set-cookie"):
            cookies.load(header)
        return dict(cookies)

    return parse
