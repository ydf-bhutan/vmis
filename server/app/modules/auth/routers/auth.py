from typing import cast

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.rate_limit import accepted_recovery, admit_identity
from app.db.session import get_db
from app.modules.auth.routers.turnstile import require_turnstile
from app.modules.auth.schemas import (
    CurrentUserRead,
    LoginRequest,
    SetPasswordRequest,
    TokenData,
)
from app.modules.auth.schemas.auth import (
    ChangePasswordRequest,
    MfaChallenge,
    MfaCode,
    MfaDisable,
    MfaLogin,
    MfaPassword,
    MfaRecovery,
    MfaSetup,
    MfaState,
    PasswordRecoveryRequest,
)
from app.modules.auth.services import mfa
from app.modules.auth.services.auth import (
    create_login_session,
    login,
    revoke_refresh,
    rotate_refresh,
    set_password_from_account_token,
)
from app.modules.auth.services.password_attempts import check_locked_password
from app.modules.auth.services.password_recovery import request_password_recovery
from app.modules.auth.services.passwords import change_password
from app.modules.auth.services.security import REFRESH_COOKIE_NAME
from app.modules.auth.services.verification_session import (
    VERIFICATION_COOKIE_NAME,
    VERIFICATION_SECONDS,
)
from app.modules.onboarding.services.common import (
    WorkflowActor,
    active_roles,
    get_actor,
)
from app.modules.organizations.repositories.memberships import has_own_organizations
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.permissions.services.authorization import get_current_user
from app.modules.service_hours.services.admin_credit import earns_hours
from app.modules.users.models import User, UserProfile
from app.modules.users.services.identity import current_identity
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post(
    "/forgot-password",
    status_code=202,
    response_model=ApiResponse[None],
    dependencies=[Depends(require_turnstile("password_recovery"))],
)
async def forgot_password_endpoint(
    data: PasswordRecoveryRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    await request_password_recovery(session, settings, str(data.email), request)
    response.headers["Cache-Control"] = "no-store"
    return accepted_recovery()


@router.post(
    "/set-password",
    response_model=ApiResponse[None],
    dependencies=[Depends(require_turnstile("set_password"))],
)
async def set_password_endpoint(
    data: SetPasswordRequest,
    session: AsyncSession = Depends(get_db),
    request: Request = cast(Request, None),
) -> ApiResponse[None]:
    await set_password_from_account_token(
        session, data.token, data.password, request=request
    )
    return ApiResponse[None](message="Password set successfully", data=None)


def set_refresh_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        max_age=settings.refresh_token_days * 86400,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="lax",
        path="/api/v1/auth",
    )
    response.headers["Cache-Control"] = "no-store"


def clear_verification_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        VERIFICATION_COOKIE_NAME,
        path="/api/v1/auth/email-verification",
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"


