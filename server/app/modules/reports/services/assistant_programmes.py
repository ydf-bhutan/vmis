import re
from calendar import monthrange
from collections import Counter
from html import unescape

from fastapi import HTTPException
from sqlalchemy import func, select

from app.modules.events.models.event import Event
from app.modules.events.models.report import EventReport
from app.modules.organizations.models import Organization
from app.modules.reports.models import UpshiftMonthlyReport, YviaPeriodReport
from app.modules.reports.schemas.upshift import (
    MonthKey,
    SessionEvidenceRequest,
    UpshiftInput,
)
from app.modules.reports.schemas.yvia_period import PeriodNarrative
from app.modules.reports.services.annual_work_plan import read_plan
from app.modules.reports.services.assistant_sources import source
from app.modules.reports.services.upshift import session_evidence
from app.modules.reports.services.yvia_evidence import _organizations

MAX_EXCERPT_RECORDS = 4


MAX_EXCERPT_LENGTH = 360


THEMES = {
    "funding": r"\b(budget|fund(?:s|ing)?|financ(?:e|ial)|grants?)\b",
    "materials and equipment": r"\b(materials?|equipment|supplies|tools?|kits?|prototyp\w*)\b",
    "transport and access": r"\b(transport(?:ation)?|travel|distance|accessibility)\b",
    "training and mentoring": r"\b(train(?:er|ers|ing)|mentor\w*|facilitat\w*|coach\w*)\b",
    "time and scheduling": r"\b(schedul\w*|timing|time constraints?|exams?|deadlines?)\b",
    "participation and outreach": r"\b(attendance|participation|recruit\w*|outreach|engagement)\b",
    "technology and connectivity": r"\b(internet|connectivity|devices?|software|digital)\b",
    "partnership and coordination": r"\b(partner\w*|coordinat\w*|collaborat\w*)\b",
    "venue and logistics": r"\b(venue|space|logistic\w*|rooms?)\b",
}


def narrative_signals(value: str | None, include_excerpt: bool = False) -> dict | None:
    plain = " ".join(unescape(re.sub(r"<[^>]+>", " ", value or "")).split())
    if not plain:
        return None
    signals = {
        "recorded": True,
        "topics_mentioned": [
            topic
            for topic, pattern in THEMES.items()
            if re.search(pattern, plain, re.IGNORECASE)
        ],
    }
    if include_excerpt:
        signals["untrusted_excerpt"] = plain[:MAX_EXCERPT_LENGTH]
    return signals


def upshift_record(report: UpshiftInput, include_excerpt: bool = False) -> dict:
    stages = {
        "idea": "Idea",
        "ideation": "Idea",
        "design": "Design",
        "prototype": "Prototyping",
        "prototyping": "Prototyping",
        "testing": "Testing",
        "implementation": "Implementation",
        "completed": "Completed",
    }
    facts: dict[str, object] = {
        "monthly_engaged": report.monthly_engaged.total,
        "cumulative_reached": report.cumulative_reached.total,
        "cumulative_trained": report.cumulative_trained.total,
        "sessions_present": report.sessions_present,
        "sessions_expected": report.sessions_expected,
        "training_hours": report.training_hours,
        "funds_received_this_month": report.funds_this_month,
        "funds_received_cumulative": report.budget_received,
        "budget_used": report.budget_used,
        "linked_activities": len(report.linked_events),
        "has_evidence_links": bool(report.evidence_links),
        "has_photo_links": bool(report.photo_links),
        "project_count": len(report.projects),
        "projects_by_recorded_stage": dict(
            Counter(
                stages.get(project.stage.casefold(), "Other stage")
                for project in report.projects
            )
        ),
        "project_topics": dict(
            Counter(
                topic
                for project in report.projects
                for topic in (
                    narrative_signals(f"{project.problem} {project.solution}") or {}
                ).get("topics_mentioned", [])
            )
        ),
        **{
            key: narrative_signals(getattr(report, key), include_excerpt)
            for key in (
                "activities",
                "challenges",
                "lessons",
                "impact",
                "support_requested",
                "technical_support",
                "material_support",
            )
        },
    }
    if include_excerpt:
        facts["project_examples"] = [
            {
                "description": narrative_signals(project.name, True),
                "problem": narrative_signals(project.problem, True),
                "solution": narrative_signals(project.solution, True),
                "stage": narrative_signals(project.stage, True),
            }
            for project in report.projects[:3]
        ]
    return facts


def yvia_record(report: YviaPeriodReport, include_excerpt: bool) -> dict:
    narrative = PeriodNarrative.model_validate(report.narrative)
    evidence = (report.snapshot or {}).get("evidence", {})
    activities = evidence.get("activities", [])
    return {
        "status": report.status,
        "activities_in_submitted_evidence": len(activities) if evidence else None,
        "activities_with_annexes": sum(bool(row.get("annexes")) for row in activities)
        if evidence
        else None,
        "missing_event_reports": evidence.get("missing_reports"),
        "new_volunteers": evidence.get("new_volunteers"),
        "cumulative_volunteers": evidence.get("cumulative_volunteers"),
        "funds_raised": narrative.funds_raised,
        "funds_received": narrative.funds_received,
        "expenditure": narrative.expenditure,
        **{
            key: narrative_signals(getattr(narrative, key), include_excerpt)
            for key in (
                "overview",
                "achievements",
                "challenges",
                "opportunities",
                "upcoming_plans",
            )
        },
    }


