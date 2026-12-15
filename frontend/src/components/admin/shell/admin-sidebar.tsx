"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, Suspense } from "react";

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarRail,
  useSidebar,
} from "@/components/ui/sidebar";

import { ADMIN_NAV, isActivePath } from "./nav";

export function AdminSidebar({ footer }: { footer: ReactNode }) {
  return (
    <Sidebar collapsible="icon" className="border-none">
      <SidebarHeader className="px-3 pt-5 pb-4">
        <Link
          href="/admin"
          className="group/brand flex items-center gap-2.5 overflow-hidden rounded-lg px-1"
        >
          <Image
            src="/brand/neuro-ai-brain.png"
            alt=""
            width={36}
            height={36}
            priority
            className="size-9 shrink-0 transition-transform duration-500 group-hover/brand:rotate-12 group-hover/brand:scale-110"
          />
          <span className="font-heading text-lg font-bold tracking-wide whitespace-nowrap text-white group-data-[collapsible=icon]:hidden">
            Neuro AI
            <span className="ml-1.5 align-middle text-[0.65rem] font-semibold tracking-[0.2em] text-white/50 uppercase">
              Admin
            </span>
          </span>
        </Link>
      </SidebarHeader>

      <SidebarContent className="px-1">
        <Suspense fallback={<NavGroups pathname="" />}>
          <ActiveNavGroups />
        </Suspense>
      </SidebarContent>

      <SidebarFooter className="p-3">{footer}</SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

/** The current path is request data, so it streams in behind Suspense. */
function ActiveNavGroups() {
  return <NavGroups pathname={usePathname()} />;
}

function NavGroups({ pathname }: { pathname: string }) {
  const { isMobile, setOpenMobile } = useSidebar();
  return (
    <>
    {ADMIN_NAV.map((group) => (
      <SidebarGroup key={group.label}>
        <SidebarGroupLabel className="text-[0.65rem] font-semibold tracking-[0.18em] text-white/45 uppercase">
          {group.label}
        </SidebarGroupLabel>
        <SidebarGroupContent>
          <SidebarMenu className="gap-1">
            {group.items.map((item) => {
              const active = isActivePath(pathname, item.href);
              return (
                <SidebarMenuItem key={item.href}>
                  <SidebarMenuButton
                    isActive={active}
                    tooltip={item.label}
                    className="h-10 rounded-lg text-white/75 transition-all duration-300 hover:translate-x-0.5 hover:bg-white/10 hover:text-white data-active:bg-brand-blue data-active:font-semibold data-active:text-white data-active:shadow-lg data-active:shadow-black/25"
                    render={
                      <Link
                        href={item.href}
                        onClick={() => isMobile && setOpenMobile(false)}
                      />
                    }
                  >
                    <item.icon />
                    <span>{item.label}</span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              );
            })}
          </SidebarMenu>
        </SidebarGroupContent>
      </SidebarGroup>
    ))}
    </>
  );
}
