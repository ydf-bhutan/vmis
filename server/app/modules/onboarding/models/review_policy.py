import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class ReviewPolicy(Base):
    __tablename__ = "onboarding_review_policy"
    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(default=1)
    review_destination: Mapped[str] = mapped_column(String(20))
    membership_requires_verification: Mapped[bool]
    consent_policy: Mapped[str] = mapped_column(String(20))
    consent_age_threshold: Mapped[int]
    allow_manual_coordinator_assignment: Mapped[bool | None]
    allow_public_registration: Mapped[bool | None]
    allow_independent_volunteers: Mapped[bool | None]
    require_verified_email_for_applications: Mapped[bool | None]
    area_can_review_organizations: Mapped[bool | None]
    consent_fallback: Mapped[str | None] = mapped_column(String(20))
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    __table_args__ = (
        CheckConstraint("id = 1 AND version > 0", name="ck_review_policy_singleton"),
        CheckConstraint(
            "consent_fallback IN ('ADMIN','ADMIN_AND_AREA')",
            name="ck_review_policy_consent_fallback",
        ),
        CheckConstraint(
            "review_destination IN ('COORDINATOR','ADMIN')",
            name="ck_review_policy_destination",
        ),
        CheckConstraint(
            "consent_policy IN ('ALL','UNDER_AGE','NONE')",
            name="ck_review_policy_consent",
        ),
        CheckConstraint(
            "consent_age_threshold BETWEEN 1 AND 100", name="ck_review_policy_age"
        ),
    )
