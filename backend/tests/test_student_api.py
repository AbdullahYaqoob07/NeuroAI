"""Student portal API tests.

The RBAC tests use an in-memory session. The integration tests run the real SQL against
PostgreSQL (TEST_DATABASE_URL) inside one transaction that is always rolled back; they are
skipped when that database cannot be reached.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.permissions import UserRole
from app.models.cms import MediaAsset
from app.models.commerce import Enrollment, LessonProgress, Payment
from app.models.lms import Course, CourseCategory, CourseModule, LearningMaterial, Lesson
from app.models.user import OtpChallenge, Session, User
from tests.conftest import (
    CapturingOtpDeliveryProvider,
    build_test_client,
    make_active_session,
    make_test_settings,
    make_user,
)

STUDENT_GET_PATHS = (
    "/api/v1/student/profile",
    "/api/v1/student/dashboard",
    "/api/v1/student/enrollments",
    "/api/v1/student/payments",
    f"/api/v1/student/courses/{uuid4()}",
    f"/api/v1/student/courses/{uuid4()}/lessons/{uuid4()}",
)


class _GuardFakeSession:
    """Only supports the db.get calls made by the authentication dependency."""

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
async def test_student_routes_are_closed_to_anonymous_and_staff() -> None:
    settings = make_test_settings()
    student = make_user(
        email="ayesha@student.example", first_name="Ayesha", last_name="Khan", role=UserRole.STUDENT.value
    )
    admin = make_user(email="sara@neuroai.example", first_name="Sara", last_name="Ahmed")
    s_sess, student_jwt = make_active_session(student, settings)
    a_sess, admin_jwt = make_active_session(admin, settings)
    fake_db = _GuardFakeSession([student, admin], [s_sess, a_sess])

    async def override_db() -> AsyncIterator[Any]:
        yield fake_db

    async for client in build_test_client(settings=settings, db_override=override_db):
        for path in STUDENT_GET_PATHS:
            anon = await client.get(path)
            assert anon.status_code == 401, path

            staff = await client.get(path, headers={"Authorization": f"Bearer {admin_jwt}"})
            assert staff.status_code == 403, path
            assert staff.json()["error"]["code"] == "FORBIDDEN"

        me = await client.get(
            "/api/v1/student/profile", headers={"Authorization": f"Bearer {student_jwt}"}
        )
        assert me.status_code == 200
        body = me.json()
        assert body["email"] == "ayesha@student.example"
        assert "role" not in body


@pytest.mark.asyncio
async def test_student_inputs_reject_unknown_fields() -> None:
    settings = make_test_settings()
    student = make_user(
        email="ayesha@student.example", first_name="Ayesha", last_name="Khan", role=UserRole.STUDENT.value
    )
    s_sess, student_jwt = make_active_session(student, settings)
    fake_db = _GuardFakeSession([student], [s_sess])

    async def override_db() -> AsyncIterator[Any]:
        yield fake_db

    async for client in build_test_client(settings=settings, db_override=override_db):
        register = await client.post(
            "/api/v1/auth/register",
            json={"firstName": "Mallory", "lastName": "Test", "email": "m@example.com", "role": "super_admin"},
        )
        assert register.status_code == 422

        progress = await client.put(
            f"/api/v1/student/courses/{uuid4()}/lessons/{uuid4()}/progress",
            json={"positionSeconds": 10, "watchedPercent": 101},
            headers={"Authorization": f"Bearer {student_jwt}"},
        )
        assert progress.status_code == 422


# ---------------------------------------------------------------------------
# PostgreSQL integration (pg_session fixture lives in conftest.py)
# ---------------------------------------------------------------------------


class _World:
    """Seeded course with visible and hidden lessons, plus two students."""

    def __init__(self) -> None:
        self.ids: dict[str, UUID] = {}


async def _seed(db: AsyncSession, settings: Settings) -> tuple[_World, dict[str, str]]:
    now = datetime.now(UTC)
    tag = uuid4().hex[:10]
    w = _World()

    staff = User(email=f"staff-{tag}@neuroai.example", first_name="Sara", last_name="", role="admin",
                 status="active", email_verified_at=now)
    ayesha = User(email=f"ayesha-{tag}@student.example", first_name="Ayesha", last_name="Khan",
                  role="student", status="active", email_verified_at=now)
    daniel = User(email=f"daniel-{tag}@student.example", first_name="Daniel", last_name="Brooks",
                  role="student", status="active", email_verified_at=now)
    db.add_all([staff, ayesha, daniel])
    await db.flush()

    category = CourseCategory(slug=f"ai-{tag}", name=f"AI {tag}", is_published=True)
    db.add(category)
    await db.flush()

    course = Course(
        category_id=category.id, slug=f"applied-ai-{tag}", title="Applied AI Foundations",
        description="<p>Intro</p>", format="hybrid", price_cents=29900, status="published",
        published_at=now, live_schedule="Saturdays 10:00 UTC",
        live_join_url="https://meet.example/abc", created_by=staff.id,
    )
    db.add(course)
    await db.flush()

    m1 = CourseModule(course_id=course.id, title="Basics", position=1, is_published=True)
    m2 = CourseModule(course_id=course.id, title="Draft", position=2, is_published=False)
    db.add_all([m1, m2])
    await db.flush()

    def video(pos: int, title: str, *, published: bool = True, module: UUID | None = None):
        return Lesson(course_id=course.id, module_id=module, title=title, lesson_type="video",
                      position=pos, video_provider_id=f"vid-{tag}-{pos}",
                      video_status="ready" if published else "processing",
                      duration_seconds=600, is_published=published)

    def textl(pos: int, title: str, *, module: UUID | None = None, deleted: bool = False):
        return Lesson(course_id=course.id, module_id=module, title=title, lesson_type="text",
                      position=pos, body="<p>Read</p>", is_published=not deleted,
                      deleted_at=now if deleted else None)

    l1 = video(1, "Welcome")
    l2 = textl(2, "Reading list", module=m1.id)
    l3 = video(3, "Unpublished video", published=False)
    l4 = textl(4, "In draft module", module=m2.id)
    l5 = textl(5, "Deleted", deleted=True)
    l6 = video(6, "How models work", module=m1.id)
    db.add_all([l1, l2, l3, l4, l5, l6])
    await db.flush()

    ready = MediaAsset(visibility="private", storage_key=f"k-{tag}-1",
                       original_filename="week1.pdf", mime_type="application/pdf",
                       size_bytes=2048, status="ready", uploaded_by=staff.id)
    pending = MediaAsset(visibility="private", storage_key=f"k-{tag}-2",
                         original_filename="draft.pdf", mime_type="application/pdf",
                         size_bytes=1024, status="pending", uploaded_by=staff.id)
    db.add_all([ready, pending])
    await db.flush()
    db.add_all([
        LearningMaterial(lesson_id=l1.id, asset_id=ready.id, title="Week 1 slides"),
        LearningMaterial(lesson_id=l1.id, asset_id=pending.id, title="Not ready", position=2),
    ])

    payment = Payment(user_id=ayesha.id, course_id=course.id, status="paid",
                      amount_cents=29900, course_title=course.title,
                      stripe_checkout_session_id=f"cs_{tag}",
                      stripe_payment_intent_id=f"pi_{tag}", paid_at=now)
    db.add(payment)
    await db.flush()
    enrollment = Enrollment(user_id=ayesha.id, course_id=course.id, source="purchase",
                            payment_id=payment.id)
    db.add(enrollment)
    await db.flush()

    sessions: dict[str, str] = {}
    for name, user in (("ayesha", ayesha), ("daniel", daniel)):
        sess, jwt = make_active_session(user, settings)
        sess.idle_expires_at = now + timedelta(days=1)
        sess.absolute_expires_at = now + timedelta(days=2)
        db.add(sess)
        sessions[name] = jwt
    await db.flush()

    w.ids.update(
        course=course.id, l1=l1.id, l2=l2.id, l3=l3.id, l4=l4.id, l5=l5.id, l6=l6.id,
        m1=m1.id, enrollment=enrollment.id, ayesha=ayesha.id, payment=payment.id,
    )
    return w, sessions


@pytest.mark.asyncio
async def test_student_learning_flow_against_postgres(pg_session: AsyncSession) -> None:
    settings = make_test_settings()
    w, jwts = await _seed(pg_session, settings)
    ids = w.ids
    a = {"Authorization": f"Bearer {jwts['ayesha']}"}
    d = {"Authorization": f"Bearer {jwts['daniel']}"}
    base = f"/api/v1/student/courses/{ids['course']}"

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield pg_session

    async for client in build_test_client(settings=settings, db_override=override_db):
        # Dashboard: only published, non-deleted lessons in visible modules count.
        dash = (await client.get("/api/v1/student/dashboard", headers=a)).json()
        assert dash["activeCourses"] == 1
        assert dash["continueLearning"] is None
        assert dash["enrollments"][0]["progress"] == {
            "completedLessons": 0, "totalLessons": 3, "percent": 0,
        }

        # Course player
        player = await client.get(base, headers=a)
        assert player.status_code == 200
        body = player.json()
        assert [lesson["id"] for lesson in body["lessons"]] == [
            str(ids["l1"]), str(ids["l2"]), str(ids["l6"]),
        ]
        assert [m["id"] for m in body["modules"]] == [str(ids["m1"])]
        assert body["course"]["liveJoinUrl"] == "https://meet.example/abc"

        # Lesson detail: only ready private materials, neighbours, no storage keys.
        lesson = (await client.get(f"{base}/lessons/{ids['l1']}", headers=a)).json()
        assert [m["title"] for m in lesson["materials"]] == ["Week 1 slides"]
        assert "storageKey" not in lesson["materials"][0]
        assert lesson["previousLessonId"] is None
        assert lesson["nextLessonId"] == str(ids["l2"])
        assert lesson["video"]["status"] == "ready"
        for hidden in ("l3", "l4", "l5"):
            r = await client.get(f"{base}/lessons/{ids[hidden]}", headers=a)
            assert r.status_code == 404, hidden

        # Progress: percent only rises, position clamps to duration, 90% auto-completes.
        url = f"{base}/lessons/{ids['l1']}/progress"
        r1 = await client.put(url, json={"positionSeconds": 300, "watchedPercent": 50},
                              headers=a)
        assert r1.status_code == 200
        assert r1.json()["progress"]["completedAt"] is None
        r2 = (await client.put(url, json={"positionSeconds": 120, "watchedPercent": 30},
                               headers=a)).json()
        assert r2["progress"]["watchedPercent"] == 50
        assert r2["progress"]["lastPositionSeconds"] == 120
        r3 = (await client.put(url, json={"positionSeconds": 9999, "watchedPercent": 95,
                                          "watchedSeconds": 9999}, headers=a)).json()
        assert r3["progress"]["completionSource"] == "auto"
        assert r3["progress"]["lastPositionSeconds"] == 600
        assert r3["progress"]["watchedSeconds"] == 600
        assert r3["courseProgress"]["percent"] == 33
        assert r3["courseCompletedAt"] is None

        # Text lessons are completed manually, not through progress reports.
        text_progress = await client.put(
            f"{base}/lessons/{ids['l2']}/progress",
            json={"positionSeconds": 1, "watchedPercent": 100}, headers=a,
        )
        assert text_progress.status_code == 422
        # Hidden lessons cannot be completed.
        assert (await client.post(f"{base}/lessons/{ids['l3']}/complete",
                                  headers=a)).status_code == 404

        c2 = (await client.post(f"{base}/lessons/{ids['l2']}/complete", headers=a)).json()
        assert c2["progress"]["completionSource"] == "manual"
        c6 = (await client.post(f"{base}/lessons/{ids['l6']}/complete", headers=a)).json()
        assert c6["courseProgress"] == {"completedLessons": 3, "totalLessons": 3,
                                        "percent": 100}
        completed_at = c6["courseCompletedAt"]
        assert completed_at is not None

        # Repeating is idempotent and never clears or re-stamps completion.
        again = (await client.post(f"{base}/lessons/{ids['l1']}/complete", headers=a)).json()
        assert again["progress"]["completionSource"] == "auto"
        assert again["courseCompletedAt"] == completed_at

        dash = (await client.get("/api/v1/student/dashboard", headers=a)).json()
        assert dash["completedCourses"] == 1
        assert dash["completedLessons"] == 3
        assert dash["continueLearning"]["courseId"] == str(ids["course"])

        # Payments: own rows only, no Stripe identifiers or staff review fields.
        pays = (await client.get("/api/v1/student/payments", headers=a)).json()
        assert pays["pagination"]["totalItems"] == 1
        assert pays["items"][0]["amountCents"] == 29900
        assert not any(k.startswith("stripe") or k == "needsReview" for k in pays["items"][0])

        # Another student sees nothing and cannot open or write to the course.
        assert (await client.get("/api/v1/student/payments", headers=d)).json()[
            "pagination"]["totalItems"] == 0
        assert (await client.get("/api/v1/student/enrollments", headers=d)).json()[
            "items"] == []
        assert (await client.get(base, headers=d)).status_code == 403
        assert (await client.put(url, json={"positionSeconds": 1, "watchedPercent": 1},
                                 headers=d)).status_code == 403
        assert (await client.post(f"{base}/lessons/{ids['l2']}/complete",
                                  headers=d)).status_code == 403

        # Revoked access closes the course but keeps it in the enrollment history.
        enrollment = await pg_session.get(Enrollment, ids["enrollment"])
        assert enrollment is not None
        enrollment.status = "revoked"
        enrollment.revoked_at = datetime.now(UTC)
        enrollment.revoke_reason = "refund"
        await pg_session.flush()
        assert (await client.get(base, headers=a)).status_code == 403
        history = (await client.get("/api/v1/student/enrollments?status=revoked",
                                    headers=a)).json()
        assert history["items"][0]["status"] == "revoked"
        assert (await client.get("/api/v1/student/dashboard", headers=a)).json()[
            "activeCourses"] == 0

        # Profile edit
        patched = await client.patch("/api/v1/student/profile",
                                     json={"firstName": "  Ayesha  ", "lastName": " K.  "}, headers=a)
        profile = patched.json()
        assert (profile["firstName"], profile["lastName"]) == ("Ayesha", "K.")
        assert "fullName" not in profile

    rows = await pg_session.execute(
        select(func.count()).select_from(LessonProgress).where(
            LessonProgress.enrollment_id == ids["enrollment"])
    )
    assert rows.scalar_one() == 3


@pytest.mark.asyncio
async def test_student_registration_against_postgres(pg_session: AsyncSession) -> None:
    settings = make_test_settings()
    otp = CapturingOtpDeliveryProvider()
    email = f"new-{uuid4().hex[:10]}@student.example"

    async def override_db() -> AsyncIterator[AsyncSession]:
        yield pg_session

    async for client in build_test_client(
        settings=settings, db_override=override_db, otp_provider=otp
    ):
        first = await client.post("/api/v1/auth/register",
                                  json={"firstName": "New", "lastName": "Student", "email": email.upper()})
        assert first.status_code == 200

        user = (await pg_session.execute(select(User).where(User.email == email))).scalar_one()
        assert (user.role, user.status) == ("student", "pending")
        assert (user.first_name, user.last_name) == ("New", "Student")
        assert len(otp.sent) == 1

        # Registering again returns the identical response and leaves the name alone.
        # Clear the cooldown so the second request is not rate limited.
        challenge = (await pg_session.execute(
            select(OtpChallenge).where(OtpChallenge.destination == email))).scalar_one()
        challenge.created_at = datetime.now(UTC) - timedelta(minutes=5)
        await pg_session.flush()
        second = await client.post("/api/v1/auth/register",
                                   json={"firstName": "Someone", "lastName": "Else", "email": email})
        assert second.status_code == 200
        assert second.json() == first.json()
        await pg_session.refresh(user)
        assert (user.first_name, user.last_name) == ("New", "Student")
        assert len(otp.sent) == 2

        verify = await client.post("/api/v1/auth/otp/verify",
                                   json={"email": email, "code": otp.sent[-1]["code"], "password": "test-student-password"})
        assert verify.status_code == 200
        assert verify.json()["user"]["status"] == "active"

        token = verify.json()["accessToken"]
        dash = await client.get("/api/v1/student/dashboard",
                                headers={"Authorization": f"Bearer {token}"})
        assert dash.status_code == 200
        assert dash.json()["activeCourses"] == 0
