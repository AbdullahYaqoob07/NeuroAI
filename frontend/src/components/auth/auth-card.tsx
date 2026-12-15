import { ArrowLeftIcon } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

export function AuthCard({
  back,
  title,
  description,
  children,
  footer,
  className,
}: {
  back?: { href: string; label: string };
  title: string;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  className?: string;
}) {
  return (
    <Card
      className={cn(
        "gap-6 rounded-2xl border border-border/80 py-8 shadow-[0_12px_32px_-14px_rgb(17_34_81/0.22)]",
        "transition-[translate,box-shadow] duration-300 ease-out hover:-translate-y-1 hover:shadow-[0_26px_56px_-20px_rgb(17_34_81/0.38)]",
        "animate-in fade-in-0 slide-in-from-bottom-4",
        className,
      )}
    >
      <CardHeader className="gap-3 px-6 text-center sm:px-8">
        {back ? (
          <Link
            href={back.href}
            className="group/back -mt-3 -ml-2 inline-flex w-fit items-center gap-1.5 justify-self-start rounded-lg px-2 py-1.5 text-sm text-muted-foreground transition-colors hover:bg-muted hover:text-navy"
          >
            <ArrowLeftIcon className="size-4 transition-transform group-hover/back:-translate-x-0.5" />
            {back.label}
          </Link>
        ) : null}
        <CardTitle className="font-heading text-2xl font-bold tracking-tight text-foreground uppercase">
          {title}
        </CardTitle>
        <Divider />
        {description ? (
          <CardDescription className="text-sm text-muted-foreground">{description}</CardDescription>
        ) : null}
      </CardHeader>
      <CardContent className="px-6 sm:px-8">{children}</CardContent>
      {footer ? (
        <CardFooter className="justify-center border-t border-border/70 bg-transparent px-6 pt-6 sm:px-8 text-sm text-muted-foreground">
          {footer}
        </CardFooter>
      ) : null}
    </Card>
  );
}

export function Divider() {
  return (
    <div aria-hidden className="flex items-center justify-center gap-2 text-brand-blue">
      <span className="h-px w-5 bg-current" />
      <span className="size-1.5 rotate-45 border border-current" />
      <span className="h-px w-5 bg-current" />
    </div>
  );
}
