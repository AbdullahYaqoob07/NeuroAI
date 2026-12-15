"""Admin CMS, media assets, FAQs, team members, and site settings schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import CamelModel, SETTING_KEY_PATTERN, SLUG_PATTERN, StrictInputModel


class MediaAssetCreateIn(StrictInputModel):
    visibility: Literal["public", "private"]
    storage_key: str = Field(min_length=3, max_length=512)
    original_filename: str = Field(min_length=1, max_length=255)
    mime_type: str = Field(min_length=3, max_length=128)
    size_bytes: int = Field(gt=0, le=104_857_600)
    alt_text: str | None = Field(default=None, max_length=300)


class MediaAssetConfirmIn(StrictInputModel):
    alt_text: str | None = Field(default=None, max_length=300)


class MediaAssetOut(CamelModel):
    id: UUID
    visibility: str
    storage_key: str
    original_filename: str
    mime_type: str
    size_bytes: int
    alt_text: str | None
    status: str
    uploaded_by: UUID
    created_at: datetime
    updated_at: datetime


class PageCreateIn(StrictInputModel):
    slug: str = Field(pattern=SLUG_PATTERN, max_length=120)
    title: str = Field(min_length=1, max_length=160)
    draft_content: dict[str, Any] = Field(default_factory=lambda: {"sections": []})


class PageUpdateIn(StrictInputModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    draft_content: dict[str, Any] | None = None


class PageOut(CamelModel):
    id: UUID
    slug: str
    title: str
    draft_content: dict[str, Any]
    published_content: dict[str, Any] | None
    published_at: datetime | None
    published_by: UUID | None
    updated_by: UUID | None
    created_at: datetime
    updated_at: datetime


class FaqCreateIn(StrictInputModel):
    topic: Literal["general", "solutions", "institute"]
    question: str = Field(min_length=1, max_length=500)
    answer: str = Field(min_length=1, max_length=10_000)
    position: int = Field(default=0, ge=0)
    is_published: bool = False


class FaqUpdateIn(StrictInputModel):
    topic: Literal["general", "solutions", "institute"] | None = None
    question: str | None = Field(default=None, min_length=1, max_length=500)
    answer: str | None = Field(default=None, min_length=1, max_length=10_000)
    position: int | None = Field(default=None, ge=0)
    is_published: bool | None = None


class FaqOut(CamelModel):
    id: UUID
    topic: str
    question: str
    answer: str
    position: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class TeamMemberCreateIn(StrictInputModel):
    full_name: str = Field(min_length=1, max_length=120)
    role_title: str = Field(min_length=1, max_length=120)
    bio: str | None = Field(default=None, max_length=5000)
    photo_asset_id: UUID | None = None
    position: int = Field(default=0, ge=0)
    is_published: bool = False


class TeamMemberUpdateIn(StrictInputModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    role_title: str | None = Field(default=None, min_length=1, max_length=120)
    bio: str | None = Field(default=None, max_length=5000)
    photo_asset_id: UUID | None = None
    position: int | None = Field(default=None, ge=0)
    is_published: bool | None = None


class TeamMemberOut(CamelModel):
    id: UUID
    full_name: str
    role_title: str
    bio: str | None
    photo_asset_id: UUID | None
    position: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class SiteSettingUpsertIn(StrictInputModel):
    value: Any
    is_public: bool = False


class SiteSettingCreateIn(SiteSettingUpsertIn):
    key: str = Field(pattern=SETTING_KEY_PATTERN, max_length=120)


class SiteSettingOut(CamelModel):
    key: str
    value: Any
    is_public: bool
    updated_by: UUID | None
    created_at: datetime
    updated_at: datetime
