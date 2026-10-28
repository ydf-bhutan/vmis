from sqlalchemy import CheckConstraint, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.catalog_limits import (
    CATALOG_DESCRIPTION_MAX_LENGTH,
    CATALOG_NAME_MAX_LENGTH,
)
from app.shared.workflow_models import IdentityTimestamps


class Qualification(IdentityTimestamps, Base):
    __tablename__ = "qualifications"
    name: Mapped[str] = mapped_column(String(CATALOG_NAME_MAX_LENGTH))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    __table_args__ = (
        CheckConstraint(
            f"description IS NULL OR length(description) <= {CATALOG_DESCRIPTION_MAX_LENGTH}",
            name="ck_qualifications_description",
        ),
        CheckConstraint("length(btrim(name)) > 0", name="ck_qualifications_name"),
        Index(
            "uq_qualifications_name_lower", func.lower(func.btrim(name)), unique=True
        ),
    )
