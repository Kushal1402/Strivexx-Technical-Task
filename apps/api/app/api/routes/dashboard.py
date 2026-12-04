from fastapi import APIRouter

from app.api.deps import DbSession, VerifiedAuthDep
from app.core.errors import problem_responses
from app.schemas.dashboard import DashboardOut
from app.services import user_service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get(
    "",
    response_model=DashboardOut,
    responses=problem_responses(401, 403),
    summary="Dashboard data for the logged-in user (verified email required)",
)
def get_dashboard(auth: VerifiedAuthDep, db: DbSession) -> DashboardOut:
    dashboard = user_service.dashboard(db, auth.user)
    return DashboardOut(
        member_since=dashboard.member_since,
        email_verified_at=dashboard.email_verified_at,
        active_sessions=dashboard.active_sessions,
        previous_login_at=dashboard.previous_login_at,
    )
