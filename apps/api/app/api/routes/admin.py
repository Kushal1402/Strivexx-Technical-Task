from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import DbSession, require_role, require_verified
from app.core.errors import problem_responses
from app.models import UserRole
from app.schemas.admin import UserPageOut
from app.schemas.user import UserOut
from app.services import user_service

MAX_PAGE_SIZE = 100

# Login + verified email + admin role, checked in this order.
router = APIRouter(
    prefix="/admin",
    tags=["admin"],
    dependencies=[Depends(require_verified), Depends(require_role(UserRole.admin))],
)


@router.get(
    "/users",
    response_model=UserPageOut,
    responses=problem_responses(401, 403, 422),
    summary="All users, newest first, one page at a time (admins only)",
)
def list_users(
    db: DbSession,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
) -> UserPageOut:
    result = user_service.list_users(db, page=page, page_size=page_size)
    return UserPageOut(
        items=[UserOut.from_user(user) for user in result.users],
        total=result.total,
        page=page,
        page_size=page_size,
    )
