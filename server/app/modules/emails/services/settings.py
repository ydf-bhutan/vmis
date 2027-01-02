"""Live database overrides for email, with environment fallback and encrypted credentials."""

import uuid
from datetime import UTC, datetime
from typing import Any

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from fastapi import HTTPException
from pydantic import SecretStr
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.audit.services.capture import capture
from app.modules.emails.models import EmailSettings
from app.modules.emails.schemas.settings import (
    EmailOptions,
    EmailSettingsRead,
    EmailSettingsUpdate,
    PasswordSource,
)
from app.modules.onboarding.services.common import WorkflowActor, mutation

GOOGLE_HOSTS = {"smtp.gmail.com", "smtp-relay.gmail.com"}
AUDITED_OPTIONS = (
    "email_enabled",
    "email_smtp_security",
    "email_smtp_auth",
    "email_daily_limit",
    "email_rate_per_minute",
    "email_critical_inflight_reserve",
    "notification_max_inflight",
)


def cipher(base: Settings) -> MultiFernet | None:
    keys = base.email_settings_encryption_keys
    if keys is None:
        return None
    return MultiFernet(
        [Fernet(key.strip()) for key in keys.get_secret_value().split(",")]
    )


def options_from_base(base: Settings) -> EmailOptions:
    options = {key: getattr(base, key) for key in EmailOptions.model_fields}
    options["email_verification_ttl_seconds"] = min(
        base.email_verification_ttl_seconds, 600
    )
    options["email_critical_inflight_reserve"] = min(
        base.email_critical_inflight_reserve, base.notification_max_inflight - 1
    )
    return EmailOptions.model_validate(options)


def saved_options(base: Settings, options: dict[str, Any]) -> EmailOptions:
    """Settings saved before the reply address existed use the deployment's."""
    return EmailOptions.model_validate(
        {"email_reply_to_address": base.email_reply_to_address, **options}
    )


def host_options(base: Settings) -> set[str]:
    return GOOGLE_HOSTS | {base.email_smtp_host.lower()}


def identity(options: EmailOptions | Settings) -> tuple[str, str | None, str]:
    username = options.email_smtp_username
    return (
        options.email_smtp_host.lower(),
        username.lower() if username else None,
        options.email_smtp_auth,
    )


def resolve(
    base: Settings, row: EmailSettings | None
) -> tuple[Settings, PasswordSource]:
    if row is None or not row.options:
        return (
            base,
            "environment"
            if base.email_smtp_password and base.email_smtp_auth == "PASSWORD"
            else "none",
        )
    options = saved_options(base, row.options)
    password = base.email_smtp_password if identity(options) == identity(base) else None
    source: PasswordSource = "environment" if password else "none"
    if options.email_smtp_auth == "IP_RELAY":
        password, source = None, "none"
    elif row.smtp_password:
        store = cipher(base)
        try:
            if store is None:
                raise InvalidToken
            password = SecretStr(store.decrypt(row.smtp_password).decode())
            source = "saved"
        except (InvalidToken, UnicodeError):
            password, source = None, "unavailable"
    values = options.model_dump()
    values["email_smtp_password"] = password
    # A removed deployment allowlist entry or lost encryption key pauses sending.
    if (
        source == "unavailable"
        or options.email_smtp_host not in host_options(base)
        or options.email_smtp_auth == "PASSWORD"
        and not password
    ):
        values["email_enabled"] = False
    return base.model_copy(update=values), source


async def effective_email_settings(db: AsyncSession, base: Settings) -> Settings:
    row = await db.get(EmailSettings, 1)
    return resolve(base, row)[0]


def read_settings(base: Settings, row: EmailSettings | None) -> EmailSettingsRead:
    _, source = resolve(base, row)
    options = (
        saved_options(base, row.options)
        if row and row.options
        else options_from_base(base)
    )
    return EmailSettingsRead(
        **options.model_dump(),
        version=row.version if row else 0,
        updated_at=row.updated_at if row else None,
        source="saved" if row and row.options else "environment",
        password_source=source,
        can_store_password=cipher(base) is not None,
        allowed_smtp_hosts=sorted(host_options(base)),
    )


