import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import ConfigDict, Field

from app.modules.coordinators.schemas.assignment import AssignmentResponse
from app.shared.workflow_schemas import Input


class CoordinatorDirectoryAssignment(Input):
    id: uuid.UUID
    assignment_type: Literal["ORGANIZATION", "ADMINISTRATIVE_AREA"]
    target_name: str
    started_at: datetime
    ended_at: datetime | None


class CoordinatorSummary(Input):
    account_status: str | None = None
    full_name: str | None = None
    avatar_file_id: uuid.UUID | None = None
    verified_volunteer_hours: Decimal | None = None
    verified_coordinator_hours: Decimal | None = None
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: str
    username: str


class CoordinatorDirectoryEntry(CoordinatorSummary):
    assignments: list[CoordinatorDirectoryAssignment] = Field(default_factory=list)


class CoordinatorDetail(Input):
    user: CoordinatorSummary
    roles: list[str]
    organization_assignments: list[AssignmentResponse]
    administrative_area_assignments: list[AssignmentResponse]


class ScopedClusterCoordinator(Input):
    id: uuid.UUID
    full_name: str
    organization_name: str
    started_at: datetime
    verified_volunteer_hours: Decimal | None = None
    verified_coordinator_hours: Decimal | None = None
