"""Provider configuration, optimistic updates and audited persistence."""

import uuid
from datetime import datetime
from typing import Any, cast

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.modules.assistant.models import (
    AssistantCredential,
    AssistantProviderModel,
    AssistantSettings,
)
from app.modules.assistant.providers import ProviderError, resolve_provider
from app.modules.assistant.schemas.assistant import (
    AssistantSettingsRead,
    AssistantSettingsUpdate,
    Provider,
    ProviderSettingsRead,
)
from app.modules.assistant.services.capability_access import Capability
from app.modules.assistant.services.credentials import decrypt_key, encrypt_key
from app.modules.assistant.services.spending import monthly_usage
from app.modules.assistant.services.usage import daily_usage, database_now, periods
from app.modules.audit.services.capture import capture
from app.modules.onboarding.services.common import WorkflowActor, emit, mutation, now
from app.shared import ApiResponse

_providers: tuple[Provider, ...] = (
    "openai",
    "anthropic",
    "gemini",
    "ollama",
    "openrouter",
    "groq",
    "compatible",
)


def _read(
    row: AssistantSettings | None,
    settings: Settings,
    credential: AssistantCredential | None,
    models: list[AssistantProviderModel] | None = None,
    credentials: list[AssistantCredential] | None = None,
    *,
    monthly_committed_micros: int,
    monthly_resets_at: datetime,
    daily_requests_used: int,
    daily_resets_at: datetime,
) -> AssistantSettingsRead:
    provider = cast(Provider, row.provider if row else "openai")
    model = row.model if row else "gpt-4.1-mini"
    configured = True
    try:
        saved_key = (
            decrypt_key(settings, provider, credential.ciphertext)
            if credential
            else None
        )
        resolve_provider(settings, provider, model, saved_key)
    except ProviderError:
        configured = False
    return AssistantSettingsRead(
        version=row.version if row else 0,
        provider=provider,
        model=model,
        enabled=row.enabled if row else False,
        daily_request_limit=row.daily_request_limit if row else None,
        monthly_budget_cents=row.monthly_budget_cents if row else None,
        monthly_committed_micros=monthly_committed_micros,
        monthly_resets_at=monthly_resets_at,
        daily_requests_used=daily_requests_used,
        daily_resets_at=daily_resets_at,
        configured=configured,
        capabilities={
            capability: row is None or capability not in row.disabled_capabilities
            for capability in Capability
        },
        api_key_configured=bool(
            credential or getattr(settings, f"vimo_{provider}_api_key", None)
        ),
        api_key_saved=bool(credential),
        updated_at=row.updated_at if row else None,
        providers=[
            ProviderSettingsRead(
                provider=p,
                model=next(
                    (m.model for m in models or [] if m.provider == p),
                    model if p == provider and row else None,
                ),
                api_key_saved=any(c.provider == p for c in credentials or []),
                api_key_configured=any(c.provider == p for c in credentials or [])
                or bool(getattr(settings, f"vimo_{p}_api_key", None)),
            )
            for p in _providers
        ],
    )


AUDITED_FIELDS = (
    "provider",
    "model",
    "enabled",
    "daily_request_limit",
    "monthly_budget_cents",
)


def _audit_state(row: AssistantSettings) -> dict[str, Any]:
    """Settings recorded before and after an edit. Keys are never included."""
    return {field: getattr(row, field) for field in AUDITED_FIELDS} | {
        "disabled_capabilities": sorted(row.disabled_capabilities or [])
    }


async def read_settings(db: AsyncSession, settings: Settings, actor: WorkflowActor):
    row = await db.get(AssistantSettings, 1)
    credential = await db.get(AssistantCredential, row.provider if row else "openai")
    models = list((await db.scalars(select(AssistantProviderModel))).all())
    credentials = list((await db.scalars(select(AssistantCredential))).all())
    day, daily_reset, month, resets_at = periods(await database_now(db))
    return ApiResponse(
        data=_read(
            row,
            settings,
            credential,
            models,
            credentials,
            monthly_committed_micros=await monthly_usage(db, month),
            monthly_resets_at=resets_at,
            daily_requests_used=await daily_usage(db, actor.user_id, day),
            daily_resets_at=daily_reset,
        )
    )


