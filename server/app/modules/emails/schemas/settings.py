import uuid
from datetime import datetime
from typing import Literal

from pydantic import EmailStr, Field, SecretStr, field_validator

from app.modules.emails.schemas.context import EmailInput
from app.modules.emails.schemas.job import JobStatus

PasswordSource = Literal["environment", "saved", "none", "unavailable"]


class EmailOptions(EmailInput):
    email_enabled: bool
    email_smtp_host: str = Field(min_length=1, max_length=253)
    email_smtp_port: int = Field(ge=1, le=65535)
    email_smtp_security: Literal["STARTTLS", "TLS"]
    email_smtp_auth: Literal["PASSWORD", "IP_RELAY"]
    email_smtp_username: EmailStr | None
    email_from_address: EmailStr | None
    email_from_name: str = Field(min_length=1, max_length=100)
    email_reply_to_address: EmailStr | None
    email_rate_per_minute: int = Field(ge=1, le=1000)
    email_daily_limit: int = Field(ge=1, le=100000)
    email_critical_rate_reserve: int = Field(ge=0, le=999)
    email_critical_daily_reserve: int = Field(ge=0, le=99999)
    notification_max_inflight: int = Field(ge=1, le=1000)
    email_critical_inflight_reserve: int = Field(ge=0, le=999)
    email_smtp_timeout_seconds: int = Field(ge=5, le=120)
    email_job_lease_seconds: int = Field(ge=30, le=900)
    email_max_attempts: int = Field(ge=1, le=10)
    email_retry_base_seconds: int = Field(ge=1, le=3600)
    email_retry_max_seconds: int = Field(ge=30, le=86400)
    email_verification_ttl_seconds: int = Field(ge=60, le=600)

    @field_validator("email_from_name")
    @classmethod
    def safe_name(cls, value: str) -> str:
        value = value.strip()
        if not value or any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Enter a sender name without control characters")
        return value


class EmailSettingsUpdate(EmailOptions):
    version: int = Field(ge=0)
    smtp_password: SecretStr | None = Field(default=None, max_length=512, min_length=1)
    use_environment_password: bool = False


class EmailSettingsRead(EmailOptions):
    version: int
    updated_at: datetime | None
    source: Literal["environment", "saved"]
    password_source: PasswordSource
    can_store_password: bool
    allowed_smtp_hosts: list[str]


class EmailSettingsVersion(EmailInput):
    version: int = Field(ge=0)


class EmailQuotaWindow(EmailInput):
    window: Literal["minute", "day"]
    limit: int
    reserved: int
    used: int
    critical_used: int


class EmailPauseStatus(EmailInput):
    reason: str
    problem: str
    retry_at: datetime


class TestEmailRead(EmailInput):
    __test__ = False
    id: uuid.UUID
    recipient_email: str
    status: JobStatus
    problem: str | None


class EmailQuotaRead(EmailInput):
    enabled: bool
    windows: list[EmailQuotaWindow]
    counts: dict[str, int]
    oldest_ready_critical_at: datetime | None
    last_accepted_at: datetime | None
    pause: EmailPauseStatus | None
