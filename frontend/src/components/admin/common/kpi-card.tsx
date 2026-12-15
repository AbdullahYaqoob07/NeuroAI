import type { LucideIcon } from "lucide-react";
import Link from "next/link";

import { cn } from "cn";

type Tone = "blue" | "navy" | "amber" | "green" | "red";

const TONES: Record<Tone, string> = {
  blue: "bg-brand-blue/10 text-brand-blue group-hover:bg-brand-blue group-hover:text-white",
  navy: "bg-navy/10 text-navy group-hover:bg-navy group-hover:text-white",
  amber: "bg-amber-500/12 text-amber-600 group-hover:bg-amber-500 group-hover:text-white",
  green: "bg-emerald-500/12 text-emerald-600 group-hover:bg-emerald-500 group-hover:text-white",
  red: "bg-red-500/10 text-red-600 group-hover:bg-red-500 group-hover:text-white",
};

export function KpiCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "blue",
  href,
  index = 0,
}: {
  label: string;
  value: string;
  hint?: string;
  icon: LucideIcon;
  tone?: Tone;
  href?: string;
  index?: number;
}) {
  const body = (
    <>
      <div className="flex items-start justify-between gap-3">
        <p className="text-sm font-medium text-muted-foreground">{label}</p>
        <span
          className={cn(
            "grid size-10 shrink-0 place-items-center rounded-xl transition-all duration-500 group-hover:scale-110 group-hover:-rotate-6",
            TONES[tone],
          )}
        >
          <Icon className="size-5" />
        </span>
      </div>
      <p className="mt-3 font-heading text-3xl font-bold tracking-tight text-navy tabular-nums">
        {value}
      </p>
      {hint ? <p className="mt-1 text-xs text-muted-foreground">{hint}</p> : null}
    </>
  );

  const className = "group surface surface-hover rise-in block p-5";
  const style = { "--stagger": index } as React.CSSProperties;

  return href ? (
    <Link href={href} className={className} style={style}>
      {body}
    </Link>
  ) : (
    <div className={className} style={style}>
      {body}
    </div>
  );
}
