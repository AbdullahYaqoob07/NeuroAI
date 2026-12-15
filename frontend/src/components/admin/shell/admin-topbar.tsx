"use client";

import { usePathname } from "next/navigation";
import { Suspense } from "react";

import { Separator } from "@/components/ui/separator";
import { SidebarTrigger } from "@/components/ui/sidebar";

import { ADMIN_NAV, isActivePath } from "./nav";

export function AdminTopbar() {
  return (
    <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b border-border/70 bg-background/80 px-4 backdrop-blur-md md:px-6">
      <SidebarTrigger className="-ml-1 size-9 rounded-lg text-navy transition-colors hover:bg-white hover:shadow-sm" />
      <Separator orientation="vertical" className="h-5" />
      <Suspense>
        <SectionTitle />
      </Suspense>
    </header>
  );
}

function SectionTitle() {
  const pathname = usePathname();
  const current = ADMIN_NAV.flatMap((g) => g.items)
    .filter((item) => isActivePath(pathname, item.href))
    .at(-1);
  return (
    <span
      key={current?.href}
      className="font-heading text-sm font-semibold tracking-wide text-muted-foreground uppercase animate-in fade-in-0 slide-in-from-left-2 duration-300"
    >
      {current?.label ?? "Admin"}
    </span>
  );
}
