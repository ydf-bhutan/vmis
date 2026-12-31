"""Apply a locked volunteer selection policy to the full authorized pool."""

import hashlib
import hmac
import json

from fastapi import HTTPException
from sqlalchemy import delete, func, insert, or_, select

from app.modules.audit.services.capture import capture
from app.modules.onboarding.services.common import emit, mutation, now
from app.modules.users.models import User, UserProfile
from app.modules.volunteer_shortlists.models import ShortlistSelectionResult as Result
from app.modules.volunteer_shortlists.models import ShortlistSelectionRun as Run
from app.modules.volunteer_shortlists.models import VolunteerShortlistMember as Member
from app.modules.volunteer_shortlists.repositories import shortlists as repo
from app.modules.volunteer_shortlists.schemas.shortlist import (
    SelectionApply,
    SelectionCriteria,
    SelectionInput,
    SelectionPreview,
    SelectionSummary,
    TieCandidate,
)
from app.modules.volunteer_shortlists.services import shortlists as services
from app.modules.volunteer_shortlists.services.selection_rules import (
    criteria_labels,
    needs_participation_evidence,
    ranking_labels,
    require_selection_base,
    validate_permissions,
    validate_ranking_permissions,
)
from app.modules.volunteers.repositories.person_filters import (
    approved_skill_exists,
    verified_participation_hours,
)
from app.shared.responses import paginate_mappings

MAX_POOL = 5000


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
    validate_ranking_permissions(actor, needs_participation_evidence(run.ranking))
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
    if group == "waitlist" and run.waitlist_capacity is not None:
        statement = statement.where(
            Result.position <= run.selected_count + run.waitlist_capacity
        )
    return await paginate_mappings(
        db, statement.add_columns(Result.evidence).where(condition), pagination
    )


def resolution_digest(data: SelectionApply) -> str:
    resolution = [data.delegate_tie, sorted(str(uid) for uid in data.tie_choices)]
    if data.waitlist_tie_choices or data.delegate_waitlist_tie:
        resolution.extend(
            [data.delegate_waitlist_tie, sorted(map(str, data.waitlist_tie_choices))]
        )
    return hashlib.sha256(json.dumps(resolution).encode()).hexdigest()


async def resolve_tie(db, ids, tied, places, choices, delegate):
    if not tied:
        if choices or delegate:
            raise HTTPException(422, "The reviewed selection no longer has a tie.")
        return ids, "evidence-rank-v1"
    chosen = set(choices)
    if delegate and not chosen:
        ordered = list(
            await db.scalars(
                select(User.id)
                .where(User.id.in_(tied))
                .order_by(User.volunteer_enrolled_at.asc().nulls_last(), User.id)
            )
        )
        algorithm = "rank-delegated-tenure-v1"
    elif not delegate and len(chosen) == len(choices) == places and chosen <= set(tied):
        ordered = [uid for uid in tied if uid in chosen] + [
            uid for uid in tied if uid not in chosen
        ]
        algorithm = "rank-user-choice-v1"
    else:
        raise HTTPException(
            422, "Choose who fills the tied places or delegate the decision."
        )
    first = ids.index(tied[0])
    return ids[:first] + ordered + ids[first + len(tied) :], algorithm


def cutoff_tie(records, cutoff):
    if not 0 < cutoff < len(records) or records[cutoff - 1][1:] != records[cutoff][1:]:
        return [], 0
    scores = records[cutoff][1:]
    start = next(i for i, row in enumerate(records) if row[1:] == scores)
    return [row[0] for row in records[start:] if row[1:] == scores], cutoff - start


