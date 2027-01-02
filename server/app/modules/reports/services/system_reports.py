import uuid
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.models import SystemReport
from app.modules.reports.repositories import overview as repo
from app.modules.reports.repositories.queries import ReportScope, search_pattern
from app.modules.reports.schemas.report import (
    ReportFilters,
    ReportsOverview,
    SystemReportInput,
    SystemReportListItem,
    SystemReportRead,
)
from app.shared import PaginationMeta, PaginationParams


def _require_admin(actor: WorkflowActor) -> None:
    if "ADMIN" not in actor.roles:
        raise HTTPException(403, "Only an Administrator can manage system reports")


def _list_item(report: SystemReport) -> SystemReportListItem:
    return SystemReportListItem(
        id=report.id,
        title=report.title,
        period=report.period,
        date_from=report.date_from,
        date_to=report.date_to,
        conclusions=report.conclusions,
        generated_at=report.generated_at,
        updated_at=report.updated_at,
    )


def _read(report: SystemReport) -> SystemReportRead:
    return SystemReportRead(
        **_list_item(report).model_dump(),
        snapshot=ReportsOverview.model_validate(report.snapshot),
    )


async def list_system_reports(
    db: AsyncSession,
    actor: WorkflowActor,
    pagination: PaginationParams,
    search: str | None,
    date_from=None,
    date_to=None,
) -> tuple[list[SystemReportListItem], PaginationMeta]:
    _require_admin(actor)
    statement = select(SystemReport)
    if search:
        pattern = search_pattern(search)
        statement = statement.where(
            or_(
                SystemReport.title.ilike(pattern),
                SystemReport.conclusions.ilike(pattern),
            )
        )
    if date_from is not None:
        statement = statement.where(SystemReport.date_to >= date_from)
    if date_to is not None:
        statement = statement.where(SystemReport.date_from <= date_to)
    total = int(
        await db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    )
    reports = list(
        (
            await db.scalars(
                statement.order_by(
                    SystemReport.updated_at.desc(), SystemReport.id.desc()
                )
                .offset(pagination.offset)
                .limit(pagination.page_size)
            )
        ).all()
    )
    import math

    pages = math.ceil(total / pagination.page_size)
    return [_list_item(report) for report in reports], PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )


async def get_system_report(
    db: AsyncSession, actor: WorkflowActor, report_id: uuid.UUID
) -> SystemReportRead:
    _require_admin(actor)
    report = await db.get(SystemReport, report_id)
    if report is None:
        raise HTTPException(404, "System report not found")
    return _read(report)


async def save_system_report(
    db: AsyncSession,
    actor: WorkflowActor,
    data: SystemReportInput,
    report_id: uuid.UUID | None = None,
) -> SystemReportRead:
    _require_admin(actor)
    if data.date_from > data.date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    if not data.title.strip():
        raise HTTPException(422, "Enter a report title")
    if len(data.conclusions.strip()) < 3:
        raise HTTPException(422, "Add at least one conclusion or analysis note")

    filters = ReportFilters(
        period=data.period,
        date_from=data.date_from,
        date_to=data.date_to,
    )
    overview = await repo.overview(
        db, filters, ReportScope(user_id=actor.user_id, role="ADMIN", actor=actor)
    )
    async with mutation(db):
        report = None
        if report_id is not None:
            report = await db.scalar(
                select(SystemReport)
                .where(SystemReport.id == report_id)
                .with_for_update()
            )
            if report is None:
                raise HTTPException(404, "System report not found")
        if report is None:
            report = SystemReport(
                created_by_user_id=actor.user_id,
                title=data.title.strip(),
                period=data.period,
                date_from=data.date_from,
                date_to=data.date_to,
                conclusions=data.conclusions.strip(),
                snapshot=overview.model_dump(mode="json"),
                generated_at=datetime.now(UTC),
            )
            db.add(report)
        else:
            report.title = data.title.strip()
            report.period = data.period
            report.date_from = data.date_from
            report.date_to = data.date_to
            report.conclusions = data.conclusions.strip()
            report.snapshot = overview.model_dump(mode="json")
            report.generated_at = datetime.now(UTC)
        await db.flush()
        await emit(
            db,
            actor,
            "system_report",
            report.id,
            "create" if report_id is None else "update",
            data={"generated_at": report.generated_at.isoformat()},
            recorder=capture,
        )
    return _read(report)


async def delete_system_report(
    db: AsyncSession, actor: WorkflowActor, report_id: uuid.UUID
) -> None:
    _require_admin(actor)
    report = await db.scalar(
        select(SystemReport).where(SystemReport.id == report_id).with_for_update()
    )
    if report is None:
        raise HTTPException(404, "System report not found")
    async with mutation(db):
        await emit(db, actor, "system_report", report.id, "delete", recorder=capture)
        await db.delete(report)
