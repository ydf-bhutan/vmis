import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)
from app.shared.workflow_models import IdentityTimestamps


class RecognitionLevel(IdentityTimestamps, Base):
    __tablename__ = "recognition_levels"
    code: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    description: Mapped[str | None] = mapped_column(Text)
    badge_file_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("files.id", ondelete="RESTRICT"), unique=True
    )
    display_order: Mapped[int] = mapped_column(default=0, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_recognition_levels_name"),
        CheckConstraint(
            f"description IS NULL OR length(description) <= {CATALOG_DESCRIPTION_MAX_LENGTH}",
            name="ck_recognition_levels_description",
        ),
        CheckConstraint("display_order >= 0", name="ck_recognition_levels_order"),
        Index(
            "uq_recognition_levels_name_lower",
            func.lower(func.btrim(name)),
            unique=True,
        ),
    )
