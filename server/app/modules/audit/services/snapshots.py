"""Names and values stored with an audit event."""

import uuid
from collections.abc import Collection
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.db.base import Base
from app.modules.audit.schemas.audit_log import AuditEvent, Outcome
from app.modules.audit.services.capture_fields import (
    ACCOUNT_TYPES,
    ENTITY_FIELDS,
    ORGANIZATION_SCOPE_TABLES,
    SAFE_FIELDS,
    SCOPE_TABLES,
    SUBJECT_FIELDS,
    SYSTEM_SETTINGS,
    TARGETS,
)
from app.modules.users.models import User, UserProfile

correlation: ContextVar[uuid.UUID | None] = ContextVar(
    "audit_correlation", default=None
)


def safe_changes(values: dict[str, Any], entity_type: str) -> dict[str, Any]:
    def approved(key: str) -> bool:
        fields = ENTITY_FIELDS.get(entity_type, frozenset())
        return (key in SAFE_FIELDS or key in fields) and (
            key != "email" or entity_type in ACCOUNT_TYPES
        )

    def safe_value(value: Any) -> bool:
        return (
            value is None
            or isinstance(value, (str, int, float, bool))
            or (
                isinstance(value, list)
                and all(isinstance(item, (str, int, float, bool)) for item in value)
            )
        )

    result = {}
    for key, value in values.items():
        if not approved(key):
            continue
        if key in {"before", "after"} and isinstance(value, dict):
            # A side without recordable values is left out; the field names remain.
            if values_kept := {
                field: item
                for field, item in value.items()
                if field not in {"before", "after"}
                and approved(field)
                and safe_value(item)
            }:
                result[key] = values_kept
        elif safe_value(value):
            result[key] = value
    return result


def changed_values(
    before: dict[str, Any],
    after: dict[str, Any],
    *,
    names_only: Collection[str] = (),
) -> dict[str, Any]:
    """Describe an edit, or return nothing when no value changed.

    Fields in ``names_only`` are listed as changed without recording their values.
    """
    changed = sorted(key for key in after if before[key] != after[key])
    if not changed:
        return {}
    recorded = [key for key in changed if key not in names_only]
    return {
        "changed_fields": changed,
        "before": {key: before[key] for key in recorded},
        "after": {key: after[key] for key in recorded},
    }


async def account_snapshot(db: AsyncSession, identifier: uuid.UUID) -> dict[str, Any]:
    row = (
        await db.execute(
            select(
                User.email,
                UserProfile.full_name,
                UserProfile.first_name,
                UserProfile.last_name,
            )
            .outerjoin(UserProfile, UserProfile.user_id == User.id)
            .where(User.id == identifier)
        )
    ).one_or_none()
    if row is None:
        return {}
    return {
        "name": row.full_name
        or " ".join(filter(None, [row.first_name, row.last_name]))
        or None,
        "email": row.email,
    }


