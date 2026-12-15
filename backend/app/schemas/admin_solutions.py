"""Admin NeuroAI Solutions schemas: services, industries, portfolio, and inquiries."""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.common import (
    CamelModel,
    HTTP_URL_PATTERN,
    SLUG_PATTERN,
    StrictInputModel,
    coerce_ip_str,
)


class ServiceCreateIn(StrictInputModel):
    slug: str = Field(pattern=SLUG_PATTERN, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=15_000)
    image_asset_id: UUID | None = None
    position: int = Field(default=0, ge=0)
    is_published: bool = False


class ServiceUpdateIn(StrictInputModel):
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=120)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    summary: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=15_000)
    image_asset_id: UUID | None = None
    position: int | None = Field(default=None, ge=0)
    is_published: bool | None = None


class ServiceOut(CamelModel):
    id: UUID
    slug: str
    name: str
    summary: str
    description: str | None
    image_asset_id: UUID | None
    position: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class IndustryCreateIn(StrictInputModel):
    slug: str = Field(pattern=SLUG_PATTERN, max_length=120)
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=15_000)
    position: int = Field(default=0, ge=0)
    is_published: bool = False


class IndustryUpdateIn(StrictInputModel):
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=120)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=15_000)
    position: int | None = Field(default=None, ge=0)
    is_published: bool | None = None


class IndustryOut(CamelModel):
    id: UUID
    slug: str
    name: str
    description: str | None
    position: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class PortfolioProjectCreateIn(StrictInputModel):
    slug: str = Field(pattern=SLUG_PATTERN, max_length=120)
    title: str = Field(min_length=1, max_length=160)
    client_name: str | None = Field(default=None, max_length=120)
    summary: str = Field(min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=20_000)
    project_url: str | None = Field(default=None, pattern=HTTP_URL_PATTERN, max_length=500)
    image_asset_id: UUID | None = None
    industry_id: UUID | None = None
    service_ids: list[UUID] = Field(default_factory=list)
    position: int = Field(default=0, ge=0)
    is_published: bool = False


class PortfolioProjectUpdateIn(StrictInputModel):
    slug: str | None = Field(default=None, pattern=SLUG_PATTERN, max_length=120)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    client_name: str | None = Field(default=None, max_length=120)
    summary: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = Field(default=None, max_length=20_000)
    project_url: str | None = Field(default=None, pattern=HTTP_URL_PATTERN, max_length=500)
    image_asset_id: UUID | None = None
    industry_id: UUID | None = None
    service_ids: list[UUID] | None = None
    position: int | None = Field(default=None, ge=0)
    is_published: bool | None = None


class PortfolioProjectOut(CamelModel):
    id: UUID
    slug: str
    title: str
    client_name: str | None
    summary: str
    description: str | None
    project_url: str | None
    image_asset_id: UUID | None
    industry_id: UUID | None
    service_ids: list[UUID] = Field(default_factory=list)
    position: int
    is_published: bool
    created_at: datetime
    updated_at: datetime


class ContactInquiryUpdateIn(StrictInputModel):
    status: Literal["new", "in_progress", "closed", "spam"] | None = None
    staff_notes: str | None = Field(default=None, max_length=5000)


class ContactInquiryOut(CamelModel):
    id: UUID
    full_name: str
    email: str
    phone: str | None
    company: str | None
    service_id: UUID | None
    source: str
    message: str
    status: str
    staff_notes: str | None
    handled_by: UUID | None
    request_ip: str | None
    closed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @field_validator("request_ip", mode="before")
    @classmethod
    def _serialize_ip(cls, value: object) -> str | None:
        return coerce_ip_str(value)
