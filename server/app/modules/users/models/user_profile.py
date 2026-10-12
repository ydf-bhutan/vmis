import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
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
from app.modules.qualifications.models.qualification import Qualification
from app.modules.users.models.enums import GenderCode

if TYPE_CHECKING:
    from app.modules.users.models.user import User

if TYPE_CHECKING:
    from app.modules.users.models.user import User


class UserProfile(Base):
    __tablename__ = "user_profiles"

    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    full_name: Mapped[str | None] = mapped_column(String(200))
    cid: Mapped[str | None] = mapped_column(String(11))
    first_name: Mapped[str | None] = mapped_column(String(100))
    middle_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    gender: Mapped[GenderCode | None] = mapped_column(
        Enum(GenderCode, name="gender_code")
    )
    marital_status: Mapped[str | None] = mapped_column(String(30))
    phone: Mapped[str | None] = mapped_column(String(30))
    _legacy_qualification: Mapped[str | None] = mapped_column(
        "qualification", String(255)
    )
    qualification_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("qualifications.id", ondelete="RESTRICT"), index=True
    )
    qualification_record: Mapped[Qualification | None] = relationship(
        lazy="selectin", foreign_keys=[qualification_id]
    )
    address_text: Mapped[str | None] = mapped_column(Text)
    country_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("countries.id", ondelete="RESTRICT"), index=True
    )
    country: Mapped[str | None] = mapped_column(String(100))
    volunteer_term: Mapped[str | None] = mapped_column(String(100))
    organization: Mapped[str | None] = mapped_column(String(200))
    dzongkhag: Mapped[str | None] = mapped_column(String(100))
    gewog: Mapped[str | None] = mapped_column(String(100))
    village: Mapped[str | None] = mapped_column(String(150))
    bio: Mapped[str | None] = mapped_column(Text)
    profile_image_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "files.id", name="fk_user_profiles_avatar_file", ondelete="SET NULL"
        ),
        index=True,
    )
    location_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), index=True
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

    @property
    def qualification(self) -> str | None:
        record = self.__dict__.get("qualification_record")
        return record.name if record else self._legacy_qualification

    @qualification.setter
    def qualification(self, value: str | None) -> None:
        self._legacy_qualification = value

    __table_args__ = (
        Index("uq_user_profiles_cid", cid, unique=True),
        ForeignKeyConstraint(
            ["location_id", "country_id"],
            ["locations.id", "locations.country_id"],
            name="fk_user_profiles_location_country",
            ondelete="RESTRICT",
        ),
    )