async def target_snapshot(
    db: AsyncSession, entity: str, identifier: uuid.UUID
) -> dict[str, Any]:
    if entity in ACCOUNT_TYPES:
        return await account_snapshot(db, identifier)
    if entity == "coordinator_assignment":
        for table_name in (
            "organization_coordinator_assignments",
            "administrative_area_coordinator_assignments",
        ):
            assignment = Base.metadata.tables[table_name]
            scope = assignment.c.get(
                "organization_id", assignment.c.get("administrative_area_id")
            )
            if scope is None:
                continue
            assigned = (
                await db.execute(
                    select(scope, assignment.c.user_id).where(
                        assignment.c.id == identifier
                    )
                )
            ).one_or_none()
            if assigned is not None:
                scope_id, user_id = assigned
                scope_table, scope_label = SCOPE_TABLES[scope.key]
                related = Base.metadata.tables[scope_table]
                scope_name = await db.scalar(
                    select(related.c[scope_label]).where(related.c.id == scope_id)
                )
                snapshot = {
                    scope.key: str(scope_id),
                    scope.key.replace("_id", "_name"): scope_name,
                    "name": scope_name,
                }
                if user_id is not None:
                    account = await account_snapshot(db, user_id)
                    snapshot |= {
                        "user_id": str(user_id),
                        "name": account.get("name") or scope_name,
                    }
                return snapshot
        return {}
    if entity in SYSTEM_SETTINGS:
        return {"name": SYSTEM_SETTINGS[entity]}
    config = TARGETS.get(entity)
    if config is None:
        return {}
    table_name, label = config
    table = Base.metadata.tables.get(table_name)
    if table is None:
        return {}
    subject = SUBJECT_FIELDS.get(entity)
    scope_columns = {key: key for key in SCOPE_TABLES}
    scopes = SCOPE_TABLES
    if table_name in {"organizations", "organization_registration_requests"}:
        scopes = {**SCOPE_TABLES, **ORGANIZATION_SCOPE_TABLES}
        scope_columns.update(
            location_id="address_location_id",
            country_id="address_country_id",
            organization_type_id="organization_type_id",
        )
    elif table_name in {"locations", "location_types"}:
        scopes = {**SCOPE_TABLES, "country_id": ("countries", "name")}
        scope_columns["country_id"] = "country_id"
    columns: list[ColumnElement[Any]] = [
        table.c[key] for key in (label, subject) if key is not None and key in table.c
    ]
    if entity == "yvia_period_report":
        columns.extend([table.c.date_from, table.c.date_to])
    columns.extend(
        table.c[column].label(key)
        for key, column in scope_columns.items()
        if column in table.c
    )
    if not columns:
        return {}
    row = (
        (await db.execute(select(*columns).where(table.c.id == identifier)))
        .mappings()
        .one_or_none()
    )
    if not row:
        return {}
    result: dict[str, Any] = {
        key: str(value) for key, value in row.items() if value is not None
    }
    if label and label in result:
        result["name"] = result.pop(label)
    if entity == "yvia_period_report":
        result["name"] = f"Y-VIA {result['date_from']} to {result['date_to']}"
    elif entity == "annual_work_plan" and label:
        result["name"] = f"Annual work plan {result['name']}"
    elif entity == "upshift_monthly_report" and label:
        result["name"] = f"UPSHIFT {result['name'][:7]}"
    elif entity == "email_job" and label:
        result["name"] = f"{result['name'].replace('_', ' ').capitalize()} email"
    elif entity == "notification_message" and label:
        result["name"] = f"{result['name'].capitalize()} notification"
    if subject and subject in result:
        account = await account_snapshot(db, uuid.UUID(result[subject]))
        # A titled record keeps its title and names its owner.
        result["name"] = (
            " · ".join(filter(None, [result.get("name"), account.get("name")])) or None
        )
    for key, (related_name, field) in scopes.items():
        if key in result:
            related_table = Base.metadata.tables[related_name]
            name = await db.scalar(
                select(related_table.c[field]).where(
                    related_table.c.id == uuid.UUID(result[key])
                )
            )
            if name:
                result[key.replace("_id", "_name")] = name
                if key == "event_id" and not result.get("name"):
                    result["name"] = name
    return result


async def snapshot_event(
    db: AsyncSession,
    *,
    actor_user_id: uuid.UUID | None,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    changes: dict[str, Any] | None = None,
    outcome: Outcome = "succeeded",
    reason_code: str | None = None,
    system_name: str | None = None,
    target: dict[str, Any] | None = None,
    actor_roles: frozenset[str] | None = None,
    occurred_at: datetime | None = None,
) -> AuditEvent:
    if actor_user_id is not None:
        from app.modules.onboarding.services.common import active_roles

        actor = await account_snapshot(db, actor_user_id)
        roles = (
            await active_roles(db, actor_user_id)
            if actor_roles is None
            else actor_roles
        )
        actor["roles"] = sorted(roles)
        actor_type: Literal["user", "system", "unknown"] = "user"
    else:
        actor_type = "system" if system_name else "unknown"
        actor = {"name": system_name} if system_name else {}

    target_data = (
        target
        if target is not None
        else await target_snapshot(db, entity_type, entity_id)
    )
    scope_fields = {*SCOPE_TABLES, *ORGANIZATION_SCOPE_TABLES}
    allowed_target_fields = {"name", *scope_fields, *SUBJECT_FIELDS.values()}
    allowed_target_fields.update(key.replace("_id", "_name") for key in scope_fields)
    if entity_type in ACCOUNT_TYPES:
        allowed_target_fields.add("email")
    return AuditEvent(
        id=uuid.uuid4(),
        actor_user_id=actor_user_id,
        actor_type=actor_type,
        actor_snapshot=actor,
        target_snapshot={
            key: value
            for key, value in target_data.items()
            if key in allowed_target_fields
            and (value is None or isinstance(value, str))
        },
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        changes=safe_changes(changes or {}, entity_type),
        outcome=outcome,
        reason_code=reason_code,
        correlation_id=correlation.get() or uuid.uuid4(),
        created_at=occurred_at or datetime.now(UTC),
    )
