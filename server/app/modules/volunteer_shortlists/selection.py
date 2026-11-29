"""Apply a locked volunteer selection policy to the full authorized pool."""

import hashlib
import hmac
import json
import secrets
import uuid

from fastapi import HTTPException
from sqlalchemy import delete, func, insert, or_, select

from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.locations.models import Country, Location
from app.modules.onboarding.services.common import emit, mutation, now
from app.modules.organizations.models import Organization
from app.modules.qualifications.models import Qualification
from app.modules.skills.models import Skill
from app.modules.users.models import User, UserProfile
from app.modules.volunteers.repositories.person_filters import (
    approved_skill_exists,
    validate_person_filters,
    verified_participation_hours,
)
from app.shared.responses import paginate_mappings

from . import history, services
from . import repositories as repo
from .models import ShortlistSelectionResult as Result
from .models import ShortlistSelectionRun as Run
from .models import VolunteerShortlistMember as Member
from .schemas import (
    SelectionApply,
    SelectionCriteria,
    SelectionInput,
    SelectionPreview,
    SelectionSummary,
)

MAX_POOL = 5000
CATALOGS = {
    "country_id": (Country.id, Country.name),
    "location_id": (Location.id, Location.name),
    "organization_id": (Organization.id, Organization.name),
    "qualification_id": (Qualification.id, Qualification.name),
    "skill_id": (Skill.id, Skill.name),
}


async def get_run(db, shortlist_id, run_id=None):
    stmt = select(Run).where(Run.shortlist_id == shortlist_id)
    if run_id is not None:
        stmt = stmt.where(Run.id == run_id)
    return await db.scalar(stmt.order_by(Run.applied_at.desc(), Run.id.desc()).limit(1))


async def visible_results(db, actor, shortlist_id, run_id=None):
    shortlist = await services.retrieve(db, actor, shortlist_id)
    run = await get_run(db, shortlist.id, run_id)
    if run is None:
        raise HTTPException(404, "Selection results not found")
    criteria = SelectionCriteria.model_validate(run.criteria)
    validate_permissions(actor, criteria)
    if criteria.organization_id is not None:
        await criteria_labels(db, actor, criteria)
    allowed = repo.candidates(actor).with_only_columns(User.id)
    statement = (
        select(
            Result.position,
            func.coalesce(func.nullif(UserProfile.full_name, ""), User.username).label(
                "name"
            ),
            User.username,
        )
        .join(User, User.id == Result.volunteer_user_id)
        .outerjoin(UserProfile, UserProfile.user_id == User.id)
        .where(Result.run_id == run.id, Result.volunteer_user_id.in_(allowed))
        .order_by(Result.position)
    )
    return run, statement


async def list_results(db, actor, shortlist_id, group, pagination, run_id=None):
    run, statement = await visible_results(db, actor, shortlist_id, run_id)
    condition = (
        Result.position <= run.selected_count
        if group == "selected"
        else Result.position > run.selected_count
    )
    return await paginate_mappings(db, statement.where(condition), pagination)


def validate_permissions(actor, criteria: SelectionCriteria):
    validate_person_filters(
        actor,
        skill_id=criteria.skill_id,
        min_hours=criteria.min_hours,
        max_hours=criteria.max_hours,
        min_age=criteria.min_age,
        max_age=criteria.max_age,
    )


async def criteria_labels(db, actor, criteria: SelectionCriteria) -> dict[str, str]:
    validate_permissions(actor, criteria)
    labels = {}
    for key, value in criteria.model_dump(exclude_none=True).items():
        catalog = CATALOGS.get(key)
        if catalog is None:
            labels[key] = str(value)
            continue
        identifier, name_column = catalog
        stmt = select(name_column).where(identifier == value)
        if key == "organization_id" and "volunteers.read_all" not in actor.permissions:
            stmt = stmt.where(managed_organization_scope(actor.user_id))
        name = await db.scalar(stmt)
        if name is None:
            raise HTTPException(422, "One or more criteria are unavailable")
        labels[key] = name
    return labels


async def require_empty(db, row, version):
    services.check_version(row, version)
    if row.status != "ACTIVE":
        raise HTTPException(409, "Restore this shortlist before running selection")
    if await db.scalar(
        select(Member.volunteer_user_id).where(Member.shortlist_id == row.id).limit(1)
    ):
        raise HTTPException(409, "Automatic selection requires an empty shortlist")


async def require_selection_base(db, row, data, current):
    if current is None and data.previous_run_id is None:
        await require_empty(db, row, data.version)
        return
    services.check_version(row, data.version)
    if row.status != "ACTIVE" or current is None or data.previous_run_id != current.id:
        raise HTTPException(
            409, "The saved shortlist changed. Reload before revising the selection."
        )
    if (
        SelectionCriteria.model_validate(current.criteria) == data.criteria
        and current.method == data.method
        and current.capacity == data.capacity
    ):
        raise HTTPException(
            422,
            "Change the criteria or number of places before running a revised selection.",
        )


def order_pool(ids: list[uuid.UUID], seed: bytes | None) -> list[uuid.UUID]:
    if seed is None:
        return sorted(ids)
    return sorted(ids, key=lambda uid: (hmac.digest(seed, uid.bytes, "sha256"), uid))


