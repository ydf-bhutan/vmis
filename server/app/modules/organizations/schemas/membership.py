import uuid
from datetime import datetime

from pydantic import Field, field_validator

from app.shared.review_text import optional_review_message
from app.shared.workflow_schemas import Input, Read


class MembershipCreate(Input):
    organization_id: uuid.UUID
    is_primary: bool = True
    application_message_html: str | None = Field(None, max_length=12000)

    @field_validator("application_message_html")
    @classmethod
    def sanitize_application_message(cls, value: str | None) -> str | None:
        return optional_review_message(value)


class MembershipResponse(Read):
    version: int = 1
    review_comment_html: str | None = None
    user_id: uuid.UUID | None
    organization_id: uuid.UUID
    membership_type: str
    status: str
    is_primary: bool
    joined_at: datetime | None
    left_at: datetime | None
    approved_by_user_id: uuid.UUID | None
    reviewed_at: datetime | None = None
    review_comment: str | None = None


class OwnMembershipResponse(MembershipResponse):
    organization_name: str
