import uuid
from datetime import datetime
from typing import Annotated, ClassVar

from pydantic import EmailStr, Field, StringConstraints

from app.modules.volunteers.schemas.directory import VolunteerDirectoryDetail
from app.shared.phone import RegistrationPhone
from app.shared.workflow_schemas import ActionRead, Input, PatchInput, Read, RelatedRead


class ConsentCreate(Input):
    guardian_name: Annotated[str, StringConstraints(min_length=1, max_length=150)]
    guardian_relationship: Annotated[
        str, StringConstraints(min_length=1, max_length=100)
    ]
    guardian_phone: RegistrationPhone
    guardian_email: EmailStr | None = Field(None, max_length=255)
    document_file_id: uuid.UUID
    organization_id: uuid.UUID | None = None


class ConsentUpdate(PatchInput):
    nullable_fields: ClassVar[frozenset[str]] = frozenset({"guardian_email"})
    guardian_name: (
        Annotated[str, StringConstraints(min_length=1, max_length=150)] | None
    ) = None
    guardian_relationship: (
        Annotated[str, StringConstraints(min_length=1, max_length=100)] | None
    ) = None
    guardian_phone: RegistrationPhone | None = None
    guardian_email: EmailStr | None = Field(None, max_length=255)
    document_file_id: uuid.UUID | None = None


class ConsentSummary(Read):
    avatar_file_id: uuid.UUID | None = None
    volunteer_name: str | None = None
    volunteer_email: str | None = None
    organization_name: str | None = None
    volunteer_user_id: uuid.UUID | None
    organization_id: uuid.UUID | None
    status: str
    submitted_at: datetime
    reviewed_at: datetime | None


class ConsentActionRead(ActionRead):
    comment_html: str | None = None


class ConsentResponse(RelatedRead, ConsentSummary):
    applicant: "ReviewApplicant | None" = None
    related_membership_id: uuid.UUID | None = None
    can_review: bool = False
    review_comment_html: str | None = None
    guardian_name: str
    guardian_relationship: str
    guardian_phone: str
    guardian_email: str | None
    document_file_id: uuid.UUID
    reviewed_by_user_id: uuid.UUID | None
    review_comment: str | None
    actions: list[ConsentActionRead] = Field(default_factory=list)


class ReviewApplicant(VolunteerDirectoryDetail):
    avatar_file_id: uuid.UUID | None = None
    email: str
    country_name: str | None = None
    address_path: list[str] = Field(default_factory=list)


ConsentResponse.model_rebuild()
