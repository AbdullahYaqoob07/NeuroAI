"""Idempotent bootstrap seed script for initial super_admin, site settings, and starter pages.

Usage:
    uv run python -m scripts.seed_admin
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.permissions import UserRole
from app.db.migrations import upgrade_database
from app.db.session import build_async_engine
from app.models.cms import Page, SiteSetting
from app.models.user import User

DEFAULT_SETTINGS: list[tuple[str, object, bool]] = [
    ("contact.email", "contact@neuroai.example", True),
    ("contact.phone", "+1-555-0100", True),
    ("auth.sms_enabled", False, False),
    ("social.linkedin", "https://linkedin.com/company/neuroai-tech-solutions", True),
]

DEFAULT_PAGES: list[tuple[str, str]] = [
    ("company-story", "Our Story"),
    ("founder-bio", "Founder Biography"),
    ("privacy-policy", "Privacy Policy"),
    ("terms-of-service", "Terms of Service"),
    ("refund-policy", "Refund Policy"),
]


async def seed_initial_data() -> None:
    """Create initial super_admin, default settings, and editable pages (ON CONFLICT DO NOTHING)."""
    settings = get_settings()
    if settings.db_auto_migrate:
        await upgrade_database(settings)
    engine = build_async_engine(
        settings, url_override=settings.effective_migration_database_url
    )
    session_factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False
    )

    try:
        async with session_factory() as db:
            now = datetime.now(UTC)
            email = settings.seed_super_admin_email.strip().lower()

            user_stmt = (
                pg_insert(User)
                .values(
                    email=email,
                    first_name=settings.seed_super_admin_first_name.strip(),
                    last_name=settings.seed_super_admin_last_name.strip(),
                    role=UserRole.SUPER_ADMIN.value,
                    status="active",
                    email_verified_at=now,
                )
                .on_conflict_do_nothing(index_elements=[User.email])
            )
            await db.execute(user_stmt)

            for key, value, is_public in DEFAULT_SETTINGS:
                setting_stmt = (
                    pg_insert(SiteSetting)
                    .values(key=key, value=value, is_public=is_public)
                    .on_conflict_do_nothing(index_elements=[SiteSetting.key])
                )
                await db.execute(setting_stmt)

            for slug, title in DEFAULT_PAGES:
                page_stmt = (
                    pg_insert(Page)
                    .values(slug=slug, title=title, draft_content={"sections": []})
                    .on_conflict_do_nothing(index_elements=[Page.slug])
                )
                await db.execute(page_stmt)

            await db.commit()
            print(f"Seed complete. Super admin ensured for: {email}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed_initial_data())
