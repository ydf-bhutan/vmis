"""Rows of each report table."""

from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories.consolidated_documents import (
    consolidated_document_rows,
)
from app.modules.reports.repositories.queries import (
    CERTIFICATE_ISSUED_DATE,
    EVENT_SCOPE,
    EVENT_START_DATE,
    EVENT_STATUS,
    ReportScope,
    _params,
    _statement,
    fetch_all,
    page_meta,
    page_rows,
    search_pattern,
)
from app.modules.reports.schemas.report import ReportFilters, ReportRow
from app.shared import PaginationMeta, PaginationParams


async def school_rows(
    db: AsyncSession,
    pagination: PaginationParams,
    filters: ReportFilters,
    scope: ReportScope,
    pattern: str | None,
    direction: str,
) -> tuple[list[ReportRow], PaginationMeta]:
    params = {
        **_params(filters, scope),
        "pattern": pattern,
        "limit": pagination.page_size,
        "offset": pagination.offset,
    }
    from_sql = f"""FROM organizations o JOIN event_organizations eo ON eo.organization_id=o.id
          JOIN events e ON e.id=eo.event_id
          LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status))
          WHERE {EVENT_SCOPE} AND o.name ILIKE :pattern ESCAPE '\\'"""
    grouped = "o.id,o.name"
    total = int(
        await db.scalar(
            _statement(
                f"SELECT count(*) FROM (SELECT o.id {from_sql} GROUP BY {grouped}) q"
            ),
            params,
        )
        or 0
    )
    data = await fetch_all(
        db,
        f"""SELECT o.id,o.name AS primary, count(DISTINCT e.id)::float events,
          count(DISTINCT e.id) FILTER (WHERE {EVENT_STATUS}='COMPLETED')::float completed_events,
          count(DISTINCT er.id)::float registered_volunteers,
          count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float verified_attendance,
          CASE WHEN count(DISTINCT er.id)=0 THEN 0 ELSE round(count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))*100.0/count(DISTINCT er.id),1) END attendance_rate
          {from_sql} GROUP BY {grouped} ORDER BY events {direction},o.name LIMIT :limit OFFSET :offset""",
        params,
    )
    return page_rows(data, total, pagination), page_meta(total, pagination)


async def skill_rows(
    db: AsyncSession,
    pagination: PaginationParams,
    filters: ReportFilters,
    scope: ReportScope,
    pattern: str | None,
) -> tuple[list[ReportRow], PaginationMeta]:
    if scope.actor is None:
        raise ValueError("A reporting actor is required for verified achievements")
    from sqlalchemy import or_
    from sqlalchemy.orm import aliased

    from app.modules.portfolio_records.models import (
        AchievementCategory,
        PortfolioRecord,
    )
    from app.modules.portfolio_records.repositories.portfolio_records import visible
    from app.modules.skills.models.skill import Skill
    from app.modules.users.models.user import User

    RecordOwner = aliased(User)

    record_query = (
        visible(scope.actor, owner=False)
        .where(
            PortfolioRecord.status == "APPROVED",
            PortfolioRecord.verification_required.is_(True),
            PortfolioRecord.achieved_on >= filters.date_from
            if filters.date_from
            else True,
            PortfolioRecord.achieved_on <= filters.date_to if filters.date_to else True,
        )
        .outerjoin(Skill, Skill.id == PortfolioRecord.skill_id)
        .outerjoin(
            AchievementCategory,
            AchievementCategory.id == PortfolioRecord.category_id,
        )
        .join(RecordOwner, RecordOwner.id == PortfolioRecord.user_id)
        .where(
            or_(
                PortfolioRecord.title.ilike(pattern),
                Skill.name.ilike(pattern),
                AchievementCategory.name.ilike(pattern),
                RecordOwner.username.ilike(pattern),
            )
        )
    )
    records = list(
        (
            await db.execute(
                record_query.add_columns(RecordOwner.username.label("owner")).order_by(
                    PortfolioRecord.achieved_on.desc().nullslast(),
                    PortfolioRecord.id,
                )
            )
        ).all()
    )
    result_rows = [
        ReportRow(
            id=r.id,
            primary=r.title,
            secondary=f"{r.kind.title()} · {owner} · verified record",
            status="VERIFIED",
            values={
                "type": r.kind.title(),
                "achieved_on": r.achieved_on.isoformat() if r.achieved_on else None,
                "user_id": str(r.user_id),
            },
            actions=[],
        )
        for r, owner in records
    ]
    certs = await fetch_all(
        db,
        f"""SELECT c.id,e.id event_id,e.title primary,'Certificate · '||coalesce(up.full_name,u.username,'Volunteer') secondary,
          'ISSUED' status,to_char(c.issued_at AT TIME ZONE 'Asia/Thimphu','YYYY-MM-DD') issued_on
          FROM event_certificates c JOIN events e ON e.id=c.event_id
          JOIN users u ON u.id=c.volunteer_user_id LEFT JOIN user_profiles up ON up.user_id=u.id
          WHERE c.status='ISSUED' AND {EVENT_SCOPE.replace(EVENT_START_DATE, CERTIFICATE_ISSUED_DATE)} AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')
          ORDER BY c.issued_at DESC""",
        {**_params(filters, scope), "pattern": pattern},
    )
    result_rows.extend(
        ReportRow(
            id=c["id"],
            primary=c["primary"],
            secondary=c["secondary"],
            status=c["status"],
            values={
                "type": "Certificate",
                "achieved_on": c["issued_on"],
                "event_id": str(c["event_id"]),
            },
            actions=[],
        )
        for c in certs
    )
    result_rows.sort(key=lambda r: str(r.values.get("achieved_on") or ""), reverse=True)
    total = len(result_rows)
    start = pagination.offset
    return result_rows[start : start + pagination.page_size], page_meta(
        total, pagination
    )


