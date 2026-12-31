import uuid

from fastapi import HTTPException
from sqlalchemy import func, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.files.services import FileService
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import (
    WorkflowActor,
    emit,
    found,
    lock_users,
    mutation,
    now,
)
from app.modules.portfolio_records.models import AchievementCategory as Category
from app.modules.portfolio_records.models import PortfolioRecord as Record
from app.modules.portfolio_records.models import PortfolioRecordAction as Action
from app.modules.portfolio_records.repositories import portfolio_records as repo
from app.modules.portfolio_records.repositories.categories import COUNTED
from app.modules.portfolio_records.schemas.portfolio_record import (
    CategoryInput,
    CategoryStatusInput,
    CreateSubmission,
    Decision,
    ReviseSubmission,
    Submission,
)
from app.modules.portfolio_records.services import policy
from app.modules.skills.models import Skill
from app.modules.users.models import User
from app.shared.review_text import review_plain_text


def owner_access(actor: WorkflowActor, *, write: bool = False) -> None:
    actor.require("profile.update" if write else "profile.read")
    if write and not actor.email_verified:
        raise HTTPException(403, "Verify your email before submitting evidence")


def version_check(row: Record, version: int) -> None:
    if row.version != version:
        raise HTTPException(
            409, "This submission has changed. Reload it before continuing."
        )


async def validate_submission(
    db: AsyncSession,
    actor: WorkflowActor,
    data: Submission,
    files: FileService,
    *,
    exclude: uuid.UUID | None = None,
) -> str:
    title = data.title
    if data.kind == "SKILL":
        skill = await db.scalar(
            select(Skill).where(Skill.id == data.skill_id).with_for_update(read=True)
        )
        if not skill or not skill.is_active:
            raise HTTPException(422, "Choose an available skill from the catalog")
        title = skill.name
        duplicate = await db.scalar(
            select(Record.id).where(
                Record.user_id == actor.user_id,
                Record.skill_id == data.skill_id,
                Record.status.in_(COUNTED),
                Record.id != exclude if exclude else true(),
            )
        )
        if duplicate:
            raise HTTPException(
                409, "You already have an approved or open submission for this skill"
            )
    else:
        category = await db.scalar(
            select(Category)
            .where(Category.id == data.category_id)
            .with_for_update(read=True)
        )
        if not category or not category.is_active:
            raise HTTPException(422, "Choose an available achievement category")
        used = (
            await db.scalar(
                select(func.count())
                .select_from(Record)
                .where(
                    Record.user_id == actor.user_id,
                    Record.category_id == data.category_id,
                    Record.status.in_(COUNTED),
                    Record.id != exclude if exclude else true(),
                )
            )
            or 0
        )
        if used >= category.entry_limit:
            raise HTTPException(
                409,
                f"This category allows {category.entry_limit} achievements. Withdraw an entry before adding another.",
            )
    file = await files.promote_file(
        actor, data.document_file_id, allowed_purposes={"PORTFOLIO_EVIDENCE"}
    )
    if (
        file.detected_mime_type != "application/pdf"
        or not file.size_bytes
        or file.size_bytes > 10 * 1024**2
    ):
        raise HTTPException(
            422, "Attach a verified PDF certificate or supporting document up to 10 MB"
        )
    return title


