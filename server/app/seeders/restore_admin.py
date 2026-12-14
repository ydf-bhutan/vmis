"""Narrowly restore one configured administrator account by user UUID."""

import argparse
import asyncio
import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload
from starlette.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.db.session import get_session_factory
from app.modules.auth.services.password_attempts import reset_password_attempts
from app.modules.auth.services.security import hash_password
from app.modules.permissions import models as permission_models  # noqa: F401
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from app.modules.roles.repositories.roles import assign_account_role
from app.modules.users.models import User, UserStatus


async def restore_admin(
    user_id: uuid.UUID, *, restore_role_management: bool = False
) -> None:
    settings = get_settings()
    required = {
        "ADMIN_EMAIL": settings.admin_email,
        "ADMIN_USERNAME": settings.admin_username,
        "ADMIN_PASSWORD": settings.admin_password,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise SystemExit(f"Missing required settings: {', '.join(missing)}")

    email = str(settings.admin_email).strip().lower()
    username = str(settings.admin_username).strip().lower()
    password = str(settings.admin_password)

    async with get_session_factory()() as session:
        user = await session.scalar(
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.profile))
            .with_for_update()
        )
        if user is None:
            raise SystemExit(f"User {user_id} does not exist; no changes made")
        if user.deleted_at is not None:
            raise SystemExit("Deleted accounts cannot be restored; no changes made")

        conflict = await session.scalar(
            select(User).where(
                User.id != user_id,
                User.deleted_at.is_(None),
                or_(
                    func.lower(User.email) == email,
                    func.lower(User.username) == username,
                ),
            )
        )
        if conflict is not None:
            raise SystemExit(
                "Configured ADMIN_EMAIL or ADMIN_USERNAME belongs to another user; "
                "no changes made"
            )

        admin_role = await session.scalar(
            select(Role).where(Role.code == "ADMIN").with_for_update()
        )
        if admin_role is None:
            raise SystemExit("ADMIN role does not exist; no changes made")

        user.email = email
        user.username = username
        user.password_hash = await run_in_threadpool(hash_password, password)
        user.status = UserStatus.ACTIVE
        reset_password_attempts(user)
        if settings.admin_first_name:
            user.profile.first_name = settings.admin_first_name.strip()
        if settings.admin_last_name:
            user.profile.last_name = settings.admin_last_name.strip()

        await assign_account_role(session, user.id, admin_role)
        if restore_role_management:
            permission_ids = await session.scalars(
                select(Permission.id).where(
                    Permission.code.in_({"access.view", "access.manage"}),
                    Permission.is_active.is_(True),
                )
            )
            for permission_id in permission_ids:
                if (
                    await session.get(RolePermission, (admin_role.id, permission_id))
                    is None
                ):
                    session.add(
                        RolePermission(
                            role_id=admin_role.id, permission_id=permission_id
                        )
                    )
        await session.commit()

    print(f"Administrator {user_id} restored successfully")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("user_id", type=uuid.UUID)
    parser.add_argument(
        "--restore-role-management",
        action="store_true",
        help="Restore the shared Administrator grants for viewing and editing roles.",
    )
    args = parser.parse_args()
    asyncio.run(
        restore_admin(
            args.user_id, restore_role_management=args.restore_role_management
        )
    )


if __name__ == "__main__":
    main()
