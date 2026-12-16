import { LogOutIcon } from "lucide-react";

import { signOutAction } from "@/app/(auth)/actions";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { initials } from "@/lib/admin/format";
import { getCurrentUser } from "@/lib/auth/session";
import { accountName } from "@/lib/utils";

export async function SidebarUser() {
  const user = await getCurrentUser();
  return (
    <div className="flex items-center gap-2.5 overflow-hidden rounded-xl bg-white/5 p-2 ring-1 ring-white/10 animate-in fade-in-0 group-data-[collapsible=icon]:bg-transparent group-data-[collapsible=icon]:p-0 group-data-[collapsible=icon]:ring-0">
      <Avatar className="size-8 shrink-0">
        <AvatarFallback className="bg-brand-blue text-xs font-semibold text-white">
          {initials(accountName(user))}
        </AvatarFallback>
      </Avatar>
      <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
        <p className="truncate text-sm font-semibold text-white">{accountName(user)}</p>
        <p className="truncate text-xs text-white/55 capitalize">{user.role.replace("_", " ")}</p>
      </div>
      <form action={signOutAction} className="group-data-[collapsible=icon]:hidden">
        <button
          type="submit"
          aria-label="Sign out"
          className="grid size-8 place-items-center rounded-lg text-white/70 transition-all duration-300 hover:bg-white/10 hover:text-white"
        >
          <LogOutIcon className="size-4" />
        </button>
      </form>
    </div>
  );
}

export function SidebarUserSkeleton() {
  return <div className="h-12 animate-pulse rounded-xl bg-white/10" />;
}
