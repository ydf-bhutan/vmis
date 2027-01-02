"""Event and report figures in the reports overview."""

from typing import Any

from sqlalchemy.engine import RowMapping
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories.queries import (
    EVENT_SCOPE,
    EVENT_STATUS,
    ReportScope,
    fetch_all,
)
from app.modules.reports.schemas.report import ReportFilters


async def load_trends(
    db: AsyncSession,
    interval: str,
    label_format: str,
    params: dict[str, Any],
    unit: str,
) -> list[dict[Any, Any]]:
    trends = await fetch_all(
        db,
        f"""
        WITH buckets AS (SELECT generate_series(
          date_trunc('{unit}', coalesce(CAST(:date_from AS timestamp), current_date::timestamp)),
          date_trunc('{unit}', coalesce(CAST(:date_to AS timestamp), current_date::timestamp))
            + CASE WHEN '{unit}' = 'hour' THEN interval '23 hours' ELSE interval '0' END,
          interval '{interval}') AS bucket_start),
        scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE})
        SELECT to_char(b.bucket_start,'{label_format}') period,
          (SELECT count(*) FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id
            WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND date_trunc('{unit}',e.start_at)=b.bucket_start) registrations,
          (SELECT count(DISTINCT er.volunteer_user_id) FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id
            WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) AND date_trunc('{unit}',e.start_at)=b.bucket_start) participation,
          (SELECT count(*) FROM scoped_events e WHERE date_trunc('{unit}',e.start_at)=b.bucket_start) events
        FROM buckets b ORDER BY b.bucket_start
        """,
        params,
    )
    return trends


