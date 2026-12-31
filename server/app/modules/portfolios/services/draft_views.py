"""A person's own profile draft."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.files.models import File
from app.modules.onboarding.services.common import WorkflowActor
from app.modules.portfolios.models import ProfileSetupDraft as Draft
from app.modules.portfolios.schemas.drafts import ProfileDraftData, ProfileDraftRead
from app.modules.qualifications.models.qualification import Qualification
from app.modules.users.models import UserProfile


async def own(
    db: AsyncSession, actor: WorkflowActor, *, lock: bool = False
) -> Draft | None:
    actor.require("profile.read")
    statement = select(Draft).where(Draft.user_id == actor.user_id)
    return await db.scalar(statement.with_for_update() if lock else statement)


async def detail(db: AsyncSession, row: Draft) -> ProfileDraftRead:
    raw_data = dict(row.data)
    raw_personal = dict(raw_data.get("personal", {}))
    if "nationalityCountryId" not in raw_personal:
        identity = await db.get(UserProfile, row.user_id)
        raw_personal["nationalityCountryId"] = (
            str(identity.nationality_country_id)
            if identity and identity.nationality_country_id
            else ""
        )
        raw_personal["cidStatus"] = (
            identity.cid_status if identity and identity.cid_status else ""
        )
        raw_data["personal"] = raw_personal
    if "cid" not in raw_personal:
        profile = await db.get(UserProfile, row.user_id)
        raw_personal["cid"] = profile.cid if profile and profile.cid else ""
        raw_data["personal"] = raw_personal
    if "highestQualificationId" not in raw_personal:
        existing = (
            await db.execute(
                select(UserProfile.qualification_id, Qualification.name)
                .outerjoin(
                    Qualification,
                    Qualification.id == UserProfile.qualification_id,
                )
                .where(UserProfile.user_id == row.user_id)
            )
        ).first()
        raw_personal["highestQualificationId"] = (
            str(existing.qualification_id)
            if existing and existing.qualification_id
            else ""
        )
        raw_personal["highestQualificationName"] = (
            existing.name if existing and existing.name else ""
        )
        raw_data["personal"] = raw_personal
    draft_data = ProfileDraftData.model_validate(raw_data)
    logo = (
        await db.get(File, row.organization_logo_file_id)
        if row.organization_logo_file_id
        else None
    )
    file = (
        await db.get(File, row.supporting_file_id) if row.supporting_file_id else None
    )
    consent_file = (
        await db.get(File, row.consent_file_id) if row.consent_file_id else None
    )
    return ProfileDraftRead.model_validate(row).model_copy(
        update={
            "data": draft_data,
            "supporting_file_name": file.original_filename if file else None,
            "supporting_file_purpose": file.purpose if file else None,
            "organization_logo_file_name": logo.original_filename if logo else None,
            "consent_file_name": consent_file.original_filename
            if consent_file
            else None,
        }
    )


async def audit(
    db: AsyncSession, actor: WorkflowActor, row: Draft, action: str
) -> None:
    await capture(
        db,
        actor_user_id=actor.user_id,
        actor_roles=actor.roles,
        entity_type="profile_setup_draft",
        entity_id=row.id,
        action=action,
        changes={"version": row.version, "step": row.step},
    )


def identifier(value: str, label: str) -> uuid.UUID | None:
    if not value:
        return None
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(422, f"Choose a valid {label}") from None
