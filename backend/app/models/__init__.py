"""Re-export all 26 SQLAlchemy 2.0 ORM models for metadata registration."""

from app.models.cms import Faq, MediaAsset, Page, SiteSetting, TeamMember
from app.models.commerce import Enrollment, LessonProgress, Payment, StripeWebhookEvent
from app.models.lms import Course, CourseCategory, CourseModule, LearningMaterial, Lesson
from app.models.ops import AuditLog, Notification
from app.models.solutions import (
    ContactInquiry,
    Industry,
    PortfolioProject,
    PortfolioProjectService,
    Service,
)
from app.models.user import (
    OtpChallenge,
    Session,
    StaffRecoveryCode,
    StaffTotpCredential,
    User,
)

__all__ = [
    "AuditLog",
    "ContactInquiry",
    "Course",
    "CourseCategory",
    "CourseModule",
    "Enrollment",
    "Faq",
    "Industry",
    "LearningMaterial",
    "Lesson",
    "LessonProgress",
    "MediaAsset",
    "Notification",
    "OtpChallenge",
    "Page",
    "Payment",
    "PortfolioProject",
    "PortfolioProjectService",
    "Service",
    "Session",
    "SiteSetting",
    "StaffRecoveryCode",
    "StaffTotpCredential",
    "StripeWebhookEvent",
    "TeamMember",
    "User",
]