async def record_action(
    db: AsyncSession,
    actor: WorkflowActor,
    row: Record,
    action: str,
    *,
    comment: str | None = None,
    html: str | None = None,
    notify_review: bool = False,
    previous: str | None = None,
    changed_fields: list[str] | None = None,
) -> None:
    db.add(
        Action(
            record_id=row.id,
            actor_user_id=actor.user_id,
            action=action,
            comment=comment,
            comment_html=html,
            document_file_id=row.document_file_id,
            snapshot={
                "version": row.version,
                "status": row.status,
                "verification_required": row.verification_required,
                "review_destination": row.review_destination,
                "policy_version": row.policy_version,
                "kind": row.kind,
                "title": row.title,
                "description": row.description,
                "issuer": row.issuer,
                "achieved_on": str(row.achieved_on) if row.achieved_on else None,
                "skill_id": str(row.skill_id) if row.skill_id else None,
                "category_id": str(row.category_id) if row.category_id else None,
            },
        )
    )
    await emit(
        db,
        actor,
        "portfolio_record",
        row.id,
        action,
        recipient=row.user_id,
        data={"status": row.status, "version": row.version},
        audit_changes={
            "kind": row.kind,
            **({"previous_status": previous} if previous else {}),
            **({"changed_fields": changed_fields} if changed_fields else {}),
        },
        recorder=capture,
    )
    if notify_review:
        # A reviewer notification hint for the change above, not a second action.
        db.add(
            WorkflowEvent(
                topic="portfolio_record.REVIEW_REQUIRED",
                payload={
                    "entity_type": "portfolio_record",
                    "entity_id": str(row.id),
                },
            )
        )
        await db.flush()


async def create(
    db: AsyncSession, actor: WorkflowActor, data: CreateSubmission, files: FileService
) -> Record:
    owner_access(actor, write=True)
    async with mutation(db):
        await lock_users(db, actor.user_id)
        existing = await db.scalar(
            select(Record).where(
                Record.user_id == actor.user_id, Record.request_id == data.request_id
            )
        )
        if existing:
            expected = data.model_dump(exclude={"request_id", "title"})
            if any(
                getattr(existing, key) != value for key, value in expected.items()
            ) or (data.kind == "ACHIEVEMENT" and data.title != existing.title):
                raise HTTPException(
                    409,
                    "This submission key was already used. Reload before starting a different submission.",
                )
            return existing
        title = await validate_submission(db, actor, data, files)
        rules = await policy.submission_policy(db, data.kind, lock=True)
        row = Record(
            user_id=actor.user_id,
            **data.model_dump(exclude={"title"}),
            title=title,
            status="PENDING" if rules.verification_required else "PUBLISHED",
            verification_required=rules.verification_required,
            review_destination=policy.effective_destination(actor, rules),
            policy_version=rules.version,
            version=1,
            submitted_at=now(),
        )
        db.add(row)
        await db.flush()
        await record_action(
            db,
            actor,
            row,
            "SUBMITTED" if rules.verification_required else "PUBLISHED",
            notify_review=rules.verification_required,
        )
    return row


async def owned_locked(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID
) -> Record:
    await lock_users(db, actor.user_id)
    return found(
        await db.scalar(
            select(Record)
            .where(Record.id == identifier, Record.user_id == actor.user_id)
            .with_for_update()
        ),
        "Submission",
    )


async def revise(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    data: ReviseSubmission,
    files: FileService,
) -> Record:
    owner_access(actor, write=True)
    async with mutation(db):
        row = await owned_locked(db, actor, identifier)
        version_check(row, data.version)
        if row.status not in {"REVISION_REQUIRED", "REJECTED"}:
            raise HTTPException(
                409, "Only returned or rejected submissions can be revised"
            )
        if (
            row.kind != data.kind
            or row.skill_id != data.skill_id
            or row.category_id != data.category_id
        ):
            raise HTTPException(
                422,
                "Keep the original skill or category; start a new submission to change it",
            )
        title = await validate_submission(db, actor, data, files, exclude=row.id)
        rules = await policy.submission_policy(db, data.kind, lock=True)
        previous = row.status
        values = data.model_dump(exclude={"version", "title"})
        changed_fields = sorted(
            key
            for key, value in {**values, "title": title}.items()
            if getattr(row, key) != value
        )
        for key, value in values.items():
            setattr(row, key, value)
        row.title, row.status, row.submitted_at = (
            title,
            "PENDING" if rules.verification_required else "PUBLISHED",
            now(),
        )
        row.verification_required = rules.verification_required
        row.review_destination = policy.effective_destination(actor, rules)
        row.policy_version = rules.version
        row.reviewed_at = row.reviewed_by_user_id = row.review_comment = (
            row.review_comment_html
        ) = None
        row.version += 1
        await record_action(
            db,
            actor,
            row,
            "RESUBMITTED" if rules.verification_required else "PUBLISHED",
            notify_review=rules.verification_required,
            previous=previous,
            changed_fields=changed_fields,
        )
    return row


