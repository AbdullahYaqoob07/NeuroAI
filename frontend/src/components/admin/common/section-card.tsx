import type { ReactNode } from "react";

import { cn } from "cn";

/** White rounded card with a heading row, used for charts and lists. */
export function SectionCard({
  title,
  action,
  children,
  className,
  index = 0,
}: {
  title: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  index?: number;
}) {
  return (
    <section
      className={cn("surface rise-in flex min-w-0 flex-col p-5 transition-shadow duration-300 hover:shadow-[0_22px_44px_-18px_rgb(17_34_81/0.3)]", className)}
      style={{ "--stagger": index } as React.CSSProperties}
    >
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="font-heading text-sm font-bold tracking-wider text-navy uppercase">
          {title}
        </h2>
        {action}
      </div>
      {children}
    </section>
  );
}
