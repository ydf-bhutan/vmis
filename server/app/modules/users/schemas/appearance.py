from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, ValidationError


class Appearance(BaseModel):
    """Display preferences an account chooses for its own signed-in pages."""

    model_config = ConfigDict(extra="forbid")

    theme: Literal["system", "light", "dark"]
    text_size: Literal["small", "default", "large", "extra_large"]
    reduce_motion: bool
    # Choices saved before these settings existed do not have them.
    seasonal_effects: bool = False
    season: Literal["auto", "winter", "spring", "summer", "autumn"] = "auto"


def stored_appearance(value: dict[str, Any] | None) -> Appearance | None:
    """Read a saved value; one this version cannot read must not block sign-in."""
    if value is None:
        return None
    try:
        return Appearance.model_validate(value)
    except ValidationError:
        return None
