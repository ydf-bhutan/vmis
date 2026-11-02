import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps

from .details import OrganizationDetails, detail_constraints


class Organization(OrganizationDetails, IdentityTimestamps, Base):
    __tablename__ = "organizations"
    organization_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organization_types.id", ondelete="RESTRICT")
    )
    name: Mapped[str] = mapped_column(String(255))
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
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    status: Mapped[str] = mapped_column(
        String(20), default="ACTIVE", server_default="ACTIVE"
    )
    created_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        *detail_constraints("organizations"),
        ForeignKeyConstraint(
            ["address_location_id", "address_country_id"],
            ["locations.id", "locations.country_id"],
            name="fk_organizations_location_country",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "status IN ('ACTIVE','SUSPENDED','ARCHIVED')",
            name="ck_organizations_status",
        ),
        CheckConstraint("length(btrim(name)) > 0", name="ck_organizations_name"),
        CheckConstraint(
            "latitude BETWEEN -90 AND 90", name="ck_organizations_latitude"
        ),
        CheckConstraint(
            "longitude BETWEEN -180 AND 180", name="ck_organizations_longitude"
        ),
        Index(
            "uq_organizations_identity",
            "organization_type_id",
            "address_country_id",
            "address_location_id",
            func.lower(func.btrim(name)),
            unique=True,
            postgresql_nulls_not_distinct=True,
        ),
        Index(
            "uq_organizations_registration",
            func.lower(func.btrim(registration_number)),
            unique=True,
            postgresql_where=text("registration_number IS NOT NULL"),
        ),
        Index(
            "ix_organizations_status_location_type",
            "status",
            "address_location_id",
            "organization_type_id",
        ),
    )
