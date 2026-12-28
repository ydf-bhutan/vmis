import asyncio
import csv
import io
import uuid
import zipfile
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from xml.sax.saxutils import escape

from fastapi import (
    APIRouter,
    Depends,
    Header,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
)
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db
from app.modules.audit.capture import record_access
from app.modules.files.routers.dependencies import get_file_service
from app.modules.files.schemas import DownloadResponse
from app.modules.files.services import FileService
from app.modules.onboarding.services.common import (
    WorkflowActor,
    require_actor_permission,
)
from app.modules.permissions.services.authorization import bearer
from app.modules.reports import repositories as repo
from app.modules.reports.annual_work_plan import (
    PlanInput,
    PlanView,
    build_plan_workbook,
    read_plan,
    save_plan,
)
from app.modules.reports.consolidation import (
    delete_consolidated_report,
    preview_consolidated_report,
    read_consolidated_report,
    review_consolidated_report,
    save_consolidated_report,
)
from app.modules.reports.schemas import (
    ConsolidatedPreview,
    ConsolidatedReportInput,
    ConsolidatedReportRead,
    ConsolidatedTransitionInput,
    PdfExportInput,
    ReportFilters,
    ReportsOverview,
    ReportTransitionInput,
    ReportTransitionRead,
    SystemReportInput,
    SystemReportListItem,
    SystemReportRead,
)
from app.modules.reports.scope import report_scope
from app.modules.reports.services import transition_report
from app.modules.reports.system_reports import (
    delete_system_report,
    get_system_report,
    list_system_reports,
    save_system_report,
)
from app.modules.reports.upshift import (
    MonthKey,
    SessionEvidence,
    SessionEvidenceRequest,
    UpshiftInput,
    UpshiftReport,
    read_upshift,
    save_upshift,
    session_evidence,
)
from app.modules.reports.upshift_exports import monthly_pptx, progress_docx
from app.modules.reports.vimo import DraftOverview, draft_overview
from app.modules.reports.yvia_export import build_period_docx
from app.modules.reports.yvia_period import (
    PeriodKey,
    PeriodListItem,
    PeriodReport,
    PeriodSave,
    delete_period,
    download_attachment,
    list_periods,
    read_period,
    save_period,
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
    response = StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="vmis-system-report-{report_id}.xlsx"',
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "system_report",
        report_id,
        {"format": "xlsx", "kind": "system"},
    )
    return response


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
    response = StreamingResponse(
        io.BytesIO(output.getvalue()),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Cache-Control": "no-store",
            "Content-Disposition": f'attachment; filename="vmis-system-report-{report_id}.docx"',
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "system_report",
        report_id,
        {"format": "docx", "kind": "system"},
    )
    return response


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
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    report_status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"] | None = None,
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
        gender=gender,
        volunteer_status=volunteer_status,
        organization_type_id=organization_type_id,
        report_status=report_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    return ApiResponse(data=await repo.overview(db, filters, scope))


@router.post("/pdf-exports", status_code=204)
async def record_pdf_export(
    data: PdfExportInput,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    """Record a report PDF before the browser creates it."""
    if data.report_id is not None:
        await get_system_report(db, actor, data.report_id)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export" if data.report_id is None else "system_report",
        data.report_id or uuid.UUID(int=1),
        {"format": "pdf", "kind": data.kind},
    )


