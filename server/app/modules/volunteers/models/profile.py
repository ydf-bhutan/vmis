import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.volunteer_terms.models.volunteer_term import VolunteerTerm
from app.shared.workflow_models import IdentityTimestamps


class VolunteerProfile(IdentityTimestamps, Base):
    __tablename__ = "volunteer_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    skills: Mapped[list[str]] = mapped_column(JSONB, default=list)
    interests: Mapped[list[str]] = mapped_column(JSONB, default=list)
    education_details: Mapped[str | None] = mapped_column(Text)
    motivation: Mapped[str | None] = mapped_column(Text)
    _legacy_volunteer_term: Mapped[str | None] = mapped_column(
        "volunteer_term", String(150)
    )
    volunteer_term_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("volunteer_terms.id", ondelete="RESTRICT"), index=True
    )

    term: Mapped[VolunteerTerm | None] = relationship(lazy="selectin")

    @property
    def volunteer_term(self) -> str | None:
        term = self.__dict__.get("term")
        return term.name if term else self._legacy_volunteer_term

    @volunteer_term.setter
    def volunteer_term(self, value: str | None) -> None:
        self._legacy_volunteer_term = value
