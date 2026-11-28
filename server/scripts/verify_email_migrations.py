"""Refuse populated tables before round-tripping the email-only migration."""

import asyncio
import subprocess
import sys

from sqlalchemy import func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import get_settings
from app.db.models import register_models
from app.modules.emails.models import EmailJob, EmailSendReservation
from app.modules.onboarding.models import WorkflowEvent


async def guard():
    url = make_url(get_settings().database_url)
    if url.host not in {"localhost", "127.0.0.1"} or not any(
        word in (url.database or "") for word in ["test", "validation"]
    ):
        raise SystemExit("Only a local disposable validation/test database is allowed")
    register_models()
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            for model in [EmailJob, EmailSendReservation]:
                if await connection.scalar(select(func.count()).select_from(model)):
                    raise SystemExit("Refusing to remove populated email tables")
            if await connection.scalar(
                select(WorkflowEvent.id)
                .where(WorkflowEvent.processed_at.is_not(None))
                .limit(1)
            ):
                raise SystemExit("Refusing to remove populated event dispatch markers")
            if (
                await connection.scalar(text("SELECT version_num FROM alembic_version"))
                != "20261006_0006"
            ):
                raise SystemExit("Expected the email head revision")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(guard())
    for command in [["downgrade", "20261006_0005"], ["upgrade", "head"], ["check"]]:
        subprocess.run([sys.executable, "-m", "alembic", *command], check=True)
    print("Guarded empty email migration round trip passed")
