"""Admin CMS router: pages, FAQs, team members, site settings, and media assets."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    PaginationParams,
    get_client_ip,
    get_pagination,
    require_permission,
)
from app.core.permissions import Permission
from app.db.session import get_db
from app.schemas.admin_cms import (
    FaqCreateIn,
    FaqOut,
    FaqUpdateIn,
    MediaAssetConfirmIn,
    MediaAssetCreateIn,
    MediaAssetOut,
    PageCreateIn,
    PageOut,
    PageUpdateIn,
    SiteSettingOut,
    SiteSettingUpsertIn,
    TeamMemberCreateIn,
    TeamMemberOut,
    TeamMemberUpdateIn,
)
from app.schemas.common import SETTING_KEY_PATTERN, PaginatedResponse
from app.services import admin_cms_service

router = APIRouter(tags=["admin-cms"])


# --- Media Assets ---


@router.get("/media-assets", response_model=PaginatedResponse[MediaAssetOut])
async def list_media_assets(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    visibility: Literal["public", "private"] | None = Query(default=None),
    status_filter: Literal["pending", "ready"] | None = Query(default=None, alias="status"),
) -> PaginatedResponse[MediaAssetOut]:
    items, total = await admin_cms_service.list_media_assets(
        db,
        visibility=visibility,
        status_filter=status_filter,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[MediaAssetOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post("/media-assets", response_model=MediaAssetOut, status_code=status.HTTP_201_CREATED)
async def create_media_asset(
    payload: MediaAssetCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MediaAssetOut:
    asset = await admin_cms_service.register_media_asset(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return MediaAssetOut.model_validate(asset)


@router.post("/media-assets/{asset_id}/confirm", response_model=MediaAssetOut)
async def confirm_media_asset(
    asset_id: UUID,
    payload: MediaAssetConfirmIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MediaAssetOut:
    asset = await admin_cms_service.confirm_media_asset(
        db, asset_id=asset_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return MediaAssetOut.model_validate(asset)


@router.delete("/media-assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_media_asset(
    asset_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_cms_service.delete_media_asset(
        db, asset_id=asset_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Pages ---


@router.get("/pages", response_model=PaginatedResponse[PageOut])
async def list_pages(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
) -> PaginatedResponse[PageOut]:
    items, total = await admin_cms_service.list_pages(
        db, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=[PageOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.get("/pages/{page_id}", response_model=PageOut)
async def get_page(
    page_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PageOut:
    return PageOut.model_validate(await admin_cms_service.get_page(db, page_id=page_id))


@router.post("/pages", response_model=PageOut, status_code=status.HTTP_201_CREATED)
async def create_page(
    payload: PageCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PageOut:
    page = await admin_cms_service.create_page(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return PageOut.model_validate(page)


@router.patch("/pages/{page_id}", response_model=PageOut)
async def update_page(
    page_id: UUID,
    payload: PageUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PageOut:
    page = await admin_cms_service.update_page(
        db, page_id=page_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return PageOut.model_validate(page)


@router.post("/pages/{page_id}/publish", response_model=PageOut)
async def publish_page(
    page_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PageOut:
    page = await admin_cms_service.publish_page(
        db, page_id=page_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return PageOut.model_validate(page)


@router.delete("/pages/{page_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_page(
    page_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_cms_service.delete_page(
        db, page_id=page_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- FAQs ---


@router.get("/faqs", response_model=PaginatedResponse[FaqOut])
async def list_faqs(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    topic: Literal["general", "solutions", "institute"] | None = Query(default=None),
) -> PaginatedResponse[FaqOut]:
    items, total = await admin_cms_service.list_faqs(
        db, topic=topic, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=[FaqOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post("/faqs", response_model=FaqOut, status_code=status.HTTP_201_CREATED)
async def create_faq(
    payload: FaqCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FaqOut:
    faq = await admin_cms_service.create_faq(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return FaqOut.model_validate(faq)


@router.patch("/faqs/{faq_id}", response_model=FaqOut)
async def update_faq(
    faq_id: UUID,
    payload: FaqUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> FaqOut:
    faq = await admin_cms_service.update_faq(
        db, faq_id=faq_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return FaqOut.model_validate(faq)


@router.delete("/faqs/{faq_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_faq(
    faq_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_cms_service.delete_faq(
        db, faq_id=faq_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Team Members ---


@router.get("/team-members", response_model=PaginatedResponse[TeamMemberOut])
async def list_team_members(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
) -> PaginatedResponse[TeamMemberOut]:
    items, total = await admin_cms_service.list_team_members(
        db, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=[TeamMemberOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post("/team-members", response_model=TeamMemberOut, status_code=status.HTTP_201_CREATED)
async def create_team_member(
    payload: TeamMemberCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TeamMemberOut:
    member = await admin_cms_service.create_team_member(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return TeamMemberOut.model_validate(member)


@router.patch("/team-members/{member_id}", response_model=TeamMemberOut)
async def update_team_member(
    member_id: UUID,
    payload: TeamMemberUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> TeamMemberOut:
    member = await admin_cms_service.update_team_member(
        db, member_id=member_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return TeamMemberOut.model_validate(member)


@router.delete("/team-members/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_team_member(
    member_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.CMS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_cms_service.delete_team_member(
        db, member_id=member_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Site Settings ---


@router.get("/site-settings", response_model=list[SiteSettingOut])
async def list_site_settings(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.SETTINGS_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[SiteSettingOut]:
    rows = await admin_cms_service.list_site_settings(db)
    return [SiteSettingOut.model_validate(row) for row in rows]


@router.put("/site-settings/{setting_key}", response_model=SiteSettingOut)
async def upsert_site_setting(
    setting_key: Annotated[str, Path(pattern=SETTING_KEY_PATTERN, max_length=120)],
    payload: SiteSettingUpsertIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.SETTINGS_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> SiteSettingOut:
    setting = await admin_cms_service.upsert_site_setting(
        db,
        key=setting_key,
        payload=payload,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return SiteSettingOut.model_validate(setting)
