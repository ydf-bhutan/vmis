import ipaddress
import re
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from cryptography.fernet import Fernet
from pydantic import (
    AliasChoices,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.rate_limit_policies import DEFAULT_ENFORCED, Budget, PolicyID


class VimoModelPrice(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_input_tokens: int = Field(ge=1, le=10_000_000, strict=True)
    max_output_tokens: int = Field(ge=2048, le=10_000_000, strict=True)
    # USD micros per million tokens, rounded up to a whole micro per call.
    input_micros_per_million: int = Field(gt=0, le=1_000_000_000, strict=True)
    output_micros_per_million: int = Field(gt=0, le=1_000_000_000, strict=True)


def is_production_origin(value: str) -> bool:
    try:
        url = urlsplit(value)
        hostname = url.hostname
        port = url.port
    except ValueError:
        return False
    if (
        url.scheme != "https"
        or not hostname
        or url.username is not None
        or url.password is not None
        or url.path
        or url.query
        or url.fragment
        or any(char in value for char in "?#\\")
        or (port is not None and port == 0)
        or any(char.isspace() for char in value)
    ):
        return False
    try:
        address = ipaddress.ip_address(hostname)
        return (
            address.is_global and not address.is_multicast and not address.is_reserved
        )
    except ValueError:
        hostname = hostname.rstrip(".")
        labels = hostname.split(".")
        return (
            len(labels) > 1
            and not hostname.endswith((".localhost", ".local"))
            and not labels[-1].isdigit()
            and all(
                re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                for label in labels
            )
        )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        populate_by_name=True,
        hide_input_in_errors=True,
    )

    database_url: str
    app_env: Literal["development", "test", "production"] = "development"
    jwt_secret_key: str = Field(min_length=32)
    mfa_encryption_keys: SecretStr | None = Field(default=None, repr=False)
    jwt_issuer: str = "vmis-api"
    access_token_minutes: int = Field(default=15, ge=1, le=60)
    refresh_token_days: int = Field(default=7, ge=1, le=30)
    refresh_cookie_secure: bool = True
    turnstile_secret_key: SecretStr | None = Field(default=None, repr=False)
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]
    admin_email: EmailStr | None = None
    admin_username: str | None = None
    admin_password: str | None = None
    admin_first_name: str | None = None
    admin_last_name: str | None = None
    frontend_url: str = Field(
        default="http://localhost:3000",
        validation_alias=AliasChoices("FRONTEND_URL", "ACCOUNT_SETUP_URL"),
    )
    certificate_signing_private_key_pem: SecretStr | None = Field(
        default=None, repr=False
    )
    certificate_signing_private_key_passphrase: SecretStr | None = Field(
        default=None, repr=False
    )
    certificate_signing_trusted_public_keys_pem: list[str] = Field(
        default_factory=list, repr=False
    )
    # Keys the HMAC that lets authorised managers match a CID to a certificate.
    # When unset, the JWT secret is used so hashes stored before this setting
    # existed keep matching.
    certificate_cid_hash_key: SecretStr | None = Field(default=None, repr=False)
    account_action_token_hours: int = Field(default=24, ge=1, le=168)

    # Provider credentials and custom endpoints are deployment configuration,
    # never returned by the assistant settings API.
    vimo_openai_api_key: SecretStr | None = Field(default=None, repr=False)
    vimo_credential_encryption_key: SecretStr | None = Field(
        default=None, repr=False, min_length=32
    )
    vimo_anthropic_api_key: SecretStr | None = Field(default=None, repr=False)
    vimo_gemini_api_key: SecretStr | None = Field(default=None, repr=False)
    vimo_compatible_api_key: SecretStr | None = Field(default=None, repr=False)
    vimo_compatible_base_url: str | None = None
    vimo_ollama_base_url: str = "http://127.0.0.1:11434"
    vimo_guidance_private_network: bool = False
    vimo_qdrant_url: str = "http://127.0.0.1:6333"
    vimo_qdrant_api_key: SecretStr | None = Field(default=None, repr=False)
    langfuse_enabled: bool = False
    langfuse_public_key: SecretStr | None = Field(default=None, repr=False)
    langfuse_secret_key: SecretStr | None = Field(default=None, repr=False)
    langfuse_base_url: str = "https://cloud.langfuse.com"
    vimo_chat_requests_per_minute: int = Field(default=20, ge=1, le=500)
    vimo_openai_model_prices: dict[str, VimoModelPrice] = Field(default_factory=dict)
    vimo_max_active_streams: int = Field(default=50, ge=1, le=10000)
    vimo_redis_max_connections: int = Field(default=50, ge=1, le=10000)
    vimo_stream_namespace: str = Field(default="vmis", pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    vimo_http_max_connections: int = Field(default=100, ge=1, le=10000)
    vimo_http_max_keepalive_connections: int = Field(default=20, ge=0, le=10000)

    onboarding_consent_policy: Literal["ALL", "UNDER_AGE", "NONE"] = "ALL"
    onboarding_consent_age_threshold: int = Field(default=18, ge=1, le=100)
    organization_membership_requires_verification: bool = True
    onboarding_review_destination: Literal["COORDINATOR", "ADMIN"] = "COORDINATOR"
    onboarding_allow_public_registration: bool = True
    onboarding_allow_independent_volunteers: bool = False
    onboarding_consent_fallback: Literal["ADMIN", "ADMIN_AND_AREA"] = "ADMIN"
    onboarding_area_can_review_organizations: bool = False
    onboarding_require_verified_email_for_applications: bool = True
    onboarding_allow_manual_coordinator_assignment: bool = False
    email_verification_ttl_seconds: int = Field(default=600, ge=60, le=86400)
    email_verification_debug_tokens: bool = False

    email_enabled: bool = False
    notifications_enabled: bool = True
    notifications_worker_in_app: bool = True
    notifications_poll_seconds: float = Field(2, ge=0.5, le=60)
    notifications_reconcile_health_seconds: int = Field(300, ge=60, le=3600)
    notification_batch_size: int = Field(100, ge=1, le=500)
    notification_publish_lease_seconds: int = Field(120, ge=30, le=1800)
    notification_max_inflight: int = Field(32, ge=1, le=1000)
    email_critical_inflight_reserve: int = Field(default=4, ge=0, le=999)
    notification_retention_days: int = Field(180, ge=7, le=3650)
    notification_max_streams_per_user: int = Field(5, ge=1, le=20)
    notification_max_streams: int = Field(1000, ge=1, le=5000)
    redis_url: SecretStr = SecretStr("redis://127.0.0.1:6379/0")
    rate_limit_redis_url: SecretStr | None = Field(default=None, repr=False)
    rate_limit_hmac_key: SecretStr | None = Field(
        default=None, repr=False, min_length=32
    )
    rate_limit_enforce: frozenset[PolicyID] = DEFAULT_ENFORCED
    rate_limit_budgets: dict[PolicyID, Budget] = Field(default_factory=dict)
    rate_limit_max_connections: int = Field(16, ge=1, le=128)
    rate_limit_timeout_ms: int = Field(90, ge=20, le=500)
    forwarded_allow_ips: str = "127.0.0.1,::1"
    read_cache_enabled: bool = True
    notification_namespace: str = Field("vmis", pattern=r"^[a-zA-Z0-9_-]{1,40}$")
    celery_worker_concurrency: int = Field(2, ge=1, le=32)
    db_pool_size: int = Field(5, ge=1, le=100)
    db_max_overflow: int = Field(5, ge=0, le=100)
    email_worker_in_app: bool = True
    email_settings_encryption_keys: SecretStr | None = Field(default=None, repr=False)
    email_smtp_auth: Literal["PASSWORD", "IP_RELAY"] = "PASSWORD"
    email_smtp_host: str = Field(
        default="smtp.gmail.com",
        validation_alias=AliasChoices("EMAIL_SMTP_HOST", "SMTP_HOST"),
    )
    email_smtp_port: int = Field(
        default=587,
        ge=1,
        le=65535,
        validation_alias=AliasChoices("EMAIL_SMTP_PORT", "SMTP_PORT"),
    )
    email_smtp_security: Literal["STARTTLS", "TLS"] = "STARTTLS"
    email_smtp_username: EmailStr | None = Field(
        default=None,
        validation_alias=AliasChoices("EMAIL_SMTP_USERNAME", "SMTP_USERNAME"),
    )
    email_smtp_password: SecretStr | None = Field(
        default=None,
        repr=False,
        validation_alias=AliasChoices("EMAIL_SMTP_PASSWORD", "SMTP_PASSWORD"),
    )
    email_from_address: EmailStr | None = Field(
        default=None,
        validation_alias=AliasChoices("EMAIL_FROM_ADDRESS", "FROM_EMAIL", "EMAIL_FROM"),
    )
    email_from_name: str = Field(default="VMIS", min_length=1, max_length=100)
    email_reply_to_address: EmailStr | None = "info@bhutanyouth.org"
    email_smtp_timeout_seconds: int = Field(default=30, ge=5, le=120)
    email_worker_concurrency: int = Field(default=2, ge=1, le=32)
    email_worker_poll_seconds: float = Field(default=2, ge=0.1, le=60)
    email_worker_batch_size: int = Field(default=50, ge=1, le=500)
    email_job_lease_seconds: int = Field(default=120, ge=30, le=900)
    email_max_attempts: int = Field(default=10, ge=1, le=10)
    email_retry_base_seconds: int = Field(default=30, ge=1, le=3600)
    email_retry_max_seconds: int = Field(default=3600, ge=30, le=86400)
    email_rate_per_minute: int = Field(default=20, ge=1, le=1000)
    email_daily_limit: int = Field(default=400, ge=1, le=100000)
    review_email_delay_seconds: int = Field(default=600, ge=0, le=86400)
    notice_email_delay_seconds: int = Field(default=600, ge=0, le=86400)
    email_critical_rate_reserve: int = Field(default=0, ge=0, le=999)
    email_critical_daily_reserve: int = Field(default=0, ge=0, le=99999)

    @field_validator("email_smtp_host", "email_from_name")
    @classmethod
    def email_no_header_controls(cls, value: str) -> str:
        if any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Email settings cannot contain control characters")
        return value.strip()

    @field_validator("mfa_encryption_keys")
    @classmethod
    def validate_mfa_encryption_keys(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value().strip():
            return None
        try:
            for key in value.get_secret_value().split(","):
                Fernet(key.strip())
        except (ValueError, TypeError):
            raise ValueError(
                "MFA_ENCRYPTION_KEYS must contain valid Fernet keys"
            ) from None
        return value

    @field_validator("rate_limit_redis_url")
    @classmethod
    def validate_rate_limit_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            url = urlsplit(value.get_secret_value())
            if (
                url.scheme not in {"redis", "rediss"}
                or not url.hostname
                or url.path not in {"", "/0"}
                or url.query
                or url.fragment
            ):
                raise ValueError(
                    "Limiter Redis URL must use DB 0 without options in the URL"
                )
        return value

    @model_validator(mode="after")
    def rate_limit_credentials(self) -> "Settings":
        if (
            self.rate_limit_hmac_key is not None
            and self.rate_limit_hmac_key.get_secret_value() == self.jwt_secret_key
        ):
            raise ValueError("Limiter HMAC key must be independent of JWT signing")
        return self

    @model_validator(mode="after")
    def email_configuration(self) -> "Settings":
        return self.validate_email_configuration()

    def validate_email_configuration(self) -> "Settings":
        if self.email_settings_encryption_keys:
            try:
                for key in self.email_settings_encryption_keys.get_secret_value().split(
                    ","
                ):
                    Fernet(key.strip())
            except (ValueError, TypeError):
                raise ValueError(
                    "Email settings require valid encryption keys"
                ) from None
        if (
            self.email_critical_rate_reserve >= self.email_rate_per_minute
            or self.email_critical_daily_reserve >= self.email_daily_limit
        ):
            raise ValueError(
                "Reserved email capacity must be below the respective total limits"
            )
        if self.email_job_lease_seconds <= self.email_smtp_timeout_seconds * 2:
            raise ValueError("Email lease must exceed twice the overall SMTP timeout")
        if self.email_retry_max_seconds < self.email_retry_base_seconds:
            raise ValueError("Email retry maximum must cover the base delay")
        if self.email_smtp_auth == "IP_RELAY" and (
            self.email_smtp_host != "smtp-relay.gmail.com"
            or (self.email_smtp_security, self.email_smtp_port) != ("STARTTLS", 587)
        ):
            raise ValueError(
                "Google IP relay requires smtp-relay.gmail.com with STARTTLS/587"
            )
        if self.email_enabled and (
            not self.email_from_address
            or (
                self.email_smtp_auth == "PASSWORD"
                and (
                    not self.email_smtp_username
                    or not self.email_smtp_password
                    or not self.email_smtp_password.get_secret_value().strip()
                )
            )
        ):
            raise ValueError(
                "Enabled email requires SMTP username, app password and From address"
            )
        if self.email_smtp_host in {"smtp.gmail.com", "smtp-relay.gmail.com"} and (
            self.email_smtp_security,
            self.email_smtp_port,
        ) not in {
            ("STARTTLS", 587),
            ("TLS", 465),
        }:
            raise ValueError("Gmail SMTP requires STARTTLS/587 or TLS/465")
        return self

    storage_enabled: bool = False
    storage_provider: Literal["s3"] = "s3"
    s3_internal_endpoint_url: str | None = None
    s3_public_endpoint_url: str | None = None
    s3_region: str = "us-east-1"
    s3_access_key_id: SecretStr | None = Field(default=None, repr=False)
    s3_secret_access_key: SecretStr | None = Field(default=None, repr=False)
    s3_private_bucket: str | None = None
    s3_public_bucket: str | None = None
    s3_addressing_style: Literal["path", "virtual"] = "path"
    s3_connect_timeout_seconds: int = Field(default=3, ge=1, le=30)
    s3_read_timeout_seconds: int = Field(default=30, ge=1, le=300)
    s3_max_pool_connections: int = Field(default=16, ge=1, le=128)
    s3_retry_max_attempts: int = Field(default=3, ge=1, le=5)
    s3_presigned_upload_ttl_seconds: int = Field(default=900, ge=30, le=3600)
    s3_presigned_download_ttl_seconds: int = Field(default=300, ge=30, le=900)
    s3_server_side_encryption: Literal["AES256"] | None = None
    storage_auto_create_buckets: bool = False
    clamav_host: str | None = Field(default=None, min_length=1)
    clamav_port: int = Field(default=3310, ge=1, le=65535)
    clamav_timeout_seconds: int = Field(default=120, ge=1, le=600)
    file_max_upload_size_bytes: int = Field(default=1024**3, ge=1, le=5 * 1024**3)
    file_document_max_size_bytes: int = Field(default=1024**3, ge=1)
    file_image_max_size_bytes: int = Field(default=10 * 1024**2, ge=1)
    file_checksum_max_size_bytes: int = Field(default=64 * 1024**2, ge=1)
    file_temporary_ttl_hours: int = Field(default=24, ge=1, le=168)
    # Background WebP display variants for attached inline images.
    file_image_variants_enabled: bool = True
    file_image_variant_quality: int = Field(default=80, ge=50, le=95)
    file_image_variant_max_attempts: int = Field(default=5, ge=1, le=20)
    file_upload_session_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    file_cleanup_grace_seconds: int = Field(default=300, ge=60, le=86400)
    multipart_upload_threshold_bytes: int = Field(default=25 * 1024**2, ge=1)
    multipart_part_size_bytes: int = Field(
        default=8 * 1024**2, ge=5 * 1024**2, le=5 * 1024**3
    )
    multipart_max_parts: int = Field(default=1000, ge=1, le=10000)

    @field_validator("s3_internal_endpoint_url", "s3_public_endpoint_url")
    @classmethod
    def storage_endpoint(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parsed = urlsplit(value)
        try:
            port = parsed.port
        except ValueError:
            raise ValueError("Storage endpoint port is invalid") from None
        if port is not None and not 1 <= port <= 65535:
            raise ValueError("Storage endpoint port is invalid")
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in {"", "/"}
        ):
            raise ValueError(
                "Storage endpoint must be an HTTP(S) origin without credentials, path, query or fragment"
            )
        return parsed.geturl().rstrip("/")

    @field_validator("s3_private_bucket", "s3_public_bucket")
    @classmethod
    def storage_bucket(cls, value: str | None) -> str | None:
        if value is not None and (
            not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", value)
            or ".." in value
            or re.fullmatch(r"\d+\.\d+\.\d+\.\d+", value)
        ):
            raise ValueError("Invalid S3 bucket name")
        return value

    @model_validator(mode="after")
    def storage_configuration(self) -> "Settings":
        if self.email_verification_debug_tokens and self.app_env != "development":
            raise ValueError(
                "Email verification debug tokens are permitted only in development"
            )
        if self.multipart_upload_threshold_bytes <= self.multipart_part_size_bytes:
            raise ValueError("Multipart threshold must be greater than part size")
        if self.file_upload_session_ttl_seconds < self.s3_presigned_upload_ttl_seconds:
            raise ValueError(
                "Upload session lifetime must cover the upload URL lifetime"
            )
        if self.file_upload_session_ttl_seconds > self.file_temporary_ttl_hours * 3600:
            raise ValueError(
                "Upload session lifetime must not exceed temporary file lifetime"
            )
        if self.app_env != "development" and self.storage_auto_create_buckets:
            raise ValueError("Automatic bucket creation is allowed only in development")
        if self.storage_enabled:
            values = (
                self.s3_internal_endpoint_url,
                self.s3_public_endpoint_url,
                self.s3_private_bucket,
                self.s3_access_key_id,
                self.s3_secret_access_key,
            )
            if not all(values) or not all(
                v.get_secret_value().strip()
                for v in (self.s3_access_key_id, self.s3_secret_access_key)
                if v
            ):
                raise ValueError(
                    "Enabled storage requires both endpoints, a private bucket and dedicated service credentials"
                )
            if self.app_env == "production" and not str(
                self.s3_public_endpoint_url
            ).startswith("https://"):
                raise ValueError("Production public storage endpoint must use HTTPS")
        return self

    @field_validator("database_url")
    @classmethod
    def require_async_postgres(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use postgresql+asyncpg://")
        return value

    @model_validator(mode="after")
    def turnstile_configuration(self) -> "Settings":
        if self.turnstile_secret_key is not None:
            origin = urlsplit(self.frontend_url)
            if not origin.hostname or origin.scheme not in {"http", "https"}:
                raise ValueError("Turnstile requires a valid FRONTEND_URL hostname")
            if not self.turnstile_secret_key.get_secret_value().strip():
                raise ValueError("Turnstile requires a nonblank secret key")
        return self

    @field_validator("frontend_url")
    @classmethod
    def normalize_frontend_url(cls, value: str) -> str:
        return value.rstrip("/")

    @model_validator(mode="after")
    def production_configuration(self) -> "Settings":
        if self.app_env != "production":
            return self
        for host in self.forwarded_allow_ips.split(","):
            if not host.strip() or "%" in host:
                raise ValueError(
                    "Production proxy trust requires exact proxy IP addresses"
                )
            ipaddress.ip_address(host.strip())
        if not self.refresh_cookie_secure:
            raise ValueError("Production requires secure authentication cookies")
        if not is_production_origin(self.frontend_url):
            raise ValueError("Production FRONTEND_URL must be an HTTPS origin")
        if self.frontend_url not in self.cors_origins or not all(
            is_production_origin(origin) for origin in self.cors_origins
        ):
            raise ValueError(
                "Production CORS origins must be HTTPS and include FRONTEND_URL"
            )
        if not self.notifications_enabled or self.notifications_worker_in_app:
            raise ValueError(
                "Production requires standalone notification workers and Beat"
            )
        if not self.email_enabled:
            raise ValueError(
                "Production requires email delivery for account verification"
            )
        if self.storage_enabled and not self.clamav_host:
            raise ValueError("Production private storage requires CLAMAV_HOST")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # Values are supplied from the environment.
