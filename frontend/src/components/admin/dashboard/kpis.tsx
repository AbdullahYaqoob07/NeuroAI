import {
  BadgeDollarSignIcon,
  BookOpenIcon,
  CircleAlertIcon,
  GraduationCapIcon,
  MessageSquareTextIcon,
  TrophyIcon,
  UsersIcon,
  type LucideIcon,
} from "lucide-react";

import { KpiCard } from "@/components/admin/common/kpi-card";
import { money } from "@/lib/admin/format";
import { getAnalytics, getSummary } from "@/lib/admin/queries";

function trend(current: number, previous: number): string {
  if (!previous) return current ? "New this month" : "No change this month";
  const change = Math.round(((current - previous) / previous) * 100);
  return `${change >= 0 ? "+" : ""}${change}% vs last month`;
}

export async function DashboardKpis() {
  const [summary, analytics] = await Promise.all([getSummary(), getAnalytics(6)]);
  const [prev, curr] = analytics.months.slice(-2);

  const cards: {
    label: string;
    value: string;
    hint: string;
    icon: LucideIcon;
    tone: "blue" | "navy" | "amber" | "green" | "red";
    href?: string;
  }[] = [
    {
      label: "Net revenue",
      value: money(summary.paidRevenueCents),
      hint: trend(curr.revenueCents, prev.revenueCents),
      icon: BadgeDollarSignIcon,
      tone: "green",
      href: "/admin/payments",
    },
    {
      label: "Students",
      value: String(summary.totalStudents),
      hint: `${summary.activeStudents} active · ${trend(curr.signups, prev.signups)}`,
      icon: UsersIcon,
      tone: "blue",
      href: "/admin/students",
    },
    {
      label: "Active enrollments",
      value: String(summary.activeEnrollments),
      hint: trend(curr.enrollments, prev.enrollments),
      icon: GraduationCapIcon,
      tone: "navy",
      href: "/admin/enrollments",
    },
    {
      label: "Completion rate",
      value: `${analytics.completionRatePercent}%`,
      hint: "Of active enrollments",
      icon: TrophyIcon,
      tone: "green",
      href: "/admin/enrollments",
    },
    {
      label: "Published courses",
      value: String(summary.publishedCourses),
      hint: `${summary.draftCourses} in draft`,
      icon: BookOpenIcon,
      tone: "navy",
      href: "/admin/courses",
    },
    {
      label: "Open inquiries",
      value: String(summary.openInquiries),
      hint: "New or in progress",
      icon: MessageSquareTextIcon,
      tone: "amber",
      href: "/admin/inquiries?status=new",
    },
    {
      label: "Payments to review",
      value: String(summary.paymentsNeedingReview),
      hint: "Disputes and partial refunds",
      icon: CircleAlertIcon,
      tone: summary.paymentsNeedingReview ? "red" : "green",
      href: "/admin/payments?review=1",
    },
    {
      label: "Staff",
      value: String(summary.totalStaff),
      hint: "Admins and super admins",
      icon: UsersIcon,
      tone: "blue",
    },
  ];

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {cards.map((card, index) => (
        <KpiCard key={card.label} index={index} {...card} />
      ))}
    </div>
  );
}
