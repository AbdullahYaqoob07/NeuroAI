"use client";

import { Bar, BarChart, CartesianGrid, XAxis, YAxis } from "recharts";

import {
  type ChartConfig,
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import { monthLabel } from "@/lib/admin/format";
import type { DashboardAnalytics } from "@/lib/admin/types";

const config = {
  signups: { label: "New students", color: "var(--chart-3)" },
  enrollments: { label: "Enrollments", color: "var(--chart-2)" },
} satisfies ChartConfig;

export function GrowthChart({ months }: { months: DashboardAnalytics["months"] }) {
  return (
    <ChartContainer config={config} className="aspect-auto h-64 w-full">
      <BarChart data={months} margin={{ left: -12, right: 8, top: 8 }} barGap={4}>
        <CartesianGrid vertical={false} strokeDasharray="4 4" />
        <XAxis dataKey="month" tickLine={false} axisLine={false} tickMargin={10} tickFormatter={monthLabel} />
        <YAxis tickLine={false} axisLine={false} allowDecimals={false} />
        <ChartTooltip
          cursor={{ fill: "var(--secondary)", radius: 8 }}
          content={<ChartTooltipContent labelFormatter={(label) => monthLabel(String(label))} />}
        />
        <ChartLegend content={<ChartLegendContent />} />
        <Bar dataKey="signups" fill="var(--color-signups)" radius={[6, 6, 0, 0]} animationDuration={900} />
        <Bar dataKey="enrollments" fill="var(--color-enrollments)" radius={[6, 6, 0, 0]} animationDuration={1100} />
      </BarChart>
    </ChartContainer>
  );
}
