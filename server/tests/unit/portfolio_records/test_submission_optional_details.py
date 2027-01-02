import uuid

import pytest
from pydantic import ValidationError

from app.modules.portfolio_records.schemas.portfolio_record import CreateSubmission


def test_achievement_does_not_require_issuer_or_date():
    row = CreateSubmission(
        kind="ACHIEVEMENT",
        category_id=uuid.uuid4(),
        title="Award",
        document_file_id=uuid.uuid4(),
        request_id=uuid.uuid4(),
    )
    assert row.issuer is None and row.achieved_on is None


def test_achievement_rejects_future_date_when_provided():
    with pytest.raises(ValidationError):
        CreateSubmission(
            kind="ACHIEVEMENT",
            category_id=uuid.uuid4(),
            title="Award",
            document_file_id=uuid.uuid4(),
            request_id=uuid.uuid4(),
            achieved_on="2999-01-01",
        )
