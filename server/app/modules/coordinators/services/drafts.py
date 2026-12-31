import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.coordinators.models import CoordinatorApplicationDraft as Draft
from app.modules.coordinators.schemas.drafts import (
    CoordinatorDraftRead,
    CoordinatorDraftSave,
    CoordinatorKind,
)
from app.modules.files.models import File
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    found,
    lock_users,
    mutation,
)
from app.modules.organizations.models import OrganizationRegistrationRequest
from app.modules.organizations.services.logos import attach_logo
from app.shared.draft_limits import validate_draft_size

FILE_PURPOSES = {
    "organization_supporting_file_id": "ORGANIZATION_DOCUMENT",
    "organization_logo_file_id": "ORGANIZATION_LOGO",
    "supporting_file_id": "COORDINATOR_DOCUMENT",
}


def require_applicant(actor: WorkflowActor) -> None:
    """Appointing an administrator is always refused, so refuse the application too."""
    if "ADMIN" in actor.roles:
        raise HTTPException(
            403, "Administrator accounts cannot apply for coordinator appointments"
        )


async def detail(db: AsyncSession, row: Draft) -> CoordinatorDraftRead:
    names = {}
    purposes = {}
    for field in FILE_PURPOSES:
        file_id = getattr(row, field)
        if file_id:
            file = await db.get(File, file_id)
            if file:
                names[field] = file.original_filename
                purposes[field] = file.purpose
    return CoordinatorDraftRead.model_validate(row).model_copy(
        update={"file_names": names, "file_purposes": purposes}
    )


async def own(db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID) -> Draft:
    return found(
        await db.scalar(
            select(Draft)
            .where(Draft.id == identifier, Draft.applicant_user_id == actor.user_id)
            .with_for_update()
        ),
        "Application draft",
    )


async def start(db: AsyncSession, actor: WorkflowActor, kind: CoordinatorKind) -> Draft:
    require_applicant(actor)
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await db.scalar(
            select(Draft).where(
                Draft.applicant_user_id == actor.user_id, Draft.kind == kind
            )
        )
        if row is None:
            row = Draft(applicant_user_id=actor.user_id, kind=kind, data={})
            db.add(row)
            await db.flush()
            await capture(
                db,
                actor_user_id=actor.user_id,
                entity_type="coordinator_application_draft",
                entity_id=row.id,
                action="DRAFT_STARTED",
                changes={"kind": kind},
            )
    return row


async def save(
    db: AsyncSession,
    actor: WorkflowActor,
    identifier: uuid.UUID,
    data: CoordinatorDraftSave,
    files: FileService,
) -> Draft:
    require_applicant(actor)
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await own(db, actor, identifier)
        if row.version != data.version:
            raise HTTPException(
                409,
                "This draft was changed in another session. Reload it before saving again.",
            )
        if data.organization_request_id:
            request = await db.get(
                OrganizationRegistrationRequest, data.organization_request_id
            )
            if request is None or request.applicant_user_id != actor.user_id:
                raise HTTPException(404, "Organization request not found")
        if data.organization_supporting_file_id and data.data.registrationStatus in {
            "NOT_REGISTERED",
            "EXEMPT",
        }:
            raise HTTPException(
                422,
                "A registration certificate is only needed for registered Organizations / Institutions",
            )
        for field, purpose in FILE_PURPOSES.items():
            identifier = getattr(data, field)
            if identifier:
                if purpose == "ORGANIZATION_LOGO":
                    await attach_logo(files, actor, identifier)
                else:
                    await files.promote_file(
                        actor,
                        identifier,
                        allowed_purposes={
                            purpose,
                            "ORGANIZATION_REGISTRATION_CERTIFICATE",
                        }
                        if purpose == "ORGANIZATION_DOCUMENT"
                        else {purpose},
                    )
        if (
            str(data.organization_logo_file_id or "")
            != data.data.organizationLogoFileId
        ):
            raise HTTPException(422, "Organization logo reference does not match draft")
        values = data.data.model_dump()
        validate_draft_size(values)
        row.data = values
        row.step = data.step
        row.request_organization = data.request_organization
        row.organization_request_id = data.organization_request_id
        for field in FILE_PURPOSES:
            setattr(row, field, getattr(data, field))
        row.version += 1
        await capture(
            db,
            actor_user_id=actor.user_id,
            entity_type="coordinator_application_draft",
            entity_id=row.id,
            action="DRAFT_SAVED",
            changes={"version": row.version, "step": row.step},
        )
        await db.flush()
    return row


async def discard(
    db: AsyncSession, actor: WorkflowActor, identifier: uuid.UUID, version: int
) -> None:
    async with mutation(db):
        await lock_users(db, actor.user_id)
        row = await own(db, actor, identifier)
        if row.version != version:
            raise HTTPException(
                409,
                "This draft changed in another session. Reload it before discarding.",
            )
        await capture(
            db,
            actor_user_id=actor.user_id,
            entity_type="coordinator_application_draft",
            entity_id=row.id,
            action="DRAFT_DISCARDED",
            changes={"kind": row.kind},
        )
        await db.delete(row)
