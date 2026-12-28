"""Upgrade VMIS and run explicitly selected production seeds."""

import argparse
import asyncio
import os

from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from alembic import command
from app.core.config import get_settings
from app.db.audit_privileges import apply_privileges
from app.db.models import register_models
from app.modules.roles.models import Role, UserRole
from app.modules.users.models import User, UserStatus
from app.seeders.seed_bhutan_locations import seed as seed_geography
from app.seeders.seed_presentation_events import seed as seed_presentation_events
from app.seeders.seed_rbac import seed, seed_catalog
from app.seeders.seed_reference_catalogs import seed as seed_reference_catalogs
from app.seeders.seed_reference_institutions import seed as seed_reference_institutions


def upgrade(connection) -> None:
    config = Config("alembic.ini")
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


async def release_database(*, create_admin: bool, seed_reference: bool) -> None:
    register_models()
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            locked = await connection.scalar(
                text("SELECT pg_try_advisory_lock(709143520723945100)")
            )
            if not locked:
                raise SystemExit("A VMIS database release is already running.")
            await connection.commit()
            await connection.run_sync(upgrade)
            protected = await apply_privileges(connection)
            await connection.commit()
            print(
                "Audit history privileges applied to the runtime roles."
                if protected
                else "The runtime database roles do not exist, so PostgreSQL does not "
                "restrict audit history writes. See docs/AUDIT_LOGGING.md."
            )
            async with AsyncSession(bind=connection, expire_on_commit=False) as session:
                admin = await session.scalar(
                    select(User.id)
                    .join(UserRole, UserRole.user_id == User.id)
                    .join(Role, Role.id == UserRole.role_id)
                    .where(
                        Role.code == "ADMIN",
                        Role.is_active.is_(True),
                        User.status == UserStatus.ACTIVE,
                        User.deleted_at.is_(None),
                        User.email_verified_at.is_not(None),
                        (
                            UserRole.expires_at.is_(None)
                            | (UserRole.expires_at > func.now())
                        ),
                    )
                    .limit(1)
                )
                if admin is None:
                    if await session.scalar(select(User.id).limit(1)) is not None:
                        raise SystemExit(
                            "This database has users and no usable administrator. "
                            "Restore administrator access through the existing recovery procedure."
                        )
                    if not create_admin:
                        raise SystemExit(
                            "Set VMIS_BOOTSTRAP_ADMIN=true and supply the initial administrator settings."
                        )
                if seed_reference:
                    await seed_geography(session)
                    await seed_reference_catalogs(session)
                    await seed_reference_institutions(session)
                if admin is None:
                    await seed(session)
                else:
                    await seed_catalog(session)
                    await session.commit()
                if (
                    os.environ.get("VMIS_SEED_PRESENTATION_EVENTS", "false").lower()
                    == "true"
                ):
                    if admin is None:
                        raise SystemExit(
                            "Presentation events require an existing administrator. Run the release again after bootstrap."
                        )
                    print(
                        "Presentation events created:",
                        await seed_presentation_events(session, admin),
                    )
        print("VMIS database is at Alembic head.")
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", required=True)
    parser.parse_args()
    asyncio.run(
        release_database(
            create_admin=os.environ.get("VMIS_BOOTSTRAP_ADMIN", "false").lower()
            == "true",
            seed_reference=os.environ.get("VMIS_SEED_REFERENCE_DATA", "false").lower()
            == "true",
        )
    )


if __name__ == "__main__":
    main()
