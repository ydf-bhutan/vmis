from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.auth.schemas import (
    CurrentUserRead,
    LoginRequest,
    SetPasswordRequest,
    TokenData,
)
from app.modules.auth.services.auth import (
    login,
    revoke_refresh,
    rotate_refresh,
    set_password_from_account_token,
)
from app.modules.auth.services.security import REFRESH_COOKIE_NAME, decode_access_token
from app.modules.permissions.repositories import get_user_permission_codes
from app.modules.users.models import UserStatus
from app.modules.users.repositories.users import get_user_by_id
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
bearer = HTTPBearer(auto_error=False)


@router.post("/set-password", response_model=ApiResponse[None])
async def set_password_endpoint(
    data: SetPasswordRequest,
    session: AsyncSession = Depends(get_db),
) -> ApiResponse[None]:
    await set_password_from_account_token(session, data.token, data.password)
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


def verify_cookie_request_origin(request: Request, settings: Settings) -> None:
    origin = request.headers.get("origin")
    if origin is None and settings.app_env == "development":
        # Native API clients such as Postman and Bruno do not send Origin by default.
        return
    api_origin = str(request.base_url).rstrip("/")
    if origin not in {*settings.cors_origins, api_origin}:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Invalid request origin")


@router.post("/login", response_model=ApiResponse[TokenData])
async def login_endpoint(
    data: LoginRequest,
    response: Response,
    request: Request,
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[TokenData]:
    verify_cookie_request_origin(request, settings)
    access, refresh = await login(
        session, str(data.email), data.password, request, settings
    )
    set_refresh_cookie(response, refresh, settings)
    return ApiResponse[TokenData](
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
    access, refresh = await rotate_refresh(session, token, settings)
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
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    session: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[CurrentUserRead]:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    try:
        user_id = decode_access_token(credentials.credentials, settings)
    except (InvalidTokenError, ValueError) as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token"
        ) from exc
    user = await get_user_by_id(session, user_id)
    if user is None or user.status != UserStatus.ACTIVE:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid bearer token")
    permissions = sorted(await get_user_permission_codes(session, user.id))
    response.headers["Cache-Control"] = "no-store"
    current_user = CurrentUserRead(
        id=user.id,
        email=user.email,
        username=user.username,
        status=user.status,
        permissions=permissions,
    )
    return ApiResponse[CurrentUserRead](
        message="Current user retrieved successfully",
        data=current_user,
    )
