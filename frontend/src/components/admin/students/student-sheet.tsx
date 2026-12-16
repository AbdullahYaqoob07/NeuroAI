"use client";

import { BanIcon, CheckCircle2Icon, MailIcon, PlusIcon } from "lucide-react";
import { useCallback, useEffect, useState, useTransition } from "react";
import { toast } from "sonner";

import { ConfirmAction } from "@/components/admin/common/confirm-action";
import { StatusBadge } from "@/components/admin/common/status-badge";
import { EnrollForm } from "@/components/admin/enrollments/enroll-form";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetHeader, SheetTitle } from "@/components/ui/sheet";
import { revokeEnrollmentAction } from "@/lib/admin/actions/enrollments";
import { setStudentStatusAction, studentEnrollmentsAction } from "@/lib/admin/actions/students";
import { date, initials } from "@/lib/admin/format";
import type { AdminUser, CourseListItem, Enrollment } from "@/lib/admin/types";
import { accountName } from "@/lib/utils";

export function StudentSheet({
  student,
  open,
  onOpenChange,
  courses,
}: {
  student: AdminUser | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  courses: Pick<CourseListItem, "id" | "title" | "status">[];
}) {
  const [enrollments, setEnrollments] = useState<Enrollment[] | null>(null);
  const [showEnroll, setShowEnroll] = useState(false);
  const [loading, startLoading] = useTransition();

  const load = useCallback(
    (userId: string) =>
      startLoading(async () => setEnrollments(await studentEnrollmentsAction(userId))),
    [],
  );

  useEffect(() => {
    if (open && student) load(student.id);
  }, [open, student, load]);

  const active = enrollments?.filter((e) => e.status === "active") ?? [];

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent className="w-full overflow-y-auto sm:max-w-lg">
        {student ? (
          <>
            <SheetHeader className="gap-0 border-b border-border/70 bg-secondary/40 p-6">
              <div className="flex items-center gap-4">
                <Avatar className="size-14">
                  <AvatarFallback className="bg-navy font-heading text-lg font-bold text-white">
                    {initials(accountName(student))}
                  </AvatarFallback>
                </Avatar>
                <div className="min-w-0">
                  <SheetTitle className="font-heading text-xl text-navy">{accountName(student)}</SheetTitle>
                  <a
                    href={`mailto:${student.email}`}
                    className="flex items-center gap-1.5 truncate text-sm text-muted-foreground hover:text-brand-blue"
                  >
                    <MailIcon className="size-3.5" />
                    {student.email}
                  </a>
                </div>
              </div>
              <dl className="mt-5 grid grid-cols-3 gap-3 text-sm">
                <div>
                  <dt className="text-xs text-muted-foreground">Status</dt>
                  <dd className="mt-1"><StatusBadge status={student.status} /></dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Joined</dt>
                  <dd className="mt-1 font-medium text-navy">{date(student.createdAt)}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted-foreground">Last sign in</dt>
                  <dd className="mt-1 font-medium text-navy">{date(student.lastLoginAt)}</dd>
                </div>
              </dl>
            </SheetHeader>

            <div className="grid gap-6 p-6">
              <section className="grid gap-3">
                <div className="flex items-center justify-between">
                  <h3 className="font-heading text-sm font-bold tracking-wider text-navy uppercase">
                    Courses
                  </h3>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => setShowEnroll((v) => !v)}
                    className="rounded-full bg-white transition-all duration-300 hover:border-brand-blue hover:text-brand-blue"
                  >
                    <PlusIcon />
                    Enroll
                  </Button>
                </div>
                {showEnroll ? (
                  <div className="rounded-xl border border-brand-blue/25 bg-brand-blue/5 p-4 animate-in fade-in-0 slide-in-from-top-2 duration-300">
                    <EnrollForm
                      courses={courses}
                      student={student}
                      excludeCourseIds={active.map((e) => e.courseId)}
                      onDone={() => {
                        toast.success("Student enrolled");
                        setShowEnroll(false);
                        load(student.id);
                      }}
                    />
                  </div>
                ) : null}
                {loading && !enrollments ? (
                  <div className="grid gap-2">
                    {[0, 1].map((i) => (
                      <div key={i} className="h-16 animate-pulse rounded-xl bg-secondary" />
                    ))}
                  </div>
                ) : enrollments && enrollments.length === 0 ? (
                  <p className="rounded-xl bg-secondary/50 px-4 py-6 text-center text-sm text-muted-foreground">
                    Not enrolled in any course.
                  </p>
                ) : (
                  <ul className="grid grid-cols-1 gap-2">
                    {enrollments?.map((e, index) => (
                      <li
                        key={e.id}
                        className="flex items-center gap-3 rounded-xl border border-border/70 bg-white p-3 transition-all duration-300 hover:border-brand-blue/30 hover:shadow-md rise-in"
                        style={{ "--stagger": index } as React.CSSProperties}
                      >
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-medium text-navy">{e.courseTitle}</p>
                          <p className="text-xs text-muted-foreground">
                            {e.source === "manual" ? "Granted" : "Purchased"} {date(e.enrolledAt)}
                            {e.completedAt ? ` · Completed ${date(e.completedAt)}` : ""}
                          </p>
                        </div>
                        {e.completedAt && e.status === "active" ? (
                          <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-600/20">
                            Completed
                          </span>
                        ) : (
                          <StatusBadge status={e.status} />
                        )}
                        {e.status === "active" ? (
                          <ConfirmAction
                            title="Revoke access?"
                            description={`${accountName(student)} loses access to ${e.courseTitle}.`}
                            confirmLabel="Revoke"
                            success="Access revoked"
                            destructive
                            run={() => revokeEnrollmentAction(e.id)}
                            onDone={() => load(student.id)}
                            trigger={(openConfirm) => (
                              <button
                                type="button"
                                onClick={openConfirm}
                                className="text-xs font-semibold text-destructive opacity-70 transition-opacity hover:opacity-100"
                              >
                                Revoke
                              </button>
                            )}
                          />
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              {student.status === "active" || student.status === "suspended" ? (
                <section className="grid gap-3 border-t border-border/70 pt-6">
                  <h3 className="font-heading text-sm font-bold tracking-wider text-navy uppercase">
                    Account
                  </h3>
                  {student.status === "active" ? (
                    <ConfirmAction
                      title="Suspend this student?"
                      description="They are signed out everywhere and can't sign in until reactivated."
                      confirmLabel="Suspend"
                      success="Student suspended"
                      destructive
                      run={() => setStudentStatusAction(student.id, "suspended")}
                      onDone={() => onOpenChange(false)}
                      trigger={(openConfirm) => (
                        <Button variant="outline" onClick={openConfirm} className="w-fit rounded-full bg-white text-destructive hover:bg-destructive hover:text-white">
                          <BanIcon />
                          Suspend account
                        </Button>
                      )}
                    />
                  ) : (
                    <ConfirmAction
                      title="Reactivate this student?"
                      description="They can sign in again and regain access to their courses."
                      confirmLabel="Reactivate"
                      success="Student reactivated"
                      run={() => setStudentStatusAction(student.id, "active")}
                      onDone={() => onOpenChange(false)}
                      trigger={(openConfirm) => (
                        <Button variant="outline" onClick={openConfirm} className="w-fit rounded-full bg-white text-emerald-700 hover:bg-emerald-600 hover:text-white">
                          <CheckCircle2Icon />
                          Reactivate account
                        </Button>
                      )}
                    />
                  )}
                </section>
              ) : null}
            </div>
          </>
        ) : null}
      </SheetContent>
    </Sheet>
  );
}
