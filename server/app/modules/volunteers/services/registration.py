import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
)
from app.modules.permissions.catalog import exceeds
from app.modules.permissions.repositories.permissions import get_user_permission_codes
from app.modules.roles.models import Role, UserRole
from app.modules.roles.repositories.roles import assign_account_role, get_role
from app.modules.users.models import User, UserProfile, UserStatus
from app.modules.volunteers.models import VolunteerApplication as Application
from app.modules.volunteers.models.application import ApplicationStatus
from app.modules.volunteers.repositories.applications import (
    latest_application,
    list_applications,
    visible_applications,
)
from app.modules.volunteers.schemas.applications import (
    ApplicationDetail,
    ApplicationSummary,
    Decision,
)
from app.modules.volunteers.services.eligibility import calculate
from app.shared import PaginationParams

REVIEW_PERMISSION = "volunteers.applications_review"
COORDINATOR_ROLES = {"CLUSTER_COORDINATOR", "DZONGKHAG_COORDINATOR"}


async def current_role_code(db: AsyncSession, user_id: uuid.UUID) -> str | None:
    return await db.scalar(
        select(Role.code).join(UserRole).where(UserRole.user_id == user_id)
    )


def require_active_applicant(user: User) -> None:
    if (
        user.deleted_at is not None
        or user.status != UserStatus.ACTIVE
        or not user.email_verified_at
    ):
        raise HTTPException(
            409, "Volunteer applications require an active, verified account"
        )


async def apply_submission(
    db: AsyncSession, actor: WorkflowActor, user: User, settings: Settings
) -> None:
    """Submit under the owner's row lock and the caller's transaction."""
    actor.require("profile.update")
    require_active_applicant(user)
    previous = await latest_application(db, user.id)
    if user.volunteer_enrolled_at or (previous and previous.status == "PENDING"):
        return
    if await current_role_code(db, user.id) not in {"USER", *COORDINATOR_ROLES}:
        raise HTTPException(
            409, "Your account role cannot be changed through this application"
        )
    eligibility = await calculate(db, settings, user.id)
    if not eligibility.profile_complete:
        raise HTTPException(422, "Complete your personal profile before applying")
    submitted_at = now()
    application = Application(
        user_id=user.id, status="PENDING", submitted_at=submitted_at
    )
    db.add(application)
    await db.flush()
    await emit(
        db,
        actor,
        "volunteer_application",
        application.id,
        "SUBMITTED",
        recipient=user.id,
        audit_changes={
            "from": previous.status if previous else None,
            "to": "PENDING",
        },
        recorder=capture,
    )
    db.add(
        WorkflowEvent(
            topic="volunteer_application.REVIEW_REQUIRED",
            payload={"entity_id": str(application.id)},
        )
    )


async def register_existing_account(
    db: AsyncSession, actor: WorkflowActor, settings: Settings
) -> None:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        user = found(await db.get(User, actor.user_id), "User")
        await apply_submission(db, actor, user, settings)


