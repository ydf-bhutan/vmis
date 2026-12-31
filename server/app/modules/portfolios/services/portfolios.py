"""Portfolio views and edits; callers authorize access to other people first."""

import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import OrganizationCoordinatorAssignment as OCA
from app.modules.coordinators.repositories.eligibility import effective_account_roles
from app.modules.events.models import Event, EventRegistration
from app.modules.locations.models import Country, Location, LocationType
from app.modules.locations.repositories.location_repository import ancestors
from app.modules.onboarding.services.common import WorkflowActor, found, mutation, now
from app.modules.organizations.models import (
    Organization,
    OrganizationMembership,
    OrganizationRegistrationRequest,
)
from app.modules.portfolio_records.models import AchievementCategory, PortfolioRecord
from app.modules.portfolio_records.schemas.portfolio_record import ApprovedRecord
from app.modules.portfolios.schemas.portfolio import (
    ManagedPortfolioUpdate,
    PortfolioAssignmentRead,
    PortfolioCompleteInput,
    PortfolioRead,
    PortfolioVolunteerHours,
    ProfileOrganizationSetup,
)
from app.modules.roles.models import Role
from app.modules.service_hours.models import ServiceHourRecord
from app.modules.service_hours.services.admin_credit import counts_toward_hours
from app.modules.service_hours.services.coordinator_credit import (
    coordinator_totals,
    has_coordinator_contributions,
)
from app.modules.users.models import User, UserProfile
from app.modules.users.schemas.account import (
    AccountCountry,
    AccountLocation,
    AccountMembership,
)
from app.modules.users.schemas.management import UserRoleRead
from app.modules.users.services.identity import current_identity
from app.modules.volunteers.repositories.profiles import profile_with_programme
from app.modules.volunteers.schemas.profile import (
    OwnPersonalProfileResponse,
    PersonalProfileUpdate,
    VolunteerProfileResponse,
)
from app.modules.volunteers.services.eligibility import calculate
from app.modules.volunteers.services.profiles import (
    apply_personal_update,
    apply_programme_update,
)


async def complete_portfolio(
    db: AsyncSession,
    actor: WorkflowActor,
    data: PortfolioCompleteInput,
    settings: Settings,
) -> PortfolioRead:
    actor.require("profile.read")
    actor.require("profile.update")
    async with mutation(db):
        await apply_personal_update(
            db,
            actor,
            PersonalProfileUpdate(**data.personal.model_dump(exclude_unset=True)),
        )
        if data.participation is not None:
            await apply_programme_update(db, actor, data.participation)
        await db.flush()
        user = found(await db.get(User, actor.user_id), "User")
        result = await portfolio_view(db, user, actor, settings)
    return result


async def update_managed_portfolio(
    db: AsyncSession,
    actor: WorkflowActor,
    user_id: uuid.UUID,
    data: ManagedPortfolioUpdate,
    settings: Settings,
) -> PortfolioRead:
    """Save an authorized administrator's edits to one person's profile."""
    async with mutation(db):
        if data.personal is not None and data.personal.model_fields_set:
            await apply_personal_update(
                db,
                actor,
                PersonalProfileUpdate(**data.personal.model_dump(exclude_unset=True)),
                target_id=user_id,
            )
        if data.participation is not None and data.participation.model_fields_set:
            await apply_programme_update(
                db, actor, data.participation, target_id=user_id
            )
        await db.flush()
        user = found(await db.get(User, user_id), "User")
        result = await portfolio_view(db, user, actor, settings)
    return result


