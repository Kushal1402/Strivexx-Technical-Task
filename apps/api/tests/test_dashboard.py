"""Dashboard data for a verified user (the unverified 403 is in test_email_flows.py)."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx
import time_machine
from fastapi.testclient import TestClient

from app.models import User

DASHBOARD = "/api/v1/dashboard"


def test_dashboard_shows_previous_login_and_active_sessions(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    user = user_factory()
    first_login = datetime.now(UTC) - timedelta(hours=1)
    with time_machine.travel(first_login, tick=False):
        login(client, user)
        first = client.get(DASHBOARD).json()

    assert first["previous_login_at"] is None  # the first login has no previous one
    assert first["active_sessions"] == 1

    login(client, user)
    second = client.get(DASHBOARD).json()

    assert datetime.fromisoformat(second["previous_login_at"]) == first_login
    assert second["active_sessions"] == 2
    assert datetime.fromisoformat(second["member_since"]) == user.created_at
    assert datetime.fromisoformat(second["email_verified_at"]) == user.email_verified_at
