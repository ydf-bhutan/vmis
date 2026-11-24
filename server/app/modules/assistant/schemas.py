from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator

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


class ConversationRead(BaseModel):
    id: UUID
    title: str
    updated_at: datetime


class ConversationPage(BaseModel):
    items: list[ConversationRead]
    next_cursor: str | None = None


SavedProposalStatus = Literal["pending", "applied", "rejected", "expired"]
SavedTurnStatus = Literal["complete", "interrupted", "responding", "restricted"]


class SavedProposal(BaseModel):
    proposal_id: UUID
    username: str
    current_name: str
    proposed_name: str
    expires_at: datetime
    status: SavedProposalStatus


class SavedTurn(BaseModel):
    id: UUID
    prompt: str
    answer: str | None
    status: SavedTurnStatus
    proposal: SavedProposal | None = None


class TurnPage(BaseModel):
    items: list[SavedTurn]
    next_before: int | None = None


class ProposedName(Input):
    first_name: str = Field(min_length=1, max_length=100)
    middle_name: str | None = Field(default=None, max_length=100)
    last_name: str | None = Field(default=None, max_length=100)

    @field_validator("first_name")
    @classmethod
    def first_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("First name is required")
        return value.strip()

    @field_validator("middle_name", "last_name", mode="before")
    @classmethod
    def optional_names(cls, value):
        return value.strip() or None if isinstance(value, str) else value
