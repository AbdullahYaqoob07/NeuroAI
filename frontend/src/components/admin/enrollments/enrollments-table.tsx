"use client";

import { ConfirmAction } from "@/components/admin/common/confirm-action";
import { StatusBadge } from "@/components/admin/common/status-badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { revokeEnrollmentAction } from "@/lib/admin/actions/enrollments";
import { date, humanize } from "@/lib/admin/format";
import type { Enrollment } from "@/lib/admin/types";

export function EnrollmentsTable({ enrollments }: { enrollments: Enrollment[] }) {
  return (
    <div className="surface rise-in overflow-hidden">
      <Table>
        <TableHeader className="bg-secondary/50">
          <TableRow className="hover:bg-transparent">
            <TableHead className="pl-5">Student</TableHead>
            <TableHead>Course</TableHead>
            <TableHead>Source</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="hidden md:table-cell">Enrolled</TableHead>
            <TableHead className="hidden lg:table-cell">Completed</TableHead>
            <TableHead className="w-20" />
          </TableRow>
        </TableHeader>
        <TableBody>
          {enrollments.map((e, index) => (
            <TableRow
              key={e.id}
              className="group transition-colors duration-200 hover:bg-brand-blue/5 rise-in"
              style={{ "--stagger": index } as React.CSSProperties}
            >
              <TableCell className="pl-5">
                <p className="font-medium text-navy">{e.studentName}</p>
                <p className="text-xs text-muted-foreground">{e.studentEmail}</p>
              </TableCell>
              <TableCell className="max-w-56 truncate text-navy">{e.courseTitle}</TableCell>
              <TableCell>
                <StatusBadge status={e.source} />
              </TableCell>
              <TableCell>
                <StatusBadge status={e.status} />
                {e.revokeReason ? (
                  <p className="mt-1 text-xs text-muted-foreground">{humanize(e.revokeReason)}</p>
                ) : null}
              </TableCell>
              <TableCell className="hidden text-muted-foreground md:table-cell">{date(e.enrolledAt)}</TableCell>
              <TableCell className="hidden text-muted-foreground lg:table-cell">{date(e.completedAt)}</TableCell>
              <TableCell className="pr-5 text-right">
                {e.status === "active" ? (
                  <ConfirmAction
                    title="Revoke access?"
                    description={`${e.studentName} loses access to ${e.courseTitle}.`}
                    confirmLabel="Revoke"
                    success="Access revoked"
                    destructive
                    run={() => revokeEnrollmentAction(e.id)}
                    trigger={(open) => (
                      <button
                        type="button"
                        onClick={open}
                        className="rounded-lg px-2 py-1 text-xs font-semibold text-destructive opacity-0 transition-all duration-300 group-hover:opacity-100 hover:bg-destructive/10 focus-visible:opacity-100"
                      >
                        Revoke
                      </button>
                    )}
                  />
                ) : null}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}
