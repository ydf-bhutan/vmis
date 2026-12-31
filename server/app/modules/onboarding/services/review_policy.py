import uuid
from typing import Any

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.modules.audit.services.capture import capture
from app.modules.onboarding.models.review_policy import ReviewPolicy
from app.modules.onboarding.schemas.review_policy import (
    ReviewPolicyRead,
    ReviewPolicyUpdate,
)
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation, now

FIELDS = {
    "review_destination": "onboarding_review_destination",
    "membership_requires_verification": "organization_membership_requires_verification",
    "consent_policy": "onboarding_consent_policy",
    "consent_age_threshold": "onboarding_consent_age_threshold",
    "allow_manual_coordinator_assignment": "onboarding_allow_manual_coordinator_assignment",
    "allow_public_registration": "onboarding_allow_public_registration",
    "allow_independent_volunteers": "onboarding_allow_independent_volunteers",
    "require_verified_email_for_applications": "onboarding_require_verified_email_for_applications",
    "area_can_review_organizations": "onboarding_area_can_review_organizations",
    "consent_fallback": "onboarding_consent_fallback",
}


def policy_response(row: ReviewPolicy | None, settings: Settings) -> ReviewPolicyRead:
    values: dict[str, Any] = {
        key: getattr(row, key)
        if row and getattr(row, key) is not None
        else "ADMIN"
        if row and key == "consent_fallback"
        else getattr(settings, setting)
        for key, setting in FIELDS.items()
    }
    return ReviewPolicyRead(
        **values,
        version=row.version if row else 0,
        updated_at=row.updated_at if row else None,
    )


async def read_policy(db: AsyncSession, settings: Settings) -> ReviewPolicyRead:
    return policy_response(
        await db.get(ReviewPolicy, 1, populate_existing=True), settings
    )


async def effective_settings(db: AsyncSession, settings: Settings) -> Settings:
    policy = await read_policy(db, settings)
    updates = {setting: getattr(policy, key) for key, setting in FIELDS.items()}
    return settings.model_copy(update=updates)


async def get_programme_settings(
    db: AsyncSession = Depends(get_db), settings: Settings = Depends(get_settings)
) -> Settings:
    return await effective_settings(db, settings)


async def update_policy(
    db: AsyncSession, actor: WorkflowActor, settings: Settings, data: ReviewPolicyUpdate
) -> ReviewPolicyRead:
    actor.require("onboarding.settings.update")
    async with mutation(db):
        # A unique singleton and optimistic version protect both first-save and concurrent edits.
        inserted = await db.scalar(
            insert(ReviewPolicy)
            .values(
                id=1,
                version=1,
                updated_by_user_id=actor.user_id,
                **(
                    {key: getattr(settings, setting) for key, setting in FIELDS.items()}
                    | {"consent_fallback": "ADMIN"}
                ),
            )
            .on_conflict_do_nothing()
            .returning(ReviewPolicy.id)
        )
        row = await db.scalar(
            select(ReviewPolicy)
            .where(ReviewPolicy.id == 1)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise HTTPException(409, "Settings changed; reload and try again")
        if data.version != (0 if inserted else row.version):
            raise HTTPException(409, "Settings changed; reload before saving")
        changed = [
            key
            for key in FIELDS
            if getattr(data, key) is not None
            and getattr(row, key) != getattr(data, key)
        ]
        previous = {key: getattr(row, key) for key in changed}
        for key in FIELDS:
            if getattr(data, key) is not None:
                setattr(row, key, getattr(data, key))
        row.version = 1 if inserted else row.version + 1
        row.updated_at = now()
        row.updated_by_user_id = actor.user_id
        await emit(
            db,
            actor,
            "onboarding_policy",
            uuid.UUID(int=1),
            "UPDATED",
            data={
                "changed_fields": changed,
                "before": previous,
                "after": {key: getattr(row, key) for key in changed},
            },
            audit_changes={"version": row.version},
            recorder=capture,
        )
        result = policy_response(row, settings)
    return result
