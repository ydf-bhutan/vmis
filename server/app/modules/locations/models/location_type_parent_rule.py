import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LocationTypeParentRule(Base):
    __tablename__ = "location_type_parent_rules"

    parent_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("location_types.id", ondelete="RESTRICT"), primary_key=True
    )
    child_type_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("location_types.id", ondelete="RESTRICT"),
        primary_key=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "parent_type_id <> child_type_id", name="ck_location_rules_distinct"
        ),
    )