async def update_settings(
    data: AssistantSettingsUpdate,
    actor: WorkflowActor,
    db: AsyncSession,
    settings: Settings,
):
    actor.require("assistant.settings.update")
    async with mutation(db):
        inserted = await db.scalar(
            insert(AssistantSettings)
            .values(
                id=1,
                version=1,
                provider=data.provider,
                model=data.model,
                enabled=False,
                updated_by_user_id=actor.user_id,
            )
            .on_conflict_do_nothing()
            .returning(AssistantSettings.id)
        )
        row = await db.scalar(
            select(AssistantSettings)
            .where(AssistantSettings.id == 1)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None or data.version != (0 if inserted else row.version):
            raise HTTPException(409, "Settings changed; reload before saving")
        before = _audit_state(row)
        target = data.edit_provider or data.provider
        target_model = data.edit_model or data.model
        credential = await db.get(AssistantCredential, target)
        key_removed = False
        if data.api_key:
            ciphertext = encrypt_key(settings, target, data.api_key.get_secret_value())
            if credential:
                credential.ciphertext = ciphertext
            else:
                credential = AssistantCredential(provider=target, ciphertext=ciphertext)
                db.add(credential)
        elif data.clear_api_key and credential:
            await db.delete(credential)
            credential = None
            key_removed = True
        active_provider = target if data.activate else cast(Provider, row.provider)
        active_model = target_model if data.activate else row.model
        active_credential = (
            credential
            if active_provider == target
            else await db.get(AssistantCredential, active_provider)
        )
        if data.enabled:
            try:
                saved_key = (
                    decrypt_key(settings, active_provider, active_credential.ciphertext)
                    if active_credential
                    else None
                )
                resolve_provider(settings, active_provider, active_model, saved_key)
            except ProviderError as exc:
                raise HTTPException(422, str(exc)) from None
        changed = (
            ["provider", "model", "enabled"]
            if inserted
            else [
                field
                for field in ("provider", "model", "enabled")
                if getattr(row, field)
                != {
                    "provider": active_provider,
                    "model": active_model,
                    "enabled": data.enabled,
                }[field]
            ]
        )
        if data.api_key or key_removed:
            changed.append("api_key")
        saved_model = await db.scalar(
            select(AssistantProviderModel.model).where(
                AssistantProviderModel.provider == target
            )
        )
        await db.execute(
            insert(AssistantProviderModel)
            .values(provider=target, model=target_model)
            .on_conflict_do_update(
                index_elements=[AssistantProviderModel.provider],
                set_={"model": target_model},
            )
        )
        if target != active_provider and saved_model != target_model:
            changed.append("provider_model")
        for field in ("daily_request_limit", "monthly_budget_cents"):
            if field in data.model_fields_set:
                value = getattr(data, field)
                if value != getattr(row, field):
                    setattr(row, field, value)
                    changed.append(field)
        row.provider, row.model, row.enabled = (
            active_provider,
            active_model,
            data.enabled,
        )
        disabled = set(row.disabled_capabilities)
        for capability, enabled in data.capabilities.items():
            if enabled:
                disabled.discard(capability)
            else:
                disabled.add(capability)
        if disabled != set(row.disabled_capabilities):
            changed.extend(
                f"capabilities.{capability}"
                for capability in sorted(
                    disabled.symmetric_difference(row.disabled_capabilities)
                )
            )
            row.disabled_capabilities = sorted(disabled)
        if changed:
            row.version = 1 if inserted else row.version + 1
            row.updated_at, row.updated_by_user_id = now(), actor.user_id
            after = _audit_state(row)
            differing = [key for key in after if inserted or before[key] != after[key]]
            evidence: dict[str, Any] = {
                "version": row.version,
                "before": None if inserted else {key: before[key] for key in differing},
                "after": {key: after[key] for key in differing},
            }
            if {"api_key", "provider_model"} & set(changed):
                evidence["edited_provider"] = target
            await emit(
                db,
                actor,
                "assistant_settings",
                uuid.UUID(int=1),
                "UPDATED",
                data={"changed_fields": changed},
                recorder=capture,
                audit_changes=evidence,
            )
        await db.flush()
        models = list((await db.scalars(select(AssistantProviderModel))).all())
        credentials = list((await db.scalars(select(AssistantCredential))).all())
        day, daily_reset, month, resets_at = periods(await database_now(db))
        result = _read(
            row,
            settings,
            active_credential,
            models,
            credentials,
            monthly_committed_micros=await monthly_usage(db, month),
            monthly_resets_at=resets_at,
            daily_requests_used=await daily_usage(db, actor.user_id, day),
            daily_resets_at=daily_reset,
        )
    return ApiResponse(data=result)
