"""FastAPI dependencies for authentication, RBAC guards, pagination, and client metadata."""

from __future__ import annotations

import ipaddress
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import STAFF_ROLES, Permission, UserRole, has_permission
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import Session, User
from app.services.otp_delivery import OtpDeliveryProvider, build_otp_delivery_provider

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Verified authenticated user and backing server-side session."""

    user: User
    session_id: UUID


@dataclass(frozen=True, slots=True)
class PaginationParams:
    page: int
    page_size: int


def get_client_ip(request: Request) -> str | None:
    """Extract a validated client IP string compatible with PostgreSQL INET."""
    forwarded = request.headers.get("X-Forwarded-For")
    candidate = forwarded.split(",")[0].strip() if forwarded else None
    if not candidate and request.client is not None:
        candidate = request.client.host
    if not candidate:
        return None
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def get_pagination(
    settings: Annotated[Settings, Depends(get_settings)],
    page: int = Query(default=1, ge=1),
    page_size: int | None = Query(default=None, alias="pageSize", ge=1),
) -> PaginationParams:
    resolved_size = page_size if page_size is not None else settings.default_page_size
    resolved_size = min(resolved_size, settings.max_page_size)
    return PaginationParams(page=page, page_size=resolved_size)


def get_otp_delivery_provider(
    settings: Annotated[Settings, Depends(get_settings)],
) -> OtpDeliveryProvider:
    return build_otp_delivery_provider(settings)


async def get_current_auth(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext:
    """Authenticate Bearer JWT and verify its revocable server-side session."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing bearer authentication token.")

    payload = decode_access_token(credentials.credentials, settings)
    now = datetime.now(UTC)

    session = await db.get(Session, payload.session_id)
    if (
        session is None
        or session.user_id != payload.user_id
        or session.revoked_at is not None
        or session.idle_expires_at <= now
        or session.absolute_expires_at <= now
    ):
        raise UnauthorizedError("Session is expired or has been revoked.")

    user = await db.get(User, payload.user_id)
    if (
        user is None
        or user.status != "active"
        or user.deleted_at is not None
        or user.role != payload.role
    ):
        raise UnauthorizedError("Account is inactive or credentials are stale.")

    return AuthContext(user=user, session_id=session.id)


async def require_staff(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
) -> AuthContext:
    """Closed-by-default staff guard applied across the entire /admin router tree."""
    if auth.user.role not in {role.value for role in STAFF_ROLES}:
        raise ForbiddenError("Staff privileges are required for this endpoint.")
    return auth


async def require_student(
    auth: Annotated[AuthContext, Depends(get_current_auth)],
) -> AuthContext:
    """Closed-by-default guard for the /student tree. Staff use a separate student account."""
    if auth.user.role != UserRole.STUDENT.value:
        raise ForbiddenError("A student account is required for this endpoint.")
    return auth


def require_permission(permission: Permission) -> Callable[..., AuthContext]:
    """Dependency factory verifying a granular resource:action RBAC permission."""

    async def _guard(
        auth: Annotated[AuthContext, Depends(get_current_auth)],
    ) -> AuthContext:
        if not has_permission(auth.user.role, permission):
            raise ForbiddenError(f"Missing required permission: {permission.value}.")
        return auth

    return _guard
