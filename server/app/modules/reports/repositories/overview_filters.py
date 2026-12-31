"""Filter choices in the reports overview."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories.queries import fetch_all


async def load_org_options(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    org_options = await fetch_all(
        db,
        """SELECT o.id,o.name label FROM organizations o WHERE o.status='ACTIVE' AND (:scope_role='ADMIN' OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (SELECT 1 FROM organization_coordinator_assignments a WHERE a.organization_id=o.id AND a.user_id=:scope_user_id AND a.is_active)) OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (SELECT 1 FROM event_organizations eo JOIN event_reporting_dzongkhags ed ON ed.event_id=eo.event_id JOIN administrative_area_coordinator_assignments a ON a.administrative_area_id=ed.dzongkhag_id WHERE eo.organization_id=o.id AND a.user_id=:scope_user_id AND a.is_active))) ORDER BY o.name""",
        params,
    )
    return org_options


async def load_dz_options(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    dz_options = await fetch_all(
        db,
        """SELECT l.id,l.name label FROM locations l JOIN location_types lt ON lt.id=l.location_type_id WHERE lt.code='DZONGKHAG' AND l.is_active AND (:scope_role='ADMIN' OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (SELECT 1 FROM administrative_area_coordinator_assignments a WHERE a.administrative_area_id=l.id AND a.user_id=:scope_user_id AND a.is_active)) OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (SELECT 1 FROM events e JOIN event_reporting_dzongkhags ed ON ed.event_id=e.id JOIN event_organizations eo ON eo.event_id=e.id JOIN organization_coordinator_assignments a ON a.organization_id=eo.organization_id WHERE ed.dzongkhag_id=l.id AND a.user_id=:scope_user_id AND a.is_active))) ORDER BY l.sort_order,l.name""",
        params,
    )
    return dz_options


async def load_event_type_options(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    event_type_options = await fetch_all(
        db,
        "SELECT id,name label FROM event_types WHERE is_active ORDER BY name",
        params,
    )
    return event_type_options


async def load_organization_type_options(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    organization_type_options = await fetch_all(
        db,
        "SELECT id,name label FROM organization_types WHERE is_active ORDER BY name",
        params,
    )
    return organization_type_options
