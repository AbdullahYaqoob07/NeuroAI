/** Response shapes of the FastAPI admin endpoints (camelCase, as served). */

export type Paginated<T> = {
  items: T[];
  pagination: { page: number; pageSize: number; totalItems: number; totalPages: number };
};

export type DashboardSummary = {
  totalStudents: number;
  activeStudents: number;
  totalStaff: number;
  publishedCourses: number;
  draftCourses: number;
  activeEnrollments: number;
  openInquiries: number;
  paidRevenueCents: number;
  paymentsNeedingReview: number;
};

export type KeyCount = { key: string; count: number; amountCents: number };

export type DashboardAnalytics = {
  months: { month: string; revenueCents: number; enrollments: number; signups: number }[];
  paymentStatus: KeyCount[];
  enrollmentSource: KeyCount[];
  inquiryStatus: KeyCount[];
  inquirySource: KeyCount[];
  topCourses: {
    courseId: string;
    title: string;
    activeEnrollments: number;
    completedEnrollments: number;
    revenueCents: number;
  }[];
  completionRatePercent: number;
  refundedCents: number;
};

export type CourseStatus = "draft" | "published" | "archived";
export type CourseFormat = "recorded" | "live" | "hybrid";

export type Course = {
  id: string;
  categoryId: string | null;
  slug: string;
  title: string;
  summary: string | null;
  description: string | null;
  format: CourseFormat;
  durationText: string | null;
  priceCents: number | null;
  currency: string;
  status: CourseStatus;
  liveSchedule: string | null;
  liveJoinUrl: string | null;
  publishedAt: string | null;
  archivedAt: string | null;
  createdAt: string;
  updatedAt: string;
};

export type CourseListItem = Course & { lessonCount: number; activeEnrollmentCount: number };

export type CourseCategory = {
  id: string;
  slug: string;
  name: string;
  position: number;
  isPublished: boolean;
};

export type CourseModule = {
  id: string;
  courseId: string;
  title: string;
  description: string | null;
  position: number;
  isPublished: boolean;
};

export type VideoStatus = "none" | "uploading" | "processing" | "ready" | "failed";

export type Lesson = {
  id: string;
  courseId: string;
  moduleId: string | null;
  title: string;
  description: string | null;
  lessonType: "video" | "text";
  position: number;
  body: string | null;
  videoProviderId: string | null;
  videoStatus: VideoStatus;
  durationSeconds: number | null;
  isPublished: boolean;
};

export type UserStatus = "pending" | "active" | "suspended" | "deleted";

export type AdminUser = {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
  phoneE164: string | null;
  role: "student" | "admin" | "super_admin";
  status: UserStatus;
  emailVerifiedAt: string | null;
  lastLoginAt: string | null;
  createdAt: string;
  enrollmentCount: number;
};

export type Enrollment = {
  id: string;
  userId: string;
  courseId: string;
  source: "purchase" | "manual";
  status: "active" | "revoked";
  enrolledAt: string;
  completedAt: string | null;
  revokedAt: string | null;
  revokeReason: string | null;
  grantNote: string | null;
  studentName: string | null;
  studentEmail: string | null;
  courseTitle: string | null;
};

export type PaymentStatus =
  | "pending"
  | "paid"
  | "failed"
  | "expired"
  | "partially_refunded"
  | "refunded";

export type Payment = {
  id: string;
  userId: string;
  courseId: string;
  status: PaymentStatus;
  amountCents: number;
  currency: string;
  courseTitle: string;
  amountRefundedCents: number;
  stripePaymentIntentId: string | null;
  disputeStatus: string | null;
  needsReview: boolean;
  reviewReason: string | null;
  paidAt: string | null;
  refundedAt: string | null;
  createdAt: string;
  studentName: string | null;
  studentEmail: string | null;
};

export type InquiryStatus = "new" | "in_progress" | "closed" | "spam";
export type InquirySource = "main" | "solutions" | "institute";

export type Inquiry = {
  id: string;
  fullName: string;
  email: string;
  phone: string | null;
  company: string | null;
  source: InquirySource;
  message: string;
  status: InquiryStatus;
  staffNotes: string | null;
  closedAt: string | null;
  createdAt: string;
};
