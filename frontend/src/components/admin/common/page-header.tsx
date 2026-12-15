import type { ReactNode } from "react";

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between rise-in">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-navy uppercase md:text-3xl">
          {title}
        </h1>
        {description ? <p className="mt-1.5 text-muted-foreground">{description}</p> : null}
        <div className="mt-3 flex items-center gap-2 text-brand-blue" aria-hidden>
          <span className="h-0.5 w-10 rounded-full bg-brand-blue" />
          <span className="size-1.5 rotate-45 bg-brand-blue" />
        </div>
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </div>
  );
}
