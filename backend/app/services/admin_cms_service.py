"""Admin CMS service: media assets, pages (draft/publish), FAQs, team members, site settings."""

from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.core.sanitizer import sanitize_rich_text
from app.models.cms import Faq, MediaAsset, Page, SiteSetting, TeamMember
from app.schemas.admin_cms import (
    FaqCreateIn,
    FaqUpdateIn,
    MediaAssetConfirmIn,
    MediaAssetCreateIn,
    PageCreateIn,
    PageUpdateIn,
    SiteSettingUpsertIn,
    TeamMemberCreateIn,
    TeamMemberUpdateIn,
)
from app.services.audit_service import record_audit_log


# ---------------------------------------------------------------------------
# Media Assets
# ---------------------------------------------------------------------------


async def list_media_assets(
    db: AsyncSession,
    *,
    visibility: str | None,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[MediaAsset], int]:
    filters = []
    if visibility is not None:
        filters.append(MediaAsset.visibility == visibility)
    if status_filter is not None:
        filters.append(MediaAsset.status == status_filter)

    total = (
        await db.execute(select(func.count(MediaAsset.id)).where(*filters))
    ).scalar_one()
    rows = (
        await db.execute(
            select(MediaAsset)
            .where(*filters)
            .order_by(MediaAsset.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def register_media_asset(
    db: AsyncSession,
    *,
    payload: MediaAssetCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> MediaAsset:
    asset = MediaAsset(
        visibility=payload.visibility,
        storage_key=payload.storage_key,
        original_filename=payload.original_filename,
        mime_type=payload.mime_type,
        size_bytes=payload.size_bytes,
        alt_text=payload.alt_text,
        status="pending",
        uploaded_by=actor_id,
    )
    db.add(asset)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="media_asset.create",
        entity_type="media_asset",
        entity_id=asset.id,
        metadata={"visibility": asset.visibility, "mimeType": asset.mime_type},
        ip=ip,
    )
    await db.commit()
    await db.refresh(asset)
    return asset


async def confirm_media_asset(
    db: AsyncSession,
    *,
    asset_id: UUID,
    payload: MediaAssetConfirmIn,
    actor_id: UUID,
    ip: str | None,
) -> MediaAsset:
    asset = await db.get(MediaAsset, asset_id)
    if asset is None:
        raise NotFoundError("Media asset not found.")
    asset.status = "ready"
    if payload.alt_text is not None:
        asset.alt_text = payload.alt_text
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="media_asset.confirm",
        entity_type="media_asset",
        entity_id=asset.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(asset)
    return asset


async def delete_media_asset(
    db: AsyncSession,
    *,
    asset_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    asset = await db.get(MediaAsset, asset_id)
    if asset is None:
        raise NotFoundError("Media asset not found.")
    await db.delete(asset)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="media_asset.delete",
        entity_type="media_asset",
        entity_id=asset_id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Pages (Draft / Publish Workflow)
# ---------------------------------------------------------------------------


async def list_pages(
    db: AsyncSession, *, page: int, page_size: int
) -> tuple[list[Page], int]:
    total = (await db.execute(select(func.count(Page.id)))).scalar_one()
    rows = (
        await db.execute(
            select(Page)
            .order_by(Page.slug.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def get_page(db: AsyncSession, *, page_id: UUID) -> Page:
    record = await db.get(Page, page_id)
    if record is None:
        raise NotFoundError("Page not found.")
    return record


async def create_page(
    db: AsyncSession,
    *,
    payload: PageCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> Page:
    record = Page(
        slug=payload.slug,
        title=payload.title,
        draft_content=payload.draft_content,
        updated_by=actor_id,
    )
    db.add(record)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="page.create",
        entity_type="page",
        entity_id=record.id,
        metadata={"slug": record.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(record)
    return record


async def update_page(
    db: AsyncSession,
    *,
    page_id: UUID,
    payload: PageUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> Page:
    record = await get_page(db, page_id=page_id)
    if payload.title is not None:
        record.title = payload.title
    if payload.draft_content is not None:
        record.draft_content = payload.draft_content
    record.updated_by = actor_id
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="page.update",
        entity_type="page",
        entity_id=record.id,
        metadata={"slug": record.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(record)
    return record


async def publish_page(
    db: AsyncSession,
    *,
    page_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> Page:
    record = await get_page(db, page_id=page_id)
    if not isinstance(record.draft_content, dict):
        raise ConflictError("Page draft content must be a JSON object.")
    now = datetime.now(UTC)
    record.published_content = deepcopy(record.draft_content)
    record.published_at = now
    record.published_by = actor_id
    record.updated_by = actor_id
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="page.publish",
        entity_type="page",
        entity_id=record.id,
        metadata={"slug": record.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(record)
    return record


async def delete_page(
    db: AsyncSession,
    *,
    page_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    record = await get_page(db, page_id=page_id)
    slug = record.slug
    await db.delete(record)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="page.delete",
        entity_type="page",
        entity_id=page_id,
        metadata={"slug": slug},
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# FAQs
# ---------------------------------------------------------------------------


async def list_faqs(
    db: AsyncSession,
    *,
    topic: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Faq], int]:
    filters = [Faq.topic == topic] if topic is not None else []
    total = (await db.execute(select(func.count(Faq.id)).where(*filters))).scalar_one()
    rows = (
        await db.execute(
            select(Faq)
            .where(*filters)
            .order_by(Faq.topic.asc(), Faq.position.asc(), Faq.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def create_faq(
    db: AsyncSession,
    *,
    payload: FaqCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> Faq:
    faq = Faq(
        topic=payload.topic,
        question=payload.question,
        answer=sanitize_rich_text(payload.answer) or "",
        position=payload.position,
        is_published=payload.is_published,
    )
    db.add(faq)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="faq.create",
        entity_type="faq",
        entity_id=faq.id,
        metadata={"topic": faq.topic},
        ip=ip,
    )
    await db.commit()
    await db.refresh(faq)
    return faq


async def update_faq(
    db: AsyncSession,
    *,
    faq_id: UUID,
    payload: FaqUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> Faq:
    faq = await db.get(Faq, faq_id)
    if faq is None:
        raise NotFoundError("FAQ not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "answer" in updates and updates["answer"] is not None:
        updates["answer"] = sanitize_rich_text(updates["answer"])
    for key, val in updates.items():
        setattr(faq, key, val)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="faq.update",
        entity_type="faq",
        entity_id=faq.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(faq)
    return faq


async def delete_faq(
    db: AsyncSession,
    *,
    faq_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    faq = await db.get(Faq, faq_id)
    if faq is None:
        raise NotFoundError("FAQ not found.")
    await db.delete(faq)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="faq.delete",
        entity_type="faq",
        entity_id=faq_id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Team Members
# ---------------------------------------------------------------------------


async def list_team_members(
    db: AsyncSession, *, page: int, page_size: int
) -> tuple[list[TeamMember], int]:
    total = (await db.execute(select(func.count(TeamMember.id)))).scalar_one()
    rows = (
        await db.execute(
            select(TeamMember)
            .order_by(TeamMember.position.asc(), TeamMember.created_at.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def create_team_member(
    db: AsyncSession,
    *,
    payload: TeamMemberCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> TeamMember:
    member = TeamMember(
        full_name=payload.full_name,
        role_title=payload.role_title,
        bio=sanitize_rich_text(payload.bio),
        photo_asset_id=payload.photo_asset_id,
        position=payload.position,
        is_published=payload.is_published,
    )
    db.add(member)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="team_member.create",
        entity_type="team_member",
        entity_id=member.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(member)
    return member


async def update_team_member(
    db: AsyncSession,
    *,
    member_id: UUID,
    payload: TeamMemberUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> TeamMember:
    member = await db.get(TeamMember, member_id)
    if member is None:
        raise NotFoundError("Team member not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "bio" in updates:
        updates["bio"] = sanitize_rich_text(updates["bio"])
    for key, val in updates.items():
        setattr(member, key, val)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="team_member.update",
        entity_type="team_member",
        entity_id=member.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(member)
    return member


async def delete_team_member(
    db: AsyncSession,
    *,
    member_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    member = await db.get(TeamMember, member_id)
    if member is None:
        raise NotFoundError("Team member not found.")
    await db.delete(member)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="team_member.delete",
        entity_type="team_member",
        entity_id=member_id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Site Settings (Super Admin write)
# ---------------------------------------------------------------------------


async def list_site_settings(db: AsyncSession) -> list[SiteSetting]:
    rows = (
        await db.execute(select(SiteSetting).order_by(SiteSetting.key.asc()))
    ).scalars().all()
    return list(rows)


async def upsert_site_setting(
    db: AsyncSession,
    *,
    key: str,
    payload: SiteSettingUpsertIn,
    actor_id: UUID,
    ip: str | None,
) -> SiteSetting:
    setting = await db.get(SiteSetting, key)
    action = "site_setting.update"
    if setting is None:
        setting = SiteSetting(
            key=key,
            value=payload.value,
            is_public=payload.is_public,
            updated_by=actor_id,
        )
        db.add(setting)
        action = "site_setting.create"
    else:
        setting.value = payload.value
        setting.is_public = payload.is_public
        setting.updated_by = actor_id

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action=action,
        entity_type="site_setting",
        entity_id=key,
        metadata={"isPublic": payload.is_public},
        ip=ip,
    )
    await db.commit()
    await db.refresh(setting)
    return setting
