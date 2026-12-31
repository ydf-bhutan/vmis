import hashlib
import json
from dataclasses import dataclass
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import String, cast
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.services.capability_access import (
    Capability,
    capability_available,
)
from app.modules.coordinators.services.scope import area_scope
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.organizations.models import Organization
from app.modules.reports.repositories import queries as queries_repo
from app.modules.reports.services import programme_analytics
from app.modules.reports.services.scope import report_scope
from app.modules.reports.services.yvia_evidence import programme_organizations
from app.modules.users.models import User


@dataclass(frozen=True)
class ReportAccess:
    actor: WorkflowActor
    scope: queries_repo.ReportScope

    async def digest(self, db: AsyncSession) -> str:
        if self.scope.role == "ADMIN":
            return "v1:admin"
        statement = programme_organizations(self.actor)
        organizations = sorted(
            set(
                await db.scalars(
                    statement.with_only_columns(cast(Organization.id, String))
                )
            )
        )
        areas = sorted(
            str(area) for area in await db.scalars(area_scope(self.actor.user_id))
        )
        scope = json.dumps([self.scope.role, organizations, areas])
        return "v1:" + hashlib.sha256(scope.encode()).hexdigest()


async def get_report_access(db: AsyncSession, user: User) -> ReportAccess | None:
    actor = await get_actor(user, db)
    if "reports.read" not in actor.permissions:
        return None
    try:
        return ReportAccess(actor, report_scope(actor))
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return None


async def get_vimo_report_access(db: AsyncSession, user: User) -> ReportAccess | None:
    access = await get_report_access(db, user)
    if access and await capability_available(
        db, Capability.REPORTING, access.actor.permissions
    ):
        return access
    return None


async def report_access_is_current(
    db: AsyncSession, user: User, digest: str, event_ids: set[UUID]
) -> bool:
    access = await get_vimo_report_access(db, user)
    if access is None or await access.digest(db) != digest:
        return False
    visible = await programme_analytics.visible_event_ids(db, access.actor, event_ids)
    return len(visible) == len(event_ids)
