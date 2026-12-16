"""Admin dashboard analytics and enriched admin list endpoints.

The RBAC test uses an in-memory session. The integration test runs the real SQL against
PostgreSQL (TEST_DATABASE_URL) inside a rolled-back transaction; it is skipped when that
database cannot be reached. Assertions are relative so existing data never breaks them.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.models.commerce import Enrollment, Payment
from app.models.lms import Course, CourseCategory, Lesson
from app.models.solutions import ContactInquiry
from app.models.user import Session, User
from tests.conftest import (
    build_test_client,
    make_active_session,
    make_test_settings,
    make_user,
)


class _GuardFakeSession:
    def __init__(self, users: list[User], sessions: list[Session]) -> None:
        self.users = {u.id: u for u in users}
        self.sessions = {s.id: s for s in sessions}

    async def get(self, model: type[Any], key: Any) -> Any:
        if model is User:
            return self.users.get(key)
        if model is Session:
            return self.sessions.get(key)
        return None

    async def rollback(self) -> None:
        return None


@pytest.mark.asyncio
async def test_analytics_requires_staff() -> None:
    settings = make_test_settings()
    student = make_user(
        email="student@neuroai.example", first_name="Ayesha", role=UserRole.STUDENT.value
    )
    s_sess, student_jwt = make_active_session(student, settings)
    fake_db = _GuardFakeSession([student], [s_sess])

    async def override_db() -> AsyncIterator[Any]:
        yield fake_db

    async for client in build_test_client(settings=settings, db_override=override_db):
        assert (await client.get("/api/v1/admin/dashboard/analytics")).status_code == 401
        resp = await client.get(
            "/api/v1/admin/dashboard/analytics",
            headers={"Authorization": f"Bearer {student_jwt}"},
        )
        assert resp.status_code == 403


@pytest.mark.asyncio
async def test_admin_dashboard_and_lists_against_postgres(pg_session: AsyncSession) -> None:
    settings = make_test_settings()
    db = pg_session
    now = datetime.now(UTC)
    tag = uuid4().hex[:10]

    admin = User(email=f"admin-{tag}@neuroai.example", first_name="Sara", last_name="Admin", role="admin",
                 status="active", email_verified_at=now)
    student = User(email=f"zed-{tag}@student.example", first_name="Zed", last_name=f"Quill {tag}",
                   role="student", status="active", email_verified_at=now)
    other = User(email=f"omar-{tag}@student.example", first_name="Omar", last_name="Other",
                 role="student", status="active", email_verified_at=now)
    db.add_all([admin, student, other])
    await db.flush()

    category = CourseCategory(slug=f"cat-{tag}", name=f"Cat {tag}", is_published=True)
    db.add(category)
    await db.flush()
    course = Course(
        category_id=category.id, slug=f"course-{tag}", title=f"Course {tag}",
        description="<p>x</p>", price_cents=10000, status="published", published_at=now,
        created_by=admin.id,
    )
    db.add(course)
    await db.flush()
    db.add_all([
        Lesson(course_id=course.id, title="One", lesson_type="text", position=1,
               is_published=True),
        Lesson(course_id=course.id, title="Two", lesson_type="text", position=2,
               is_published=False, deleted_at=now),
    ])
    payment = Payment(
        user_id=student.id, course_id=course.id, status="paid", amount_cents=10000,
        course_title=course.title, stripe_payment_intent_id=f"pi_{tag}", paid_at=now,
    )
    db.add(payment)
    await db.flush()
    db.add(Enrollment(user_id=student.id, course_id=course.id, source="purchase",
                      payment_id=payment.id, enrolled_at=now))
    db.add(ContactInquiry(full_name="Lead", email=f"lead-{tag}@example.com",
                          source="institute", message="Hello"))
    sess, jwt = make_active_session(admin, settings)
    sess.idle_expires_at = now + timedelta(days=1)
    sess.absolute_expires_at = now + timedelta(days=2)
    db.add(sess)
    await db.flush()
    headers = {"Authorization": f"Bearer {jwt}"}

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield db

    async for client in build_test_client(settings=settings, db_override=override_db):
        analytics = await client.get(
            "/api/v1/admin/dashboard/analytics", params={"months": 3}, headers=headers
        )
        assert analytics.status_code == 200
        body = analytics.json()
        assert [m["month"] for m in body["months"]][-1] == now.strftime("%Y-%m")
        assert len(body["months"]) == 3
        current = body["months"][-1]
        assert current["revenueCents"] >= 10000
        assert current["enrollments"] >= 1
        assert current["signups"] >= 2
        assert any(row["key"] == "paid" and row["count"] >= 1 for row in body["paymentStatus"])
        assert any(row["key"] == "institute" for row in body["inquirySource"])
        assert 0 <= body["completionRatePercent"] <= 100
        assert body["refundedCents"] >= 0
        assert (
            await client.get(
                "/api/v1/admin/dashboard/analytics", params={"months": 0}, headers=headers
            )
        ).status_code == 422

        # Student search is case-insensitive, treats % literally and counts enrollments.
        users = (
            await client.get(
                "/api/v1/admin/users",
                params={"role": "student", "q": f"ZED QUILL {tag}"},
                headers=headers,
            )
        ).json()
        assert [u["email"] for u in users["items"]] == [student.email]
        assert users["items"][0]["enrollmentCount"] == 1
        wildcard = (
            await client.get("/api/v1/admin/users", params={"q": "%"}, headers=headers)
        ).json()
        assert wildcard["items"] == []

        enrollments = (
            await client.get(
                "/api/v1/admin/enrollments", params={"userId": str(student.id)}, headers=headers
            )
        ).json()
        assert enrollments["items"][0]["studentName"] == student.display_name
        assert enrollments["items"][0]["courseTitle"] == course.title

        payments = (
            await client.get("/api/v1/admin/payments", params={"q": tag}, headers=headers)
        ).json()
        assert payments["pagination"]["totalItems"] == 1
        assert payments["items"][0]["studentEmail"] == student.email

        courses = (
            await client.get("/api/v1/admin/courses", params={"q": tag}, headers=headers)
        ).json()
        assert courses["items"][0]["lessonCount"] == 1
        assert courses["items"][0]["activeEnrollmentCount"] == 1

        # Manual enrollment shows up with joined names.
        grant = await client.post(
            "/api/v1/admin/enrollments/manual",
            json={"userId": str(other.id), "courseId": str(course.id), "grantNote": "Gift"},
            headers=headers,
        )
        assert grant.status_code in (200, 201)
        listed = (
            await client.get(
                "/api/v1/admin/enrollments", params={"courseId": str(course.id)}, headers=headers
            )
        ).json()
        assert {item["studentName"] for item in listed["items"]} == {
            student.display_name,
            "Omar Other",
        }
