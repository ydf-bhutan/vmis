"""Read bounded, authorized reporting evidence for Vimo."""

import hashlib
import json
import re
from calendar import monthrange
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from html import unescape
from statistics import median
from urllib.parse import urlencode
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import String, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assistant.services.capability_access import (
    Capability,
    capability_available,
)
from app.modules.coordinators.services.scope import area_scope
from app.modules.events.models.event import Event, EventReport
from app.modules.onboarding.services.common import WorkflowActor, get_actor
from app.modules.organizations.models import Organization
from app.modules.reports import programme_analytics
from app.modules.reports import repositories as repo
from app.modules.reports.annual_work_plan import business_today, read_plan
from app.modules.reports.assistant_schemas import ReportContext, ReportQuestion, Window
from app.modules.reports.models import UpshiftMonthlyReport, YviaPeriodReport
from app.modules.reports.programme_schemas import ProgrammeAnalyticsQuery
from app.modules.reports.schemas import ReportFilters
from app.modules.reports.scope import report_scope
from app.modules.reports.upshift import (
    MonthKey,
    SessionEvidenceRequest,
    UpshiftInput,
    session_evidence,
)
from app.modules.reports.yvia_period import (
    PeriodNarrative,
    _organizations,
    programme_organizations,
)
from app.modules.users.models import User
from app.shared import PaginationParams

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


class CatalogMatchError(ValueError):
    pass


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


@dataclass(frozen=True)
class ReportAccess:
    actor: WorkflowActor
    scope: repo.ReportScope

    async def digest(self, db: AsyncSession) -> str:
        if self.scope.role == "ADMIN":
            return "v1:admin"
        statement = programme_organizations(self.actor)
        organizations = sorted(
            set(
                await db.scalars(
                    statement.with_only_columns(cast(Organization.id, String))
                )
            )
        )
        areas = sorted(
            str(area) for area in await db.scalars(area_scope(self.actor.user_id))
        )
        scope = json.dumps([self.scope.role, organizations, areas])
        return "v1:" + hashlib.sha256(scope.encode()).hexdigest()


async def get_report_access(db: AsyncSession, user: User) -> ReportAccess | None:
    actor = await get_actor(user, db)
    if "reports.read" not in actor.permissions:
        return None
    try:
        return ReportAccess(actor, report_scope(actor))
    except HTTPException as exc:
        if exc.status_code != 403:
            raise
        return None


async def get_vimo_report_access(db: AsyncSession, user: User) -> ReportAccess | None:
    access = await get_report_access(db, user)
    if access and await capability_available(
        db, Capability.REPORTING, access.actor.permissions
    ):
        return access
    return None


async def report_access_is_current(
    db: AsyncSession, user: User, digest: str, event_ids: set[UUID]
) -> bool:
    access = await get_vimo_report_access(db, user)
    if access is None or await access.digest(db) != digest:
        return False
    visible = await programme_analytics.visible_event_ids(db, access.actor, event_ids)
    return len(visible) == len(event_ids)


def source(label: str, path: str, values: dict | None = None) -> dict:
    query = urlencode(
        {key: value for key, value in (values or {}).items() if value is not None}
    )
    return {
        "label": label,
        "href": f"/dashboard/{path}" + (f"?{query}" if query else ""),
    }


async def resolve_option(db, statement, id_column, name_column, name, label):
    # Use literal substring matching. Prefer a unique exact name.
    rows = (
        await db.execute(
            statement.where(name_column.icontains(name, autoescape=True))
            .order_by(
                (func.lower(name_column) == name.lower()).desc(), name_column, id_column
            )
            .limit(9)
        )
    ).all()
    exact = [row for row in rows if row[1].casefold() == name.casefold()]
    if len(exact) == 1:
        return exact[0][0]
    if len(rows) == 1:
        return rows[0][0]
    if rows:
        choices = ", ".join(row[1] for row in rows[:6])
        raise CatalogMatchError(
            f"Several {label} entries match. Ask the user to choose from: {choices}."
        )
    raise CatalogMatchError(
        f"No accessible {label} entry matched. Ask the user for the full catalog name."
    )


