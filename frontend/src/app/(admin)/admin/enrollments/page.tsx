import { GraduationCapIcon } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/common/empty-state";
import { FilterTabs } from "@/components/admin/common/filter-tabs";
import { PageHeader } from "@/components/admin/common/page-header";
import { Pagination } from "@/components/admin/common/pagination";
import { hrefWith, one, pageOf, type Params } from "@/components/admin/common/url";
import { TableSkeleton } from "@/components/admin/dashboard/skeletons";
import { EnrollButton } from "@/components/admin/enrollments/enroll-button";
import { EnrollmentsTable } from "@/components/admin/enrollments/enrollments-table";
import { listAllCourses, listEnrollments } from "@/lib/admin/queries";
import { uuidSchema } from "@/lib/validations/admin";

export const metadata: Metadata = { title: "Enrollments" };

const BASE = "/admin/enrollments";
const STATUSES = [
  { value: "", label: "All" },
  { value: "active", label: "Active" },
  { value: "revoked", label: "Revoked" },
];

export default function EnrollmentsPage({ searchParams }: PageProps<"/admin/enrollments">) {
  return (
    <>
      <PageHeader
        title="Enrollments"
        actions={
          <Suspense>
            <EnrollAction />
          </Suspense>
        }
      />
      <Suspense fallback={<TableSkeleton />}>
        <Enrollments searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function EnrollAction() {
  const courses = await listAllCourses();
  return <EnrollButton courses={courses.map(({ id, title, status }) => ({ id, title, status }))} />;
}

async function Enrollments({ searchParams }: Pick<PageProps<"/admin/enrollments">, "searchParams">) {
  const sp = await searchParams;
  const courseId = one(sp.courseId);
  const params: Params = {
    status: one(sp.status),
    courseId: courseId && uuidSchema.safeParse(courseId).success ? courseId : undefined,
    page: one(sp.page),
  };
  const [enrollments, courses] = await Promise.all([
    listEnrollments({ status: params.status, courseId: params.courseId, page: pageOf(sp.page) }),
    listAllCourses(),
  ]);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <FilterTabs base={BASE} params={params} name="status" options={STATUSES} />
        <nav className="flex flex-wrap gap-1.5">
          {[{ id: "", title: "All courses" }, ...courses].map((course) => {
            const active = (params.courseId ?? "") === course.id;
            return (
              <Link
                key={course.id || "all"}
                href={hrefWith(BASE, params, { courseId: course.id, page: undefined })}
                scroll={false}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition-all duration-300 ${
                  active
                    ? "border-brand-blue bg-brand-blue text-white shadow-md shadow-brand-blue/25"
                    : "border-border bg-white text-muted-foreground hover:-translate-y-0.5 hover:border-brand-blue hover:text-brand-blue"
                }`}
              >
                {course.title}
              </Link>
            );
          })}
        </nav>
      </div>
      {enrollments.items.length === 0 ? (
        <EmptyState icon={GraduationCapIcon} title="No enrollments match." />
      ) : (
        <EnrollmentsTable enrollments={enrollments.items} />
      )}
      <Pagination base={BASE} params={params} {...enrollments.pagination} />
    </div>
  );
}
