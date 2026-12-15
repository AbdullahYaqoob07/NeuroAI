import { ChevronLeftIcon, ChevronRightIcon } from "lucide-react";
import Link from "next/link";

import { cn } from "cn";

import { hrefWith, type Params } from "./url";

export function Pagination({
  base,
  params,
  page,
  totalPages,
  totalItems,
}: {
  base: string;
  params: Params;
  page: number;
  totalPages: number;
  totalItems: number;
}) {
  if (totalPages <= 1) return null;
  const link = (target: number, disabled: boolean, children: React.ReactNode, label: string) => (
    <Link
      href={hrefWith(base, params, { page: target > 1 ? String(target) : undefined })}
      aria-label={label}
      aria-disabled={disabled}
      scroll={false}
      className={cn(
        "grid size-9 place-items-center rounded-lg border border-border bg-white transition-all duration-300 hover:-translate-y-0.5 hover:border-brand-blue hover:text-brand-blue hover:shadow-md",
        disabled && "pointer-events-none opacity-40",
      )}
    >
      {children}
    </Link>
  );
  return (
    <div className="flex items-center justify-between gap-3 pt-2 text-sm text-muted-foreground">
      <span>
        Page <span className="font-semibold text-navy">{page}</span> of {totalPages} ·{" "}
        {totalItems} total
      </span>
      <div className="flex gap-2">
        {link(page - 1, page <= 1, <ChevronLeftIcon className="size-4" />, "Previous page")}
        {link(page + 1, page >= totalPages, <ChevronRightIcon className="size-4" />, "Next page")}
      </div>
    </div>
  );
}
