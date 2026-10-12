import uuid

from pydantic import ConfigDict

from app.modules.users.schemas import UserRead


class CurrentUserRead(UserRead):
    """Authenticated user data with effective authorization permissions."""

    model_config = ConfigDict(from_attributes=True)

    permissions: list[str]
    first_name: str | None = None
    middle_name: str | None = None
    last_name: str | None = None
    full_name: str | None = None
    avatar_file_id: uuid.UUID | None = None
