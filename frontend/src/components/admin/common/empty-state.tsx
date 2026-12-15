import type { LucideIcon } from "lucide-react";

export function EmptyState({ icon: Icon, title }: { icon: LucideIcon; title: string }) {
  return (
    <div className="surface grid place-items-center gap-3 px-6 py-16 text-center rise-in">
      <span className="grid size-14 place-items-center rounded-2xl bg-secondary text-brand-blue">
        <Icon className="size-7" />
      </span>
      <p className="font-medium text-navy">{title}</p>
    </div>
  );
}
