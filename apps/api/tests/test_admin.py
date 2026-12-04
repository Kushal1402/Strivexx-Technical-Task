"""Admin user list: role-based access read from the database on every request, and pagination."""

from collections.abc import Callable

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User, UserRole

ADMIN_USERS = "/api/v1/admin/users"


def test_admin_list_forbidden_for_regular_user_403(
    client: TestClient, user_factory: Callable[..., User], login: Callable[..., httpx.Response]
) -> None:
    assert client.get(ADMIN_USERS).json()["code"] == "NOT_AUTHENTICATED"
    login(client, user_factory(role="user"))

    response = client.get(ADMIN_USERS)

    # E39: a logged-in, verified regular user is refused.
    assert response.status_code == 403
    assert response.json()["code"] == "FORBIDDEN"
    assert "items" not in response.text


def test_admin_list_paginates_and_validates_bounds(
    client: TestClient,
    db: Session,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
) -> None:
    login(client, user_factory(role="admin"))
    for _ in range(4):
        user_factory()
    # The expected order: newest first, then by id (created_at can tie within one transaction).
    expected = [
        str(user_id)
        for user_id in db.scalars(select(User.id).order_by(User.created_at.desc(), User.id))
    ]
    assert len(expected) == 5

    pages = [client.get(ADMIN_USERS, params={"page": page, "page_size": 2}) for page in (1, 2, 3)]

    for response in pages:
        assert response.status_code == 200
        assert response.json()["total"] == 5
        assert response.json()["page_size"] == 2
    assert [response.json()["page"] for response in pages] == [1, 2, 3]
    listed = [item["id"] for response in pages for item in response.json()["items"]]
    assert listed == expected  # every user once, in order, across pages
    assert "password_hash" not in pages[0].text

    # E41: a page past the end is empty but still reports the total.
    past_end = client.get(ADMIN_USERS, params={"page": 4, "page_size": 2}).json()
    assert past_end == {"items": [], "total": 5, "page": 4, "page_size": 2}

    for params in ({"page": 0}, {"page_size": 0}, {"page_size": 101}, {"page": "x"}):
        invalid = client.get(ADMIN_USERS, params=params)
        assert invalid.status_code == 422, params
        assert invalid.json()["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(
    ("start_role", "new_role", "status_after"),
    [(UserRole.user, UserRole.admin, 200), (UserRole.admin, UserRole.user, 403)],
    ids=["promoted", "demoted"],
)
def test_role_change_takes_effect_without_relogin(
    client: TestClient,
    db: Session,
    user_factory: Callable[..., User],
    login: Callable[..., httpx.Response],
    start_role: UserRole,
    new_role: UserRole,
    status_after: int,
) -> None:
    user = user_factory(role=start_role)
    login(client, user)
    assert client.get(ADMIN_USERS).status_code == (200 if start_role == UserRole.admin else 403)

    user.role = new_role
    db.commit()

    # E40: same cookies, no new login; the role is read from the database per request.
    assert client.get(ADMIN_USERS).status_code == status_after
