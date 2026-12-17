"""Static admission policy IDs and the routes that select them."""

from dataclasses import dataclass
from typing import Literal, get_args

from pydantic import BaseModel, ConfigDict, Field, model_validator

PolicyID = Literal[
    "capacity",
    "credential_capacity",
    "source",
    "public_search",
    "certificate_verify",
    "actor",
    "write",
    "export",
    "upload",
    "password_source",
    "password_account",
    "current_password",
    "account_link",
    "signup_source",
    "signup_recipient",
    "recovery_source",
    "recovery_recipient",
    "reset_source",
    "reset_actor",
    "verification_send",
    "verification_check",
    "mfa_source",
    "mfa_challenge",
    "mfa_actor",
    "refresh_source",
    "refresh_actor",
    "verify_resume",
    "stream_source",
    "stream_actor",
]


class Budget(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    rate: int = Field(ge=1, le=120_000, strict=True)
    window: int = Field(ge=1, le=3600, strict=True)
    burst: int = Field(ge=1, le=10_000, strict=True)

    @model_validator(mode="after")
    def bounded_refill(self) -> "Budget":
        if self.burst * self.window > 3600 * self.rate:
            raise ValueError("Full refill time must be at most one hour")
        return self


@dataclass(frozen=True)
class Policy:
    budget: Budget
    fail_closed: bool
    required: bool = False


def policy(
    rate: int, window: int, burst: int, *, closed: bool = True, required: bool = False
) -> Policy:
    return Policy(Budget(rate=rate, window=window, burst=burst), closed, required)


POLICIES: dict[PolicyID, Policy] = {
    "capacity": policy(18_000, 60, 3000, closed=False, required=True),
    "credential_capacity": policy(720, 60, 36),
    # Offices, colleges and event venues share one address, so source budgets only
    # stop floods. Per-account and per-actor budgets do the precise limiting.
    "source": policy(3000, 60, 600, closed=False),
    "public_search": policy(600, 60, 150),
    # Codes carry about 40 random bits, so this only bounds scraping and floods.
    "certificate_verify": policy(120, 60, 30),
    "actor": policy(240, 60, 80, closed=False),
    "write": policy(90, 60, 30),
    "export": policy(12, 60, 4),
    "upload": policy(60, 60, 24),
    "password_source": policy(90, 60, 30),
    "password_account": policy(30, 600, 15),
    "current_password": policy(10, 60, 6),
    "account_link": policy(1, 60, 1, required=True),
    "signup_source": policy(30, 60, 15),
    "signup_recipient": policy(4, 600, 3),
    "recovery_source": policy(20, 600, 20, required=True),
    "recovery_recipient": policy(1, 600, 1, required=True),
    "reset_source": policy(30, 60, 15),
    "reset_actor": policy(6, 60, 4),
    "verification_send": policy(30, 60, 15),
    "verification_check": policy(60, 60, 24),
    "mfa_source": policy(60, 60, 24),
    "mfa_challenge": policy(10, 300, 8),
    "mfa_actor": policy(12, 60, 6),
    "refresh_source": policy(360, 60, 120),
    "refresh_actor": policy(24, 60, 12),
    "verify_resume": policy(120, 60, 40),
    "stream_source": policy(240, 60, 80),
    "stream_actor": policy(24, 60, 8),
}
PASSWORD_WORK: frozenset[PolicyID] = frozenset(
    {"password_source", "signup_source", "reset_source"}
)

DEFAULT_ENFORCED: frozenset[PolicyID] = frozenset(get_args(PolicyID))

AUTH = "/api/v1/auth"
RECOVERY_PATH = f"{AUTH}/forgot-password"
NOTIFICATION_STREAM = "/api/v1/me/notifications/stream"
VIMO_STREAM = "/api/v1/assistant/chat/stream"
EXEMPT = {("POST", f"{AUTH}/logout"), ("DELETE", f"{AUTH}/email-verification/session")}
SOURCE_ROUTES: dict[tuple[str, str], PolicyID] = {
    ("POST", f"{AUTH}/login"): "password_source",
    ("POST", f"{AUTH}/email-verification/session"): "password_source",
    ("POST", f"{AUTH}/register"): "signup_source",
    ("POST", RECOVERY_PATH): "recovery_source",
    ("POST", f"{AUTH}/set-password"): "reset_source",
    ("POST", f"{AUTH}/email-verification/request"): "verification_send",
    ("POST", f"{AUTH}/email-verification/confirm"): "verification_check",
    ("POST", f"{AUTH}/email-verification/resume"): "verify_resume",
    ("POST", f"{AUTH}/mfa/login"): "mfa_source",
    ("POST", f"{AUTH}/mfa/confirm"): "mfa_source",
    ("POST", f"{AUTH}/mfa/setup"): "password_source",
    ("POST", f"{AUTH}/mfa/disable"): "password_source",
    ("POST", f"{AUTH}/change-password"): "password_source",
    ("POST", "/api/v1/me/account/delete"): "password_source",
    ("POST", f"{AUTH}/refresh"): "refresh_source",
    ("POST", VIMO_STREAM): "stream_source",
    ("GET", NOTIFICATION_STREAM): "stream_source",
}

CURRENT_PASSWORD_ROUTES = {
    f"{AUTH}/change-password",
    f"{AUTH}/mfa/setup",
    f"{AUTH}/mfa/disable",
    "/api/v1/me/account/delete",
}
VERIFICATION_ACTOR_ROUTES: dict[str, PolicyID] = {
    f"{AUTH}/email-verification/request": "verification_send",
    f"{AUTH}/email-verification/confirm": "verification_check",
    f"{AUTH}/email-verification/resume": "verify_resume",
}
CERTIFICATE_VERIFY_PREFIX = "/api/v1/events/certificates/verify/"
PUBLIC_SEARCH_PATHS = {
    "/api/v1/locations/search",
    "/api/v1/locations/network",
    "/api/v1/public/coordinators",
    "/api/v1/public/events",
    "/api/v1/public/resources",
    "/api/v1/public/resources/categories",
    "/api/v1/public/qualifications",
}


def actor_cost(method: str, template: str) -> PolicyID | None:
    if template in {NOTIFICATION_STREAM, VIMO_STREAM}:
        return "stream_actor"
    if template in CURRENT_PASSWORD_ROUTES:
        return "current_password"
    if template == f"{AUTH}/mfa/confirm":
        return "mfa_actor"
    if (
        method in {"POST", "PUT", "PATCH"}
        and template.startswith(("/api/v1/files/uploads", "/api/v1/files/multipart"))
        and not template.endswith("/abort")
    ):
        return "upload"
    if "/export" in template or template.endswith(
        ("/pdf", "/selection/preview", "/selection/report")
    ):
        return "export"
    if template == "/api/v1/admin/reports/consolidated/preview":
        return "export"
    if method in {"POST", "PUT", "PATCH", "DELETE"}:
        return "write"
    return None