async def evaluate(db, actor, row, data: SelectionInput):
    labels = await criteria_labels(db, actor, data.criteria)
    validate_ranking_permissions(actor, needs_participation_evidence(data.ranking))
    preferences = data.preferences
    preference_labels = await ranking_labels(db, actor, preferences)
    stmt = repo.filtered_candidates(
        actor, **data.criteria.model_dump(), require_hours_evidence=True
    )
    signals = {
        "verified_hours": verified_participation_hours,
        "attended_events": repo.attended_events,
        "preferred_location": lambda: repo.location_matches(
            preferences.preferred_location_id
        ),
        "event_threshold": lambda: (
            repo.attended_events() >= preferences.preferred_min_events
        ),
    }
    columns = [signals[key]() for key in data.ranking]
    records = (
        await db.execute(
            stmt.with_only_columns(User.id, *columns)
            .order_by(*(column.desc().nulls_last() for column in columns), User.id)
            .limit(MAX_POOL + 1)
        )
    ).all()
    if len(records) > MAX_POOL:
        raise HTTPException(
            422,
            "Selection supports up to 5,000 eligible volunteers. Narrow the criteria.",
        )
    policy = SelectionInput.model_validate(
        data.model_dump(include=set(SelectionInput.model_fields))
    )
    serialized_policy = policy.model_dump(mode="json")
    if policy.waitlist_capacity is None:
        del serialized_policy["waitlist_capacity"]
    ids = [record[0] for record in records]
    digest = hashlib.sha256(
        json.dumps(
            [str(row.id), serialized_policy, labels, preference_labels],
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    )
    for uid, *scores in records:
        digest.update(uid.bytes)
        if scores:
            digest.update(json.dumps(scores, default=str).encode())
    selected_count = (
        min(data.capacity, len(ids)) if data.capacity is not None else len(ids)
    )
    remaining = len(ids) - selected_count
    waitlisted = (
        remaining
        if data.waitlist_capacity is None
        else min(data.waitlist_capacity, remaining)
    )
    tied, tie_places = (
        cutoff_tie(records, selected_count) if data.method == "ranked" else ([], 0)
    )
    waitlist_tied, waitlist_places = (
        cutoff_tie(records, selected_count + waitlisted)
        if data.waitlist_capacity is not None and waitlisted
        else ([], 0)
    )
    if waitlist_tied and waitlist_tied == tied:
        waitlist_places -= tie_places
    evidence = (
        {
            record[0]: {
                signal: None if value is None else str(value).lower()
                for signal, value in zip(data.ranking, record[1:], strict=True)
            }
            for record in records
        }
        if data.ranking
        else {}
    )
    return (
        ids,
        tied,
        waitlist_tied,
        evidence,
        SelectionPreview(
            digest=digest.hexdigest(),
            eligible_count=len(ids),
            selected_count=selected_count,
            waitlisted_count=waitlisted,
            criteria_labels=labels,
            ranking=data.ranking,
            preference_labels=preference_labels,
            tie_count=len(tied),
            tie_places=tie_places,
            waitlist_tie_count=len(waitlist_tied),
            waitlist_tie_places=waitlist_places,
        ),
    )


async def preview(db, actor, shortlist_id, data: SelectionInput):
    row = await services.retrieve(db, actor, shortlist_id)
    require_selection_base(row, data, await get_run(db, row.id))
    _, tied, waitlist_tied, _, summary = await evaluate(db, actor, row, data)

    async def candidates_for(group):
        if not group:
            return []
        candidates = (
            await db.execute(
                select(User.id, UserProfile.full_name, User.username)
                .outerjoin(UserProfile, UserProfile.user_id == User.id)
                .where(User.id.in_(group[:100]))
                .order_by(UserProfile.full_name, User.username)
            )
        ).all()
        return [
            TieCandidate(id=uid, name=name or username, username=username)
            for uid, name, username in candidates
        ]

    summary.tie_candidates = await candidates_for(tied)
    summary.waitlist_tie_candidates = (
        summary.tie_candidates
        if waitlist_tied == tied
        else await candidates_for(waitlist_tied)
    )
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
    if criteria.gender is not None:
        missing.append(UserProfile.gender.is_(None))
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


async def apply(db, actor, shortlist_id, data: SelectionApply):
    async with mutation(db):
        row = await services.retrieve(db, actor, shortlist_id, lock=True)
        validate_permissions(actor, data.criteria)
        validate_ranking_permissions(actor, needs_participation_evidence(data.ranking))
        existing = await get_run(db, row.id, data.run_id)
        if existing is not None:
            decisions_match = (
                hmac.compare_digest(existing.resolution_digest, resolution_digest(data))
                if existing.resolution_digest
                else not (
                    data.tie_choices
                    or data.delegate_tie
                    or data.waitlist_tie_choices
                    or data.delegate_waitlist_tie
                )
            )
            if (
                hmac.compare_digest(existing.pool_digest, data.preview_digest)
                and decisions_match
                and existing.waitlist_capacity == data.waitlist_capacity
            ):
                return SelectionSummary.model_validate(existing)
            raise HTTPException(409, "This selection request was already used.")
        current_run = await get_run(db, row.id)
        require_selection_base(row, data, current_run)
        ids, tied, waitlist_tied, evidence, summary = await evaluate(
            db, actor, row, data
        )
        if not hmac.compare_digest(summary.digest, data.preview_digest):
            raise HTTPException(
                409, "The criteria or eligible pool changed. Preview again."
            )
        if not ids:
            raise HTTPException(422, "No volunteers meet these criteria")

        ordered = ids
        algorithm = "uuid-order-v1"
        if data.method == "ranked":
            ordered, algorithm = await resolve_tie(
                db, ids, tied, summary.tie_places, data.tie_choices, data.delegate_tie
            )
            primary = ordered[: summary.selected_count]
            alternates = ordered[summary.selected_count :]
            tie_group = set(waitlist_tied)
            alternates, alternate_algorithm = await resolve_tie(
                db,
                alternates,
                [uid for uid in alternates if uid in tie_group],
                summary.waitlist_tie_places,
                data.waitlist_tie_choices,
                data.delegate_waitlist_tie,
            )
            ordered = primary + alternates
            if waitlist_tied and not tied:
                algorithm = alternate_algorithm
            elif waitlist_tied and alternate_algorithm != algorithm:
                algorithm = "rank-mixed-ties-v1"
        elif (
            data.tie_choices
            or data.delegate_tie
            or data.waitlist_tie_choices
            or data.delegate_waitlist_tie
        ):
            raise HTTPException(422, "Tie choices apply only to ranked selection.")
        selected = ordered[: summary.selected_count]
        # Match the membership service's lock order and avoid racing account deletion.
        await db.scalars(
            select(User.id)
            .where(User.id.in_(selected))
            .order_by(User.id)
            .with_for_update()
        )
        _, _, _, _, current = await evaluate(db, actor, row, data)
        if current.digest != summary.digest:
            raise HTTPException(409, "The eligible pool changed. Preview again.")

        applied_at = now()
        run = Run(
            id=data.run_id,
            shortlist_id=row.id,
            method=data.method,
            algorithm=algorithm,
            capacity=data.capacity,
            waitlist_capacity=data.waitlist_capacity,
            eligible_count=len(ids),
            selected_count=len(selected),
            criteria=data.criteria.model_dump(mode="json", exclude_none=True),
            criteria_labels={**summary.criteria_labels, **summary.preference_labels},
            ranking=data.ranking,
            preferences=data.preferences.model_dump(mode="json", exclude_none=True),
            pool_digest=summary.digest,
            resolution_digest=resolution_digest(data),
            seed=None,
            shortlist_name=row.name,
            rationale=data.rationale,
            applied_at=applied_at,
        )
        db.add(run)
        await db.flush()
        await db.execute(
            insert(Result),
            [
                {
                    "run_id": run.id,
                    "position": position,
                    "volunteer_user_id": uid,
                    "evidence": evidence.get(uid, {}),
                }
                for position, uid in enumerate(ordered, 1)
            ],
        )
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
                "waitlist_capacity": run.waitlist_capacity,
                "eligible_count": run.eligible_count,
            },
            recorder=capture,
            audit_changes={
                "kind": row.kind,
                "waitlisted_count": summary.waitlisted_count,
            },
        )
        return SelectionSummary.model_validate(run)