async def load_volunteer_hours(
    db: AsyncSession,
    user: User,
    actor: WorkflowActor,
) -> PortfolioVolunteerHours | None:
    volunteer_hours = None
    if actor.user_id != user.id and "hours.read_others" in actor.permissions:
        totals = (
            await db.execute(
                select(
                    func.coalesce(
                        func.sum(ServiceHourRecord.hours).filter(
                            ServiceHourRecord.status == "VERIFIED"
                        ),
                        0,
                    ),
                    func.coalesce(
                        func.sum(ServiceHourRecord.hours).filter(
                            ServiceHourRecord.status == "PENDING"
                        ),
                        0,
                    ),
                )
                .join(Event, Event.id == ServiceHourRecord.event_id)
                .where(
                    ServiceHourRecord.volunteer_user_id == user.id,
                    counts_toward_hours(user.id, Event.start_at),
                )
            )
        ).one()
        pending_attendance = await db.scalar(
            select(func.coalesce(func.sum(Event.service_hours), 0))
            .select_from(EventRegistration)
            .join(Event, Event.id == EventRegistration.event_id)
            .outerjoin(
                ServiceHourRecord,
                ServiceHourRecord.registration_id == EventRegistration.id,
            )
            .where(
                EventRegistration.volunteer_user_id == user.id,
                EventRegistration.status == "REGISTERED",
                EventRegistration.attendance_status.in_(("PRESENT", "NOT_MARKED")),
                EventRegistration.check_in_at.is_not(None),
                EventRegistration.check_out_at.is_(None),
                Event.status.in_(("OPEN", "FULL", "COMPLETED", "ARCHIVED")),
                Event.end_at <= now(),
                Event.service_hours.is_not(None),
                ServiceHourRecord.id.is_(None),
                counts_toward_hours(user.id, Event.start_at),
            )
        )
        coordinator_hours, combined_hours = await coordinator_totals(
            db, user.id, Decimal(totals[0])
        )
        volunteer_hours = PortfolioVolunteerHours(
            coordinator=coordinator_hours,
            combined=combined_hours,
            verified=Decimal(totals[0]),
            pending=Decimal(totals[1]) + Decimal(pending_attendance or 0),
        )
    return volunteer_hours


async def load_location_path(
    db: AsyncSession,
    country: Country | None,
    profile: UserProfile | None,
) -> tuple[Country | None, list[dict[str, object]]]:
    path = []
    if profile and profile.location_id:
        nodes = await ancestors(db, profile.location_id)
        types = {
            row.id: row
            for row in (
                await db.scalars(
                    select(LocationType).where(
                        LocationType.id.in_({node.location_type_id for node in nodes})
                    )
                )
            ).all()
        }
        path = [
            {
                "id": node.id,
                "name": node.name,
                "type_code": types[node.location_type_id].code,
                "type_name": types[node.location_type_id].name,
            }
            for node in nodes
        ]
        if country is None and nodes:
            country = await db.get(Country, nodes[0].country_id)
    return country, path


async def load_membership(
    db: AsyncSession,
    user: User,
) -> RowMapping | None:
    membership = (
        (
            await db.execute(
                select(
                    OrganizationMembership.organization_id,
                    Organization.name.label("organization_name"),
                    OrganizationMembership.status,
                )
                .join(
                    Organization,
                    Organization.id == OrganizationMembership.organization_id,
                )
                .where(
                    OrganizationMembership.user_id == user.id,
                    OrganizationMembership.status.in_(
                        ["ACTIVE", "PENDING", "REVISION_REQUIRED"]
                    ),
                )
                .order_by(
                    (OrganizationMembership.status == "ACTIVE").desc(),
                    OrganizationMembership.is_primary.desc(),
                    OrganizationMembership.created_at.desc(),
                    OrganizationMembership.id,
                )
                .limit(1)
            )
        )
        .mappings()
        .first()
    )
    return membership


async def load_pending_request(
    db: AsyncSession,
    user: User,
) -> OrganizationRegistrationRequest | None:
    pending_request = await db.scalar(
        select(OrganizationRegistrationRequest)
        .where(
            OrganizationRegistrationRequest.applicant_user_id == user.id,
            OrganizationRegistrationRequest.status == "PENDING",
            OrganizationRegistrationRequest.approved_organization_id.is_(None),
        )
        .order_by(
            OrganizationRegistrationRequest.submitted_at.desc(),
            OrganizationRegistrationRequest.id,
        )
        .limit(1)
    )
    return pending_request


