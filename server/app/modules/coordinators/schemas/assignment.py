import uuid
from datetime import datetime

from app.shared.workflow_schemas import Input, Read, RelatedRead


class AssignmentRecord(Read):
    user_id: uuid.UUID | None
    organization_id: uuid.UUID | None = None
    administrative_area_id: uuid.UUID | None = None
    started_at: datetime
    ended_at: datetime | None
    is_active: bool
    assigned_by_user_id: uuid.UUID | None
    source_application_id: uuid.UUID | None
    source: str


class AssignmentResponse(RelatedRead, AssignmentRecord):
    pass


class ReplacementAssignment(Input):
    user_id: uuid.UUID
