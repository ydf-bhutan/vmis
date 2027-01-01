"""Start the real API and provision scenario data in a fresh browser test database."""

import argparse
import asyncio
import json
import os
import re
from contextlib import suppress
from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from tests.support.environment import (
    configure_test_environment,
    validate_test_database_url,
)


async def require_empty_database(target: str) -> None:
    engine = create_async_engine(target)
    try:
        async with engine.connect() as connection:
            has_tables = await connection.scalar(
                text(
                    "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
                    "WHERE table_schema NOT IN ('information_schema', 'pg_catalog'))"
                )
            )
    finally:
        await engine.dispose()
    if has_tables:
        raise SystemExit(
            "E2E requires a fresh database. Recreate the disposable stack."
        )


async def seed_scenarios(run_id: str, password: str, projects: list[str]) -> None:
    from app.db.models import register_models
    from app.db.session import close_database_connection, get_session_factory
    from app.modules.assistant.models import (
        AssistantConversation,
        AssistantConversationTurn,
    )
    from app.modules.auth.services.security import hash_password
    from app.modules.coordinators.models import OrganizationCoordinatorAssignment
    from app.modules.emails.models import EmailJob
    from app.modules.event_types.models import EventType
    from app.modules.events.models import Event, EventRegistration, EventSession
    from app.modules.locations.models import Location, LocationType
    from app.modules.notifications.models import (
        NotificationMessage,
        NotificationReceipt,
    )
    from app.modules.organizations.models import (
        Organization,
        OrganizationMembership,
        OrganizationType,
    )
    from app.modules.resource_categories.models import ResourceCategory
    from app.modules.roles.models import Role, UserRole
    from app.modules.skills.models import Skill
    from app.modules.users.models import UserProfile
    from app.seeders.seed_bhutan_locations import seed as seed_geography
    from app.seeders.seed_organization_types import seed as seed_org_types
    from app.seeders.seed_rbac import seed_catalog
    from tests.support.browser_reviews import seed_reviews
    from tests.support.browser_roles import seed_custom_roles, seed_role_records
    from tests.support.factories import make_user

    register_models()
    now = datetime.now(UTC)
    password_hash = hash_password(password)
    try:
        async with get_session_factory()() as db:
            await seed_geography(db)
            await seed_org_types(db)
            await seed_catalog(db)
            roles = {role.code: role.id for role in await db.scalars(select(Role))}
            custom_roles = await seed_custom_roles(db)
            thimphu = (
                await db.scalars(
                    select(Location)
                    .join(LocationType, LocationType.id == Location.location_type_id)
                    .where(LocationType.code == "DZONGKHAG", Location.name == "Thimphu")
                )
            ).one()
            school = (
                await db.scalars(
                    select(OrganizationType).where(OrganizationType.code == "SCHOOL")
                )
            ).one()
            org = Organization(
                name=f"E2E Community School {run_id}",
                organization_type_id=school.id,
                location_id=thimphu.id,
                status="ACTIVE",
            )
            event_type = EventType(name="E2E Community Service", is_active=True)
            skill = Skill(name="E2E first aid", is_active=True)
            db.add_all(
                [
                    org,
                    event_type,
                    skill,
                    ResourceCategory(name="E2E Guides", is_active=True),
                ]
            )
            await db.flush()

            for project in projects:
                actors = {}
                for name in (
                    "profile",
                    "volunteer",
                    "member",
                    "affiliate",
                    "viewer",
                    "staff",
                    "coordinator",
                    "security",
                    "applicant",
                    "candidate",
                    "minor",
                    "dzongkhag",
                    "trainee",
                    *custom_roles,
                ):
                    username = f"e2e-{run_id}-{project}-{name}"
                    actor = make_user(
                        email=f"{username}@example.com",
                        username=username,
                        password_hash=password_hash,
                        volunteer_enrolled_at=now
                        if name in {"profile", "volunteer", "minor"}
                        else None,
                    )
                    db.add(actor)
                    actors[name] = actor.id
                await db.flush()
                role_codes = {
                    "staff": "ADMIN",
                    "coordinator": "CLUSTER_COORDINATOR",
                    "dzongkhag": "DZONGKHAG_COORDINATOR",
                    "profile": "VOLUNTEER",
                    "volunteer": "VOLUNTEER",
                    "minor": "VOLUNTEER",
                }
                for name, user_id in actors.items():
                    db.add_all(
                        [
                            UserRole(
                                user_id=user_id,
                                role_id=custom_roles.get(name)
                                or roles[role_codes.get(name, "USER")],
                            ),
                            UserProfile(
                                user_id=user_id,
                                first_name=(
                                    f"{name.title()} {project}"
                                    if name in {"applicant", "trainee"}
                                    else name.title()
                                ),
                                last_name="E2E",
                                date_of_birth=date(
                                    now.year - 14 if name == "minor" else 1995, 1, 1
                                ),
                                gender="OTHER",
                                phone="+97517123456",
                                location_id=thimphu.id if name == "volunteer" else None,
                                cid_status="NO_CID",
                            ),
                        ]
                    )
                db.add(
                    EmailJob(
                        idempotency_key=f"e2e-failed:{project}",
                        recipient_email=f"e2e-{run_id}-{project}-member@example.com",
                        recipient_user_id=actors["member"],
                        template_name="EVENT_REMINDER",
                        context={},
                        status="FAILED",
                        last_error_code="SMTP_RECIPIENT_REJECTED",
                    )
                )
                conversation_id = uuid4()
                appointment_org_id = uuid4()
                coordinator_org_id = uuid4()
                db.add(
                    Organization(
                        id=appointment_org_id,
                        name=f"E2E Appointment School {project} {run_id}",
                        organization_type_id=school.id,
                        location_id=thimphu.id,
                        status="ACTIVE",
                    )
                )
                completed_event_id = uuid4()
                session_start = now - timedelta(hours=4)
                db.add(
                    AssistantConversation(
                        id=conversation_id,
                        owner_id=actors["viewer"],
                        title="E2E volunteering conversation",
                        updated_at=now,
                        last_turn=1,
                    )
                )
                db.add(
                    Organization(
                        id=coordinator_org_id,
                        name=f"E2E Certificate School {project} {run_id}",
                        organization_type_id=school.id,
                        location_id=thimphu.id,
                        status="ACTIVE",
                    )
                )
                db.add(
                    Event(
                        id=completed_event_id,
                        title=f"E2E Completed service {project} {run_id}",
                        event_type_id=event_type.id,
                        created_by_user_id=actors["staff"],
                        start_at=session_start,
                        end_at=session_start + timedelta(hours=2),
                        registration_closes_at=session_start - timedelta(hours=1),
                        service_hours=2,
                        status="COMPLETED",
                        approval_status="APPROVED",
                        published_at=session_start - timedelta(days=1),
                        completed_at=session_start + timedelta(hours=2),
                    )
                )
                await db.flush()
                await seed_reviews(db, actors, appointment_org_id, skill.id, now)
                await seed_role_records(
                    db, actors, event_type.id, f"{project} {run_id}", now
                )
                db.add_all(
                    [
                        OrganizationCoordinatorAssignment(
                            user_id=actors["coordinator"],
                            organization_id=coordinator_org_id,
                            started_at=now - timedelta(days=1),
                            assigned_by_user_id=actors["staff"],
                            source="ADMIN_MANUAL",
                        ),
                        EventSession(
                            event_id=completed_event_id,
                            session_order=0,
                            session_date=(session_start + timedelta(hours=6)).date(),
                            start_at=session_start,
                            end_at=session_start + timedelta(hours=2),
                            service_hours=2,
                        ),
                        EventRegistration(
                            event_id=completed_event_id,
                            volunteer_user_id=actors["profile"],
                            registered_at=session_start - timedelta(hours=2),
                        ),
                        AssistantConversationTurn(
                            conversation_id=conversation_id,
                            id=uuid4(),
                            position=1,
                            prompt="Where can I find my volunteering history?",
                            answer="Open My Participation to see your volunteering history.",
                        ),
                        OrganizationMembership(
                            user_id=actors["member"],
                            organization_id=org.id,
                            status="ACTIVE",
                            joined_at=now,
                        ),
                        # "member" leaves this organization during the suite, so
                        # tests that need a lasting membership use "affiliate".
                        OrganizationMembership(
                            user_id=actors["affiliate"],
                            organization_id=org.id,
                            status="ACTIVE",
                            joined_at=now,
                        ),
                        OrganizationMembership(
                            user_id=actors["applicant"],
                            organization_id=org.id,
                            status="PENDING",
                        ),
                        NotificationReceipt(
                            user_id=actors["member"],
                            message=NotificationMessage(
                                idempotency_key=f"e2e-notice-{project}-{run_id}",
                                fingerprint="0" * 64,
                                type="E2E_REMINDER",
                                category="SYSTEM",
                                title="E2E onboarding reminder",
                                body="Review your programme profile.",
                                channels=["IN_APP"],
                            ),
                        ),
                        Event(
                            title=f"E2E Community Service {project} {run_id}",
                            description="<p>Practice community service together.</p>",
                            event_type_id=event_type.id,
                            created_by_user_id=actors["staff"],
                            start_at=now + timedelta(days=2),
                            end_at=now + timedelta(days=2, hours=2),
                            registration_closes_at=now + timedelta(days=1),
                            participation_format="VIRTUAL",
                            meeting_platform="GOOGLE_MEET",
                            meeting_link="https://meet.google.com/abc-defg-hij",
                            capacity=10,
                            service_hours=2,
                            status="OPEN",
                            approval_status="APPROVED",
                            published_at=now,
                        ),
                    ]
                )
            await db.commit()
    finally:
        await close_database_connection()


