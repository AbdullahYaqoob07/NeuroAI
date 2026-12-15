"use client";

import { RotateCwIcon, TriangleAlertIcon } from "lucide-react";

import { Button } from "@/components/ui/button";

export default function AdminError({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <div className="surface mx-auto grid max-w-md place-items-center gap-4 px-6 py-14 text-center rise-in">
      <span className="grid size-14 place-items-center rounded-2xl bg-red-50 text-red-600">
        <TriangleAlertIcon className="size-7" />
      </span>
      <p className="font-medium text-navy">{error.message || "Something went wrong."}</p>
      <Button onClick={reset} className="rounded-full px-5">
        <RotateCwIcon />
        Try again
      </Button>
    </div>
  );
}
