"""AsyncPG SQLAlchemy 2.0 engine, connection pool, and session dependency."""

from __future__ import annotations

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import Settings, get_settings
from app.db.base import DB_SEARCH_PATH

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def build_async_engine(settings: Settings, *, url_override: str | None = None) -> AsyncEngine:
    """Construct a pooled asyncpg SQLAlchemy engine."""
    return create_async_engine(
        url_override or settings.database_url,
        connect_args={"server_settings": {"search_path": DB_SEARCH_PATH}},
        echo=settings.db_echo,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        pool_recycle=settings.db_pool_recycle_seconds,
        pool_pre_ping=True,
    )


def init_db_engine(settings: Settings | None = None) -> AsyncEngine:
    """Initialize module-level async engine and sessionmaker during lifespan startup."""
    global _engine, _session_factory
    cfg = settings or get_settings()
    if _engine is None:
        _engine = build_async_engine(cfg)
        _session_factory = async_sessionmaker(
            bind=_engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _engine


async def dispose_db_engine() -> None:
    """Gracefully dispose the async connection pool on FastAPI shutdown."""
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
        _session_factory = None


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """Return initialized session factory, creating lazily if needed."""
    if _session_factory is None:
        init_db_engine()
    assert _session_factory is not None
    return _session_factory


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency yielding a request-scoped AsyncSession."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def check_db_health(session: AsyncSession) -> bool:
    """Verify PostgreSQL connectivity via a lightweight SELECT 1 probe."""
    result = await session.execute(text("SELECT 1"))
    return result.scalar_one() == 1
