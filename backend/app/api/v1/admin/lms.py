"""Admin NeuroAI Institute LMS router: categories, courses, modules, lessons, materials."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import (
    AuthContext,
    PaginationParams,
    get_client_ip,
    get_pagination,
    require_permission,
)
from app.core.permissions import Permission
from app.db.session import get_db
from app.schemas.admin_lms import (
    AdminCourseListItemOut,
    CourseCategoryCreateIn,
    CourseCategoryOut,
    CourseCategoryUpdateIn,
    CourseCreateIn,
    CourseModuleCreateIn,
    CourseModuleOut,
    CourseModuleUpdateIn,
    CourseOut,
    CourseUpdateIn,
    LearningMaterialCreateIn,
    LearningMaterialOut,
    LessonCreateIn,
    LessonOut,
    LessonReorderIn,
    LessonUpdateIn,
)
from app.schemas.common import PaginatedResponse
from app.services import admin_lms_service

router = APIRouter(tags=["admin-lms"])


# --- Course Categories ---


@router.get("/course-categories", response_model=PaginatedResponse[CourseCategoryOut])
async def list_course_categories(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
) -> PaginatedResponse[CourseCategoryOut]:
    items, total = await admin_lms_service.list_course_categories(
        db, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=[CourseCategoryOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post(
    "/course-categories",
    response_model=CourseCategoryOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_course_category(
    payload: CourseCategoryCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseCategoryOut:
    cat = await admin_lms_service.create_course_category(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return CourseCategoryOut.model_validate(cat)


@router.patch("/course-categories/{category_id}", response_model=CourseCategoryOut)
async def update_course_category(
    category_id: UUID,
    payload: CourseCategoryUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseCategoryOut:
    cat = await admin_lms_service.update_course_category(
        db,
        category_id=category_id,
        payload=payload,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return CourseCategoryOut.model_validate(cat)


@router.delete("/course-categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course_category(
    category_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_lms_service.delete_course_category(
        db, category_id=category_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Courses ---


@router.get("/courses", response_model=PaginatedResponse[AdminCourseListItemOut])
async def list_courses(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    status_filter: Literal["draft", "published", "archived"] | None = Query(
        default=None, alias="status"
    ),
    format_filter: Literal["recorded", "live", "hybrid"] | None = Query(
        default=None, alias="format"
    ),
    include_deleted: bool = Query(default=False, alias="includeDeleted"),
    search: str | None = Query(default=None, alias="q", max_length=120),
) -> PaginatedResponse[AdminCourseListItemOut]:
    items, total = await admin_lms_service.list_courses(
        db,
        status_filter=status_filter,
        format_filter=format_filter,
        include_deleted=include_deleted,
        search=search.strip() if search else None,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[
            AdminCourseListItemOut.model_validate(course).model_copy(
                update={"lesson_count": lessons, "active_enrollment_count": enrolled}
            )
            for course, lessons, enrolled in items
        ],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.get("/courses/{course_id}", response_model=CourseOut)
async def get_course(
    course_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseOut:
    return CourseOut.model_validate(await admin_lms_service.get_course(db, course_id=course_id))


@router.post("/courses", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: CourseCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseOut:
    course = await admin_lms_service.create_course(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return CourseOut.model_validate(course)


@router.patch("/courses/{course_id}", response_model=CourseOut)
async def update_course(
    course_id: UUID,
    payload: CourseUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseOut:
    course = await admin_lms_service.update_course(
        db, course_id=course_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return CourseOut.model_validate(course)


@router.post("/courses/{course_id}/publish", response_model=CourseOut)
async def publish_course(
    course_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseOut:
    course = await admin_lms_service.publish_course(
        db, course_id=course_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return CourseOut.model_validate(course)


@router.post("/courses/{course_id}/archive", response_model=CourseOut)
async def archive_course(
    course_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseOut:
    course = await admin_lms_service.archive_course(
        db, course_id=course_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return CourseOut.model_validate(course)


@router.delete("/courses/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_course(
    course_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_lms_service.soft_delete_course(
        db, course_id=course_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Course Modules ---


@router.get("/courses/{course_id}/modules", response_model=list[CourseModuleOut])
async def list_course_modules(
    course_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[CourseModuleOut]:
    rows = await admin_lms_service.list_course_modules(db, course_id=course_id)
    return [CourseModuleOut.model_validate(row) for row in rows]


@router.post(
    "/courses/{course_id}/modules",
    response_model=CourseModuleOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_course_module(
    course_id: UUID,
    payload: CourseModuleCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseModuleOut:
    module = await admin_lms_service.create_course_module(
        db, course_id=course_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return CourseModuleOut.model_validate(module)


@router.patch("/courses/{course_id}/modules/{module_id}", response_model=CourseModuleOut)
async def update_course_module(
    course_id: UUID,
    module_id: UUID,
    payload: CourseModuleUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> CourseModuleOut:
    module = await admin_lms_service.update_course_module(
        db,
        course_id=course_id,
        module_id=module_id,
        payload=payload,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return CourseModuleOut.model_validate(module)


@router.delete(
    "/courses/{course_id}/modules/{module_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_course_module(
    course_id: UUID,
    module_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_lms_service.soft_delete_course_module(
        db,
        course_id=course_id,
        module_id=module_id,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Lessons ---


@router.get("/courses/{course_id}/lessons", response_model=list[LessonOut])
async def list_lessons(
    course_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[LessonOut]:
    rows = await admin_lms_service.list_lessons(db, course_id=course_id)
    return [LessonOut.model_validate(row) for row in rows]


@router.post(
    "/courses/{course_id}/lessons",
    response_model=LessonOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_lesson(
    course_id: UUID,
    payload: LessonCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LessonOut:
    lesson = await admin_lms_service.create_lesson(
        db, course_id=course_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return LessonOut.model_validate(lesson)


@router.put("/courses/{course_id}/lessons/reorder", response_model=list[LessonOut])
async def reorder_lessons(
    course_id: UUID,
    payload: LessonReorderIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[LessonOut]:
    rows = await admin_lms_service.reorder_lessons(
        db,
        course_id=course_id,
        ordered_lesson_ids=payload.lesson_ids,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return [LessonOut.model_validate(row) for row in rows]


@router.patch("/courses/{course_id}/lessons/{lesson_id}", response_model=LessonOut)
async def update_lesson(
    course_id: UUID,
    lesson_id: UUID,
    payload: LessonUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LessonOut:
    lesson = await admin_lms_service.update_lesson(
        db,
        course_id=course_id,
        lesson_id=lesson_id,
        payload=payload,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return LessonOut.model_validate(lesson)


@router.delete(
    "/courses/{course_id}/lessons/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_lesson(
    course_id: UUID,
    lesson_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_lms_service.soft_delete_lesson(
        db,
        course_id=course_id,
        lesson_id=lesson_id,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Learning Materials ---


@router.get("/lessons/{lesson_id}/materials", response_model=list[LearningMaterialOut])
async def list_learning_materials(
    lesson_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[LearningMaterialOut]:
    rows = await admin_lms_service.list_learning_materials(db, lesson_id=lesson_id)
    return [LearningMaterialOut.model_validate(row) for row in rows]


@router.post(
    "/lessons/{lesson_id}/materials",
    response_model=LearningMaterialOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_learning_material(
    lesson_id: UUID,
    payload: LearningMaterialCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> LearningMaterialOut:
    material = await admin_lms_service.add_learning_material(
        db, lesson_id=lesson_id, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return LearningMaterialOut.model_validate(material)


@router.delete(
    "/lessons/{lesson_id}/materials/{material_id}", status_code=status.HTTP_204_NO_CONTENT
)
async def delete_learning_material(
    lesson_id: UUID,
    material_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.COURSE_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    await admin_lms_service.delete_learning_material(
        db,
        lesson_id=lesson_id,
        material_id=material_id,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
