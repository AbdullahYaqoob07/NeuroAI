"use client";

import { CircleAlertIcon } from "lucide-react";
import type { ComponentProps, ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";

export function SubmitButton({
  pending,
  children,
  className,
  ...props
}: ComponentProps<typeof Button> & { pending: boolean; children: ReactNode }) {
  return (
    <Button
      type="submit"
      disabled={pending}
      className={cn(
        "h-11 w-full rounded-lg bg-navy font-semibold text-white",
        "transition-all duration-300 hover:-translate-y-0.5 hover:bg-brand-blue hover:shadow-lg hover:shadow-brand-blue/30",
        className,
      )}
      {...props}
    >
      {pending ? <Spinner /> : null}
      {children}
    </Button>
  );
}

export function FormAlert({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <div
      role="alert"
      className="flex items-start gap-2 rounded-lg border border-destructive/25 bg-destructive/5 px-3 py-2.5 text-sm text-destructive animate-in fade-in-0 zoom-in-95"
    >
      <CircleAlertIcon className="mt-0.5 size-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export const inputClassName =
  "h-11 rounded-lg bg-white px-3.5 text-[0.95rem] transition-shadow focus-visible:shadow-[0_0_0_4px_rgb(46_76_197/0.12)]";
