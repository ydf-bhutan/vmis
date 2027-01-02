"""Prepare, review, and export Organization / Institution Y-VIA period reports."""

import uuid
from datetime import UTC, datetime
from typing import cast
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.schemas.file import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.organizations.models import Organization
from app.modules.reports.models import YviaPeriodReport
from app.modules.reports.schemas.yvia_period import (
    PeriodAttachment,
    PeriodEvidence,
    PeriodKey,
    PeriodListItem,
    PeriodNarrative,
    PeriodReport,
    PeriodSave,
    Status,
)
from app.modules.reports.services.yvia_evidence import (
    _organization,
    _organizations,
    evidence,
)
from app.shared import PaginationMeta, PaginationParams


async def list_periods(db, actor: WorkflowActor, pagination: PaginationParams):
    organizations, role = _organizations(actor)
    scoped = organizations.with_only_columns(Organization.id)
    statement = (
        select(YviaPeriodReport, Organization.name)
        .join(Organization, Organization.id == YviaPeriodReport.organization_id)
        .where(YviaPeriodReport.organization_id.in_(scoped))
    )
    if role != "CLUSTER_COORDINATOR":
        statement = statement.where(YviaPeriodReport.status != "DRAFT")
    total = await db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    pending_status = {
        "CLUSTER_COORDINATOR": "RETURNED",
        "DZONGKHAG_COORDINATOR": "DZONGKHAG_REVIEW",
        "ADMIN": "ADMIN_REVIEW",
    }[role]
    rows = (
        await db.execute(
            statement.order_by(
                (YviaPeriodReport.status == pending_status).desc(),
                YviaPeriodReport.updated_at.desc(),
                YviaPeriodReport.id.desc(),
            )
            .offset(pagination.offset)
            .limit(pagination.page_size)
        )
    ).all()
    file_ids = {
        uuid.UUID(file_id)
        for report, _ in rows
        if (file_id := (report.narrative or {}).get("attachment_file_id"))
    }
    attachments = {}
    if file_ids:
        files = await db.execute(
            select(File.id, File.original_filename, File.size_bytes).where(
                File.id.in_(file_ids),
                File.status == FileStatus.READY,
                File.deleted_at.is_(None),
            )
        )
        attachments = {
            file_id: PeriodAttachment(file_id=file_id, filename=name, size_bytes=size)
            for file_id, name, size in files
            if size
        }
    pages = (total + pagination.page_size - 1) // pagination.page_size
    return [
        PeriodListItem(
            report_id=report.id,
            organization_id=report.organization_id,
            organization=name,
            date_from=report.date_from,
            date_to=report.date_to,
            status=report.status,
            can_delete=(
                role == "CLUSTER_COORDINATOR"
                and report.created_by_user_id == actor.user_id
                and report.status in {"DRAFT", "RETURNED"}
            ),
            attachment=attachments.get(
                uuid.UUID(report.narrative["attachment_file_id"])
                if (report.narrative or {}).get("attachment_file_id")
                else None
            ),
        )
        for report, name in rows
    ], PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )


def allowed_actions(role: str, status: str) -> list[str]:
    if role == "CLUSTER_COORDINATOR" and status in {"DRAFT", "RETURNED"}:
        return ["save", "submit"]
    if role == "DZONGKHAG_COORDINATOR" and status == "DZONGKHAG_REVIEW":
        return ["forward", "return"]
    if role == "ADMIN" and status == "ADMIN_REVIEW":
        return ["approve", "return"]
    return []


def _condition(key: PeriodKey, report_id: uuid.UUID | None = None):
    conditions = (
        YviaPeriodReport.organization_id == key.organization_id,
        YviaPeriodReport.date_from == key.date_from,
        YviaPeriodReport.date_to == key.date_to,
    )
    if report_id is not None:
        return (*conditions, YviaPeriodReport.id == report_id)
    return conditions


