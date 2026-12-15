import { MessageSquareTextIcon } from "lucide-react";
import type { Metadata } from "next";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/common/empty-state";
import { FilterTabs } from "@/components/admin/common/filter-tabs";
import { PageHeader } from "@/components/admin/common/page-header";
import { Pagination } from "@/components/admin/common/pagination";
import { one, pageOf, type Params } from "@/components/admin/common/url";
import { TableSkeleton } from "@/components/admin/dashboard/skeletons";
import { InquiryBoard } from "@/components/admin/inquiries/inquiry-board";
import { getAnalytics, listInquiries } from "@/lib/admin/queries";

export const metadata: Metadata = { title: "Inquiries" };

const BASE = "/admin/inquiries";
const SOURCES = [
  { value: "", label: "All sources" },
  { value: "main", label: "Main site" },
  { value: "solutions", label: "Solutions" },
  { value: "institute", label: "Institute" },
];

export default function InquiriesPage({ searchParams }: PageProps<"/admin/inquiries">) {
  return (
    <>
      <PageHeader title="Inquiries" />
      <Suspense fallback={<TableSkeleton />}>
        <Inquiries searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function Inquiries({ searchParams }: Pick<PageProps<"/admin/inquiries">, "searchParams">) {
  const sp = await searchParams;
  const params: Params = { status: one(sp.status), source: one(sp.source), page: one(sp.page) };
  const [inquiries, analytics] = await Promise.all([
    listInquiries({ status: params.status, source: params.source, page: pageOf(sp.page) }),
    getAnalytics(1),
  ]);
  const count = new Map(analytics.inquiryStatus.map((row) => [row.key, row.count]));
  const total = analytics.inquiryStatus.reduce((sum, row) => sum + row.count, 0);
  const statuses = [
    { value: "", label: "All", count: total },
    ...["new", "in_progress", "closed", "spam"].map((value) => ({
      value,
      label: value === "in_progress" ? "In progress" : value.charAt(0).toUpperCase() + value.slice(1),
      count: count.get(value) ?? 0,
    })),
  ];

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <FilterTabs base={BASE} params={params} name="status" options={statuses} />
        <FilterTabs base={BASE} params={params} name="source" options={SOURCES} />
      </div>
      {inquiries.items.length === 0 ? (
        <EmptyState icon={MessageSquareTextIcon} title="No inquiries match." />
      ) : (
        <InquiryBoard inquiries={inquiries.items} />
      )}
      <Pagination base={BASE} params={params} {...inquiries.pagination} />
    </div>
  );
}
