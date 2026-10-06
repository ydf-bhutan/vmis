import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class OrganizationCoordinatorAssignment(IdentityTimestamps, Base):
    __tablename__ = "organization_coordinator_assignments"
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT")
    )
    assignment_type: Mapped[str] = mapped_column(
        String(100), default="CLUSTER_COORDINATOR", server_default="CLUSTER_COORDINATOR"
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
            "ended_at IS NULL OR ended_at >= started_at", name="ck_org_assignment_dates"
        ),
        CheckConstraint(
            "source IN ('APPLICATION','ADMIN_MANUAL')", name="ck_org_assignment_source"
        ),
        Index(
            "uq_org_assignment_user",
            "user_id",
            "organization_id",
            unique=True,
            postgresql_where=text("is_active"),
        ),
        Index(
            "uq_org_assignment_primary",
            "organization_id",
            unique=True,
            postgresql_where=text("is_active AND is_primary"),
        ),
        Index("ix_org_assignment_scope", "user_id", "is_active", "organization_id"),
    )
