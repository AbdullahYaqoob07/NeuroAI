"""Student portal service: profile, enrollments, course player, lesson progress, payments.

Access rules (Architecture Document 5.6, 7.3; Database Design 6.8):
- A student reads only their own data.
- Course content needs an active enrollment in a course that is not deleted. Archived
  courses stay open to enrolled students.
- A lesson is visible when it is published, not deleted, and its module (if any) is
  published and not deleted. Course percentage is completed visible lessons divided by
  all visible lessons, so adding a lesson lowers it without clearing completion dates.
- Progress is only reported for video lessons, watched percent only rises, and a lesson
  completes at 90% or when marked complete. Completion is never cleared.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, NotFoundError, UnprocessableError
from app.models.cms import MediaAsset
from app.models.commerce import Enrollment, LessonProgress, Payment
from app.models.lms import Course, CourseModule, LearningMaterial, Lesson
from app.models.user import User
from app.schemas.student import (
    ContinueLearningOut,
    CoursePlayerOut,
    CourseProgressOut,
    EnrolledCourseOut,
    EnrollmentOut,
    LessonDetailOut,
    LessonMaterialOut,
    LessonProgressIn,
    LessonProgressOut,
    LessonProgressUpdateOut,
    LessonVideoOut,
    PlayerCourseOut,
    PlayerLessonSummaryOut,
    PlayerModuleOut,
    StudentDashboardOut,
    StudentProfileUpdateIn,
)

AUTO_COMPLETE_PERCENT = 90


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _visible_lesson_clause() -> ColumnElement[bool]:
    """Filter for lessons a student may see. Requires an outer join to CourseModule."""
    return and_(
        Lesson.is_published.is_(True),
        Lesson.deleted_at.is_(None),
        or_(
            Lesson.module_id.is_(None),
            and_(CourseModule.is_published.is_(True), CourseModule.deleted_at.is_(None)),
        ),
    )


def _visible_lessons_select(*columns: Any) -> Any:
    return (
        select(*columns)
        .select_from(Lesson)
        .outerjoin(CourseModule, CourseModule.id == Lesson.module_id)
        .where(_visible_lesson_clause())
    )


def _percent(completed: int, total: int) -> int:
    return (completed * 100) // total if total > 0 else 0


def _course_progress(completed: int, total: int) -> CourseProgressOut:
    return CourseProgressOut(
        completed_lessons=completed, total_lessons=total, percent=_percent(completed, total)
    )


def _lesson_progress_out(row: LessonProgress | None) -> LessonProgressOut | None:
    if row is None:
        return None
    return LessonProgressOut(
        last_position_seconds=row.last_position_seconds,
        watched_seconds=row.watched_seconds,
        watched_percent=row.watched_percent,
        completed_at=row.completed_at,
        completion_source=row.completion_source,
        updated_at=row.updated_at,
    )


async def _progress_counts(
    db: AsyncSession, *, enrollments: Sequence[Enrollment]
) -> dict[UUID, tuple[int, int]]:
    """Return {enrollment_id: (completed visible lessons, total visible lessons)}."""
    if not enrollments:
        return {}
    course_ids = {e.course_id for e in enrollments}
    enrollment_ids = [e.id for e in enrollments]

    totals_rows = await db.execute(
        _visible_lessons_select(Lesson.course_id, func.count(Lesson.id))
        .where(Lesson.course_id.in_(course_ids))
        .group_by(Lesson.course_id)
    )
    totals: dict[UUID, int] = {row[0]: int(row[1]) for row in totals_rows.all()}

    completed_rows = await db.execute(
        _visible_lessons_select(LessonProgress.enrollment_id, func.count(Lesson.id))
        .join(
            LessonProgress,
            and_(
                LessonProgress.lesson_id == Lesson.id,
                LessonProgress.course_id == Lesson.course_id,
            ),
        )
        .where(
            LessonProgress.enrollment_id.in_(enrollment_ids),
            LessonProgress.completed_at.is_not(None),
        )
        .group_by(LessonProgress.enrollment_id)
    )
    completed: dict[UUID, int] = {row[0]: int(row[1]) for row in completed_rows.all()}

    return {e.id: (completed.get(e.id, 0), totals.get(e.course_id, 0)) for e in enrollments}


async def _get_accessible_enrollment(
    db: AsyncSession, *, user_id: UUID, course_id: UUID, for_update: bool = False
) -> tuple[Enrollment, Course]:
    """Load the student's active enrollment and course, or refuse access."""
    stmt = (
        select(Enrollment, Course)
        .join(Course, Course.id == Enrollment.course_id)
        .where(Enrollment.user_id == user_id, Enrollment.course_id == course_id)
    )
    if for_update:
        stmt = stmt.with_for_update(of=Enrollment)
    row = (await db.execute(stmt)).one_or_none()
    if row is None:
        raise ForbiddenError("You are not enrolled in this course.")
    enrollment, course = row
    if course.deleted_at is not None:
        raise NotFoundError("Course not found.")
    if enrollment.status != "active":
        raise ForbiddenError("Your access to this course has been revoked.")
    return enrollment, course


