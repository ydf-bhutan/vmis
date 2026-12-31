"""Public, aggregate Bhutan network counts for the landing map."""

import uuid
from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.coordinators.models.area_assignment import (
    AdministrativeAreaCoordinatorAssignment,
)
from app.modules.coordinators.models.organization_assignment import (
    OrganizationCoordinatorAssignment,
)
from app.modules.events.models.audience import EventDzongkhag
from app.modules.events.models.event import Event
from app.modules.locations.bhutan import BHUTAN_TYPE_CODES
from app.modules.locations.models.country import Country
from app.modules.locations.models.location import Location
from app.modules.locations.models.location_type import LocationType
from app.modules.locations.schemas.network import (
    ChiwogNetwork,
    DemkhongNetwork,
    DzongkhagNetwork,
    DzongkhagNetworkDetail,
    GewogNetwork,
    NetworkCounts,
    NetworkOverview,
    ThromdeNetwork,
)
from app.modules.organizations.models.organization import Organization
from app.modules.organizations.models.organization_type import OrganizationType
from app.modules.users.models.enums import GenderCode, UserStatus
from app.modules.users.models.user import User
from app.modules.users.models.user_profile import UserProfile


@dataclass(frozen=True)
class Area:
    id: uuid.UUID
    parent_id: uuid.UUID | None
    name: str
    type_code: str


