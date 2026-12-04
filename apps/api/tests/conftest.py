"""Test harness: a real Postgres test database, migrated once, with every test rolled back.

Each test runs inside an outer transaction. The app's session joins it through a SAVEPOINT, so
the services can call commit() as usual and the test still leaves no rows behind.
"""

import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from http.cookies import Morsel, SimpleCookie

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session

from app.core.config import API_DIR, settings
from app.core.security import hash_password
from app.db.session import get_db
from app.main import create_app
from app.models import User, UserRole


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


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_db] = lambda: db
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
