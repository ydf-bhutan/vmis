from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.config import get_settings as get_app_settings
from app.core.rate_limit import admit_identity
from app.db.session import get_db
from app.modules.auth.routers.auth import (
    clear_refresh_cookie,
    clear_verification_cookie,
    set_refresh_cookie,
    set_verification_cookie,
    verify_cookie_request_origin,
)
from app.modules.auth.routers.turnstile import require_turnstile
from app.modules.auth.schemas.auth import (
    VerificationSessionRead,
    VerificationSessionRequest,
)
from app.modules.auth.services.auth import authenticate_password
from app.modules.auth.services.verification_session import (
    VERIFICATION_COOKIE_NAME,
    create_verification_session,
    get_verification_actor,
    verification_intent,
)
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.coordinators.schemas import CoordinatorApplicationResponse
from app.modules.onboarding.documentation import operation_description
from app.modules.onboarding.schemas import (
    EmailVerificationConfirm,
    EmailVerificationResponse,
    OnboardingStatus,
)
from app.modules.onboarding.schemas.options import RegistrationOptions
from app.modules.onboarding.services import email_verification
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.onboarding.services.review_policy import (
    get_programme_settings as get_settings,
)
from app.modules.onboarding.services.review_policy import read_policy
from app.modules.users.models import User
from app.modules.users.schemas import VolunteerRead
from app.modules.users.services.volunteers import register_applicant
from app.modules.volunteers.schemas import BasicAccountRegister
from app.modules.volunteers.services.eligibility import calculate
from app.shared import ApiResponse

router = APIRouter(prefix="/api/v1", tags=["onboarding"])


@router.get(
    "/onboarding/options",
    response_model=ApiResponse[RegistrationOptions],
    summary="Public registration policy",
    description="Public registration requirements only; SMTP, credentials, reviewer permissions and internal settings are excluded.",
)
async def registration_options(settings: Settings = Depends(get_settings)):
    return {
        "data": RegistrationOptions(
            allow_public_registration=settings.onboarding_allow_public_registration,
            consent_policy=settings.onboarding_consent_policy,
            consent_age_threshold=settings.onboarding_consent_age_threshold,
            allow_independent_volunteers=settings.onboarding_allow_independent_volunteers,
            membership_requires_verification=settings.organization_membership_requires_verification,
            coordinator_documents_required=True,
            coordinator_email_verification_required=settings.onboarding_require_verified_email_for_applications,
            area_can_review_organizations=settings.onboarding_area_can_review_organizations,
        )
    }


@router.post(
    "/auth/register",
    dependencies=[Depends(require_turnstile("signup"))],
    status_code=201,
    response_model=ApiResponse[VolunteerRead],
    description=operation_description("/api/v1/auth/register", "POST"),
)
async def basic_account(
    data: BasicAccountRegister,
    request: Request,
    db: AsyncSession = Depends(get_db),
    app_settings: Settings = Depends(get_app_settings),
):
    # Read here rather than as a dependency, so no database connection is held
    # during the security check. Nothing about the email is looked up first.
    policy = await read_policy(db, app_settings)
    if not policy.allow_public_registration:
        raise HTTPException(
            403,
            {
                "code": "REGISTRATION_CLOSED",
                "message": "New sign-ups are currently closed.",
            },
        )
    await admit_identity(request, "signup_recipient", str(data.email).lower())
    return {
        "message": "Applicant account registered; coordinator privileges require approval",
        "data": await register_applicant(db, data),
    }


