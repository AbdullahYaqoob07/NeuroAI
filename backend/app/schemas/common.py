"""Shared Pydantic v2 base models, validation patterns, and pagination envelopes."""

from __future__ import annotations

import ipaddress
import math
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

T = TypeVar("T")

SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"
SETTING_KEY_PATTERN = r"^[a-z0-9]+(?:\.[a-z0-9_]+)*$"
PHONE_E164_PATTERN = r"^\+[1-9][0-9]{6,14}$"
HTTP_URL_PATTERN = r"^https?://\S+$"
HTTPS_URL_PATTERN = r"^https://\S+$"


def coerce_ip_str(value: object) -> str | None:
    """Convert asyncpg IPv4Address/IPv6Address values into strings for JSON serialization."""
    if value is None:
        return None
    if isinstance(value, (ipaddress.IPv4Address, ipaddress.IPv6Address)):
        return str(value)
    return str(value)


class CamelModel(BaseModel):
    """Base response schema using camelCase JSON aliases and ORM attribute loading."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        alias_generator=to_camel,
    )


class StrictInputModel(BaseModel):
    """Base request schema rejecting unknown fields and stripping outer whitespace."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        alias_generator=to_camel,
        str_strip_whitespace=True,
    )


class PaginationMeta(CamelModel):
    page: int
    page_size: int
    total_items: int
    total_pages: int


class PaginatedResponse(CamelModel, Generic[T]):
    items: list[T]
    pagination: PaginationMeta

    @classmethod
    def build(
        cls, *, items: list[T], page: int, page_size: int, total_items: int
    ) -> PaginatedResponse[T]:
        total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
        return cls(
            items=items,
            pagination=PaginationMeta(
                page=page,
                page_size=page_size,
                total_items=total_items,
                total_pages=total_pages,
            ),
        )


class MessageResponse(CamelModel):
    message: str


class HealthResponse(CamelModel):
    status: str
    database: str
