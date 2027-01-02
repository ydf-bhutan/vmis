import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.announcements.services.sanitizer import sanitize_html, visible_text
from app.modules.events.schemas.limits import (
    EVENT_REPORT_WORD_LIMIT,
    EVENT_RICH_TEXT_MARKUP_LIMIT,
    visible_word_count,
)


class EventReportInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    event_summary: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    results_challenges: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    workflow_action: Literal["SAVE_DRAFT", "SUBMIT"] = "SUBMIT"
    activity_partners: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    activity_key_outcomes: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    initiative_name: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    initiative_objective: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    initiative_outcome: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    initiative_value_addition: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    initiative_status: Literal["", "PLANNED", "ONGOING", "COMPLETED"] = ""
    initiative_ydf_alignment: str = Field(
        default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT
    )
    challenges_risks: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    opportunities: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    upcoming_plans: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    testimonials: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    media_links: str = Field(default="", max_length=EVENT_RICH_TEXT_MARKUP_LIMIT)
    funds_raised: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2
    )
    funds_received: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2
    )
    expenditure: Decimal = Field(
        default=Decimal("0.00"), ge=0, max_digits=14, decimal_places=2
    )
    attachment_file_ids: list[uuid.UUID] = Field(default_factory=list, max_length=10)

    @field_validator(
        "event_summary",
        "results_challenges",
        "activity_partners",
        "activity_key_outcomes",
        "initiative_name",
        "initiative_objective",
        "initiative_outcome",
        "initiative_value_addition",
        "initiative_ydf_alignment",
        "challenges_risks",
        "opportunities",
        "upcoming_plans",
        "testimonials",
        "media_links",
    )
    @classmethod
    def sanitize_report_text(cls, value: str) -> str:
        cleaned = sanitize_html(value)
        if len(cleaned) > EVENT_RICH_TEXT_MARKUP_LIMIT:
            raise ValueError("Report formatting is too long")
        if not visible_text(cleaned):
            return ""
        if visible_word_count(cleaned) > EVENT_REPORT_WORD_LIMIT:
            raise ValueError(
                f"Report text must be {EVENT_REPORT_WORD_LIMIT:,} words or fewer"
            )
        return cleaned

    @model_validator(mode="after")
    def validate_unique_attachments(self):
        if self.workflow_action == "SUBMIT" and (
            not visible_text(self.event_summary)
            or not visible_text(self.results_challenges)
        ):
            raise ValueError("Enter the event summary and results or challenges")
        if len(self.attachment_file_ids) != len(set(self.attachment_file_ids)):
            raise ValueError("attachment_file_ids must not contain duplicate IDs")
        return self


class EventReportAttachmentRead(BaseModel):
    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int | None


class EventReportRevisionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["WITHDRAW"]
    submitted_at: datetime


class EventReportChange(BaseModel):
    field: str
    previous: str
    updated: str


class EventReportActivity(BaseModel):
    action: Literal["submit", "resubmit", "return"]
    reason: str | None = None
    changes: list[EventReportChange] | None = None
    occurred_at: datetime
    actor_name: str | None
    actor_email: str | None


class EventReportRead(BaseModel):
    can_return: bool = False
    activity: list[EventReportActivity] = Field(default_factory=list)
    last_edited_at: datetime | None = None
    resubmitted_at: datetime | None = None
    revision_action: Literal["WITHDRAW"] | None = None
    is_revision: bool = False
    id: uuid.UUID
    event_id: uuid.UUID
    submitted_by_user_id: uuid.UUID
    event_summary: str
    results_challenges: str
    activity_partners: str
    activity_key_outcomes: str
    initiative_name: str
    initiative_objective: str
    initiative_outcome: str
    initiative_value_addition: str
    initiative_status: str
    initiative_ydf_alignment: str
    challenges_risks: str
    opportunities: str
    upcoming_plans: str
    testimonials: str
    media_links: str
    funds_raised: Decimal
    funds_received: Decimal
    expenditure: Decimal
    balance: Decimal
    submitted_at: datetime
    status: Literal["DRAFT", "SUBMITTED", "RETURNED", "APPROVED"]
    workflow_stage: str
    review_comment: str | None
    attachments: list[EventReportAttachmentRead]


class EventReportSummary(BaseModel):
    total: int
    not_submitted: int
    draft: int
    submitted: int
    returned: int


class EventReportListRead(BaseModel):
    can_edit: bool
    can_open: bool
    can_return: bool = False
    report_id: uuid.UUID | None
    event_id: uuid.UUID
    event_title: str
    event_type_name: str
    event_start_at: datetime | None
    event_end_at: datetime | None
    timezone_name: str
    event_status: str
    report_status: str
    location: str | None
    review_comment: str | None
    submitted_by_user_id: uuid.UUID | None
    submitted_by_name: str | None
    submitted_at: datetime | None
