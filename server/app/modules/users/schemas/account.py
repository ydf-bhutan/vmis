import uuid
from datetime import datetime

from pydantic import BaseModel

from app.modules.auth.schemas.current_user import CurrentUserRead
from app.modules.users.schemas.management import UserRoleRead


class AccountLocation(BaseModel):
    id: uuid.UUID
    name: str
    type_code: str
    type_name: str


class AccountMembership(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    status: str


class AccountSettingsRead(BaseModel):
    account: CurrentUserRead
    roles: list[UserRoleRead]
    email_verified_at: datetime | None
    last_login_at: datetime | None
    password_changed_at: datetime | None
    created_at: datetime
    # The account cannot be deleted while nobody else can administer VMIS.
    is_only_administrator: bool = False
