"""Admin NeuroAI Institute LMS schemas: categories, courses, modules, lessons, materials."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.schemas.common import CamelModel, HTTPS_URL_PATTERN, SLUG_PATTERN, StrictInputModel


class CourseCategoryCreateIn(StrictInputModel):
    slug: str = Field(pattern=SLUG_PATTERN, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    position: int = Field(default=0, ge=0)
    is_published: bool = False


class CourseCategoryUpdateIn(StrictInputModel):
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=120)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=2000)
    position: int | None = Field(default=None, ge=0)
    is_published: bool | None = None


class CourseCategoryOut(CamelModel):
    id: UUID
    slug: str
    name: str
    description: str | None
    position: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class CourseCreateIn(StrictInputModel):
    category_id: UUID | None = None
    slug: str = Field(pattern=SLUG_PATTERN, max_length=120)
    title: str = Field(min_length=1, max_length=160)
    summary: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=30_000)
    format: Literal["recorded", "live", "hybrid"] = "recorded"
    duration_text: str | None = Field(default=None, max_length=80)
    price_cents: int | None = Field(default=None, ge=50)
    currency: Literal["USD"] = "USD"
    thumbnail_asset_id: UUID | None = None
    live_schedule: str | None = Field(default=None, max_length=500)
    live_join_url: str | None = Field(default=None, pattern=HTTPS_URL_PATTERN, max_length=500)


class CourseUpdateIn(StrictInputModel):
    category_id: UUID | None = None
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=120)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    summary: str | None = Field(default=None, max_length=300)
    description: str | None = Field(default=None, max_length=30_000)
    format: Literal["recorded", "live", "hybrid"] | None = None
    duration_text: str | None = Field(default=None, max_length=80)
    price_cents: int | None = Field(default=None, ge=50)
    thumbnail_asset_id: UUID | None = None
    live_schedule: str | None = Field(default=None, max_length=500)
    live_join_url: str | None = Field(default=None, pattern=HTTPS_URL_PATTERN, max_length=500)


class CourseOut(CamelModel):
    id: UUID
    category_id: UUID | None
    slug: str
    title: str
    summary: str | None
    description: str | None
    format: str
    duration_text: str | None
    price_cents: int | None
    currency: str
    thumbnail_asset_id: UUID | None
    status: str
    live_schedule: str | None
    live_join_url: str | None
    published_at: datetime | None
    archived_at: datetime | None
    created_by: UUID
    updated_by: UUID | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class CourseModuleCreateIn(StrictInputModel):
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    position: int = Field(ge=1)
    is_published: bool = False


class CourseModuleUpdateIn(StrictInputModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    position: int | None = Field(default=None, ge=1)
    is_published: bool | None = None


class CourseModuleOut(CamelModel):
    id: UUID
    course_id: UUID
    title: str
    description: str | None
    position: int
    is_published: bool
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class LessonCreateIn(StrictInputModel):
    module_id: UUID | None = None
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    lesson_type: Literal["video", "text"]
    position: int = Field(ge=1)
    body: str | None = Field(default=None, max_length=50_000)
    video_provider_id: str | None = Field(default=None, max_length=255)
    video_status: Literal["none", "uploading", "processing", "ready", "failed"] = "none"
    duration_seconds: int | None = Field(default=None, gt=0)
    is_published: bool = False


class LessonUpdateIn(StrictInputModel):
    module_id: UUID | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=2000)
    position: int | None = Field(default=None, ge=1)
    body: str | None = Field(default=None, max_length=50_000)
    video_provider_id: str | None = Field(default=None, max_length=255)
    video_status: Literal["none", "uploading", "processing", "ready", "failed"] | None = None
    duration_seconds: int | None = Field(default=None, gt=0)
    is_published: bool | None = None


class LessonReorderIn(StrictInputModel):
    lesson_ids: list[UUID] = Field(min_length=1)


class LessonOut(CamelModel):
    id: UUID
    course_id: UUID
    module_id: UUID | None
    title: str
    description: str | None
    lesson_type: str
    position: int
    body: str | None
    video_provider_id: str | None
    video_status: str
    duration_seconds: int | None
    is_published: bool
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class LearningMaterialCreateIn(StrictInputModel):
    asset_id: UUID
    title: str = Field(min_length=1, max_length=160)
    position: int = Field(default=1, ge=1)


class LearningMaterialOut(CamelModel):
    id: UUID
    lesson_id: UUID
    asset_id: UUID
    title: str
    position: int
    created_at: datetime
    updated_at: datetime


class AdminCourseListItemOut(CourseOut):
    lesson_count: int = 0
    active_enrollment_count: int = 0
