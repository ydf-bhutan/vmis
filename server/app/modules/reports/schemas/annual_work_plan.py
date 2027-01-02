from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

Text = Annotated[
    str, Field(max_length=500, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
]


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
