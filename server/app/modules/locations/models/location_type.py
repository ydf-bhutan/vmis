import uuid
from datetime import datetime
from typing import TYPE_CHECKING, ClassVar

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.shared.catalog_limits import CATALOG_NAME_MAX_LENGTH

if TYPE_CHECKING:
    from app.modules.locations.models.country import Country
    from app.modules.locations.models.location import Location


class LocationType(Base):
    __tablename__ = "location_types"
    __mapper_args__: ClassVar[dict] = {"eager_defaults": True}  # type: ignore[misc]

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    country_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    category: Mapped[str] = mapped_column(String(30))
    level_order: Mapped[int] = mapped_column(SmallInteger)
    is_required: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    sort_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    country: Mapped["Country"] = relationship(back_populates="location_types")
    locations: Mapped[list["Location"]] = relationship(
        back_populates="location_type",
        foreign_keys="Location.location_type_id",
        passive_deletes="all",
    )

    __table_args__ = (
        UniqueConstraint("country_id", "code", name="uq_location_types_country_code"),
        UniqueConstraint("id", "country_id", name="uq_location_types_id_country"),
        CheckConstraint("code ~ '^[A-Z][A-Z0-9_]*$'", name="ck_location_types_code"),
        CheckConstraint("level_order > 0", name="ck_location_types_level"),
        CheckConstraint(
            "category IN ('ADMINISTRATIVE', 'ELECTORAL', 'URBAN', 'LOCALITY', 'OTHER')",
            name="ck_location_types_category",
        ),
        CheckConstraint("length(btrim(name)) > 0", name="ck_location_types_name"),
        Index("ix_location_types_country_level", "country_id", "level_order"),
        Index("ix_location_types_country_active", "country_id", "is_active"),
    )
