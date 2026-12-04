import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentAuthDep, DbSession
from app.core.cookies import clear_auth_cookies
from app.core.errors import problem_responses
from app.schemas.session import SessionOut
from app.services import session_service

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get(
    "",
    response_model=list[SessionOut],
    responses=problem_responses(401),
    summary="The caller's active sessions, most recently used first",
)
def list_sessions(auth: CurrentAuthDep, db: DbSession) -> list[SessionOut]:
    infos = session_service.list_sessions(
        db, user_id=auth.user.id, current_session_id=auth.session.id
    )
    return [SessionOut.from_session(info.session, current=info.current) for info in infos]


@router.delete(
    "/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problem_responses(401, 404, 422),
    summary="Log out one session (device); clears the cookies if it is the caller's own",
)
def revoke_session(
    session_id: uuid.UUID, auth: CurrentAuthDep, response: Response, db: DbSession
) -> None:
    was_current = session_service.revoke_one(
        db, user_id=auth.user.id, current_session_id=auth.session.id, session_id=session_id
    )
    if was_current:
        clear_auth_cookies(response)


@router.delete(
    "",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problem_responses(401),
    summary="Log out every other session (device), keeping the caller's own",
)
def revoke_other_sessions(auth: CurrentAuthDep, db: DbSession) -> None:
    session_service.revoke_others(db, user_id=auth.user.id, current_session_id=auth.session.id)
