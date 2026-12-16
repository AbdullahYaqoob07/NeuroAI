"""Async HTTP tests for Admin RBAC boundaries, CMS/LMS rules, and error handling."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import AsyncMock, patch
from uuid import UUID, uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from app.core.permissions import UserRole
from app.models.cms import Faq, Page, SiteSetting
from app.models.commerce import Enrollment, Payment
from app.models.lms import Course, CourseCategory
from app.models.ops import AuditLog
from app.models.solutions import ContactInquiry
from app.models.user import Session, User
from tests.conftest import (
    build_test_client,
    make_active_session,
    make_test_settings,
    make_user,
)


class _AdminFakeSession:
    """Minimal async session for RBAC and Admin domain endpoint verification."""

    def __init__(self, users: list[User], sessions: list[Session]) -> None:
        self.users: dict[UUID, User] = {u.id: u for u in users}
        self.sessions: dict[UUID, Session] = {s.id: s for s in sessions}
        self.pages: dict[UUID, Page] = {}
        self.faqs: dict[UUID, Faq] = {}
        self.site_settings: dict[str, SiteSetting] = {}
        self.courses: dict[UUID, Course] = {}
        self.categories: dict[UUID, CourseCategory] = {}
        self.inquiries: dict[UUID, ContactInquiry] = {}
        self.enrollments: dict[UUID, Enrollment] = {}
        self.payments: dict[UUID, Payment] = {}
        self.audit_logs: list[AuditLog] = []

    def add(self, obj: Any) -> None:
        now = datetime.now(UTC)
        if not isinstance(obj, SiteSetting) and getattr(obj, "id", None) is None:
            obj.id = uuid4()
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
            obj.updated_at = now

        if isinstance(obj, Page):
            self.pages[obj.id] = obj
        elif isinstance(obj, Faq):
            self.faqs[obj.id] = obj
        elif isinstance(obj, SiteSetting):
            self.site_settings[obj.key] = obj
        elif isinstance(obj, Course):
            self.courses[obj.id] = obj
        elif isinstance(obj, CourseCategory):
            self.categories[obj.id] = obj
        elif isinstance(obj, ContactInquiry):
            self.inquiries[obj.id] = obj
        elif isinstance(obj, Enrollment):
            if obj.enrolled_at is None:
                obj.enrolled_at = now
            self.enrollments[obj.id] = obj
        elif isinstance(obj, User):
            self.users[obj.id] = obj
        elif isinstance(obj, AuditLog):
            self.audit_logs.append(obj)

    async def get(self, model: type[Any], key: Any) -> Any:
        mapping: dict[type[Any], dict[Any, Any]] = {
            User: self.users,
            Session: self.sessions,
            Page: self.pages,
            Faq: self.faqs,
            SiteSetting: self.site_settings,
            Course: self.courses,
            CourseCategory: self.categories,
            ContactInquiry: self.inquiries,
            Enrollment: self.enrollments,
            Payment: self.payments,
        }
        return mapping.get(model, {}).get(key)

    async def flush(self) -> None:
        return None

    async def commit(self) -> None:
        return None

    async def rollback(self) -> None:
        return None

    async def refresh(self, obj: Any, attribute_names: list[str] | None = None) -> None:
        now = datetime.now(UTC)
        if hasattr(obj, "updated_at"):
            obj.updated_at = now

    async def delete(self, obj: Any) -> None:
        if isinstance(obj, Page):
            self.pages.pop(obj.id, None)


@pytest.mark.asyncio
async def test_admin_routes_closed_by_default_and_enforce_rbac() -> None:
    settings = make_test_settings()
    student = make_user(
        email="student@neuroai.example", first_name="Ayesha", last_name="Khan", role=UserRole.STUDENT.value
    )
    admin = make_user(
        email="admin@neuroai.example", first_name="Sara", last_name="Ahmed", role=UserRole.ADMIN.value
    )
    super_admin = make_user(
        email="owner@neuroai.example",
        first_name="Imran", last_name="Siddiqui",
        role=UserRole.SUPER_ADMIN.value,
    )

    s_sess, student_jwt = make_active_session(student, settings)
    a_sess, admin_jwt = make_active_session(admin, settings)
    sa_sess, super_admin_jwt = make_active_session(super_admin, settings)
    fake_db = _AdminFakeSession([student, admin, super_admin], [s_sess, a_sess, sa_sess])

    async def override_db():
        yield fake_db

    async for client in build_test_client(settings=settings, db_override=override_db):
        # 1. Unauthenticated -> 401
        unauth = await client.get("/api/v1/admin/dashboard")
        assert unauth.status_code == 401
        assert unauth.json()["error"]["code"] == "UNAUTHORIZED"

        # 2. Student -> 403 Forbidden on every admin route
        student_headers = {"Authorization": f"Bearer {student_jwt}"}
        for path in (
            "/api/v1/admin/dashboard",
            "/api/v1/admin/pages",
            "/api/v1/admin/courses",
            "/api/v1/admin/inquiries",
            "/api/v1/admin/audit-logs",
        ):
            resp = await client.get(path, headers=student_headers)
            assert resp.status_code == 403
            assert resp.json()["error"]["code"] == "FORBIDDEN"

        # 3. Admin cannot access super_admin-only routes
        admin_headers = {"Authorization": f"Bearer {admin_jwt}"}
        assert (
            await client.get("/api/v1/admin/audit-logs", headers=admin_headers)
        ).status_code == 403
        assert (
            await client.put(
                "/api/v1/admin/site-settings/contact.email",
                headers=admin_headers,
                json={"value": "hello@neuroai.example", "isPublic": True},
            )
        ).status_code == 403
        assert (
            await client.post(
                "/api/v1/admin/users/staff",
                headers=admin_headers,
                json={
                    "email": "newstaff@neuroai.example",
                    "firstName": "New",
                    "lastName": "Staff",
                    "role": "admin",
                },
            )
        ).status_code == 403

        # 4. Super admin CAN manage staff and site settings
        super_headers = {"Authorization": f"Bearer {super_admin_jwt}"}
        invite_resp = await client.post(
            "/api/v1/admin/users/staff",
            headers=super_headers,
            json={
                "email": "newstaff@neuroai.example",
                "firstName": "New",
                "lastName": "Staff",
                "role": "admin",
            },
        )
        assert invite_resp.status_code == 201
        assert invite_resp.json()["status"] == "pending"
        assert invite_resp.json()["role"] == "admin"

        setting_resp = await client.put(
            "/api/v1/admin/site-settings/contact.email",
            headers=super_headers,
            json={"value": "hello@neuroai.example", "isPublic": True},
        )
        assert setting_resp.status_code == 200
        assert setting_resp.json()["key"] == "contact.email"
        assert len(fake_db.audit_logs) == 2


@pytest.mark.asyncio
async def test_admin_cms_faq_sanitization_and_course_publish_guards() -> None:
    settings = make_test_settings()
    admin = make_user(
        email="admin@neuroai.example", first_name="Sara", last_name="Ahmed", role=UserRole.ADMIN.value
    )
    a_sess, admin_jwt = make_active_session(admin, settings)
    fake_db = _AdminFakeSession([admin], [a_sess])

    # Pre-seed an inquiry and an incomplete draft course
    now = datetime.now(UTC)
    inquiry = ContactInquiry(
        id=uuid4(),
        full_name="Acme Corp",
        email="lead@acme.example",
        source="solutions",
        message="Need AI strategy consulting.",
        status="new",
        created_at=now,
        updated_at=now,
    )
    fake_db.inquiries[inquiry.id] = inquiry

    async def override_db():
        yield fake_db

    async for client in build_test_client(settings=settings, db_override=override_db):
        headers = {"Authorization": f"Bearer {admin_jwt}"}

        # 1. Create & publish CMS page
        create_page = await client.post(
            "/api/v1/admin/pages",
            headers=headers,
            json={
                "slug": "company-story",
                "title": "Our Story",
                "draftContent": {"sections": [{"type": "hero", "heading": "NeuroAI"}]},
            },
        )
        assert create_page.status_code == 201
        page_id = create_page.json()["id"]
        assert create_page.json()["publishedAt"] is None

        pub_page = await client.post(
            f"/api/v1/admin/pages/{page_id}/publish", headers=headers
        )
        assert pub_page.status_code == 200
        assert pub_page.json()["publishedAt"] is not None
        assert pub_page.json()["publishedContent"] == {
            "sections": [{"type": "hero", "heading": "NeuroAI"}]
        }

        # 2. Creating FAQ sanitizes XSS payloads before persistence
        faq_resp = await client.post(
            "/api/v1/admin/faqs",
            headers=headers,
            json={
                "topic": "solutions",
                "question": "How do you deploy AI?",
                "answer": "<p>Safely</p><script>alert(1)</script>",
                "position": 1,
                "isPublished": True,
            },
        )
        assert faq_resp.status_code == 201
        assert "<script>" not in faq_resp.json()["answer"]
        assert "<p>Safely</p>" in faq_resp.json()["answer"]

        # 3. Closing an inquiry automatically sets closedAt and handledBy
        close_inq = await client.patch(
            f"/api/v1/admin/inquiries/{inquiry.id}",
            headers=headers,
            json={"status": "closed", "staffNotes": "Scheduled discovery call."},
        )
        assert close_inq.status_code == 200
        assert close_inq.json()["closedAt"] is not None
        assert close_inq.json()["handledBy"] == str(admin.id)

        # 4. Creating an incomplete course and trying to publish fails with 422 missingFields
        course_resp = await client.post(
            "/api/v1/admin/courses",
            headers=headers,
            json={
                "slug": "applied-ai-foundations",
                "title": "Applied AI Foundations",
                "format": "hybrid",
            },
        )
        assert course_resp.status_code == 201
        course_id = course_resp.json()["id"]

        publish_fail = await client.post(
            f"/api/v1/admin/courses/{course_id}/publish", headers=headers
        )
        assert publish_fail.status_code == 422
        missing = publish_fail.json()["error"]["details"]["missingFields"]
        assert set(missing) == {
            "categoryId",
            "description",
            "priceCents",
            "liveSchedule",
            "liveJoinUrl",
        }

        # 5. Archiving sets status='archived' and archivedAt; soft-delete succeeds afterwards
        arch_resp = await client.post(
            f"/api/v1/admin/courses/{course_id}/archive", headers=headers
        )
        assert arch_resp.status_code == 200
        assert arch_resp.json()["status"] == "archived"
        assert arch_resp.json()["archivedAt"] is not None

        del_resp = await client.delete(
            f"/api/v1/admin/courses/{course_id}", headers=headers
        )
        assert del_resp.status_code == 204


@pytest.mark.asyncio
async def test_integrity_error_handler_returns_safe_409() -> None:
    settings = make_test_settings()
    admin = make_user(
        email="admin@neuroai.example", first_name="Sara", last_name="Ahmed", role=UserRole.ADMIN.value
    )
    a_sess, admin_jwt = make_active_session(admin, settings)
    fake_db = _AdminFakeSession([admin], [a_sess])

    class _FakePgError(Exception):
        sqlstate = "23505"

    async def override_db():
        yield fake_db

    with patch(
        "app.services.admin_cms_service.create_page",
        new=AsyncMock(
            side_effect=IntegrityError("INSERT INTO pages ...", {}, _FakePgError())
        ),
    ):
        async for client in build_test_client(settings=settings, db_override=override_db):
            resp = await client.post(
                "/api/v1/admin/pages",
                headers={"Authorization": f"Bearer {admin_jwt}"},
                json={"slug": "duplicate-slug", "title": "Dup"},
            )
            assert resp.status_code == 409
            body = resp.json()["error"]
            assert body["code"] == "CONFLICT"
            # Must not leak raw SQL statement
            assert "INSERT INTO" not in body["message"]
