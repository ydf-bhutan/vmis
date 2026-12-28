"""Stage audit evidence in the caller's transaction."""

import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any, Literal, NotRequired, Protocol, TypedDict, Unpack

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.db.base import Base
from app.modules.audit.models import AuditOutbox
from app.modules.audit.schemas import AuditEvent, Outcome
from app.modules.users.models import User, UserProfile

correlation: ContextVar[uuid.UUID | None] = ContextVar(
    "audit_correlation", default=None
)
SYSTEM_SETTINGS = {
    "email_settings": "Email Settings",
    "onboarding_policy": "Onboarding Settings",
    "assistant_settings": "Vimo Settings",
    "report_export": "Report export",
    "feedback_export": "Feedback export",
    "event_settings": "Event Settings",
    "programme_report_routing": "Programme report routing",
    "audit_log_settings": "Audit Log Settings",
    "audit_log_export": "Audit log export",
}
# Only these columns may be copied into target snapshots.
TARGETS = {
    "event_registration": ("event_registrations", None),
    "yvia_period_report": ("yvia_period_reports", None),
    "annual_work_plan": ("annual_work_plans", "year"),
    "upshift_monthly_report": ("upshift_monthly_reports", "month"),
    "announcement": ("announcements", "title"),
    "event": ("events", "title"),
    "event_report": ("event_reports", None),
    "service_hour_record": ("service_hour_records", None),
    "coordinator_service_contribution": ("coordinator_service_contributions", None),
    "file": ("files", "purpose"),
    "event_certificate_request": ("event_certificate_requests", None),
    "event_certificate": ("event_certificates", None),
    "organization": ("organizations", "name"),
    "organization_type": ("organization_types", "name"),
    "organization_membership": ("organization_memberships", None),
    "organization_request": ("organization_registration_requests", "organization_name"),
    "organization_registration_request": (
        "organization_registration_requests",
        "organization_name",
    ),
    "coordinator_application": ("coordinator_applications", None),
    "coordinator_application_draft": ("coordinator_application_drafts", None),
    "volunteer_application": ("volunteer_applications", None),
    "volunteer_consent": ("volunteer_consents", None),
    "qualification": ("qualifications", "name"),
    "portfolio_record": ("portfolio_records", "title"),
    "country": ("countries", "name"),
    "location": ("locations", "name"),
    "location_type": ("location_types", "name"),
    "role": ("roles", "name"),
    "resource": ("resources", "title"),
    "programme_report": ("programme_reports", "title"),
    "consolidated_report": ("consolidated_reports", "title"),
    "system_report": ("system_reports", "title"),
}
ACCOUNT_TYPES = {"user", "user_account", "user_profile"}
SUBJECT_FIELDS = {
    "event_registration": "volunteer_user_id",
    "coordinator_application": "applicant_user_id",
    "volunteer_application": "user_id",
    "volunteer_consent": "volunteer_user_id",
    "organization_membership": "user_id",
    "service_hour_record": "volunteer_user_id",
    "coordinator_service_contribution": "user_id",
}
SCOPE_TABLES = {
    "organization_id": ("organizations", "name"),
    "event_id": ("events", "title"),
    "location_id": ("locations", "name"),
    "administrative_area_id": ("locations", "name"),
}
ORGANIZATION_SCOPE_TABLES = {
    "country_id": ("countries", "name"),
    "organization_type_id": ("organization_types", "name"),
}

# Values for these keys are limited to the business states and identifiers already
# supplied at call sites. Free-text comments, credentials and file names are excluded.
SAFE_FIELDS = frozenset(
    [
        "active",
        "after",
        "added",
        "after_days",
        "archived",
        "automatic",
        "assignment_id",
        "before",
        "category",
        "changed_fields",
        "code",
        "consent_confirmed",
        "count",
        "country_id",
        "deleted_at",
        "deleted_count",
        "enabled",
        "event_id",
        "fields",
        "format",
        "form_version",
        "from",
        "generated_at",
        "is_active",
        "kind",
        "level_order",
        "location_type_id",
        "mode",
        "month",
        "organization_id",
        "parent_id",
        "password_changed",
        "permission_count",
        "permissions",
        "previous_status",
        "question_count",
        "recipient_count",
        "registration_closes_at",
        "removed",
        "request_id",
        "retention_days",
        "review_mode",
        "role",
        "role_code",
        "roles",
        "schedule",
        "scheduled_closes_at",
        "sessions_revoked",
        "source",
        "status",
        "step",
        "target_id",
        "to",
        "type",
        "version",
        "year",
        "auto_finalize_enabled",
        "auto_finalize_after_days",
        "name",
        "email",
    ]
)


