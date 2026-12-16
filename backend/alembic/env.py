"""Async Alembic migration environment targeting PostgreSQL 18 via asyncpg."""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

import app.models  # noqa: F401  # Register all ORM models on Base.metadata
from alembic import context
from app.core.config import get_settings
from app.db.base import DB_SEARCH_PATH, Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _get_migration_url() -> str:
    settings = get_settings()
    return settings.effective_migration_database_url


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (--sql)."""
    context.configure(
        url=_get_migration_url(),
        target_metadata=target_metadata,
        version_table_schema="public",
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        version_table_schema="public",
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        # Serialize migration runners when several workers start together.
        connection.execute(text("SELECT pg_advisory_xact_lock(740192632)"))
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine and apply pending migrations."""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _get_migration_url()

    connectable = async_engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        connect_args={"server_settings": {"search_path": DB_SEARCH_PATH}},
    )

    try:
        async with connectable.begin() as connection:
            await connection.run_sync(_do_run_migrations)
    finally:
        await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connection = config.attributes.get("connection")
    if connection is None:
        asyncio.run(run_async_migrations())
    else:
        _do_run_migrations(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