async def decide(
    db: AsyncSession,
    actor: WorkflowActor,
    settings: Settings,
    identifier: uuid.UUID,
    decision: Decision,
) -> Application:
    actor.require(REVIEW_PERMISSION)
    async with mutation(db):
        owner_id = found(
            await db.scalar(
                select(Application.user_id).where(Application.id == identifier)
            ),
            "Volunteer application",
        )
        if owner_id == actor.user_id:
            raise HTTPException(403, "You cannot review your own application")
        await lock_users(db, owner_id, actor.user_id)
        reviewer = found(await db.get(User, actor.user_id), "Reviewer")
        grants = await get_user_permission_codes(db, reviewer.id)
        if (
            reviewer.deleted_at is not None
            or reviewer.status != UserStatus.ACTIVE
            or REVIEW_PERMISSION not in grants
        ):
            raise HTTPException(403, "Volunteer application review access is required")
        row = found(
            await db.scalar(
                visible_applications()
                .where(Application.id == identifier)
                .with_for_update(of=Application)
                .execution_options(populate_existing=True)
            ),
            "Volunteer application",
        )
        if row.status == decision.status:
            return row
        if row.status != "PENDING":
            raise HTTPException(409, "This application has already been decided")
        user = found(await db.get(User, owner_id), "Applicant")
        profile = await db.get(UserProfile, owner_id, populate_existing=True)
        if (
            profile.updated_at if profile else None
        ) != decision.expected_profile_updated_at:
            raise HTTPException(
                409, "The applicant updated their profile. Reload it before deciding."
            )
        if decision.status == "APPROVED":
            require_active_applicant(user)
            if not (await calculate(db, settings, owner_id)).profile_complete:
                raise HTTPException(
                    409, "The applicant must complete their personal profile"
                )
            previous_role = await current_role_code(db, owner_id)
            if previous_role not in {"USER", *COORDINATOR_ROLES}:
                raise HTTPException(
                    409,
                    "The applicant's current role cannot be changed through approval",
                )
            role_id = await db.scalar(select(Role.id).where(Role.code == "VOLUNTEER"))
            role = await get_role(db, role_id, for_update=True) if role_id else None
            if role is None or not role.is_active:
                raise HTTPException(503, "Volunteer role is unavailable")
            if exceeds(
                (
                    grant.permission.code
                    for grant in role.permissions
                    if grant.permission.is_active
                ),
                grants,
            ):
                raise HTTPException(403, "You can grant only permissions you hold")
            if previous_role == "USER":
                await assign_account_role(db, owner_id, role, assigned_by=reviewer.id)
                await emit(
                    db,
                    actor,
                    "user_role",
                    owner_id,
                    "ROLE_GRANTED",
                    recipient=owner_id,
                    data={"from": previous_role, "role": role.code},
                    recorder=capture,
                )
            user.volunteer_enrolled_at = now()
        row.status = decision.status
        row.reviewed_at = now()
        row.reviewed_by_user_id = actor.user_id
        row.review_comment = decision.comment
        await emit(
            db,
            actor,
            "volunteer_application",
            row.id,
            decision.status,
            recipient=owner_id,
            data={"from": "PENDING", "to": decision.status},
            recorder=capture,
        )
    return row


def application_summary(
    application: Application, user: User, profile: UserProfile | None
) -> ApplicationSummary:
    name = (
        " ".join(part for part in (profile.first_name, profile.last_name) if part)
        if profile
        else ""
    )
    return ApplicationSummary(
        id=application.id,
        user_id=user.id,
        name=name or user.username,
        email=user.email,
        status=application.status,
        submitted_at=application.submitted_at,
    )


async def application_detail(
    db: AsyncSession, settings: Settings, identifier: uuid.UUID
) -> ApplicationDetail:
    application, user, profile = found(
        (
            await db.execute(
                visible_applications()
                .add_columns(User, UserProfile)
                .outerjoin(UserProfile, UserProfile.user_id == User.id)
                .where(Application.id == identifier)
                .execution_options(populate_existing=True)
            )
        ).one_or_none(),
        "Volunteer application",
    )
    return ApplicationDetail(
        **application_summary(application, user, profile).model_dump(),
        reviewed_at=application.reviewed_at,
        review_comment=application.review_comment,
        profile_updated_at=profile.updated_at if profile else None,
        account_role=await current_role_code(db, user.id),
        eligibility=await calculate(
            db, settings, user.id, include_application=application.status == "PENDING"
        ),
    )


async def review_queue(
    db: AsyncSession, pagination: PaginationParams, status: ApplicationStatus
):
    applications, meta = await list_applications(db, pagination, status)
    accounts = {
        user.id: (user, profile)
        for user, profile in (
            await db.execute(
                select(User, UserProfile)
                .outerjoin(UserProfile, UserProfile.user_id == User.id)
                .where(
                    User.id.in_([application.user_id for application in applications]),
                    User.deleted_at.is_(None),
                )
            )
        ).all()
    }
    return {
        "data": [
            application_summary(row, *accounts[row.user_id])
            for row in applications
            if row.user_id in accounts
        ],
        "meta": meta,
    }
