import { UsersIcon } from "lucide-react";
import type { Metadata } from "next";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/common/empty-state";
import { FilterTabs } from "@/components/admin/common/filter-tabs";
import { PageHeader } from "@/components/admin/common/page-header";
import { Pagination } from "@/components/admin/common/pagination";
import { SearchBox } from "@/components/admin/common/search-box";
import { one, pageOf, type Params } from "@/components/admin/common/url";
import { TableSkeleton } from "@/components/admin/dashboard/skeletons";
import { StudentsTable } from "@/components/admin/students/students-table";
import { listAllCourses, listStudents } from "@/lib/admin/queries";

export const metadata: Metadata = { title: "Students" };

const BASE = "/admin/students";
const STATUSES = [
  { value: "", label: "All" },
  { value: "active", label: "Active" },
  { value: "pending", label: "Pending" },
  { value: "suspended", label: "Suspended" },
];

export default function StudentsPage({ searchParams }: PageProps<"/admin/students">) {
  return (
    <>
      <PageHeader title="Students" />
      <Suspense fallback={<TableSkeleton />}>
        <Students searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function Students({ searchParams }: Pick<PageProps<"/admin/students">, "searchParams">) {
  const sp = await searchParams;
  const params: Params = { status: one(sp.status), q: one(sp.q), page: one(sp.page) };
  const [students, courses] = await Promise.all([
    listStudents({ status: params.status, q: params.q, page: pageOf(sp.page) }),
    listAllCourses(),
  ]);

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <FilterTabs base={BASE} params={params} name="status" options={STATUSES} />
        <SearchBox params={params} placeholder="Search name or email" />
      </div>
      {students.items.length === 0 ? (
        <EmptyState icon={UsersIcon} title="No students match." />
      ) : (
        <StudentsTable
          students={students.items}
          courses={courses.map(({ id, title, status }) => ({ id, title, status }))}
        />
      )}
      <Pagination base={BASE} params={params} {...students.pagination} />
    </div>
  );
}
