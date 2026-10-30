from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.auth.schemas import LoginRequest
from app.modules.auth.schemas.auth import VerificationSessionRead
from app.modules.auth.services.auth import authenticate_password
from app.modules.auth.services.verification_session import (
    create_verification_session,
    get_verification_actor,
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
            consent_policy=settings.onboarding_consent_policy,
            consent_age_threshold=settings.onboarding_consent_age_threshold,
            allow_independent_volunteers=settings.onboarding_allow_independent_volunteers,
            membership_requires_verification=settings.organization_membership_requires_verification,
            coordinator_documents_required=settings.onboarding_require_coordinator_documents,
            coordinator_email_verification_required=settings.onboarding_require_verified_email_for_applications,
        )
    }


@router.post(
    "/auth/register",
    status_code=201,
    response_model=ApiResponse[VolunteerRead],
    description=operation_description("/api/v1/auth/register", "POST"),
)
async def basic_account(data: BasicAccountRegister, db: AsyncSession = Depends(get_db)):
    return {
        "message": "Applicant account registered; coordinator privileges require approval",
        "data": await register_applicant(db, data),
    }


@router.post(
    "/auth/email-verification/request",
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
    actor: WorkflowActor = Depends(get_verification_actor),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    return {"data": await email_verification.confirm(db, actor, data, settings)}


@router.post(
    "/auth/email-verification/session",
    response_model=ApiResponse[VerificationSessionRead],
    summary="Begin email verification using password proof",
    description="Checks account password and lockout before returning a 15-minute verification-only bearer credential. Does not issue access tokens or refresh cookies. This credential is rejected by ordinary private API endpoints.",
)
async def verification_session(
    data: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    user = await authenticate_password(
        db, str(data.email), data.password, request, settings
    )
    await db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {
        "data": {
            "user_id": str(user.id),
            "email": user.email,
            "verification_token": create_verification_session(user, settings),
            "email_verified": user.email_verified_at is not None,
        }
    }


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
    eligibility = await calculate(db, settings, actor.user_id)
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