async def save_settings(
    db: AsyncSession,
    base: Settings,
    actor: WorkflowActor,
    version: int,
    data: EmailSettingsUpdate | None,
) -> EmailSettingsRead:
    async with mutation(db):
        await db.execute(select(func.pg_advisory_xact_lock(90721022)))
        row = await db.get(EmailSettings, 1, populate_existing=True)
        if (row.version if row else 0) != version:
            raise HTTPException(409, "Email settings changed. Reload before saving.")
        old = row.options if row else {}
        before = old or options_from_base(base).model_dump(mode="json")
        previous_password = row.smtp_password if row else None
        values = {}
        password = None
        if data is not None:
            options = EmailOptions.model_validate(
                data.model_dump(include=set(EmailOptions.model_fields))
            )
            options.email_smtp_host = options.email_smtp_host.strip().lower()
            if (
                options.email_critical_inflight_reserve
                >= options.notification_max_inflight
            ):
                raise HTTPException(
                    422, "Reserved broker slots must be below the total number of slots"
                )
            if options.email_smtp_host not in host_options(base):
                raise HTTPException(
                    422, "This SMTP host is outside the deployment allowlist"
                )
            if options.email_smtp_host not in GOOGLE_HOSTS and (
                options.email_smtp_port,
                options.email_smtp_security,
            ) != (base.email_smtp_port, base.email_smtp_security):
                raise HTTPException(
                    422, "Use the deployment port and TLS mode for this SMTP host"
                )
            if options.email_smtp_auth == "IP_RELAY":
                options.email_smtp_username = None
                if data.smtp_password:
                    raise HTTPException(422, "IP relay uses server IP authentication")
            elif data.smtp_password:
                store = cipher(base)
                if store is None:
                    raise HTTPException(
                        422,
                        "The deployment must configure an email settings encryption key",
                    )
                secret = data.smtp_password.get_secret_value().strip()
                if not secret or data.use_environment_password:
                    raise HTTPException(
                        422, "Choose a valid new password or the environment password"
                    )
                password = store.encrypt(secret.encode())
            elif (
                old
                and not data.use_environment_password
                and identity(options) == identity(saved_options(base, old))
            ):
                password = previous_password
            values = options.model_dump(mode="json")
            candidate = EmailSettings(
                id=1, version=version + 1, options=values, smtp_password=password
            )
            effective, source = resolve(base, candidate)
            if options.email_enabled and not effective.email_enabled:
                raise HTTPException(
                    422, "Configure a usable SMTP password for this sender"
                )
            if source == "unavailable":
                raise HTTPException(422, "Replace the unavailable SMTP password")
            try:
                effective.validate_email_configuration()
            except ValueError as error:
                raise HTTPException(422, str(error)) from None
        if old == values and previous_password == password:
            return read_settings(base, row)
        if row is None:
            row = EmailSettings(id=1)
            db.add(row)
        after = values or options_from_base(base).model_dump(mode="json")
        changed = [key for key in AUDITED_OPTIONS if before.get(key) != after.get(key)]
        row.version, row.options, row.smtp_password = version + 1, values, password
        row.updated_at = datetime.now(UTC)
        await capture(
            db,
            actor_user_id=actor.user_id,
            actor_roles=actor.roles,
            action="UPDATED" if data else "RESET",
            entity_type="email_settings",
            entity_id=uuid.UUID(int=1),
            changes={
                "version": row.version,
                "before": {key: before.get(key) for key in changed},
                "after": {key: after.get(key) for key in changed},
                "fields": sorted(
                    key
                    for key in old.keys() | values.keys()
                    if old.get(key) != values.get(key)
                ),
                "password_changed": previous_password != password,
            },
        )
        result = read_settings(base, row)
    return result