async def _read(db, key: PeriodKey, organization, role: str, row) -> PeriodReport:
    if row is not None and row.status == "DRAFT" and role != "CLUSTER_COORDINATOR":
        row = None
    status = cast(Status, row.status if row else "DRAFT")
    snapshot = row.snapshot if row else None
    narrative = (
        PeriodNarrative.model_validate(row.narrative) if row else PeriodNarrative()
    )
    attachment = None
    if narrative.attachment_file_id:
        file = await db.scalar(
            select(File).where(
                File.id == narrative.attachment_file_id,
                File.status == FileStatus.READY,
                File.deleted_at.is_(None),
            )
        )
        if file and file.size_bytes:
            attachment = PeriodAttachment(
                file_id=file.id,
                filename=file.original_filename,
                size_bytes=file.size_bytes,
            )
    view = (
        PeriodEvidence.model_validate(snapshot["evidence"])
        if snapshot
        else await evidence(db, key, organization.name)
    )
    return PeriodReport(
        report_id=row.id if row else None,
        version=row.version if row else 0,
        status=status,
        organization=organization.name,
        narrative=narrative,
        attachment=attachment,
        review_comment=row.review_comment if row else None,
        evidence=view,
        prepared_by=snapshot.get("prepared_by", "") if snapshot else "",
        submitted_on=snapshot.get("submitted_on") if snapshot else None,
        actions=allowed_actions(role, status),
    )


async def read_period(
    db,
    actor: WorkflowActor,
    key: PeriodKey,
    report_id: uuid.UUID | None = None,
) -> PeriodReport:
    organization, role = await _organization(db, actor, key)
    if report_id is None and role != "CLUSTER_COORDINATOR":
        raise HTTPException(422, "Choose a saved report from the report list.")
    row = (
        await db.scalar(select(YviaPeriodReport).where(*_condition(key, report_id)))
        if report_id is not None
        else None
    )
    if report_id is not None and row is None:
        raise HTTPException(404, "Report not found.")
    if row is not None and row.status == "DRAFT" and role != "CLUSTER_COORDINATOR":
        raise HTTPException(404, "Report not found.")
    return await _read(db, key, organization, role, row)


async def save_period(
    db,
    actor: WorkflowActor,
    key: PeriodKey,
    data: PeriodSave,
    files: FileService,
    report_id: uuid.UUID | None = None,
) -> PeriodReport:
    organization, role = await _organization(db, actor, key)
    async with mutation(db):
        if report_id is None:
            if (
                role != "CLUSTER_COORDINATOR"
                or data.action not in {"save", "submit"}
                or data.version != 0
            ):
                raise HTTPException(422, "Choose a saved report or create a new one.")
            row = YviaPeriodReport(
                id=uuid.uuid4(),
                **key.model_dump(),
                created_by_user_id=actor.user_id,
                narrative={},
                version=1,
            )
            db.add(row)
            await db.flush()
            expected = 1
        else:
            expected = data.version
            row = await db.scalar(
                select(YviaPeriodReport)
                .where(*_condition(key, report_id))
                .with_for_update()
            )
        if row is None or data.action not in allowed_actions(role, row.status):
            raise HTTPException(
                403, "This action is unavailable for the current report."
            )
        if row.version != expected:
            raise HTTPException(409, "The report changed. Reload before saving.")
        if data.action in {"save", "submit"}:
            if data.narrative is None:
                raise HTTPException(422, "Upload the reporting document.")
            previous_file_id = (row.narrative or {}).get("attachment_file_id")
            next_file_id = data.narrative.attachment_file_id
            if data.action == "submit" and next_file_id is None:
                raise HTTPException(422, "Upload a PDF report before submitting.")
            if next_file_id and str(next_file_id) != str(previous_file_id):
                uploaded = await files.require_attachable_file(
                    actor,
                    next_file_id,
                    allowed_purposes={"GENERAL_PRIVATE_DOCUMENT"},
                )
                if (
                    not uploaded.is_temporary
                    or uploaded.detected_mime_type != "application/pdf"
                    or not uploaded.original_filename.lower().endswith(".pdf")
                    or not uploaded.size_bytes
                    or uploaded.size_bytes > 10 * 1024 * 1024
                ):
                    raise HTTPException(
                        422, "Attach a newly uploaded, verified PDF up to 10 MB."
                    )
                await files.promote_file(
                    actor,
                    next_file_id,
                    allowed_purposes={"GENERAL_PRIVATE_DOCUMENT"},
                )
            if previous_file_id and str(next_file_id) != str(previous_file_id):
                previous = await db.scalar(
                    select(File)
                    .where(File.id == uuid.UUID(str(previous_file_id)))
                    .with_for_update()
                )
                if previous and previous.deleted_at is None:
                    retired = datetime.now(UTC)
                    previous.status = FileStatus.DELETED
                    previous.deleted_at = retired
                    previous.is_temporary = True
                    previous.expires_at = retired
            row.narrative = data.narrative.model_dump(mode="json")
        if data.action == "submit":
            assert data.narrative is not None
            captured = await evidence(db, key, organization.name)
            author = await db.scalar(
                text(
                    "SELECT coalesce(p.full_name,u.username) FROM users u LEFT JOIN user_profiles p ON p.user_id=u.id WHERE u.id=:actor"
                ),
                {"actor": actor.user_id},
            )
            today = datetime.now(ZoneInfo("Asia/Thimphu")).date()
            row.snapshot = {
                "evidence": captured.model_dump(mode="json"),
                "prepared_by": author,
                "submitted_on": str(today),
            }
        if data.action == "return" and not data.comment.strip():
            raise HTTPException(422, "Give a reason for returning the report.")
        row.status = {
            "save": row.status,
            "submit": "DZONGKHAG_REVIEW",
            "forward": "ADMIN_REVIEW",
            "return": "RETURNED",
            "approve": "APPROVED",
        }[data.action]
        if data.action == "return":
            row.review_comment = data.comment.strip()
            row.snapshot = None
        elif data.action == "submit":
            row.review_comment = None
        row.version += 1
        await db.flush()
        await emit(
            db,
            actor,
            "yvia_period_report",
            row.id,
            data.action,
            data={"status": row.status},
            recorder=capture,
        )
    return await _read(db, key, organization, role, row)


