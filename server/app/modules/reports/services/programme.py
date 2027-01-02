from collections.abc import Sequence
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import RowMapping, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.services.capture import capture
from app.modules.coordinators.services.scope import area_scope, organization_scope
from app.modules.files.services import FileService
from app.modules.locations.models import Location, LocationType
from app.modules.locations.repositories.location_repository import ancestors
from app.modules.notifications.schemas.notification import NotificationSend
from app.modules.notifications.services.notifications import NotificationService
from app.modules.notifications.services.reviews import mark_review_handled
from app.modules.onboarding.models import WorkflowEvent
from app.modules.onboarding.services.common import WorkflowActor, found, mutation, now
from app.modules.organizations.models import Organization
from app.modules.reports.models import ProgrammeReport, ProgrammeReportRouting
from app.modules.reports.repositories.queries import search_pattern
from app.modules.reports.schemas.programme import (
    CLUSTER_KINDS,
    ProgrammeReportCreate,
    ProgrammeReportRead,
    RoutingUpdate,
)
from app.modules.reports.services.programme_recipients import administrators, forwarders
from app.shared import PaginationParams, paginate_statement

PURPOSE = "PROGRAMME_REPORT_PDF"


def visibility(actor: WorkflowActor, view: str):
    if view == "admin":
        actor.require_role("ADMIN")
        actor.require("reports.receive_all")
        return ProgrammeReport.status == "WITH_ADMIN"
    if view == "district":
        actor.require_role("DZONGKHAG_COORDINATOR")
        actor.require("reports.receive_district")
        return (
            ProgrammeReport.organization_id.is_not(None)
            & ProgrammeReport.dzongkhag_id.in_(
                area_scope(actor.user_id, read_only=True)
            )
            & or_(
                ProgrammeReport.status == "WITH_DZONGKHAG",
                ProgrammeReport.forwarded_at.is_not(None),
            )
        )
    if not (
        (
            "CLUSTER_COORDINATOR" in actor.roles
            and "reports.submit_cluster" in actor.permissions
        )
        or (
            "DZONGKHAG_COORDINATOR" in actor.roles
            and "reports.submit_district" in actor.permissions
        )
    ):
        raise HTTPException(403, "A coordinator reporting grant is required")
    return ProgrammeReport.submitted_by_user_id == actor.user_id


async def serialize(db: AsyncSession, rows: Sequence[ProgrammeReport]):
    if not rows:
        return []
    organizations = {
        identifier: name
        for identifier, name in await db.execute(
            select(Organization.id, Organization.name).where(
                Organization.id.in_(
                    {r.organization_id for r in rows if r.organization_id}
                )
            )
        )
    }
    districts = {
        identifier: name
        for identifier, name in await db.execute(
            select(Location.id, Location.name).where(
                Location.id.in_({r.dzongkhag_id for r in rows if r.dzongkhag_id})
            )
        )
    }
    return [
        ProgrammeReportRead.model_validate(
            {
                **{
                    key: getattr(row, key)
                    for key in ProgrammeReportRead.model_fields
                    if key != "scope_name"
                },
                "scope_name": organizations.get(row.organization_id)
                or districts.get(row.dzongkhag_id)
                or "Unassigned",
            }
        )
        for row in rows
    ]


async def list_reports(
    db: AsyncSession,
    actor: WorkflowActor,
    view: str,
    pagination: PaginationParams,
    *,
    search: str | None = None,
    kind: str | None = None,
):
    statement = select(ProgrammeReport).where(visibility(actor, view))
    if search and search.strip():
        statement = statement.where(
            ProgrammeReport.title.ilike(search_pattern(search.strip()), escape="\\")
        )
    if kind:
        statement = statement.where(ProgrammeReport.kind == kind)
    rows, meta = await paginate_statement(
        db,
        statement.order_by(
            ProgrammeReport.created_at.desc(), ProgrammeReport.id.desc()
        ),
        pagination,
    )
    return {"data": await serialize(db, rows), "meta": meta}


async def routing(db: AsyncSession, *, lock: bool = False) -> ProgrammeReportRouting:
    statement = select(ProgrammeReportRouting).where(ProgrammeReportRouting.id == 1)
    return found(
        await db.scalar(statement.with_for_update() if lock else statement),
        "Report routing settings",
    )


