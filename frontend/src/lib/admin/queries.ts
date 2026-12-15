import "server-only";

import { adminGet } from "./client";
import type {
  AdminUser,
  Course,
  CourseCategory,
  CourseListItem,
  CourseModule,
  DashboardAnalytics,
  DashboardSummary,
  Enrollment,
  Inquiry,
  Lesson,
  Paginated,
  Payment,
} from "./types";

export const PAGE_SIZE = 12;

type ListParams = { page?: number; q?: string };

export const getSummary = () => adminGet<DashboardSummary>("/dashboard");

export const getAnalytics = (months = 6) =>
  adminGet<DashboardAnalytics>("/dashboard/analytics", { months });

export const listCourses = (params: ListParams & { status?: string } = {}) =>
  adminGet<Paginated<CourseListItem>>("/courses", { pageSize: PAGE_SIZE, ...params });

export const listAllCourses = () =>
  adminGet<Paginated<CourseListItem>>("/courses", { pageSize: 100 }).then((r) => r.items);

export const getCourse = (courseId: string) => adminGet<Course>(`/courses/${courseId}`);

export const listModules = (courseId: string) =>
  adminGet<CourseModule[]>(`/courses/${courseId}/modules`);

export const listLessons = (courseId: string) =>
  adminGet<Lesson[]>(`/courses/${courseId}/lessons`);

export const listCategories = () =>
  adminGet<Paginated<CourseCategory>>("/course-categories", { pageSize: 100 }).then(
    (r) => r.items,
  );

export const listStudents = (params: ListParams & { status?: string } = {}) =>
  adminGet<Paginated<AdminUser>>("/users", { role: "student", pageSize: PAGE_SIZE, ...params });

export const listEnrollments = (
  params: { page?: number; pageSize?: number; status?: string; courseId?: string; userId?: string } = {},
) => adminGet<Paginated<Enrollment>>("/enrollments", { pageSize: PAGE_SIZE, ...params });

export const listPayments = (
  params: ListParams & { status?: string; needsReview?: boolean; pageSize?: number } = {},
) => adminGet<Paginated<Payment>>("/payments", { pageSize: PAGE_SIZE, ...params });

export const listInquiries = (
  params: { page?: number; status?: string; source?: string; pageSize?: number } = {},
) => adminGet<Paginated<Inquiry>>("/inquiries", { pageSize: PAGE_SIZE, ...params });
