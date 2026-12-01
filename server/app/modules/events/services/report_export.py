"""Fill the Y-VIA event report template while preserving its Word layout."""

from __future__ import annotations

import io
import os
import re
import shutil
import subprocess
import tempfile
import zipfile
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from app.modules.events.models import Event, EventReport

TEMPLATE_PATH = (
    Path(__file__).resolve().parents[1]
    / "templates"
    / "yvia_event_report_template.docx"
)


class PdfExportUnavailableError(RuntimeError):
    """Raised when LibreOffice is not installed or cannot convert a report."""


def convert_event_report_docx_to_pdf(
    docx_content: bytes, executable: str | None
) -> bytes:
    """Convert the filled Y-VIA Word template to PDF using LibreOffice."""
    command = executable or shutil.which("soffice") or shutil.which("libreoffice")
    if not command and os.name == "nt":
        for variable in ("ProgramFiles", "ProgramFiles(x86)"):
            directory = os.environ.get(variable)
            candidate = (
                Path(directory) / "LibreOffice/program/soffice.exe"
                if directory
                else None
            )
            if candidate is not None and candidate.is_file():
                command = str(candidate)
                break
    if not command:
        raise PdfExportUnavailableError(
            "PDF export requires LibreOffice on the API host. Configure LIBREOFFICE_PATH or install LibreOffice."
        )

    with tempfile.TemporaryDirectory(prefix="vmis-event-report-") as directory:
        working_directory = Path(directory)
        source = working_directory / "event-report.docx"
        output_directory = working_directory / "output"
        profile_directory = working_directory / "profile"
        output_directory.mkdir()
        profile_directory.mkdir()
        source.write_bytes(docx_content)
        profile_uri = profile_directory.as_uri()
        try:
            result = subprocess.run(
                [
                    command,
                    "--headless",
                    "--nologo",
                    "--nodefault",
                    "--nofirststartwizard",
                    "--norestore",
                    f"-env:UserInstallation={profile_uri}",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(output_directory),
                    str(source),
                ],
                check=False,
                capture_output=True,
                text=True,
                timeout=45,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                if os.name == "nt"
                else 0,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PdfExportUnavailableError(
                "LibreOffice could not convert the event report to PDF."
            ) from error

        pdf_path = output_directory / "event-report.pdf"
        if result.returncode != 0 or not pdf_path.is_file():
            raise PdfExportUnavailableError(
                "LibreOffice could not convert the event report to PDF."
            )
        content = pdf_path.read_bytes()
        if not content.startswith(b"%PDF-"):
            raise PdfExportUnavailableError(
                "LibreOffice returned an invalid PDF for the event report."
            )
        return content


WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": WORD_NS}
W = f"{{{WORD_NS}}}"


class _PlainText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, _attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"br", "p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6"}:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)

    def get_text(self, value: str) -> str:
        self.feed(value)
        return re.sub(r"\n{3,}", "\n\n", "".join(self.parts)).strip()


def _plain(value: str | None) -> str:
    parser = _PlainText()
    return parser.get_text(value or "")


def _text(element: ET.Element) -> str:
    return "".join(node.text or "" for node in element.findall(".//w:t", NS))


def _set_paragraph(paragraph: ET.Element, value: str) -> None:
    properties = paragraph.find("w:pPr", NS)
    first_run = paragraph.find("w:r", NS)
    run_properties = first_run.find("w:rPr", NS) if first_run is not None else None
    for child in list(paragraph):
        if child is not properties:
            paragraph.remove(child)
    run = ET.SubElement(paragraph, W + "r")
    if run_properties is not None:
        run.append(deepcopy(run_properties))
    pieces = value.split("\n")
    for index, piece in enumerate(pieces):
        if index:
            ET.SubElement(run, W + "br")
        if piece:
            text = ET.SubElement(run, W + "t")
            if piece != piece.strip():
                text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            text.text = piece


def _set_cell(cell: ET.Element, value: str) -> None:
    paragraph = cell.find("w:p", NS)
    if paragraph is None:
        paragraph = ET.SubElement(cell, W + "p")
    _set_paragraph(paragraph, value)
    for extra in cell.findall("w:p", NS)[1:]:
        cell.remove(extra)


def _append_after(body: ET.Element, heading: ET.Element, value: str) -> None:
    children = list(body)
    position = children.index(heading)
    if position + 1 < len(children):
        following = children[position + 1]
        if following.tag == W + "p" and not _text(following).strip():
            _set_paragraph(following, value)
            return
    paragraph = ET.Element(W + "p")
    body.insert(position + 1, paragraph)
    _set_paragraph(paragraph, value)


