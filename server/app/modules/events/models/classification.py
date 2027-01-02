import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.events.models.event import Event

if TYPE_CHECKING:
    from app.modules.focus_areas.models.focus_area import FocusArea
    from app.modules.gnh_pillars.models.gnh_pillar import GnhPillar
    from app.modules.sdgs.models.sdg import Sdg
    from app.modules.skills.models.skill import Skill


class EventRequiredSkill(Base):
    __tablename__ = "event_required_skills"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    is_required: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )
    event: Mapped[Event] = relationship(back_populates="skill_links")
    skill: Mapped["Skill"] = relationship()


class EventFocusArea(Base):
    __tablename__ = "event_focus_areas"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    focus_area_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("focus_areas.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="focus_area_links")
    focus_area: Mapped["FocusArea"] = relationship()


class EventSdg(Base):
    __tablename__ = "event_sdgs"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    sdg_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("sdgs.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="sdg_links")
    sdg: Mapped["Sdg"] = relationship()


class EventGnhPillar(Base):
    __tablename__ = "event_gnh_pillars"
    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"), primary_key=True
    )
    gnh_pillar_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("gnh_pillars.id", ondelete="RESTRICT"), primary_key=True, index=True
    )
    event: Mapped[Event] = relationship(back_populates="gnh_pillar_links")
    gnh_pillar: Mapped["GnhPillar"] = relationship()