async def options(db: AsyncSession, actor: WorkflowActor):
    organizations: Sequence[RowMapping] = []
    districts: Sequence[RowMapping] = []
    if (
        "CLUSTER_COORDINATOR" in actor.roles
        and "reports.submit_cluster" in actor.permissions
    ):
        organizations = (
            (
                await db.execute(
                    select(Organization.id, Organization.name)
                    .where(Organization.id.in_(organization_scope(actor.user_id)))
                    .order_by(Organization.name)
                )
            )
            .mappings()
            .all()
        )
    if (
        "DZONGKHAG_COORDINATOR" in actor.roles
        and "reports.submit_district" in actor.permissions
    ):
        districts = (
            (
                await db.execute(
                    select(Location.id, Location.name)
                    .where(
                        Location.id.in_(area_scope(actor.user_id)),
                        Location.is_active.is_(True),
                    )
                    .order_by(Location.name)
                )
            )
            .mappings()
            .all()
        )
    return {
        "organizations": organizations,
        "dzongkhags": districts,
        "routing": (await routing(db)).mode,
    }


async def update_routing(db: AsyncSession, actor: WorkflowActor, data: RoutingUpdate):
    actor.require_role("ADMIN")
    async with mutation(db):
        row = await routing(db, lock=True)
        if row.version != data.version:
            raise HTTPException(
                409, "Report routing changed. Reload the settings and try again."
            )
        previous_mode = row.mode
        row.mode = data.mode
        row.version += 1
        await capture(
            db,
            actor_user_id=actor.user_id,
            entity_type="programme_report_routing",
            entity_id=UUID(int=1),
            action="UPDATED",
            changes={
                "before": {"mode": previous_mode},
                "after": {"mode": row.mode},
                "version": row.version,
            },
        )
        result = {"mode": row.mode, "version": row.version}
    return result


async def waiting_report(db: AsyncSession, actor: WorkflowActor, report_id: UUID):
    actor.require_role("DZONGKHAG_COORDINATOR")
    actor.require("reports.forward")
    return found(
        await db.scalar(
            select(ProgrammeReport)
            .where(
                ProgrammeReport.id == report_id,
                ProgrammeReport.organization_id.is_not(None),
                ProgrammeReport.dzongkhag_id.in_(area_scope(actor.user_id)),
                ProgrammeReport.status == "WITH_DZONGKHAG",
            )
            .with_for_update()
        ),
        "Cluster report awaiting forwarding",
    )


DOCUMENTS = "/dashboard/reports/documents"


async def _tell_administrators(
    db: AsyncSession, actor: WorkflowActor, row: ProgrammeReport
) -> None:
    people = await administrators(db, exclude=actor.user_id)
    for start in range(0, len(people), 500):
        await NotificationService(db).send(
            NotificationSend(
                type="PROGRAMME_REPORT_RECEIVED",
                category="WORKFLOW",
                title="Programme report received",
                body=f'"{row.title}" is in the administrator inbox.',
                recipient_ids=people[start : start + 500],
                channels=["IN_APP"],
                action_path=f"{DOCUMENTS}?view=admin",
                idempotency_key=f"programme-report:{row.id}:received",
            )
        )


async def _request_forwarding(db: AsyncSession, row: ProgrammeReport) -> None:
    _, unassigned = await forwarders(db, row)
    db.add(
        WorkflowEvent(
            topic="programme_report.REVIEW_REQUIRED",
            payload={"entity_id": str(row.id), "unassigned": unassigned},
        )
    )
    await db.flush()


async def forward_report(
    db: AsyncSession,
    actor: WorkflowActor,
    row: ProgrammeReport,
    summary_id: UUID | None = None,
):
    row.status = "WITH_ADMIN"
    row.forwarded_at = now()
    row.forwarded_in_id = summary_id
    await capture(
        db,
        actor_user_id=actor.user_id,
        entity_type="programme_report",
        entity_id=row.id,
        action="FORWARDED",
        changes={},
    )
    await mark_review_handled(db, "programme_report", row.id)
    if row.submitted_by_user_id != actor.user_id:
        await NotificationService(db).send(
            NotificationSend(
                type="PROGRAMME_REPORT_FORWARDED",
                category="WORKFLOW",
                title="Your programme report was forwarded",
                body=f'"{row.title}" was sent on to administrators.',
                recipient_ids=[row.submitted_by_user_id],
                channels=["IN_APP"],
                action_path=DOCUMENTS,
                idempotency_key=f"programme-report:{row.id}:forwarded",
            )
        )
    # A summary brings its reports with it, and has its own notice.
    if summary_id is None:
        await _tell_administrators(db, actor, row)


