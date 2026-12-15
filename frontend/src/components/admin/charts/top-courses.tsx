import Link from "next/link";

import { money } from "@/lib/admin/format";
import type { DashboardAnalytics } from "@/lib/admin/types";

/** Ranked courses with animated bars for enrollments and completion. */
export function TopCourses({ courses }: { courses: DashboardAnalytics["topCourses"] }) {
  const max = Math.max(1, ...courses.map((c) => c.activeEnrollments));
  return (
    <ol className="grid gap-4">
      {courses.map((course, index) => {
        const completion = course.activeEnrollments
          ? Math.round((100 * course.completedEnrollments) / course.activeEnrollments)
          : 0;
        return (
          <li key={course.courseId} className="group rise-in" style={{ "--stagger": index } as React.CSSProperties}>
            <Link href={`/admin/courses/${course.courseId}`} className="block">
              <div className="flex items-baseline justify-between gap-3 text-sm">
                <span className="truncate font-medium text-navy transition-colors group-hover:text-brand-blue">
                  <span className="mr-2 text-muted-foreground tabular-nums">{index + 1}.</span>
                  {course.title}
                </span>
                <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
                  {course.activeEnrollments} enrolled · {money(course.revenueCents)}
                </span>
              </div>
              <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-secondary">
                <div
                  className="relative h-full origin-left rounded-full bg-gradient-to-r from-navy to-brand-blue transition-all duration-500 group-hover:brightness-110 animate-in slide-in-from-left-full duration-1000"
                  style={{ width: `${(100 * course.activeEnrollments) / max}%` }}
                >
                  <div
                    className="absolute inset-y-0 left-0 rounded-full bg-emerald-400/80"
                    style={{ width: `${completion}%` }}
                    title={`${completion}% completed`}
                  />
                </div>
              </div>
            </Link>
          </li>
        );
      })}
      <li className="flex items-center gap-4 pt-1 text-xs text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full bg-brand-blue" /> Enrolled
        </span>
        <span className="flex items-center gap-1.5">
          <span className="size-2.5 rounded-full bg-emerald-400" /> Completed
        </span>
      </li>
    </ol>
  );
}
