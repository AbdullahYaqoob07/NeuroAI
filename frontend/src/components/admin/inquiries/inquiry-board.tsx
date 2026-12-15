"use client";

import { BuildingIcon, MailIcon, PhoneIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { StatusBadge } from "@/components/admin/common/status-badge";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { date, humanize } from "@/lib/admin/format";
import type { Inquiry } from "@/lib/admin/types";

import { InquiryForm } from "./inquiry-form";

export function InquiryBoard({ inquiries }: { inquiries: Inquiry[] }) {
  const [selected, setSelected] = useState<Inquiry | null>(null);
  const [open, setOpen] = useState(false);

  return (
    <>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {inquiries.map((inquiry, index) => (
          <button
            key={inquiry.id}
            type="button"
            onClick={() => {
              setSelected(inquiry);
              setOpen(true);
            }}
            className="group surface surface-hover rise-in flex flex-col gap-3 p-5 text-left"
            style={{ "--stagger": index } as React.CSSProperties}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="truncate font-heading font-bold text-navy transition-colors group-hover:text-brand-blue">
                  {inquiry.fullName}
                </p>
                <p className="truncate text-xs text-muted-foreground">
                  {inquiry.company ?? inquiry.email}
                </p>
              </div>
              <StatusBadge status={inquiry.status} />
            </div>
            <p className="line-clamp-3 text-sm text-foreground/80">{inquiry.message}</p>
            <div className="mt-auto flex items-center justify-between pt-1 text-xs text-muted-foreground">
              <span className="rounded-full bg-secondary px-2.5 py-0.5 font-medium text-navy">
                {humanize(inquiry.source)}
              </span>
              <span>{date(inquiry.createdAt)}</span>
            </div>
          </button>
        ))}
      </div>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-md">
          {selected ? (
            <>
              <SheetHeader className="gap-2 border-b border-border/70 bg-secondary/40 p-6">
                <div className="flex items-center gap-2">
                  <StatusBadge status={selected.status} />
                  <span className="text-xs text-muted-foreground">
                    {humanize(selected.source)} · {date(selected.createdAt)}
                  </span>
                </div>
                <SheetTitle className="font-heading text-xl text-navy">{selected.fullName}</SheetTitle>
                <div className="grid gap-1 text-sm text-muted-foreground">
                  <a href={`mailto:${selected.email}`} className="flex items-center gap-2 hover:text-brand-blue">
                    <MailIcon className="size-4" />
                    {selected.email}
                  </a>
                  {selected.phone ? (
                    <a href={`tel:${selected.phone}`} className="flex items-center gap-2 hover:text-brand-blue">
                      <PhoneIcon className="size-4" />
                      {selected.phone}
                    </a>
                  ) : null}
                  {selected.company ? (
                    <span className="flex items-center gap-2">
                      <BuildingIcon className="size-4" />
                      {selected.company}
                    </span>
                  ) : null}
                </div>
              </SheetHeader>
              <div className="grid gap-6 p-6">
                <p className="rounded-xl bg-white p-4 text-sm leading-relaxed whitespace-pre-wrap text-foreground shadow-sm ring-1 ring-border/70">
                  {selected.message}
                </p>
                <InquiryForm
                  key={selected.id}
                  inquiry={selected}
                  onDone={() => {
                    toast.success("Inquiry updated");
                    setOpen(false);
                  }}
                />
              </div>
            </>
          ) : null}
        </SheetContent>
      </Sheet>
    </>
  );
}
