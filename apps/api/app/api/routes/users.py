from fastapi import APIRouter

from app.api.deps import CurrentAuthDep
from app.core.errors import problem_responses
from app.schemas.user import UserOut

router = APIRouter(prefix="/users", tags=["users"])


@router.get(
    "/me",
    response_model=UserOut,
    responses=problem_responses(401),
    summary="The logged-in user",
)
def me(auth: CurrentAuthDep) -> UserOut:
    # get_current_auth already loaded the user with its session; there is nothing left to fetch.
    return UserOut.from_user(auth.user)
