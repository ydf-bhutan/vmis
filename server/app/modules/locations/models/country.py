import uuid
from datetime import datetime
from typing import TYPE_CHECKING, ClassVar

from sqlalchemy import CheckConstraint, DateTime, String, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.shared.catalog_limits import CATALOG_NAME_MAX_LENGTH

if TYPE_CHECKING:
    from app.modules.locations.models.location import Location
    from app.modules.locations.models.location_type import LocationType


class Country(Base):
    __tablename__ = "countries"
    __mapper_args__: ClassVar[dict] = {"eager_defaults": True}  # type: ignore[misc]

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    iso2: Mapped[str] = mapped_column(String(2), unique=True)
    iso3: Mapped[str] = mapped_column(String(3), unique=True)
    numeric_code: Mapped[str | None] = mapped_column(String(3))
    name: Mapped[str] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    official_name: Mapped[str | None] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    structured_locations_enabled: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    location_types: Mapped[list["LocationType"]] = relationship(
        back_populates="country", passive_deletes="all"
    )
    locations: Mapped[list["Location"]] = relationship(
        back_populates="country", passive_deletes="all"
    )

    __table_args__ = (
        CheckConstraint("iso2 ~ '^[A-Z]{2}$'", name="ck_countries_iso2"),
        CheckConstraint("iso3 ~ '^[A-Z]{3}$'", name="ck_countries_iso3"),
        CheckConstraint(
            "numeric_code IS NULL OR numeric_code ~ '^[0-9]{3}$'",
            name="ck_countries_numeric",
        ),
        CheckConstraint("length(btrim(name)) > 0", name="ck_countries_name"),
    )
