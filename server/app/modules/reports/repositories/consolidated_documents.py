"""Consolidated report documents."""

from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories.queries import (
    ReportScope,
    _params,
    _statement,
    fetch_all,
    search_pattern,
)
from app.modules.reports.schemas.report import ReportFilters, ReportRow
from app.shared import PaginationMeta, PaginationParams


async def consolidated_document_rows(
    db: AsyncSession,
    kind: Literal["dzongkhags", "consolidated"],
    pagination: PaginationParams,
    *,
    filters: ReportFilters,
    search: str | None,
    scope: ReportScope,
) -> tuple[list[ReportRow], PaginationMeta]:
    del kind
    params = {
        **_params(filters, scope),
        "pattern": search_pattern(search),
        "limit": pagination.page_size,
        "offset": pagination.offset,
    }
    where = """
      (:date_from IS NULL OR cr.date_to >= :date_from)
      AND (:date_to IS NULL OR cr.date_from <= :date_to)
      AND (:dzongkhag_id IS NULL OR cr.dzongkhag_id=:dzongkhag_id)
      AND (:organization_id IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_organizations filter_eo
          ON filter_eo.event_id=filter_rep.event_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_eo.organization_id=:organization_id
      ))
      AND (:organization_type_id IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_organizations filter_eo
          ON filter_eo.event_id=filter_rep.event_id
        JOIN organizations filter_org ON filter_org.id=filter_eo.organization_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_org.organization_type_id=:organization_type_id
      ))
      AND (:report_status IS NULL OR cr.status=:report_status)
      AND (:gender IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_registrations filter_er
          ON filter_er.event_id=filter_rep.event_id
        JOIN user_profiles filter_profile
          ON filter_profile.user_id=filter_er.volunteer_user_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_er.status='REGISTERED'
          AND filter_profile.gender::text=:gender
      ))
      AND (:volunteer_status IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN event_registrations filter_er
          ON filter_er.event_id=filter_rep.event_id
        JOIN users filter_user
          ON filter_user.id=filter_er.volunteer_user_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_er.status='REGISTERED'
          AND filter_user.status::text=:volunteer_status
      ))
      AND (:event_type_id IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN events filter_event ON filter_event.id=filter_rep.event_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_event.event_type_id=:event_type_id
      ))
      AND (:event_status IS NULL OR EXISTS (
        SELECT 1 FROM consolidated_report_sources filter_src
        JOIN event_reports filter_rep
          ON filter_rep.id=filter_src.event_report_id
        JOIN events filter_event ON filter_event.id=filter_rep.event_id
        WHERE filter_src.consolidated_report_id=cr.id
          AND filter_event.status=:event_status
      ))
      AND (cr.title ILIKE :pattern ESCAPE '\\' OR l.name ILIKE :pattern ESCAPE '\\')
      AND (
        (:scope_role='ADMIN' AND cr.status<>'DRAFT')
        OR (
          :scope_role='DZONGKHAG_COORDINATOR'
          AND EXISTS (
            SELECT 1 FROM administrative_area_coordinator_assignments a
            WHERE a.user_id=:scope_user_id
              AND a.administrative_area_id=cr.dzongkhag_id
              AND a.is_active
          )
        )
      )
    """
    total = int(
        (
            await db.scalar(
                _statement(
                    f"SELECT count(*) FROM consolidated_reports cr "
                    f"JOIN locations l ON l.id=cr.dzongkhag_id WHERE {where}"
                ),
                params,
            )
        )
        or 0
    )
    data = await fetch_all(
        db,
        f"""
        SELECT cr.id,cr.id report_id,cr.title AS "primary",l.name secondary,
          cr.status,to_char(cr.date_from,'FMDD Mon YYYY') || ' – ' ||
            to_char(cr.date_to,'FMDD Mon YYYY') period,
          count(DISTINCT src.event_report_id)::float source_reports,
          left(cr.activities,160) activities,left(cr.achievements,160) achievements,
          left(cr.challenges,160) challenges,left(cr.recommendations,160) recommendations,
          to_char(cr.submitted_at AT TIME ZONE 'Asia/Thimphu',
            'FMDD Mon YYYY, HH12:MI AM') submitted_at,
          cr.review_comment
        FROM consolidated_reports cr
        JOIN locations l ON l.id=cr.dzongkhag_id
        LEFT JOIN consolidated_report_sources src
          ON src.consolidated_report_id=cr.id
        WHERE {where}
        GROUP BY cr.id,l.name
        ORDER BY cr.updated_at DESC,cr.id DESC
        LIMIT :limit OFFSET :offset
        """,
        params,
    )
    rows = [
        ReportRow(
            id=row["id"],
            report_id=row["report_id"],
            primary=row["primary"],
            secondary=row["secondary"],
            status=row["status"],
            values={
                key: value
                for key, value in row.items()
                if key not in {"id", "report_id", "primary", "secondary", "status"}
            },
            actions=(
                ["APPROVE", "RETURN"]
                if scope.role == "ADMIN" and row["status"] == "SUBMITTED"
                else []
            ),
        )
        for row in data
    ]
    import math

    pages = math.ceil(total / pagination.page_size)
    return rows, PaginationMeta(
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
        total_pages=pages,
        has_next=pagination.page < pages,
        has_previous=pagination.page > 1,
    )
