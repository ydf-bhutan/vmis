from sqlalchemy import exists, func, or_, select

from app.modules.coordinators.services.scope import authorized_volunteers
from app.modules.locations.models import Location
from app.modules.users.models import User, UserProfile
from app.shared import paginate_statement

from .models import VolunteerShortlist as Shortlist
from .models import VolunteerShortlistMember as Member
from .schemas import CandidateRead, ShortlistRead


def candidates(actor):
    return authorized_volunteers(actor)


async def get(db, actor, identifier, *, lock=False):
    stmt = select(Shortlist).where(
        Shortlist.id == identifier, Shortlist.owner_user_id == actor.user_id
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
            Member.volunteer_user_id.in_(candidates(actor).with_only_columns(User.id)),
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


async def list_shortlists(db, actor, pagination, *, search=None, status=None):
    stmt = select(Shortlist).where(Shortlist.owner_user_id == actor.user_id)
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
                        candidates(actor).with_only_columns(User.id)
                    ),
                )
                .group_by(Member.shortlist_id)
            )
        ).all()
    )
    return [_summary(row, counts.get(row.id, 0)) for row in rows], meta


async def list_candidates(
    db, actor, shortlist_id, pagination, *, search=None, view="all"
):
    member = exists(
        select(Member.volunteer_user_id).where(
            Member.shortlist_id == shortlist_id, Member.volunteer_user_id == User.id
        )
    ).correlate(User)
    stmt = candidates(actor).outerjoin(UserProfile, UserProfile.user_id == User.id)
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
            )
        )
    return result, meta
