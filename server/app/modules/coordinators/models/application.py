import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps, ReviewFields


class CoordinatorApplication(IdentityTimestamps, ReviewFields, Base):
    __tablename__ = "coordinator_applications"
    applicant_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    application_type: Mapped[str] = mapped_column(String(30))
    organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT")
    )
    administrative_area_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT")
    )
    organization_registration_request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organization_registration_requests.id", ondelete="RESTRICT")
    )
    designation: Mapped[str | None] = mapped_column(String(255))
    organization_affiliation_confirmed: Mapped[bool | None] = mapped_column()
    reason: Mapped[str] = mapped_column(Text)
    supporting_file_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    psea_certificate_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "files.id",
            ondelete="RESTRICT",
            name="coordinator_applications_psea_certificate_file_id_fkey",
        )
    )
    psea_status: Mapped[str | None] = mapped_column(String(30))
    psea_review_comment: Mapped[str | None] = mapped_column(String(2000))
    psea_version: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    status: Mapped[str] = mapped_column(
        String(30), default="PENDING", server_default="PENDING"
    )
    __table_args__ = (
        CheckConstraint(
            "(psea_status IS NULL AND psea_certificate_file_id IS NULL AND psea_version = 0) OR "
            "(psea_status IS NOT NULL AND psea_status IN ('PENDING','APPROVED','REVISION_REQUIRED','REJECTED') "
            "AND psea_certificate_file_id IS NOT NULL AND psea_version > 0)",
            name="ck_coordinator_psea_review_state",
        ),
        CheckConstraint(
            "status IN ('PENDING','APPROVED','REVISION_REQUIRED','REJECTED','CANCELLED')",
            name="ck_coordinator_applications_status",
        ),
        CheckConstraint(
            "(application_type = 'ORGANIZATION' AND administrative_area_id IS NULL AND (organization_id IS NOT NULL OR organization_registration_request_id IS NOT NULL)) OR (application_type = 'ADMINISTRATIVE_AREA' AND administrative_area_id IS NOT NULL AND organization_id IS NULL AND organization_registration_request_id IS NULL)",
            name="ck_coordinator_application_target",
        ),
        Index(
            "uq_coordinator_apps_org",
            "applicant_user_id",
            "organization_id",
            unique=True,
            postgresql_where=text(
                "status IN ('PENDING','REVISION_REQUIRED') AND organization_id IS NOT NULL"
            ),
        ),
        Index(
            "uq_coordinator_apps_org_request",
            "applicant_user_id",
            "organization_registration_request_id",
            unique=True,
            postgresql_where=text(
                "status IN ('PENDING','REVISION_REQUIRED') AND organization_registration_request_id IS NOT NULL"
            ),
        ),
        Index(
            "uq_coordinator_apps_area",
            "applicant_user_id",
            "administrative_area_id",
            unique=True,
            postgresql_where=text(
                "status IN ('PENDING','REVISION_REQUIRED') AND administrative_area_id IS NOT NULL"
            ),
        ),
        Index("ix_coordinator_apps_status_submitted", "status", "submitted_at"),
    )
