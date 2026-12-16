"use client";

import { ChevronRightIcon } from "lucide-react";
import { useState } from "react";

import { StatusBadge } from "@/components/admin/common/status-badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { date, initials } from "@/lib/admin/format";
import type { AdminUser, CourseListItem } from "@/lib/admin/types";
import { accountName } from "@/lib/utils";

import { StudentSheet } from "./student-sheet";

export function StudentsTable({
  students,
  courses,
}: {
  students: AdminUser[];
  courses: Pick<CourseListItem, "id" | "title" | "status">[];
}) {
  const [selected, setSelected] = useState<AdminUser | null>(null);
  const [open, setOpen] = useState(false);

  return (
    <>
      <div className="surface rise-in overflow-hidden">
        <Table>
          <TableHeader className="bg-secondary/50">
            <TableRow className="hover:bg-transparent">
              <TableHead className="pl-5">Student</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Courses</TableHead>
              <TableHead className="hidden md:table-cell">Joined</TableHead>
              <TableHead className="hidden lg:table-cell">Last sign in</TableHead>
              <TableHead className="w-10" />
            </TableRow>
          </TableHeader>
          <TableBody>
            {students.map((student, index) => (
              <TableRow
                key={student.id}
                tabIndex={0}
                onClick={() => {
                  setSelected(student);
                  setOpen(true);
                }}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    setSelected(student);
                    setOpen(true);
                  }
                }}
                className="group cursor-pointer transition-colors duration-200 hover:bg-brand-blue/5 rise-in"
                style={{ "--stagger": index } as React.CSSProperties}
              >
                <TableCell className="pl-5">
                  <div className="flex items-center gap-3">
                    <Avatar className="size-9 transition-transform duration-300 group-hover:scale-110">
                      <AvatarFallback className="bg-secondary text-xs font-semibold text-navy group-hover:bg-brand-blue group-hover:text-white">
                        {initials(accountName(student))}
                      </AvatarFallback>
                    </Avatar>
                    <div className="min-w-0">
                      <p className="truncate font-medium text-navy">{accountName(student)}</p>
                      <p className="truncate text-xs text-muted-foreground">{student.email}</p>
                    </div>
                  </div>
                </TableCell>
                <TableCell>
                  <StatusBadge status={student.status} />
                </TableCell>
                <TableCell className="text-right font-semibold text-navy tabular-nums">
                  {student.enrollmentCount}
                </TableCell>
                <TableCell className="hidden text-muted-foreground md:table-cell">
                  {date(student.createdAt)}
                </TableCell>
                <TableCell className="hidden text-muted-foreground lg:table-cell">
                  {date(student.lastLoginAt)}
                </TableCell>
                <TableCell>
                  <ChevronRightIcon className="size-4 text-muted-foreground transition-transform duration-300 group-hover:translate-x-1 group-hover:text-brand-blue" />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </div>
      <StudentSheet key={selected?.id} student={selected} open={open} onOpenChange={setOpen} courses={courses} />
    </>
  );
}
