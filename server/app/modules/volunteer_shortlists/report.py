"""Render a private, paginated record of an automatic selection."""

import asyncio
from datetime import UTC
from html import escape

from fastapi import HTTPException
from playwright.async_api import Error as PdfRenderError

from app.modules.events.services.certificate_pdf import render_certificate_pdf
from app.modules.onboarding.services.common import now

from . import selection

REPORT_SLOTS = asyncio.Semaphore(2)
CRITERIA_NAMES = {
    "country_id": "Country",
    "location_id": "Location",
    "organization_id": "Organization / Institution",
    "qualification_id": "Qualification",
    "skill_id": "Approved skill",
    "min_age": "Minimum age",
    "max_age": "Maximum age",
    "min_hours": "Minimum verified hours",
    "max_hours": "Maximum verified hours",
}


def report_html(run, rows, exported_at):
    ordered = []
    for position, name, username in rows:
        decision = (
            "Selected"
            if position <= run.selected_count
            else f"Waitlist {position - run.selected_count}"
        )
        ordered.append(
            f"<tr><td>{position}</td><td>{escape(name or username)}</td>"
            f"<td>{escape(username)}</td><td>{decision}</td></tr>"
        )
    criteria = "".join(
        f"<li><strong>{CRITERIA_NAMES[key]}</strong> {escape(value)}</li>"
        for key, value in run.criteria_labels.items()
    )
    rationale = f"<p>{escape(run.rationale)}</p>" if run.rationale else ""
    method = "Random draw" if run.method == "draw" else "All eligible volunteers"
    hidden = run.eligible_count - len(ordered)
    capacity = (
        f"<p>Places: {run.capacity} | Unfilled: {run.capacity - run.selected_count}</p>"
        if run.capacity is not None
        else ""
    )
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <title>Volunteer selection report</title><style>
    @page {{ size: A4; margin: 15mm 14mm;
      @bottom-center {{ content: "Page " counter(page) " of " counter(pages);
        color: #415268; font: 9pt Arial, sans-serif; }} }}
    body {{ font: 10.5pt Arial, sans-serif; color: #172333; }}
    h1 {{ font-size: 23pt; margin: 0 0 6pt; }}
    h2 {{ font-size: 13pt; margin: 16pt 0 6pt; }}
    p, li {{ overflow-wrap: anywhere; }}
    .label {{ color: #415268; font-size: 9pt; }}
    table {{ border-collapse: collapse; width: 100%; table-layout: fixed; }}
    th, td {{ text-align: left; padding: 6pt; border-bottom: 1px solid #d9e0e8;
      vertical-align: top; overflow-wrap: anywhere; }}
    th {{ background: #eaf0f6; }}
    tr {{ break-inside: avoid; }}
    thead {{ display: table-header-group; }}
    </style></head><body>
    <p class="label">VMIS &nbsp; / &nbsp; VOLUNTEER SHORTLISTING</p>
    <h1>Volunteer selection report</h1>
    <h2>{escape(run.shortlist_name)}</h2>
    <p class="label">Run ID: {run.id}<br>
    Selection recorded: {run.applied_at.astimezone(UTC):%Y-%m-%d %H:%M:%S UTC}<br>
    Report generated: {exported_at.astimezone(UTC):%Y-%m-%d %H:%M:%S UTC}</p>
    <p><strong>{method}</strong></p>
    <p>Eligible: {run.eligible_count} | Selected: {run.selected_count} |
      Waitlisted: {run.eligible_count - run.selected_count}</p>{capacity}
    <h2>Selection criteria</h2>
    {"<ul>" + criteria + "</ul>" if criteria else "<p>All active volunteers in scope.</p>"}
    {rationale}
    <h2>Selection and waitlist order</h2>
    <p class="label">{hidden} historical records unavailable in your current scope.
    Names reflect current volunteer records.</p>
    <table><thead><tr><th style="width:9%">Order</th><th style="width:40%">Volunteer</th>
    <th style="width:29%">Username</th><th>Outcome</th></tr></thead>
    <tbody>{"".join(ordered)}</tbody></table></body></html>"""


async def download(db, actor, shortlist_id, requested_run=None):
    if REPORT_SLOTS.locked():
        raise HTTPException(503, "Report generation is busy. Try again shortly.")
    async with REPORT_SLOTS:
        run, statement = await selection.visible_results(
            db, actor, shortlist_id, requested_run
        )
        rows = (await db.execute(statement)).all()
        run_id = run.id
        document = report_html(run, rows, now())
        await db.rollback()
        try:
            async with asyncio.timeout(45):
                pdf = await render_certificate_pdf(document, landscape=False)
        except TimeoutError:
            raise HTTPException(
                503, "Report generation timed out. Try again shortly."
            ) from None
        except PdfRenderError:
            raise HTTPException(
                503, "PDF rendering is currently unavailable."
            ) from None
        return run_id, pdf
