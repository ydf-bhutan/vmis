import uuid

from pydantic import ConfigDict, Field

from app.modules.users.schemas import UserRead
from app.modules.users.schemas.appearance import Appearance


class CurrentUserRead(UserRead):
    """Authenticated user data with effective authorization permissions."""

    model_config = ConfigDict(from_attributes=True)

    permissions: list[str]
    role_codes: list[str] = Field(default_factory=list)
    first_name: str | None = None
    last_name: str | None = None
    full_name: str | None = None
    avatar_file_id: uuid.UUID | None = None
    appearance: Appearance | None = None
