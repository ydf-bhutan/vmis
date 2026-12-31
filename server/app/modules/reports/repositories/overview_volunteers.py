"""Volunteer figures in the reports overview."""

from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.repositories.queries import EVENT_SCOPE, fetch_all, fetch_one


async def load_volunteer_population(
    db: AsyncSession,
    params: dict[str, Any],
) -> dict[Any, Any]:
    # Volunteer population is scoped independently from event participation so
    # the overview distinguishes enrolled volunteers from event attendees.
    volunteer_population = await fetch_one(
        db,
        """WITH scoped_volunteers AS (
          SELECT DISTINCT u.id,
            u.volunteer_enrolled_at,
            CASE WHEN p.gender='MALE' THEN 'Male'
              WHEN p.gender='FEMALE' THEN 'Female'
              WHEN p.gender='OTHER' THEN 'Other'
              WHEN p.gender='PREFER_NOT_TO_SAY' THEN 'Prefer not to say'
              ELSE 'Not reported' END gender
          FROM users u LEFT JOIN user_profiles p ON p.user_id=u.id
          WHERE u.deleted_at IS NULL AND u.volunteer_enrolled_at IS NOT NULL
            AND (:gender IS NULL OR p.gender::text=:gender)
            AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
            AND (:organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organization_memberships m JOIN organizations o
                ON o.id=m.organization_id
              WHERE m.user_id=u.id AND m.status='ACTIVE'
                AND o.organization_type_id=:organization_type_id
            ))
            AND (:organization_id IS NULL OR :organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organizations selected_org
              WHERE selected_org.id=:organization_id
                AND selected_org.organization_type_id=:organization_type_id
            ))
            AND (:organization_id IS NULL OR EXISTS (
              SELECT 1 FROM organization_memberships m
              WHERE m.user_id=u.id AND m.organization_id=:organization_id
                AND m.status='ACTIVE'
            ))
            AND (:dzongkhag_id IS NULL OR EXISTS (
              WITH RECURSIVE descendants AS (
                SELECT id FROM locations WHERE id=:dzongkhag_id
                UNION ALL SELECT child.id FROM locations child
                  JOIN descendants parent ON child.parent_id=parent.id
              )
              SELECT 1 FROM organization_memberships m JOIN organizations o
                ON o.id=m.organization_id
              WHERE m.user_id=u.id AND m.status='ACTIVE' AND o.status='ACTIVE'
                AND o.address_location_id IN (SELECT id FROM descendants)
            ))
            AND (:scope_role='ADMIN' OR EXISTS (
              SELECT 1 FROM organization_memberships m
              JOIN organizations o ON o.id=m.organization_id
              WHERE m.user_id=u.id AND m.status='ACTIVE' AND o.status='ACTIVE'
                AND (
                  (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (
                    SELECT 1 FROM organization_coordinator_assignments a
                    WHERE a.organization_id=o.id AND a.user_id=:scope_user_id
                      AND a.is_active AND a.started_at<=now()
                      AND (a.ended_at IS NULL OR a.ended_at>now())
                  )) OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (
                    WITH RECURSIVE assigned_areas AS (
                      SELECT administrative_area_id id
                      FROM administrative_area_coordinator_assignments
                      WHERE user_id=:scope_user_id AND is_active
                        AND started_at<=now()
                        AND (ended_at IS NULL OR ended_at>now())
                      UNION ALL SELECT child.id FROM locations child
                        JOIN assigned_areas parent ON child.parent_id=parent.id
                    )
                    SELECT 1 FROM locations area
                    WHERE area.id=o.address_location_id
                      AND area.id IN (SELECT id FROM assigned_areas)
                  ))
                )
            ))
        ) SELECT count(*) total_volunteers FROM scoped_volunteers""",
        params,
    )
    return volunteer_population


