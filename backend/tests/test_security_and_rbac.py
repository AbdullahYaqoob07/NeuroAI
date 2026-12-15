"""Unit tests for cryptographic primitives, RBAC matrix, sanitizer, and schema parity."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from uuid import uuid4

import pytest

from app.core.exceptions import UnauthorizedError
from app.core.permissions import Permission, UserRole, has_permission
from app.core.sanitizer import sanitize_rich_text
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_opaque_token,
    generate_otp_code,
    generate_salt,
    generate_totp_code,
    hash_otp_code,
    hash_session_token,
    verify_otp_code,
    verify_session_token,
    verify_totp_code,
)
from app.db.base import Base
import app.models  # noqa: F401
from tests.conftest import make_test_settings


def test_otp_salted_hmac_binds_destination_and_purpose() -> None:
    secret = "s" * 64
    code = generate_otp_code(6)
    assert len(code) == 6 and code.isdigit()

    salt_a = generate_salt()
    salt_b = generate_salt()
    assert salt_a != salt_b

    digest = hash_otp_code(
        code=code,
        salt=salt_a,
        destination="Admin@NeuroAI.Example",
        purpose="sign_in",
        secret_key=secret,
    )
    assert verify_otp_code(
        candidate_code=code,
        salt=salt_a,
        expected_hash=digest,
        destination="admin@neuroai.example",
        purpose="sign_in",
        secret_key=secret,
    )
    # Wrong code fails
    assert not verify_otp_code(
        candidate_code="000000" if code != "000000" else "999999",
        salt=salt_a,
        expected_hash=digest,
        destination="admin@neuroai.example",
        purpose="sign_in",
        secret_key=secret,
    )
    # Transplanted to another destination fails
    assert not verify_otp_code(
        candidate_code=code,
        salt=salt_a,
        expected_hash=digest,
        destination="other@neuroai.example",
        purpose="sign_in",
        secret_key=secret,
    )
    # Transplanted to another purpose fails
    assert not verify_otp_code(
        candidate_code=code,
        salt=salt_a,
        expected_hash=digest,
        destination="admin@neuroai.example",
        purpose="verify_phone",
        secret_key=secret,
    )


def test_jwt_access_token_roundtrip_and_tamper_rejection() -> None:
    settings = make_test_settings()
    uid = uuid4()
    sid = uuid4()
    token, ttl = create_access_token(
        user_id=uid,
        role=UserRole.ADMIN.value,
        session_id=sid,
        settings=settings,
    )
    assert ttl == settings.access_token_expire_minutes * 60

    decoded = decode_access_token(token, settings)
    assert decoded.user_id == uid
    assert decoded.session_id == sid
    assert decoded.role == UserRole.ADMIN.value

    other_settings = make_test_settings(jwt_secret_key="z" * 64)
    with pytest.raises(UnauthorizedError):
        decode_access_token(token, other_settings)


def test_session_token_hashing_and_constant_time_verify() -> None:
    secret = "k" * 64
    raw = generate_opaque_token(32)
    digest = hash_session_token(raw, secret)
    assert verify_session_token(raw, digest, secret)
    assert not verify_session_token(raw + "x", digest, secret)


def test_totp_generation_verification_and_replay_protection() -> None:
    secret_b32 = "JBSWY3DPEHPK3PXP"
    code, step = generate_totp_code(secret_b32, for_time=1_700_000_000)
    assert len(code) == 6 and code.isdigit()

    matched_step = verify_totp_code(secret_b32, code, for_time=1_700_000_000)
    assert matched_step == step

    # Replaying the same step must be rejected
    assert (
        verify_totp_code(
            secret_b32,
            code,
            last_used_step=matched_step,
            for_time=1_700_000_000,
        )
        is None
    )


def test_rich_text_sanitizer_strips_xss_payloads() -> None:
    dirty = (
        '<p onclick="alert(1)">Hello <strong>NeuroAI</strong></p>'
        "<script>fetch('https://evil.test')</script>"
        '<a href="javascript:alert(2)">Bad Link</a>'
        '<a href="https://neuroai.example/docs">Good Link</a>'
        '<iframe src="https://evil.test"></iframe>'
    )
    cleaned = sanitize_rich_text(dirty)
    assert cleaned is not None
    assert "<script" not in cleaned
    assert "<iframe" not in cleaned
    assert "onclick" not in cleaned
    assert "javascript:" not in cleaned
    assert "<strong>NeuroAI</strong>" in cleaned
    assert 'href="https://neuroai.example/docs" rel="noopener noreferrer"' in cleaned


def test_rbac_permission_matrix() -> None:
    # Students hold zero admin permissions
    for perm in Permission:
        assert not has_permission(UserRole.STUDENT.value, perm)

    # Admin holds operational permissions but not super_admin-only ones
    assert has_permission(UserRole.ADMIN.value, Permission.CMS_WRITE)
    assert has_permission(UserRole.ADMIN.value, Permission.COURSE_WRITE)
    assert has_permission(UserRole.ADMIN.value, Permission.SETTINGS_READ)
    assert not has_permission(UserRole.ADMIN.value, Permission.SETTINGS_WRITE)
    assert not has_permission(UserRole.ADMIN.value, Permission.STAFF_MANAGE)
    assert not has_permission(UserRole.ADMIN.value, Permission.AUDIT_READ)

    # Super admin holds every permission
    for perm in Permission:
        assert has_permission(UserRole.SUPER_ADMIN.value, perm)

    assert not has_permission("unknown_role", Permission.DASHBOARD_READ)


def test_orm_metadata_matches_all_26_tables_and_alembic_sql_splitter() -> None:
    expected_tables = {
        "users",
        "otp_challenges",
        "sessions",
        "staff_totp_credentials",
        "staff_recovery_codes",
        "media_assets",
        "pages",
        "faqs",
        "team_members",
        "site_settings",
        "services",
        "industries",
        "portfolio_projects",
        "portfolio_project_services",
        "contact_inquiries",
        "course_categories",
        "courses",
        "course_modules",
        "lessons",
        "learning_materials",
        "payments",
        "stripe_webhook_events",
        "enrollments",
        "lesson_progress",
        "notifications",
        "audit_logs",
    }
    assert set(Base.metadata.tables.keys()) == expected_tables

    migration_path = (
        Path(__file__).resolve().parents[1]
        / "alembic"
        / "versions"
        / "0001_initial_schema.py"
    )
    spec = importlib.util.spec_from_file_location("initial_migration", migration_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    sql_text = module.SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    statements = list(module._split_pg_statements(sql_text))
    assert len(statements) > 50
    assert all(s.upper() not in {"BEGIN", "COMMIT"} for s in statements)
    assert any("CREATE OR REPLACE FUNCTION public.set_updated_at()" in s for s in statements)
    assert any("CREATE OR REPLACE FUNCTION public.purge_audit_logs" in s for s in statements)
    assert any("GRANT SELECT, INSERT ON public.audit_logs TO neuro_app" in s for s in statements)
