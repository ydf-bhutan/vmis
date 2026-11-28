import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.users.models.enums import GenderCode

if TYPE_CHECKING:
    from app.modules.users.models.user import User


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str | None] = mapped_column(String(200))
    cid: Mapped[str | None] = mapped_column(String(11))
    nationality_country_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT")
    )
    cid_status: Mapped[str | None] = mapped_column(String(20))
    first_name: Mapped[str | None] = mapped_column(String(100))
    middle_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[GenderCode | None] = mapped_column(
        Enum(GenderCode, name="gender_code")
    )
    marital_status: Mapped[str | None] = mapped_column(String(30))
    phone: Mapped[str | None] = mapped_column(String(30))
    # Keep API/Python attribute names compatible with existing profile consumers.
    # The structured country/location pair is the canonical current address.
    address_text: Mapped[str | None] = mapped_column("current_address_details", Text)
    country_id: Mapped[uuid.UUID | None] = mapped_column(
        "current_country_id",
        ForeignKey("countries.id", ondelete="RESTRICT"),
        index=True,
    )
    bio: Mapped[str | None] = mapped_column(Text)
    profile_image_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "files.id", name="fk_user_profiles_avatar_file", ondelete="SET NULL"
        ),
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        "current_location_id",
        ForeignKey("locations.id", ondelete="RESTRICT"),
        index=True,
    )
    emergency_contact_name: Mapped[str | None] = mapped_column(String(150))
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(30))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship(back_populates="profile")

    __table_args__ = (
        Index("uq_user_profiles_cid", cid, unique=True),
        CheckConstraint(
            "((cid_status IS NULL AND cid IS NULL) OR (cid_status = 'HAS_CID' AND cid IS NOT NULL AND cid ~ '^[0-9]{11}$') OR (cid_status = 'NO_CID' AND cid IS NULL)) IS TRUE",
            name="ck_user_profile_cid_state",
        ),
        ForeignKeyConstraint(
            ["current_location_id", "current_country_id"],
            ["locations.id", "locations.country_id"],
            name="fk_user_profiles_location_country",
            ondelete="RESTRICT",
        ),
    )