async def serve_browser_api(port: int) -> None:
    import uvicorn

    from app.db.session import get_session_factory
    from app.modules.audit.services.ingestion import drain_batch
    from app.modules.events.services.certificate_generation import (
        reconcile_certificates,
    )

    async def generate_certificates():
        while True:
            async with get_session_factory()() as db:
                await reconcile_certificates(db)
            await asyncio.sleep(1)

    async def record_audit_events():
        while True:
            async with get_session_factory()() as db:
                await drain_batch(db)
            await asyncio.sleep(1)

    # Exercise the same durable workers without requiring Redis or SMTP in E2E.
    workers = [
        asyncio.create_task(generate_certificates()),
        asyncio.create_task(record_audit_events()),
    ]
    try:
        await uvicorn.Server(
            uvicorn.Config(
                "app.main:app", host="127.0.0.1", port=port, access_log=False
            )
        ).serve()
    finally:
        for worker in workers:
            worker.cancel()
            with suppress(asyncio.CancelledError):
                await worker


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    args = parser.parse_args()
    target = os.environ.get("TEST_DATABASE_URL", "")
    try:
        validate_test_database_url(target)
        db_url = make_url(target)
        if db_url.host != "127.0.0.1" or not re.fullmatch(
            r"vmis_test_e2e(?:_[a-z0-9_]+)?", db_url.database or ""
        ):
            raise ValueError
    except ValueError:
        parser.error(
            "Set TEST_DATABASE_URL to a fresh local PostgreSQL database named "
            "vmis_test_e2e or vmis_test_e2e_<suffix> on 127.0.0.1 (postgresql+asyncpg)."
        )

    run_id = os.environ.get("VMIS_E2E_RUN_ID", "")
    password = os.environ.get("VMIS_E2E_FIXTURE_PASSWORD", "")
    signing_key = os.environ.get("VMIS_E2E_SIGNING_KEY", "")
    client_origin = os.environ.get("VMIS_E2E_CLIENT_ORIGIN", "")
    projects = os.environ.get("VMIS_E2E_PROJECTS", "").split(",")
    if (
        not re.fullmatch(r"[0-9a-f]{12}", run_id)
        or not re.fullmatch(r"[0-9a-f-]{36}", password)
        or not re.fullmatch(r"[0-9a-f-]{72}", signing_key)
        or not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", client_origin)
        or not all(re.fullmatch(r"[a-z-]{1,20}", name) for name in projects)
        or len(set(projects)) != len(projects)
    ):
        parser.error("Start the E2E API through the VMIS Playwright configuration.")

    configure_test_environment()
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    certificate_key = Ed25519PrivateKey.generate().private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )
    os.environ.update(
        JWT_SECRET_KEY=signing_key,
        CERTIFICATE_SIGNING_PRIVATE_KEY_PEM=certificate_key.decode(),
        FRONTEND_URL=client_origin,
        CORS_ORIGINS=json.dumps([client_origin]),
        REFRESH_COOKIE_SECURE="false",
        NOTIFICATIONS_ENABLED="false",
        ONBOARDING_ALLOW_INDEPENDENT_VOLUNTEERS="true",
        ONBOARDING_CONSENT_POLICY="UNDER_AGE",
    )

    from alembic.config import Config

    from alembic import command

    asyncio.run(require_empty_database(target))
    command.upgrade(Config("alembic.ini"), "head")
    asyncio.run(seed_scenarios(run_id, password, projects))
    asyncio.run(serve_browser_api(args.port))


if __name__ == "__main__":
    main()
