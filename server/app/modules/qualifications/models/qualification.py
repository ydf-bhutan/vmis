from sqlalchemy import CheckConstraint, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class Qualification(IdentityTimestamps, Base):
    __tablename__ = "qualifications"
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    __table_args__ = (
        CheckConstraint("length(btrim(name)) > 0", name="ck_qualifications_name"),
        Index(
            "uq_qualifications_name_lower", func.lower(func.btrim(name)), unique=True
        ),
    )
