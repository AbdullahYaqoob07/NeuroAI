import { DonutChart } from "@/components/admin/charts/donut-chart";
import { GrowthChart } from "@/components/admin/charts/growth-chart";
import { RevenueChart } from "@/components/admin/charts/revenue-chart";
import { TopCourses } from "@/components/admin/charts/top-courses";
import { SectionCard } from "@/components/admin/common/section-card";
import { getAnalytics } from "@/lib/admin/queries";

const PAYMENT_COLORS: Record<string, string> = {
  paid: "var(--chart-5)",
  pending: "var(--chart-4)",
  partially_refunded: "#f97316",
  refunded: "#d43a3a",
  failed: "#94a3b8",
  expired: "#cbd5e1",
};

const INQUIRY_COLORS: Record<string, string> = {
  new: "var(--chart-1)",
  in_progress: "var(--chart-3)",
  closed: "var(--chart-5)",
  spam: "#d43a3a",
};

export async function DashboardCharts() {
  const analytics = await getAnalytics(6);
  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <SectionCard title="Revenue · last 6 months" className="lg:col-span-2" index={0}>
        <RevenueChart months={analytics.months} />
      </SectionCard>
      <SectionCard title="Payments by status" index={1}>
        <DonutChart data={analytics.paymentStatus} centerLabel="payments" colors={PAYMENT_COLORS} />
      </SectionCard>
      <SectionCard title="Students & enrollments" className="lg:col-span-2" index={2}>
        <GrowthChart months={analytics.months} />
      </SectionCard>
      <SectionCard title="Inquiries" index={3}>
        <DonutChart data={analytics.inquiryStatus} centerLabel="inquiries" colors={INQUIRY_COLORS} />
      </SectionCard>
      <SectionCard title="Top courses" className="lg:col-span-2" index={4}>
        <TopCourses courses={analytics.topCourses} />
      </SectionCard>
      <SectionCard title="Enrollment source" index={5}>
        <DonutChart
          data={analytics.enrollmentSource}
          centerLabel="active"
          colors={{ purchase: "var(--chart-1)", manual: "var(--chart-4)" }}
        />
      </SectionCard>
    </div>
  );
}
