import uuid

from sqlalchemy import (
    CheckConstraint,
    Identity,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)


class Sdg(Base):
    __tablename__ = "sdgs"
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    goal_number: Mapped[int] = mapped_column(Integer, Identity())
    name: Mapped[str] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))

    __table_args__ = (
        CheckConstraint("goal_number > 0", name="ck_sdgs_goal_number"),
        CheckConstraint("length(btrim(name)) > 0", name="ck_sdgs_name"),
        CheckConstraint(
            f"description IS NULL OR length(description) <= {CATALOG_DESCRIPTION_MAX_LENGTH}",
            name="ck_sdgs_description",
        ),
        UniqueConstraint("goal_number", name="uq_sdgs_goal_number"),
        Index("uq_sdgs_name_lower", text("lower(btrim(name))"), unique=True),
    )