def _set_labeled_paragraph(paragraph: ET.Element, label: str, value: str) -> None:
    runs = paragraph.findall("w:r", NS)
    if not runs:
        _set_paragraph(paragraph, f"{label} {value}".rstrip())
        return
    full = _text(paragraph)
    if not full.startswith(label):
        return
    if len(runs) == 1:
        text_nodes = runs[0].findall("w:t", NS)
        target = text_nodes[0] if text_nodes else ET.SubElement(runs[0], W + "t")
        combined = f"{label}{value}" if value.startswith(":") else f"{label} {value}"
        target.text = combined.rstrip()
        for extra in text_nodes[1:]:
            extra.text = ""
        return
    for run in runs[:-1]:
        for node in run.findall("w:t", NS):
            if _text(run).strip() == label.strip():
                continue
            node.text = ""
    last = runs[-1]
    text_nodes = last.findall("w:t", NS)
    text = text_nodes[0] if text_nodes else ET.SubElement(last, W + "t")
    combined = f" {value}" if value and not value.startswith(":") else value
    text.text = combined
    for extra in text_nodes[1:]:
        extra.text = ""
    if combined != combined.strip():
        text.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")


def _date(value: datetime | None, timezone_name: str) -> str:
    if value is None:
        return "Not recorded"
    timezone = ZoneInfo(timezone_name)
    local = (
        value.astimezone(timezone) if value.tzinfo else value.replace(tzinfo=timezone)
    )
    return local.strftime("%d %b %Y, %I:%M %p").lstrip("0")


def _amount(value: Decimal | None) -> str:
    return f"Nu. {value or Decimal('0.00'):,.2f}"


def _money_cell(
    table_row: ET.Element, cell_index: int, amount: str, remark: str
) -> None:
    cells = table_row.findall("./w:tc", NS)
    _set_cell(cells[cell_index], amount)
    if cell_index + 1 < len(cells):
        _set_cell(cells[cell_index + 1], remark)


