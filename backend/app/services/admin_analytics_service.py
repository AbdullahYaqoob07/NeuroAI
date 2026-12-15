"""Admin dashboard analytics: monthly trends and breakdowns for charts.

Kept separate from the KPI summary so chart queries can evolve without
touching the headline counters in ``admin_ops_service``.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import Date, and_, case, cast, func, literal_column, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import UserRole
from app.models.commerce import Enrollment, Payment
from app.models.lms import Course
from app.models.solutions import ContactInquiry
from app.models.user import User
from app.schemas.admin_ops import (
    DashboardAnalyticsOut,
    MonthlyMetricOut,
    StatusCountOut,
    TopCourseOut,
)

REVENUE_STATUSES = ("paid", "partially_refunded")
TOP_COURSES_LIMIT = 5


def _month_floor(column):  # type: ignore[no-untyped-def]
    return cast(func.date_trunc("month", func.timezone("UTC", column)), Date)


def _month_starts(now: datetime, months: int) -> list[datetime]:
    year, month = now.year, now.month
    starts: list[datetime] = []
    for _ in range(months):
        starts.append(datetime(year, month, 1, tzinfo=UTC))
        month -= 1
        if month == 0:
            month, year = 12, year - 1
    return list(reversed(starts))


async def _monthly_counts(db: AsyncSession, stmt) -> dict[str, int]:  # type: ignore[no-untyped-def]
    return {row[0].strftime("%Y-%m"): int(row[1]) for row in (await db.execute(stmt)).all()}


async def get_dashboard_analytics(db: AsyncSession, *, months: int) -> DashboardAnalyticsOut:
    now = datetime.now(UTC)
    starts = _month_starts(now, months)
    window_start = starts[0]

    paid_month = _month_floor(Payment.paid_at)
    revenue = await _monthly_counts(
        db,
        select(paid_month, func.sum(Payment.amount_cents - Payment.amount_refunded_cents))
        .where(Payment.status.in_(REVENUE_STATUSES), Payment.paid_at >= window_start)
        .group_by(paid_month),
    )
    enrolled_month = _month_floor(Enrollment.enrolled_at)
    enrollments = await _monthly_counts(
        db,
        select(enrolled_month, func.count(Enrollment.id))
        .where(Enrollment.enrolled_at >= window_start)
        .group_by(enrolled_month),
    )
    signup_month = _month_floor(User.created_at)
    signups = await _monthly_counts(
        db,
        select(signup_month, func.count(User.id))
        .where(
            User.role == UserRole.STUDENT.value,
            User.deleted_at.is_(None),
            User.created_at >= window_start,
        )
        .group_by(signup_month),
    )

    month_rows = [
        MonthlyMetricOut(
            month=key,
            revenue_cents=revenue.get(key, 0),
            enrollments=enrollments.get(key, 0),
            signups=signups.get(key, 0),
        )
        for key in (start.strftime("%Y-%m") for start in starts)
    ]

    payment_status = [
        StatusCountOut(key=row[0], count=int(row[1]), amount_cents=int(row[2]))
        for row in (
            await db.execute(
                select(Payment.status, func.count(Payment.id), func.sum(Payment.amount_cents))
                .group_by(Payment.status)
                .order_by(func.count(Payment.id).desc())
            )
        ).all()
    ]
    enrollment_source = await _grouped(db, Enrollment.source, Enrollment.status == "active")
    inquiry_status = await _grouped(db, ContactInquiry.status)
    inquiry_source = await _grouped(db, ContactInquiry.source)

    net_revenue = func.coalesce(
        func.sum(
            case(
                (
                    Payment.status.in_(REVENUE_STATUSES),
                    Payment.amount_cents - Payment.amount_refunded_cents,
                ),
                else_=0,
            )
        ),
        0,
    )
    revenue_by_course = (
        select(Payment.course_id.label("course_id"), net_revenue.label("revenue_cents"))
        .group_by(Payment.course_id)
        .subquery()
    )
    active = Enrollment.status == "active"
    active_count = func.count(Enrollment.id).filter(active)
    completed_count = func.count(Enrollment.id).filter(
        and_(active, Enrollment.completed_at.is_not(None))
    )
    top_rows = (
        await db.execute(
            select(
                Course.id,
                Course.title,
                active_count,
                completed_count,
                func.coalesce(func.max(revenue_by_course.c.revenue_cents), 0),
            )
            .join(Enrollment, Enrollment.course_id == Course.id, isouter=True)
            .join(revenue_by_course, revenue_by_course.c.course_id == Course.id, isouter=True)
            .where(Course.deleted_at.is_(None))
            .group_by(Course.id, Course.title)
            .order_by(active_count.desc(), Course.title)
            .limit(TOP_COURSES_LIMIT)
        )
    ).all()
    top_courses = [
        TopCourseOut(
            course_id=row[0],
            title=row[1],
            active_enrollments=int(row[2]),
            completed_enrollments=int(row[3]),
            revenue_cents=int(row[4]),
        )
        for row in top_rows
    ]

    totals = (
        await db.execute(select(active_count, completed_count).select_from(Enrollment))
    ).one()
    refunded_cents = (
        await db.execute(select(func.coalesce(func.sum(Payment.amount_refunded_cents), 0)))
    ).scalar_one()
    completion_rate = round(100 * int(totals[1]) / int(totals[0])) if totals[0] else 0

    return DashboardAnalyticsOut(
        months=month_rows,
        payment_status=payment_status,
        enrollment_source=enrollment_source,
        inquiry_status=inquiry_status,
        inquiry_source=inquiry_source,
        top_courses=top_courses,
        completion_rate_percent=completion_rate,
        refunded_cents=int(refunded_cents),
    )


async def _grouped(db: AsyncSession, column, *filters) -> list[StatusCountOut]:  # type: ignore[no-untyped-def]
    count = func.count(literal_column("*"))
    stmt = select(column, count).where(*filters).group_by(column).order_by(count.desc())
    rows = (await db.execute(stmt)).all()
    return [StatusCountOut(key=row[0], count=int(row[1])) for row in rows]
