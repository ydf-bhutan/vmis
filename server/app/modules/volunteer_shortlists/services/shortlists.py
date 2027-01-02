from fastapi import HTTPException
from sqlalchemy import delete, select

from app.modules.audit.services.capture import capture
from app.modules.audit.services.snapshots import changed_values
from app.modules.onboarding.services.common import emit, mutation, now
from app.modules.users.models import User, UserProfile
from app.modules.volunteer_shortlists.models import VolunteerShortlist as Shortlist
from app.modules.volunteer_shortlists.models import VolunteerShortlistMember as Member
from app.modules.volunteer_shortlists.repositories import shortlists as repo


def require_access(actor, kind="volunteer"):
    if kind == "coordinator":
        actor.require("coordinators.assignments.read")
        return
    if not actor.permissions.intersection(
        {"volunteers.read_all", "volunteers.read_scoped"}
    ):
        raise HTTPException(403, "Volunteer directory access is required")


async def audit(db, actor, row, action, changes):
    """Stage one event; the purpose and selection rationale stay in the shortlist."""
    await capture(
        db,
        actor_user_id=actor.user_id,
        actor_roles=actor.roles,
        action=action,
        entity_type="volunteer_shortlist",
        entity_id=row.id,
        target={"name": row.name},
        changes={"kind": row.kind, **changes},
    )


async def member_labels(db, ids):
    """Name members as recorded now, so the history survives later renames."""
    rows = await db.execute(
        select(UserProfile.full_name, User.username)
        .select_from(User)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(User.id.in_(ids))
        .order_by(User.username)
    )
    return [f"{name} (@{user})" if name else f"@{user}" for name, user in rows]


def check_version(row, expected):
    if row.version != expected:
        raise HTTPException(409, "This shortlist changed. Refresh before saving.")


async def retrieve(db, actor, identifier, *, lock=False, kind="volunteer"):
    require_access(actor, kind)
    row = await repo.get(db, actor, identifier, lock=lock, kind=kind)
    if row is None:
        raise HTTPException(404, "Shortlist not found")
    return row


async def create(db, actor, data, *, kind="volunteer"):
    require_access(actor, kind)
    async with mutation(db):
        row = Shortlist(
            owner_user_id=actor.user_id, name=data.name, purpose=data.purpose, kind=kind
        )
        db.add(row)
        await db.flush()
        await audit(db, actor, row, "created", {"name": row.name})
    return await repo.read(db, actor, row)


async def update(db, actor, identifier, data, *, kind="volunteer"):
    async with mutation(db):
        row = await retrieve(db, actor, identifier, lock=True, kind=kind)
        check_version(row, data.version)
        if row.status != "ACTIVE":
            raise HTTPException(409, "Restore this shortlist before editing it")
        changes = changed_values(
            {"name": row.name, "purpose": row.purpose},
            {"name": data.name, "purpose": data.purpose},
            names_only={"purpose"},
        )
        if changes:
            row.name, row.purpose = data.name, data.purpose
            row.version += 1
            row.updated_at = now()
            await audit(db, actor, row, "updated", changes)
    return await repo.read(db, actor, row)


async def set_status(db, actor, identifier, expected, target, *, kind="volunteer"):
    async with mutation(db):
        row = await retrieve(db, actor, identifier, lock=True, kind=kind)
        check_version(row, expected)
        if row.status == target:
            raise HTTPException(409, "Shortlist already has that status")
        previous, row.status = row.status, target
        row.version += 1
        row.updated_at = now()
        await audit(
            db,
            actor,
            row,
            "archived" if target == "ARCHIVED" else "restored",
            {"from": previous, "to": target},
        )
    return await repo.read(db, actor, row)


async def delete_shortlist(db, actor, identifier, expected, *, kind="volunteer"):
    async with mutation(db):
        row = await retrieve(db, actor, identifier, lock=True, kind=kind)
        check_version(row, expected)
        removed = await db.execute(delete(Member).where(Member.shortlist_id == row.id))
        await emit(
            db,
            actor,
            "volunteer_shortlist",
            row.id,
            "deleted",
            data={"kind": kind},
            target={"name": row.name},
            recorder=capture,
            audit_changes={"status": row.status, "count": removed.rowcount},
        )
        await db.delete(row)


async def change_members(db, actor, identifier, data, *, add, kind="volunteer"):
    async with mutation(db):
        row = await retrieve(db, actor, identifier, lock=True, kind=kind)
        check_version(row, data.version)
        if row.status != "ACTIVE":
            raise HTTPException(409, "Restore this shortlist before changing members")
        ids = set(data.volunteer_ids)
        # Lock target users in deterministic order, then re-read current scope.
        await db.scalars(
            select(User).where(User.id.in_(ids)).order_by(User.id).with_for_update()
        )
        allowed = set(
            await db.scalars(
                repo.candidates(actor, kind)
                .with_only_columns(User.id)
                .where(User.id.in_(ids))
            )
        )
        if allowed != ids:
            raise HTTPException(
                403, "One or more candidates are no longer available within your scope"
            )
        existing = set(
            await db.scalars(
                select(Member.volunteer_user_id).where(
                    Member.shortlist_id == row.id, Member.volunteer_user_id.in_(ids)
                )
            )
        )
        changed = ids - existing if add else existing
        if changed:
            if add:
                db.add_all(
                    Member(shortlist_id=row.id, volunteer_user_id=uid)
                    for uid in sorted(changed)
                )
            else:
                await db.execute(
                    delete(Member).where(
                        Member.shortlist_id == row.id,
                        Member.volunteer_user_id.in_(changed),
                    )
                )
            row.version += 1
            row.updated_at = now()
            await audit(
                db,
                actor,
                row,
                "members_added" if add else "members_removed",
                {"count": len(changed), "volunteers": await member_labels(db, changed)},
            )
    return await repo.read(db, actor, row)
