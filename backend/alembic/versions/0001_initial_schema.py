"""Apply verified PostgreSQL 18 26-table schema from database/neuroai_schema.sql.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-14
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA_SQL_PATH = (
    Path(__file__).resolve().parents[3] / "database" / "neuroai_schema.sql"
)


def _split_pg_statements(sql: str) -> Iterator[str]:
    """Split a PostgreSQL script into individual executable statements.

    Properly preserves single-quoted strings, double-quoted identifiers,
    line comments (--), block comments (/* ... */), and dollar-quoted blocks
    ($$ ... $$ or $tag$ ... $tag$). Skips standalone BEGIN/COMMIT statements
    so Alembic owns the enclosing transaction.
    """
    buf: list[str] = []
    i = 0
    n = len(sql)
    in_single = False
    in_double = False
    dollar_tag: str | None = None

    while i < n:
        ch = sql[i]
        nxt = sql[i + 1] if i + 1 < n else ""

        if dollar_tag is not None:
            if sql.startswith(dollar_tag, i):
                buf.append(dollar_tag)
                i += len(dollar_tag)
                dollar_tag = None
            else:
                buf.append(ch)
                i += 1
            continue

        if in_single:
            buf.append(ch)
            if ch == "'" and nxt == "'":
                buf.append(nxt)
                i += 2
            elif ch == "'":
                in_single = False
                i += 1
            else:
                i += 1
            continue

        if in_double:
            buf.append(ch)
            if ch == '"' and nxt == '"':
                buf.append(nxt)
                i += 2
            elif ch == '"':
                in_double = False
                i += 1
            else:
                i += 1
            continue

        # Line comment
        if ch == "-" and nxt == "-":
            newline_pos = sql.find("\n", i)
            if newline_pos == -1:
                break
            i = newline_pos + 1
            continue

        # Block comment
        if ch == "/" and nxt == "*":
            end_pos = sql.find("*/", i + 2)
            if end_pos == -1:
                break
            i = end_pos + 2
            continue

        if ch == "'":
            in_single = True
            buf.append(ch)
            i += 1
            continue

        if ch == '"':
            in_double = True
            buf.append(ch)
            i += 1
            continue

        if ch == "$":
            end_dollar = sql.find("$", i + 1)
            if end_dollar != -1:
                tag_body = sql[i + 1 : end_dollar]
                if tag_body == "" or all(c.isalnum() or c == "_" for c in tag_body):
                    dollar_tag = sql[i : end_dollar + 1]
                    buf.append(dollar_tag)
                    i = end_dollar + 1
                    continue

        if ch == ";":
            stmt = "".join(buf).strip()
            buf.clear()
            if stmt and stmt.upper() not in {"BEGIN", "COMMIT"}:
                yield stmt
            i += 1
            continue

        buf.append(ch)
        i += 1

    trailing = "".join(buf).strip()
    if trailing and trailing.upper() not in {"BEGIN", "COMMIT"}:
        yield trailing


def upgrade() -> None:
    if not SCHEMA_SQL_PATH.is_file():
        raise FileNotFoundError(
            f"Canonical schema SQL not found at {SCHEMA_SQL_PATH}"
        )

    sql_text = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    for statement in _split_pg_statements(sql_text):
        op.execute(sa.text(statement))


def downgrade() -> None:
    drop_order = [
        "audit_logs",
        "notifications",
        "lesson_progress",
        "enrollments",
        "stripe_webhook_events",
        "payments",
        "learning_materials",
        "lessons",
        "course_modules",
        "courses",
        "course_categories",
        "contact_inquiries",
        "portfolio_project_services",
        "portfolio_projects",
        "industries",
        "services",
        "site_settings",
        "team_members",
        "faqs",
        "pages",
        "media_assets",
        "staff_recovery_codes",
        "staff_totp_credentials",
        "sessions",
        "otp_challenges",
        "users",
    ]
    for table in drop_order:
        op.execute(sa.text(f"DROP TABLE IF EXISTS public.{table} CASCADE"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS public.purge_audit_logs(interval)"))
    op.execute(sa.text("DROP FUNCTION IF EXISTS public.set_updated_at()"))
