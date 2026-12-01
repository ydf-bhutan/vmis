import uuid
from datetime import date, datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AssistantConversation(Base):
    __tablename__ = "assistant_conversations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(120))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_turn: Mapped[int] = mapped_column(default=0)
    active_turn_id: Mapped[uuid.UUID | None]
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str | None] = mapped_column(Text)
    summarized_through: Mapped[int] = mapped_column(default=0)
    compaction_retry_after: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        Index(
            "ix_assistant_conversations_owner_updated", "owner_id", "updated_at", "id"
        ),
    )


class AssistantConversationTurn(Base):
    __tablename__ = "assistant_conversation_turns"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assistant_conversations.id", ondelete="CASCADE"), primary_key=True
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    position: Mapped[int]
    prompt: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    evidence: Mapped[dict | None] = mapped_column(JSON)
    proposal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assistant_name_proposals.id", ondelete="SET NULL"), index=True
    )

    __table_args__ = (
        UniqueConstraint(
            "conversation_id", "position", name="uq_assistant_turn_position"
        ),
    )


class AssistantSettings(Base):
    __tablename__ = "assistant_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[int] = mapped_column(default=1)
    provider: Mapped[str] = mapped_column(String(32))
    model: Mapped[str] = mapped_column(String(120))
    enabled: Mapped[bool] = mapped_column(default=False)
    daily_request_limit: Mapped[int | None]
    monthly_budget_cents: Mapped[int | None]
    disabled_capabilities: Mapped[list[str]] = mapped_column(
        JSON, default=list, server_default="[]"
    )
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


class AssistantDailyUsage(Base):
    __tablename__ = "assistant_daily_usage"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    requests: Mapped[int]


class AssistantOperation(Base):
    __tablename__ = "assistant_operations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    operation: Mapped[str] = mapped_column(String(24), primary_key=True)
    request_id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    accepted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished: Mapped[bool] = mapped_column(default=False)


class AssistantMonthlySpend(Base):
    __tablename__ = "assistant_monthly_spend"

    month: Mapped[date] = mapped_column(Date, primary_key=True)
    committed_micros: Mapped[int] = mapped_column(BigInteger)


class AssistantSpendReservation(Base):
    __tablename__ = "assistant_spend_reservations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True)
    month: Mapped[date] = mapped_column(
        ForeignKey("assistant_monthly_spend.month"), index=True
    )
    reserved_micros: Mapped[int] = mapped_column(BigInteger)
    settled_micros: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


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
