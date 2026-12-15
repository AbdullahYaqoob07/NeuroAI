"""Authentication and passwordless OTP Pydantic schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field

from app.schemas.common import CamelModel, StrictInputModel


class OtpRequestIn(StrictInputModel):
    email: EmailStr
    purpose: Literal["sign_in"] = "sign_in"


class StudentRegisterIn(StrictInputModel):
    full_name: str = Field(min_length=1, max_length=120)
    email: EmailStr


class OtpRequestOut(CamelModel):
    message: str
    expires_in_seconds: int
    resend_after_seconds: int


class OtpVerifyIn(StrictInputModel):
    email: EmailStr
    code: str = Field(pattern=r"^[0-9]{6}$")
    purpose: Literal["sign_in"] = "sign_in"


class RefreshTokenIn(StrictInputModel):
    refresh_token: str = Field(min_length=20, max_length=256)


class AuthUserOut(CamelModel):
    id: UUID
    email: str
    full_name: str
    phone_e164: str | None
    role: str
    status: str
    email_verified_at: datetime | None
    phone_verified_at: datetime | None
    last_login_at: datetime | None


class TokenPairOut(CamelModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: AuthUserOut
