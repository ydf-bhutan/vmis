from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    StrictBool,
    field_validator,
    model_validator,
)

from app.modules.assistant.actions.schemas import ActionRead
from app.modules.assistant.services.capability_access import Capability
from app.modules.reports.schemas.assistant import ReportContext
from app.shared.workflow_schemas import Input

Provider = Literal[
    "openai",
    "anthropic",
    "gemini",
    "ollama",
    "compatible",
    "openrouter",
    "groq",
]


class AssistantSettingsBase(Input):
    version: int = Field(ge=0)
    provider: Provider
    model: str = Field(
        min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]*$"
    )
    enabled: bool


class AssistantSettingsUpdate(AssistantSettingsBase):
    daily_request_limit: int | None = Field(default=None, ge=1, le=10000, strict=True)
    monthly_budget_cents: int | None = Field(
        default=None, ge=0, le=100_000_000, strict=True
    )
    capabilities: dict[Capability, StrictBool] = Field(default_factory=dict)
    api_key: SecretStr | None = Field(default=None, min_length=1, max_length=2048)
    clear_api_key: bool = False
    edit_provider: Provider | None = None
    edit_model: str | None = Field(
        default=None,
        min_length=1,
        max_length=120,
        pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]*$",
    )
    activate: bool = True

    @model_validator(mode="after")
    def validate_key(self):
        if self.api_key is not None:
            key = self.api_key.get_secret_value()
            if (
                not key.strip()
                or key != key.strip()
                or any(ord(c) < 33 or ord(c) > 126 for c in key)
            ):
                raise ValueError(
                    "API key must contain only visible ASCII characters without spaces"
                )
        if self.api_key is not None and self.clear_api_key:
            raise ValueError("Provide a new API key or remove it, not both")
        if (self.edit_provider or self.provider) == "ollama" and (
            self.api_key is not None or self.clear_api_key
        ):
            raise ValueError("Ollama does not use an API key")
        return self


class ProviderSettingsRead(Input):
    provider: Provider
    model: str | None
    api_key_configured: bool
    api_key_saved: bool


class AssistantSettingsRead(AssistantSettingsBase):
    daily_request_limit: int | None = None
    monthly_budget_cents: int | None = None
    monthly_committed_micros: int = 0
    monthly_resets_at: datetime
    daily_requests_used: int
    daily_resets_at: datetime
    capabilities: dict[Capability, bool]
    configured: bool
    api_key_configured: bool = False
    api_key_saved: bool = False
    updated_at: datetime | None = None
    providers: list[ProviderSettingsRead] = Field(default_factory=list)


class ChatMessage(Input):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)

    @field_validator("content")
    @classmethod
    def non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message cannot be empty")
        return value


class ChatRequest(Input):
    messages: list[ChatMessage] = Field(min_length=1, max_length=30)
    session_id: UUID | None = None
    request_id: UUID | None = None

    @model_validator(mode="after")
    def validate_conversation(self):
        if self.messages[-1].role != "user":
            raise ValueError("The final message must be from the user")
        if sum(len(message.content) for message in self.messages) > 48000:
            raise ValueError("Conversation is too long")
        return self


class PersistentChatRequest(Input):
    conversation_id: UUID
    turn_id: UUID
    create: bool = False
    content: str = Field(min_length=1, max_length=2000, pattern=r"^[^\x00]*$")
    report_context: ReportContext | None = None
    # The dashboard page Vimo was opened from; only recognised shapes are used.
    page_path: str | None = Field(
        default=None, max_length=200, pattern=r"^/dashboard(?:/[\w-]+)*/?$"
    )


class ConversationRead(BaseModel):
    id: UUID
    title: str
    updated_at: datetime


class ConversationRename(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=120, pattern=r"^[^\x00]*$")


class ConversationCompact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID


class ConversationCompacted(BaseModel):
    # False when the chat is still too short to summarize.
    compacted: bool
    # Some older turns are left because time ran out or a later step failed.
    remaining: bool = False


class ConversationPage(BaseModel):
    items: list[ConversationRead]
    next_cursor: str | None = None


SavedTurnStatus = Literal["complete", "interrupted", "responding", "restricted"]
ContextChange = Literal["compacting", "compacted", "cleared"]


class SavedTurn(BaseModel):
    id: UUID
    prompt: str
    answer: str | None
    status: SavedTurnStatus
    submitted_at: datetime | None = None
    answered_at: datetime | None = None
    actions: list[ActionRead] = Field(default_factory=list)
    # What happened to Vimo's memory of the chat after this turn.
    context_change: ContextChange | None = None


class TurnPage(BaseModel):
    items: list[SavedTurn]
    next_before: int | None = None
