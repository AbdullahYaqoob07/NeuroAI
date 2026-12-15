"use client";

import { Cell, Label, Pie, PieChart } from "recharts";

import {
  type ChartConfig,
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
} from "@/components/ui/chart";
import { humanize } from "@/lib/admin/format";
import type { KeyCount } from "@/lib/admin/types";

const PALETTE = [
  "var(--chart-1)",
  "var(--chart-2)",
  "var(--chart-3)",
  "var(--chart-4)",
  "var(--chart-5)",
  "#d43a3a",
];

/** Donut with the total in the middle and a legend listing each slice's share. */
export function DonutChart({
  data,
  centerLabel,
  colors = {},
}: {
  data: KeyCount[];
  centerLabel: string;
  colors?: Record<string, string>;
}) {
  const total = data.reduce((sum, row) => sum + row.count, 0);
  const slices = data.map((row, index) => ({
    ...row,
    label: humanize(row.key),
    fill: colors[row.key] ?? PALETTE[index % PALETTE.length],
  }));
  const config = Object.fromEntries(
    slices.map((s) => [s.key, { label: s.label, color: s.fill }]),
  ) satisfies ChartConfig;

  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row lg:flex-col">
      <ChartContainer config={config} className="aspect-square h-44 shrink-0">
        <PieChart>
          <ChartTooltip content={<ChartTooltipContent nameKey="key" hideLabel />} />
          <Pie
            data={slices}
            dataKey="count"
            nameKey="key"
            innerRadius={52}
            outerRadius={78}
            paddingAngle={3}
            cornerRadius={6}
            strokeWidth={0}
            animationDuration={1000}
          >
            {slices.map((s) => (
              <Cell key={s.key} fill={s.fill} className="outline-none transition-opacity hover:opacity-80" />
            ))}
            <Label
              content={({ viewBox }) =>
                viewBox && "cx" in viewBox ? (
                  <text x={viewBox.cx} y={viewBox.cy} textAnchor="middle" dominantBaseline="middle">
                    <tspan x={viewBox.cx} y={viewBox.cy} className="fill-navy font-heading text-2xl font-bold">
                      {total}
                    </tspan>
                    <tspan x={viewBox.cx} y={(viewBox.cy ?? 0) + 20} className="fill-muted-foreground text-xs">
                      {centerLabel}
                    </tspan>
                  </text>
                ) : null
              }
            />
          </Pie>
        </PieChart>
      </ChartContainer>
      <ul className="grid w-full max-w-xs gap-2 text-sm">
        {slices.map((s) => (
          <li key={s.key} className="flex items-center gap-2">
            <span className="size-2.5 shrink-0 rounded-full" style={{ background: s.fill }} />
            <span className="min-w-0 flex-1 truncate text-muted-foreground">{s.label}</span>
            <span className="font-semibold text-navy tabular-nums">{s.count}</span>
            <span className="w-10 text-right text-xs text-muted-foreground tabular-nums">
              {total ? Math.round((100 * s.count) / total) : 0}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
