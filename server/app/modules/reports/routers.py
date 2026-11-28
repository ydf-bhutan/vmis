import csv
import io
import uuid
import zipfile
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Literal
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.reports import repositories as repo
from app.modules.reports.consolidation import (
    delete_consolidated_report,
    preview_consolidated_report,
    read_consolidated_report,
    review_consolidated_report,
    save_consolidated_report,
)
from app.modules.reports.repositories import ReportScope
from app.modules.reports.schemas import (
    ConsolidatedPreview,
    ConsolidatedReportInput,
    ConsolidatedReportRead,
    ConsolidatedTransitionInput,
    ReportFilters,
    ReportsOverview,
    ReportTransitionInput,
    ReportTransitionRead,
    SystemReportInput,
    SystemReportListItem,
    SystemReportRead,
)
from app.modules.reports.services import transition_report
from app.modules.reports.system_reports import (
    delete_system_report,
    get_system_report,
    list_system_reports,
    save_system_report,
)
from app.shared import (
    ApiResponse,
    PaginatedApiResponse,
    PaginationParams,
    pagination_params,
)

router = APIRouter(prefix="/api/v1/admin/reports", tags=["administrator-reports"])

ReportKind = Literal[
    "volunteers",
    "events",
    "schools",
    "skills",
    "clusters",
    "dzongkhags",
    "submissions",
    "consolidated",
    "mine",
]

ROLE_KINDS = {
    "ADMIN": {
        "volunteers",
        "events",
        "schools",
        "skills",
        "clusters",
        "dzongkhags",
        "submissions",
        "consolidated",
    },
    "DZONGKHAG_COORDINATOR": {
        "volunteers",
        "events",
        "schools",
        "skills",
        "clusters",
        "submissions",
        "consolidated",
    },
    "CLUSTER_COORDINATOR": {"volunteers", "events", "schools", "skills", "mine"},
}


def report_scope(actor: WorkflowActor, kind: str | None = None) -> ReportScope:
    role: Literal["ADMIN", "DZONGKHAG_COORDINATOR", "CLUSTER_COORDINATOR"]
    if "ADMIN" in actor.roles:
        role = "ADMIN"
    elif "DZONGKHAG_COORDINATOR" in actor.roles:
        role = "DZONGKHAG_COORDINATOR"
    elif "CLUSTER_COORDINATOR" in actor.roles:
        role = "CLUSTER_COORDINATOR"
    else:
        raise HTTPException(403, "An active reporting role is required")
    if kind is not None and kind not in ROLE_KINDS[role]:
        raise HTTPException(403, "Report access is outside your assigned role")
    return ReportScope(user_id=actor.user_id, role=role, actor=actor)


def private(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


def export_cell(value: object) -> object:
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


def docx_content(title: str, paragraphs: list[str]) -> bytes:
    content = "".join(
        f'<w:p><w:r><w:t xml:space="preserve">{escape(value)}</w:t></w:r></w:p>'
        for value in [title, *paragraphs]
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{content}<w:sectPr/></w:body></w:document>"
    )
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        package.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>",
        )
        package.writestr("word/document.xml", document)
    return output.getvalue()


@router.get("/system", response_model=PaginatedApiResponse[SystemReportListItem])
async def list_system_report_records(
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
    search: str | None = Query(default=None, max_length=200),
    date_from: date | None = None,
    date_to: date | None = None,
):
    private(response)
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    data, meta = await list_system_reports(
        db, actor, pagination, search, date_from, date_to
    )
    return PaginatedApiResponse(
        message="System reports retrieved", data=data, meta=meta
    )


