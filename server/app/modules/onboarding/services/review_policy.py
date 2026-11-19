import uuid

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.db.session import get_db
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
}


async def read_policy(db: AsyncSession, settings: Settings) -> ReviewPolicyRead:
    row = await db.get(ReviewPolicy, 1, populate_existing=True)
    return ReviewPolicyRead(
        **{
            key: getattr(row, key)
            if row and getattr(row, key) is not None
            else getattr(settings, setting)
            for key, setting in FIELDS.items()
        },
        version=row.version if row else 0,
        updated_at=row.updated_at if row else None,
    )


async def effective_settings(db: AsyncSession, settings: Settings) -> Settings:
    policy = await read_policy(db, settings)
    updates = {setting: getattr(policy, key) for key, setting in FIELDS.items()}
    # A saved runtime policy explicitly selects organization coordinators/admins.
    # Keep the legacy area fallback only until administrators configure this policy.
    if policy.version:
        updates["onboarding_consent_fallback"] = "ADMIN"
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
                **{key: getattr(settings, setting) for key, setting in FIELDS.items()},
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
            data={"changed_fields": changed},
        )
        result = ReviewPolicyRead(
            **{
                key: getattr(row, key)
                if getattr(row, key) is not None
                else getattr(settings, setting)
                for key, setting in FIELDS.items()
            },
            version=row.version,
            updated_at=row.updated_at,
        )
    return result
