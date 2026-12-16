"""Admin operations service: dashboard KPIs, users/staff, enrollments, payments, audit logs."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.permissions import STAFF_ROLES, UserRole
from app.models.commerce import Enrollment, Payment
from app.models.lms import Course
from app.models.ops import AuditLog, Notification
from app.models.solutions import ContactInquiry
from app.models.user import (
    OtpChallenge,
    Session,
    StaffRecoveryCode,
    StaffTotpCredential,
    User,
)
from app.schemas.admin_ops import (
    AdminUserRoleUpdateIn,
    AdminUserStatusUpdateIn,
    DashboardSummaryOut,
    EnrollmentRevokeIn,
    ManualEnrollmentCreateIn,
    StaffInviteIn,
)
from app.services.audit_service import record_audit_log
from app.services.auth_service import revoke_all_user_sessions


# ---------------------------------------------------------------------------
# Dashboard KPI Summary
# ---------------------------------------------------------------------------


async def get_dashboard_summary(db: AsyncSession) -> DashboardSummaryOut:
    total_students = (
        await db.execute(
            select(func.count(User.id)).where(
                User.role == UserRole.STUDENT.value, User.deleted_at.is_(None)
            )
        )
    ).scalar_one()
    active_students = (
        await db.execute(
            select(func.count(User.id)).where(
                User.role == UserRole.STUDENT.value,
                User.status == "active",
                User.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    total_staff = (
        await db.execute(
            select(func.count(User.id)).where(
                User.role.in_([r.value for r in STAFF_ROLES]),
                User.deleted_at.is_(None),
            )
        )
    ).scalar_one()
    published_courses = (
        await db.execute(
            select(func.count(Course.id)).where(
                Course.status == "published", Course.deleted_at.is_(None)
            )
        )
    ).scalar_one()
    draft_courses = (
        await db.execute(
            select(func.count(Course.id)).where(
                Course.status == "draft", Course.deleted_at.is_(None)
            )
        )
    ).scalar_one()
    active_enrollments = (
        await db.execute(
            select(func.count(Enrollment.id)).where(Enrollment.status == "active")
        )
    ).scalar_one()
    open_inquiries = (
        await db.execute(
            select(func.count(ContactInquiry.id)).where(
                ContactInquiry.status.in_(["new", "in_progress"])
            )
        )
    ).scalar_one()
    paid_revenue_cents = (
        await db.execute(
            select(
                func.coalesce(
                    func.sum(Payment.amount_cents - Payment.amount_refunded_cents), 0
                )
            ).where(Payment.status.in_(["paid", "partially_refunded"]))
        )
    ).scalar_one()
    payments_needing_review = (
        await db.execute(
            select(func.count(Payment.id)).where(Payment.needs_review.is_(True))
        )
    ).scalar_one()

    return DashboardSummaryOut(
        total_students=int(total_students),
        active_students=int(active_students),
        total_staff=int(total_staff),
        published_courses=int(published_courses),
        draft_courses=int(draft_courses),
        active_enrollments=int(active_enrollments),
        open_inquiries=int(open_inquiries),
        paid_revenue_cents=int(paid_revenue_cents),
        payments_needing_review=int(payments_needing_review),
    )


# ---------------------------------------------------------------------------
# Users & Staff Management
# ---------------------------------------------------------------------------


def _contains(term: str) -> str:
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


async def list_users(
    db: AsyncSession,
    *,
    role_filter: str | None,
    status_filter: str | None,
    search: str | None = None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[User, int]], int]:
    filters = []
    if role_filter is not None:
        filters.append(User.role == role_filter)
    if status_filter is not None:
        filters.append(User.status == status_filter)
    if search:
        pattern = _contains(search)
        filters.append(
            or_(User.email.ilike(pattern, escape="\\"), User.display_name.ilike(pattern, escape="\\"))
        )

    enrollment_count = (
        select(func.count(Enrollment.id))
        .where(Enrollment.user_id == User.id, Enrollment.status == "active")
        .correlate(User)
        .scalar_subquery()
    )
    total = (await db.execute(select(func.count(User.id)).where(*filters))).scalar_one()
    rows = (
        await db.execute(
            select(User, enrollment_count)
            .where(*filters)
            .order_by(User.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return [(row[0], int(row[1])) for row in rows], int(total)


async def get_user(db: AsyncSession, *, user_id: UUID) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found.")
    return user


async def invite_staff_user(
    db: AsyncSession,
    *,
    payload: StaffInviteIn,
    actor_id: UUID,
    ip: str | None,
) -> User:
    """Create a staff account (pending until first email OTP verification)."""
    user = User(
        email=payload.email.strip().lower(),
        first_name=payload.first_name,
        last_name=payload.last_name,
        phone_e164=payload.phone_e164,
        role=payload.role,
        status="pending",
    )
    db.add(user)
    await db.flush()
    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="staff.invite",
        entity_type="user",
        entity_id=user.id,
        metadata={"role": user.role},
        ip=ip,
    )
    await db.commit()
    await db.refresh(user)
    return user


async def update_user_status(
    db: AsyncSession,
    *,
    target_user_id: UUID,
    payload: AdminUserStatusUpdateIn,
    actor: User,
    ip: str | None,
) -> User:
    if target_user_id == actor.id:
        raise ConflictError("You cannot modify your own account status.")

    target = await get_user(db, user_id=target_user_id)
    if target.status == "deleted":
        raise ConflictError("Deleted accounts cannot be modified.")
    if target.role in {r.value for r in STAFF_ROLES} and actor.role != UserRole.SUPER_ADMIN.value:
        raise ForbiddenError("Only super admins may modify staff accounts.")

    if payload.status == "active" and target.email_verified_at is None and target.phone_verified_at is None:
        raise ConflictError("Account requires verified email or phone before activation.")

    target.status = payload.status
    if payload.status == "suspended":
        await revoke_all_user_sessions(db, user_id=target.id, reason="suspended")

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="user.status_update",
        entity_type="user",
        entity_id=target.id,
        metadata={"status": target.status},
        ip=ip,
    )
    await db.commit()
    await db.refresh(target)
    return target


async def update_user_role(
    db: AsyncSession,
    *,
    target_user_id: UUID,
    payload: AdminUserRoleUpdateIn,
    actor: User,
    ip: str | None,
) -> User:
    if target_user_id == actor.id:
        raise ConflictError("You cannot modify your own role.")

    target = await get_user(db, user_id=target_user_id)
    if target.status == "deleted":
        raise ConflictError("Deleted accounts cannot change roles.")

    previous_role = target.role
    target.role = payload.role
    await revoke_all_user_sessions(db, user_id=target.id, reason="role_changed")

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="user.role_update",
        entity_type="user",
        entity_id=target.id,
        metadata={"fromRole": previous_role, "toRole": payload.role},
        ip=ip,
    )
    await db.commit()
    await db.refresh(target)
    return target


async def anonymize_user_account(
    db: AsyncSession,
    *,
    target_user_id: UUID,
    actor: User,
    ip: str | None,
) -> User:
    """Anonymize a user per PDF rule 6.11 while retaining payment/enrollment/audit history."""
    if target_user_id == actor.id:
        raise ConflictError("You cannot anonymize your own account.")

    target = await get_user(db, user_id=target_user_id)
    if target.status == "deleted":
        return target
    if target.role in {r.value for r in STAFF_ROLES} and actor.role != UserRole.SUPER_ADMIN.value:
        raise ForbiddenError("Only super admins may anonymize staff accounts.")

    now = datetime.now(UTC)
    anonymized_email = f"deleted+{target.id}@invalid.example"
    target.email = anonymized_email
    target.first_name = "Deleted"
    target.last_name = "user"
    target.password_hash = None
    target.phone_e164 = None
    target.email_verified_at = None
    target.phone_verified_at = None
    target.status = "deleted"
    target.deleted_at = now

    await db.execute(delete(Session).where(Session.user_id == target.id))
    await db.execute(delete(OtpChallenge).where(OtpChallenge.user_id == target.id))
    await db.execute(
        delete(StaffTotpCredential).where(StaffTotpCredential.user_id == target.id)
    )
    await db.execute(
        delete(StaffRecoveryCode).where(StaffRecoveryCode.user_id == target.id)
    )
    await db.execute(
        update(Notification)
        .where(Notification.user_id == target.id)
        .values(recipient=anonymized_email)
    )

    await record_audit_log(
        db,
        actor_user_id=actor.id,
        action="user.anonymize",
        entity_type="user",
        entity_id=target.id,
        ip=ip,
    )
    await db.commit()
    await db.refresh(target)
    return target


# ---------------------------------------------------------------------------
# Enrollments (List, Manual Grant, Revoke)
# ---------------------------------------------------------------------------


async def list_enrollments(
    db: AsyncSession,
    *,
    course_id: UUID | None,
    user_id: UUID | None,
    status_filter: str | None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Enrollment, str, str, str]], int]:
    """List enrollments with the student's name/email and the course title joined in."""
    filters = []
    if course_id is not None:
        filters.append(Enrollment.course_id == course_id)
    if user_id is not None:
        filters.append(Enrollment.user_id == user_id)
    if status_filter is not None:
        filters.append(Enrollment.status == status_filter)

    total = (
        await db.execute(select(func.count(Enrollment.id)).where(*filters))
    ).scalar_one()
    rows = (
        await db.execute(
            select(Enrollment, User.display_name, User.email, Course.title)
            .join(User, User.id == Enrollment.user_id)
            .join(Course, Course.id == Enrollment.course_id)
            .where(*filters)
            .order_by(Enrollment.enrolled_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return [(row[0], row[1], row[2], row[3]) for row in rows], int(total)


async def grant_manual_enrollment(
    db: AsyncSession,
    *,
    payload: ManualEnrollmentCreateIn,
    actor_id: UUID,
    ip: str | None,
) -> Enrollment:
    """Grant or reactivate a manual course enrollment (e.g., scholarship/offline payment)."""
    student = await db.get(User, payload.user_id)
    if student is None or student.deleted_at is not None:
        raise NotFoundError("Target user not found.")
    course = await db.get(Course, payload.course_id)
    if course is None or course.deleted_at is not None:
        raise NotFoundError("Target course not found.")

    existing = (
        await db.execute(
            select(Enrollment).where(
                Enrollment.user_id == payload.user_id,
                Enrollment.course_id == payload.course_id,
            )
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    if existing is not None:
        if existing.status == "active":
            raise ConflictError("User is already actively enrolled in this course.")
        existing.status = "active"
        existing.source = "manual"
        existing.payment_id = None
        existing.granted_by = actor_id
        existing.grant_note = payload.grant_note
        existing.revoked_at = None
        existing.revoke_reason = None
        existing.enrolled_at = now
        enrollment = existing
    else:
        enrollment = Enrollment(
            user_id=payload.user_id,
            course_id=payload.course_id,
            source="manual",
            status="active",
            granted_by=actor_id,
            grant_note=payload.grant_note,
        )
        db.add(enrollment)
        await db.flush()

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="enrollment.manual_grant",
        entity_type="enrollment",
        entity_id=enrollment.id,
        metadata={"userId": str(payload.user_id), "courseId": str(payload.course_id)},
        ip=ip,
    )
    await db.commit()
    await db.refresh(enrollment)
    return enrollment


async def revoke_enrollment(
    db: AsyncSession,
    *,
    enrollment_id: UUID,
    payload: EnrollmentRevokeIn,
    actor_id: UUID,
    ip: str | None,
) -> Enrollment:
    enrollment = await db.get(Enrollment, enrollment_id)
    if enrollment is None:
        raise NotFoundError("Enrollment not found.")
    if enrollment.status == "revoked":
        return enrollment

    enrollment.status = "revoked"
    enrollment.revoked_at = datetime.now(UTC)
    enrollment.revoke_reason = payload.revoke_reason

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="enrollment.revoke",
        entity_type="enrollment",
        entity_id=enrollment.id,
        metadata={"reason": payload.revoke_reason},
        ip=ip,
    )
    await db.commit()
    await db.refresh(enrollment)
    return enrollment


# ---------------------------------------------------------------------------
# Payments (Admin Read & Review Resolution)
# ---------------------------------------------------------------------------


async def list_payments(
    db: AsyncSession,
    *,
    status_filter: str | None,
    needs_review: bool | None,
    search: str | None = None,
    page: int,
    page_size: int,
) -> tuple[list[tuple[Payment, str, str]], int]:
    """List payments with the paying student's name and email joined in."""
    filters = []
    if status_filter is not None:
        filters.append(Payment.status == status_filter)
    if needs_review is not None:
        filters.append(Payment.needs_review.is_(needs_review))
    if search:
        pattern = _contains(search)
        filters.append(
            or_(
                User.email.ilike(pattern, escape="\\"),
                User.display_name.ilike(pattern, escape="\\"),
                Payment.course_title.ilike(pattern, escape="\\"),
            )
        )

    total = (
        await db.execute(
            select(func.count(Payment.id)).join(User, User.id == Payment.user_id).where(*filters)
        )
    ).scalar_one()
    rows = (
        await db.execute(
            select(Payment, User.display_name, User.email)
            .join(User, User.id == Payment.user_id)
            .where(*filters)
            .order_by(Payment.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).all()
    return [(row[0], row[1], row[2]) for row in rows], int(total)


async def get_payment(db: AsyncSession, *, payment_id: UUID) -> Payment:
    payment = await db.get(Payment, payment_id)
    if payment is None:
        raise NotFoundError("Payment not found.")
    return payment


async def resolve_payment_review(
    db: AsyncSession,
    *,
    payment_id: UUID,
    actor_id: UUID,
    ip: str | None,
) -> Payment:
    payment = await get_payment(db, payment_id=payment_id)
    previous_reason = payment.review_reason
    # Satisfy payments_review_reason_pair_check: clear both together
    payment.needs_review = False
    payment.review_reason = None

    await record_audit_log(
        db,
        actor_user_id=actor_id,
        action="payment.resolve_review",
        entity_type="payment",
        entity_id=payment.id,
        metadata={"previousReason": previous_reason},
        ip=ip,
    )
    await db.commit()
    await db.refresh(payment)
    return payment


# ---------------------------------------------------------------------------
# Audit Logs (Super Admin Read-Only)
# ---------------------------------------------------------------------------


async def list_audit_logs(
    db: AsyncSession,
    *,
    actor_user_id: UUID | None,
    entity_type: str | None,
    action: str | None,
    page: int,
    page_size: int,
) -> tuple[list[AuditLog], int]:
    filters = []
    if actor_user_id is not None:
        filters.append(AuditLog.actor_user_id == actor_user_id)
    if entity_type is not None:
        filters.append(AuditLog.entity_type == entity_type)
    if action is not None:
        filters.append(AuditLog.action == action)

    total = (await db.execute(select(func.count(AuditLog.id)).where(*filters))).scalar_one()
    rows = (
        await db.execute(
            select(AuditLog)
            .where(*filters)
            .order_by(AuditLog.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    ).scalars().all()
    return list(rows), int(total)