async def submit(
    db: AsyncSession,
    actor: WorkflowActor,
    data: ProgrammeReportCreate,
    files: FileService,
):
    async with mutation(db):
        organization_id = None
        district_id = None
        status = "WITH_ADMIN"
        if data.kind in CLUSTER_KINDS:
            actor.require_role("CLUSTER_COORDINATOR")
            actor.require("reports.submit_cluster")
            org = found(
                await db.scalar(
                    select(Organization).where(
                        Organization.id == data.scope_id,
                        Organization.id.in_(organization_scope(actor.user_id)),
                    )
                ),
                "Assigned Organization / Institution",
            )
            organization_id = org.id
            if org.location_id:
                path = await ancestors(db, org.location_id)
                district_id = await db.scalar(
                    select(Location.id)
                    .join(LocationType)
                    .where(
                        Location.id.in_([node.id for node in path]),
                        LocationType.code == "DZONGKHAG",
                        Location.is_active.is_(True),
                    )
                )
            if (await routing(db, lock=True)).mode == "VIA_DZONGKHAG":
                if district_id is None:
                    raise HTTPException(
                        422,
                        "This Organization / Institution needs a Dzongkhag before a report can be routed.",
                    )
                status = "WITH_DZONGKHAG"
        else:
            actor.require_role("DZONGKHAG_COORDINATOR")
            actor.require("reports.submit_district")
            district_id = found(
                await db.scalar(
                    select(Location.id).where(
                        Location.id == data.scope_id,
                        Location.id.in_(area_scope(actor.user_id)),
                        Location.is_active.is_(True),
                    )
                ),
                "Assigned Dzongkhag",
            )
        row = ProgrammeReport(
            id=uuid4(),
            kind=data.kind,
            title=data.title,
            date_from=data.date_from,
            date_to=data.date_to,
            organization_id=organization_id,
            dzongkhag_id=district_id,
            submitted_by_user_id=actor.user_id,
            file_id=data.file_id,
            status=status,
        )
        sources = []
        for source_id in sorted(data.source_ids):
            source = await waiting_report(db, actor, source_id)
            if (
                source.dzongkhag_id != district_id
                or source.date_from < data.date_from
                or source.date_to > data.date_to
            ):
                raise HTTPException(
                    422,
                    "Select source reports for this Dzongkhag within the summary period.",
                )
            sources.append(source)
        file = await files.promote_file(actor, data.file_id, allowed_purposes={PURPOSE})
        if file.detected_mime_type != "application/pdf" or file.visibility != "PRIVATE":
            raise HTTPException(422, "Upload a private PDF.")
        db.add(row)
        await db.flush()
        for source in sources:
            await forward_report(db, actor, source, row.id)
        await capture(
            db,
            actor_user_id=actor.user_id,
            entity_type="programme_report",
            entity_id=row.id,
            action="SUBMITTED",
            changes={"status": status},
        )
        if status == "WITH_DZONGKHAG":
            await _request_forwarding(db, row)
        else:
            await _tell_administrators(db, actor, row)
        return (await serialize(db, [row]))[0]


async def download(
    db: AsyncSession,
    actor: WorkflowActor,
    report_id: UUID,
    view: str,
    files: FileService,
    *,
    preview: bool = False,
):
    row = found(
        await db.scalar(
            select(ProgrammeReport).where(
                ProgrammeReport.id == report_id, visibility(actor, view)
            )
        ),
        "Report",
    )

    async def authorized(file):
        return (
            file.id == row.file_id and file.purpose == PURPOSE and not file.is_temporary
        )

    async with mutation(db):
        return await files.create_domain_download_url(
            row.file_id, actor=actor, authorize=authorized, preview=preview
        )
