"""Student portal router (/learn in the web app). Closed by default: students only."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import AuthContext, PaginationParams, get_pagination, require_student
from app.db.session import get_db
from app.schemas.common import PaginatedResponse
from app.schemas.student import (
    CoursePlayerOut,
    EnrollmentOut,
    LessonDetailOut,
    LessonProgressIn,
    LessonProgressUpdateOut,
    StudentDashboardOut,
    StudentPaymentOut,
    StudentProfileOut,
    StudentProfileUpdateIn,
)
from app.services import student_service

router = APIRouter(
    prefix="/student",
    tags=["student"],
    dependencies=[Depends(require_student)],
)

StudentAuth = Annotated[AuthContext, Depends(require_student)]
Db = Annotated[AsyncSession, Depends(get_db)]


# --- Profile ---


@router.get("/profile", response_model=StudentProfileOut)
async def get_profile(auth: StudentAuth) -> StudentProfileOut:
    return StudentProfileOut.model_validate(auth.user)


@router.patch("/profile", response_model=StudentProfileOut)
async def update_profile(
    payload: StudentProfileUpdateIn, auth: StudentAuth, db: Db
) -> StudentProfileOut:
    user = await student_service.update_profile(db, user=auth.user, payload=payload)
    return StudentProfileOut.model_validate(user)


# --- Dashboard & Enrollments ---


@router.get("/dashboard", response_model=StudentDashboardOut)
async def get_dashboard(auth: StudentAuth, db: Db) -> StudentDashboardOut:
    return await student_service.get_dashboard(db, user_id=auth.user.id)


@router.get("/enrollments", response_model=PaginatedResponse[EnrollmentOut])
async def list_enrollments(
    auth: StudentAuth,
    db: Db,
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    status_filter: Literal["active", "revoked"] | None = Query(default=None, alias="status"),
) -> PaginatedResponse[EnrollmentOut]:
    items, total = await student_service.list_enrollments(
        db,
        user_id=auth.user.id,
        status_filter=status_filter,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=items, page=pagination.page, page_size=pagination.page_size, total_items=total
    )


# --- Course Player ---


@router.get("/courses/{course_id}", response_model=CoursePlayerOut)
async def get_course_player(course_id: UUID, auth: StudentAuth, db: Db) -> CoursePlayerOut:
    return await student_service.get_course_player(
        db, user_id=auth.user.id, course_id=course_id
    )


@router.get("/courses/{course_id}/lessons/{lesson_id}", response_model=LessonDetailOut)
async def get_lesson(
    course_id: UUID, lesson_id: UUID, auth: StudentAuth, db: Db
) -> LessonDetailOut:
    return await student_service.get_lesson(
        db, user_id=auth.user.id, course_id=course_id, lesson_id=lesson_id
    )


@router.put(
    "/courses/{course_id}/lessons/{lesson_id}/progress",
    response_model=LessonProgressUpdateOut,
)
async def record_lesson_progress(
    course_id: UUID,
    lesson_id: UUID,
    payload: LessonProgressIn,
    auth: StudentAuth,
    db: Db,
) -> LessonProgressUpdateOut:
    return await student_service.record_lesson_progress(
        db, user_id=auth.user.id, course_id=course_id, lesson_id=lesson_id, payload=payload
    )


@router.post(
    "/courses/{course_id}/lessons/{lesson_id}/complete",
    response_model=LessonProgressUpdateOut,
)
async def mark_lesson_complete(
    course_id: UUID, lesson_id: UUID, auth: StudentAuth, db: Db
) -> LessonProgressUpdateOut:
    return await student_service.mark_lesson_complete(
        db, user_id=auth.user.id, course_id=course_id, lesson_id=lesson_id
    )


# --- Payments ---


@router.get("/payments", response_model=PaginatedResponse[StudentPaymentOut])
async def list_payments(
    auth: StudentAuth,
    db: Db,
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
) -> PaginatedResponse[StudentPaymentOut]:
    items, total = await student_service.list_payments(
        db, user_id=auth.user.id, page=pagination.page, page_size=pagination.page_size
    )
    return PaginatedResponse.build(
        items=[StudentPaymentOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )
