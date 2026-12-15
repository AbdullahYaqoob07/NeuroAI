import {
  ArrowLeftIcon,
  BadgeDollarSignIcon,
  CalendarIcon,
  PlayCircleIcon,
  UsersIcon,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { Suspense } from "react";

import { KpiCard } from "@/components/admin/common/kpi-card";
import { StatusBadge } from "@/components/admin/common/status-badge";
import { EditCourseButton } from "@/components/admin/courses/course-dialogs";
import { CourseStatusActions } from "@/components/admin/courses/course-status-actions";
import { Curriculum } from "@/components/admin/courses/curriculum";
import { TableSkeleton } from "@/components/admin/dashboard/skeletons";
import { date, humanize, money, plainText } from "@/lib/admin/format";
import {
  getCourse,
  listCategories,
  listEnrollments,
  listLessons,
  listModules,
} from "@/lib/admin/queries";
import { uuidSchema } from "@/lib/validations/admin";

export const metadata: Metadata = { title: "Course" };

export default function CourseDetailPage({ params }: PageProps<"/admin/courses/[courseId]">) {
  return (
    <>
      <Link
        href="/admin/courses"
        className="group -mb-4 flex w-fit items-center gap-1.5 text-sm font-medium text-muted-foreground transition-colors hover:text-brand-blue"
      >
        <ArrowLeftIcon className="size-4 transition-transform duration-300 group-hover:-translate-x-1" />
        All courses
      </Link>
      <Suspense fallback={<TableSkeleton rows={10} />}>
        <CourseDetail params={params} />
      </Suspense>
    </>
  );
}

async function CourseDetail({ params }: Pick<PageProps<"/admin/courses/[courseId]">, "params">) {
  const { courseId } = await params;
  if (!uuidSchema.safeParse(courseId).success) notFound();

  const course = await getCourse(courseId).catch(() => null);
  if (!course) notFound();

  const [modules, lessons, categories, enrollments] = await Promise.all([
    listModules(courseId),
    listLessons(courseId),
    listCategories(),
    listEnrollments({ courseId, status: "active", pageSize: 1 }),
  ]);
  const category = categories.find((c) => c.id === course.categoryId)?.name;
  const publishedLessons = lessons.filter((l) => l.isPublished).length;

  return (
    <div className="flex flex-col gap-8">
      <div className="surface rise-in relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-navy via-navy to-brand-blue" />
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_1px_1px,rgb(255_255_255/0.15)_1px,transparent_0)] bg-[size:16px_16px]" />
        <div className="absolute -top-16 -right-10 size-64 rounded-full bg-brand-blue/50 blur-3xl animate-pulse" />
        <div className="relative flex flex-col gap-5 p-6 text-white md:flex-row md:items-end md:justify-between md:p-8">
          <div className="max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={course.status} className="bg-white/95" />
              <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-xs font-medium backdrop-blur-sm">
                {humanize(course.format)}
              </span>
              {category ? (
                <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-xs font-medium backdrop-blur-sm">
                  {category}
                </span>
              ) : null}
            </div>
            <h1 className="mt-3 font-heading text-2xl font-bold tracking-tight uppercase md:text-3xl">
              {course.title}
            </h1>
            {course.summary || course.description ? (
              <p className="mt-2 line-clamp-2 text-white/75">
                {course.summary ?? plainText(course.description)}
              </p>
            ) : null}
            {course.format !== "recorded" && course.liveSchedule ? (
              <p className="mt-2 flex items-center gap-1.5 text-sm text-white/70">
                <CalendarIcon className="size-4" />
                {course.liveSchedule}
              </p>
            ) : null}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <EditCourseButton course={course} categories={categories} />
            <CourseStatusActions course={course} />
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard index={0} label="Price" value={money(course.priceCents)} hint={course.durationText ?? undefined} icon={BadgeDollarSignIcon} tone="green" />
        <KpiCard
          index={1}
          label="Lessons"
          value={String(lessons.length)}
          hint={`${publishedLessons} published · ${modules.length} modules`}
          icon={PlayCircleIcon}
          tone="blue"
        />
        <KpiCard
          index={2}
          label="Active enrollments"
          value={String(enrollments.pagination.totalItems)}
          hint="View enrolled students"
          icon={UsersIcon}
          tone="navy"
          href={`/admin/enrollments?courseId=${course.id}`}
        />
        <KpiCard
          index={3}
          label="Published"
          value={date(course.publishedAt)}
          hint={course.archivedAt ? `Archived ${date(course.archivedAt)}` : `Created ${date(course.createdAt)}`}
          icon={CalendarIcon}
          tone="amber"
        />
      </div>

      <Curriculum courseId={course.id} modules={modules} lessons={lessons} />
    </div>
  );
}
