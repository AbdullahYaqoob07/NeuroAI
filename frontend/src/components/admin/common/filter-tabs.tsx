import Link from "next/link";

import { cn } from "cn";

import { hrefWith, type Params } from "./url";

/** Pill tabs that set one search param; links keep the other filters and reset paging. */
export function FilterTabs({
  base,
  params,
  name,
  options,
}: {
  base: string;
  params: Params;
  name: string;
  options: { value: string; label: string; count?: number }[];
}) {
  const current = params[name] ?? "";
  return (
    <nav className="flex flex-wrap gap-1 rounded-xl bg-white p-1 shadow-sm ring-1 ring-border/70">
      {options.map((option) => {
        const active = option.value === current;
        return (
          <Link
            key={option.value || "all"}
            href={hrefWith(base, params, { [name]: option.value, page: undefined })}
            scroll={false}
            className={cn(
              "relative rounded-lg px-3.5 py-1.5 text-sm font-medium transition-all duration-300",
              active
                ? "bg-navy text-white shadow-md shadow-navy/25"
                : "text-muted-foreground hover:bg-secondary hover:text-navy",
            )}
          >
            {option.label}
            {option.count !== undefined ? (
              <span
                className={cn(
                  "ml-1.5 rounded-full px-1.5 text-xs tabular-nums",
                  active ? "bg-white/20" : "bg-secondary",
                )}
              >
                {option.count}
              </span>
            ) : null}
          </Link>
        );
      })}
    </nav>
  );
}
