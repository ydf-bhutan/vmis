from sqlalchemy import DateTime, Numeric, cast, exists, func, or_, select, true

from app.modules.coordinators.models import (
    AdministrativeAreaCoordinatorAssignment as ACA,
)
from app.modules.coordinators.models import (
    OrganizationCoordinatorAssignment as OCA,
)
from app.modules.coordinators.services.scope import (
    authorized_volunteers,
    live_assignment,
    role_exists,
)
from app.modules.locations.models import Location
from app.modules.portfolio_records.models import PortfolioRecord
from app.modules.service_hours.models import (
    CoordinatorServiceContribution,
    ServiceHourRecord,
)
from app.modules.users.models import User, UserProfile
from app.modules.users.models.enums import UserStatus
from app.shared import paginate_statement

from .models import VolunteerShortlist as Shortlist
from .models import VolunteerShortlistMember as Member
from .schemas import CandidateRead, ShortlistRead


def candidates(actor, kind="volunteer", assignment_type=None):
    if kind == "coordinator":
        actor.require("coordinators.assignments.read")
        organization = exists(
            select(OCA.id).where(OCA.user_id == User.id, live_assignment(OCA))
        ) & role_exists(User.id, "CLUSTER_COORDINATOR")
        area = exists(
            select(ACA.id).where(ACA.user_id == User.id, live_assignment(ACA))
        ) & role_exists(User.id, "DZONGKHAG_COORDINATOR")
        assignments = {"ORGANIZATION": organization, "ADMINISTRATIVE_AREA": area}
        return select(User).where(
            User.deleted_at.is_(None),
            User.status == UserStatus.ACTIVE,
            assignments.get(assignment_type, organization | area),
        )
    return authorized_volunteers(actor).where(User.status == UserStatus.ACTIVE)


def coordinator_hours():
    contribution = CoordinatorServiceContribution
    intervals = func.jsonb_array_elements(contribution.intervals).table_valued("value")
    start = cast(
        func.jsonb_extract_path_text(intervals.c.value, "start"),
        DateTime(timezone=True),
    )
    end = cast(
        func.jsonb_extract_path_text(intervals.c.value, "end"), DateTime(timezone=True)
    )
    merged = (
        select(func.range_agg(func.tstzrange(start, end)))
        .select_from(contribution)
        .join(intervals, true())
        .where(contribution.user_id == User.id, contribution.status == "VERIFIED")
        .correlate(User)
        .scalar_subquery()
    )
    window = func.unnest(merged).column_valued("verified_window")
    seconds = func.extract("epoch", func.upper(window) - func.lower(window))
    return (
        select(func.coalesce(func.round(cast(func.sum(seconds) / 3600, Numeric), 2), 0))
        .correlate(User)
        .scalar_subquery()
    )


async def get(db, actor, identifier, *, lock=False, kind="volunteer"):
    stmt = select(Shortlist).where(
        Shortlist.id == identifier,
        Shortlist.owner_user_id == actor.user_id,
        Shortlist.kind == kind,
    )
    if lock:
        stmt = stmt.with_for_update()
    return await db.scalar(stmt)


async def read(db, actor, row):
    count = await db.scalar(
        select(func.count())
        .select_from(Member)
        .where(
            Member.shortlist_id == row.id,
            Member.volunteer_user_id.in_(
                candidates(actor, row.kind).with_only_columns(User.id)
            ),
        )
    )
    return _summary(row, count or 0)


