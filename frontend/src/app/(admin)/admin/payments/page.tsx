import {
  BadgeDollarSignIcon,
  CircleAlertIcon,
  CreditCardIcon,
  ReceiptTextIcon,
  RotateCcwIcon,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { EmptyState } from "@/components/admin/common/empty-state";
import { FilterTabs } from "@/components/admin/common/filter-tabs";
import { KpiCard } from "@/components/admin/common/kpi-card";
import { PageHeader } from "@/components/admin/common/page-header";
import { Pagination } from "@/components/admin/common/pagination";
import { SearchBox } from "@/components/admin/common/search-box";
import { hrefWith, one, pageOf, type Params } from "@/components/admin/common/url";
import { KpiSkeleton, TableSkeleton } from "@/components/admin/dashboard/skeletons";
import { PaymentsTable } from "@/components/admin/payments/payments-table";
import { money } from "@/lib/admin/format";
import { getAnalytics, getSummary, listPayments } from "@/lib/admin/queries";

export const metadata: Metadata = { title: "Payments" };

const BASE = "/admin/payments";
const STATUSES = ["", "paid", "pending", "partially_refunded", "refunded", "failed", "expired"];
const LABELS: Record<string, string> = {
  "": "All",
  paid: "Paid",
  pending: "Pending",
  partially_refunded: "Partial refund",
  refunded: "Refunded",
  failed: "Failed",
  expired: "Expired",
};

export default function PaymentsPage({ searchParams }: PageProps<"/admin/payments">) {
  return (
    <>
      <PageHeader title="Payments" />
      <Suspense fallback={<KpiSkeleton />}>
        <PaymentStats />
      </Suspense>
      <Suspense fallback={<TableSkeleton />}>
        <Payments searchParams={searchParams} />
      </Suspense>
    </>
  );
}

async function PaymentStats() {
  const [summary, analytics] = await Promise.all([getSummary(), getAnalytics(6)]);
  const by = new Map(analytics.paymentStatus.map((row) => [row.key, row]));
  const total = analytics.paymentStatus.reduce((sum, row) => sum + row.count, 0);
  const paidCount = (by.get("paid")?.count ?? 0) + (by.get("partially_refunded")?.count ?? 0);
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      <KpiCard index={0} label="Net revenue" value={money(summary.paidRevenueCents)} hint="After refunds" icon={BadgeDollarSignIcon} tone="green" />
      <KpiCard index={1} label="Successful payments" value={String(paidCount)} hint={`${total ? Math.round((100 * paidCount) / total) : 0}% of ${total} checkouts`} icon={ReceiptTextIcon} tone="blue" />
      <KpiCard index={2} label="Refunds" value={String((by.get("refunded")?.count ?? 0) + (by.get("partially_refunded")?.count ?? 0))} hint={`${money(analytics.refundedCents)} returned`} icon={RotateCcwIcon} tone="amber" href={hrefWith(BASE, {}, { status: "refunded" })} />
      <KpiCard index={3} label="Needs review" value={String(summary.paymentsNeedingReview)} hint="Disputes and partial refunds" icon={CircleAlertIcon} tone={summary.paymentsNeedingReview ? "red" : "green"} href={hrefWith(BASE, {}, { review: "1" })} />
    </div>
  );
}

async function Payments({ searchParams }: Pick<PageProps<"/admin/payments">, "searchParams">) {
  const sp = await searchParams;
  const params: Params = {
    status: one(sp.status),
    review: one(sp.review) === "1" ? "1" : undefined,
    q: one(sp.q),
    page: one(sp.page),
  };
  const payments = await listPayments({
    status: params.status,
    needsReview: params.review ? true : undefined,
    q: params.q,
    page: pageOf(sp.page),
  });

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <FilterTabs
            base={BASE}
            params={params}
            name="status"
            options={STATUSES.map((value) => ({ value, label: LABELS[value] }))}
          />
          <Link
            href={hrefWith(BASE, params, { review: params.review ? undefined : "1", page: undefined })}
            scroll={false}
            className={`flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-sm font-medium ring-1 transition-all duration-300 ${
              params.review
                ? "bg-red-500 text-white shadow-md shadow-red-500/30 ring-red-500"
                : "bg-white text-red-600 ring-red-200 hover:bg-red-50"
            }`}
          >
            <CircleAlertIcon className="size-4" />
            Needs review
          </Link>
        </div>
        <SearchBox params={params} placeholder="Search student or course" />
      </div>
      {payments.items.length === 0 ? (
        <EmptyState icon={CreditCardIcon} title="No payments match." />
      ) : (
        <PaymentsTable payments={payments.items} />
      )}
      <Pagination base={BASE} params={params} {...payments.pagination} />
    </div>
  );
}
