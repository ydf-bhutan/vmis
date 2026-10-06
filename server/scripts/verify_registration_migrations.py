"""Round-trip registration-only columns on an empty disposable test database."""

import asyncio
import subprocess
import sys

from sqlalchemy import or_, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.coordinators.models import CoordinatorApplication
from app.modules.users.models import UserProfile
from app.modules.volunteers.models import VolunteerProfile


async def guard():
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"} or not any(
        word in (url.database or "") for word in ["test", "validation"]
    ):
        raise SystemExit(
            "Registration round trip requires a local disposable test database"
        )
    register_models()
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            for statement in [
                select(UserProfile.user_id).where(
                    or_(
                        UserProfile.marital_status.is_not(None),
                        UserProfile.qualification.is_not(None),
                        UserProfile.address_text.is_not(None),
                    )
                ),
                select(VolunteerProfile.id).where(
                    VolunteerProfile.volunteer_term.is_not(None)
                ),
                select(CoordinatorApplication.id).where(
                    CoordinatorApplication.psea_certificate_file_id.is_not(None)
                ),
            ]:
                if await connection.scalar(statement.limit(1)):
                    raise SystemExit(
                        "Registration fields contain data; downgrade refused"
                    )
            if (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                != "20261006_0007"
            ):
                raise SystemExit("Expected registration head revision")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(guard())
    for command in [["downgrade", "20261006_0006"], ["upgrade", "head"], ["check"]]:
        subprocess.run([sys.executable, "-m", "alembic", *command], check=True)
    print("Registration migration round trip passed on empty disposable fields")
