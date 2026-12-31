"""Small persisted policies; submissions snapshot a shared-locked version."""

import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation, now
from app.modules.portfolio_records.models import PortfolioReviewPolicy
from app.modules.portfolio_records.schemas.portfolio_record import (
    RecordKind,
    ReviewPolicies,
    ReviewPoliciesUpdate,
    ReviewPolicyRead,
    ReviewPolicyValues,
)

COORDINATOR_ROLES = {
    "CLUSTER_COORDINATOR",
    "DZONGKHAG_COORDINATOR",
}


async def submission_policy(
    db: AsyncSession, kind: RecordKind, *, lock: bool = False
) -> PortfolioReviewPolicy:
    statement = select(PortfolioReviewPolicy).where(PortfolioReviewPolicy.kind == kind)
    if lock:
        statement = statement.with_for_update(read=True)
    row = await db.scalar(statement.execution_options(populate_existing=True))
    if row is None:
        raise HTTPException(
            503, "Verification settings are unavailable. Please try again later."
        )
    return row


def effective_destination(actor: WorkflowActor, policy: PortfolioReviewPolicy) -> str:
    return (
        "ADMIN"
        if actor.roles.intersection(COORDINATOR_ROLES)
        else policy.review_destination
    )


async def read(
    db: AsyncSession, *, actor: WorkflowActor | None = None
) -> ReviewPolicies:
    rows = list(
        await db.scalars(
            select(PortfolioReviewPolicy).order_by(PortfolioReviewPolicy.kind)
        )
    )
    if {r.kind for r in rows} != {"SKILL", "ACHIEVEMENT"}:
        raise HTTPException(
            503, "Verification settings are unavailable. Please try again later."
        )
    return ReviewPolicies(
        policies=[
            ReviewPolicyRead.model_validate(r).model_copy(
                update={"review_destination": effective_destination(actor, r)}
                if actor
                else {}
            )
            for r in rows
        ]
    )


async def update(
    db: AsyncSession, actor: WorkflowActor, data: ReviewPoliciesUpdate
) -> ReviewPolicies:
    actor.require("portfolio_records.settings.update")
    async with mutation(db):
        # One stable lock order, atomic changes to both kinds, no per-submission scans.
        rows = list(
            await db.scalars(
                select(PortfolioReviewPolicy)
                .order_by(PortfolioReviewPolicy.kind)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        )
        requested: dict[str, ReviewPolicyValues] = {p.kind: p for p in data.policies}
        if len(rows) != 2 or any(
            row.version != requested[row.kind].version for row in rows
        ):
            raise HTTPException(
                409,
                "Verification settings changed. Reload the latest settings before saving.",
            )
        for row in rows:
            values = requested[row.kind]
            changed = [
                field
                for field in ("verification_required", "review_destination")
                if getattr(row, field) != getattr(values, field)
            ]
            if not changed:
                continue
            before = {field: getattr(row, field) for field in changed}
            for field in changed:
                setattr(row, field, getattr(values, field))
            row.version += 1
            row.updated_at = now()
            row.updated_by_user_id = actor.user_id
            await emit(
                db,
                actor,
                "portfolio_review_policy",
                uuid.UUID(int=1 if row.kind == "SKILL" else 2),
                "UPDATED",
                data={
                    "kind": row.kind,
                    "version": row.version,
                    "before": before,
                    "after": {field: getattr(row, field) for field in changed},
                },
                target={"name": f"{row.kind.capitalize()} review settings"},
                recorder=capture,
            )
        result = await read(db)
    return result
