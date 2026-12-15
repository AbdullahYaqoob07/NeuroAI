"""Admin NeuroAI Institute LMS service: categories, courses, modules, lessons, materials."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError, UnprocessableError
from app.core.sanitizer import sanitize_rich_text
from app.models.cms import MediaAsset
from app.models.commerce import Enrollment
from app.models.lms import (
    Course,
    CourseCategory,
    CourseModule,
    LearningMaterial,
    Lesson,
)
from app.schemas.admin_lms import (
    CourseCategoryCreateIn,
    CourseCategoryUpdateIn,
    CourseCreateIn,
    CourseModuleCreateIn,
    CourseModuleUpdateIn,
    CourseUpdateIn,
    LearningMaterialCreateIn,
    LessonCreateIn,
    LessonUpdateIn,
)
from app.services.audit_service import record_audit_log


# ---------------------------------------------------------------------------
# Course Categories
# ---------------------------------------------------------------------------


async def list_course_categories(
    db: AsyncSession, *, page: int, page_size: int
) -> tuple[list[CourseCategory], int]:
    total = (await db.execute(select(func.count(CourseCategory.id)))).scalar_one()
    rows = (
        await db.execute(
            select(CourseCategory)
            .order_by(CourseCategory.position.asc(), CourseCategory.name.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)


async def create_course_category(
    db: AsyncSession,
    *,
    payload: CourseCategoryCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> CourseCategory:
    category = CourseCategory(**payload.model_dump())
    db.add(category)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course_category.create",
        entity_type="course_category",
        entity_id=category.id,
        metadata={"slug": category.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(category)
    return category


async def update_course_category(
    db: AsyncSession,
    *,
    category_id: UUID,
    payload: CourseCategoryUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> CourseCategory:
    category = await db.get(CourseCategory, category_id)
    if category is None:
        raise NotFoundError("Course category not found.")
    for key, val in payload.model_dump(exclude_unset=True).items():
        setattr(category, key, val)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course_category.update",
        entity_type="course_category",
        entity_id=category.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(category)
    return category


async def delete_course_category(
    db: AsyncSession,
    *,
    category_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    category = await db.get(CourseCategory, category_id)
    if category is None:
        raise NotFoundError("Course category not found.")
    await db.delete(category)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course_category.delete",
        entity_type="course_category",
        entity_id=category_id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Courses (Create, Update, Publish, Archive, Soft-Delete)
# ---------------------------------------------------------------------------


async def list_courses(
    db: AsyncSession,
    *,
    status_filter: str | None,
    format_filter: str | None,
    include_deleted: bool,
    search: str | None = None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Course, int, int]], int]:
    """List courses with their live lesson count and active enrollment count."""
    filters = []
    if not include_deleted:
        filters.append(Course.deleted_at.is_(None))
    if status_filter is not None:
        filters.append(Course.status == status_filter)
    if format_filter is not None:
        filters.append(Course.format == format_filter)
    if search:
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        filters.append(Course.title.ilike(f"%{escaped}%", escape="\\"))

    lesson_count = (
        select(func.count(Lesson.id))
        .where(Lesson.course_id == Course.id, Lesson.deleted_at.is_(None))
        .correlate(Course)
        .scalar_subquery()
    )
    enrollment_count = (
        select(func.count(Enrollment.id))
        .where(Enrollment.course_id == Course.id, Enrollment.status == "active")
        .correlate(Course)
        .scalar_subquery()
    )
    total = (await db.execute(select(func.count(Course.id)).where(*filters))).scalar_one()
    rows = (
        await db.execute(
            select(Course, lesson_count, enrollment_count)
            .where(*filters)
            .order_by(Course.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return [(row[0], int(row[1]), int(row[2])) for row in rows], int(total)


async def get_course(db: AsyncSession, *, course_id: UUID) -> Course:
    course = await db.get(Course, course_id)
    if course is None or course.deleted_at is not None:
        raise NotFoundError("Course not found.")
    return course


async def create_course(
    db: AsyncSession,
    *,
    payload: CourseCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> Course:
    course = Course(
        category_id=payload.category_id,
        slug=payload.slug,
        title=payload.title,
        summary=payload.summary,
        description=sanitize_rich_text(payload.description),
        format=payload.format,
        duration_text=payload.duration_text,
        price_cents=payload.price_cents,
        currency=payload.currency,
        thumbnail_asset_id=payload.thumbnail_asset_id,
        live_schedule=payload.live_schedule,
        live_join_url=payload.live_join_url,
        status="draft",
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(course)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course.create",
        entity_type="course",
        entity_id=course.id,
        metadata={"slug": course.slug, "format": course.format},
        ip=ip,
    )
    await db.commit()
    await db.refresh(course)
    return course


async def update_course(
    db: AsyncSession,
    *,
    course_id: UUID,
    payload: CourseUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> Course:
    course = await get_course(db, course_id=course_id)
    updates = payload.model_dump(exclude_unset=True)
    if "description" in updates:
        updates["description"] = sanitize_rich_text(updates["description"])
    for key, val in updates.items():
        setattr(course, key, val)
    course.updated_by = actor_id
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course.update",
        entity_type="course",
        entity_id=course.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(course)
    return course


async def publish_course(
    db: AsyncSession,
    *,
    course_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> Course:
    """Enforce both DB completeness rules and published-lesson rules before publishing."""
    course = await get_course(db, course_id=course_id)

    missing: list[str] = []
    if course.category_id is None:
        missing.append("categoryId")
    if not course.description or not course.description.strip():
        missing.append("description")
    if course.price_cents is None or course.price_cents < 50:
        missing.append("priceCents")
    if course.format in {"live", "hybrid"}:
        if not course.live_schedule:
            missing.append("liveSchedule")
        if not course.live_join_url or not course.live_join_url.startswith("https://"):
            missing.append("liveJoinUrl")

    if missing:
        raise UnprocessableError(
            "Course is incomplete and cannot be published.",
            details={"missingFields": missing},
        )

    if course.format in {"recorded", "hybrid"}:
        published_lesson_count = (
            await db.execute(
                select(func.count(Lesson.id)).where(
                    Lesson.course_id == course.id,
                    Lesson.is_published.is_(True),
                    Lesson.deleted_at.is_(None),
                )
            )
        ).scalar_one()
        if published_lesson_count < 1:
            raise UnprocessableError(
                "Recorded and hybrid courses require at least one published lesson before publishing."
            )

    now = datetime.now(UTC)
    course.status = "published"
    course.published_at = course.published_at or now
    course.archived_at = None
    course.updated_by = actor_id

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course.publish",
        entity_type="course",
        entity_id=course.id,
        metadata={"slug": course.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(course)
    return course


async def archive_course(
    db: AsyncSession,
    *,
    course_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> Course:
    """Archive a course (removes from catalog while preserving existing student enrollments)."""
    course = await get_course(db, course_id=course_id)
    course.status = "archived"
    course.archived_at = datetime.now(UTC)
    course.updated_by = actor_id
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course.archive",
        entity_type="course",
        entity_id=course.id,
        metadata={"slug": course.slug},
        ip=ip,
    )
    await db.commit()
    await db.refresh(course)
    return course


async def soft_delete_course(
    db: AsyncSession,
    *,
    course_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    """Soft-delete a draft or archived course (published courses must be archived first)."""
    course = await get_course(db, course_id=course_id)
    if course.status == "published":
        raise ConflictError("Archive a published course before deleting it.")
    course.deleted_at = datetime.now(UTC)
    course.updated_by = actor_id
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course.soft_delete",
        entity_type="course",
        entity_id=course.id,
        metadata={"slug": course.slug},
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Course Modules
# ---------------------------------------------------------------------------


async def list_course_modules(db: AsyncSession, *, course_id: UUID) -> list[CourseModule]:
    await get_course(db, course_id=course_id)
    rows = (
        await db.execute(
            select(CourseModule)
            .where(CourseModule.course_id == course_id, CourseModule.deleted_at.is_(None))
            .order_by(CourseModule.position.asc())
        )
    ).scalars().all()
    return list(rows)


async def create_course_module(
    db: AsyncSession,
    *,
    course_id: UUID,
    payload: CourseModuleCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> CourseModule:
    await get_course(db, course_id=course_id)
    module = CourseModule(
        course_id=course_id,
        title=payload.title,
        description=sanitize_rich_text(payload.description),
        position=payload.position,
        is_published=payload.is_published,
    )
    db.add(module)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course_module.create",
        entity_type="course_module",
        entity_id=module.id,
        metadata={"courseId": str(course_id)},
        ip=ip,
    )
    await db.commit()
    await db.refresh(module)
    return module


async def update_course_module(
    db: AsyncSession,
    *,
    course_id: UUID,
    module_id: UUID,
    payload: CourseModuleUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> CourseModule:
    module = await db.get(CourseModule, module_id)
    if module is None or module.course_id != course_id or module.deleted_at is not None:
        raise NotFoundError("Course module not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "description" in updates:
        updates["description"] = sanitize_rich_text(updates["description"])
    for key, val in updates.items():
        setattr(module, key, val)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course_module.update",
        entity_type="course_module",
        entity_id=module.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(module)
    return module


async def soft_delete_course_module(
    db: AsyncSession,
    *,
    course_id: UUID,
    module_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    module = await db.get(CourseModule, module_id)
    if module is None or module.course_id != course_id or module.deleted_at is not None:
        raise NotFoundError("Course module not found.")
    module.is_published = False
    module.deleted_at = datetime.now(UTC)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="course_module.soft_delete",
        entity_type="course_module",
        entity_id=module.id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Lessons & Transactional Reordering
# ---------------------------------------------------------------------------


async def list_lessons(db: AsyncSession, *, course_id: UUID) -> list[Lesson]:
    await get_course(db, course_id=course_id)
    rows = (
        await db.execute(
            select(Lesson)
            .where(Lesson.course_id == course_id, Lesson.deleted_at.is_(None))
            .order_by(Lesson.position.asc())
        )
    ).scalars().all()
    return list(rows)


async def create_lesson(
    db: AsyncSession,
    *,
    course_id: UUID,
    payload: LessonCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> Lesson:
    await get_course(db, course_id=course_id)
    if payload.lesson_type == "text" and (
        payload.video_provider_id is not None or payload.video_status != "none"
    ):
        raise UnprocessableError("Text lessons cannot set video fields.")
    if payload.is_published and payload.lesson_type == "video" and payload.video_status != "ready":
        raise UnprocessableError("Video lessons cannot be published until videoStatus is 'ready'.")

    lesson = Lesson(
        course_id=course_id,
        module_id=payload.module_id,
        title=payload.title,
        description=payload.description,
        lesson_type=payload.lesson_type,
        position=payload.position,
        body=sanitize_rich_text(payload.body),
        video_provider_id=payload.video_provider_id,
        video_status=payload.video_status,
        duration_seconds=payload.duration_seconds,
        is_published=payload.is_published,
    )
    db.add(lesson)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="lesson.create",
        entity_type="lesson",
        entity_id=lesson.id,
        metadata={"courseId": str(course_id), "lessonType": lesson.lesson_type},
        ip=ip,
    )
    await db.commit()
    await db.refresh(lesson)
    return lesson


async def update_lesson(
    db: AsyncSession,
    *,
    course_id: UUID,
    lesson_id: UUID,
    payload: LessonUpdateIn,
    actor_id: UUID,
    ip: str | None,
) -> Lesson:
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None or lesson.course_id != course_id or lesson.deleted_at is not None:
        raise NotFoundError("Lesson not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "body" in updates:
        updates["body"] = sanitize_rich_text(updates["body"])

    next_video_status = updates.get("video_status", lesson.video_status)
    next_is_published = updates.get("is_published", lesson.is_published)
    if next_is_published and lesson.lesson_type == "video" and next_video_status != "ready":
        raise UnprocessableError("Video lessons cannot be published until videoStatus is 'ready'.")

    for key, val in updates.items():
        setattr(lesson, key, val)

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="lesson.update",
        entity_type="lesson",
        entity_id=lesson.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(lesson)
    return lesson


async def reorder_lessons(
    db: AsyncSession,
    *,
    course_id: UUID,
    ordered_lesson_ids: list[UUID],
    actor_id: UUID,
    ip: str | None,
) -> list[Lesson]:
    """Atomically renumber all active lessons in a course (uses PG18 deferrable exclusion)."""
    await get_course(db, course_id=course_id)
    lessons = list(
        (
            await db.execute(
                select(Lesson)
                .where(Lesson.course_id == course_id, Lesson.deleted_at.is_(None))
                .with_for_update()
            )
        ).scalars().all()
    )
    by_id = {lesson.id: lesson for lesson in lessons}
    if len(ordered_lesson_ids) != len(by_id) or set(ordered_lesson_ids) != set(by_id.keys()):
        raise UnprocessableError(
            "lessonIds must contain every active lesson of the course exactly once."
        )

    for index, lesson_id in enumerate(ordered_lesson_ids, start=1):
        by_id[lesson_id].position = index

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="lesson.reorder",
        entity_type="course",
        entity_id=course_id,
        metadata={"count": len(ordered_lesson_ids)},
        ip=ip,
    )
    await db.commit()
    return [by_id[lid] for lid in ordered_lesson_ids]


async def soft_delete_lesson(
    db: AsyncSession,
    *,
    course_id: UUID,
    lesson_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None or lesson.course_id != course_id or lesson.deleted_at is not None:
        raise NotFoundError("Lesson not found.")
    lesson.is_published = False
    lesson.deleted_at = datetime.now(UTC)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="lesson.soft_delete",
        entity_type="lesson",
        entity_id=lesson.id,
        ip=ip,
    )
    await db.commit()


# ---------------------------------------------------------------------------
# Learning Materials
# ---------------------------------------------------------------------------


async def list_learning_materials(
    db: AsyncSession, *, lesson_id: UUID
) -> list[LearningMaterial]:
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None or lesson.deleted_at is not None:
        raise NotFoundError("Lesson not found.")
    rows = (
        await db.execute(
            select(LearningMaterial)
            .where(LearningMaterial.lesson_id == lesson_id)
            .order_by(LearningMaterial.position.asc())
        )
    ).scalars().all()
    return list(rows)


async def add_learning_material(
    db: AsyncSession,
    *,
    lesson_id: UUID,
    payload: LearningMaterialCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> LearningMaterial:
    lesson = await db.get(Lesson, lesson_id)
    if lesson is None or lesson.deleted_at is not None:
        raise NotFoundError("Lesson not found.")

    asset = await db.get(MediaAsset, payload.asset_id)
    if asset is None:
        raise NotFoundError("Media asset not found.")
    if asset.visibility != "private" or asset.status != "ready":
        raise UnprocessableError(
            "Learning materials require a confirmed ('ready') private media asset."
        )

    material = LearningMaterial(
        lesson_id=lesson_id,
        asset_id=payload.asset_id,
        title=payload.title,
        position=payload.position,
    )
    db.add(material)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="learning_material.create",
        entity_type="learning_material",
        entity_id=material.id,
        metadata={"lessonId": str(lesson_id), "assetId": str(payload.asset_id)},
        ip=ip,
    )
    await db.commit()
    await db.refresh(material)
    return material


async def delete_learning_material(
    db: AsyncSession,
    *,
    lesson_id: UUID,
    material_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> None:
    material = await db.get(LearningMaterial, material_id)
    if material is None or material.lesson_id != lesson_id:
        raise NotFoundError("Learning material not found.")
    await db.delete(material)
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="learning_material.delete",
        entity_type="learning_material",
        entity_id=material_id,
        ip=ip,
    )
    await db.commit()