@router.get("/overview/export.xlsx")
async def export_overview_workbook(
    response: Response,
    period: Literal["daily", "weekly", "monthly", "yearly"] = "monthly",
    date_from: date | None = None,
    date_to: date | None = None,
    organization_id: uuid.UUID | None = None,
    dzongkhag_id: uuid.UUID | None = None,
    event_type_id: uuid.UUID | None = None,
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")
    report = await repo.overview(
        db,
        ReportFilters(
            period=period,
            date_from=date_from,
            date_to=date_to,
            organization_id=organization_id,
            dzongkhag_id=dzongkhag_id,
            event_type_id=event_type_id,
            gender=gender,
            volunteer_status=volunteer_status,
            organization_type_id=organization_type_id,
        ),
        report_scope(actor),
    )
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Overview"
    summary.append(["VMIS · Reports overview"])
    summary.append(["Scope", report_scope(actor).role.replace("_", " ").title()])
    summary.append(
        [
            "Reporting period",
            date_from.isoformat() if date_from else "All",
            date_to.isoformat() if date_to else "Current",
        ]
    )
    summary.append(["Generated", datetime.now(UTC).date().isoformat()])
    summary.append([])
    summary.append(["Metric", "Value", "Unit"])
    overview_metric_keys = {"total_volunteers", "total_events", "attendance_rate"}
    for metric in report.metrics:
        if metric.key not in overview_metric_keys:
            continue
        summary.append([metric.label, metric.value, metric.unit])
    for title, headers, values in (
        (
            "Volunteer growth",
            ["Period", "Enrolled volunteers"],
            [[p.period, p.volunteers] for p in report.volunteer_growth_trends],
        ),
        (
            "Event trends",
            ["Period", "Events", "Registrations", "Attendance"],
            [
                [p.period, p.events, p.registrations, p.participation]
                for p in report.trends
            ],
        ),
        (
            "Gender distribution",
            ["Gender", "Volunteers", "Share of enrolled volunteers"],
            [
                [
                    point.label,
                    point.value,
                    f"{point.value / sum(item.value for item in report.volunteers_by_gender) * 100:.1f}%"
                    if sum(item.value for item in report.volunteers_by_gender)
                    else "—",
                ]
                for point in report.volunteers_by_gender
            ],
        ),
        (
            "Event categories",
            ["Category", "Events"],
            [[p.label, p.value] for p in report.events_by_category],
        ),
        (
            "Organizations",
            ["Organization / Institution", "Participants"],
            [[p.label, p.value] for p in report.top_organizations],
        ),
        (
            "Skills and achievements",
            ["Skill or achievement", "Verified records"],
            [[p.label, p.value] for p in report.verified_achievements],
        ),
        (
            "Top volunteers",
            ["Volunteer", "Events attended"],
            [[p.name, p.events] for p in report.top_volunteers],
        ),
    ):
        sheet = workbook.create_sheet(title)
        sheet.append(headers)
        for row in values:
            sheet.append([export_cell(value) for value in row])
    header_fill = PatternFill("solid", fgColor="A9441C")
    for sheet in workbook.worksheets:
        sheet.freeze_panes = "A2" if sheet.title != "Overview" else "A6"
        sheet.sheet_view.showGridLines = False
        for row in sheet.iter_rows():
            for cell in row:
                if cell.row == (6 if sheet.title == "Overview" else 1):
                    cell.fill = header_fill
                    cell.font = Font(color="FFFFFF", bold=True)
                elif cell.row == 1:
                    cell.font = Font(color="A9441C", bold=True, size=16)
        for column in sheet.columns:
            letter = get_column_letter(column[0].column)
            width = min(
                48,
                max(
                    14,
                    max(
                        (len(str(cell.value or "")) for cell in column[:100]),
                        default=12,
                    )
                    + 2,
                ),
            )
            sheet.column_dimensions[letter].width = width
    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)
    response.headers["Cache-Control"] = "private, no-store"
    response = StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": 'attachment; filename="vmis-reports-overview.xlsx"'
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": "xlsx", "kind": "overview"},
    )
    return response


@router.get("/yvia-period/list", response_model=PaginatedApiResponse[PeriodListItem])
async def list_yvia_periods(
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    pagination: PaginationParams = Depends(pagination_params),
):
    private(response)
    rows, meta = await list_periods(db, actor, pagination)
    return PaginatedApiResponse(data=rows, meta=meta)


class PeriodReportQuery(PeriodKey):
    report_id: uuid.UUID | None = None

    @property
    def period(self) -> PeriodKey:
        return PeriodKey(
            organization_id=self.organization_id,
            date_from=self.date_from,
            date_to=self.date_to,
        )


class SavedPeriodReportQuery(PeriodReportQuery):
    report_id: uuid.UUID