async def _visible_lessons(db: AsyncSession, *, course_id: UUID) -> list[Lesson]:
    rows = await db.execute(
        _visible_lessons_select(Lesson)
        .where(Lesson.course_id == course_id)
        .order_by(Lesson.position.asc())
    )
    return list(rows.scalars().all())


async def _get_visible_lesson(db: AsyncSession, *, course_id: UUID, lesson_id: UUID) -> Lesson:
    lesson = (
        await db.execute(
            _visible_lessons_select(Lesson).where(
                Lesson.id == lesson_id, Lesson.course_id == course_id
            )
        )
    ).scalar_one_or_none()
    if lesson is None:
        raise NotFoundError("Lesson not found.")
    return lesson


def _enrollment_out(
    enrollment: Enrollment, course: Course, counts: tuple[int, int]
) -> EnrollmentOut:
    return EnrollmentOut(
        id=enrollment.id,
        status=enrollment.status,
        source=enrollment.source,
        enrolled_at=enrollment.enrolled_at,
        completed_at=enrollment.completed_at,
        revoked_at=enrollment.revoked_at,
        course=EnrolledCourseOut.model_validate(course),
        progress=_course_progress(*counts),
    )


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------


async def update_profile(
    db: AsyncSession, *, user: User, payload: StudentProfileUpdateIn
) -> User:
    user.first_name = payload.first_name
    user.last_name = payload.last_name
    await db.commit()
    await db.refresh(user)
    return user


# ---------------------------------------------------------------------------
# Enrollments and dashboard
# ---------------------------------------------------------------------------


