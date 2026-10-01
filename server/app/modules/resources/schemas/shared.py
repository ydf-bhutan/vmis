from pydantic import BaseModel


class ResourceStatusUpdate(BaseModel):
    is_active: bool
