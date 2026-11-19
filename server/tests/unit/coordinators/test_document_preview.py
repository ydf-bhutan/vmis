import uuid
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.modules.coordinators.routers import applications
from app.modules.onboarding.services.common import WorkflowActor


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["supporting", "psea"])
@pytest.mark.parametrize("preview", [False, True])
async def test_preview_authorizes_exact_application_file(monkeypatch, kind, preview):
    owner = uuid.uuid4()
    ids = {"supporting": uuid.uuid4(), "psea": uuid.uuid4()}
    row = SimpleNamespace(
        applicant_user_id=owner,
        supporting_file_id=ids["supporting"],
        psea_certificate_file_id=ids["psea"],
    )
    monkeypatch.setattr(applications.org_repo, "get", AsyncMock(return_value=row))
    files = SimpleNamespace(create_domain_download_url=AsyncMock(return_value="url"))
    actor = WorkflowActor(owner, frozenset(), frozenset(), True)
    await applications.document(
        uuid.uuid4(),
        document_kind=kind,
        preview=preview,
        actor=actor,
        db=AsyncMock(),
        files=files,
    )
    args = files.create_domain_download_url.call_args
    assert args.args[0] == ids[kind]
    assert args.kwargs["preview"] is preview
    assert await args.kwargs["authorize"](SimpleNamespace(id=ids[kind]))
    assert not await args.kwargs["authorize"](SimpleNamespace(id=uuid.uuid4()))


@pytest.mark.asyncio
async def test_preview_rejects_unrelated_user(monkeypatch):
    row = SimpleNamespace(applicant_user_id=uuid.uuid4())
    monkeypatch.setattr(applications.org_repo, "get", AsyncMock(return_value=row))
    files = SimpleNamespace(create_domain_download_url=AsyncMock())
    actor = WorkflowActor(uuid.uuid4(), frozenset(), frozenset(), True)
    with pytest.raises(HTTPException) as error:
        await applications.document(
            uuid.uuid4(),
            document_kind="supporting",
            preview=True,
            actor=actor,
            db=AsyncMock(),
            files=files,
        )
    assert error.value.status_code == 403
    files.create_domain_download_url.assert_not_awaited()
