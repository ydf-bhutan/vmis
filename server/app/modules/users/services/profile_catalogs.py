"""Translate dashboard's name-based DTOs to canonical registration relationships."""

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import func, select, text

from app.modules.organizations.models import Organization, OrganizationMembership
from app.modules.qualifications.repositories import qualifications
from app.modules.users.repositories.profile_lookups import profile_location_statement
from app.modules.volunteer_terms.models.volunteer_term import VolunteerTerm
from app.modules.volunteers.models import VolunteerProfile


async def synchronize_profile(db, user, data, *, actor=None, role=None, target=None):
    location = await db.scalar(
        profile_location_statement(
            data.country, data.dzongkhag, data.gewog, data.chiwog
        )
    )
    if location is None:
        raise HTTPException(422, "Selected location hierarchy is unavailable")
    if actor is not None:
        from app.modules.users.services.management_scope import require_write

        await require_write(db, actor, role, location.id, target)
    user.profile.location_id = location.id
    user.profile.country_id = location.country_id
    if data.qualification:
        qualification = await qualifications.by_name(db, data.qualification)
        user.profile.qualification_record = qualification
        user.profile.qualification_id = qualification.id if qualification else None
    else:
        user.profile.qualification_record = None
        user.profile.qualification_id = None
    volunteer = await db.scalar(
        select(VolunteerProfile).where(VolunteerProfile.user_id == user.id)
    )
    if volunteer is None:
        volunteer = VolunteerProfile(user_id=user.id, skills=[], interests=[])
        db.add(volunteer)
    term = await db.scalar(
        select(VolunteerTerm).where(
            func.lower(VolunteerTerm.name) == data.volunteer_term.lower(),
            VolunteerTerm.is_active.is_(True),
        )
    )
    if term is None:
        raise HTTPException(422, "Volunteer term is unavailable")
    volunteer.term = term
    volunteer.volunteer_term_id = term.id
    volunteer.volunteer_term = (
        None  # Legacy free text is retained only for unresolved imports.
    )
    organization = None
    if data.organization:
        matches = (
            await db.scalars(
                select(Organization).where(
                    func.lower(Organization.name) == data.organization.lower(),
                    Organization.status == "ACTIVE",
                )
            )
        ).all()
        if len(matches) != 1:
            raise HTTPException(
                422,
                "Organization name is ambiguous; select a uniquely named organization",
            )
        organization = matches[0]
    current = (
        await db.scalars(
            select(OrganizationMembership)
            .where(
                OrganizationMembership.user_id == user.id,
                OrganizationMembership.status.in_(["ACTIVE", "PENDING"]),
            )
            .with_for_update()
        )
    ).all()
    selected = next(
        (
            row
            for row in current
            if organization and row.organization_id == organization.id
        ),
        None,
    )
    for row in current:
        if row.is_primary and row is not selected:
            row.status = "LEFT"
            row.is_primary = False
            row.left_at = datetime.now(UTC)
    await db.flush()
    if selected is not None:
        # Reuse an existing secondary affiliation without losing its review
        # history or violating the unique current user/organization relationship.
        selected.is_primary = True
    elif organization:
        # Declaring an affiliation does not bypass registration verification.
        db.add(
            OrganizationMembership(
                user_id=user.id,
                organization_id=organization.id,
                status="PENDING",
                is_primary=True,
            )
        )


async def project_profiles(db, users, serialize):
    if not users:
        return []
    # One recursive query per page; no per-user geography/membership queries.
    statement = text("""WITH RECURSIVE ancestry AS (
        SELECT p.user_id,l.id,l.parent_id,l.country_id,l.location_type_id,l.name,ARRAY[l.id] AS visited
        FROM user_profiles p JOIN locations l ON l.id=p.location_id WHERE p.user_id=ANY(:ids)
        UNION ALL SELECT a.user_id,l.id,l.parent_id,l.country_id,l.location_type_id,l.name,a.visited||l.id
        FROM ancestry a JOIN locations l ON l.id=a.parent_id WHERE NOT l.id=ANY(a.visited)
    ), labels AS (
        SELECT a.user_id,max(c.name) AS country,
        max(a.name) FILTER(WHERE t.code='DZONGKHAG') AS dzongkhag,
        max(a.name) FILTER(WHERE t.code='GEWOG') AS gewog,
        max(a.name) FILTER(WHERE t.code='CHIWOG') AS chiwog
        FROM ancestry a JOIN location_types t ON t.id=a.location_type_id JOIN countries c ON c.id=a.country_id GROUP BY a.user_id
    ) SELECT p.user_id,coalesce(l.country,c.name,p.country) AS country,
        CASE WHEN p.location_id IS NULL THEN p.dzongkhag ELSE l.dzongkhag END AS dzongkhag,
        CASE WHEN p.location_id IS NULL THEN p.gewog ELSE l.gewog END AS gewog,
        l.chiwog AS chiwog,
        coalesce(t.name,v.volunteer_term,p.volunteer_term) AS volunteer_term,
        CASE WHEN m.id IS NOT NULL THEN o.name WHEN EXISTS(SELECT 1 FROM organization_memberships h WHERE h.user_id=p.user_id) THEN NULL ELSE p.organization END AS organization
        FROM user_profiles p LEFT JOIN labels l ON l.user_id=p.user_id LEFT JOIN countries c ON c.id=p.country_id
        LEFT JOIN volunteer_profiles v ON v.user_id=p.user_id LEFT JOIN volunteer_terms t ON t.id=v.volunteer_term_id
        LEFT JOIN LATERAL (SELECT id,organization_id FROM organization_memberships WHERE user_id=p.user_id AND is_primary AND status IN ('ACTIVE','PENDING') ORDER BY CASE WHEN status='ACTIVE' THEN 0 ELSE 1 END,created_at DESC,id LIMIT 1) m ON true
        LEFT JOIN organizations o ON o.id=m.organization_id WHERE p.user_id=ANY(:ids)""")
    rows = {
        row["user_id"]: dict(row)
        for row in (
            await db.execute(statement, {"ids": [user.id for user in users]})
        ).mappings()
    }
    return [
        serialize(user).model_copy(
            update={
                key: value
                for key, value in rows.get(user.id, {}).items()
                if key != "user_id"
            }
        )
        for user in users
    ]
