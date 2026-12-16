"""Apply schema migrations using the database owner's connection."""

from pathlib import Path

from alembic.config import Config
from sqlalchemy.engine import Connection

from alembic import command
from app.core.config import Settings
from app.db.session import build_async_engine

_MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "alembic"


def upgrade_connection(connection: Connection) -> None:
    config = Config()
    config.set_main_option("script_location", str(_MIGRATIONS_DIR))
    config.attributes["connection"] = connection
    command.upgrade(config, "head")


async def upgrade_database(settings: Settings) -> None:
    engine = build_async_engine(settings, url_override=settings.effective_migration_database_url)
    try:
        async with engine.begin() as connection:
            await connection.run_sync(upgrade_connection)
    finally:
        await engine.dispose()
