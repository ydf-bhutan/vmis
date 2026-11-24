import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class OrganizationMembership(IdentityTimestamps, Base):
    __tablename__ = "organization_memberships"
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT")
    )
    membership_type: Mapped[str] = mapped_column(
        String(50), default="AFFILIATION", server_default="AFFILIATION"
    )
    status: Mapped[str] = mapped_column(
        String(20), default="PENDING", server_default="PENDING"
    )
    is_primary: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_comment: Mapped[str | None] = mapped_column(String(2000))
    review_comment_html: Mapped[str | None] = mapped_column(String(12000))
    application_message_html: Mapped[str | None] = mapped_column(String(12000))
    version: Mapped[int] = mapped_column(default=1, server_default="1")
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','REVISION_REQUIRED','REJECTED','ACTIVE','INACTIVE','LEFT','REMOVED')",
            name="ck_org_memberships_status",
        ),
        Index(
            "uq_org_membership_current",
            "user_id",
            "organization_id",
            unique=True,
            postgresql_where=text("status IN ('PENDING','REVISION_REQUIRED','ACTIVE')"),
        ),
        CheckConstraint("version > 0", name="ck_org_membership_version"),
        Index(
            "uq_org_membership_primary",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE' AND is_primary"),
        ),
        Index("ix_org_memberships_scope", "organization_id", "status", "user_id"),
        Index("ix_org_memberships_user_status", "user_id", "status"),
    )