async def filters_for(db, access, question: ReportQuestion, context, window):
    values = (
        context.model_dump(
            include={"organization_id", "dzongkhag_id", "event_type_id", "event_status"}
        )
        if context and context.dataset == question.dataset
        else {}
    )
    organization = question.organization
    use_assigned_scope = (
        organization is not None
        and organization.casefold()
        in {"my assigned school", "my assigned organization", "my assigned institution"}
        and access.scope.role == "CLUSTER_COORDINATOR"
    )
    if use_assigned_scope:
        organization = None
    if question.all_organizations and not use_assigned_scope:
        values["organization_id"] = None
    if question.dataset == "activity":
        orgs = programme_organizations(access.actor)
    else:
        orgs, _ = _organizations(access.actor)
    if organization:
        values["organization_id"] = await resolve_option(
            db,
            orgs.with_only_columns(Organization.id, Organization.name),
            Organization.id,
            Organization.name,
            organization,
            "Organization / Institution",
        )
    elif values.get("organization_id") and not await db.scalar(
        orgs.with_only_columns(Organization.id).where(
            Organization.id == values["organization_id"]
        )
    ):
        raise CatalogMatchError(
            "The selected Organization / Institution is outside your reporting scope."
        )

    if question.dzongkhag:
        from app.modules.locations.models import Location, LocationType

        locations = (
            select(Location.id, Location.name)
            .join(LocationType, LocationType.id == Location.location_type_id)
            .where(Location.is_active.is_(True), LocationType.code == "DZONGKHAG")
        )
        if access.scope.role == "DZONGKHAG_COORDINATOR":
            locations = locations.where(
                Location.id.in_(area_scope(access.actor.user_id))
            )
        values["dzongkhag_id"] = await resolve_option(
            db, locations, Location.id, Location.name, question.dzongkhag, "Dzongkhag"
        )
    if question.dataset == "activity":
        from app.modules.event_types.models.event_type import EventType

        if question.event_type:
            values["event_type_id"] = await resolve_option(
                db,
                select(EventType.id, EventType.name).where(
                    EventType.is_active.is_(True)
                ),
                EventType.id,
                EventType.name,
                question.event_type,
                "event type",
            )
        if question.event_status:
            values["event_status"] = question.event_status
    else:
        values.pop("event_type_id", None)
        values.pop("event_status", None)
    return ReportFilters(date_from=window.date_from, date_to=window.date_to, **values)


def date_window(question: ReportQuestion, context: ReportContext | None) -> Window:
    if question.window:
        return question.window
    if context and context.dataset == question.dataset:
        return Window(date_from=context.date_from, date_to=context.date_to)
    today = business_today()
    return Window(date_from=today.replace(day=1), date_to=today)


def participation_change(current: dict, previous: dict) -> dict:
    return {
        key: current[key] - previous[key]
        for key in (
            "total_events",
            "completed_events",
            "registrations",
            "verified_attendance",
            "unique_participants",
            "pending_attendance",
        )
    }


async def activity_totals(db, filters, scope):
    totals = await repo.activity_summary(db, filters, scope)
    attendance = totals.pop("attendance")
    totals.update(
        verified_attendance=attendance,
        attendance_rate=repo.attendance_rate(attendance, totals["registrations"])
        if totals["registrations"]
        else None,
    )
    return totals


async def usual_participation(db, filters, scope) -> dict:
    days = (filters.date_to - filters.date_from).days + 1
    if (
        days > 31
        or filters.date_to >= business_today()
        or filters.event_status not in (None, "COMPLETED")
    ):
        return {
            "assessment": "Use a closed period of up to 31 days for a participation baseline."
        }
    end = filters.date_from - timedelta(days=1)
    history = filters.model_copy(
        update={
            "date_from": end - timedelta(days=12 * days - 1),
            "date_to": end,
            "event_status": "COMPLETED",
        }
    )
    baseline = await repo.activity_baseline(db, history, scope, days)
    values = [row["unique_participants"] for row in baseline]
    completed = await activity_totals(
        db, filters.model_copy(update={"event_status": "COMPLETED"}), scope
    )
    if len(values) < 8 or not completed["completed_events"]:
        return {
            "assessment": "Insufficient comparable periods with completed events.",
            "periods": len(values),
        }
    center = median(values)
    spread = median(abs(value - center) for value in values)
    current = completed["unique_participants"]
    return {
        "assessment": (
            "Baseline variation is too small for this check."
            if not spread
            else "Unusual compared with the recent baseline."
            if abs(current - center) > 3 * 1.4826 * spread
            else "Within the recent baseline."
        ),
        "current_completed_event_unique_participants": current,
        "historical_median": center,
        "periods_with_completed_events": len(values),
        "days_per_period": days,
    }


