import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps, ReviewFields


class VolunteerConsent(IdentityTimestamps, ReviewFields, Base):
    __tablename__ = "volunteer_consents"
    volunteer_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT")
    )
    guardian_name: Mapped[str] = mapped_column(String(150))
    review_comment_html: Mapped[str | None] = mapped_column(String(12000))
    guardian_relationship: Mapped[str] = mapped_column(String(100))
    guardian_phone: Mapped[str] = mapped_column(String(30))
    guardian_email: Mapped[str | None] = mapped_column(String(255))
    document_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(
        String(30), default="PENDING", server_default="PENDING"
    )
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING','VERIFIED','REVISION_REQUIRED','REJECTED')",
            name="ck_volunteer_consents_status",
        ),
        Index(
            "uq_volunteer_consent_current",
            "volunteer_user_id",
            unique=True,
            postgresql_where=text(
                "status IN ('PENDING','REVISION_REQUIRED','VERIFIED')"
            ),
        ),
        Index(
            "ix_volunteer_consents_scope_status",
            "organization_id",
            "status",
            "submitted_at",
        ),
    )
