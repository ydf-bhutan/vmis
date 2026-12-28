"""Prepare, review, and export Organization / Institution Y-VIA period reports."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.capture import capture
from app.modules.coordinators.services.scope import area_descendants, organization_scope
from app.modules.events.services.report_export import _plain
from app.modules.files.constants import FileStatus
from app.modules.files.models import File
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.organizations.models import Organization
from app.modules.reports.models import YviaPeriodReport
from app.shared import PaginationMeta, PaginationParams

Status = Literal["DRAFT", "DZONGKHAG_REVIEW", "ADMIN_REVIEW", "RETURNED", "APPROVED"]
NarrativeText = Annotated[
    str, Field(max_length=8000, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
]
Money = Annotated[Decimal, Field(ge=0, le=99999999999, decimal_places=2)]


class PeriodKey(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organization_id: uuid.UUID
    date_from: date
    date_to: date

    @model_validator(mode="after")
    def check_period(self):
        if not 0 <= (self.date_to - self.date_from).days < 366:
            raise ValueError("Choose a reporting period of up to 366 days.")
        return self


class PeriodNarrative(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    overview: NarrativeText = ""
    achievements: NarrativeText = ""
    challenges: NarrativeText = ""
    opportunities: NarrativeText = ""
    upcoming_plans: NarrativeText = ""
    funds_raised: Money | None = None
    funds_received: Money | None = None
    expenditure: Money | None = None
    attachment_file_id: uuid.UUID | None = None


class PeriodSave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: int = Field(ge=0)
    action: Literal["save", "submit", "forward", "return", "approve"]
    narrative: PeriodNarrative | None = None
    comment: str = Field(
        default="", max_length=2000, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$"
    )


class Activity(BaseModel):
    event_id: uuid.UUID
    title: str
    day: date
    location: str
    male: int
    female: int
    total: int
    partners: str
    outcomes: str
    initiative: list[str]
    annexes: list[str]
    shared: bool
    report_available: bool = True


class PeriodEvidence(BaseModel):
    organization: str
    dzongkhags: list[str]
    activities: list[Activity]
    missing_reports: int
    new_volunteers: int
    cumulative_volunteers: int
    new_coordinators: int
    cumulative_coordinators: int
    session_candidates: list["SessionCandidate"] = Field(default_factory=list)


class SessionCandidate(BaseModel):
    event_id: uuid.UUID
    title: str
    day: date


class PeriodAttachment(BaseModel):
    file_id: uuid.UUID
    filename: str
    size_bytes: int


class PeriodReport(BaseModel):
    report_id: uuid.UUID | None = None
    version: int
    status: Status
    organization: str
    prepared_by: str = ""
    submitted_on: date | None = None
    narrative: PeriodNarrative
    attachment: "PeriodAttachment | None" = None
    evidence: PeriodEvidence
    review_comment: str | None = None
    actions: list[str]


class PeriodListItem(PeriodKey):
    report_id: uuid.UUID
    organization: str
    status: Status
    attachment: PeriodAttachment | None = None
    can_delete: bool = False


def _role(actor: WorkflowActor) -> str:
    for role in ("ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"):
        if role in actor.roles:
            return role
    raise HTTPException(403, "An active reporting role is required.")


def _organizations(actor: WorkflowActor):
    actor.require("reports.read")
    role = _role(actor)
    statement = select(Organization)
    if role == "CLUSTER_COORDINATOR":
        statement = statement.where(
            Organization.id.in_(organization_scope(actor.user_id))
        )
    elif role == "DZONGKHAG_COORDINATOR":
        statement = statement.where(
            Organization.location_id.in_(area_descendants(actor.user_id))
        )
    return statement, role


async def _organization(db, actor: WorkflowActor, key: PeriodKey):
    statement, role = _organizations(actor)
    organization = await db.scalar(
        statement.where(Organization.id == key.organization_id)
    )
    if organization is None:
        raise HTTPException(404, "Organization / Institution unavailable.")
    return organization, role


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


_EVENTS = text("""
    SELECT e.id AS event_id, e.title, (e.start_at AT TIME ZONE 'Asia/Thimphu')::date AS day,
      coalesce(nullif(e.venue_name, ''), e.address, '') AS location,
      rep.id AS report_id, rep.activity_partners, rep.activity_key_outcomes,
      rep.initiative_name, rep.initiative_objective, rep.initiative_outcome,
      rep.initiative_value_addition, rep.initiative_status, rep.initiative_ydf_alignment,
      rep.testimonials, rep.media_links,
      ARRAY(SELECT f.original_filename FROM event_report_files arf
            JOIN files f ON f.id=arf.file_id
            WHERE arf.report_id=rep.id AND f.deleted_at IS NULL ORDER BY f.id) AS filenames,
      ARRAY(SELECT l.name FROM event_reporting_dzongkhags ed JOIN locations l ON l.id=ed.dzongkhag_id
            WHERE ed.event_id=e.id ORDER BY l.name) AS dzongkhags,
      (SELECT count(*) > 1 FROM event_organizations eo WHERE eo.event_id=e.id) AS shared,
      att.total, att.male, att.female
    FROM event_organizations affiliation
    JOIN events e ON e.id=affiliation.event_id
    LEFT JOIN event_reports rep ON rep.event_id=e.id AND rep.status IN ('SUBMITTED','APPROVED')
    LEFT JOIN LATERAL (
      SELECT count(*) AS total, count(*) FILTER (WHERE p.gender='MALE') AS male,
             count(*) FILTER (WHERE p.gender='FEMALE') AS female
      FROM event_registrations er
      JOIN users u ON u.id=er.volunteer_user_id
      LEFT JOIN user_profiles p ON p.user_id=u.id
      WHERE er.event_id=e.id AND er.status='REGISTERED' AND er.attendance_status='PRESENT'
        AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
        AND u.deleted_at IS NULL
    ) att ON true
    WHERE affiliation.organization_id=:organization_id
      AND (e.status='COMPLETED' OR (e.status='OPEN' AND e.end_at <= now()))
      AND (e.start_at AT TIME ZONE 'Asia/Thimphu')::date BETWEEN :date_from AND :date_to
    ORDER BY e.start_at,e.id
    LIMIT 501