async def load_volunteer_growth(
    db: AsyncSession,
    interval: str,
    label_format: str,
    params: dict[str, Any],
    unit: str,
) -> list[dict[Any, Any]]:
    volunteer_growth = await fetch_all(
        db,
        f"""WITH buckets AS (SELECT generate_series(
          date_trunc('{unit}', coalesce(CAST(:date_from AS timestamp), current_date::timestamp)),
          date_trunc('{unit}', coalesce(CAST(:date_to AS timestamp), current_date::timestamp)),
          interval '{interval}') bucket_start),
        scoped AS (
          SELECT DISTINCT u.id,u.volunteer_enrolled_at FROM users u
          JOIN organization_memberships m ON m.user_id=u.id AND m.status='ACTIVE'
          JOIN organizations o ON o.id=m.organization_id AND o.status='ACTIVE'
          WHERE u.deleted_at IS NULL AND u.volunteer_enrolled_at IS NOT NULL
            AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles p WHERE p.user_id=u.id AND p.gender::text=:gender))
            AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
            AND (:organization_type_id IS NULL OR o.organization_type_id=:organization_type_id)
            AND (:organization_id IS NULL OR o.id=:organization_id)
            AND (:dzongkhag_id IS NULL OR EXISTS (WITH RECURSIVE areas AS (
              SELECT id FROM locations WHERE id=:dzongkhag_id UNION ALL
              SELECT child.id FROM locations child JOIN areas parent ON child.parent_id=parent.id
            ) SELECT 1 FROM areas WHERE id=o.address_location_id))
            AND (:scope_role='ADMIN' OR (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (
              SELECT 1 FROM organization_coordinator_assignments a WHERE a.organization_id=o.id
                AND a.user_id=:scope_user_id AND a.is_active AND a.started_at<=now()
                AND (a.ended_at IS NULL OR a.ended_at>now())
            )) OR (:scope_role='DZONGKHAG_COORDINATOR' AND EXISTS (
              WITH RECURSIVE areas AS (
                SELECT administrative_area_id id FROM administrative_area_coordinator_assignments
                WHERE user_id=:scope_user_id AND is_active AND started_at<=now()
                  AND (ended_at IS NULL OR ended_at>now())
                UNION ALL SELECT child.id FROM locations child JOIN areas parent ON child.parent_id=parent.id
              ) SELECT 1 FROM areas WHERE id=o.address_location_id
            )))
        ) SELECT to_char(b.bucket_start,'{label_format}') period,
          (SELECT count(*) FROM scoped v
            WHERE date_trunc('{unit}', v.volunteer_enrolled_at AT TIME ZONE 'Asia/Thimphu') = b.bucket_start) volunteers
        FROM buckets b ORDER BY b.bucket_start""",
        params,
    )
    return volunteer_growth


