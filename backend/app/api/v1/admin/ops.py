"""Admin operations router: users/staff, enrollments, payments, and audit logs."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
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
from app.schemas.admin_ops import (
    AdminEnrollmentListItemOut,
    AdminPaymentListItemOut,
    AdminUserListItemOut,
    AdminUserOut,
    AdminUserRoleUpdateIn,
    AdminUserStatusUpdateIn,
    AuditLogOut,
    EnrollmentOut,
    EnrollmentRevokeIn,
    ManualEnrollmentCreateIn,
    PaymentOut,
    StaffInviteIn,
)
from app.schemas.common import PaginatedResponse
from app.services import admin_ops_service

router = APIRouter(tags=["admin-ops"])


# --- Users & Staff ---


@router.get("/users", response_model=PaginatedResponse[AdminUserListItemOut])
async def list_users(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.USER_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    role: Literal["student", "admin", "super_admin"] | None = Query(default=None),
    status_filter: Literal["pending", "active", "suspended", "deleted"] | None = Query(
        default=None, alias="status"
    ),
    search: str | None = Query(default=None, alias="q", max_length=120),
) -> PaginatedResponse[AdminUserListItemOut]:
    items, total = await admin_ops_service.list_users(
        db,
        role_filter=role,
        status_filter=status_filter,
        search=search.strip() if search else None,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[
            AdminUserListItemOut.model_validate(user).model_copy(
                update={"enrollment_count": count}
            )
            for user, count in items
        ],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.get("/users/{user_id}", response_model=AdminUserOut)
async def get_user(
    user_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.USER_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminUserOut:
    return AdminUserOut.model_validate(await admin_ops_service.get_user(db, user_id=user_id))


@router.post("/users/staff", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
async def invite_staff(
    payload: StaffInviteIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.STAFF_MANAGE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminUserOut:
    user = await admin_ops_service.invite_staff_user(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return AdminUserOut.model_validate(user)


@router.patch("/users/{user_id}/status", response_model=AdminUserOut)
async def update_user_status(
    user_id: UUID,
    payload: AdminUserStatusUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.USER_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminUserOut:
    user = await admin_ops_service.update_user_status(
        db,
        target_user_id=user_id,
        payload=payload,
        actor=auth.user,
        ip=get_client_ip(request),
    )
    return AdminUserOut.model_validate(user)


@router.patch("/users/{user_id}/role", response_model=AdminUserOut)
async def update_user_role(
    user_id: UUID,
    payload: AdminUserRoleUpdateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.STAFF_MANAGE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminUserOut:
    user = await admin_ops_service.update_user_role(
        db,
        target_user_id=user_id,
        payload=payload,
        actor=auth.user,
        ip=get_client_ip(request),
    )
    return AdminUserOut.model_validate(user)


@router.post("/users/{user_id}/anonymize", response_model=AdminUserOut)
async def anonymize_user(
    user_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.USER_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> AdminUserOut:
    user = await admin_ops_service.anonymize_user_account(
        db, target_user_id=user_id, actor=auth.user, ip=get_client_ip(request)
    )
    return AdminUserOut.model_validate(user)


# --- Enrollments ---


@router.get("/enrollments", response_model=PaginatedResponse[AdminEnrollmentListItemOut])
async def list_enrollments(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.ENROLLMENT_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    course_id: UUID | None = Query(default=None, alias="courseId"),
    user_id: UUID | None = Query(default=None, alias="userId"),
    status_filter: Literal["active", "revoked"] | None = Query(default=None, alias="status"),
) -> PaginatedResponse[AdminEnrollmentListItemOut]:
    items, total = await admin_ops_service.list_enrollments(
        db,
        course_id=course_id,
        user_id=user_id,
        status_filter=status_filter,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[
            AdminEnrollmentListItemOut.model_validate(enrollment).model_copy(
                update={"student_name": name, "student_email": email, "course_title": title}
            )
            for enrollment, name, email, title in items
        ],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.post(
    "/enrollments/manual",
    response_model=EnrollmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def grant_manual_enrollment(
    payload: ManualEnrollmentCreateIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.ENROLLMENT_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EnrollmentOut:
    enrollment = await admin_ops_service.grant_manual_enrollment(
        db, payload=payload, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return EnrollmentOut.model_validate(enrollment)


@router.post("/enrollments/{enrollment_id}/revoke", response_model=EnrollmentOut)
async def revoke_enrollment(
    enrollment_id: UUID,
    payload: EnrollmentRevokeIn,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.ENROLLMENT_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> EnrollmentOut:
    enrollment = await admin_ops_service.revoke_enrollment(
        db,
        enrollment_id=enrollment_id,
        payload=payload,
        actor_id=auth.user.id,
        ip=get_client_ip(request),
    )
    return EnrollmentOut.model_validate(enrollment)


# --- Payments ---


@router.get("/payments", response_model=PaginatedResponse[AdminPaymentListItemOut])
async def list_payments(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.PAYMENT_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    status_filter: Literal[
        "pending", "paid", "failed", "expired", "partially_refunded", "refunded"
    ]
    | None = Query(default=None, alias="status"),
    needs_review: bool | None = Query(default=None, alias="needsReview"),
    search: str | None = Query(default=None, alias="q", max_length=120),
) -> PaginatedResponse[AdminPaymentListItemOut]:
    items, total = await admin_ops_service.list_payments(
        db,
        status_filter=status_filter,
        needs_review=needs_review,
        search=search.strip() if search else None,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[
            AdminPaymentListItemOut.model_validate(payment).model_copy(
                update={"student_name": name, "student_email": email}
            )
            for payment, name, email in items
        ],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )


@router.get("/payments/{payment_id}", response_model=PaymentOut)
async def get_payment(
    payment_id: UUID,
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.PAYMENT_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentOut:
    return PaymentOut.model_validate(
        await admin_ops_service.get_payment(db, payment_id=payment_id)
    )


@router.post("/payments/{payment_id}/resolve-review", response_model=PaymentOut)
async def resolve_payment_review(
    payment_id: UUID,
    request: Request,
    auth: Annotated[AuthContext, Depends(require_permission(Permission.PAYMENT_WRITE))],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> PaymentOut:
    payment = await admin_ops_service.resolve_payment_review(
        db, payment_id=payment_id, actor_id=auth.user.id, ip=get_client_ip(request)
    )
    return PaymentOut.model_validate(payment)


# --- Audit Logs (Super Admin Only) ---


@router.get("/audit-logs", response_model=PaginatedResponse[AuditLogOut])
async def list_audit_logs(
    _auth: Annotated[AuthContext, Depends(require_permission(Permission.AUDIT_READ))],
    db: Annotated[AsyncSession, Depends(get_db)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    actor_user_id: UUID | None = Query(default=None, alias="actorUserId"),
    entity_type: str | None = Query(default=None, alias="entityType"),
    action: str | None = Query(default=None),
) -> PaginatedResponse[AuditLogOut]:
    items, total = await admin_ops_service.list_audit_logs(
        db,
        actor_user_id=actor_user_id,
        entity_type=entity_type,
        action=action,
        page=pagination.page,
        page_size=pagination.page_size,
    )
    return PaginatedResponse.build(
        items=[AuditLogOut.model_validate(item) for item in items],
        page=pagination.page,
        page_size=pagination.page_size,
        total_items=total,
    )
