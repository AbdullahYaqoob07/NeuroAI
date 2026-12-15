import { BookOpenIcon } from "lucide-react";
import type { Metadata } from "next";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/common/empty-state";
import { FilterTabs } from "@/components/admin/common/filter-tabs";
import { PageHeader } from "@/components/admin/common/page-header";
import { Pagination } from "@/components/admin/common/pagination";
import { SearchBox } from "@/components/admin/common/search-box";
import { one, pageOf, type Params } from "@/components/admin/common/url";
import { CourseCard } from "@/components/admin/courses/course-card";
import { NewCourseButton } from "@/components/admin/courses/course-dialogs";
import { listCategories, listCourses } from "@/lib/admin/queries";

export const metadata: Metadata = { title: "Courses" };

const BASE = "/admin/courses";
const STATUSES = [
  { value: "", label: "All" },
  { value: "published", label: "Published" },
  { value: "draft", label: "Drafts" },
  { value: "archived", label: "Archived" },
];

export default function CoursesPage({ searchParams }: PageProps<"/admin/courses">) {
  return (
    <>
      <PageHeader
        title="Courses"
        actions={
          <Suspense>
            <NewCourse />
          </Suspense>
        }
      />
      <Suspense fallback={<CardsSkeleton />}>
        <CourseGrid searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function NewCourse() {
  return <NewCourseButton categories={await listCategories()} />;
}

async function CourseGrid({ searchParams }: Pick<PageProps<"/admin/courses">, "searchParams">) {
  const sp = await searchParams;
  const params: Params = { status: one(sp.status), q: one(sp.q), page: one(sp.page) };
  const page = pageOf(sp.page);
  const [courses, categories] = await Promise.all([
    listCourses({ status: params.status, q: params.q, page }),
    listCategories(),
  ]);
  const categoryName = new Map(categories.map((c) => [c.id, c.name]));

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <FilterTabs base={BASE} params={params} name="status" options={STATUSES} />
        <SearchBox params={params} placeholder="Search courses" />
      </div>
      {courses.items.length === 0 ? (
        <EmptyState icon={BookOpenIcon} title="No courses match." />
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
          {courses.items.map((course, index) => (
            <CourseCard
              key={course.id}
              course={course}
              index={index}
              category={course.categoryId ? categoryName.get(course.categoryId) : undefined}
            />
          ))}
        </div>
      )}
      <Pagination base={BASE} params={params} {...courses.pagination} />
    </div>
  );
}

function CardsSkeleton() {
  return (
    <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
      {Array.from({ length: 6 }, (_, i) => (
        <div key={i} className="h-64 animate-pulse rounded-2xl bg-white shadow-sm ring-1 ring-border/60" />
      ))}
    </div>
  );
}
