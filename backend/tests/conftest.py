"""Shared async pytest fixtures and lightweight in-memory session harness."""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

# Provide deterministic test secrets before importing app modules
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET_KEY", "a" * 64)
os.environ.setdefault("OTP_HMAC_SECRET_KEY", "b" * 64)
os.environ.setdefault("SESSION_HMAC_SECRET_KEY", "c" * 64)
os.environ.setdefault("OTP_DELIVERY_PROVIDER", "console")
os.environ.setdefault("OTP_RESEND_COOLDOWN_SECONDS", "60")

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_otp_delivery_provider
from app.core.config import Settings
from app.core.permissions import UserRole
from app.core.security import create_access_token, hash_session_token
from app.db.session import build_async_engine, get_db
from app.main import create_app
from app.models.user import Session, User


class CapturingOtpDeliveryProvider:
    """Test double that records dispatched OTP codes in memory."""

    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []

    async def send_email_otp(self, *, recipient: str, code: str, ttl_minutes: int) -> None:
        self.sent.append(
            {"recipient": recipient, "code": code, "ttl_minutes": ttl_minutes}
        )


def make_test_settings(**overrides: Any) -> Settings:
    defaults: dict[str, Any] = {
        "app_env": "test",
        "jwt_secret_key": "a" * 64,
        "otp_hmac_secret_key": "b" * 64,
        "session_hmac_secret_key": "c" * 64,
        "otp_delivery_provider": "console",
        "otp_resend_cooldown_seconds": 60,
        "otp_max_attempts": 5,
        "otp_ttl_seconds": 600,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def make_user(
    *,
    email: str,
    first_name: str,
    last_name: str = "",
    role: str = UserRole.ADMIN.value,
    status: str = "active",
    user_id: UUID | None = None,
) -> User:
    now = datetime.now(UTC)
    return User(
        id=user_id or uuid4(),
        email=email,
        first_name=first_name,
        last_name=last_name,
        role=role,
        status=status,
        email_verified_at=now if status == "active" else None,
        created_at=now,
        updated_at=now,
    )


def make_active_session(user: User, settings: Settings) -> tuple[Session, str]:
    """Create an active server-side session and matching signed JWT access token."""
    now = datetime.now(UTC)
    session = Session(
        id=uuid4(),
        user_id=user.id,
        token_hash=hash_session_token(
            f"refresh-{uuid4().hex}",
            settings.session_hmac_secret_key.get_secret_value(),
        ),
        last_seen_at=now,
        idle_expires_at=now + timedelta(minutes=30),
        absolute_expires_at=now + timedelta(hours=12),
        created_at=now,
    )
    access_token, _ = create_access_token(
        user_id=user.id,
        role=user.role,
        session_id=session.id,
        settings=settings,
    )
    return session, access_token


@pytest.fixture
def test_settings() -> Settings:
    return make_test_settings()


@pytest.fixture
def otp_capture() -> CapturingOtpDeliveryProvider:
    return CapturingOtpDeliveryProvider()


async def build_test_client(
    *,
    settings: Settings,
    db_override: Any,
    otp_provider: CapturingOtpDeliveryProvider | None = None,
) -> AsyncIterator[AsyncClient]:
    app = create_app(settings_override=settings)
    from app.core.config import get_settings

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_db] = db_override
    if otp_provider is not None:
        app.dependency_overrides[get_otp_delivery_provider] = lambda: otp_provider

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client


@pytest.fixture
async def pg_session() -> AsyncIterator[AsyncSession]:
    """Real PostgreSQL session inside one transaction that is always rolled back."""
    settings = make_test_settings()
    if not settings.test_database_url:
        pytest.skip("TEST_DATABASE_URL is not set.")
    engine = build_async_engine(settings, url_override=settings.test_database_url)
    try:
        conn = await engine.connect()
    except Exception as exc:  # noqa: BLE001
        await engine.dispose()
        pytest.skip(f"Test database unreachable: {type(exc).__name__}")
    trans = await conn.begin()
    # Service commits become savepoint releases; everything is rolled back at the end.
    session = AsyncSession(
        bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )
    try:
        yield session
    finally:
        await session.close()
        await trans.rollback()
        await conn.close()
        await engine.dispose()
