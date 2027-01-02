import csv
import io
import zipfile
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Literal
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories import report_rows as repo
from app.modules.reports.repositories.queries import ReportScope
from app.modules.reports.schemas.report import ReportFilters, ReportsOverview
from app.modules.reports.schemas.report_kinds import ReportKind
from app.shared import PaginationParams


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


def overview_workbook(
    report: ReportsOverview, role: str, date_from: date | None, date_to: date | None
) -> io.BytesIO:
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Overview"
    summary.append(["VMIS · Reports overview"])
    summary.append(["Scope", role.replace("_", " ").title()])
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
    return output


async def report_rows_csv(
    db: AsyncSession,
    kind: ReportKind,
    filters: ReportFilters,
    *,
    search: str | None,
    sort_order: Literal["asc", "desc"],
    scope: ReportScope,
) -> AsyncIterator[str]:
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
            csv.writer(buffer).writerow(["id", "name", "context", "status", *columns])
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


async def report_rows_workbook(
    db: AsyncSession,
    kind: ReportKind,
    filters: ReportFilters,
    *,
    search: str | None,
    sort_order: Literal["asc", "desc"],
    scope: ReportScope,
) -> bytes:
    workbook = Workbook(write_only=True)
    sheet = workbook.create_sheet("VMIS report")
    title_cell = WriteOnlyCell(sheet, value=f"VMIS {kind.title()} report")
    title_cell.font = Font(bold=True, size=16, color="9E4323")
    sheet.append([title_cell])
    period_row = [
        "Reporting period",
        str(filters.date_from or "All dates"),
        "to",
        str(filters.date_to or "All dates"),
    ]
    period_label = WriteOnlyCell(sheet, value="Reporting period")
    period_label.font = Font(bold=True)
    period_row[0] = period_label
    sheet.append(period_row)
    selected_filters = [
        ("Organization / Institution", filters.organization_id),
        ("Dzongkhag", filters.dzongkhag_id),
        ("Organization type", filters.organization_type_id),
        ("Event category", filters.event_type_id),
        ("Event status", filters.event_status),
        ("Volunteer filters.gender", filters.gender),
        ("Volunteer status", filters.volunteer_status),
        ("Report status", filters.report_status),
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
    return content.getvalue()


async def report_rows_docx(
    db: AsyncSession,
    kind: ReportKind,
    filters: ReportFilters,
    *,
    search: str | None,
    sort_order: Literal["asc", "desc"],
    scope: ReportScope,
) -> bytes:
    paragraphs = [
        f"Reporting period: {filters.date_from or 'all'} to {filters.date_to or 'all'}"
    ]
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
    return docx_content(f"VMIS {kind.title()} report", paragraphs)
