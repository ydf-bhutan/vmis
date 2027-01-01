import uuid
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING, ClassVar

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.shared.catalog_limits import CATALOG_NAME_MAX_LENGTH

if TYPE_CHECKING:
    from app.modules.locations.models.location_type import LocationType


class Location(Base):
    __tablename__ = "locations"
    __mapper_args__: ClassVar[dict] = {"eager_defaults": True}  # type: ignore[misc]

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    location_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("location_types.id", name="fk_locations_type", ondelete="RESTRICT"),
        index=True,
    )
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("locations.id", name="fk_locations_parent", ondelete="RESTRICT"),
        index=True,
    )
    name: Mapped[str] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    local_name: Mapped[str | None] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    latitude: Mapped[Decimal | None] = mapped_column(Numeric(9, 6))
    longitude: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    sort_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(
        default=True, server_default=text("true"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    location_type: Mapped["LocationType"] = relationship(
        back_populates="locations", foreign_keys=[location_type_id]
    )
    parent: Mapped["Location | None"] = relationship(
        back_populates="children", remote_side=[id], foreign_keys=[parent_id]
    )
    children: Mapped[list["Location"]] = relationship(
        back_populates="parent", foreign_keys=[parent_id], passive_deletes="all"
    )

    __table_args__ = (
        CheckConstraint(
            "parent_id IS NULL OR parent_id <> id", name="ck_locations_not_self"
        ),
        CheckConstraint("latitude BETWEEN -90 AND 90", name="ck_locations_latitude"),
        CheckConstraint(
            "longitude BETWEEN -180 AND 180", name="ck_locations_longitude"
        ),
        CheckConstraint("length(btrim(name)) > 0", name="ck_locations_name"),
        Index("ix_locations_parent_active", "parent_id", "is_active"),
        Index("ix_locations_name_lower", func.lower(name)),
        Index(
            "uq_locations_root_name",
            "location_type_id",
            func.lower(func.btrim(name)),
            unique=True,
            postgresql_where=text("parent_id IS NULL"),
        ),
        Index(
            "uq_locations_sibling_name",
            "parent_id",
            "location_type_id",
            func.lower(func.btrim(name)),
            unique=True,
            postgresql_where=text("parent_id IS NOT NULL"),
        ),
    )