async def download_attachment(
    db,
    actor: WorkflowActor,
    key: PeriodKey,
    report_id: uuid.UUID,
    files: FileService,
) -> DownloadResponse:
    _, role = await _organization(db, actor, key)
    row = await db.scalar(select(YviaPeriodReport).where(*_condition(key, report_id)))
    if row is None or (role != "CLUSTER_COORDINATOR" and row.status == "DRAFT"):
        raise HTTPException(404, "Report document not found.")
    file_id = (row.narrative or {}).get("attachment_file_id")
    if not file_id:
        raise HTTPException(404, "No report document has been uploaded.")
    identifier = uuid.UUID(str(file_id))

    async def authorize(file: File) -> bool:
        return (
            file.id == identifier
            and file.purpose == "GENERAL_PRIVATE_DOCUMENT"
            and file.status == FileStatus.READY
            and file.detected_mime_type == "application/pdf"
            and not file.is_temporary
            and file.deleted_at is None
            and file.uploaded_by_user_id is not None
        )

    return await files.create_domain_download_url(
        identifier, actor=actor, authorize=authorize
    )


async def delete_period(
    db: AsyncSession,
    actor: WorkflowActor,
    key: PeriodKey,
    report_id: uuid.UUID,
) -> None:
    _, role = await _organization(db, actor, key)
    if role != "CLUSTER_COORDINATOR":
        raise HTTPException(
            403, "Only the submitting Cluster Coordinator can delete this report."
        )
    async with mutation(db):
        row = await db.scalar(
            select(YviaPeriodReport)
            .where(*_condition(key, report_id))
            .with_for_update()
        )
        if row is None or row.created_by_user_id != actor.user_id:
            raise HTTPException(404, "Report not found.")
        if row.status not in {"DRAFT", "RETURNED"}:
            raise HTTPException(409, "Only a draft or returned report can be deleted.")
        attachment_id = (row.narrative or {}).get("attachment_file_id")
        if attachment_id:
            file = await db.scalar(
                select(File)
                .where(File.id == uuid.UUID(str(attachment_id)))
                .with_for_update()
            )
            if file is not None and file.deleted_at is None:
                retired = datetime.now(UTC)
                file.status = FileStatus.DELETED
                file.deleted_at = retired
                file.is_temporary = True
                file.expires_at = retired
        await emit(
            db, actor, "yvia_period_report", row.id, "delete_draft", recorder=capture
        )
        await db.delete(row)