@router.post(
    "/auth/email-verification/request",
    dependencies=[Depends(require_turnstile("email_code"))],
    response_model=ApiResponse[EmailVerificationResponse],
    summary="POST auth/email-verification/request",
    description=operation_description(
        "/api/v1/auth/email-verification/request", "POST"
    ),
)
async def request_email(
    actor: WorkflowActor = Depends(get_verification_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {"data": await email_verification.request(db, actor, settings)}


@router.post(
    "/auth/email-verification/confirm",
    response_model=ApiResponse[EmailVerificationResponse],
    summary="POST auth/email-verification/confirm",
    description=operation_description(
        "/api/v1/auth/email-verification/confirm", "POST"
    ),
)
async def confirm_email(
    data: EmailVerificationConfirm,
    request: Request,
    response: Response,
    actor: WorkflowActor = Depends(get_verification_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    verify_cookie_request_origin(request, settings)
    result, tokens = await email_verification.confirm_and_login(
        db, actor, data, settings, request
    )
    if tokens is None:
        clear_refresh_cookie(response, settings)
        result.sign_in_required = True
    else:
        set_refresh_cookie(response, tokens[1], settings)
    clear_verification_cookie(response, settings)
    return {"data": result}


@router.post(
    "/auth/email-verification/session",
    dependencies=[Depends(require_turnstile("verification_session"))],
    response_model=ApiResponse[VerificationSessionRead],
    summary="Begin email verification using password proof",
    description="Checks password and lockout, returning a 15-minute verification-only bearer and HttpOnly resume cookie. Neither grants private access. Confirmation establishes the normal refresh session.",
)
async def verification_session(
    data: VerificationSessionRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    verify_cookie_request_origin(request, settings)
    user = await authenticate_password(db, str(data.email), data.password, request)
    await db.commit()
    token = create_verification_session(user, settings, data.registration_intent)
    # Send the first code now, so the verification page opens ready to type it.
    challenge = await email_verification.first_challenge(db, user, settings)
    set_verification_cookie(response, token, settings)
    return {
        "data": {
            "user_id": str(user.id),
            "email": user.email,
            "verification_token": token,
            "email_verified": user.email_verified_at is not None,
            "challenge": challenge,
            "registration_intent": data.registration_intent,
        }
    }


@router.post(
    "/auth/email-verification/resume",
    response_model=ApiResponse[VerificationSessionRead | None],
)
async def resume_verification(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    verify_cookie_request_origin(request, settings)
    response.headers["Cache-Control"] = "no-store"
    token = request.cookies.get(VERIFICATION_COOKIE_NAME)
    if not token:
        return {"data": None}
    try:
        actor = await get_verification_actor(
            HTTPAuthorizationCredentials(scheme="Bearer", credentials=token),
            db,
            settings,
            request=request,
        )
        if actor.email_verified:
            raise HTTPException(
                401, "Your verification session has expired. Log in again."
            )
    except HTTPException as error:
        if error.status_code != 401:
            raise
        expired = JSONResponse(
            status_code=401,
            content={"detail": "Your verification session has expired. Log in again."},
        )
        clear_verification_cookie(expired, settings)
        return expired
    user = await db.get(User, actor.user_id)
    assert user is not None
    return {
        "data": {
            "user_id": str(user.id),
            "email": user.email,
            "verification_token": token,
            "email_verified": False,
            "challenge": await email_verification.current_challenge(db, user),
            "registration_intent": verification_intent(token, settings),
        }
    }


@router.delete("/auth/email-verification/session", response_model=ApiResponse[None])
async def cancel_verification(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
):
    verify_cookie_request_origin(request, settings)
    clear_verification_cookie(response, settings)
    return {"data": None}


@router.get(
    "/me/onboarding-status",
    response_model=ApiResponse[OnboardingStatus],
    summary="GET me/onboarding-status",
    description=operation_description("/api/v1/me/onboarding-status", "GET"),
)
async def status(
    actor: WorkflowActor = Depends(get_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    eligibility = await calculate(db, settings, actor.user_id, include_application=True)
    applications = await db.scalars(
        select(CoordinatorApplication)
        .where(CoordinatorApplication.applicant_user_id == actor.user_id)
        .order_by(CoordinatorApplication.submitted_at.desc(), CoordinatorApplication.id)
        .limit(20)
    )
    return {
        "data": OnboardingStatus(
            account={"created": True, "email_verified": eligibility.email_verified},
            profile={"complete": eligibility.profile_complete},
            volunteer=eligibility,
            coordinator_applications=[
                CoordinatorApplicationResponse.model_validate(a) for a in applications
            ],
        )
    }
