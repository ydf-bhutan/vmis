from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.knowledge.schemas.document import Title

MAX_GUIDE_CHARACTERS = 3000


class GuideGroup(StrEnum):
    ACCOUNT = "ACCOUNT"
    ACTIVITIES = "ACTIVITIES"
    PEOPLE = "PEOPLE"
    COMMUNICATION = "COMMUNICATION"
    ADMINISTRATION = "ADMINISTRATION"
    CATALOGS = "CATALOGS"


class GuideState(StrEnum):
    ORIGINAL = "ORIGINAL"
    EDITED = "EDITED"
    # Edited here, and VMIS has since changed its own text.
    UPDATE_AVAILABLE = "UPDATE_AVAILABLE"
    OFF = "OFF"


class GuideSummary(BaseModel):
    id: str
    title: str
    group: GuideGroup
    state: GuideState
    # The page the guide describes. It cannot be changed here.
    url: str
    # Only people who may open that page get the guide.
    limited: bool
    updated_at: datetime | None


class GuideRead(GuideSummary):
    content: str
    is_active: bool
    is_edited: bool
    has_update: bool
    # The text that comes with VMIS, to compare and restore.
    original_title: str
    original_content: str
    updated_by_name: str | None
    revision: int


class GuideUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    content: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=20, max_length=MAX_GUIDE_CHARACTERS
        ),
    ]
    is_active: bool
    # The revision the person was looking at; refuses to overwrite a later one.
    revision: int = Field(ge=0)


class GuideRestore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    revision: int = Field(ge=0)
