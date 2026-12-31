import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.events.models.event import Event

if TYPE_CHECKING:
    from app.modules.locations.models.location import Location
    from app.modules.organizations.models.organization import Organization
    from app.modules.users.models.user import User


class EventAudienceUser(Base):
    __tablename__ = "event_audience_users"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    user: Mapped["User"] = relationship()


class EventOrganization(Base):
    __tablename__ = "event_organizations"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    organization_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizations.id", ondelete="RESTRICT"),
        primary_key=True,
        index=True,
    )
    event: Mapped[Event] = relationship(back_populates="organization_links")
    organization: Mapped["Organization"] = relationship()


class EventDzongkhag(Base):
    __tablename__ = "event_dzongkhags"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    dzongkhag_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("locations.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="dzongkhag_links")
    dzongkhag: Mapped["Location"] = relationship()