async def overview(
    db: AsyncSession,
) -> tuple[NetworkOverview, dict[uuid.UUID, DzongkhagNetworkDetail]]:
    country_id = await db.scalar(select(Country.id).where(Country.is_bhutan.is_(True)))
    if country_id is None:
        return NetworkOverview(national=NetworkCounts(), dzongkhags=[]), {}

    area_rows = await db.execute(
        select(
            Location.id,
            Location.parent_id,
            Location.name,
            LocationType.code,
        )
        .join(LocationType, LocationType.id == Location.location_type_id)
        .where(
            Location.country_id == country_id,
            Location.is_active.is_(True),
            LocationType.code.in_(tuple(BHUTAN_TYPE_CODES)),
        )
    )
    areas = {row.id: Area(row.id, row.parent_id, row.name, row[3]) for row in area_rows}
    districts = {
        area.id: area for area in areas.values() if area.type_code == "DZONGKHAG"
    }

    def ancestors(area_id: uuid.UUID | None) -> list[Area]:
        lineage: list[Area] = []
        seen: set[uuid.UUID] = set()
        while area_id is not None and area_id in areas and area_id not in seen:
            seen.add(area_id)
            area = areas[area_id]
            lineage.append(area)
            area_id = area.parent_id
        return lineage

    def district_id(area_id: uuid.UUID | None) -> uuid.UUID | None:
        return next(
            (area.id for area in ancestors(area_id) if area.id in districts), None
        )

    national = NetworkCounts()
    district_counts = {area_id: NetworkCounts() for area_id in districts}
    volunteers_by_area: dict[uuid.UUID, int] = defaultdict(int)

    volunteer_rows = await db.execute(
        select(
            UserProfile.location_id,
            UserProfile.gender,
            func.count(UserProfile.programme_id),
        )
        .join(User, User.id == UserProfile.user_id)
        .where(
            UserProfile.programme_id.is_not(None),
            UserProfile.country_id == country_id,
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
        .group_by(UserProfile.location_id, UserProfile.gender)
    )
    for location_id, gender, count in volunteer_rows:
        national.volunteers += count
        if gender == GenderCode.MALE:
            national.male_volunteers += count
        elif gender == GenderCode.FEMALE:
            national.female_volunteers += count
        for area in ancestors(location_id):
            volunteers_by_area[area.id] += count
        mapped_district = district_id(location_id)
        if mapped_district is not None:
            district_count = district_counts[mapped_district]
            district_count.volunteers += count
            if gender == GenderCode.MALE:
                district_count.male_volunteers += count
            elif gender == GenderCode.FEMALE:
                district_count.female_volunteers += count

    organization_rows = await db.execute(
        select(
            Organization.location_id,
            OrganizationType.code,
            func.count(Organization.id),
        )
        .join(
            OrganizationType,
            OrganizationType.id == Organization.organization_type_id,
        )
        .where(Organization.country_id == country_id, Organization.status == "ACTIVE")
        .group_by(Organization.location_id, OrganizationType.code)
    )
    for location_id, type_code, count in organization_rows:
        national.organizations += count
        if type_code == "SCHOOL":
            national.schools += count
        mapped_district = district_id(location_id)
        if mapped_district is not None:
            district_count = district_counts[mapped_district]
            district_count.organizations += count
            if type_code == "SCHOOL":
                district_count.schools += count

    cluster_rows = await db.execute(
        select(Organization.id, Organization.location_id)
        .distinct()
        .join(
            OrganizationCoordinatorAssignment,
            OrganizationCoordinatorAssignment.organization_id == Organization.id,
        )
        .join(User, User.id == OrganizationCoordinatorAssignment.user_id)
        .where(
            Organization.country_id == country_id,
            Organization.status == "ACTIVE",
            OrganizationCoordinatorAssignment.is_active.is_(True),
            OrganizationCoordinatorAssignment.ended_at.is_(None),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
    )
    for _, location_id in cluster_rows:
        national.clusters += 1
        mapped_district = district_id(location_id)
        if mapped_district is not None:
            district_counts[mapped_district].clusters += 1

    coordinator_ids: set[uuid.UUID] = set()
    coordinator_ids_by_district: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    org_coordinator_rows = await db.execute(
        select(
            OrganizationCoordinatorAssignment.user_id,
            Organization.location_id,
        )
        .join(
            Organization,
            Organization.id == OrganizationCoordinatorAssignment.organization_id,
        )
        .join(User, User.id == OrganizationCoordinatorAssignment.user_id)
        .where(
            Organization.country_id == country_id,
            Organization.status == "ACTIVE",
            OrganizationCoordinatorAssignment.is_active.is_(True),
            OrganizationCoordinatorAssignment.ended_at.is_(None),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
    )
    for user_id, location_id in org_coordinator_rows:
        coordinator_ids.add(user_id)
        mapped_district = district_id(location_id)
        if mapped_district is not None:
            coordinator_ids_by_district[mapped_district].add(user_id)

    area_coordinator_rows = await db.execute(
        select(
            AdministrativeAreaCoordinatorAssignment.user_id,
            AdministrativeAreaCoordinatorAssignment.administrative_area_id,
        )
        .join(
            Location,
            Location.id
            == AdministrativeAreaCoordinatorAssignment.administrative_area_id,
        )
        .join(User, User.id == AdministrativeAreaCoordinatorAssignment.user_id)
        .where(
            Location.country_id == country_id,
            AdministrativeAreaCoordinatorAssignment.is_active.is_(True),
            AdministrativeAreaCoordinatorAssignment.ended_at.is_(None),
            User.status == UserStatus.ACTIVE,
            User.deleted_at.is_(None),
        )
    )
    for user_id, location_id in area_coordinator_rows:
        coordinator_ids.add(user_id)
        mapped_district = district_id(location_id)
        if mapped_district is not None:
            coordinator_ids_by_district[mapped_district].add(user_id)
    national.coordinators = len(coordinator_ids)
    for area_id, user_ids in coordinator_ids_by_district.items():
        district_counts[area_id].coordinators = len(user_ids)

    published_statuses = ("OPEN", "COMPLETED")
    national.events = (
        await db.scalar(
            select(func.count(Event.id)).where(
                Event.status.in_(published_statuses),
                Event.published_at.is_not(None),
                Event.visibility_scope == "ALL_VOLUNTEERS",
            )
        )
        or 0
    )
    event_rows = await db.execute(
        select(EventDzongkhag.dzongkhag_id, func.count(distinct(Event.id)))
        .join(Event, Event.id == EventDzongkhag.event_id)
        .where(
            Event.status.in_(published_statuses),
            Event.published_at.is_not(None),
        )
        .group_by(EventDzongkhag.dzongkhag_id)
    )
    for area_id, count in event_rows:
        if area_id in district_counts:
            district_counts[area_id].events = count

    def children(parent_id: uuid.UUID, type_code: str) -> list[Area]:
        return sorted(
            (
                area
                for area in areas.values()
                if area.parent_id == parent_id and area.type_code == type_code
            ),
            key=lambda area: area.name,
        )

    details: dict[uuid.UUID, DzongkhagNetworkDetail] = {}
    for district in sorted(districts.values(), key=lambda area: area.name):
        gewogs = sorted(
            (
                area
                for area in areas.values()
                if area.parent_id == district.id and area.type_code == "GEWOG"
            ),
            key=lambda area: area.name,
        )
        gewog_details: list[GewogNetwork] = []
        for gewog in gewogs:
            chiwogs = sorted(
                (
                    area
                    for area in areas.values()
                    if area.parent_id == gewog.id and area.type_code == "CHIWOG"
                ),
                key=lambda area: area.name,
            )
            gewog_details.append(
                GewogNetwork(
                    id=gewog.id,
                    name=gewog.name,
                    volunteers=volunteers_by_area[gewog.id],
                    chiwog_count=len(chiwogs),
                    chiwogs=[
                        ChiwogNetwork(
                            id=chiwog.id,
                            name=chiwog.name,
                            volunteers=volunteers_by_area[chiwog.id],
                        )
                        for chiwog in chiwogs
                    ],
                )
            )
        thromde_details = [
            ThromdeNetwork(
                id=thromde.id,
                name=thromde.name,
                volunteers=volunteers_by_area[thromde.id],
                demkhong_count=len(demkhongs),
                demkhongs=[
                    DemkhongNetwork(
                        id=demkhong.id,
                        name=demkhong.name,
                        volunteers=volunteers_by_area[demkhong.id],
                    )
                    for demkhong in demkhongs
                ],
            )
            for thromde in children(district.id, "THROMDE")
            for demkhongs in [children(thromde.id, "DEMKHONG")]
        ]
        details[district.id] = DzongkhagNetworkDetail(
            id=district.id,
            name=district.name,
            counts=district_counts[district.id],
            gewog_count=len(gewogs),
            chiwog_count=sum(gewog.chiwog_count for gewog in gewog_details),
            thromde_count=len(thromde_details),
            demkhong_count=sum(row.demkhong_count for row in thromde_details),
            gewogs=gewog_details,
            thromdes=thromde_details,
        )

    return (
        NetworkOverview(
            national=national,
            dzongkhags=[
                DzongkhagNetwork.model_validate(
                    detail.model_dump(exclude={"gewogs", "thromdes"})
                )
                for detail in details.values()
            ],
        ),
        details,
    )
