"use client";

import { CircleAlertIcon, ShieldCheckIcon } from "lucide-react";
import { useState } from "react";

import { ConfirmAction } from "@/components/admin/common/confirm-action";
import { StatusBadge } from "@/components/admin/common/status-badge";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { resolvePaymentReviewAction } from "@/lib/admin/actions/payments";
import { date, humanize, money } from "@/lib/admin/format";
import type { Payment } from "@/lib/admin/types";

export function PaymentsTable({ payments }: { payments: Payment[] }) {
  const [selected, setSelected] = useState<Payment | null>(null);
  const [open, setOpen] = useState(false);
  const show = (payment: Payment) => {
    setSelected(payment);
    setOpen(true);
  };

  return (
    <>
      <div className="surface rise-in overflow-hidden">
        <Table>
          <TableHeader className="bg-secondary/50">
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-5">Student</TableHead>
              <TableHead>Course</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Amount</TableHead>
              <TableHead className="hidden pr-5 md:table-cell">Date</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {payments.map((p, index) => (
              <TableRow
                key={p.id}
                tabIndex={0}
                onClick={() => show(p)}
                onKeyDown={(event) => event.key === "Enter" && show(p)}
                className="group cursor-pointer transition-colors duration-200 hover:bg-brand-blue/5 rise-in"
                style={{ "--stagger": index } as React.CSSProperties}
              >
                <TableCell className="pl-5">
                  <p className="font-medium text-navy">{p.studentName}</p>
                  <p className="text-xs text-muted-foreground">{p.studentEmail}</p>
                </TableCell>
                <TableCell className="max-w-56 truncate">{p.courseTitle}</TableCell>
                <TableCell>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge status={p.status} />
                    {p.needsReview ? (
                      <CircleAlertIcon className="size-4 text-red-500 animate-pulse" aria-label="Needs review" />
                    ) : null}
                  </div>
                </TableCell>
                <TableCell className="text-right font-semibold text-navy tabular-nums">
                  {money(p.amountCents)}
                  {p.amountRefundedCents ? (
                    <p className="text-xs font-normal text-red-600">−{money(p.amountRefundedCents)}</p>
                  ) : null}
                </TableCell>
                <TableCell className="hidden pr-5 text-muted-foreground md:table-cell">
                  {date(p.paidAt ?? p.createdAt)}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>

      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent className="w-full overflow-y-auto sm:max-w-md">
          {selected ? (
            <>
              <SheetHeader className="gap-1 border-b border-border/70 bg-secondary/40 p-6">
                <p className="text-xs font-semibold tracking-wider text-brand-blue uppercase">Payment</p>
                <SheetTitle className="font-heading text-3xl text-navy tabular-nums">
                  {money(selected.amountCents)}
                </SheetTitle>
                <div className="flex gap-2">
                  <StatusBadge status={selected.status} />
                  {selected.disputeStatus ? (
                    <StatusBadge status={`dispute_${selected.disputeStatus}`} />
                  ) : null}
                </div>
              </SheetHeader>
              <dl className="grid gap-4 p-6 text-sm">
                {[
                  ["Student", `${selected.studentName} · ${selected.studentEmail}`],
                  ["Course", selected.courseTitle],
                  ["Created", date(selected.createdAt)],
                  ["Paid", date(selected.paidAt)],
                  ["Refunded", selected.amountRefundedCents ? `${money(selected.amountRefundedCents)} on ${date(selected.refundedAt)}` : "—"],
                  ["Stripe payment", selected.stripePaymentIntentId ?? "—"],
                ].map(([label, value]) => (
                  <div key={label} className="grid grid-cols-[7rem_1fr] gap-3">
                    <dt className="text-muted-foreground">{label}</dt>
                    <dd className="font-medium break-all text-navy">{value}</dd>
                  </div>
                ))}
              </dl>
              {selected.needsReview ? (
                <div className="mx-6 grid gap-3 rounded-xl border border-red-200 bg-red-50 p-4 animate-in fade-in-0 slide-in-from-bottom-2">
                  <p className="flex items-center gap-2 font-semibold text-red-700">
                    <CircleAlertIcon className="size-4" />
                    Needs review: {humanize(selected.reviewReason)}
                  </p>
                  <ConfirmAction
                    title="Mark as reviewed?"
                    description="The payment leaves the review queue. Nothing is charged or refunded."
                    confirmLabel="Mark reviewed"
                    success="Payment marked as reviewed"
                    run={() => resolvePaymentReviewAction(selected.id)}
                    onDone={() => setOpen(false)}
                    trigger={(openConfirm) => (
                      <Button onClick={openConfirm} className="w-fit rounded-full bg-navy hover:bg-brand-blue">
                        <ShieldCheckIcon />
                        Mark reviewed
                      </Button>
                    )}
                  />
                </div>
              ) : null}
            </>
          ) : null}
        </SheetContent>
      </Sheet>
    </>
  );
}
