"""Student portal schemas: profile, dashboard, enrollments, course player, progress, payments."""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.schemas.common import CamelModel, StrictInputModel

# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------


class StudentProfileOut(CamelModel):
    id: UUID
    email: str
    first_name: str
    last_name: str
    phone_e164: str | None
    status: str
    email_verified_at: datetime | None
    phone_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime


class StudentProfileUpdateIn(StrictInputModel):
    # Email and phone changes need re-verification and session revocation, so they are
    # not editable here.
    first_name: str = Field(min_length=1, max_length=120)
    last_name: str = Field(min_length=1, max_length=120)


# ---------------------------------------------------------------------------
# Enrollments and dashboard
# ---------------------------------------------------------------------------


class CourseProgressOut(CamelModel):
    completed_lessons: int
    total_lessons: int
    percent: int


class EnrolledCourseOut(CamelModel):
    id: UUID
    slug: str
    title: str
    summary: str | None
    format: str
    duration_text: str | None
    thumbnail_asset_id: UUID | None
    status: str


class EnrollmentOut(CamelModel):
    id: UUID
    status: str
    source: str
    enrolled_at: datetime
    completed_at: datetime | None
    revoked_at: datetime | None
    course: EnrolledCourseOut
    progress: CourseProgressOut


class ContinueLearningOut(CamelModel):
    course_id: UUID
    course_title: str
    lesson_id: UUID
    lesson_title: str
    last_position_seconds: int
    last_activity_at: datetime


class StudentDashboardOut(CamelModel):
    active_courses: int
    completed_courses: int
    completed_lessons: int
    continue_learning: ContinueLearningOut | None
    enrollments: list[EnrollmentOut]


# ---------------------------------------------------------------------------
# Course player
# ---------------------------------------------------------------------------


class LessonProgressOut(CamelModel):
    last_position_seconds: int
    watched_seconds: int
    watched_percent: int
    completed_at: datetime | None
    completion_source: str | None
    updated_at: datetime | None


class PlayerLessonSummaryOut(CamelModel):
    id: UUID
    module_id: UUID | None
    title: str
    description: str | None
    lesson_type: str
    position: int
    duration_seconds: int | None
    progress: LessonProgressOut | None


class PlayerModuleOut(CamelModel):
    id: UUID
    title: str
    description: str | None
    position: int


class PlayerCourseOut(CamelModel):
    id: UUID
    slug: str
    title: str
    summary: str | None
    description: str | None
    format: str
    duration_text: str | None
    thumbnail_asset_id: UUID | None
    status: str
    # Only enrolled students ever see the live joining details.
    live_schedule: str | None
    live_join_url: str | None


class CoursePlayerOut(CamelModel):
    enrollment_id: UUID
    enrolled_at: datetime
    completed_at: datetime | None
    course: PlayerCourseOut
    modules: list[PlayerModuleOut]
    lessons: list[PlayerLessonSummaryOut]
    progress: CourseProgressOut


class LessonMaterialOut(CamelModel):
    id: UUID
    title: str
    position: int
    original_filename: str
    mime_type: str
    size_bytes: int


class LessonVideoOut(CamelModel):
    provider_id: str
    status: str
    duration_seconds: int | None


class LessonDetailOut(CamelModel):
    id: UUID
    course_id: UUID
    module_id: UUID | None
    title: str
    description: str | None
    lesson_type: str
    position: int
    body: str | None
    video: LessonVideoOut | None
    materials: list[LessonMaterialOut]
    progress: LessonProgressOut | None
    previous_lesson_id: UUID | None
    next_lesson_id: UUID | None


class LessonProgressIn(StrictInputModel):
    position_seconds: int = Field(ge=0, le=86_400)
    watched_percent: int = Field(ge=0, le=100)
    watched_seconds: int | None = Field(default=None, ge=0, le=86_400)


class LessonProgressUpdateOut(CamelModel):
    lesson_id: UUID
    progress: LessonProgressOut
    course_progress: CourseProgressOut
    course_completed_at: datetime | None


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------


class StudentPaymentOut(CamelModel):
    id: UUID
    course_id: UUID
    course_title: str
    status: str
    amount_cents: int
    amount_refunded_cents: int
    currency: str
    paid_at: datetime | None
    refunded_at: datetime | None
    created_at: datetime
