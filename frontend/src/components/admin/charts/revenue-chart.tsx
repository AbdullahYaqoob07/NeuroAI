"use client";

import { Area, AreaChart, CartesianGrid, XAxis, YAxis } from "recharts";

import {
  type ChartConfig,
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import { money, moneyCompact, monthLabel } from "@/lib/admin/format";
import type { DashboardAnalytics } from "@/lib/admin/types";

const config = {
  revenueCents: { label: "Net revenue", color: "var(--chart-1)" },
} satisfies ChartConfig;

export function RevenueChart({ months }: { months: DashboardAnalytics["months"] }) {
  return (
    <ChartContainer config={config} className="aspect-auto h-64 w-full">
      <AreaChart data={months} margin={{ left: 4, right: 12, top: 8 }}>
        <defs>
          <linearGradient id="revenueFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--color-revenueCents)" stopOpacity={0.35} />
            <stop offset="100%" stopColor="var(--color-revenueCents)" stopOpacity={0.02} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} strokeDasharray="4 4" />
        <XAxis dataKey="month" tickLine={false} axisLine={false} tickMargin={10} tickFormatter={monthLabel} />
        <YAxis
          tickLine={false}
          axisLine={false}
          width={56}
          tickFormatter={(value: number) => moneyCompact(value)}
        />
        <ChartTooltip
          cursor={{ stroke: "var(--color-revenueCents)", strokeDasharray: "4 4" }}
          content={
            <ChartTooltipContent
              labelFormatter={(label) => monthLabel(String(label))}
              formatter={(value) => (
                <span className="font-semibold text-navy tabular-nums">{money(Number(value))}</span>
              )}
            />
          }
        />
        <Area
          dataKey="revenueCents"
          type="monotone"
          stroke="var(--color-revenueCents)"
          strokeWidth={2.5}
          fill="url(#revenueFill)"
          animationDuration={1200}
          activeDot={{ r: 5, strokeWidth: 2, stroke: "white" }}
        />
      </AreaChart>
    </ChartContainer>
  );
}
