"""Render a private, paginated record of an automatic selection."""

import asyncio
from base64 import b64encode
from functools import cache
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from playwright.async_api import Error as PdfRenderError
from sqlalchemy import func, select

from app.modules.events.services.certificate_pdf import render_certificate_pdf
from app.modules.onboarding.services.common import now
from app.modules.users.models import User, UserProfile
from app.modules.volunteer_shortlists.models import VolunteerShortlistMember as Member
from app.modules.volunteer_shortlists.repositories import shortlists as repo
from app.modules.volunteer_shortlists.services import selection
from app.modules.volunteer_shortlists.services import shortlists as services

REPORT_SLOTS = asyncio.Semaphore(2)
REPORT_TIMEZONE = ZoneInfo("Asia/Thimphu")
LOGO_PATH = Path(__file__).resolve().parents[2] / "events" / "vmis-logo.png"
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
    "gender": "Gender",
    "min_events": "Minimum attended events",
    "preferred_location": "Preferred location",
    "event_threshold": "Preferred minimum attended events",
}
RANKING_LABELS = {
    "verified_hours": "Most verified participation hours",
    "attended_events": "Most events attended",
    "preferred_location": "Preferred location",
    "event_threshold": "Preferred minimum attended events",
}


@cache
def logo_data_url() -> str:
    return "data:image/png;base64," + b64encode(LOGO_PATH.read_bytes()).decode("ascii")


def report_time(value) -> str:
    return value.astimezone(REPORT_TIMEZONE).strftime("%d %b %Y, %H:%M:%S (UTC+06:00)")


async def generator_name(db, actor) -> str:
    name, username = (
        await db.execute(
            select(UserProfile.full_name, User.username)
            .select_from(User)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(User.id == actor.user_id)
        )
    ).one()
    return f"{name.strip()} (@{username})" if name and name.strip() else f"@{username}"


def report_html(run, rows, exported_at, generated_by):
    waitlist_capacity = getattr(run, "waitlist_capacity", None)
    remaining = run.eligible_count - run.selected_count
    waitlisted = (
        remaining if waitlist_capacity is None else min(remaining, waitlist_capacity)
    )
    last_waitlist_position = run.selected_count + waitlisted
    ordered = []
    for position, name, username in rows:
        decision = (
            "Selected"
            if position <= run.selected_count
            else f"Waitlist {position - run.selected_count}"
            if position <= last_waitlist_position
            else "Eligible, no place"
        )
        status = (
            "selected"
            if position <= run.selected_count
            else ("waitlisted" if position <= last_waitlist_position else "eligible")
        )
        ordered.append(
            f"<tr><td>{position}</td><td>{escape(name or username)}</td>"
            f'<td>{escape(username)}</td><td class="{status}">{decision}</td></tr>'
        )
    criteria = "".join(
        f"<li><strong>{CRITERIA_NAMES[key]}</strong> {escape(value)}</li>"
        for key, value in run.criteria_labels.items()
    )
    rationale = f"<p>{escape(run.rationale)}</p>" if run.rationale else ""
    method = {
        "draw": "Random draw",
        "all": "All eligible volunteers",
        "ranked": "Ranked selection",
    }[run.method]
    priorities = ", then ".join(
        RANKING_LABELS[key] for key in getattr(run, "ranking", [])
    )
    tie_note = {
        "rank-delegated-tenure-v1": "Ties resolved by earliest volunteer enrollment, with record order for exact matches.",
        "rank-user-choice-v1": "Tied places were assigned by the shortlist owner.",
        "rank-mixed-ties-v1": "The shortlist owner chose some tied places and delegated the others to the enrollment rule.",
    }.get(getattr(run, "algorithm", ""))
    hidden = run.eligible_count - len(ordered)
    capacity = (
        f"<p>Places: {run.capacity} | Unfilled: {run.capacity - run.selected_count}</p>"
        if run.capacity is not None
        else ""
    )
    return document_html(
        "Volunteer selection report",
        f"""
    <section class="summary" aria-label="Selection summary">
      <div><strong>{run.eligible_count}</strong><span>Eligible</span></div>
      <div><strong>{run.selected_count}</strong><span>Selected</span></div>
      <div><strong>{waitlisted}</strong><span>Waitlisted</span></div>
    </section>
    <h2>Selection criteria</h2>
    <p><strong>{method}</strong></p>
    {f"<p>Ranking: {priorities}</p>" if priorities else ""}
    {f"<p>{tie_note}</p>" if tie_note else ""}
    {capacity}
    {f"<p>Waitlist limit: {waitlist_capacity} | Unfilled: {waitlist_capacity - waitlisted}</p>" if waitlist_capacity is not None else ""}
    {"<ul>" + criteria + "</ul>" if criteria else "<p>All active volunteers in scope.</p>"}
    {rationale}
    <h2>Volunteer results</h2>
    <p class="label">{f"{hidden} historical records unavailable in your current scope. " if hidden else ""}
    Names reflect current volunteer records.</p>
    <table><thead><tr><th style="width:9%">Order</th><th style="width:40%">Volunteer</th>
    <th style="width:29%">Username</th><th>Outcome</th></tr></thead>
    <tbody>{"".join(ordered) or '<tr><td colspan="4">No results are visible in your current scope.</td></tr>'}</tbody></table>""",
        shortlist_name=run.shortlist_name,
        generated_by=generated_by,
        exported_at=exported_at,
        reference_label="Run ID",
        reference=str(run.id),
        selection_recorded=run.applied_at,
    )


