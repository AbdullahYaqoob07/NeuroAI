import { ArrowRightIcon, GraduationCapIcon, ShieldCheckIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Divider } from "@/components/auth/auth-card";
import { cn } from "@/lib/utils";

export function PortalChooser() {
  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-col items-center gap-3 animate-in fade-in-0 slide-in-from-bottom-2">
        <h1 className="font-heading text-2xl font-bold tracking-tight text-foreground uppercase">
          Sign in
        </h1>
        <Divider />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <PortalCard href="/sign-in/student" label="Student" icon={<GraduationCapIcon />} />
        <PortalCard
          href="/sign-in/admin"
          label="Admin"
          icon={<ShieldCheckIcon />}
          className="[animation-delay:120ms]"
        />
      </div>

      <p className="text-center text-sm text-muted-foreground animate-in fade-in-0 [animation-delay:240ms] [animation-fill-mode:both]">
        New here?{" "}
        <Link
          href="/sign-up"
          className="font-semibold text-brand-blue underline-offset-4 transition-colors hover:text-navy hover:underline"
        >
          Create an account
        </Link>
      </p>
    </div>
  );
}

function PortalCard({
  href,
  label,
  icon,
  className,
}: {
  href: string;
  label: string;
  icon: ReactNode;
  className?: string;
}) {
  return (
    <Link
      href={href}
      className={cn(
        "group relative flex flex-col items-center gap-4 rounded-2xl border border-border/80 bg-card px-4 pt-8 pb-6",
        "shadow-[0_12px_32px_-14px_rgb(17_34_81/0.22)] outline-none",
        "transition-[translate,box-shadow,border-color] duration-300 ease-out",
        "hover:-translate-y-1.5 hover:border-brand-blue/40 hover:shadow-[0_26px_56px_-20px_rgb(17_34_81/0.4)]",
        "focus-visible:border-brand-blue focus-visible:ring-4 focus-visible:ring-brand-blue/15",
        "animate-in fade-in-0 slide-in-from-bottom-4 [animation-fill-mode:both]",
        className,
      )}
    >
      <span
        className={cn(
          "flex size-16 items-center justify-center rounded-2xl bg-navy text-white shadow-lg shadow-navy/25",
          "transition-all duration-300 group-hover:scale-110 group-hover:rotate-[-6deg] group-hover:bg-brand-blue group-hover:shadow-brand-blue/35",
          "[&_svg]:size-7",
        )}
      >
        {icon}
      </span>
      <span className="relative font-heading text-base font-bold tracking-tight text-foreground uppercase">
        {label}
        <ArrowRightIcon className="absolute top-1/2 left-full ml-1.5 size-4 -translate-x-1 -translate-y-1/2 text-brand-blue opacity-0 transition-all duration-300 group-hover:translate-x-0 group-hover:opacity-100" />
      </span>
    </Link>
  );
}