async def load_categories(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    categories = await fetch_all(
        db,
        f"""SELECT et.name label,count(*) value FROM events e JOIN event_types et ON et.id=e.event_type_id WHERE {EVENT_SCOPE} GROUP BY et.id,et.name ORDER BY value DESC,et.name LIMIT 10""",
        params,
    )
    return categories


async def load_top_orgs(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    top_orgs = await fetch_all(
        db,
        f"""SELECT o.name label,count(DISTINCT er.volunteer_user_id) value FROM organizations o JOIN event_organizations eo ON eo.organization_id=o.id JOIN events e ON e.id=eo.event_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) WHERE {EVENT_SCOPE} GROUP BY o.id,o.name ORDER BY value DESC,o.name LIMIT 10""",
        params,
    )
    return top_orgs


async def load_school_attendance_rates(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    school_attendance_rates = await fetch_all(
        db,
        f"""SELECT o.name label,
          CASE WHEN count(DISTINCT er.id)=0 THEN 0 ELSE round(
            count(DISTINCT er.id) FILTER (
              WHERE er.attendance_status='PRESENT'
                AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
            ) * 100.0 / count(DISTINCT er.id), 1
          ) END value
          FROM organizations o
          JOIN event_organizations eo ON eo.organization_id=o.id
          JOIN events e ON e.id=eo.event_id
          LEFT JOIN event_registrations er
            ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status))
          WHERE {EVENT_SCOPE}
          GROUP BY o.id,o.name
          HAVING count(DISTINCT er.id)>0
          ORDER BY value DESC,o.name LIMIT 20""",
        params,
    )
    return school_attendance_rates


async def load_top_dz(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    top_dz = await fetch_all(
        db,
        f"""SELECT l.name label,count(DISTINCT er.volunteer_user_id) value FROM locations l JOIN event_reporting_dzongkhags ed ON ed.dzongkhag_id=l.id JOIN events e ON e.id=ed.event_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) WHERE {EVENT_SCOPE} GROUP BY l.id,l.name ORDER BY value DESC,l.name LIMIT 20""",
        params,
    )
    return top_dz


async def load_reports_by_org(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    reports_by_org = await fetch_all(
        db,
        f"""SELECT o.name label,count(DISTINCT rep.id) value FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN event_organizations eo ON eo.event_id=e.id JOIN organizations o ON o.id=eo.organization_id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:date_from IS NULL OR rep.submitted_at::date>=:date_from) AND (:date_to IS NULL OR rep.submitted_at::date<=:date_to) GROUP BY o.id,o.name ORDER BY value DESC,o.name LIMIT 12""",
        params,
    )
    return reports_by_org


async def load_reports_by_dz(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    reports_by_dz = await fetch_all(
        db,
        f"""SELECT l.name label,count(DISTINCT rep.id) value FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN event_reporting_dzongkhags ed ON ed.event_id=e.id JOIN locations l ON l.id=ed.dzongkhag_id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:date_from IS NULL OR rep.submitted_at::date>=:date_from) AND (:date_to IS NULL OR rep.submitted_at::date<=:date_to) GROUP BY l.id,l.name ORDER BY value DESC,l.name LIMIT 20""",
        params,
    )
    return reports_by_dz


async def load_submission_trends(
    db: AsyncSession,
    interval: str,
    label_format: str,
    params: dict[str, Any],
    unit: str,
) -> list[dict[Any, Any]]:
    submission_trends = await fetch_all(
        db,
        f"""WITH buckets AS (SELECT generate_series(date_trunc('{unit}',coalesce(CAST(:date_from AS timestamp),current_date::timestamp)),date_trunc('{unit}',coalesce(CAST(:date_to AS timestamp),current_date::timestamp)) + CASE WHEN '{unit}'='hour' THEN interval '23 hours' ELSE interval '0' END,interval '{interval}') bucket_start), scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}) SELECT to_char(b.bucket_start,'{label_format}') period,0 registrations,0 participation,(SELECT count(*) FROM event_reports rep JOIN scoped_events e ON e.id=rep.event_id WHERE rep.status<>'DRAFT' AND date_trunc('{unit}',rep.submitted_at)=b.bucket_start) events FROM buckets b ORDER BY b.bucket_start""",
        params,
    )
    return submission_trends


async def load_recent(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    recent = await fetch_all(
        db,
        f"""SELECT e.id,e.title,coalesce(e.completed_at,e.end_at) completed_at,count(DISTINCT er.id) registrations,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved)) attendance FROM events e LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) WHERE {EVENT_STATUS}='COMPLETED' AND {EVENT_SCOPE} GROUP BY e.id ORDER BY completed_at DESC NULLS LAST,e.id DESC LIMIT 8""",
        params,
    )
    return recent


async def load_verified_achievements(
    db: AsyncSession,
    filters: ReportFilters,
    scope: ReportScope,
) -> tuple[list[RowMapping], list[RowMapping]]:
    verified_achievements = []
    verified_achievement_trends = []
    if scope.actor is not None:
        from sqlalchemy import DateTime, cast, func, select

        from app.modules.portfolio_records.models import (
            AchievementCategory,
            PortfolioRecord,
        )
        from app.modules.portfolio_records.repositories.portfolio_records import visible
        from app.modules.skills.models.skill import Skill
        from app.modules.users.models import User, UserProfile

        achievement_owners = select(User.id).outerjoin(
            UserProfile, UserProfile.user_id == User.id
        )
        if filters.gender:
            achievement_owners = achievement_owners.where(
                UserProfile.gender == filters.gender
            )
        if filters.volunteer_status:
            achievement_owners = achievement_owners.where(
                User.status == filters.volunteer_status
            )

        verified_scope = visible(scope.actor, owner=False).where(
            PortfolioRecord.status == "APPROVED",
            PortfolioRecord.verification_required.is_(True),
            PortfolioRecord.achieved_on >= filters.date_from
            if filters.date_from
            else True,
            PortfolioRecord.achieved_on <= filters.date_to if filters.date_to else True,
            PortfolioRecord.user_id.in_(achievement_owners),
        )
        verified_achievements = list(
            (
                await db.execute(
                    select(
                        func.coalesce(Skill.name, AchievementCategory.name).label(
                            "label"
                        ),
                        func.count(PortfolioRecord.id).label("value"),
                    )
                    .select_from(PortfolioRecord)
                    .outerjoin(Skill, Skill.id == PortfolioRecord.skill_id)
                    .outerjoin(
                        AchievementCategory,
                        AchievementCategory.id == PortfolioRecord.category_id,
                    )
                    .where(
                        PortfolioRecord.id.in_(
                            verified_scope.with_only_columns(PortfolioRecord.id)
                        )
                    )
                    .group_by(Skill.name, AchievementCategory.name)
                    .order_by(func.count(PortfolioRecord.id).desc())
                    .limit(10)
                )
            ).mappings()
        )
        achievement_unit, achievement_label = {
            "daily": ("day", "DD Mon"),
            "weekly": ("week", "DD Mon"),
            "monthly": ("day", "DD Mon"),
            "yearly": ("month", "Mon"),
        }[filters.period]
        achievement_bucket = func.date_trunc(
            achievement_unit, cast(PortfolioRecord.achieved_on, DateTime)
        )
        verified_achievement_trends = list(
            (
                await db.execute(
                    select(
                        func.to_char(achievement_bucket, achievement_label).label(
                            "period"
                        ),
                        func.count(PortfolioRecord.id)
                        .filter(PortfolioRecord.kind == "SKILL")
                        .label("skills"),
                        func.count(PortfolioRecord.id)
                        .filter(PortfolioRecord.kind == "ACHIEVEMENT")
                        .label("achievements"),
                    )
                    .where(
                        PortfolioRecord.id.in_(
                            verified_scope.with_only_columns(PortfolioRecord.id)
                        ),
                        PortfolioRecord.achieved_on.is_not(None),
                    )
                    .group_by(achievement_bucket)
                    .order_by(achievement_bucket)
                )
            ).mappings()
        )
    return verified_achievements, verified_achievement_trends
