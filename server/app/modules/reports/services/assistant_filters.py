from sqlalchemy import func, select

from app.modules.coordinators.services.scope import area_scope
from app.modules.organizations.models import Organization
from app.modules.reports.schemas.assistant import ReportContext, ReportQuestion, Window
from app.modules.reports.schemas.report import ReportFilters
from app.modules.reports.services.annual_work_plan import business_today
from app.modules.reports.services.yvia_evidence import (
    _organizations,
    programme_organizations,
)


class CatalogMatchError(ValueError):
    pass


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