async def program_reports(db, access, dataset, filters, include_excerpt, check_quality):
    orgs, _ = _organizations(access.actor)
    org_ids = orgs.with_only_columns(Organization.id)
    if filters.organization_id:
        org_ids = org_ids.where(Organization.id == filters.organization_id)
    if filters.dzongkhag_id:
        from app.modules.locations.models import Location

        areas = (
            select(Location.id)
            .where(Location.id == filters.dzongkhag_id)
            .cte(recursive=True)
        )
        areas = areas.union(
            select(Location.id).join(areas, Location.parent_id == areas.c.id)
        )
        org_ids = org_ids.where(Organization.location_id.in_(select(areas.c.id)))
    if dataset == "upshift":
        model = UpshiftMonthlyReport
        row_date = model.month
        start = filters.date_from.replace(day=1)
        criteria = (row_date >= start, row_date <= filters.date_to)
    else:
        model = YviaPeriodReport
        row_date = model.date_from
        criteria = (row_date >= filters.date_from, model.date_to <= filters.date_to)
        if access.scope.role != "CLUSTER_COORDINATOR":
            criteria += (model.status != "DRAFT",)
    query = select(model).where(model.organization_id.in_(org_ids), *criteria)
    total = await db.scalar(select(func.count()).select_from(query.subquery()))
    rows = (
        await db.execute(
            query.join(Organization, Organization.id == model.organization_id)
            .add_columns(Organization.name)
            .order_by(row_date.desc(), model.id)
            .limit(12)
        )
    ).all()
    path = {
        "ADMIN": "reports/submissions",
        "DZONGKHAG_COORDINATOR": "reports/clusters",
        "CLUSTER_COORDINATOR": "reports/mine",
    }[access.scope.role]
    label = (
        "UPSHIFT monthly check-in" if dataset == "upshift" else "Y-VIA progress report"
    )
    records = []
    for index, (row, organization_name) in enumerate(rows):
        expose_excerpt = include_excerpt and index < MAX_EXCERPT_RECORDS
        values = {"organization_id": row.organization_id, "report": dataset}
        if dataset == "upshift":
            report = UpshiftInput.model_validate(row.content)
            facts = upshift_record(report, expose_excerpt)
            if check_quality and report.linked_events:
                key = MonthKey(organization_id=row.organization_id, month=row.month)
                try:
                    verified = await session_evidence(
                        db,
                        access.actor,
                        key,
                        SessionEvidenceRequest(events=report.linked_events),
                    )
                except HTTPException as exc:
                    if exc.status_code != 422:
                        raise
                    facts["linked_session_evidence"] = (
                        "Incomplete or ineligible linked evidence"
                    )
                else:
                    facts["linked_session_evidence"] = verified.model_dump()
                    facts["differences_from_linked_sessions"] = [
                        field
                        for field in type(verified).model_fields
                        if getattr(report, field) is not None
                        and getattr(report, field) != getattr(verified, field)
                    ]
            values.update(
                date_from=row.month,
                date_to=row.month.replace(
                    day=monthrange(row.month.year, row.month.month)[1]
                ),
                month=row.month.isoformat()[:7],
            )
        else:
            facts = yvia_record(row, expose_excerpt)
            values.update(
                report_id=row.id,
                date_from=row.date_from,
                date_to=row.date_to,
            )
        records.append(
            {
                **facts,
                "organization": organization_name,
                "reporting_date": values["date_from"],
                "source": source(f"{label} · {values['date_from']}", path, values),
            }
        )
    return {
        "records": records,
        "matching_reports": total,
        "sources": [
            source(
                label,
                path,
                {
                    **filters.model_dump(mode="json", exclude_none=True),
                    "report": dataset,
                },
            )
        ],
        "filters": filters.model_dump(mode="json", exclude_none=True),
    }


async def work_plan(db, access, year: int, include_excerpt: bool):
    plan = await read_plan(db, access.actor, year)
    event_ids = {
        action.event_id for action in plan.actions if action.event_id is not None
    }
    existing_events = (
        set(await db.scalars(select(Event.id).where(Event.id.in_(event_ids))))
        if event_ids
        else set()
    )
    approved_reports = (
        set(
            await db.scalars(
                select(EventReport.event_id).where(
                    EventReport.event_id.in_(event_ids),
                    EventReport.status == "APPROVED",
                )
            )
        )
        if event_ids
        else set()
    )
    return {
        "year": year,
        "saved_plan": plan.version > 0,
        "status_counts": dict(Counter(plan.statuses)),
        "actions": [
            {
                "number": index,
                "status": status,
                "due_on": action.due_on,
                "completed_on": action.completed_on,
                "planned_amount": action.amount,
                "expected_outcome_recorded": bool(action.expected_outcome),
                "topics": narrative_signals(
                    f"{action.name} {action.expected_outcome}",
                    include_excerpt and index <= MAX_EXCERPT_RECORDS,
                ),
                "has_linked_activity": action.event_id is not None,
                "linked_activity_available": action.event_id in existing_events,
                "has_approved_activity_report": action.event_id in approved_reports,
                "source": source(
                    f"Action {index} activity",
                    f"events/{action.event_id}",
                    {"tab": "report"},
                )
                if action.event_id in existing_events
                else None,
            }
            for index, (action, status) in enumerate(
                zip(plan.actions, plan.statuses, strict=True), 1
            )
        ],
        "sources": [
            source(f"{year} Annual Work Plan", "reports/system", {"year": year})
        ],
    }
