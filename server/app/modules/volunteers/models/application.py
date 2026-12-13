import uuid
from typing import Literal

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps, ReviewFields

ApplicationStatus = Literal["PENDING", "APPROVED", "REJECTED"]


class VolunteerApplication(IdentityTimestamps, ReviewFields, Base):
    __tablename__ = "volunteer_applications"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'APPROVED', 'REJECTED')",
            name="ck_volunteer_applications_status",
        ),
        CheckConstraint(
            "(status = 'PENDING') = (reviewed_at IS NULL)",
            name="ck_volunteer_applications_reviewed",
        ),
        Index(
            "uq_volunteer_applications_open",
            "user_id",
            unique=True,
            postgresql_where=text("status IN ('PENDING', 'APPROVED')"),
        ),
        Index("ix_volunteer_applications_queue", "status", "submitted_at", "id"),
        Index("ix_volunteer_applications_owner", "user_id", "submitted_at", "id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    status: Mapped[ApplicationStatus] = mapped_column(String(30), default="PENDING")
