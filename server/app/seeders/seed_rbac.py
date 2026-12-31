"""Idempotently seed RBAC permissions, built-in roles, and an initial admin."""

import asyncio
import re
from uuid import uuid4

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.modules.audit.seeds import record_seed
from app.modules.audit.services.capture import capture
from app.modules.auth.models import AuthSession
from app.modules.auth.services.security import hash_password
from app.modules.permissions.catalog import PERMISSION_GROUPS
from app.modules.permissions.models import Permission
from app.modules.roles.defaults import DEFAULT_GRANTS, SYSTEM_ROLES
from app.modules.roles.models import Role, RolePermission, UserRole
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserProfile, UserStatus

ADMIN_ROLE = "ADMIN"
PERMISSIONS = {
    code: (group.name, group.description) for code, group in PERMISSION_GROUPS.items()
}
ROLE_PERMISSIONS = DEFAULT_GRANTS
ACCESS_SEED = "Access seed"


def required_admin_settings() -> tuple[str, str, str, str, str]:
    settings = get_settings()
    values = (
        settings.admin_email,
        settings.admin_username,
        settings.admin_password,
        settings.admin_first_name,
        settings.admin_last_name,
    )
    if any(value is None or not value.strip() for value in values):
        raise SystemExit(
            "Set ADMIN_EMAIL, ADMIN_USERNAME, ADMIN_PASSWORD, "
            "ADMIN_FIRST_NAME, and ADMIN_LAST_NAME before seeding."
        )
    email, username, password, first_name, last_name = values
    assert email and username and password and first_name and last_name
    if len(password) < 12 or len(password) > 128:
        raise SystemExit("ADMIN_PASSWORD must contain 12 to 128 characters.")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{3,100}", username.strip()):
        raise SystemExit("ADMIN_USERNAME must use 3 to 100 letters, digits, _, . or -.")
    if len(email.strip()) > 255:
        raise SystemExit("ADMIN_EMAIL must be at most 255 characters.")
    if (
        not first_name.strip()
        or not last_name.strip()
        or len(first_name.strip()) > 100
        or len(last_name.strip()) > 100
    ):
        raise SystemExit("Admin names must contain 1 to 100 nonblank characters.")
    return (
        email.strip().lower(),
        username.strip().lower(),
        password,
        first_name.strip(),
        last_name.strip(),
    )


async def seed_catalog(session: AsyncSession) -> dict[str, Role]:
    created = {"permissions_created": 0, "roles_created": 0}
    permissions: dict[str, Permission] = {}
    for code, (name, description) in PERMISSIONS.items():
        category = PERMISSION_GROUPS[code].category
        module = code.partition(".")[0]
        permission = await session.scalar(
            select(Permission).where(Permission.code == code)
        )
        if permission is None:
            permission = Permission(
                code=code,
                name=name,
                description=description,
                module=module,
                category=category,
                is_active=True,
            )
            session.add(permission)
            created["permissions_created"] += 1
        else:
            permission.name = name
            permission.description = description
            permission.module = module
            permission.category = category
        permissions[code] = permission

    roles: dict[str, Role] = {}
    for code, (name, description) in SYSTEM_ROLES.items():
        role = await session.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(
                code=code,
                name=name,
                description=description,
                is_system_role=True,
                is_active=True,
            )
            session.add(role)
            created["roles_created"] += 1
            await session.flush()
            session.add_all(
                RolePermission(role_id=role.id, permission_id=permissions[key].id)
                for key in DEFAULT_GRANTS[code]
            )
        roles[code] = role

    await record_seed(
        session,
        action="REFERENCE_ACCESS_SEEDED",
        entity_type="access_import",
        counts=created,
        system_name=ACCESS_SEED,
    )
    return roles


async def seed(session: AsyncSession) -> None:
    email, username, password, first_name, last_name = required_admin_settings()
    roles = await seed_catalog(session)
    matches = list(
        (
            await session.scalars(
                select(User).where(
                    User.deleted_at.is_(None),
                    or_(
                        func.lower(User.email) == email,
                        func.lower(User.username) == username,
                    ),
                )
            )
        ).all()
    )
    if len(matches) > 1 or any(
        user.email.lower() != email or user.username.lower() != username
        for user in matches
    ):
        raise SystemExit(
            "An existing account conflicts with ADMIN_EMAIL or ADMIN_USERNAME; "
            "resolve the identity before seeding."
        )

    if matches:
        admin = matches[0]
    else:
        admin = User(
            id=uuid4(),
            email=email,
            username=username,
            password_hash=await run_in_threadpool(hash_password, password),
            status=UserStatus.ACTIVE,
        )
        admin.profile = UserProfile(first_name=first_name, last_name=last_name)
        session.add(admin)
        await session.flush()
        await capture(
            session,
            actor_user_id=None,
            system_name=ACCESS_SEED,
            action="CREATED",
            entity_type="user",
            entity_id=admin.id,
            changes={"status": admin.status.value, "role": ADMIN_ROLE},
        )

    current_role = await session.scalar(
        select(UserRole.role_id).where(UserRole.user_id == admin.id).with_for_update()
    )
    # This configured operator-controlled account is provisioned by the seeder;
    # public registrations must prove ownership through email verification.
    if admin.email_verified_at is None:
        from datetime import UTC, datetime

        timestamp = datetime.now(UTC)
        admin.email_verified_at = timestamp
        admin.auth_version = (admin.auth_version or 0) + 1
        await session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == admin.id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=timestamp)
        )
    if current_role != roles[ADMIN_ROLE].id:
        previous_role = await session.scalar(
            select(Role.code).where(Role.id == current_role)
        )
        await assign_account_role(session, admin.id, roles[ADMIN_ROLE])
        await capture(
            session,
            actor_user_id=None,
            system_name=ACCESS_SEED,
            action="ROLE_GRANTED",
            entity_type="user_role",
            entity_id=admin.id,
            changes={"role": ADMIN_ROLE, "from": previous_role},
        )
    await session.commit()


async def main() -> None:
    async with get_session_factory()() as session:
        await seed(session)
    print("RBAC permissions and roles seeded; admin role assigned.")


if __name__ == "__main__":
    asyncio.run(main())
