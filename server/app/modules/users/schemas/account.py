import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.auth.schemas.current_user import CurrentUserRead
from app.modules.users.schemas.management import UserRoleRead
from app.modules.volunteers.schemas import (
    PersonalProfileResponse,
    VolunteerProfileResponse,
)


class AccountCountry(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    iso2: str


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
    profile: PersonalProfileResponse | None
    volunteer_profile: VolunteerProfileResponse | None
    country: AccountCountry | None
    location_path: list[AccountLocation]
    membership: AccountMembership | None
    email_verified_at: datetime | None
    last_login_at: datetime | None
    password_changed_at: datetime | None
    created_at: datetime
