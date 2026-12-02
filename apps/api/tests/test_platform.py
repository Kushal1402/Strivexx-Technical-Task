"""Platform tests: health, schema, configuration, CSRF origin check, error format, migrations."""

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import DateTime, Engine, inspect

from app.core.config import Settings, settings
from app.db.base import Base
from app.main import create_app

PROBLEM_JSON = "application/problem+json"


def test_healthz_ok(client: TestClient) -> None:
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}
    assert response.headers["X-Request-ID"]
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_all_tables_have_timestamps(engine: Engine) -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names()) - {"alembic_version"}

    # The migrated database has exactly the tables the models define.
    assert tables == set(Base.metadata.tables)
    for table in tables:
        columns = {column["name"]: column for column in inspector.get_columns(table)}
        for name in ("created_at", "updated_at"):
            column = columns[name]
            assert isinstance(column["type"], DateTime), f"{table}.{name}"
            assert column["type"].timezone, f"{table}.{name} must be timestamptz"
            assert column["nullable"] is False, f"{table}.{name}"
            assert column["default"] is not None, f"{table}.{name} needs a server default"


def test_settings_reject_short_jwt_secret() -> None:
    short_secret = "x" * 31

    with pytest.raises(ValidationError, match="JWT_SECRET") as exc_info:
        Settings(_env_file=None, JWT_SECRET=short_secret)

    # The error names the setting but never prints its value.
    assert short_secret not in str(exc_info.value)


SAFE_PRODUCTION = {
    "APP_ENV": "production",
    "JWT_SECRET": "a" * 40,
    "COOKIE_SECURE": True,
    "EMAIL_BACKEND": "smtp",
}


@pytest.mark.parametrize(
    "unsafe",
    [
        {"COOKIE_SECURE": False},
        {"JWT_SECRET": "change-me-" + "a" * 30},
        {"EMAIL_BACKEND": "console"},
        {"JWT_ALGORITHM": "HS512"},
    ],
)
def test_settings_reject_unsafe_production_configuration(unsafe: dict[str, object]) -> None:
    Settings(_env_file=None, **SAFE_PRODUCTION)  # the baseline itself is valid

    with pytest.raises(ValidationError):
        Settings(_env_file=None, **{**SAFE_PRODUCTION, **unsafe})


def test_disallowed_origin_post_403(client: TestClient) -> None:
    blocked = client.post("/healthz", headers={"Origin": "https://evil.example"})

    assert blocked.status_code == 403
    assert blocked.headers["content-type"] == PROBLEM_JSON
    body = blocked.json()
    assert body["code"] == "ORIGIN_NOT_ALLOWED"
    assert body["request_id"] == blocked.headers["X-Request-ID"]

    # An allowed origin passes the check and reaches routing (POST /healthz is not a route).
    allowed = client.post("/healthz", headers={"Origin": settings.ALLOWED_ORIGINS[0]})
    assert allowed.status_code == 405
    assert allowed.json()["code"] == "METHOD_NOT_ALLOWED"


def test_unknown_route_returns_problem_json_404(client: TestClient) -> None:
    response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.headers["content-type"] == PROBLEM_JSON
    body = response.json()
    assert body["code"] == "NOT_FOUND"
    assert body["status"] == 404
    assert body["request_id"] == response.headers["X-Request-ID"]


def test_unhandled_error_returns_problem_json_500(capsys: pytest.CaptureFixture[str]) -> None:
    app = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("internal detail that must not leak")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/boom", headers={"X-Request-ID": "test-request-123"})

    assert response.status_code == 500
    assert response.headers["content-type"] == PROBLEM_JSON
    body = response.json()
    assert body["code"] == "INTERNAL_ERROR"
    assert body["request_id"] == "test-request-123"
    assert response.headers["X-Request-ID"] == "test-request-123"
    assert "internal detail" not in response.text
    assert "Traceback" not in response.text

    # The traceback is logged, on a line tagged with the same request ID.
    logs = capsys.readouterr().err
    assert (
        "ERROR app.core.errors [request_id=test-request-123] Unhandled error on GET /boom" in logs
    )
    assert "RuntimeError: internal detail that must not leak" in logs


def test_migrations_downgrade_and_upgrade_cleanly(engine: Engine, alembic_config: Config) -> None:
    try:
        command.downgrade(alembic_config, "base")
        inspector = inspect(engine)
        assert inspector.get_table_names() == ["alembic_version"]
        # The enum types are gone too, so the next upgrade can create them again.
        assert inspector.get_enums() == []
    finally:
        # Leave the database at head for the other tests, even if an assertion failed.
        command.upgrade(alembic_config, "head")

    assert set(inspect(engine).get_table_names()) == {"alembic_version", *Base.metadata.tables}
