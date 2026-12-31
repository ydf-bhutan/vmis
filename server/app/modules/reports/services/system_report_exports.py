import io
import zipfile
from xml.sax.saxutils import escape

from openpyxl import Workbook

from app.modules.reports.schemas.report import SystemReportRead
from app.modules.reports.services.report_exports import export_cell


def system_report_workbook(report: SystemReportRead) -> io.BytesIO:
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
    return output


def system_report_docx(report: SystemReportRead) -> bytes:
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
    return output.getvalue()
