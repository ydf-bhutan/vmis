from typing import Annotated

from pydantic import EmailStr, Field, StringConstraints

from app.shared.workflow_schemas import Input


class UserDelete(Input):
    confirmation_email: EmailStr = Field(max_length=255)
    reason: Annotated[str, StringConstraints(min_length=3, max_length=1000)]
