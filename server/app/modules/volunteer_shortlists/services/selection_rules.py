"""What a shortlist selection may use."""

from fastapi import HTTPException
from sqlalchemy import select

from app.modules.coordinators.services.scope import managed_organization_scope
from app.modules.locations.models import Country, Location
from app.modules.organizations.models import Organization
from app.modules.qualifications.models import Qualification
from app.modules.skills.models import Skill
from app.modules.volunteer_shortlists.schemas.shortlist import SelectionCriteria
from app.modules.volunteer_shortlists.services import shortlists as services
from app.modules.volunteers.repositories.person_filters import validate_person_filters

CATALOGS = {
    "country_id": (Country.id, Country.name),
    "location_id": (Location.id, Location.name),
    "organization_id": (Organization.id, Organization.name),
    "qualification_id": (Qualification.id, Qualification.name),
    "skill_id": (Skill.id, Skill.name),
}


def validate_permissions(actor, criteria: SelectionCriteria):
    validate_person_filters(
        actor,
        min_hours=criteria.min_hours,
        max_hours=criteria.max_hours,
        min_age=criteria.min_age,
        max_age=criteria.max_age,
    )
    validate_ranking_permissions(actor, criteria.min_events is not None)


def validate_ranking_permissions(actor, evidence_required):
    if evidence_required and "hours.read_others" not in actor.permissions:
        raise HTTPException(
            403, "You do not have access to volunteer participation evidence."
        )


def needs_participation_evidence(ranking):
    return bool(set(ranking) & {"verified_hours", "attended_events", "event_threshold"})


async def ranking_labels(db, actor, preferences):
    labels = {}
    if preferences.preferred_location_id is not None:
        label = await criteria_labels(
            db, actor, SelectionCriteria(location_id=preferences.preferred_location_id)
        )
        labels["preferred_location"] = label["location_id"]
    if preferences.preferred_min_events is not None:
        labels["event_threshold"] = str(preferences.preferred_min_events)
    return labels


async def criteria_labels(db, actor, criteria: SelectionCriteria) -> dict[str, str]:
    validate_permissions(actor, criteria)
    labels = {}
    for key, value in criteria.model_dump(exclude_none=True).items():
        catalog = CATALOGS.get(key)
        if catalog is None:
            labels[key] = (
                value.value.replace("_", " ").capitalize()
                if key == "gender"
                else str(value)
            )
            continue
        identifier, name_column = catalog
        stmt = select(name_column).where(identifier == value)
        if key == "organization_id" and "volunteers.read_all" not in actor.permissions:
            stmt = stmt.where(managed_organization_scope(actor.user_id))
        name = await db.scalar(stmt)
        if name is None:
            raise HTTPException(422, "One or more criteria are unavailable")
        labels[key] = name
    return labels


def require_selection_base(row, data, current):
    services.check_version(row, data.version)
    if row.status != "ACTIVE" or data.previous_run_id != (
        current.id if current else None
    ):
        raise HTTPException(
            409, "The saved shortlist changed. Reload before revising the selection."
        )
    if data.method == "draw":
        raise HTTPException(
            422, "Use ranked selection or include everyone who qualifies."
        )
