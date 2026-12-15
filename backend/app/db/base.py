"""SQLAlchemy 2.0 declarative base and custom PostgreSQL column types."""

from __future__ import annotations

from typing import Any

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import UserDefinedType

DB_SEARCH_PATH = "neuroai, public"

NAMING_CONVENTION: dict[str, str] = {
    "ix": "%(table_name)s_%(column_0_N_name)s_idx",
    "uq": "%(table_name)s_%(column_0_N_name)s_key",
    "ck": "%(table_name)s_%(constraint_name)s_check",
    "fk": "%(table_name)s_%(column_0_N_name)s_fkey",
    "pk": "%(table_name)s_pkey",
}


class CITEXT(UserDefinedType[str]):
    """PostgreSQL case-insensitive text extension type (citext)."""

    cache_ok = True

    def get_col_spec(self, **kw: Any) -> str:
        return "CITEXT"


class Base(DeclarativeBase):
    """Shared declarative base for all 26 PostgreSQL 18 ORM models."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
