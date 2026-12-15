import type { Metadata } from "next";
import { Suspense } from "react";

import { DashboardActivity } from "@/components/admin/dashboard/activity";
import { DashboardCharts } from "@/components/admin/dashboard/charts";
import { DashboardKpis } from "@/components/admin/dashboard/kpis";
import { ActivitySkeleton, ChartsSkeleton, KpiSkeleton } from "@/components/admin/dashboard/skeletons";
import { Greeting } from "@/components/admin/dashboard/greeting";
import { PageHeader } from "@/components/admin/common/page-header";

export const metadata: Metadata = { title: "Admin dashboard" };

export default function AdminDashboardPage() {
  return (
    <>
      <PageHeader
        title="Dashboard"
        actions={
          <Suspense>
            <Greeting />
          </Suspense>
        }
      />
      <Suspense fallback={<KpiSkeleton />}>
        <DashboardKpis />
      </Suspense>
      <Suspense fallback={<ChartsSkeleton />}>
        <DashboardCharts />
      </Suspense>
      <Suspense fallback={<ActivitySkeleton />}>
        <DashboardActivity />
      </Suspense>
    </>
  );
}