ENTITY_FIELDS = {
    "event": frozenset(
        {
            "service_hours",
            "session_id",
            "start_at",
            "end_at",
            "session_count",
            "file_id",
            "registration_ids",
            "present_count",
            "absent_count",
            "previous_capacity",
            "capacity",
            "promoted_count",
        }
    ),
    "event_settings": frozenset({"minimum_gap_minutes"}),
    "event_registration": frozenset({"session_id"}),
    "user": frozenset({"previous_file_id", "avatar_file_id"}),
    "service_hour_record": frozenset({"hours", "verified_hours", "registration_id"}),
    "coordinator_service_contribution": frozenset(
        {"hours", "manages_event", "interval_count"}
    ),
    "organization": frozenset({"location_id", "organization_type_id"}),
    "organization_request": frozenset(
        {"approved_organization_id", "location_id", "organization_type_id"}
    ),
    "organization_membership": frozenset(
        {"is_primary", "previous_primary_membership_id"}
    ),
    "onboarding_policy": frozenset(
        {
            "review_destination",
            "membership_requires_verification",
            "consent_policy",
            "consent_age_threshold",
            "allow_manual_coordinator_assignment",
            "allow_public_registration",
            "allow_independent_volunteers",
            "require_verified_email_for_applications",
            "area_can_review_organizations",
            "consent_fallback",
        }
    ),
    "email_settings": frozenset(
        {
            "email_enabled",
            "email_smtp_security",
            "email_smtp_auth",
            "email_daily_limit",
            "email_rate_per_minute",
            "email_critical_inflight_reserve",
            "notification_max_inflight",
        }
    ),
}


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
            result[key] = {
                field: item
                for field, item in value.items()
                if field not in {"before", "after"}
                and approved(field)
                and safe_value(item)
            }
        elif safe_value(value):
            result[key] = value
    return result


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
            if scope is not None and (
                value := await db.scalar(
                    select(scope).where(assignment.c.id == identifier)
                )
            ):
                scope_table, scope_label = SCOPE_TABLES[scope.key]
                related = Base.metadata.tables[scope_table]
                name = await db.scalar(
                    select(related.c[scope_label]).where(related.c.id == value)
                )
                return {scope.key: str(value), "name": name}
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
    if subject and subject in result:
        account = await account_snapshot(db, uuid.UUID(result[subject]))
        result["name"] = account.get("name")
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


class AuditFields(TypedDict):
    actor_user_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: uuid.UUID
    changes: NotRequired[dict[str, Any] | None]
    outcome: NotRequired[Outcome]
    reason_code: NotRequired[str | None]
    system_name: NotRequired[str | None]
    target: NotRequired[dict[str, Any] | None]
    actor_roles: NotRequired[frozenset[str] | None]
    # Server-generated time shared with domain history; defaults to capture time.
    occurred_at: NotRequired[datetime | None]


class AuditRecorder(Protocol):
    async def __call__(
        self, db: AsyncSession, **fields: Unpack[AuditFields]
    ) -> None: ...


async def capture(db: AsyncSession, **fields: Unpack[AuditFields]) -> None:
    """Stage one event in the caller's transaction without contacting the broker."""
    event = await snapshot_event(db, **fields)
    db.add(AuditOutbox(id=event.id, payload=event.model_dump(mode="json")))


async def record_access(
    db: AsyncSession,
    actor_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    changes: dict[str, Any],
) -> None:
    """Commit evidence before returning a protected export response."""
    from app.modules.onboarding.services.common import mutation

    async with mutation(db):
        await capture(
            db,
            actor_user_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            changes=changes,
        )
