import uuid

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.shared.workflow_models import IdentityTimestamps


class NotificationPreference(IdentityTimestamps, Base):
    __tablename__ = "notification_preferences"
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    category: Mapped[str] = mapped_column(String(30))
    in_app: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    email: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    __table_args__ = (
        UniqueConstraint("user_id", "category", name="uq_notification_preference"),
        CheckConstraint(
            "category IN ('WORKFLOW','EVENT','RECOGNITION')",
            name="ck_notification_preference_category",
        ),
    )
