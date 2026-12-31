"""Fill the supplied UPSHIFT Word and PowerPoint layouts."""

from decimal import Decimal
from io import BytesIO
from pathlib import Path
from xml.dom import minidom
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile

from app.modules.events.services.report_export import (
    NS,
    W,
    _append_after,
    _set_cell,
    _set_paragraph,
    _text,
)
from app.modules.reports.schemas.upshift import CountBreakdown, MonthKey, UpshiftReport

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


def _package(template: str, replacements: dict[str, bytes]) -> bytes:
    sink = BytesIO()
    with (
        ZipFile(TEMPLATES / template) as source,
        ZipFile(sink, "w", ZIP_DEFLATED) as output,
    ):
        for entry in source.infolist():
            content = replacements.pop(entry.filename, None)
            output.writestr(entry, source.read(entry) if content is None else content)
        for name, content in replacements.items():
            output.writestr(name, content)
    return sink.getvalue()


def _value(value: object) -> str:
    return "Not reported" if value is None or value == "" else str(value)


def _breakdown(value: CountBreakdown) -> str:
    return (
        f"Male: {_value(value.male)} | Female: {_value(value.female)}"
        + (f" | Other: {value.other}" if value.other is not None else "")
        + f" | Total: {_value(value.total)}"
    )


def _rate(numerator: int | Decimal | None, denominator: int | Decimal | None) -> str:
    if numerator is None or not denominator:
        return "Not available"
    return f"{100 * Decimal(numerator) / Decimal(denominator):.1f}%"


def progress_docx(
    key: MonthKey, report: UpshiftReport, frontend_url: str | None = None
) -> bytes:
    with ZipFile(TEMPLATES / "upshift_progress.docx") as source:
        root = ET.fromstring(source.read("word/document.xml"))
    body = root.find("w:body", NS)
    if body is None:
        raise RuntimeError("The UPSHIFT template has no document body.")
    paragraphs = {_text(node).strip(): node for node in body.findall(W + "p")}
    for prefix, value in (
        ("NAME OF SCHOOL:", report.organization),
        ("DZONGKHAG/THROMDE:", report.district),
        ("NAME OF FOCAL PERSON REPORTING:", report.focal_person),
    ):
        paragraph = next(
            (node for text, node in paragraphs.items() if text.startswith(prefix)), None
        )
        if paragraph is not None:
            _set_paragraph(paragraph, f"{prefix} {_value(value)}")
    name = next(
        (
            node
            for text, node in paragraphs.items()
            if text.startswith("NAME OF FOCAL PERSON REPORTING:")
        ),
        None,
    )
    if name is not None:
        _append_after(body, name, f"Reporting through {key.month:%B %Y}")
    for prefix, content in (
        ("Brief narrative", report.activities),
        ("Clearly define", report.problem),
        ("Proposed Solutions", report.proposed_solutions),
        ("Highlights Innovation", report.innovation),
        ("Demonstrate impacts", report.impact),
        (
            "Partnerships",
            "\n".join(
                filter(None, [report.community_partners, report.school_partners])
            ),
        ),
        ("Sustainable Plan", report.sustainability),
        ("Key Challenges:", report.challenges),
        ("Lessons learnt.", report.lessons),
        ("Expected Result/Outcome", report.expected_results),
        ("Links to any media", report.evidence_links),
        ("Stories:", report.stories),
        ("Picture:", report.photo_links),
    ):
        paragraph = next(
            (node for text, node in paragraphs.items() if text.startswith(prefix)), None
        )
        if paragraph is not None:
            _append_after(body, paragraph, _value(content))
    for paragraph in body.findall(W + "p"):
        label = _text(paragraph).strip()
        if label in {
            "1",
            "2",
            "3",
            "4",
            "1.",
            "2.",
            "3.",
            "4.",
            "1)",
            "2)",
            "3)",
            "4)",
        } or label.startswith(("Comment:", "Please share a link")):
            body.remove(paragraph)

    indicators, finance = body.findall(".//w:tbl", NS)
    values = (
        _breakdown(report.cumulative_reached),
        _breakdown(report.cumulative_trained),
        _value(report.cumulative_learning_hours),
        _breakdown(report.task_team),
        _value(report.cumulative_solutions),
        _breakdown(report.educators_reached),
        _breakdown(report.educators_trained),
    )
    for row, value in zip(indicators.findall("w:tr", NS)[1:], values, strict=True):
        _set_cell(row.findall("w:tc", NS)[1], value)
    finance_cells = finance.findall("w:tr", NS)[1].findall("w:tc", NS)
    for cell, value in zip(
        finance_cells,
        (
            report.organization,
            _value(report.budget_received),
            _value(report.budget_used),
            _rate(report.budget_used, report.budget_received),
        ),
        strict=True,
    ):
        _set_cell(cell, value)
    for node in body.findall(W + "p"):
        if _text(node).strip().startswith("Financial expenditure report"):
            _set_paragraph(node, f"Financial expenditure report ({key.month.year})")
    if report.linked_events and "Annexes" in paragraphs:
        _append_after(
            body,
            paragraphs["Annexes"],
            "\n".join(
                f"{frontend_url}/dashboard/events/{identifier}"
                if frontend_url
                else f"VMIS activity: {identifier}"
                for identifier in report.linked_events
            ),
        )
    return _package(
        "upshift_progress.docx",
        {
            "word/document.xml": ET.tostring(
                root, encoding="utf-8", xml_declaration=True
            )
        },
    )


