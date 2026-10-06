import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class AdministrativeAreaCoordinatorAssignment(IdentityTimestamps, Base):
    __tablename__ = "administrative_area_coordinator_assignments"
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    administrative_area_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT")
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_primary: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    assigned_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    source_application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("coordinator_applications.id", ondelete="RESTRICT"), unique=True
    )
    source: Mapped[str] = mapped_column(
        String(20), default="APPLICATION", server_default="APPLICATION"
    )
    __table_args__ = (
        CheckConstraint(
            "ended_at IS NULL OR ended_at >= started_at",
            name="ck_area_assignment_dates",
        ),
        CheckConstraint(
            "source IN ('APPLICATION','ADMIN_MANUAL')", name="ck_area_assignment_source"
        ),
        Index(
            "uq_area_assignment_user",
            "user_id",
            "administrative_area_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        Index(
            "uq_area_assignment_primary",
            "administrative_area_id",
            unique=True,
            postgresql_where=text("is_active AND is_primary"),
        ),
        Index(
            "ix_area_assignment_scope", "user_id", "is_active", "administrative_area_id"
        ),
    )