@router.get("/yvia-period", response_model=ApiResponse[PeriodReport])
async def get_yvia_period(
    response: Response,
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await read_period(db, actor, query.period, query.report_id))


@router.put("/yvia-period", response_model=ApiResponse[PeriodReport])
async def put_yvia_period(
    data: PeriodSave,
    response: Response,
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await save_period(db, actor, query.period, data, files, query.report_id)
    )


@router.get(
    "/yvia-period/attachment/download-url",
    response_model=ApiResponse[DownloadResponse],
)
async def get_yvia_period_attachment(
    response: Response,
    query: Annotated[SavedPeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    files: FileService = Depends(get_file_service),
):
    private(response)
    return ApiResponse(
        data=await download_attachment(db, actor, query.period, query.report_id, files)
    )


@router.delete("/yvia-period")
async def remove_yvia_period(
    response: Response,
    query: Annotated[SavedPeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    await delete_period(db, actor, query.period, query.report_id)
    return ApiResponse(message="Draft report deleted", data={"deleted": True})


@router.post("/yvia-period/draft-overview", response_model=ApiResponse[DraftOverview])
async def draft_yvia_overview(
    request: Request,
    response: Response,
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    request_id: Annotated[uuid.UUID | None, Header(alias="Idempotency-Key")] = None,
):
    private(response)
    return ApiResponse(
        data=await draft_overview(
            db,
            actor,
            query.period,
            query.report_id,
            get_settings(),
            request.app.state.assistant_runtime,
            credentials,
            request_id,
        )
    )


@router.get("/yvia-period/export.{form}")
async def export_yvia_period(
    form: Literal["docx"],
    query: Annotated[PeriodReportQuery, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    key = query.period
    report = await read_period(db, actor, key, query.report_id)
    if not report.version or report.report_id is None:
        raise HTTPException(404, "Save the period report before exporting.")
    content = await asyncio.to_thread(
        build_period_docx, key, report, get_settings().frontend_url
    )
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    response = Response(
        content,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="yvia-{key.date_from}-{key.date_to}-{report.report_id}.{form}"'
        },
    )
    private(response)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "yvia_period_report",
        report.report_id,
        {"format": "docx", "kind": "yvia"},
    )
    return response


PlanYear = Annotated[int, Path(ge=2000, le=2100)]


@router.get("/annual-work-plan/{year}", response_model=ApiResponse[PlanView])
async def get_annual_work_plan(
    year: PlanYear,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await read_plan(db, actor, year))


@router.put("/annual-work-plan/{year}", response_model=ApiResponse[PlanView])
async def put_annual_work_plan(
    year: PlanYear,
    data: PlanInput,
    response: Response,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await save_plan(db, actor, year, data))


@router.get("/annual-work-plan/{year}/export.xlsx")
async def export_annual_work_plan(
    year: PlanYear,
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    plan = await read_plan(db, actor, year)
    if not plan.version or plan._source_id is None:
        raise HTTPException(404, "Save the work plan before exporting.")
    content = await asyncio.to_thread(
        build_plan_workbook, year, plan, get_settings().frontend_url
    )
    response = Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="awp-yvia-{year}.xlsx"'},
    )
    private(response)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "annual_work_plan",
        plan._source_id,
        {"format": "xlsx", "kind": "annual"},
    )
    return response


@router.get("/upshift-month", response_model=ApiResponse[UpshiftReport])
async def get_upshift_month(
    response: Response,
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await read_upshift(db, actor, key))


@router.put("/upshift-month", response_model=ApiResponse[UpshiftReport])
async def put_upshift_month(
    data: UpshiftInput,
    response: Response,
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await save_upshift(db, actor, key, data))


@router.post(
    "/upshift-month/session-evidence", response_model=ApiResponse[SessionEvidence]
)
async def get_upshift_session_evidence(
    data: SessionEvidenceRequest,
    response: Response,
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    private(response)
    return ApiResponse(data=await session_evidence(db, actor, key, data))


@router.get("/upshift-month/export.{form}")
async def export_upshift_month(
    form: Literal["docx", "pptx"],
    key: Annotated[MonthKey, Query()],
    actor: WorkflowActor = Depends(require_actor_permission("reports.read")),
    db: AsyncSession = Depends(get_db),
):
    report = await read_upshift(db, actor, key)
    if not report.version or report._source_id is None:
        raise HTTPException(404, "Save the report before exporting.")
    if form == "docx":
        content = await asyncio.to_thread(
            progress_docx, key, report, get_settings().frontend_url
        )
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        content = await asyncio.to_thread(monthly_pptx, key, report)
        mime = (
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        )
    response = Response(
        content,
        media_type=mime,
        headers={
            "Content-Disposition": f'attachment; filename="upshift-{key.month:%Y-%m}.{form}"'
        },
    )
    private(response)
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "upshift_monthly_report",
        report._source_id,
        {"format": form, "kind": "upshift"},
    )
    return response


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
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    report_status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"] | None = None,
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
        gender=gender,
        volunteer_status=volunteer_status,
        organization_type_id=organization_type_id,
        report_status=report_status,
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
        submitted_at=data.submitted_at,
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
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    report_status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"] | None = None,
    search: str | None = Query(default=None, max_length=200),
    sort_order: Literal["asc", "desc"] = "desc",
    output: Literal["csv", "pdf"] = "csv",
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
        gender=gender,
        volunteer_status=volunteer_status,
        organization_type_id=organization_type_id,
        report_status=report_status,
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
    response = StreamingResponse(
        content(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="vmis-{kind}-report-{stamp}.csv"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": output, "kind": kind},
    )
    return response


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
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    report_status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"] | None = None,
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
        gender=gender,
        volunteer_status=volunteer_status,
        organization_type_id=organization_type_id,
        report_status=report_status,
    )
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "date_from must not be after date_to")

    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("VMIS report")
    title_cell = WriteOnlyCell(sheet, value=f"VMIS {kind.title()} report")
    title_cell.font = Font(bold=True, size=16, color="9E4323")
    sheet.append([title_cell])
    period_row = [
        "Reporting period",
        str(date_from or "All dates"),
        "to",
        str(date_to or "All dates"),
    ]
    period_label = WriteOnlyCell(sheet, value="Reporting period")
    period_label.font = Font(bold=True)
    period_row[0] = period_label
    sheet.append(period_row)
    selected_filters = [
        ("Organization / Institution", organization_id),
        ("Dzongkhag", dzongkhag_id),
        ("Organization type", organization_type_id),
        ("Event category", event_type_id),
        ("Event status", event_status),
        ("Volunteer gender", gender),
        ("Volunteer status", volunteer_status),
        ("Report status", report_status),
    ]
    filter_row = [
        "Filters",
        *(f"{label}: {value}" for label, value in selected_filters if value),
    ]
    filter_label = WriteOnlyCell(sheet, value="Filters")
    filter_label.font = Font(bold=True)
    filter_row[0] = filter_label
    sheet.append(filter_row)
    sheet.append([])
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
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="9E4323")
                cells.append(cell)
            sheet.freeze_panes = "A5"
            sheet.auto_filter.ref = f"A5:{get_column_letter(len(header))}5"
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
    response = Response(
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
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": "xlsx", "kind": kind},
    )
    return response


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
    gender: Literal["MALE", "FEMALE", "OTHER", "PREFER_NOT_TO_SAY"] | None = None,
    volunteer_status: Literal["PENDING", "ACTIVE", "SUSPENDED", "DEACTIVATED"]
    | None = None,
    organization_type_id: uuid.UUID | None = None,
    report_status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"] | None = None,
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
        gender=gender,
        volunteer_status=volunteer_status,
        organization_type_id=organization_type_id,
        report_status=report_status,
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
    response = Response(
        content=docx_content(f"VMIS {kind.title()} report", paragraphs),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="vmis-{kind}-report-{stamp}.docx"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
    await record_access(
        db,
        actor.user_id,
        "REPORT_EXPORT_ISSUED",
        "report_export",
        uuid.UUID(int=1),
        {"format": "docx", "kind": kind},
    )
    return response