def document_html(
    title,
    content,
    *,
    shortlist_name,
    generated_by,
    exported_at,
    reference_label,
    reference,
    selection_recorded=None,
):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <title>{title}</title><style>
    @page {{ size: A4; margin: 15mm 15mm;
      @bottom-left {{ content: "VMIS  /  Volunteer shortlisting"; color: #62564b; font: 8pt Arial, sans-serif; }}
      @bottom-right {{ content: "Page " counter(page) " of " counter(pages);
        color: #62564b; font: 8pt Arial, sans-serif; }} }}
    body {{ margin: 0; font: 10pt/1.45 Arial, sans-serif; color: #29231d; }}
    header {{ border-top: 4pt solid #f08a24; padding-top: 12pt; break-inside: avoid; }}
    .brand {{ display: flex; align-items: center; gap: 9pt; color: #62564b; font-size: 9pt; }}
    .brand img {{ width: 34pt; height: 34pt; object-fit: contain; }}
    h1 {{ font-size: 23pt; line-height: 1.12; margin: 9pt 0 4pt; }}
    h2 {{ font-size: 13pt; margin: 16pt 0 5pt; break-after: avoid; }}
    p {{ margin: 0 0 5pt; }}
    h1, p, li, dd {{ overflow-wrap: anywhere; }}
    .subtitle {{ font-size: 13pt; color: #62564b; margin-bottom: 12pt; }}
    .metadata {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 6pt 16pt; margin: 0 0 14pt; padding: 9pt 11pt; background: #f6f0e8; font-size: 9pt; }}
    dt {{ font-weight: bold; }} dd {{ margin: 0; }}
    .summary {{ display: flex; gap: 12pt; padding: 8pt 0; border-block: 1px solid #e8ddd1; break-inside: avoid; }}
    .summary div {{ flex: 1; }}
    .summary strong {{ display: block; color: #9a3412; font-size: 18pt; line-height: 1.2; }}
    .summary span, .label {{ color: #62564b; font-size: 9pt; }}
    ul {{ margin: 6pt 0; padding-left: 14pt; }}
    table {{ border-collapse: collapse; width: 100%; table-layout: fixed; }}
    th, td {{ text-align: left; vertical-align: top; padding: 6pt; border-bottom: 1px solid #e8ddd1;
      vertical-align: top; overflow-wrap: anywhere; }}
    th {{ background: #29231d; color: #ffffff; }}
    tbody tr:nth-child(even) {{ background: #fafaf9; }}
    td.selected {{ color: #9a3412; font-weight: bold; }}
    td.waitlisted {{ font-weight: bold; }}
    tr {{ break-inside: avoid; }}
    thead {{ display: table-header-group; }}
    </style></head><body>
    <header>
      <div class="brand"><img src="{logo_data_url()}" alt="VMIS logo"><span>Volunteer Management Information System</span></div>
      <h1>{title}</h1>
      <p class="subtitle">{escape(shortlist_name)}</p>
      <dl class="metadata">
        <div><dt>Generated by</dt><dd>{escape(generated_by)}</dd></div>
        <div><dt>Generated on</dt><dd>{report_time(exported_at)}</dd></div>
        <div><dt>{reference_label}</dt><dd>{escape(reference)}</dd></div>
        {f"<div><dt>Selection recorded</dt><dd>{report_time(selection_recorded)}</dd></div>" if selection_recorded else ""}
      </dl>
    </header>
    {content}</body></html>"""


async def current_document(db, actor, shortlist_id):
    row = await services.retrieve(db, actor, shortlist_id, lock=True)
    allowed = repo.candidates(actor).with_only_columns(User.id)
    rows = (
        await db.execute(
            select(UserProfile.full_name, User.username)
            .select_from(Member)
            .join(User, User.id == Member.volunteer_user_id)
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(Member.shortlist_id == row.id, User.id.in_(allowed))
            .order_by(
                func.lower(func.coalesce(UserProfile.full_name, User.username)), User.id
            )
            .limit(selection.MAX_POOL + 1)
        )
    ).all()
    if len(rows) > selection.MAX_POOL:
        raise HTTPException(422, "This export supports up to 5,000 volunteers.")
    members = "".join(
        f"<tr><td>{escape(name or username)}</td><td>{escape(username)}</td></tr>"
        for name, username in rows
    )
    return f"{row.id}-v{row.version}", document_html(
        "Current volunteer shortlist",
        f"""
    <p>{escape(row.purpose)}</p>
    <h2>Shortlisted volunteers</h2>
    <p class="label">{len(rows)} visible in your current scope</p>
    <table><thead><tr><th>Volunteer</th><th>Username</th></tr></thead>
    <tbody>{members or '<tr><td colspan="2">No volunteers are shortlisted in your current scope.</td></tr>'}</tbody></table>""",
        shortlist_name=row.name,
        generated_by=await generator_name(db, actor),
        exported_at=now(),
        reference_label="Shortlist version",
        reference=str(row.version),
    )


async def download(db, actor, shortlist_id, requested_run=None, *, current=False):
    if REPORT_SLOTS.locked():
        raise HTTPException(503, "Report generation is busy. Try again shortly.")
    async with REPORT_SLOTS:
        if current:
            run_id, document = await current_document(db, actor, shortlist_id)
        else:
            run, statement = await selection.visible_results(
                db, actor, shortlist_id, requested_run
            )
            rows = (await db.execute(statement)).all()
            run_id = run.id
            generated_by = await generator_name(db, actor)
            document = report_html(run, rows, now(), generated_by)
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
