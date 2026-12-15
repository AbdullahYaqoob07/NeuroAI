import { cn } from "cn";

import { humanize } from "@/lib/admin/format";

const TONE: Record<string, string> = {
  published: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  active: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  paid: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  ready: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  closed: "bg-slate-100 text-slate-600 ring-slate-500/20",
  draft: "bg-amber-50 text-amber-700 ring-amber-600/20",
  pending: "bg-amber-50 text-amber-700 ring-amber-600/20",
  processing: "bg-amber-50 text-amber-700 ring-amber-600/20",
  uploading: "bg-amber-50 text-amber-700 ring-amber-600/20",
  new: "bg-blue-50 text-brand-blue ring-brand-blue/25",
  in_progress: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  manual: "bg-indigo-50 text-indigo-700 ring-indigo-600/20",
  purchase: "bg-blue-50 text-brand-blue ring-brand-blue/25",
  archived: "bg-slate-100 text-slate-600 ring-slate-500/20",
  expired: "bg-slate-100 text-slate-600 ring-slate-500/20",
  none: "bg-slate-100 text-slate-600 ring-slate-500/20",
  partially_refunded: "bg-orange-50 text-orange-700 ring-orange-600/20",
  refunded: "bg-red-50 text-red-700 ring-red-600/20",
  revoked: "bg-red-50 text-red-700 ring-red-600/20",
  failed: "bg-red-50 text-red-700 ring-red-600/20",
  suspended: "bg-red-50 text-red-700 ring-red-600/20",
  spam: "bg-red-50 text-red-700 ring-red-600/20",
};

export function StatusBadge({ status, className }: { status: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold whitespace-nowrap ring-1 ring-inset",
        TONE[status] ?? "bg-slate-100 text-slate-600 ring-slate-500/20",
        className,
      )}
    >
      <span className="size-1.5 rounded-full bg-current opacity-70" />
      {humanize(status)}
    </span>
  );
}
