import uuid
from datetime import datetime
from decimal import Decimal
from typing import Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)

from app.modules.badge_rules.constants import AwardMethod, Measurement, Recipient
from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)


class BadgeRuleFields(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=CATALOG_NAME_MAX_LENGTH)
    description: str | None = Field(None, max_length=CATALOG_DESCRIPTION_MAX_LENGTH)
    badge_file_id: uuid.UUID | None = None
    eligible_user_type: Recipient
    measurement_type: Measurement
    threshold_value: Decimal | None = Field(
        None, gt=0, max_digits=12, decimal_places=2, allow_inf_nan=False
    )
    award_method: AwardMethod
    award_certificate_when_earned: bool = False
    effective_at: AwareDatetime
    expires_at: AwareDatetime | None = None
    display_order: int = Field(0, ge=0, le=100000, strict=True)

    @field_validator("name", "description", mode="before")
    @classmethod
    def trim_text(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator("description")
    @classmethod
    def empty_description(cls, value: str | None) -> str | None:
        return value or None

    @field_validator("threshold_value", mode="before")
    @classmethod
    def numeric_threshold(cls, value):
        if isinstance(value, bool):
            raise ValueError("Threshold must be numeric")  # noqa: TRY004 - Pydantic converts ValueError to 422; TypeError escapes validation.
        return value

    @model_validator(mode="after")
    def valid_rule(self) -> Self:
        if self.measurement_type == "VERIFIED_ACHIEVEMENT":
            if self.threshold_value is not None or self.award_method != "MANUAL":
                raise ValueError(
                    "Verified achievement requires manual awarding and no numeric threshold"
                )
        elif self.threshold_value is None:
            raise ValueError(
                "A positive numeric threshold is required for hours or service years"
            )
        if (
            self.measurement_type == "COORDINATOR_SERVICE_YEARS"
            and self.eligible_user_type == "VOLUNTEER"
        ):
            raise ValueError("Coordinator service rules must include coordinators")
        if self.measurement_type == "VERIFIED_VOLUNTEER_HOURS":
            # Verified service hours combine volunteer participation and
            # coordinator contributions, so these rules apply to everyone.
            self.eligible_user_type = "BOTH"
        if self.expires_at and self.expires_at <= self.effective_at:
            raise ValueError("Expiry must be after the effective date")
        return self


class BadgeRuleCreate(BadgeRuleFields):
    is_active: StrictBool = True


class BadgeRuleUpdate(BadgeRuleFields):
    is_active: StrictBool | None = None


class BadgeRuleStatus(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_active: StrictBool


class BadgeRuleRead(BaseModel):
    id: uuid.UUID
    recognition_level_id: uuid.UUID
    code: str
    name: str
    description: str | None
    badge_file_id: uuid.UUID | None
    display_order: int
    eligible_user_type: Recipient
    measurement_type: Measurement
    threshold_value: Decimal | None
    award_method: AwardMethod
    award_certificate_when_earned: bool
    effective_at: datetime
    expires_at: datetime | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