async def evaluate(db, actor, row, data: SelectionInput):
    labels = await criteria_labels(db, actor, data.criteria)
    stmt = repo.filtered_candidates(
        actor, **data.criteria.model_dump(), require_hours_evidence=True
    )
    ids = list(
        await db.scalars(
            stmt.with_only_columns(User.id).order_by(User.id).limit(MAX_POOL + 1)
        )
    )
    if len(ids) > MAX_POOL:
        raise HTTPException(
            422,
            "Selection supports up to 5,000 eligible volunteers. Narrow the criteria.",
        )
    policy = SelectionInput.model_validate(
        data.model_dump(include=set(SelectionInput.model_fields))
    )
    digest = hashlib.sha256(
        json.dumps(
            [str(row.id), policy.model_dump(mode="json"), labels],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    )
    for uid in ids:
        digest.update(uid.bytes)
    return ids, SelectionPreview(
        digest=digest.hexdigest(),
        eligible_count=len(ids),
        selected_count=min(data.capacity, len(ids))
        if data.capacity is not None
        else len(ids),
        criteria_labels=labels,
    )


async def preview(db, actor, shortlist_id, data: SelectionInput):
    row = await services.retrieve(db, actor, shortlist_id)
    await require_selection_base(db, row, data, await get_run(db, row.id))
    _, summary = await evaluate(db, actor, row, data)
    criteria = data.criteria
    missing = []
    if criteria.skill_id is not None:
        missing.append(~approved_skill_exists(criteria.skill_id))
    if criteria.min_hours is not None or criteria.max_hours is not None:
        missing.append(verified_participation_hours().is_(None))
    if criteria.min_age is not None or criteria.max_age is not None:
        missing.append(UserProfile.date_of_birth.is_(None))
    if criteria.country_id is not None:
        missing.append(UserProfile.country_id.is_(None))
    if criteria.location_id is not None:
        missing.append(UserProfile.location_id.is_(None))
    if criteria.qualification_id is not None:
        missing.append(UserProfile.qualification_id.is_(None))
    if missing:
        summary.missing_evidence_count = (
            await db.scalar(
                repo.candidates(actor)
                .outerjoin(UserProfile, UserProfile.user_id == User.id)
                .with_only_columns(func.count(User.id))
                .where(or_(*missing))
            )
            or 0
        )
    return summary


async def apply(db, actor, shortlist_id, data: SelectionApply, *, chat_ref=None):
    async with mutation(db):
        row = await services.retrieve(db, actor, shortlist_id, lock=True)
        validate_permissions(actor, data.criteria)
        existing = await get_run(db, row.id, data.run_id)
        if existing is not None:
            if hmac.compare_digest(existing.pool_digest, data.preview_digest):
                return await history.save_confirmation(
                    db,
                    actor,
                    row.id,
                    chat_ref,
                    SelectionSummary.model_validate(existing),
                    SelectionCriteria.model_validate(existing.criteria),
                )
            raise HTTPException(409, "This selection request was already used.")
        current_run = await get_run(db, row.id)
        await require_selection_base(db, row, data, current_run)
        ids, summary = await evaluate(db, actor, row, data)
        if not hmac.compare_digest(summary.digest, data.preview_digest):
            raise HTTPException(
                409, "The criteria or eligible pool changed. Preview again."
            )
        if not ids:
            raise HTTPException(422, "No volunteers meet these criteria")

        seed = secrets.token_bytes(32) if data.method == "draw" else None
        ordered = order_pool(ids, seed)
        selected = ordered[: summary.selected_count]
        # Match the membership service's lock order and avoid racing account deletion.
        await db.scalars(
            select(User.id)
            .where(User.id.in_(selected))
            .order_by(User.id)
            .with_for_update()
        )
        _, current = await evaluate(db, actor, row, data)
        if current.digest != summary.digest:
            raise HTTPException(409, "The eligible pool changed. Preview again.")

        applied_at = now()
        run = Run(
            id=data.run_id,
            shortlist_id=row.id,
            method=data.method,
            algorithm="hmac-sha256-v1" if seed else "uuid-order-v1",
            capacity=data.capacity,
            eligible_count=len(ids),
            selected_count=len(selected),
            criteria=data.criteria.model_dump(mode="json", exclude_none=True),
            criteria_labels=summary.criteria_labels,
            pool_digest=summary.digest,
            seed=seed.hex() if seed else None,
            shortlist_name=row.name,
            rationale=data.rationale,
            applied_at=applied_at,
        )
        db.add(run)
        await db.flush()
        await db.execute(
            insert(Result),
            [
                {"run_id": run.id, "position": position, "volunteer_user_id": uid}
                for position, uid in enumerate(ordered, 1)
            ],
        )
        if current_run is not None:
            await db.execute(delete(Member).where(Member.shortlist_id == row.id))
        await db.execute(
            insert(Member),
            [
                {
                    "shortlist_id": row.id,
                    "volunteer_user_id": uid,
                    "added_at": applied_at,
                }
                for uid in selected
            ],
        )
        row.version += 1
        row.updated_at = applied_at
        await emit(
            db,
            actor,
            "volunteer_shortlist",
            row.id,
            "selection_applied",
            data={
                "run_id": str(run.id),
                "previous_run_id": str(current_run.id) if current_run else None,
                "method": run.method,
                "selected_count": run.selected_count,
                "eligible_count": run.eligible_count,
            },
        )
        return await history.save_confirmation(
            db,
            actor,
            row.id,
            chat_ref,
            SelectionSummary.model_validate(run),
            data.criteria,
        )
