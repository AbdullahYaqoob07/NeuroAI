"""Admin operations schemas: dashboard KPIs, users/staff, enrollments, payments, audit logs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import AliasChoices, EmailStr, Field, field_validator

from app.schemas.common import CamelModel, PHONE_E164_PATTERN, StrictInputModel, coerce_ip_str


class DashboardSummaryOut(CamelModel):
    total_students: int
    active_students: int
    total_staff: int
    published_courses: int
    draft_courses: int
    active_enrollments: int
    open_inquiries: int
    paid_revenue_cents: int
    payments_needing_review: int


class AdminUserOut(CamelModel):
    id: UUID
    email: str
    first_name: str
    last_name: str
    phone_e164: str | None
    role: str
    status: str
    email_verified_at: datetime | None
    phone_verified_at: datetime | None
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None


class StaffInviteIn(StrictInputModel):
    email: EmailStr
    first_name: str = Field(min_length=1, max_length=120)
    last_name: str = Field(min_length=1, max_length=120)
    phone_e164: str | None = Field(default=None, pattern=PHONE_E164_PATTERN)
    role: Literal["admin", "super_admin"] = "admin"


class AdminUserStatusUpdateIn(StrictInputModel):
    status: Literal["active", "suspended"]


class AdminUserRoleUpdateIn(StrictInputModel):
    role: Literal["student", "admin", "super_admin"]


class ManualEnrollmentCreateIn(StrictInputModel):
    user_id: UUID
    course_id: UUID
    grant_note: str | None = Field(default=None, max_length=500)


class EnrollmentRevokeIn(StrictInputModel):
    revoke_reason: Literal["refund", "dispute", "admin"] = "admin"


class EnrollmentOut(CamelModel):
    id: UUID
    user_id: UUID
    course_id: UUID
    source: str
    payment_id: UUID | None
    status: str
    enrolled_at: datetime
    completed_at: datetime | None
    revoked_at: datetime | None
    revoke_reason: str | None
    granted_by: UUID | None
    grant_note: str | None
    created_at: datetime
    updated_at: datetime


class PaymentOut(CamelModel):
    id: UUID
    user_id: UUID
    course_id: UUID
    status: str
    amount_cents: int
    currency: str
    course_title: str
    amount_refunded_cents: int
    stripe_checkout_session_id: str | None
    stripe_payment_intent_id: str | None
    checkout_expires_at: datetime | None
    dispute_status: str | None
    needs_review: bool
    review_reason: str | None
    paid_at: datetime | None
    refunded_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AuditLogOut(CamelModel):
    id: UUID
    actor_user_id: UUID | None
    action: str
    entity_type: str
    entity_id: str | None
    metadata: dict[str, Any] = Field(
        validation_alias=AliasChoices("metadata_json", "metadata")
    )
    ip: str | None
    request_id: str | None
    created_at: datetime

    @field_validator("ip", mode="before")
    @classmethod
    def _serialize_ip(cls, value: object) -> str | None:
        return coerce_ip_str(value)


class AdminUserListItemOut(AdminUserOut):
    enrollment_count: int = 0


class AdminEnrollmentListItemOut(EnrollmentOut):
    student_name: str | None = None
    student_email: str | None = None
    course_title: str | None = None


class AdminPaymentListItemOut(PaymentOut):
    student_name: str | None = None
    student_email: str | None = None


class MonthlyMetricOut(CamelModel):
    month: str
    revenue_cents: int
    enrollments: int
    signups: int


class StatusCountOut(CamelModel):
    key: str
    count: int
    amount_cents: int = 0


class TopCourseOut(CamelModel):
    course_id: UUID
    title: str
    active_enrollments: int
    completed_enrollments: int
    revenue_cents: int


class DashboardAnalyticsOut(CamelModel):
    months: list[MonthlyMetricOut]
    payment_status: list[StatusCountOut]
    enrollment_source: list[StatusCountOut]
    inquiry_status: list[StatusCountOut]
    inquiry_source: list[StatusCountOut]
    top_courses: list[TopCourseOut]
    completion_rate_percent: int
    refunded_cents: int
