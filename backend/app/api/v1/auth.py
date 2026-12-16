"""Password and email OTP authentication and revocable session endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    get_client_ip,
    get_current_auth,
    get_otp_delivery_provider,
)
from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.auth import (
    AuthUserOut,
    OtpRequestIn,
    OtpRequestOut,
    OtpVerifyIn,
    RefreshTokenIn,
    StudentRegisterIn,
    TokenPairOut,
)
from app.schemas.common import MessageResponse
from app.services import auth_service
from app.services.otp_delivery import OtpDeliveryProvider

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=OtpRequestOut, status_code=status.HTTP_200_OK)
async def register_student(
    payload: StudentRegisterIn,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    delivery_provider: Annotated[OtpDeliveryProvider, Depends(get_otp_delivery_provider)],
) -> OtpRequestOut:
    """Student sign-up. Verify the emailed code with /auth/otp/verify to activate and sign in."""
    return await auth_service.register_student(
        db,
        first_name=payload.first_name,
        last_name=payload.last_name,
        email=str(payload.email),
        request_ip=get_client_ip(request),
        settings=settings,
        delivery_provider=delivery_provider,
    )


@router.post("/otp/request", response_model=OtpRequestOut, status_code=status.HTTP_200_OK)
async def request_otp(
    payload: OtpRequestIn,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    delivery_provider: Annotated[OtpDeliveryProvider, Depends(get_otp_delivery_provider)],
) -> OtpRequestOut:
    return await auth_service.request_email_otp(
        db,
        email=str(payload.email),
        purpose=payload.purpose,
        request_ip=get_client_ip(request),
        settings=settings,
        delivery_provider=delivery_provider,
    )


@router.post("/otp/verify", response_model=TokenPairOut, status_code=status.HTTP_200_OK)
async def verify_otp(
    payload: OtpVerifyIn,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenPairOut:
    return await auth_service.verify_email_otp(
        db,
        email=str(payload.email),
        code=payload.code,
        password=payload.password.get_secret_value(),
        portal=payload.portal,
        purpose=payload.purpose,
        request_ip=get_client_ip(request),
        user_agent=request.headers.get("User-Agent"),
        settings=settings,
    )


@router.post("/refresh", response_model=TokenPairOut, status_code=status.HTTP_200_OK)
async def refresh_token(
    payload: RefreshTokenIn,
    request: Request,
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenPairOut:
    return await auth_service.refresh_auth_session(
        db,
        refresh_token=payload.refresh_token,
        request_ip=get_client_ip(request),
        settings=settings,
    )


@router.post("/logout", response_model=MessageResponse, status_code=status.HTTP_200_OK)
async def logout(
    request: Request,
    auth: Annotated[AuthContext, Depends(get_current_auth)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    await auth_service.logout_session(
        db,
        session_id=auth.session_id,
        actor_user_id=auth.user.id,
        request_ip=get_client_ip(request),
    )
    return MessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=AuthUserOut)
async def get_me(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
) -> AuthUserOut:
    return AuthUserOut.model_validate(auth.user)