def _drawing_text(node, value: str) -> None:
    texts = node.getElementsByTagName("a:t")
    if texts:
        for element in texts:
            while element.firstChild:
                element.removeChild(element.firstChild)
        texts[0].appendChild(node.ownerDocument.createTextNode(value))
        if value and node.tagName == "p:sp":
            for body_properties in node.getElementsByTagName("a:bodyPr"):
                for child in list(body_properties.childNodes):
                    if getattr(child, "localName", None) in {
                        "noAutofit",
                        "normAutofit",
                        "spAutoFit",
                    }:
                        body_properties.removeChild(child)
                body_properties.appendChild(
                    node.ownerDocument.createElement("a:normAutofit")
                )


def _shapes(document) -> dict[int, object]:
    return {
        int(shape.getElementsByTagName("p:cNvPr")[0].getAttribute("id")): shape
        for shape in document.getElementsByTagName("p:sp")
    }


def monthly_pptx(key: MonthKey, report: UpshiftReport) -> bytes:
    active = _breakdown(report.monthly_engaged)
    tables = {
        1: {
            87: f"{report.organization} | {key.month:%B %Y} | {_value(report.focal_person)}"
        },
        4: {
            110: f"Training modules: {_value(report.modules)}",
            111: f"Youth engaged: {active} | Groups: {_value(report.innovation_groups)}",
            112: f"Attendance: {_rate(report.sessions_present, report.sessions_expected)}",
            113: f"Facilitation support: {_value(report.facilitators)}",
        },
        5: {
            129: _value(report.skills_design),
            132: _value(report.skills_prototyping),
            135: _value(report.skills_teamwork),
        },
        8: {
            179: _value(report.community_partners),
            180: "",
            182: _value(report.school_partners),
            183: "",
        },
        9: {
            194: _value(report.technical_support),
            196: f"Nu. {_value(report.funds_this_month)} | {_value(report.material_support)}",
        },
        10: {
            205: _value(report.challenges),
            206: "",
            208: _value(report.support_requested),
            209: "",
        },
        11: {
            219: f"Team spotlight: {_value(report.spotlight_team)}",
            220: _value(report.spotlight_highlight),
            221: f"Key skill demonstrated: {_value(report.spotlight_skill)}",
            222: "",
        },
    }
    edits: dict[str, bytes] = {}
    with ZipFile(TEMPLATES / "upshift_monthly.pptx") as source:
        for slide, values in tables.items():
            path = f"ppt/slides/slide{slide}.xml"
            doc = minidom.parseString(source.read(path))
            shapes = _shapes(doc)
            for identifier, value in values.items():
                _drawing_text(shapes[identifier], value)
            edits[path] = doc.toxml(encoding="utf-8")

        path = "ppt/slides/slide2.xml"
        doc = minidom.parseString(source.read(path))
        for row, value in zip(
            doc.getElementsByTagName("a:tr"),
            (
                active,
                _value(report.training_hours),
                str(len(report.projects)),
                f"Nu. {_value(report.funds_this_month)} | {_value(report.material_support)}",
            ),
            strict=True,
        ):
            _drawing_text(row.getElementsByTagName("a:tc")[1], value)
        edits[path] = doc.toxml(encoding="utf-8")

        chunks = [
            report.projects[start : start + 4]
            for start in range(0, len(report.projects), 4)
        ] or [[]]
        presentation = minidom.parseString(source.read("ppt/presentation.xml"))
        rels = minidom.parseString(source.read("ppt/_rels/presentation.xml.rels"))
        content = minidom.parseString(source.read("[Content_Types].xml"))
        slide_list = presentation.getElementsByTagName("p:sldIdLst")[0]
        anchor = slide_list.getElementsByTagName("p:sldId")[7]
        rels_root = rels.documentElement
        content_root = content.documentElement
        if rels_root is None or content_root is None:
            raise RuntimeError("The UPSHIFT presentation has no document root.")
        slide_id = max(
            int(element.getAttribute("id"))
            for element in slide_list.getElementsByTagName("p:sldId")
        )
        for page, projects in enumerate(chunks):
            doc = minidom.parseString(source.read("ppt/slides/slide7.xml"))
            rows = doc.getElementsByTagName("a:tr")[1:]
            for index, row in enumerate(rows):
                row_values: tuple[str, str, str, str] = ("", "", "", "")
                if index < len(projects):
                    item = projects[index]
                    row_values = (item.name, item.problem, item.solution, item.stage)
                elif page == 0 and index == 0:
                    row_values = ("No projects reported", "", "", "")
                for cell, value in zip(
                    row.getElementsByTagName("a:tc"), row_values, strict=True
                ):
                    _drawing_text(cell, value)
            number = 7 if page == 0 else 11 + page
            if page:
                _drawing_text(
                    _shapes(doc)[170],
                    f"Identified Youth Projects & Solutions ({page + 1})",
                )
                resource = f"rIdVmis{number}"
                reference = presentation.createElement("p:sldId")
                reference.setAttribute("id", str(slide_id + page))
                reference.setAttribute("r:id", resource)
                slide_list.insertBefore(reference, anchor)
                relation = rels.createElement("Relationship")
                relation.setAttribute("Id", resource)
                relation.setAttribute(
                    "Type",
                    "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide",
                )
                relation.setAttribute("Target", f"slides/slide{number}.xml")
                rels_root.appendChild(relation)
                override = content.createElement("Override")
                override.setAttribute("PartName", f"/ppt/slides/slide{number}.xml")
                override.setAttribute(
                    "ContentType",
                    "application/vnd.openxmlformats-officedocument.presentationml.slide+xml",
                )
                content_root.appendChild(override)
                slide_rels = minidom.parseString(
                    source.read("ppt/slides/_rels/slide7.xml.rels")
                )
                for node in slide_rels.getElementsByTagName("Relationship"):
                    if node.getAttribute("Type").endswith("/notesSlide"):
                        parent = node.parentNode
                        if parent is not None:
                            parent.removeChild(node)
                edits[f"ppt/slides/_rels/slide{number}.xml.rels"] = slide_rels.toxml(
                    encoding="utf-8"
                )
            edits[f"ppt/slides/slide{number}.xml"] = doc.toxml(encoding="utf-8")
        edits["ppt/presentation.xml"] = presentation.toxml(encoding="utf-8")
        edits["ppt/_rels/presentation.xml.rels"] = rels.toxml(encoding="utf-8")
        edits["[Content_Types].xml"] = content.toxml(encoding="utf-8")
    return _package("upshift_monthly.pptx", edits)