async def activity(db, access, question, filters, include_excerpt):
    totals = await activity_totals(db, filters, access.scope)
    values = filters.model_dump(mode="json", exclude_none=True)
    result = {
        "totals": totals,
        "filters": values,
        "activity_access": {
            "ADMIN": "deployment",
            "CLUSTER_COORDINATOR": "assigned_organizations",
            "DZONGKHAG_COORDINATOR": "assigned_dzongkhags",
        }[access.scope.role],
        "sources": [source("Activity reports", "reports/events", values)],
    }
    if question.compare_with:
        comparison = filters.model_copy(update=question.compare_with.model_dump())
        previous = await activity_totals(db, comparison, access.scope)
        comparison_values = comparison.model_dump(mode="json", exclude_none=True)
        result["comparison"] = {
            "totals": previous,
            "filters": comparison_values,
            "change": participation_change(totals, previous),
        }
        result["sources"].append(
            source("Comparison activity reports", "reports/events", comparison_values)
        )
    if question.check_unusual:
        result["baseline"] = await usual_participation(db, filters, access.scope)
    if question.include_records:
        performance = await programme_analytics.event_rows(
            db,
            access.actor,
            ProgrammeAnalyticsQuery.model_validate(values, extra="ignore"),
            PaginationParams(page=1, page_size=12),
            demand=True,
        )
        await programme_analytics.add_event_links(db, access.actor, performance)
        result["_performance_event_ids"] = [row.id for row in performance]
        result["event_performance_sample"] = [
            {
                **row.model_dump(
                    include={
                        "title",
                        "day",
                        "capacity",
                        "confirmed",
                        "waitlisted",
                        "present",
                        "absent",
                        "pending_review",
                    }
                ),
                "unmarked": row.confirmed
                - row.present
                - row.absent
                - row.pending_review,
                "attendance_rate_resolved": round(
                    100 * row.present / (row.present + row.absent), 1
                )
                if row.present + row.absent
                else None,
                "source": {"label": row.title, "href": row.event_href}
                if row.event_href
                else source("Programme reports", "reports"),
            }
            for row in performance
        ]
        rows = await repo.activity_report_evidence(db, filters, access.scope)
        result["completed_activity_records_total"] = rows[0]["total"] if rows else 0
        result["completed_activity_records"] = [
            {
                "date": row["day"],
                "status": row["status"],
                "workflow_stage": row["workflow_stage"],
                "has_summary": row["has_summary"],
                "has_outcomes": row["has_outcomes"],
                "has_annex": row["has_annex"],
                **{
                    key: narrative_signals(
                        row[key], include_excerpt and index < MAX_EXCERPT_RECORDS
                    )
                    for key in ("outcomes", "challenges", "upcoming_plans")
                },
                "source": source(
                    f"Activity report · {row['day']}",
                    f"events/{row['id']}",
                    {"tab": "report"},
                ),
            }
            for index, row in enumerate(rows)
        ]
    return result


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


async def read_reporting_evidence(
    db: AsyncSession,
    access: ReportAccess,
    question: ReportQuestion,
    context: ReportContext | None,
    *,
    include_excerpt: bool = False,
) -> dict:
    if question.dataset == "work_plan":
        year = question.year or (
            context.year if context and context.dataset == "work_plan" else None
        )
        return await work_plan(
            db, access, year or business_today().year, include_excerpt
        )
    window = date_window(question, context)
    filters = await filters_for(db, access, question, context, window)
    if question.dataset == "activity":
        return await activity(db, access, question, filters, include_excerpt)
    result = await program_reports(
        db, access, question.dataset, filters, include_excerpt, question.include_records
    )
    if question.compare_with:
        result["comparison"] = await program_reports(
            db,
            access,
            question.dataset,
            filters.model_copy(update=question.compare_with.model_dump()),
            include_excerpt,
            question.include_records,
        )
    return result
