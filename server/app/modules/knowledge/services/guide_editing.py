"""Read and change the platform guides on the Knowledge Base page."""

import math

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.guidance.catalog import Guide
from app.modules.assistant.guidance.guides import (
    account,
    activities,
    administration,
    catalogs,
    communication,
    people,
)
from app.modules.audit.services.capture import capture
from app.modules.files.policies.access import FileActor
from app.modules.knowledge.models import KnowledgeGuide
from app.modules.knowledge.repositories.documents import user_names
from app.modules.knowledge.schemas.guide import (
    GuideGroup,
    GuideRead,
    GuideState,
    GuideSummary,
    GuideUpdate,
)
from app.modules.knowledge.services.common import MANAGE, write
from app.modules.knowledge.services.guides import (
    BY_ID,
    CurrentGuide,
    combine,
    current_guides,
)
from app.shared import PaginationMeta, PaginationParams

GROUPS = {
    guide.id: group
    for group, guides in (
        (GuideGroup.ACCOUNT, account.GUIDES),
        (GuideGroup.ACTIVITIES, activities.GUIDES),
        (GuideGroup.PEOPLE, people.GUIDES),
        (GuideGroup.COMMUNICATION, communication.GUIDES),
        (GuideGroup.ADMINISTRATION, administration.GUIDES),
        (GuideGroup.CATALOGS, catalogs.GUIDES),
    )
    for guide in guides
}


async def list_guides(
    db: AsyncSession,
    pagination: PaginationParams,
    *,
    search: str | None,
    group: GuideGroup | None,
    state: GuideState | None,
) -> tuple[list[GuideSummary], PaginationMeta]:
    words = (search or "").casefold().split()
    rows = [
        summary
        for guide in await current_guides(db)
        if all(word in guide.text.casefold() for word in words)
        and (summary := _summary(guide))
        and (group is None or summary.group == group)
        and (state is None or summary.state == state)
    ]
    size = pagination.page_size
    pages = math.ceil(len(rows) / size)
    start = (pagination.page - 1) * size
    return rows[start : start + size], PaginationMeta(
        page=pagination.page,
        page_size=size,
        total_items=len(rows),
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )


async def read_guide(db: AsyncSession, guide_id: str) -> GuideRead:
    original = _original(guide_id)
    row = await _row(db, guide_id)
    guide = combine(original, row)
    editor = row.updated_by_user_id if row else None
    names = await user_names(db, {editor}) if editor else {}
    return GuideRead(
        **_summary(guide).model_dump(),
        content=guide.content,
        is_active=guide.is_active,
        is_edited=guide.is_edited,
        has_update=guide.has_update,
        original_title=original.title,
        original_content=original.content,
        updated_by_name=names.get(editor) if editor else None,
        revision=guide.revision,
    )


async def update_guide(
    db: AsyncSession, actor: FileActor, guide_id: str, data: GuideUpdate
) -> None:
    """Saving also keeps this text when VMIS has changed its own since."""
    actor.require(MANAGE)
    original = _original(guide_id)
    await _save(
        db,
        actor,
        original,
        "updated",
        title=data.title,
        content=data.content,
        is_active=data.is_active,
        revision=data.revision,
    )


async def restore_guide(
    db: AsyncSession, actor: FileActor, guide_id: str, revision: int
) -> None:
    """Use the text that comes with VMIS again. On or off stays as it was."""
    actor.require(MANAGE)
    original = _original(guide_id)
    await _save(
        db,
        actor,
        original,
        "restored",
        title=original.title,
        content=original.content,
        is_active=None,
        revision=revision,
    )


async def _save(
    db: AsyncSession,
    actor: FileActor,
    original: Guide,
    action: str,
    *,
    title: str,
    content: str,
    is_active: bool | None,
    revision: int,
) -> None:
    async with write(db):
        row = await _row(db, original.id, lock=True)
        if (row.revision if row else 0) != revision:
            raise HTTPException(
                409, "Someone else has changed this guide. Reload to see it."
            )
        before = combine(original, row)
        if row is None:
            # Two first edits at once: the unique guide_id refuses the second.
            row = KnowledgeGuide(guide_id=original.id, is_active=True, revision=0)
            db.add(row)
        row.title = title
        row.content = content
        row.is_edited = (title, content) != (original.title, original.content)
        row.base_version = original.version
        if is_active is not None:
            row.is_active = is_active
        after = {
            "name": title,
            "content": content,
            "is_active": row.is_active,
        }
        previous = {
            "name": before.title,
            "content": before.content,
            "is_active": before.is_active,
        }
        changed = sorted(key for key in after if after[key] != previous[key])
        if not changed and not before.has_update:
            await db.rollback()
            return
        row.revision = revision + 1
        row.updated_by_user_id = actor.user_id
        await db.flush()
        # The text itself stays out of the audit log.
        shown = [key for key in changed if key != "content"]
        await capture(
            db,
            actor_user_id=actor.user_id,
            action=f"knowledge_guide_{action}",
            entity_type="knowledge_guide",
            entity_id=row.id,
            changes={
                "changed_fields": changed,
                "before": {key: previous[key] for key in shown},
                "after": {key: after[key] for key in shown},
            },
        )


async def _row(
    db: AsyncSession, guide_id: str, *, lock: bool = False
) -> KnowledgeGuide | None:
    statement = select(KnowledgeGuide).where(KnowledgeGuide.guide_id == guide_id)
    return await db.scalar(statement.with_for_update() if lock else statement)


def _original(guide_id: str) -> Guide:
    if guide := BY_ID.get(guide_id):
        return guide
    raise HTTPException(404, "Guide not found")


def _summary(guide: CurrentGuide) -> GuideSummary:
    state = GuideState.EDITED if guide.is_edited else GuideState.ORIGINAL
    if guide.has_update:
        state = GuideState.UPDATE_AVAILABLE
    if not guide.is_active:
        state = GuideState.OFF
    return GuideSummary(
        id=guide.id,
        title=guide.title,
        group=GROUPS[guide.id],
        state=state,
        url=guide.url,
        limited=bool(guide.original.permissions or guide.original.any_permissions),
        updated_at=guide.updated_at,
    )
