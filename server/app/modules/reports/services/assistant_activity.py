from datetime import timedelta
from statistics import median

from app.modules.reports.repositories import activity as activity_repo
from app.modules.reports.repositories import queries as queries_repo
from app.modules.reports.schemas.programme import ProgrammeAnalyticsQuery
from app.modules.reports.services import programme_analytics
from app.modules.reports.services.annual_work_plan import business_today
from app.modules.reports.services.assistant_programmes import (
    MAX_EXCERPT_RECORDS,
    narrative_signals,
)
from app.modules.reports.services.assistant_sources import source
from app.shared import PaginationParams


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


def change_in_words(change: dict) -> dict[str, str]:
    """State each direction, because models can reverse a bare signed number."""
    return {
        key: (
            "no change from compare_with"
            if not value
            else f"{abs(value)} {'higher' if value > 0 else 'lower'} in window "
            "than in compare_with"
        )
        for key, value in change.items()
    }


async def activity_totals(db, filters, scope):
    totals = await activity_repo.activity_summary(db, filters, scope)
    attendance = totals.pop("attendance")
    totals.update(
        verified_attendance=attendance,
        attendance_rate=queries_repo.attendance_rate(
            attendance, totals["registrations"]
        )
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
    baseline = await activity_repo.activity_baseline(db, history, scope, days)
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
        change = participation_change(totals, previous)
        result["comparison"] = {
            "totals": previous,
            "filters": comparison_values,
            "change": change,
            "change_in_words": change_in_words(change),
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
        rows = await activity_repo.activity_report_evidence(db, filters, access.scope)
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
