import re
from pathlib import Path
from typing import get_args

from app.integrations.email import smtp
from app.modules.emails.schemas.job import TemplateName
from app.modules.emails.services import worker
from app.modules.emails.services.labels import DESCRIPTIONS, PROBLEMS, problem
from app.modules.emails.services.quota import SENDER_FAILURES


def test_every_kind_of_email_has_a_plain_description():
    assert set(DESCRIPTIONS) == set(get_args(TemplateName))


def test_every_delivery_problem_is_explained_without_codes():
    transport = Path(smtp.__file__).read_text(encoding="utf-8")
    codes = set(re.findall(r'"(SMTP_[A-Z_]+)"', transport))
    codes |= set(
        re.findall(
            r'"([A-Z]+_[A-Z_]+)"', Path(worker.__file__).read_text(encoding="utf-8")
        )
    )
    codes |= set(SENDER_FAILURES) | {"ATTEMPTS_EXHAUSTED"}
    assert len(codes) > 10
    assert codes <= set(PROBLEMS)
    for text in [*PROBLEMS.values(), problem("SOMETHING_NEW")]:
        assert text and not re.search(r"[A-Z]+_[A-Z]+", text)
    assert problem(None) is None
