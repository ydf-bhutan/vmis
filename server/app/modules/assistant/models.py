import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    LargeBinary,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AssistantSettings(Base):
    __tablename__ = "assistant_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(default=1)
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(120))
    enabled: Mapped[bool] = mapped_column(default=False)
    updated_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint(
            "id = 1 AND version > 0", name="ck_assistant_settings_singleton"
        ),
        CheckConstraint(
            "provider IN ('openai','anthropic','gemini','ollama','compatible','openrouter','groq')",
            name="ck_assistant_settings_provider",
        ),
    )


class AssistantChatRateLimit(Base):
    __tablename__ = "assistant_chat_rate_limits"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    request_count: Mapped[int]
    __table_args__ = (
        CheckConstraint("request_count > 0", name="ck_assistant_chat_rate_count"),
    )


class AssistantCredential(Base):
    __tablename__ = "assistant_credentials"

    provider: Mapped[str] = mapped_column(String(32), primary_key=True)
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary)
    __table_args__ = (
        CheckConstraint(
            "provider IN ('openai','anthropic','gemini','compatible','openrouter','groq')",
            name="ck_assistant_credentials_provider",
        ),
    )


class AssistantProviderModel(Base):
    __tablename__ = "assistant_provider_models"

    provider: Mapped[str] = mapped_column(String(32), primary_key=True)
    model: Mapped[str] = mapped_column(String(120))
    __table_args__ = (
        CheckConstraint(
            "provider IN ('openai','anthropic','gemini','ollama','compatible','openrouter','groq')",
            name="ck_assistant_provider_models_provider",
        ),
    )


class AssistantNameProposal(Base):
    __tablename__ = "assistant_name_proposals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    target_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    original: Mapped[dict] = mapped_column(JSON)
    proposed: Mapped[dict] = mapped_column(JSON)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','applied','rejected')",
            name="ck_assistant_name_proposal_status",
        ),
    )