def set_verification_cookie(response: Response, token: str, settings: Settings) -> None:
    response.set_cookie(
        VERIFICATION_COOKIE_NAME,
        token,
        max_age=VERIFICATION_SECONDS,
        path="/api/v1/auth/email-verification",
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"


def verify_cookie_request_origin(request: Request, settings: Settings) -> None:
    origin = request.headers.get("origin")
    if origin is None and settings.app_env == "development":
        # Native API clients such as Postman and Bruno do not send Origin by default.
        return
    api_origin = str(request.base_url).rstrip("/")
    if origin not in {*settings.cors_origins, api_origin}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Invalid request origin")


@router.post(
    "/login",
    response_model=ApiResponse[TokenData | MfaChallenge],
    dependencies=[Depends(require_turnstile("login"))],
)
async def login_endpoint(
    data: LoginRequest,
    response: Response,
    request: Request,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[TokenData | MfaChallenge] | Response:
    verify_cookie_request_origin(request, settings)
    try:
        result = await login(session, str(data.email), data.password, request, settings)
    except HTTPException as error:
        if (
            isinstance(error.detail, dict)
            and error.detail.get("code") == "EMAIL_VERIFICATION_REQUIRED"
        ):
            denied = JSONResponse(
                status_code=403,
                content={"detail": error.detail},
                headers={"Cache-Control": "no-store"},
            )
            denied.delete_cookie(
                REFRESH_COOKIE_NAME,
                path="/api/v1/auth",
                secure=settings.refresh_cookie_secure,
                httponly=True,
                samesite="lax",
            )
            return denied
        raise
    if isinstance(result, str):
        clear_verification_cookie(response, settings)
        clear_refresh_cookie(response, settings)
        return ApiResponse[TokenData | MfaChallenge](
            message="Authenticator verification required",
            data=MfaChallenge(challenge_token=result),
        )
    access, refresh = result
    set_refresh_cookie(response, refresh, settings)
    clear_verification_cookie(response, settings)
    return ApiResponse[TokenData | MfaChallenge](
        message="Login successful",
        data=TokenData(
            access_token=access, expires_in=settings.access_token_minutes * 60
        ),
    )


@router.post("/refresh", response_model=ApiResponse[TokenData])
async def refresh_endpoint(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[TokenData]:
    verify_cookie_request_origin(request, settings)
    token = request.cookies.get(REFRESH_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Missing refresh cookie"
        )
    access, refresh = await rotate_refresh(session, token, settings, request=request)
    set_refresh_cookie(response, refresh, settings)
    return ApiResponse[TokenData](
        message="Token refreshed successfully",
        data=TokenData(
            access_token=access, expires_in=settings.access_token_minutes * 60
        ),
    )


@router.post("/logout", response_model=ApiResponse[None])
async def logout_endpoint(
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    verify_cookie_request_origin(request, settings)
    clear_verification_cookie(response, settings)
    token = request.cookies.get(REFRESH_COOKIE_NAME)
    if token:
        await revoke_refresh(session, token)
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse[None](message="Logout successful", data=None)


@router.get("/me", response_model=ApiResponse[CurrentUserRead])
async def me_endpoint(
    response: Response,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[CurrentUserRead]:
    permissions = await get_user_permission_codes(session, user.id)
    roles = await active_roles(session, user.id)
    administrator = "ADMIN" in roles
    response.headers["Cache-Control"] = "no-store"
    current_user = current_identity(
        user,
        await session.get(UserProfile, user.id),
        permissions,
        roles,
        # Only an administrator's menu depends on these, so nobody else pays for
        # reading them.
        earns_service_hours=not administrator or await earns_hours(session, user.id),
        has_own_organizations=await has_own_organizations(session, user.id)
        if administrator
        else None,
    )
    return ApiResponse[CurrentUserRead](
        message="Current user retrieved successfully",
        data=current_user,
    )


@router.post(
    "/change-password",
    response_model=ApiResponse[None],
    summary="Change my password",
    description="Requires an active bearer identity and the current password. New password is 12–128 characters and must differ. Password attempts share the login cooldown. Success records a credential-free audit event and revokes refresh sessions, older access tokens and unused account links. Sign in again after changing your password.",
)
async def change_password_endpoint(
    data: ChangePasswordRequest,
    response: Response,
    actor: WorkflowActor = Depends(get_actor),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    await change_password(session, actor, data)
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse[None](
        message="Password changed. Sign in again on all devices.", data=None
    )


def clear_refresh_cookie(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path="/api/v1/auth",
        secure=settings.refresh_cookie_secure,
        httponly=True,
        samesite="lax",
    )
    response.headers["Cache-Control"] = "no-store"


@router.post("/mfa/login", response_model=ApiResponse[TokenData])
async def mfa_login(
    data: MfaLogin,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[TokenData]:
    verify_cookie_request_origin(request, settings)
    await admit_identity(request, "mfa_challenge", data.challenge_token)
    user = await mfa.verify_challenge(
        session, data.challenge_token, data.code, settings, request=request
    )
    request.state.audit_actor_id = user.id
    access, refresh = await create_login_session(
        session, user, request, settings, factor_verified=True
    )
    await session.commit()
    set_refresh_cookie(response, refresh, settings)
    clear_verification_cookie(response, settings)
    return ApiResponse[TokenData](
        message="Login successful",
        data=TokenData(
            access_token=access,
            expires_in=settings.access_token_minutes * 60,
        ),
    )


@router.get("/mfa", response_model=ApiResponse[MfaState])
async def mfa_state(
    response: Response,
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[MfaState]:
    response.headers["Cache-Control"] = "no-store"
    try:
        mfa.cipher(settings)
        available = True
    except HTTPException:
        available = False
    return ApiResponse[MfaState](
        message="Authenticator settings",
        data=MfaState(
            enabled=mfa.enabled(user),
            available=available,
        ),
    )


@router.post("/mfa/setup", response_model=ApiResponse[MfaSetup])
async def mfa_setup(
    data: MfaPassword,
    request: Request,
    response: Response,
    current: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[MfaSetup]:
    user = await mfa.lock_current(session, current)
    await check_locked_password(session, user, data.current_password)
    result = await mfa.prepare(session, user, settings)
    response.headers["Cache-Control"] = "no-store"
    return ApiResponse[MfaSetup](
        message="Confirm authenticator setup", data=MfaSetup(**result)
    )


@router.post("/mfa/confirm", response_model=ApiResponse[MfaRecovery])
async def mfa_confirm(
    data: MfaCode,
    request: Request,
    response: Response,
    current: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[MfaRecovery]:
    user = await mfa.lock_current(session, current)
    verify_cookie_request_origin(request, settings)
    codes = await mfa.confirm(session, user, data.code, settings)
    request.state.audit_actor_id = user.id
    access, refresh = await create_login_session(
        session,
        user,
        request,
        settings,
        factor_verified=True,
        audit_action="MFA_SESSION_ESTABLISHED",
    )
    await session.commit()
    set_refresh_cookie(response, refresh, settings)
    return ApiResponse[MfaRecovery](
        message="Authenticator enabled",
        data=MfaRecovery(
            recovery_codes=codes,
            access_token=access,
            expires_in=settings.access_token_minutes * 60,
        ),
    )


@router.post("/mfa/disable", response_model=ApiResponse[None])
async def mfa_disable(
    data: MfaDisable,
    request: Request,
    response: Response,
    current: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[None]:
    user = await mfa.lock_current(session, current)
    await check_locked_password(session, user, data.current_password)
    await mfa.disable(session, user, data.code, settings)
    await session.commit()
    clear_refresh_cookie(response, settings)
    return ApiResponse[None](message="Authenticator disabled", data=None)
