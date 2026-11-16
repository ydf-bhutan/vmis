from typing import Annotated

from pydantic import BaseModel, EmailStr, Field, StringConstraints

from app.shared.workflow_schemas import Input


class UserDelete(Input):
    confirmation_email: EmailStr = Field(max_length=255)
    reason: Annotated[str, StringConstraints(min_length=3, max_length=1000)]


class SelfDelete(BaseModel):
    model_config = {"extra": "forbid"}
    current_password: str = Field(min_length=1, max_length=128)
