import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.modules.badge_rules.constants import AwardMethod, Measurement, Recipient
from app.modules.badge_rules.models.recognition_level import RecognitionLevel
from app.shared.workflow_models import IdentityTimestamps


class RecognitionRule(IdentityTimestamps, Base):
    __tablename__ = "recognition_rules"
    recognition_level_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("recognition_levels.id", ondelete="RESTRICT"), unique=True
    )
    level: Mapped[RecognitionLevel] = relationship()
    eligible_user_type: Mapped[Recipient] = mapped_column(String(20))
    measurement_type: Mapped[Measurement] = mapped_column(String(50))
    threshold_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 2))
    award_method: Mapped[AwardMethod] = mapped_column(String(20))
    award_certificate_when_earned: Mapped[bool] = mapped_column(
        default=False, server_default=text("false")
    )
    effective_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(default=True, server_default=text("true"))
    __table_args__ = (
        CheckConstraint(
            "eligible_user_type IN ('VOLUNTEER','COORDINATOR','BOTH')",
            name="ck_recognition_rules_recipient",
        ),
        CheckConstraint(
            "measurement_type IN ('VERIFIED_VOLUNTEER_HOURS','COORDINATOR_SERVICE_YEARS','VERIFIED_ACHIEVEMENT')",
            name="ck_recognition_rules_measurement",
        ),
        CheckConstraint(
            "award_method IN ('AUTOMATIC','MANUAL')", name="ck_recognition_rules_award"
        ),
        CheckConstraint(
            "expires_at IS NULL OR expires_at > effective_at",
            name="ck_recognition_rules_dates",
        ),
        CheckConstraint(
            "(measurement_type = 'VERIFIED_ACHIEVEMENT' AND threshold_value IS NULL AND award_method = 'MANUAL') OR (measurement_type <> 'VERIFIED_ACHIEVEMENT' AND threshold_value > 0 AND threshold_value IS NOT NULL)",
            name="ck_recognition_rules_threshold",
        ),
        CheckConstraint(
            "(measurement_type <> 'COORDINATOR_SERVICE_YEARS' OR eligible_user_type IN ('COORDINATOR','BOTH')) AND (measurement_type <> 'VERIFIED_VOLUNTEER_HOURS' OR eligible_user_type IN ('VOLUNTEER','BOTH'))",
            name="ck_recognition_rules_compatibility",
        ),
    )
