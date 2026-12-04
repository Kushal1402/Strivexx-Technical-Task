from fastapi import APIRouter, BackgroundTasks, Request, Response, status

from app.api.deps import CurrentAuthDep, DbSession, EmailSenderDep
from app.core.cookies import ACCESS_COOKIE, REFRESH_COOKIE, clear_auth_cookies, set_auth_cookies
from app.core.errors import problem_responses
from app.schemas.auth import (
    ForgotPasswordIn,
    LoginIn,
    LoginOut,
    RefreshOut,
    RegisterIn,
    ResetPasswordIn,
    VerifyEmailIn,
    VerifyEmailOut,
)
from app.schemas.common import MessageOut
from app.schemas.user import UserOut
from app.services import auth_service, email_flows
from app.services.email.sender import EmailSender, OutgoingEmail

router = APIRouter(prefix="/auth", tags=["auth"])

FORGOT_RESPONSE_DETAIL = "If an account exists for that email, a reset link has been sent."


def _send_later(tasks: BackgroundTasks, sender: EmailSender, email: OutgoingEmail) -> None:
    """Send after the response has gone out, so a slow SMTP server never delays the request."""
    tasks.add_task(sender.send, email.to, email.subject, email.text, email.html)


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=UserOut,
    responses=problem_responses(409, 422),
    summary="Create an account and email a verification link (no auto-login)",
)
def register(
    payload: RegisterIn, tasks: BackgroundTasks, db: DbSession, sender: EmailSenderDep
) -> UserOut:
    result = auth_service.register(
        db, name=payload.name, email=payload.email, password=payload.password
    )
    _send_later(tasks, sender, result.verification_email)
    return UserOut.from_user(result.user)


@router.post(
    "/login",
    response_model=LoginOut,
    responses=problem_responses(401, 422, 429),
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


@router.post(
    "/verify-email",
    response_model=VerifyEmailOut,
    responses=problem_responses(400, 422),
    summary="Confirm an email address with the token from the verification link",
)
def verify_email(payload: VerifyEmailIn, db: DbSession) -> VerifyEmailOut:
    user, already_verified = email_flows.verify_email(db, payload.token)
    return VerifyEmailOut(user=UserOut.from_user(user), already_verified=already_verified)


@router.post(
    "/verify-email/resend",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=MessageOut,
    responses=problem_responses(401, 409, 429),
    summary="Email a new verification link to the logged-in user",
)
def resend_verification(
    auth: CurrentAuthDep, tasks: BackgroundTasks, db: DbSession, sender: EmailSenderDep
) -> MessageOut:
    email = email_flows.resend_verification(db, auth.user)
    _send_later(tasks, sender, email)
    return MessageOut(detail="A new verification link has been sent.")


@router.post(
    "/password/forgot",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=MessageOut,
    responses=problem_responses(422),
    summary="Email a password reset link (same response whether or not the account exists)",
)
def forgot_password(
    payload: ForgotPasswordIn, tasks: BackgroundTasks, db: DbSession, sender: EmailSenderDep
) -> MessageOut:
    email = email_flows.forgot_password(db, payload.email)
    if email is not None:
        _send_later(tasks, sender, email)
    return MessageOut(detail=FORGOT_RESPONSE_DETAIL)


@router.post(
    "/password/reset",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problem_responses(400, 422),
    summary="Set a new password with the reset token; logs out every session",
)
def reset_password(payload: ResetPasswordIn, db: DbSession) -> None:
    email_flows.reset_password(db, token=payload.token, new_password=payload.new_password)
