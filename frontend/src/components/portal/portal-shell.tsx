import { LogOutIcon } from "lucide-react";
import { Suspense } from "react";

import { signOutAction } from "@/app/(auth)/actions";
import { Skeleton } from "@/components/auth/skeleton";
import { BrandMark } from "@/components/brand/brand-mark";
import { Button } from "@/components/ui/button";
import { getCurrentUser } from "@/lib/auth/session";
import { accountName } from "@/lib/utils";

export function PortalShell({ title }: { title: string }) {
  return (
    <div className="min-h-svh bg-background">
      <header className="bg-navy">
        <div className="mx-auto flex h-17 max-w-6xl items-center justify-between px-5">
          <BrandMark inverted />
          <form action={signOutAction}>
            <Button
              type="submit"
              className="h-10 rounded-full bg-white px-5 font-semibold text-navy transition-all duration-300 hover:-translate-y-0.5 hover:bg-white hover:shadow-lg hover:shadow-black/20"
            >
              <LogOutIcon />
              Sign out
            </Button>
          </form>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-5 py-12">
        <h1 className="font-heading text-3xl font-bold tracking-tight text-foreground uppercase animate-in fade-in-0 slide-in-from-bottom-2">
          {title}
        </h1>
        <Suspense fallback={<Skeleton className="mt-3 h-6 w-56" />}>
          <Greeting />
        </Suspense>
      </main>
    </div>
  );
}

async function Greeting() {
  const user = await getCurrentUser();
  return (
    <p className="mt-3 text-lg text-muted-foreground animate-in fade-in-0">
      Welcome, <span className="font-semibold text-foreground">{accountName(user)}</span>
    </p>
  );
}
