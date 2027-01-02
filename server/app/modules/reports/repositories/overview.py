"""The reports overview."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories.activity import activity_summary
from app.modules.reports.repositories.overview_events import (
    load_categories,
    load_recent,
    load_reports_by_dz,
    load_reports_by_org,
    load_school_attendance_rates,
    load_submission_trends,
    load_top_dz,
    load_top_orgs,
    load_trends,
    load_verified_achievements,
)
from app.modules.reports.repositories.overview_filters import (
    load_dz_options,
    load_event_type_options,
    load_org_options,
    load_organization_type_options,
)
from app.modules.reports.repositories.overview_volunteers import (
    load_event_participation_by_gender,
    load_gender_participation_trends,
    load_participation_by_gender,
    load_participation_frequency,
    load_top_volunteers,
    load_volunteer_growth,
    load_volunteer_population,
    load_volunteers_by_gender,
)
from app.modules.reports.repositories.queries import (
    ReportScope,
    _params,
    attendance_rate,
)
from app.modules.reports.schemas.report import (
    AchievementTrendPoint,
    AttentionItem,
    BreakdownPoint,
    EventGenderPoint,
    GenderTrendPoint,
    Metric,
    RecentEvent,
    ReportFilters,
    ReportOption,
    ReportOptions,
    ReportsOverview,
    TopVolunteerPoint,
    TrendPoint,
    VolunteerTrendPoint,
)


async def overview(
    db: AsyncSession, filters: ReportFilters, scope: ReportScope
) -> ReportsOverview:
    params = _params(filters, scope)
    summary = await activity_summary(db, filters, scope)
    registrations = int(summary["registrations"])
    attendance = int(summary["attendance"])
    rate = attendance_rate(attendance, registrations)
    metric_defs = [
        ("total_events", "Total events", "count", "/dashboard/reports/events"),
        ("completed_events", "Completed events", "count", "/dashboard/reports/events"),
        ("registrations", "Event registrations", "count", "/dashboard/reports/events"),
        ("attendance", "Actual participation", "count", "/dashboard/reports/events"),
        (
            "unique_participants",
            "Unique participating volunteers",
            "count",
            "/dashboard/reports/volunteers",
        ),
        ("attendance_rate", "Attendance rate", "percent", "/dashboard/reports/events"),
        (
            "volunteer_service_hours",
            "Verified volunteer service hours",
            "hours",
            "/dashboard/reports/events",
        ),
        (
            "reports_due",
            "Event reports requiring submission",
            "count",
            "/dashboard/reports/events",
        ),
        (
            "participating_organizations",
            "Participating schools/clusters",
            "count",
            "/dashboard/reports/events",
        ),
    ]
    values = {**summary, "attendance_rate": rate}
    metrics = [
        Metric(key=k, label=l, value=float(values[k]), unit=u, detail_href=h)
        for k, l, u, h in metric_defs
    ]

    volunteer_population = await load_volunteer_population(db, params)
    metrics.append(
        Metric(
            key="total_volunteers",
            label="Total volunteers",
            value=float(volunteer_population["total_volunteers"]),
            unit="count",
        )
    )

    bucket = {
        "daily": ("hour", "1 hour", "HH24:00"),
        "weekly": ("day", "1 day", "Dy DD"),
        "monthly": ("week", "1 week", "DD Mon"),
        "yearly": ("month", "1 month", "Mon"),
    }[filters.period]
    unit, interval, label_format = bucket
    volunteer_growth = await load_volunteer_growth(
        db, interval, label_format, params, unit
    )
    top_volunteers = await load_top_volunteers(db, params)

    bucket = {
        "daily": ("hour", "1 hour", "HH24:00"),
        "weekly": ("day", "1 day", "Dy DD"),
        "monthly": ("day", "1 day", "DD Mon"),
        "yearly": ("month", "1 month", "Mon"),
    }[filters.period]
    unit, interval, label_format = bucket
    trends = await load_trends(db, interval, label_format, params, unit)
    categories = await load_categories(db, params)
    top_orgs = await load_top_orgs(db, params)
    school_attendance_rates = await load_school_attendance_rates(db, params)
    top_dz = await load_top_dz(db, params)
    reports_by_org = await load_reports_by_org(db, params)
    reports_by_dz = await load_reports_by_dz(db, params)
    submission_trends = await load_submission_trends(
        db, interval, label_format, params, unit
    )
    participation_frequency = await load_participation_frequency(db, params)
    participation_by_gender = await load_participation_by_gender(db, params)
    gender_participation_trends = await load_gender_participation_trends(
        db, interval, label_format, params, unit
    )
    event_participation_by_gender = await load_event_participation_by_gender(db, params)
    volunteers_by_gender = await load_volunteers_by_gender(db, params)
    recent = await load_recent(db, params)
    org_options = await load_org_options(db, params)
    dz_options = await load_dz_options(db, params)
    event_type_options = await load_event_type_options(db, params)
    organization_type_options = await load_organization_type_options(db, params)
    (
        verified_achievements,
        verified_achievement_trends,
    ) = await load_verified_achievements(db, filters, scope)
    return ReportsOverview(
        filters=filters,
        metrics=metrics,
        volunteer_growth_trends=[VolunteerTrendPoint(**r) for r in volunteer_growth],
        top_volunteers=[TopVolunteerPoint(**r) for r in top_volunteers],
        trends=[TrendPoint(**r) for r in trends],
        events_by_category=[BreakdownPoint(**r) for r in categories],
        top_organizations=[BreakdownPoint(**r) for r in top_orgs],
        school_attendance_rates=[BreakdownPoint(**r) for r in school_attendance_rates],
        top_dzongkhags=[BreakdownPoint(**r) for r in top_dz],
        reports_by_organization=[BreakdownPoint(**r) for r in reports_by_org],
        reports_by_dzongkhag=[BreakdownPoint(**r) for r in reports_by_dz],
        submission_trends=[TrendPoint(**r) for r in submission_trends],
        participation_frequency=[BreakdownPoint(**r) for r in participation_frequency],
        participation_by_gender=[BreakdownPoint(**r) for r in participation_by_gender],
        volunteers_by_gender=[BreakdownPoint(**r) for r in volunteers_by_gender],
        gender_participation_trends=[
            GenderTrendPoint(**r) for r in gender_participation_trends
        ],
        event_participation_by_gender=[
            EventGenderPoint(**r) for r in event_participation_by_gender
        ],
        verified_achievements=[
            BreakdownPoint(**dict(r)) for r in verified_achievements
        ],
        verified_achievement_trends=[
            AchievementTrendPoint(**dict(r)) for r in verified_achievement_trends
        ],
        recent_completed_events=[RecentEvent(**r) for r in recent],
        attention=[
            AttentionItem(
                key="pending-events",
                label="Events pending approval",
                count=int(summary["pending_events"]),
                href="/dashboard/events",
            ),
            AttentionItem(
                key="pending-attendance",
                label="Attendance records requiring review",
                count=int(summary["pending_attendance"]),
                href="/dashboard/reports/events",
            ),
            AttentionItem(
                key="pending-reports",
                label="Event reports returned for changes",
                count=int(summary["pending_reports"]),
                href="/dashboard/events/reports",
            ),
        ],
        options=ReportOptions(
            organizations=[ReportOption(**r) for r in org_options],
            dzongkhags=[ReportOption(**r) for r in dz_options],
            event_types=[ReportOption(**r) for r in event_type_options],
            organization_types=[ReportOption(**r) for r in organization_type_options],
        ),
    )