async def load_top_volunteers(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    top_volunteers = await fetch_all(
        db,
        f"""SELECT coalesce(nullif(trim(concat_ws(' ',p.first_name,p.last_name)),''),u.email) name,
          count(DISTINCT e.id) events
        FROM event_registrations er JOIN events e ON e.id=er.event_id
        JOIN users u ON u.id=er.volunteer_user_id AND u.deleted_at IS NULL
        LEFT JOIN user_profiles p ON p.user_id=u.id
        WHERE er.status='REGISTERED' AND er.attendance_status='PRESENT'
          AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
          AND {EVENT_SCOPE}
          AND (:gender IS NULL OR p.gender::text=:gender)
          AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
          AND EXISTS (
            SELECT 1 FROM organization_memberships member
            JOIN organizations organization ON organization.id=member.organization_id
            WHERE member.user_id=u.id AND member.status='ACTIVE'
              AND organization.status='ACTIVE'
              AND (:organization_id IS NULL OR organization.id=:organization_id)
              AND (:organization_type_id IS NULL OR organization.organization_type_id=:organization_type_id)
              AND (:scope_role='ADMIN' OR
                (:scope_role='CLUSTER_COORDINATOR' AND EXISTS (
                  SELECT 1 FROM organization_coordinator_assignments assignment
                  WHERE assignment.organization_id=organization.id
                    AND assignment.user_id=:scope_user_id AND assignment.is_active
                    AND assignment.started_at<=now()
                    AND (assignment.ended_at IS NULL OR assignment.ended_at>now())
                )) OR (:scope_role='DZONGKHAG_COORDINATOR' AND organization.address_location_id IN (
                  WITH RECURSIVE assigned_areas AS (
                    SELECT administrative_area_id id
                    FROM administrative_area_coordinator_assignments
                    WHERE user_id=:scope_user_id AND is_active AND started_at<=now()
                      AND (ended_at IS NULL OR ended_at>now())
                    UNION ALL SELECT child.id FROM locations child
                      JOIN assigned_areas parent ON child.parent_id=parent.id
                  ) SELECT id FROM assigned_areas
                )))
          )
        GROUP BY u.id,p.first_name,p.last_name,u.email
        ORDER BY events DESC,name LIMIT 8""",
        params,
    )
    return top_volunteers


async def load_participation_frequency(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    participation_frequency = await fetch_all(
        db,
        f"""WITH scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}), frequencies AS (SELECT er.volunteer_user_id,count(DISTINCT er.event_id) total FROM event_registrations er JOIN scoped_events e ON e.id=er.event_id WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT' AND (NOT attendance_review_required OR attendance_review_resolved) GROUP BY er.volunteer_user_id) SELECT CASE WHEN total=1 THEN '1 event' WHEN total=2 THEN '2 events' WHEN total=3 THEN '3 events' ELSE '4+ events' END label,count(*) value FROM frequencies GROUP BY CASE WHEN total=1 THEN '1 event' WHEN total=2 THEN '2 events' WHEN total=3 THEN '3 events' ELSE '4+ events' END ORDER BY min(total)""",
        params,
    )
    return participation_frequency


async def load_participation_by_gender(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    participation_by_gender = await fetch_all(
        db,
        f"""WITH scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE}),
        participants AS (
          SELECT DISTINCT er.volunteer_user_id,
            CASE
              WHEN p.gender='MALE' THEN 'Male'
              WHEN p.gender='FEMALE' THEN 'Female'
              WHEN p.gender='OTHER' THEN 'Other'
              WHEN p.gender='PREFER_NOT_TO_SAY' THEN 'Prefer not to say'
              ELSE 'Not reported'
            END label
          FROM event_registrations er
          JOIN scoped_events e ON e.id=er.event_id
          JOIN users u ON u.id=er.volunteer_user_id AND u.deleted_at IS NULL
          LEFT JOIN user_profiles p ON p.user_id=u.id
          WHERE er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT'
            AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
        )
        SELECT label,count(*) value FROM participants
        GROUP BY label
        ORDER BY CASE label WHEN 'Female' THEN 1 WHEN 'Male' THEN 2
          WHEN 'Other' THEN 3 WHEN 'Prefer not to say' THEN 4 ELSE 5 END""",
        params,
    )
    return participation_by_gender


async def load_gender_participation_trends(
    db: AsyncSession,
    interval: str,
    label_format: str,
    params: dict[str, Any],
    unit: str,
) -> list[dict[Any, Any]]:
    gender_participation_trends = await fetch_all(
        db,
        f"""WITH buckets AS (SELECT generate_series(
          date_trunc('{unit}', coalesce(CAST(:date_from AS timestamp), current_date::timestamp)),
          date_trunc('{unit}', coalesce(CAST(:date_to AS timestamp), current_date::timestamp))
            + CASE WHEN '{unit}'='hour' THEN interval '23 hours' ELSE interval '0' END,
          interval '{interval}') bucket_start),
        scoped_events AS (SELECT e.* FROM events e WHERE {EVENT_SCOPE})
        SELECT to_char(b.bucket_start,'{label_format}') period,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE profile.gender='MALE') male,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE profile.gender='FEMALE') female
        FROM buckets b
        LEFT JOIN scoped_events e ON date_trunc('{unit}',e.start_at)=b.bucket_start
        LEFT JOIN event_registrations er ON er.event_id=e.id
          AND er.status='REGISTERED' AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles report_filter_profile WHERE report_filter_profile.user_id=er.volunteer_user_id AND report_filter_profile.gender::text=:gender)) AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users report_filter_user WHERE report_filter_user.id=er.volunteer_user_id AND report_filter_user.status::text=:volunteer_status)) AND er.attendance_status='PRESENT'
          AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
        LEFT JOIN users participant ON participant.id=er.volunteer_user_id
          AND participant.deleted_at IS NULL
        LEFT JOIN user_profiles profile ON profile.user_id=participant.id
        GROUP BY b.bucket_start ORDER BY b.bucket_start""",
        params,
    )
    return gender_participation_trends


async def load_event_participation_by_gender(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    event_participation_by_gender = await fetch_all(
        db,
        f"""SELECT e.title label,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE p.gender='MALE') male,
          count(DISTINCT er.volunteer_user_id) FILTER (WHERE p.gender='FEMALE') female
          FROM events e
          LEFT JOIN event_registrations er ON er.event_id=e.id
            AND er.status='REGISTERED' AND er.attendance_status='PRESENT'
            AND (NOT er.attendance_review_required OR er.attendance_review_resolved)
            AND (:gender IS NULL OR EXISTS (SELECT 1 FROM user_profiles gp WHERE gp.user_id=er.volunteer_user_id AND gp.gender::text=:gender))
            AND (:volunteer_status IS NULL OR EXISTS (SELECT 1 FROM users gu WHERE gu.id=er.volunteer_user_id AND gu.status::text=:volunteer_status))
          LEFT JOIN user_profiles p ON p.user_id=er.volunteer_user_id
          WHERE {EVENT_SCOPE}
          GROUP BY e.id,e.title,e.start_at
          ORDER BY e.start_at DESC,e.id DESC LIMIT 12""",
        params,
    )
    return event_participation_by_gender


async def load_volunteers_by_gender(
    db: AsyncSession,
    params: dict[str, Any],
) -> list[dict[Any, Any]]:
    volunteers_by_gender = await fetch_all(
        db,
        """WITH volunteer_population AS (
          SELECT DISTINCT u.id,
            CASE
              WHEN p.gender='MALE' THEN 'Male'
              WHEN p.gender='FEMALE' THEN 'Female'
              WHEN p.gender='OTHER' THEN 'Other'
              WHEN p.gender='PREFER_NOT_TO_SAY' THEN 'Prefer not to say'
              ELSE 'Not reported'
            END label
          FROM users u
          LEFT JOIN user_profiles p ON p.user_id=u.id
          WHERE u.deleted_at IS NULL
            AND u.volunteer_enrolled_at IS NOT NULL
            AND (:gender IS NULL OR p.gender::text=:gender)
            AND (:volunteer_status IS NULL OR u.status::text=:volunteer_status)
            AND (:organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organization_memberships type_membership
              JOIN organizations type_org ON type_org.id=type_membership.organization_id
              WHERE type_membership.user_id=u.id AND type_membership.status='ACTIVE'
                AND type_org.organization_type_id=:organization_type_id
            ))
            AND (:organization_id IS NULL OR :organization_type_id IS NULL OR EXISTS (
              SELECT 1 FROM organizations selected_org
              WHERE selected_org.id=:organization_id
                AND selected_org.organization_type_id=:organization_type_id
            ))
            AND (
              :organization_id IS NULL OR EXISTS (
                SELECT 1 FROM organization_memberships m
                WHERE m.user_id=u.id AND m.organization_id=:organization_id
                  AND m.status='ACTIVE'
              )
            )
            AND (
              :dzongkhag_id IS NULL OR EXISTS (
                WITH RECURSIVE descendants AS (
                  SELECT id FROM locations WHERE id=:dzongkhag_id
                  UNION ALL
                  SELECT child.id FROM locations child
                  JOIN descendants parent ON child.parent_id=parent.id
                )
                SELECT 1 FROM organization_memberships m
                JOIN organizations o ON o.id=m.organization_id
                WHERE m.user_id=u.id AND m.status='ACTIVE'
                  AND o.status='ACTIVE'
                  AND o.address_location_id IN (SELECT id FROM descendants)
              )
            )
            AND (
              :scope_role = 'ADMIN'
              OR (
                :scope_role = 'CLUSTER_COORDINATOR'
                AND EXISTS (
                  SELECT 1 FROM organization_coordinator_assignments assignment
                  JOIN organization_memberships membership
                    ON membership.organization_id=assignment.organization_id
                   AND membership.user_id=u.id AND membership.status='ACTIVE'
                  WHERE assignment.user_id=:scope_user_id
                    AND assignment.is_active
                    AND assignment.started_at <= now()
                    AND (assignment.ended_at IS NULL OR assignment.ended_at > now())
                )
              )
              OR (
                :scope_role = 'DZONGKHAG_COORDINATOR'
                AND EXISTS (
                  WITH RECURSIVE assigned_areas AS (
                    SELECT administrative_area_id id
                    FROM administrative_area_coordinator_assignments
                    WHERE user_id=:scope_user_id AND is_active
                      AND started_at <= now()
                      AND (ended_at IS NULL OR ended_at > now())
                    UNION ALL
                    SELECT child.id FROM locations child
                    JOIN assigned_areas parent ON child.parent_id=parent.id
                  ), volunteer_organizations AS (
                    SELECT organization_id
                    FROM organization_memberships
                    WHERE user_id=u.id AND status='ACTIVE'
                  )
                  SELECT 1 FROM organization_memberships membership
                  JOIN organizations o ON o.id=membership.organization_id
                  WHERE membership.user_id=u.id AND membership.status='ACTIVE'
                    AND o.status='ACTIVE'
                    AND o.address_location_id IN (SELECT id FROM assigned_areas)
                    AND o.id IN (SELECT organization_id FROM volunteer_organizations)
                )
              )
            )
        )
        SELECT label,count(*) value FROM volunteer_population
        GROUP BY label
        ORDER BY CASE label WHEN 'Female' THEN 1 WHEN 'Male' THEN 2
          WHEN 'Other' THEN 3 WHEN 'Prefer not to say' THEN 4 ELSE 5 END""",
        params,
    )
    return volunteers_by_gender
