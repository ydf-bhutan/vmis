import uuid

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps, ReviewFields

from .details import OrganizationDetails, detail_constraints


class OrganizationRegistrationRequest(
    OrganizationDetails, IdentityTimestamps, ReviewFields, Base
):
    __tablename__ = "organization_registration_requests"
    applicant_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    organization_name: Mapped[str] = mapped_column(String(255))
    organization_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organization_types.id", ondelete="RESTRICT")
    )
    registration_number: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(30))
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        "address_location_id", ForeignKey("locations.id", ondelete="RESTRICT")
    )
    country_id: Mapped[uuid.UUID | None] = mapped_column(
        "address_country_id",
        ForeignKey("countries.id", ondelete="RESTRICT"),
        index=True,
    )
    legacy_address_text: Mapped[str | None] = mapped_column(Text)
    logo_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), index=True
    )
    supporting_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT")
    )
    status: Mapped[str] = mapped_column(
        String(30), default="PENDING", server_default="PENDING"
    )
    approved_organization_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT")
    )
    __table_args__ = (
        *detail_constraints("org_requests"),
        ForeignKeyConstraint(
            ["address_location_id", "address_country_id"],
            ["locations.id", "locations.country_id"],
            name="fk_org_requests_location_country",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('PENDING','APPROVED','REJECTED','REVISION_REQUIRED','CANCELLED')",
            name="ck_org_requests_status",
        ),
        CheckConstraint(
            "status <> 'APPROVED' OR approved_organization_id IS NOT NULL",
            name="ck_org_requests_approved_target",
        ),
        Index(
            "uq_org_requests_active",
            "applicant_user_id",
            "organization_type_id",
            "address_country_id",
            "address_location_id",
            func.lower(func.btrim(organization_name)),
            unique=True,
            postgresql_nulls_not_distinct=True,
            postgresql_where=text("status IN ('PENDING','REVISION_REQUIRED')"),
        ),
        Index("ix_org_requests_status_submitted", "status", "submitted_at"),
    )
