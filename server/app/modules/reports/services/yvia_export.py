"""Fill the supplied Y-VIA Word template with a school reporting period."""

import io
from copy import deepcopy
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from app.modules.events.services.report_export import (
    NS,
    TEMPLATE_PATH,
    W,
    _amount,
    _append_after,
    _set_cell,
    _set_labeled_paragraph,
    _text,
)
from app.modules.reports.schemas.yvia_period import PeriodKey, PeriodReport


def _rows(table: ET.Element, data: list[list[str]]) -> None:
    rows = table.findall("w:tr", NS)
    header_properties = rows[0].find("w:trPr", NS)
    if header_properties is None:
        header_properties = ET.Element(W + "trPr")
        rows[0].insert(0, header_properties)
    repeat_header = header_properties.find("w:tblHeader", NS)
    if repeat_header is None:
        repeat_header = ET.SubElement(header_properties, W + "tblHeader")
    repeat_header.set(W + "val", "1")
    prototype = rows[1]
    for row in rows[1:]:
        table.remove(row)
    for values in data:
        row = deepcopy(prototype)
        properties = row.find("w:trPr", NS)
        if properties is None:
            properties = ET.Element(W + "trPr")
            row.insert(0, properties)
        keep_row = properties.find("w:cantSplit", NS)
        if keep_row is None:
            keep_row = ET.Element(W + "cantSplit")
            properties.insert(0, keep_row)
        keep_row.set(W + "val", "1")
        for cell, value in zip(row.findall("w:tc", NS), values, strict=True):
            _set_cell(cell, value or "Not reported")
        table.append(row)


def build_period_docx(
    key: PeriodKey, report: PeriodReport, frontend_url: str | None = None
) -> bytes:
    output = io.BytesIO()
    with ZipFile(TEMPLATE_PATH) as source, ZipFile(output, "w", ZIP_DEFLATED) as target:
        root = ET.fromstring(source.read("word/document.xml"))
        body = root.find("w:body", NS)
        if body is None:
            raise RuntimeError("The Y-VIA template has no document body.")
        paragraphs = {_text(node).strip(): node for node in body.findall(W + "p")}
        evidence = report.evidence
        narrative = report.narrative
        for label, value in (
            ("Dzongkhag:", ", ".join(evidence.dzongkhags)),
            ("School:", evidence.organization),
            (
                "Reporting Period:",
                f"{key.date_from:%d %b %Y} to {key.date_to:%d %b %Y}",
            ),
            ("Prepared by:", report.prepared_by),
            ("Date:", f"{report.submitted_on:%d %b %Y}" if report.submitted_on else ""),
        ):
            match = next(
                (node for text, node in paragraphs.items() if text.startswith(label)),
                None,
            )
            if match is not None:
                _set_labeled_paragraph(match, label, value or "Not recorded")

        overview = narrative.overview or "Not reported"
        if evidence.missing_reports:
            overview += f"\nCompleted activities awaiting a source report: {evidence.missing_reports}."
        for heading, content in (
            ("1. Overview", overview),
            ("5. Key Achievements:", narrative.achievements),
            ("6. Challenges & Risks", narrative.challenges),
            ("7.Opportunities", narrative.opportunities),
            ("9. Upcoming Plans (Next Reporting Period)", narrative.upcoming_plans),
        ):
            if heading in paragraphs:
                _append_after(body, paragraphs[heading], content or "Not reported")

        activity, initiative, registration, budget = body.findall(".//w:tbl", NS)
        _rows(
            activity,
            [
                [
                    item.title,
                    f"{item.day:%d %b %Y}\n{item.location}",
                    f"Male: {item.male}\nFemale: {item.female}\nOther / unrecorded: {item.total - item.male - item.female}\nTotal: {item.total}"
                    + ("\nShared event, all verified attendees" if item.shared else ""),
                    item.partners,
                    item.outcomes,
                ]
                for item in evidence.activities
            ]
            or [["No source reports", "", "", "", ""]],
        )
        unique_initiatives = list(
            dict.fromkeys(
                tuple(item.initiative)
                for item in evidence.activities
                if any(item.initiative)
            )
        )
        _rows(
            initiative,
            [list(item) for item in unique_initiatives]
            or [["No initiatives reported", "", "", "", "", ""]],
        )

        for row, values in zip(
            registration.findall("w:tr", NS)[1:],
            (
                (
                    evidence.new_volunteers,
                    evidence.cumulative_volunteers,
                    "First recorded volunteer affiliation",
                ),
                (
                    evidence.new_coordinators,
                    evidence.cumulative_coordinators,
                    "First recorded coordinator assignment",
                ),
            ),
            strict=True,
        ):
            for cell, entry_value in zip(
                row.findall("w:tc", NS)[1:], values, strict=True
            ):
                _set_cell(cell, str(entry_value))

        amounts = (
            narrative.funds_raised,
            narrative.funds_received,
            narrative.expenditure,
        )
        raised, received, spent = amounts
        balance = (
            raised + received - spent
            if raised is not None and received is not None and spent is not None
            else None
        )
        for row, amount in zip(
            budget.findall("w:tr", NS)[1:], (*amounts, balance), strict=True
        ):
            _set_cell(
                row.findall("w:tc", NS)[1],
                _amount(amount) if amount is not None else "Not reported",
            )

        if "10. Annexes" in paragraphs:
            annexes = "\n".join(
                "\n".join(
                    [
                        item.title,
                        *item.annexes,
                        *(
                            [f"{frontend_url}/dashboard/events/{item.event_id}"]
                            if frontend_url
                            else []
                        ),
                    ]
                )
                for item in evidence.activities
                if item.annexes
            )
            _append_after(
                body, paragraphs["10. Annexes"], annexes or "No annexes recorded"
            )
            for label in (
                "Photos of activities",
                "Testimonials or case studies",
                "Media coverage/links",
            ):
                if label in paragraphs:
                    body.remove(paragraphs[label])

        for entry in source.infolist():
            entry_content: bytes = (
                ET.tostring(root, encoding="utf-8", xml_declaration=True)
                if entry.filename == "word/document.xml"
                else source.read(entry)
            )
            target.writestr(entry, entry_content)
    return output.getvalue()
