import { ArrowUpRightIcon, UsersIcon, VideoIcon } from "lucide-react";
import Link from "next/link";

import { StatusBadge } from "@/components/admin/common/status-badge";
import { humanize, money } from "@/lib/admin/format";
import type { CourseListItem } from "@/lib/admin/types";

export function CourseCard({
  course,
  category,
  index,
}: {
  course: CourseListItem;
  category?: string;
  index: number;
}) {
  return (
    <Link
      href={`/admin/courses/${course.id}`}
      className="group surface surface-hover rise-in relative flex flex-col overflow-hidden"
      style={{ "--stagger": index } as React.CSSProperties}
    >
      <div className="relative h-24 overflow-hidden bg-gradient-to-br from-navy via-navy to-brand-blue">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_1px_1px,rgb(255_255_255/0.18)_1px,transparent_0)] bg-[size:14px_14px] transition-transform duration-700 group-hover:scale-110" />
        <div className="absolute -right-6 -bottom-8 size-28 rounded-full bg-brand-blue/50 blur-2xl transition-all duration-700 group-hover:scale-150" />
        <div className="absolute top-3 left-4 flex items-center gap-2">
          <StatusBadge status={course.status} className="bg-white/95" />
          <span className="rounded-full bg-white/15 px-2.5 py-0.5 text-xs font-medium text-white backdrop-blur-sm">
            {humanize(course.format)}
          </span>
        </div>
        <ArrowUpRightIcon className="absolute top-3 right-3 size-5 text-white opacity-0 transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-100" />
      </div>
      <div className="flex flex-1 flex-col gap-2 p-5">
        <p className="text-xs font-semibold tracking-wider text-brand-blue uppercase">
          {category ?? "Uncategorised"}
        </p>
        <h3 className="font-heading text-lg leading-snug font-bold text-navy">{course.title}</h3>
        {course.summary ? (
          <p className="line-clamp-2 text-sm text-muted-foreground">{course.summary}</p>
        ) : null}
        <div className="mt-auto flex items-center justify-between gap-3 pt-3 text-sm">
          <div className="flex items-center gap-3 text-muted-foreground">
            <span className="flex items-center gap-1" title="Lessons">
              <VideoIcon className="size-4" />
              {course.lessonCount}
            </span>
            <span className="flex items-center gap-1" title="Active enrollments">
              <UsersIcon className="size-4" />
              {course.activeEnrollmentCount}
            </span>
          </div>
          <span className="font-heading font-bold text-navy">{money(course.priceCents)}</span>
        </div>
      </div>
    </Link>
  );
}
