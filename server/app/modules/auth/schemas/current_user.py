from pydantic import ConfigDict

from app.modules.users.schemas import UserRead


class CurrentUserRead(UserRead):
    """Authenticated user data with effective authorization permissions."""

    model_config = ConfigDict(from_attributes=True)

    permissions: list[str]
