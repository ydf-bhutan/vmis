import asyncio

from sqlalchemy import select

from app.db.session import get_session_factory
from app.modules.audit_logs.services import record_audit_log
from app.modules.permissions import models as permission_models  # noqa: F401
from app.modules.roles import models as role_models  # noqa: F401
from app.modules.users.models import User


async def main() -> None:
    async with get_session_factory()() as session:
        admin = await session.scalar(
            select(User).order_by(User.created_at.asc())
        )

        if admin is None:
            raise SystemExit("No user found to use as audit actor.")

        await record_audit_log(
            session,
            actor_user_id=admin.id,
            action="APPROVED_VOLUNTEER",
            module="Volunteer Management",
            target_type="VOLUNTEER",
            target_id="VOL-2026-0124",
            status="SUCCESS",
            before_data={"status": "PENDING"},
            after_data={"status": "APPROVED"},
        )

        await record_audit_log(
            session,
            actor_user_id=admin.id,
            action="EXPORTED_RECORDS",
            module="Reports",
            target_type="REPORT",
            target_id="REPORT-001",
            status="SUCCESS",
        )

        await record_audit_log(
            session,
            actor_user_id=admin.id,
            action="FAILED_LOGIN",
            module="Authentication",
            target_type="USER",
            target_id=str(admin.id),
            status="FAILED",
        )

        await session.commit()

    print("Test audit logs created.")


if __name__ == "__main__":
    asyncio.run(main())
