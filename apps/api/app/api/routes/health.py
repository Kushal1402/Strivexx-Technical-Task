from fastapi import APIRouter

from app.api.deps import DbSession
from app.core.errors import problem_responses
from app.schemas.common import HealthOut
from app.services import health_service

router = APIRouter(tags=["health"])


@router.get(
    "/healthz",
    response_model=HealthOut,
    responses=problem_responses(503),
    summary="Check that the API and its database are up",
)
def healthz(db: DbSession) -> HealthOut:
    health_service.check_database(db)
    return HealthOut(status="ok", db="ok")