def build_event_report_docx(
    event: Event,
    report: EventReport,
    *,
    prepared_by: str,
    registered_total: int,
    participant_genders: dict[str, int],
    confirmed_present: int,
) -> bytes:
    """Populate the supplied template with event details and report data."""
    if not TEMPLATE_PATH.is_file():
        raise RuntimeError("The Y-VIA event report template is unavailable")

    with zipfile.ZipFile(TEMPLATE_PATH, "r") as source:
        document = ET.fromstring(source.read("word/document.xml"))
        for _, (prefix, uri) in ET.iterparse(
            io.BytesIO(source.read("word/document.xml")), events=("start-ns",)
        ):
            ET.register_namespace(prefix or "", uri)

        body = document.find("w:body", NS)
        if body is None:
            raise RuntimeError("The Y-VIA template has no document body")
        paragraphs = [node for node in body.iter(W + "p")]
        paragraph_by_start = {
            _text(paragraph).strip().split(":", 1)[0].rstrip(":"): paragraph
            for paragraph in paragraphs
            if _text(paragraph).strip()
        }
        organizations = (
            ", ".join(link.organization.name for link in event.organization_links)
            or "Not recorded"
        )
        dzongkhags = (
            ", ".join(link.dzongkhag.name for link in event.dzongkhag_links)
            or "Not recorded"
        )
        period = f"{_date(event.start_at, event.timezone_name)} – {_date(event.end_at, event.timezone_name)}"
        for label, value in (
            ("Dzongkhag:", dzongkhags),
            ("School:", organizations),
            ("Reporting Period:", period),
            ("Prepared by:", prepared_by),
            ("Date:", _date(report.submitted_at, event.timezone_name)),
        ):
            paragraph = paragraph_by_start.get(label.rstrip(":"))
            if paragraph is not None:
                _set_labeled_paragraph(paragraph, label, value)

        headings = {
            _text(paragraph).strip().lstrip(" "): paragraph for paragraph in paragraphs
        }
        overview_heading = headings.get("1. Overview")
        if overview_heading is not None:
            _append_after(body, overview_heading, _plain(report.event_summary))
        achievements_heading = headings.get("5. Key Achievements:")
        if achievements_heading is not None:
            _append_after(body, achievements_heading, _plain(report.results_challenges))
        for heading_text, value in (
            ("6. Challenges & Risks", _plain(report.challenges_risks)),
            ("7.Opportunities", _plain(report.opportunities)),
            (
                "9. Upcoming Plans (Next Reporting Period)",
                _plain(report.upcoming_plans),
            ),
        ):
            heading = headings.get(heading_text)
            if heading is not None:
                _append_after(body, heading, value or "Not reported")

        tables = body.findall(".//w:tbl", NS)
        if len(tables) != 4:
            raise RuntimeError("The Y-VIA template table structure has changed")
        activity_rows = tables[0].findall("./w:tr", NS)
        activity_cells = activity_rows[1].findall("./w:tc", NS)
        _set_cell(activity_cells[0], event.title)
        _set_cell(
            activity_cells[1],
            f"{_date(event.start_at, event.timezone_name)} – {_date(event.end_at, event.timezone_name)}\n{_plain(event.venue_name or event.address) or 'Not recorded'}",
        )
        gender_summary = (
            f"Male: {participant_genders.get('MALE', 0)}; "
            f"Female: {participant_genders.get('FEMALE', 0)}; "
            f"Other / unrecorded: {max(0, confirmed_present - participant_genders.get('MALE', 0) - participant_genders.get('FEMALE', 0))}; "
            f"Total: {confirmed_present}"
        )
        _set_cell(activity_cells[2], gender_summary)
        _set_cell(activity_cells[3], _plain(report.activity_partners) or "Not reported")
        _set_cell(
            activity_cells[4], _plain(report.activity_key_outcomes) or "Not reported"
        )

        initiative_rows = tables[1].findall("./w:tr", NS)
        initiative_cells = initiative_rows[1].findall("./w:tc", NS)
        initiative_values = (
            _plain(report.initiative_name) or "Not reported",
            _plain(report.initiative_objective) or "Not reported",
            _plain(report.initiative_outcome) or "Not reported",
            _plain(report.initiative_value_addition) or "Not reported",
            report.initiative_status.title()
            if report.initiative_status
            else "Not reported",
            _plain(report.initiative_ydf_alignment) or "Not reported",
        )
        for cell, value in zip(initiative_cells, initiative_values, strict=True):
            _set_cell(cell, value)

        registration_rows = tables[2].findall("./w:tr", NS)
        volunteer_cells = registration_rows[1].findall("./w:tc", NS)
        if len(volunteer_cells) != 4:
            raise RuntimeError("The Y-VIA registration table structure has changed")
        for cell, value in zip(
            volunteer_cells[1:],
            (
                "See period report",
                "See period report",
                f"{registered_total} active event registrations.",
            ),
            strict=True,
        ):
            _set_cell(cell, value)
        coordinator_cells = registration_rows[2].findall("./w:tc", NS)
        if len(coordinator_cells) != 4:
            raise RuntimeError("The Y-VIA registration table structure has changed")
        for cell, value in zip(
            coordinator_cells[1:],
            (
                "See period report",
                "See period report",
                "Coordinator assignments are counted in the period report.",
            ),
            strict=True,
        ):
            _set_cell(cell, value)

        budget_rows = tables[3].findall("./w:tr", NS)
        for row, value, remark in (
            (
                budget_rows[1],
                _amount(report.funds_raised),
                "Reported external funding.",
            ),
            (
                budget_rows[2],
                _amount(report.funds_received),
                "Reported funds received from P&SD.",
            ),
            (
                budget_rows[3],
                _amount(report.expenditure),
                "Reported event expenditure.",
            ),
            (
                budget_rows[4],
                _amount(
                    report.funds_raised + report.funds_received - report.expenditure
                ),
                "Funds raised + funds received − expenditure.",
            ),
        ):
            _money_cell(row, 1, value, remark)

        annex = headings.get("Photos of activities")
        if annex is not None:
            filenames = ", ".join(
                link.file.original_filename
                for link in report.attachments
                if link.file.deleted_at is None
            )
            _set_labeled_paragraph(
                annex, "Photos of activities", f": {filenames or 'No photos attached'}"
            )
        testimonials = headings.get("Testimonials or case studies")
        if testimonials is not None:
            _set_labeled_paragraph(
                testimonials,
                "Testimonials or case studies",
                f": {_plain(report.testimonials) or 'Not reported'}",
            )
        media = headings.get("Media coverage/links")
        if media is not None:
            _set_labeled_paragraph(
                media,
                "Media coverage/links",
                f": {_plain(report.media_links) or 'Not reported'}",
            )

        document_xml = ET.tostring(document, encoding="utf-8", xml_declaration=True)
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as result:
            for entry in source.infolist():
                data = (
                    document_xml
                    if entry.filename == "word/document.xml"
                    else source.read(entry.filename)
                )
                result.writestr(entry, data)
        return output.getvalue()