async def load_approved_records(
    db: AsyncSession,
    user: User,
) -> list[ApprovedRecord]:
    approved = (
        await db.execute(
            select(PortfolioRecord, AchievementCategory.name)
            .outerjoin(
                AchievementCategory,
                AchievementCategory.id == PortfolioRecord.category_id,
            )
            .where(
                PortfolioRecord.user_id == user.id,
                PortfolioRecord.status.in_(["APPROVED", "PUBLISHED"]),
            )
            .order_by(
                PortfolioRecord.achieved_on.desc().nullslast(), PortfolioRecord.id
            )
        )
    ).all()
    visible_records = [
        ApprovedRecord(
            id=r.id,
            kind=r.kind,
            title=r.title,
            category_name=category,
            description=r.description if r.kind == "ACHIEVEMENT" else None,
            issuer=r.issuer,
            achieved_on=r.achieved_on,
            is_verified=r.status == "APPROVED",
        )
        for r, category in approved
    ]
    return visible_records


async def portfolio_view(
    db: AsyncSession, user: User, actor: WorkflowActor, settings: Settings
) -> PortfolioRead:
    volunteer_hours = await load_volunteer_hours(db, user, actor)
    profile = await profile_with_programme(db, user.id)
    roles = (
        (
            await db.execute(
                effective_account_roles(
                    user.id, now(), Role.id, Role.code, Role.name
                ).order_by(Role.name)
            )
        )
        .mappings()
        .all()
    )
    country = (
        await db.get(Country, profile.country_id)
        if profile and profile.country_id
        else None
    )
    country, path = await load_location_path(db, country, profile)
    membership = await load_membership(db, user)
    orgs = await db.execute(
        select(OCA, Organization.name)
        .outerjoin(Organization, Organization.id == OCA.organization_id)
        .where(OCA.user_id == user.id)
        .order_by(OCA.started_at.desc(), OCA.id)
        .limit(50)
    )
    areas = await db.execute(
        select(ACA, Location.name)
        .outerjoin(Location, Location.id == ACA.administrative_area_id)
        .where(ACA.user_id == user.id)
        .order_by(ACA.started_at.desc(), ACA.id)
        .limit(50)
    )
    instant = now()
    pending_request = await load_pending_request(db, user)

    def assignment(row, name):
        return PortfolioAssignmentRead.model_validate(
            {
                **{
                    key: getattr(row, key, None)
                    for key in PortfolioAssignmentRead.model_fields
                    if key not in {"scope_name", "is_current"}
                },
                "scope_name": name or "Unavailable scope",
                "is_current": row.is_active
                and row.started_at <= instant
                and (row.ended_at is None or row.ended_at > instant),
            }
        )

    # Your own entries are part of your profile only while your role may keep them.
    visible_records = (
        []
        if actor.user_id == user.id
        and "portfolio_records.manage_own" not in actor.permissions
        else await load_approved_records(db, user)
    )
    return PortfolioRead(
        volunteer_hours=volunteer_hours,
        has_coordinator_contributions=(
            actor.user_id == user.id
            and "hours.read" in actor.permissions
            and await has_coordinator_contributions(db, user.id)
        ),
        approved_records=[r for r in visible_records if r.is_verified],
        profile_records=visible_records,
        account=current_identity(
            user,
            profile,
            set(actor.permissions) if actor.user_id == user.id else set(),
        ),
        roles=[UserRoleRead.model_validate(role) for role in roles],
        profile=OwnPersonalProfileResponse.model_validate(profile) if profile else None,
        participation=VolunteerProfileResponse.model_validate(profile)
        if profile and profile.programme_id is not None
        else None,
        country=AccountCountry.model_validate(country) if country else None,
        location_path=[AccountLocation.model_validate(node) for node in path],
        membership=AccountMembership.model_validate(membership) if membership else None,
        organization_setup=ProfileOrganizationSetup(
            complete=True,
            required=False,
            pending_request_id=pending_request.id if pending_request else None,
            pending_request_name=pending_request.organization_name
            if pending_request
            else None,
        ),
        eligibility=await calculate(
            db, settings, user.id, include_application=actor.user_id == user.id
        ),
        organization_assignments=[assignment(row, name) for row, name in orgs],
        administrative_area_assignments=[assignment(row, name) for row, name in areas],
    )