async def rows(
    db: AsyncSession,
    kind: Literal[
        "volunteers",
        "events",
        "schools",
        "skills",
        "clusters",
        "dzongkhags",
        "submissions",
        "consolidated",
        "mine",
    ],
    pagination: PaginationParams,
    *,
    filters: ReportFilters,
    search: str | None,
    sort_order: Literal["asc", "desc"],
    scope: ReportScope,
) -> tuple[list[ReportRow], PaginationMeta]:
    pattern = search_pattern(search)
    direction = "ASC" if sort_order == "asc" else "DESC"
    if kind in {"dzongkhags", "consolidated"}:
        return await consolidated_document_rows(
            db,
            kind,
            pagination,
            filters=filters,
            search=search,
            scope=scope,
        )
    if kind == "schools":
        return await school_rows(db, pagination, filters, scope, pattern, direction)
    if kind == "skills":
        return await skill_rows(db, pagination, filters, scope, pattern)
    queries = {
        "volunteers": (
            f"""FROM users u LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.volunteer_user_id=u.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.event_id IN (SELECT e.id FROM events e WHERE {EVENT_SCOPE}) WHERE u.volunteer_enrolled_at IS NOT NULL AND u.deleted_at IS NULL AND (:gender IS NULL OR up.gender::text=:gender) AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status) AND (:scope_role='ADMIN' OR er.id IS NOT NULL) AND (coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\' OR u.email ILIKE :pattern ESCAPE '\\')""",
            "u.id,coalesce(up.full_name,u.username) AS \"primary\",u.email secondary,u.status::text status,count(DISTINCT er.event_id)::float events,count(DISTINCT er.event_id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float attendance,max(er.registered_at)::text last_participation",
            "u.id,up.full_name,u.username,u.email,u.status",
            '"primary"',
        ),
        "events": (
            f"""FROM events e JOIN event_types et ON et.id=e.event_type_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) LEFT JOIN user_profiles participant_profile ON participant_profile.user_id=er.volunteer_user_id LEFT JOIN event_reports rep ON rep.event_id=e.id LEFT JOIN event_report_files rf ON rf.report_id=rep.id LEFT JOIN event_organizations eo ON eo.event_id=e.id LEFT JOIN organizations o ON o.id=eo.organization_id LEFT JOIN event_reporting_dzongkhags ed ON ed.event_id=e.id LEFT JOIN locations l ON l.id=ed.dzongkhag_id WHERE {EVENT_SCOPE} AND (e.title ILIKE :pattern ESCAPE '\\' OR et.name ILIKE :pattern ESCAPE '\\' OR coalesce(o.name,'') ILIKE :pattern ESCAPE '\\')""",
            f"e.id,rep.id report_id,e.title AS \"primary\",coalesce(string_agg(DISTINCT o.name,', ' ORDER BY o.name),'') secondary,coalesce(rep.status,'NOT_STARTED') status,rep.workflow_stage,{EVENT_STATUS} event_status,to_char(e.start_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') event_date,coalesce(string_agg(DISTINCT l.name,', ' ORDER BY l.name),'') dzongkhag,count(DISTINCT er.id)::float registered_volunteers,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float verified_participants,count(DISTINCT er.volunteer_user_id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) AND participant_profile.gender='MALE')::float male_participants,count(DISTINCT er.volunteer_user_id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) AND participant_profile.gender='FEMALE')::float female_participants,left(regexp_replace(rep.event_summary,'<[^>]+>','','g'),160) activities,left(regexp_replace(coalesce(nullif(rep.activity_key_outcomes,''),rep.results_challenges),'<[^>]+>','','g'),160) outcomes,left(regexp_replace(coalesce(nullif(rep.challenges_risks,''),rep.results_challenges),'<[^>]+>','','g'),160) challenges,left(regexp_replace(coalesce(nullif(rep.upcoming_plans,''),rep.opportunities),'<[^>]+>','','g'),160) recommendations,count(DISTINCT rf.file_id)::float attachments,rep.review_comment,to_char(rep.submitted_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') submitted_at",
            "e.id,e.title,e.status,e.start_at,e.end_at,rep.id,rep.status,rep.workflow_stage,rep.event_summary,rep.activity_key_outcomes,rep.results_challenges,rep.challenges_risks,rep.upcoming_plans,rep.opportunities,rep.review_comment,rep.submitted_at",
            "e.start_at",
        ),
        "clusters": (
            f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id JOIN event_organizations eo ON eo.event_id=e.id JOIN organizations o ON o.id=eo.organization_id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) LEFT JOIN event_report_files rf ON rf.report_id=rep.id WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:report_status IS NULL OR rep.status=:report_status) AND (e.title ILIKE :pattern ESCAPE '\\' OR o.name ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
            "e.id,rep.id report_id,string_agg(DISTINCT o.name,', ' ORDER BY o.name) AS \"primary\",e.title secondary,rep.status,rep.workflow_stage,to_char(e.start_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') event_date,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float verified_participants,left(regexp_replace(rep.event_summary,'<[^>]+>','','g'),160) activities,left(regexp_replace(coalesce(nullif(rep.activity_key_outcomes,''),rep.results_challenges),'<[^>]+>','','g'),160) outcomes,left(regexp_replace(coalesce(nullif(rep.challenges_risks,''),rep.results_challenges),'<[^>]+>','','g'),160) challenges,left(regexp_replace(coalesce(nullif(rep.upcoming_plans,''),rep.opportunities),'<[^>]+>','','g'),160) recommendations,count(DISTINCT rf.file_id)::float attachments,to_char(rep.submitted_at AT TIME ZONE 'Asia/Thimphu','FMDD Mon YYYY, HH12:MI AM') submitted_at,rep.review_comment",
            "e.id,rep.id,e.title,e.start_at,rep.status,rep.workflow_stage,rep.event_summary,rep.activity_key_outcomes,rep.results_challenges,rep.challenges_risks,rep.upcoming_plans,rep.opportunities,rep.submitted_at,rep.review_comment",
            "rep.submitted_at",
        ),
        "submissions": (
            f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) WHERE {EVENT_SCOPE} AND rep.status<>'DRAFT' AND (:report_status IS NULL OR rep.status=:report_status) AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
            "e.id,rep.id report_id,e.title AS \"primary\",coalesce(up.full_name,u.username) secondary,rep.status,rep.workflow_stage,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float participation,rep.submitted_at::text submitted_at",
            "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.submitted_at",
            "rep.submitted_at",
        ),
    }
    queries["mine"] = (
        f"""FROM event_reports rep JOIN events e ON e.id=rep.event_id JOIN users u ON u.id=rep.submitted_by_user_id LEFT JOIN user_profiles up ON up.user_id=u.id LEFT JOIN event_registrations er ON er.event_id=e.id AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) WHERE {EVENT_SCOPE} AND rep.submitted_by_user_id=:scope_user_id AND (:report_status IS NULL OR rep.status=:report_status) AND (e.title ILIKE :pattern ESCAPE '\\' OR coalesce(up.full_name,u.username) ILIKE :pattern ESCAPE '\\')""",
        "e.id,rep.id report_id,e.title AS \"primary\",coalesce(up.full_name,u.username) secondary,rep.status,rep.workflow_stage,count(DISTINCT er.id) FILTER (WHERE er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved))::float participation,rep.submitted_at::text submitted_at",
        "e.id,rep.id,e.title,up.full_name,u.username,rep.status,rep.workflow_stage,rep.submitted_at",
        "rep.submitted_at",
    )
    from_sql, select_sql, group_sql, order_sql = queries[kind]
    params = {
        **_params(filters, scope),
        "pattern": pattern,
        "limit": pagination.page_size,
        "offset": pagination.offset,
    }
    total = int(
        (
            await db.scalar(
                _statement(
                    f"SELECT count(*) FROM (SELECT 1 {from_sql} GROUP BY {group_sql}) q"
                ),
                params,
            )
        )
        or 0
    )
    data = await fetch_all(
        db,
        f"SELECT {select_sql} {from_sql} GROUP BY {group_sql} ORDER BY {order_sql} {direction},id DESC LIMIT :limit OFFSET :offset",
        params,
    )
    fixed = {"id", "report_id", "primary", "secondary", "status", "workflow_stage"}

    def available_actions(row: dict) -> list[str]:
        if row.get("report_id") is None:
            return []
        if (
            scope.role == "ADMIN"
            and row.get("status") == "SUBMITTED"
            and row.get("workflow_stage") == "ADMIN_REVIEW"
        ):
            return ["RETURN"]
        if (
            scope.role == "DZONGKHAG_COORDINATOR"
            and row.get("status") == "SUBMITTED"
            and row.get("workflow_stage") == "DZONGKHAG_REVIEW"
        ):
            return ["RETURN"]
        if scope.role == "CLUSTER_COORDINATOR" and row.get("status") == "RETURNED":
            return ["RESUBMIT"]
        return []

    result = [
        ReportRow(
            id=r["id"],
            report_id=r.get("report_id"),
            primary=r["primary"],
            secondary=r.get("secondary"),
            status=r.get("status"),
            values={k: v for k, v in r.items() if k not in fixed},
            actions=available_actions(r),
        )
        for r in data
    ]
    import math

    pages = math.ceil(total / pagination.page_size)
    return result, PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )
