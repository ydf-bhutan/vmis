import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.modules.onboarding.schemas.status import EmailVerificationResponse


class VerificationSessionRead(BaseModel):
    user_id: uuid.UUID
    email: EmailStr
    verification_token: str
    email_verified: bool
    challenge: EmailVerificationResponse | None = None
    registration_intent: Literal["volunteer", "cluster", "dzongkhag"] = "volunteer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class VerificationSessionRequest(LoginRequest):
    registration_intent: Literal["volunteer", "cluster", "dzongkhag"] = "volunteer"


class TokenData(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class PasswordRecoveryRequest(BaseModel):
    email: EmailStr


class SetPasswordRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=12, max_length=128)


class ChangePasswordRequest(BaseModel):
    # Password whitespace is significant; never apply the profile Input model.
    model_config = {"extra": "forbid"}
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=12, max_length=128)


class MfaPassword(BaseModel):
    model_config = {"extra": "forbid"}
    current_password: str = Field(min_length=1, max_length=128)


class MfaCode(BaseModel):
    model_config = {"extra": "forbid"}
    code: str = Field(min_length=6, max_length=64)


class MfaDisable(MfaPassword, MfaCode):
    pass


class MfaLogin(MfaCode):
    challenge_token: str = Field(min_length=50, max_length=128)


class MfaChallenge(BaseModel):
    challenge_token: str


class MfaState(BaseModel):
    enabled: bool
    available: bool


class MfaSetup(BaseModel):
    secret: str
    qr_png: str


class MfaRecovery(TokenData):
    recovery_codes: list[str]