@router.post("/system", response_model=ApiResponse[SystemReportRead])
async def create_system_report_record(
    data: SystemReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    saved = await save_system_report(db, actor, data)
    return ApiResponse(message="System report generated and saved", data=saved)


@router.get("/system/{report_id}", response_model=ApiResponse[SystemReportRead])
async def read_system_report_record(
    report_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await get_system_report(db, actor, report_id))


@router.put("/system/{report_id}", response_model=ApiResponse[SystemReportRead])
async def update_system_report_record(
    report_id: uuid.UUID,
    data: SystemReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    saved = await save_system_report(db, actor, data, report_id)
    return ApiResponse(message="System report updated", data=saved)


@router.delete("/system/{report_id}", status_code=204)
async def remove_system_report_record(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    await delete_system_report(db, actor, report_id)


@router.get("/system/{report_id}/export.xlsx")
async def export_system_report_workbook(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report = await get_system_report(db, actor, report_id)
    workbook = Workbook(write_only=True)
    summary = workbook.create_sheet("Summary")
    summary.append(["System report", export_cell(report.title)])
    summary.append(["Period", report.date_from.isoformat(), report.date_to.isoformat()])
    summary.append(["Generated at", report.generated_at.isoformat()])
    summary.append(["Conclusions", export_cell(report.conclusions)])
    summary.append([])
    summary.append(["Metric", "Value"])
    for metric in report.snapshot.metrics:
        summary.append([metric.label, metric.value])
    trends = workbook.create_sheet("Trends")
    trends.append(["Period", "Events", "Registrations", "Participation"])
    for point in report.snapshot.trends:
        trends.append(
            [point.period, point.events, point.registrations, point.participation]
        )
    achievement_trends = workbook.create_sheet("Skills and achievements")
    achievement_trends.append(["Period", "Verified skills", "Verified achievements"])
    for achievement in report.snapshot.verified_achievement_trends:
        achievement_trends.append(
            [achievement.period, achievement.skills, achievement.achievements]
        )
    for title, points in (
        ("Dzongkhags", report.snapshot.top_dzongkhags),
        ("Organizations", report.snapshot.top_organizations),
        ("Categories", report.snapshot.events_by_category),
        ("Verified achievements", report.snapshot.verified_achievements),
    ):
        sheet = workbook.create_sheet(title)
        sheet.append(["Name", "Value"])
        for breakdown in points:
            sheet.append([export_cell(breakdown.label), breakdown.value])
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="vmis-system-report-{report_id}.xlsx"',
        },
    )


@router.get("/system/{report_id}/export.docx")
async def export_system_report_docx(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report = await get_system_report(db, actor, report_id)
    paragraphs = [
        (report.title, "Title"),
        (
            f"Reporting period: {report.date_from.isoformat()} to {report.date_to.isoformat()} ({report.period})",
            "Normal",
        ),
        (f"Generated: {report.generated_at.isoformat()}", "Normal"),
        ("Conclusions and analysis", "Heading1"),
        (report.conclusions, "Normal"),
        ("System summary", "Heading1"),
    ]
    for metric in report.snapshot.metrics:
        paragraphs.append((f"{metric.label}: {metric.value}", "Normal"))
    for heading, points in (
        ("Dzongkhag comparisons", report.snapshot.top_dzongkhags),
        ("Organization / Institution comparisons", report.snapshot.top_organizations),
        ("Event categories", report.snapshot.events_by_category),
        ("Verified skills and achievements", report.snapshot.verified_achievements),
    ):
        if points:
            paragraphs.append((heading, "Heading1"))
            for point in points:
                paragraphs.append((f"{point.label}: {point.value}", "Normal"))
    if report.snapshot.trends:
        paragraphs.append(("Event and participation trends", "Heading1"))
        paragraphs.append(
            ("Period | Events | Registrations | Verified participation", "Normal")
        )
        for trend in report.snapshot.trends:
            paragraphs.append(
                (
                    f"{trend.period} | {trend.events} | {trend.registrations} | {trend.participation}",
                    "Normal",
                )
            )
    if report.snapshot.verified_achievement_trends:
        paragraphs.append(("Verified skills and achievements over time", "Heading1"))
        for achievement in report.snapshot.verified_achievement_trends:
            paragraphs.append(
                (
                    f"{achievement.period} | {achievement.skills} verified skills | {achievement.achievements} verified achievements",
                    "Normal",
                )
            )
    body = "".join(
        f'<w:p><w:pPr><w:pStyle w:val="{style}"/></w:pPr><w:r><w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'
        for text, style in paragraphs
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{body}<w:sectPr><w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/>'
        "</w:sectPr></w:body></w:document>"
    )
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
            "</Types>",
        )
        package.writestr(
            "_rels/.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>",
        )
        package.writestr("word/document.xml", document_xml)
        package.writestr(
            "word/_rels/document.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            "</Relationships>",
        )
        package.writestr(
            "word/styles.xml",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:rPr><w:sz w:val="22"/></w:rPr></w:style>'
            '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style>'
            '<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:qFormat/><w:rPr><w:b/><w:sz w:val="28"/></w:rPr></w:style>'
            "</w:styles>",
        )
    return StreamingResponse(
        io.BytesIO(output.getvalue()),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="vmis-system-report-{report_id}.docx"',
        },
    )


@router.get("/consolidated/preview", response_model=ApiResponse[ConsolidatedPreview])
async def preview_consolidated(
    dzongkhag_id: uuid.UUID,
    date_from: date,
    date_to: date,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    data = await preview_consolidated_report(
        db,
        actor=actor,
        dzongkhag_id=dzongkhag_id,
        date_from=date_from,
        date_to=date_to,
    )
    return ApiResponse(data=data)


@router.post("/consolidated", response_model=ApiResponse[ConsolidatedReportRead])
async def create_consolidated(
    data: ConsolidatedReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    saved = await save_consolidated_report(db, data, actor)
    return ApiResponse(message="Consolidated report saved", data=saved)


@router.get(
    "/consolidated/{report_id}", response_model=ApiResponse[ConsolidatedReportRead]
)
async def get_consolidated(
    report_id: uuid.UUID,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    return ApiResponse(data=await read_consolidated_report(db, report_id, actor))


@router.put(
    "/consolidated/{report_id}", response_model=ApiResponse[ConsolidatedReportRead]
)
async def update_consolidated(
    report_id: uuid.UUID,
    data: ConsolidatedReportInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    saved = await save_consolidated_report(db, data, actor, report_id)
    return ApiResponse(message="Consolidated report saved", data=saved)


@router.post(
    "/consolidated/{report_id}/transition",
    response_model=ApiResponse[ConsolidatedReportRead],
)
async def transition_consolidated(
    report_id: uuid.UUID,
    data: ConsolidatedTransitionInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    report_scope(actor, "consolidated")
    saved = await review_consolidated_report(
        db, report_id, data.action, data.comment, actor
    )
    return ApiResponse(message="Consolidated report workflow updated", data=saved)


@router.delete("/consolidated/{report_id}", status_code=204)
async def remove_consolidated(
    report_id: uuid.UUID,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report_scope(actor, "consolidated")
    await delete_consolidated_report(db, report_id, actor)


@router.get("/overview", response_model=ApiResponse[ReportsOverview])
async def get_overview(
    response: Response,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    event_status: str | None = Query(default=None, max_length=30),
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    scope = report_scope(actor)
    filters = ReportFilters(
        period=period,
        date_from=date_from,
        date_to=date_to,
        organization_id=organization_id,
        dzongkhag_id=dzongkhag_id,
        event_type_id=event_type_id,
        event_status=event_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    return ApiResponse(data=await repo.overview(db, filters, scope))


@router.get("/{kind}", response_model=PaginatedApiResponse)
async def list_report_rows(
    kind: ReportKind,
    response: Response,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    event_status: str | None = Query(default=None, max_length=30),
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    pagination: PaginationParams = Depends(pagination_params),
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    scope = report_scope(actor, kind)
    filters = ReportFilters(
        period=period,
        date_from=date_from,
        date_to=date_to,
        organization_id=organization_id,
        dzongkhag_id=dzongkhag_id,
        event_type_id=event_type_id,
        event_status=event_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    rows, meta = await repo.rows(
        db,
        kind,
        pagination,
        filters=filters,
        search=search,
        sort_order=sort_order,
        scope=scope,
    )
    return PaginatedApiResponse(
        data=rows, meta=meta, message=f"{kind.title()} report retrieved"
    )


@router.post(
    "/{report_id}/transition", response_model=ApiResponse[ReportTransitionRead]
)
async def change_report_status(
    report_id: uuid.UUID,
    data: ReportTransitionInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    scope = report_scope(actor)
    report = await transition_report(
        db,
        report_id,
        data.action,
        data.comment,
        actor,
        scope,
    )
    return ApiResponse(
        message="Report workflow updated",
        data=ReportTransitionRead(
            id=report.id, status=report.status, workflow_stage=report.workflow_stage
        ),
    )


@router.get("/export/{kind}.csv")
async def export_report_rows(
    kind: ReportKind,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    event_status: str | None = Query(default=None, max_length=30),
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    scope = report_scope(actor, kind)
    filters = ReportFilters(
        period=period,
        date_from=date_from,
        date_to=date_to,
        organization_id=organization_id,
        dzongkhag_id=dzongkhag_id,
        event_type_id=event_type_id,
        event_status=event_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")

    async def content() -> AsyncIterator[str]:
        page = 1
        columns: list[str] | None = None
        while True:
            batch, meta = await repo.rows(
                db,
                kind,
                PaginationParams(page=page, page_size=100),
                filters=filters,
                search=search,
                sort_order=sort_order,
                scope=scope,
            )
            if columns is None:
                columns = list(batch[0].values) if batch else []
                buffer = io.StringIO()
                csv.writer(buffer).writerow(
                    ["id", "name", "context", "status", *columns]
                )
                yield buffer.getvalue()
            for row in batch:
                buffer = io.StringIO()
                csv.writer(buffer).writerow(
                    [
                        str(row.id),
                        export_cell(row.primary),
                        export_cell(row.secondary or ""),
                        export_cell(row.status or ""),
                        *(export_cell(row.values.get(column)) for column in columns),
                    ]
                )
                yield buffer.getvalue()
            if not meta.has_next:
                break
            page += 1

    stamp = datetime.now(UTC).date().isoformat()
    return StreamingResponse(
        content(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="vmis-{kind}-report-{stamp}.csv"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/export/{kind}.xlsx")
async def export_report_workbook(
    kind: ReportKind,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    event_status: str | None = Query(default=None, max_length=30),
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    scope = report_scope(actor, kind)
    filters = ReportFilters(
        period=period,
        date_from=date_from,
        date_to=date_to,
        organization_id=organization_id,
        dzongkhag_id=dzongkhag_id,
        event_type_id=event_type_id,
        event_status=event_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("VMIS report")
    columns: list[str] | None = None
    page = 1
    while True:
        batch, meta = await repo.rows(
            db,
            kind,
            PaginationParams(page=page, page_size=100),
            filters=filters,
            search=search,
            sort_order=sort_order,
            scope=scope,
        )
        if columns is None:
            columns = list(batch[0].values) if batch else []
            header = ["ID", "Name", "Context", "Status", *columns]
            cells = []
            for value in header:
                cell = WriteOnlyCell(sheet, value=value)
                cell.font = Font(bold=True)
                cells.append(cell)
            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = f"A1:{get_column_letter(len(header))}1"
            sheet.append(cells)
        for row in batch:
            sheet.append(
                [
                    str(row.id),
                    export_cell(row.primary),
                    export_cell(row.secondary or ""),
                    export_cell(row.status or ""),
                    *(export_cell(row.values.get(column)) for column in columns),
                ]
            )
        if not meta.has_next:
            break
        page += 1

    content = io.BytesIO()
    workbook.save(content)
    stamp = datetime.now(UTC).date().isoformat()
    return Response(
        content=content.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": (
                f'attachment; filename="vmis-{kind}-report-{stamp}.xlsx"'
            ),
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/export/{kind}.docx")
async def export_report_docx(
    kind: ReportKind,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    event_status: str | None = Query(default=None, max_length=30),
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    scope = report_scope(actor, kind)
    filters = ReportFilters(
        period=period,
        date_from=date_from,
        date_to=date_to,
        organization_id=organization_id,
        dzongkhag_id=dzongkhag_id,
        event_type_id=event_type_id,
        event_status=event_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    paragraphs = [f"Reporting period: {date_from or 'all'} to {date_to or 'all'}"]
    page = 1
    while True:
        batch, meta = await repo.rows(
            db,
            kind,
            PaginationParams(page=page, page_size=100),
            filters=filters,
            search=search,
            sort_order=sort_order,
            scope=scope,
        )
        for row in batch:
            values = " | ".join(
                f"{key}: {value}"
                for key, value in row.values.items()
                if value is not None
            )
            paragraphs.append(
                " | ".join(
                    filter(None, [row.primary, row.secondary, row.status, values])
                )
            )
        if not meta.has_next:
            break
        page += 1
    stamp = datetime.now(UTC).date().isoformat()
    return Response(
        content=docx_content(f"VMIS {kind.title()} report", paragraphs),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="vmis-{kind}-report-{stamp}.docx"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
