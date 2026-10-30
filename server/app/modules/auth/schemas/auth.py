import uuid

from pydantic import BaseModel, EmailStr, Field


class VerificationSessionRead(BaseModel):
    user_id: uuid.UUID
    email: EmailStr
    verification_token: str
    email_verified: bool


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenData(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class SetPasswordRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=12, max_length=128)


class ChangePasswordRequest(BaseModel):
    # Password whitespace is significant; never apply the profile Input model.
    model_config = {"extra": "forbid"}
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)
