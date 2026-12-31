import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.services.scope import (
    area_descendants,
    area_scope,
    organization_scope,
)
from app.modules.events.models import Event, EventDzongkhag, EventOrganization
from app.modules.events.schemas import (
    EventCatalogItem,
    EventDraftInput,
    EventSubmissionPolicy,
)
from app.modules.locations.models.country import Country
from app.modules.locations.models.location import Location
from app.modules.locations.models.location_type import LocationType
from app.modules.organizations.models.organization import Organization
from app.modules.organizations.models.organization_type import OrganizationType


async def get_submission_policy(
    db: AsyncSession, actor_id: uuid.UUID
) -> EventSubmissionPolicy:
    from app.modules.permissions.repositories import get_user_permission_codes

    permissions = await get_user_permission_codes(db, actor_id)
    if "events.manage_all" in permissions:
        return EventSubmissionPolicy(submission_mode="DIRECT_PUBLISH")
    areas = (
        (
            await db.execute(
                select(Location.id, Location.name)
                .join(LocationType, LocationType.id == Location.location_type_id)
                .join(Country, Country.id == Location.country_id)
                .where(
                    Location.id.in_(area_scope(actor_id)),
                    Location.is_active.is_(True),
                    LocationType.code == "DZONGKHAG",
                    Country.is_bhutan.is_(True),
                )
                .order_by(Location.name, Location.id)
            )
        )
        .mappings()
        .all()
    )
    organizations = (
        (
            await db.execute(
                select(Organization.id, Organization.name)
                .join(
                    OrganizationType,
                    OrganizationType.id == Organization.organization_type_id,
                )
                .where(
                    Organization.status == "ACTIVE",
                    OrganizationType.is_active.is_(True),
                    Organization.id.in_(organization_scope(actor_id))
                    | Organization.location_id.in_(area_descendants(actor_id)),
                )
                .order_by(Organization.name, Organization.id)
            )
        )
        .mappings()
        .all()
    )
    if not areas and not organizations:
        raise HTTPException(403, "An active coordinator assignment is required")
    return EventSubmissionPolicy(
        submission_mode="APPROVAL_REQUIRED" if areas else "DIRECT_PUBLISH",
        organizations=[EventCatalogItem.model_validate(row) for row in organizations],
        dzongkhags=[EventCatalogItem.model_validate(row) for row in areas],
        restricted=True,
    )


def _assigned_event_audience(
    policy: EventSubmissionPolicy,
    organization_ids: list[uuid.UUID],
    dzongkhag_ids: list[uuid.UUID],
) -> tuple[list[uuid.UUID], list[uuid.UUID]]:
    organizations = [row.id for row in policy.organizations]
    dzongkhags = [row.id for row in policy.dzongkhags]
    selected_organizations = [
        item for item in organizations if item in organization_ids
    ]
    selected_dzongkhags = [item for item in dzongkhags if item in dzongkhag_ids]
    if selected_organizations or selected_dzongkhags:
        return selected_organizations, selected_dzongkhags
    if len(organizations) == 1 and not dzongkhags:
        return organizations, dzongkhags
    if len(dzongkhags) == 1:
        return [], dzongkhags
    return [], []


def apply_audience_policy(
    data: EventDraftInput, policy: EventSubmissionPolicy
) -> EventDraftInput:
    if not policy.restricted:
        return data
    if policy.dzongkhags:
        if data.visibility_scope == "ALL_VOLUNTEERS":
            organizations, dzongkhags = [], [row.id for row in policy.dzongkhags]
        else:
            allowed_organizations = {row.id for row in policy.organizations}
            organizations = [
                item for item in data.organization_ids if item in allowed_organizations
            ]
            # "All volunteers" is stored as the coordinator's own Dzongkhags, so
            # saving the event again or approving its changes must accept that.
            allowed_dzongkhags = {row.id for row in policy.dzongkhags}
            dzongkhags = (
                []
                if data.organization_ids
                else [item for item in data.dzongkhag_ids if item in allowed_dzongkhags]
            )
    else:
        organizations, dzongkhags = _assigned_event_audience(
            policy, data.organization_ids, data.dzongkhag_ids
        )
    if not organizations and not dzongkhags:
        raise HTTPException(422, "Select at least one assigned event audience")
    return data.model_copy(
        update={
            "visibility_scope": "RESTRICTED",
            "organization_ids": organizations,
            "dzongkhag_ids": dzongkhags,
            "audience_user_ids": [],
        }
    )


def set_publication_scope(event: Event, policy: EventSubmissionPolicy) -> None:
    if policy.restricted:
        organizations, dzongkhags = _assigned_event_audience(
            policy,
            [link.organization_id for link in event.organization_links],
            [link.dzongkhag_id for link in event.dzongkhag_links],
        )
        event.visibility_scope = "RESTRICTED"
        event.organization_links = [
            EventOrganization(organization_id=item) for item in organizations
        ]
        event.dzongkhag_links = [
            EventDzongkhag(dzongkhag_id=item) for item in dzongkhags
        ]
        event.audience_user_links = []
