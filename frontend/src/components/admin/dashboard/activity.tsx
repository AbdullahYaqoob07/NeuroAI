import { ArrowRightIcon } from "lucide-react";
import Link from "next/link";

import { SectionCard } from "@/components/admin/common/section-card";
import { StatusBadge } from "@/components/admin/common/status-badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { date, humanize, initials, money } from "@/lib/admin/format";
import { listEnrollments, listInquiries, listPayments } from "@/lib/admin/queries";

const viewAll = (href: string) => (
  <Link
    href={href}
    className="group flex items-center gap-1 text-xs font-semibold text-brand-blue"
  >
    View all
    <ArrowRightIcon className="size-3.5 transition-transform duration-300 group-hover:translate-x-1" />
  </Link>
);

const rowClass =
  "flex items-center gap-3 rounded-xl px-2 py-2 -mx-2 transition-colors duration-300 hover:bg-secondary/70";

export async function DashboardActivity() {
  const [enrollments, review, inquiries] = await Promise.all([
    listEnrollments({ pageSize: 6 }),
    listPayments({ needsReview: true, pageSize: 6 }),
    listInquiries({ status: "new", pageSize: 6 }),
  ]);

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <SectionCard title="Recent enrollments" action={viewAll("/admin/enrollments")} index={0}>
        <ul className="grid grid-cols-1 gap-1">
          {enrollments.items.map((e) => (
            <li key={e.id} className={rowClass}>
              <Avatar className="size-9">
                <AvatarFallback className="bg-secondary text-xs font-semibold text-navy">
                  {initials(e.studentName ?? "?")}
                </AvatarFallback>
              </Avatar>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-navy">{e.studentName}</p>
                <p className="truncate text-xs text-muted-foreground">{e.courseTitle}</p>
              </div>
              <span className="text-xs text-muted-foreground">{date(e.enrolledAt)}</span>
            </li>
          ))}
        </ul>
      </SectionCard>

      <SectionCard title="Payments to review" action={viewAll("/admin/payments?review=1")} index={1}>
        {review.items.length === 0 ? (
          <p className="py-6 text-center text-sm text-muted-foreground">All clear.</p>
        ) : (
          <ul className="grid grid-cols-1 gap-1">
            {review.items.map((p) => (
              <li key={p.id} className={rowClass}>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-navy">{p.studentName}</p>
                  <p className="truncate text-xs text-muted-foreground">
                    {humanize(p.reviewReason)} · {p.courseTitle}
                  </p>
                </div>
                <span className="text-sm font-semibold text-navy tabular-nums">
                  {money(p.amountCents)}
                </span>
              </li>
            ))}
          </ul>
        )}
      </SectionCard>

      <SectionCard title="New inquiries" action={viewAll("/admin/inquiries?status=new")} index={2}>
        <ul className="grid grid-cols-1 gap-1">
          {inquiries.items.map((i) => (
            <li key={i.id} className={rowClass}>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-navy">
                  {i.fullName}
                  {i.company ? <span className="text-muted-foreground"> · {i.company}</span> : null}
                </p>
                <p className="truncate text-xs text-muted-foreground">{i.message}</p>
              </div>
              <StatusBadge status={i.source} />
            </li>
          ))}
        </ul>
      </SectionCard>
    </div>
  );
}
