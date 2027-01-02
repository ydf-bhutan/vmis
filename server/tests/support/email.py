from contextlib import asynccontextmanager

import pytest_asyncio
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import Settings
from app.modules.emails.schemas.job import EmailEnqueue
from app.modules.emails.services import EmailService
from app.modules.permissions.models import Permission
from app.modules.roles.models import Role, RolePermission
from tests.support import onboarding as flows

api = flows.api

files_api = flows.files_api

workflow = flows.workflow


class FakeMail:
    def __init__(self, error=None):
        self.messages = []
        self.error = error
        self.closed = False

    async def send(self, message):
        if self.error:
            raise self.error
        self.messages.append(message)

    async def close(self):
        self.closed = True


@pytest_asyncio.fixture
async def mail(workflow):
    w = workflow
    w["settings"] = w["settings"].model_copy(
        update={
            "email_enabled": True,
            "email_smtp_username": "synthetic-sender@example.com",
            "email_from_address": "synthetic-sender@example.com",
            "email_smtp_password": SecretStr("test-only-app-password"),
            "email_worker_concurrency": 1,
        }
    )

    @asynccontextmanager
    async def sessions():
        yield w["db"]

    w["sessions"] = sessions
    perm = await w["db"].scalar(
        select(Permission).where(Permission.code == "communication.administer")
    )
    role = await w["db"].scalar(
        select(Role).where(Role.code == "TEST_LOCATION_MANAGER")
    )
    w["db"].add(RolePermission(role_id=role.id, permission_id=perm.id))
    await w["db"].commit()
    return w


def config(**kwargs):
    return Settings(
        _env_file=None,
        database_url="postgresql+asyncpg://test:test@localhost/test",
        jwt_secret_key="test-secret-that-is-longer-than-32-characters",
        **kwargs,
    )


async def enqueue(w, key="synthetic:test"):
    row = await EmailService(w["db"]).enqueue(
        EmailEnqueue(
            recipient_email="recipient@example.com",
            template_name="TRANSACTIONAL",
            context={"subject": "Synthetic test", "text": "<unsafe> & text"},
            idempotency_key=key,
        )
    )
    await w["db"].commit()
    return row.id
