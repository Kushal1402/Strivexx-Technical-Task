from fastapi import APIRouter, Request, Response, status

from app.api.deps import DbSession
from app.core.cookies import ACCESS_COOKIE, REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.core.errors import problem_responses
from app.schemas.auth import LoginIn, LoginOut, RefreshOut, RegisterIn
from app.schemas.user import UserOut
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserOut,
    responses=problem_responses(409, 422),
    summary="Create an account (no auto-login)",
)
def register(payload: RegisterIn, db: DbSession) -> UserOut:
    user = auth_service.register(
        db, name=payload.name, email=payload.email, password=payload.password
    )
    return UserOut.from_user(user)


@router.post(
    "/login",
    response_model=LoginOut,
    responses=problem_responses(401, 422),
    summary="Log in: sets the access, refresh and session-hint cookies",
)
def login(payload: LoginIn, request: Request, response: Response, db: DbSession) -> LoginOut:
    result = auth_service.login(
        db,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("user-agent"),
        ip_address=request.client.host if request.client else None,
    )
    set_auth_cookies(response, result.tokens)
    return LoginOut(
        user=UserOut.from_user(result.user), access_expires_at=result.tokens.access_expires_at
    )


@router.post(
    "/refresh",
    response_model=RefreshOut,
    responses=problem_responses(401),
    summary="Rotate the refresh token and issue a new access token",
)
def refresh(request: Request, response: Response, db: DbSession) -> RefreshOut:
    tokens = auth_service.refresh(db, request.cookies.get(REFRESH_COOKIE))
    set_auth_cookies(response, tokens)
    return RefreshOut(access_expires_at=tokens.access_expires_at)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Log out: revokes the current session and clears the cookies (always 204)",
)
def logout(request: Request, response: Response, db: DbSession) -> None:
    auth_service.logout(
        db,
        refresh_token=request.cookies.get(REFRESH_COOKIE),
        access_token=request.cookies.get(ACCESS_COOKIE),
    )
    clear_auth_cookies(response)