def _summary(row, count):
    return ShortlistRead(
        id=row.id,
        name=row.name,
        purpose=row.purpose,
        status=row.status,
        version=row.version,
        volunteer_count=count,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def list_shortlists(
    db, actor, pagination, *, search=None, status=None, kind="volunteer"
):
    stmt = select(Shortlist).where(
        Shortlist.owner_user_id == actor.user_id, Shortlist.kind == kind
    )
    if search:
        stmt = stmt.where(
            or_(
                Shortlist.name.icontains(search, autoescape=True),
                Shortlist.purpose.icontains(search, autoescape=True),
            )
        )
    if status:
        stmt = stmt.where(Shortlist.status == status)
    rows, meta = await paginate_statement(
        db, stmt.order_by(Shortlist.updated_at.desc(), Shortlist.id), pagination
    )
    if not rows:
        return [], meta
    counts = dict(
        (
            await db.execute(
                select(Member.shortlist_id, func.count())
                .where(
                    Member.shortlist_id.in_([row.id for row in rows]),
                    Member.volunteer_user_id.in_(
                        candidates(actor, kind).with_only_columns(User.id)
                    ),
                )
                .group_by(Member.shortlist_id)
            )
        ).all()
    )
    return [_summary(row, counts.get(row.id, 0)) for row in rows], meta


async def list_candidates(
    db,
    actor,
    shortlist_id,
    pagination,
    *,
    search=None,
    view="all",
    skill_id=None,
    min_hours=None,
    max_hours=None,
    kind="volunteer",
    assignment_type=None,
):
    member = exists(
        select(Member.volunteer_user_id).where(
            Member.shortlist_id == shortlist_id, Member.volunteer_user_id == User.id
        )
    ).correlate(User)
    stmt = candidates(actor, kind, assignment_type).outerjoin(
        UserProfile, UserProfile.user_id == User.id
    )
    if skill_id:
        stmt = stmt.where(
            exists(
                select(PortfolioRecord.id).where(
                    PortfolioRecord.user_id == User.id,
                    PortfolioRecord.kind == "SKILL",
                    PortfolioRecord.status == "APPROVED",
                    PortfolioRecord.skill_id == skill_id,
                )
            )
        )
    if min_hours is not None or max_hours is not None:
        hours = (
            select(func.coalesce(func.sum(ServiceHourRecord.hours), 0))
            .where(
                ServiceHourRecord.volunteer_user_id == User.id,
                ServiceHourRecord.status == "VERIFIED",
            )
            .correlate(User)
            .scalar_subquery()
        )
        if kind == "coordinator":
            hours = coordinator_hours()
        if min_hours is not None:
            stmt = stmt.where(hours >= min_hours)
        if max_hours is not None:
            stmt = stmt.where(hours <= max_hours)
    if search:
        stmt = stmt.where(
            or_(
                User.username.icontains(search, autoescape=True),
                func.concat_ws(
                    " ",
                    UserProfile.first_name,
                    UserProfile.middle_name,
                    UserProfile.last_name,
                ).icontains(search, autoescape=True),
                UserProfile.full_name.icontains(search, autoescape=True),
            )
        )
    if view == "shortlisted":
        stmt = stmt.where(member)
    elif view == "available":
        stmt = stmt.where(~member)
    rows, meta = await paginate_statement(
        db, stmt.order_by(User.username, User.id), pagination
    )
    ids = [u.id for u in rows]
    hours_by_user = {}
    if ids and "hours.read" in actor.permissions and kind == "coordinator":
        hours_by_user = dict(
            (
                await db.execute(
                    select(User.id, coordinator_hours()).where(User.id.in_(ids))
                )
            ).all()
        )
    elif ids and "hours.read" in actor.permissions:
        hours_by_user = dict(
            (
                await db.execute(
                    select(
                        ServiceHourRecord.volunteer_user_id,
                        func.sum(ServiceHourRecord.hours),
                    )
                    .where(
                        ServiceHourRecord.volunteer_user_id.in_(ids),
                        ServiceHourRecord.status == "VERIFIED",
                    )
                    .group_by(ServiceHourRecord.volunteer_user_id)
                )
            ).all()
        )
    profiles = {
        p.user_id: p
        for p in await db.scalars(
            select(UserProfile).where(UserProfile.user_id.in_(ids))
        )
    }
    selected = set(
        await db.scalars(
            select(Member.volunteer_user_id).where(
                Member.shortlist_id == shortlist_id, Member.volunteer_user_id.in_(ids)
            )
        )
    )
    locations = {p.location_id for p in profiles.values() if p.location_id}
    names = (
        {
            l.id: l.name
            for l in await db.scalars(
                select(Location).where(Location.id.in_(locations))
            )
        }
        if locations
        else {}
    )
    result = []
    for user in rows:
        profile = profiles.get(user.id)
        full_name = (
            " ".join(
                x.strip()
                for x in [profile.first_name, profile.middle_name, profile.last_name]
                if x and x.strip()
            )
            if profile
            else ""
        )
        display = full_name or (
            profile.full_name if profile and profile.full_name else user.username
        )
        result.append(
            CandidateRead(
                user_id=user.id,
                username=user.username,
                name=display,
                location=names.get(profile.location_id) if profile else None,
                shortlisted=user.id in selected,
                verified_participation_hours=(
                    hours_by_user.get(user.id, 0)
                    if "hours.read" in actor.permissions and kind == "volunteer"
                    else None
                ),
                verified_coordinator_hours=(
                    hours_by_user.get(user.id, 0)
                    if "hours.read" in actor.permissions and kind == "coordinator"
                    else None
                ),
            )
        )
    return result, meta
