"""Administrator Annual Work Plan, backed by the supplied YDF workbook."""

from copy import copy
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from textwrap import wrap
from typing import Annotated
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from openpyxl import load_workbook
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.modules.audit.capture import capture
from app.modules.events.models import Event
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation
from app.modules.reports.models import AnnualWorkPlan

Text = Annotated[
    str, Field(max_length=500, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
]
TEMPLATE = Path(__file__).parent / "templates" / "awp_yvia.xlsx"


class Signoff(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Text = ""
    title: Text = ""
    day: date | None = None


class PlanAction(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: Text = Field(min_length=1)
    responsible: Text = Field(min_length=1)
    start_month: int = Field(ge=1, le=12)
    due_on: date
    amount: Decimal | None = Field(default=None, ge=0, le=99999999999, decimal_places=2)
    funding_source: Text = ""
    expected_outcome: Text = ""
    completed_on: date | None = None
    comment: Text = ""
    notes: Text = ""
    event_id: UUID | None = None


class PlanInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    version: int = Field(default=0, ge=0)
    department: Text = ""
    goal: Text = ""
    benchmark: Text = ""
    prepared: Signoff = Field(default_factory=Signoff)
    endorsed: Signoff = Field(default_factory=Signoff)
    actions: list[PlanAction] = Field(default_factory=list, max_length=40)


class PlanView(PlanInput):
    _source_id: UUID | None = PrivateAttr(default=None)
    statuses: list[str] = Field(default_factory=list)


def require_admin(actor: WorkflowActor) -> None:
    actor.require("reports.read")
    if "ADMIN" not in actor.roles:
        raise HTTPException(
            403, "Only an Administrator can manage the Annual Work Plan."
        )


def business_today() -> date:
    return datetime.now(ZoneInfo("Asia/Thimphu")).date()


def action_status(action: PlanAction, today: date) -> str:
    if action.completed_on is not None:
        return "Complete"
    return "Overdue" if action.due_on < today else "Planned"


def _view(row: AnnualWorkPlan | None) -> PlanView:
    if row is None:
        return PlanView()
    data = PlanInput.model_validate({**row.content, "version": row.version})
    today = business_today()
    view = PlanView(
        **data.model_dump(),
        statuses=[action_status(action, today) for action in data.actions],
    )
    view._source_id = row.id
    return view


async def read_plan(db, actor: WorkflowActor, year: int) -> PlanView:
    require_admin(actor)
    return _view(
        await db.scalar(select(AnnualWorkPlan).where(AnnualWorkPlan.year == year))
    )


async def save_plan(db, actor: WorkflowActor, year: int, data: PlanInput) -> PlanView:
    require_admin(actor)
    today = business_today()
    for action in data.actions:
        if action.due_on.year != year or action.start_month > action.due_on.month:
            raise HTTPException(
                422, "Action dates must fit the plan year and month range."
            )
        if action.completed_on and not date(
            year, action.start_month, 1
        ) <= action.completed_on <= min(today, date(year, 12, 31)):
            raise HTTPException(
                422,
                "The completion date must fall in the plan year and cannot be in the future.",
            )
    events = {action.event_id for action in data.actions if action.event_id is not None}
    if events:
        rows = (
            await db.execute(
                select(Event.id, Event.start_at, Event.end_at, Event.status).where(
                    Event.id.in_(events)
                )
            )
        ).all()
        eligible = {
            row.id
            for row in rows
            if row.start_at is not None
            and row.start_at.astimezone(ZoneInfo("Asia/Thimphu")).year == year
            and (
                row.status == "COMPLETED"
                or (
                    row.status == "OPEN"
                    and row.end_at is not None
                    and row.end_at <= datetime.now(ZoneInfo("Asia/Thimphu"))
                )
            )
        }
        if events != eligible:
            raise HTTPException(
                422, "Linked activities must be completed events in this plan year."
            )
    content = data.model_dump(mode="json", exclude={"version"})
    async with mutation(db):
        if data.version == 0:
            identifier = await db.scalar(
                insert(AnnualWorkPlan)
                .values(
                    year=year,
                    content=content,
                    created_by_user_id=actor.user_id,
                )
                .on_conflict_do_nothing(index_elements=[AnnualWorkPlan.year])
                .returning(AnnualWorkPlan.id)
            )
            if identifier is None:
                raise HTTPException(409, "A plan already exists. Reload before saving.")
            row = await db.get(AnnualWorkPlan, identifier)
            assert row is not None
        else:
            row = await db.scalar(
                select(AnnualWorkPlan)
                .where(AnnualWorkPlan.year == year)
                .with_for_update()
            )
            if row is None or row.version != data.version:
                raise HTTPException(409, "The plan changed. Reload before saving.")
            row.content = content
            row.version += 1
        await db.flush()
        await emit(
            db,
            actor,
            "annual_work_plan",
            row.id,
            "save",
            data={"year": year},
            recorder=capture,
        )
    return _view(row)


def build_plan_workbook(
    year: int, data: PlanView, frontend_url: str | None = None
) -> bytes:
    workbook = load_workbook(TEMPLATE)
    sheet = workbook["Sheet1"]

    def write(row: int, column: int, value) -> None:
        cell = sheet.cell(row, column)
        cell.value = value
        if isinstance(value, str):
            cell.data_type = "s"

    sheet.unmerge_cells("A14:A15")
    extra = max(0, len(data.actions) - 9)
    if extra:
        sheet.insert_rows(20, extra)
        for row in range(20, 20 + extra):
            for column in range(1, 23):
                sheet.cell(row, column)._style = copy(sheet.cell(19, column)._style)
    sheet.print_area = f"A2:V{23 + extra}"
    sheet.sheet_properties.pageSetUpPr.fitToPage = True
    sheet.page_setup.fitToWidth = 1
    sheet.page_setup.fitToHeight = 0
    write(2, 2, f"Y-VIA Annual Work Plan {year}")
    write(2, 16, f"{data.department}, YDF" if data.department else "YDF")
    write(5, 2, data.goal)
    write(7, 2, data.benchmark)
    for row in range(11, 20 + extra):
        write(row, 1, None)
    fills = {
        label: copy(sheet[f"V{row}"].fill)
        for label, row in (("Complete", 5), ("Planned", 6), ("Overdue", 7))
    }
    for index, (action, status) in enumerate(
        zip(data.actions, data.statuses, strict=True), 11
    ):
        sheet.merge_cells(
            start_row=index, start_column=21, end_row=index, end_column=22
        )
        for column, value in (
            (1, index - 10),
            (2, action.name),
            (3, action.responsible),
            (16, action.amount),
            (17, action.funding_source),
            (18, action.expected_outcome),
            (19, status),
            (20, action.comment),
            (21, action.notes),
        ):
            write(index, column, value)
        for month in range(action.start_month, action.due_on.month + 1):
            sheet.cell(index, month + 3).fill = copy(fills[status])
        if action.event_id:
            write(
                index, 21, f"{action.notes}\nVMIS activity: {action.event_id}".strip()
            )
            if frontend_url:
                sheet.cell(
                    index, 21
                ).hyperlink = f"{frontend_url}/dashboard/events/{action.event_id}"
        height = 1
        for column, width in ((2, 40), (3, 16), (17, 15), (18, 34), (20, 30), (21, 30)):
            cell = sheet.cell(index, column)
            alignment = copy(cell.alignment)
            alignment.wrap_text = True
            cell.alignment = alignment
            if cell.value:
                height = max(
                    height,
                    sum(
                        max(1, len(wrap(line, width)))
                        for line in str(cell.value).splitlines()
                    ),
                )
        sheet.row_dimensions[index].height = min(
            390, max(sheet.row_dimensions[index].height or 0, 15 * height)
        )
    for column, signoff in ((2, data.prepared), (16, data.endorsed)):
        for row, label, value in (
            (21, "Name", signoff.name),
            (22, "Title", signoff.title),
            (23, "Date", signoff.day.isoformat() if signoff.day else ""),
        ):
            write(row + extra, column, f"{label}: {value}")
    output = BytesIO()
    workbook.save(output)
    workbook.close()
    return output.getvalue()