async def list_enrollments(
    db: AsyncSession,
    *,
    user_id: UUID,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[EnrollmentOut], int]:
    conditions = [Enrollment.user_id == user_id, Course.deleted_at.is_(None)]
    if status_filter is not None:
        conditions.append(Enrollment.status == status_filter)

    total = (
        await db.execute(
            select(func.count(Enrollment.id))
            .join(Course, Course.id == Enrollment.course_id)
            .where(*conditions)
        )
    ).scalar_one()
    rows = (
        await db.execute(
            select(Enrollment, Course)
            .join(Course, Course.id == Enrollment.course_id)
            .where(*conditions)
            .order_by(Enrollment.enrolled_at.desc(), Enrollment.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()

    counts = await _progress_counts(db, enrollments=[row[0] for row in rows])
    items = [_enrollment_out(e, c, counts[e.id]) for e, c in rows]
    return items, int(total)


async def get_dashboard(db: AsyncSession, *, user_id: UUID) -> StudentDashboardOut:
    rows = (
        await db.execute(
            select(Enrollment, Course)
            .join(Course, Course.id == Enrollment.course_id)
            .where(
                Enrollment.user_id == user_id,
                Enrollment.status == "active",
                Course.deleted_at.is_(None),
            )
            .order_by(Enrollment.enrolled_at.desc(), Enrollment.id.desc())
        )
    ).all()
    enrollments = [row[0] for row in rows]
    counts = await _progress_counts(db, enrollments=enrollments)
    items = [_enrollment_out(e, c, counts[e.id]) for e, c in rows]

    continue_learning: ContinueLearningOut | None = None
    if enrollments:
        latest = (
            await db.execute(
                _visible_lessons_select(LessonProgress, Lesson.title, Course.title)
                .join(
                    LessonProgress,
                    and_(
                        LessonProgress.lesson_id == Lesson.id,
                        LessonProgress.course_id == Lesson.course_id,
                    ),
                )
                .join(Course, Course.id == Lesson.course_id)
                .where(LessonProgress.enrollment_id.in_([e.id for e in enrollments]))
                .order_by(LessonProgress.updated_at.desc())
                .limit(1)
            )
        ).one_or_none()
        if latest is not None:
            progress, lesson_title, course_title = latest
            continue_learning = ContinueLearningOut(
                course_id=progress.course_id,
                course_title=course_title,
                lesson_id=progress.lesson_id,
                lesson_title=lesson_title,
                last_position_seconds=progress.last_position_seconds,
                last_activity_at=progress.updated_at,
            )

    return StudentDashboardOut(
        active_courses=len(items),
        completed_courses=sum(1 for e in enrollments if e.completed_at is not None),
        completed_lessons=sum(item.progress.completed_lessons for item in items),
        continue_learning=continue_learning,
        enrollments=items,
    )


# ---------------------------------------------------------------------------
# Course player
# ---------------------------------------------------------------------------


async def get_course_player(
    db: AsyncSession, *, user_id: UUID, course_id: UUID
) -> CoursePlayerOut:
    enrollment, course = await _get_accessible_enrollment(
        db, user_id=user_id, course_id=course_id
    )
    lessons = await _visible_lessons(db, course_id=course_id)

    modules = (
        await db.execute(
            select(CourseModule)
            .where(
                CourseModule.course_id == course_id,
                CourseModule.is_published.is_(True),
                CourseModule.deleted_at.is_(None),
            )
            .order_by(CourseModule.position.asc())
        )
    ).scalars().all()

    progress_rows = (
        await db.execute(
            select(LessonProgress).where(LessonProgress.enrollment_id == enrollment.id)
        )
    ).scalars().all()
    progress_by_lesson = {p.lesson_id: p for p in progress_rows}

    completed = sum(
        1
        for lesson in lessons
        if (p := progress_by_lesson.get(lesson.id)) is not None and p.completed_at is not None
    )

    return CoursePlayerOut(
        enrollment_id=enrollment.id,
        enrolled_at=enrollment.enrolled_at,
        completed_at=enrollment.completed_at,
        course=PlayerCourseOut.model_validate(course),
        modules=[PlayerModuleOut.model_validate(m) for m in modules],
        lessons=[
            PlayerLessonSummaryOut(
                id=lesson.id,
                module_id=lesson.module_id,
                title=lesson.title,
                description=lesson.description,
                lesson_type=lesson.lesson_type,
                position=lesson.position,
                duration_seconds=lesson.duration_seconds,
                progress=_lesson_progress_out(progress_by_lesson.get(lesson.id)),
            )
            for lesson in lessons
        ],
        progress=_course_progress(completed, len(lessons)),
    )


async def get_lesson(
    db: AsyncSession, *, user_id: UUID, course_id: UUID, lesson_id: UUID
) -> LessonDetailOut:
    enrollment, _course = await _get_accessible_enrollment(
        db, user_id=user_id, course_id=course_id
    )
    lessons = await _visible_lessons(db, course_id=course_id)
    index = next((i for i, item in enumerate(lessons) if item.id == lesson_id), None)
    if index is None:
        raise NotFoundError("Lesson not found.")
    lesson = lessons[index]

    materials = (
        await db.execute(
            select(LearningMaterial, MediaAsset)
            .join(MediaAsset, MediaAsset.id == LearningMaterial.asset_id)
            .where(
                LearningMaterial.lesson_id == lesson.id,
                MediaAsset.status == "ready",
                MediaAsset.visibility == "private",
            )
            .order_by(LearningMaterial.position.asc(), LearningMaterial.created_at.asc())
        )
    ).all()

    progress = await db.get(LessonProgress, (enrollment.id, lesson.id))

    video: LessonVideoOut | None = None
    if lesson.lesson_type == "video" and lesson.video_provider_id is not None:
        video = LessonVideoOut(
            provider_id=lesson.video_provider_id,
            status=lesson.video_status,
            duration_seconds=lesson.duration_seconds,
        )

    return LessonDetailOut(
        id=lesson.id,
        course_id=lesson.course_id,
        module_id=lesson.module_id,
        title=lesson.title,
        description=lesson.description,
        lesson_type=lesson.lesson_type,
        position=lesson.position,
        body=lesson.body,
        video=video,
        materials=[
            LessonMaterialOut(
                id=material.id,
                title=material.title,
                position=material.position,
                original_filename=asset.original_filename,
                mime_type=asset.mime_type,
                size_bytes=asset.size_bytes,
            )
            for material, asset in materials
        ],
        progress=_lesson_progress_out(progress),
        previous_lesson_id=lessons[index - 1].id if index > 0 else None,
        next_lesson_id=lessons[index + 1].id if index + 1 < len(lessons) else None,
    )


# ---------------------------------------------------------------------------
# Progress
# ---------------------------------------------------------------------------


async def _lock_progress_row(
    db: AsyncSession, *, enrollment: Enrollment, lesson: Lesson
) -> LessonProgress:
    """Create the progress row on first activity, then lock it for this transaction.

    INSERT ... ON CONFLICT DO NOTHING lets two concurrent first reports both succeed.
    """
    await db.execute(
        pg_insert(LessonProgress)
        .values(
            enrollment_id=enrollment.id,
            lesson_id=lesson.id,
            course_id=lesson.course_id,
        )
        .on_conflict_do_nothing(index_elements=["enrollment_id", "lesson_id"])
    )
    return (
        await db.execute(
            select(LessonProgress)
            .where(
                LessonProgress.enrollment_id == enrollment.id,
                LessonProgress.lesson_id == lesson.id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    ).scalar_one()


async def _finish_progress_update(
    db: AsyncSession, *, enrollment: Enrollment, progress: LessonProgress, now: datetime
) -> LessonProgressUpdateOut:
    """Recompute course progress, stamp course completion once, and commit."""
    await db.flush()
    counts = (await _progress_counts(db, enrollments=[enrollment]))[enrollment.id]
    completed, total = counts
    if total > 0 and completed >= total and enrollment.completed_at is None:
        enrollment.completed_at = now
    await db.commit()
    await db.refresh(progress)
    return LessonProgressUpdateOut(
        lesson_id=progress.lesson_id,
        progress=_lesson_progress_out(progress),  # type: ignore[arg-type]
        course_progress=_course_progress(completed, total),
        course_completed_at=enrollment.completed_at,
    )


async def record_lesson_progress(
    db: AsyncSession,
    *,
    user_id: UUID,
    course_id: UUID,
    lesson_id: UUID,
    payload: LessonProgressIn,
) -> LessonProgressUpdateOut:
    """Save a video lesson's resume point; auto-complete at 90% watched."""
    enrollment, _course = await _get_accessible_enrollment(
        db, user_id=user_id, course_id=course_id, for_update=True
    )
    lesson = await _get_visible_lesson(db, course_id=course_id, lesson_id=lesson_id)
    if lesson.lesson_type != "video":
        raise UnprocessableError(
            "Progress is only reported for video lessons. Mark this lesson complete instead."
        )

    position = payload.position_seconds
    if lesson.duration_seconds is not None:
        position = min(position, lesson.duration_seconds)

    now = datetime.now(UTC)
    progress = await _lock_progress_row(db, enrollment=enrollment, lesson=lesson)
    progress.last_position_seconds = position
    progress.watched_percent = max(progress.watched_percent, payload.watched_percent)
    if payload.watched_seconds is not None:
        watched = payload.watched_seconds
        if lesson.duration_seconds is not None:
            watched = min(watched, lesson.duration_seconds)
        progress.watched_seconds = max(progress.watched_seconds, watched)
    if progress.completed_at is None and progress.watched_percent >= AUTO_COMPLETE_PERCENT:
        progress.completed_at = now
        progress.completion_source = "auto"

    return await _finish_progress_update(db, enrollment=enrollment, progress=progress, now=now)


async def mark_lesson_complete(
    db: AsyncSession, *, user_id: UUID, course_id: UUID, lesson_id: UUID
) -> LessonProgressUpdateOut:
    """Mark any visible lesson complete. Repeating the call changes nothing."""
    enrollment, _course = await _get_accessible_enrollment(
        db, user_id=user_id, course_id=course_id, for_update=True
    )
    lesson = await _get_visible_lesson(db, course_id=course_id, lesson_id=lesson_id)

    now = datetime.now(UTC)
    progress = await _lock_progress_row(db, enrollment=enrollment, lesson=lesson)
    if progress.completed_at is None:
        progress.completed_at = now
        progress.completion_source = "manual"

    return await _finish_progress_update(db, enrollment=enrollment, progress=progress, now=now)


# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------


async def list_payments(
    db: AsyncSession, *, user_id: UUID, page: int, page_size: int
) -> tuple[list[Payment], int]:
    total = (
        await db.execute(select(func.count(Payment.id)).where(Payment.user_id == user_id))
    ).scalar_one()
    rows = (
        await db.execute(
            select(Payment)
            .where(Payment.user_id == user_id)
            .order_by(Payment.created_at.desc(), Payment.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)