async def withdraw(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, version: int
) -> Record:
    owner_access(actor, write=True)
    async with mutation(db):
        row = await owned_locked(db, actor, identifier)
        version_check(row, version)
        if row.status == "WITHDRAWN":
            raise HTTPException(409, "This submission has already been withdrawn")
        previous = row.status
        row.status = "WITHDRAWN"
        row.version += 1
        await record_action(db, actor, row, "WITHDRAWN", previous=previous)
    return row


async def decide(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, data: Decision
) -> Record:
    async with mutation(db):
        subject_id = found(
            await db.scalar(
                select(Record.user_id).where(
                    Record.id == identifier, repo.access_scope(actor)
                )
            ),
            "Submission",
        )
        if subject_id == actor.user_id:
            raise HTTPException(403, "You cannot review your own submission")
        await lock_users(db, subject_id)
        row = found(
            await db.scalar(
                select(Record)
                .join(User, User.id == Record.user_id)
                .where(
                    Record.id == identifier,
                    User.deleted_at.is_(None),
                    repo.access_scope(actor, review=True),
                )
                .with_for_update(of=Record)
            ),
            "Submission",
        )
        version_check(row, data.version)
        if row.status != "PENDING":
            raise HTTPException(409, "This submission is no longer awaiting review")
        html = data.comment
        plain = review_plain_text(html) if html else None
        previous = row.status
        row.status = {
            "approve": "APPROVED",
            "request_revision": "REVISION_REQUIRED",
            "reject": "REJECTED",
        }[data.action]
        row.reviewed_at, row.reviewed_by_user_id = now(), actor.user_id
        row.review_comment, row.review_comment_html = plain, html
        row.version += 1
        await record_action(
            db,
            actor,
            row,
            "REVISION_REQUESTED" if data.action == "request_revision" else row.status,
            comment=plain,
            html=html,
            previous=previous,
        )
    return row


async def save_category(
    db: AsyncSession,
    actor: WorkflowActor,
    data: CategoryInput | CategoryStatusInput,
    identifier: uuid.UUID | None = None,
) -> Category:
    actor.require("achievement_categories.manage")
    async with mutation(db):
        row = (
            found(
                await db.scalar(
                    select(Category).where(Category.id == identifier).with_for_update()
                ),
                "Category",
            )
            if identifier
            else Category()
        )
        if isinstance(data, CategoryStatusInput) and row.is_active == data.is_active:
            return row
        if (
            identifier
            and isinstance(data, CategoryInput)
            and data.entry_limit < row.entry_limit
        ):
            highest = (
                await db.scalar(
                    select(func.count(Record.id))
                    .where(Record.category_id == identifier, Record.status.in_(COUNTED))
                    .group_by(Record.user_id)
                    .order_by(func.count(Record.id).desc())
                    .limit(1)
                )
                or 0
            )
            if highest > data.entry_limit:
                raise HTTPException(
                    409,
                    "This limit is below an existing user's approved and open entries",
                )
        values = data.model_dump()
        before = {key: getattr(row, key) for key in values}
        changed = sorted(key for key in values if before[key] != values[key])
        if identifier and not changed:
            return row
        # A changed description is listed by name only.
        recorded = [key for key in changed if key != "description"]
        for key, value in values.items():
            setattr(row, key, value)
        db.add(row)
        await db.flush()
        await emit(
            db,
            actor,
            "achievement_category",
            row.id,
            "UPDATED" if identifier else "CREATED",
            data={"fields": changed},
            audit_changes={
                **(
                    {"before": {key: before[key] for key in recorded}}
                    if identifier
                    else {}
                ),
                "after": {key: values[key] for key in recorded},
            },
            recorder=capture,
        )
    return row