""")

_REGISTRATIONS = text("""
    WITH volunteer_starts AS (
      SELECT m.user_id, min(greatest(m.joined_at, u.volunteer_enrolled_at)) AS first_at
      FROM organization_memberships m JOIN users u ON u.id=m.user_id
      WHERE m.organization_id=:organization_id AND m.joined_at IS NOT NULL
        AND u.volunteer_enrolled_at IS NOT NULL AND u.deleted_at IS NULL
        AND (m.left_at IS NULL OR m.left_at > greatest(m.joined_at, u.volunteer_enrolled_at))
      GROUP BY m.user_id
    ), coordinator_starts AS (
      SELECT a.user_id, min(a.started_at) AS first_at
      FROM organization_coordinator_assignments a JOIN users u ON u.id=a.user_id
      WHERE a.organization_id=:organization_id AND u.deleted_at IS NULL GROUP BY a.user_id
    )
    SELECT
      (SELECT count(*) FROM volunteer_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date BETWEEN :date_from AND :date_to) AS new_volunteers,
      (SELECT count(*) FROM volunteer_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date <= :date_to) AS cumulative_volunteers,
      (SELECT count(*) FROM coordinator_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date BETWEEN :date_from AND :date_to) AS new_coordinators,
      (SELECT count(*) FROM coordinator_starts WHERE (first_at AT TIME ZONE 'Asia/Thimphu')::date <= :date_to) AS cumulative_coordinators
""")


async def evidence(
    db: AsyncSession, key: PeriodKey, name: str, *, include_unreported: bool = False
) -> PeriodEvidence:
    params = key.model_dump()
    rows = (await db.execute(_EVENTS, params)).mappings().all()
    if len(rows) > 500:
        raise HTTPException(
            422,
            "This period contains more than 500 activities. Choose a shorter period.",
        )
    totals = (await db.execute(_REGISTRATIONS, params)).mappings().one()
    activities = []
    for row in rows:
        if row["report_id"] is None and not include_unreported:
            continue
        activities.append(
            Activity(
                event_id=row["event_id"],
                title=row["title"],
                day=row["day"],
                location=row["location"],
                male=row["male"],
                female=row["female"],
                total=row["total"],
                shared=row["shared"],
                report_available=row["report_id"] is not None,
                partners=_plain(row["activity_partners"]),
                outcomes=_plain(row["activity_key_outcomes"]),
                initiative=[
                    _plain(row[field])
                    for field in (
                        "initiative_name",
                        "initiative_objective",
                        "initiative_outcome",
                        "initiative_value_addition",
                        "initiative_status",
                        "initiative_ydf_alignment",
                    )
                ],
                annexes=[
                    *row["filenames"],
                    *filter(
                        None, [_plain(row["testimonials"]), _plain(row["media_links"])]
                    ),
                ],
            )
        )
    return PeriodEvidence(
        organization=name,
        dzongkhags=sorted({name for row in rows for name in row["dzongkhags"]}),
        activities=activities,
        missing_reports=sum(row["report_id"] is None for row in rows),
        **totals,
    )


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


async def read_period_evidence(
    db, actor: WorkflowActor, key: PeriodKey
) -> PeriodEvidence:
    organization = await programme_organization(db, actor, key.organization_id)
    result = await evidence(db, key, organization.name, include_unreported=True)
    rows = await db.execute(
        text("""
        SELECT e.id AS event_id, e.title,
               min(s.session_date) AS day
        FROM events e
        JOIN event_organizations eo ON eo.event_id=e.id
        JOIN event_sessions s ON s.event_id=e.id
        WHERE eo.organization_id=:organization_id
          AND s.session_date BETWEEN :date_from AND :date_to
          AND e.attendance_finalized_at IS NOT NULL
          AND (e.status='COMPLETED' OR (e.status='OPEN' AND e.end_at <= now()))
          AND NOT EXISTS (SELECT 1 FROM event_organizations other
                          WHERE other.event_id=e.id AND other.organization_id<>eo.organization_id)
        GROUP BY e.id
        ORDER BY day, e.id
        LIMIT 501
    """),
        key.model_dump(),
    )
    result.session_candidates = [SessionCandidate(**row) for row in rows.mappings()]
    if len(result.session_candidates) > 500:
        raise HTTPException(422, "Choose a shorter period to view session evidence.")
    return result


def programme_organizations(actor: WorkflowActor):
    actor.require("reports.read")
    statement = select(Organization).where(Organization.status == "ACTIVE")
    if _role(actor) != "ADMIN":
        statement = statement.where(
            Organization.id.in_(organization_scope(actor.user_id))
            | Organization.location_id.in_(area_descendants(actor.user_id))
        )
    return statement


async def programme_organization(db, actor: WorkflowActor, organization_id: uuid.UUID):
    organization = await db.scalar(
        programme_organizations(actor).where(Organization.id == organization_id)
    )
    if organization is None:
        raise HTTPException(404, "Organization / Institution unavailable.")
    return organization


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
