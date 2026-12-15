"use client";

import { ArchiveIcon, RocketIcon, Trash2Icon } from "lucide-react";
import { useRouter } from "next/navigation";

import { ConfirmAction } from "@/components/admin/common/confirm-action";
import { Button } from "@/components/ui/button";
import {
  deleteCourseAction,
  setCourseStatusAction,
} from "@/lib/admin/actions/courses";
import type { Course } from "@/lib/admin/types";

import { primaryButton } from "./course-dialogs";

const ghost =
  "h-10 rounded-full bg-white px-4 font-semibold text-navy transition-all duration-300 hover:-translate-y-0.5 hover:shadow-md";

export function CourseStatusActions({ course }: { course: Course }) {
  const router = useRouter();
  return (
    <>
      {course.status !== "published" ? (
        <ConfirmAction
          title="Publish this course?"
          description="It becomes visible in the catalog and open for enrollment."
          confirmLabel="Publish"
          success="Course published"
          run={() => setCourseStatusAction(course.id, "publish")}
          trigger={(open) => (
            <Button onClick={open} className={primaryButton}>
              <RocketIcon />
              Publish
            </Button>
          )}
        />
      ) : (
        <ConfirmAction
          title="Archive this course?"
          description="It leaves the catalog. Enrolled students keep their access."
          confirmLabel="Archive"
          success="Course archived"
          run={() => setCourseStatusAction(course.id, "archive")}
          trigger={(open) => (
            <Button variant="outline" onClick={open} className={`${ghost} border-amber-600 text-amber-600 hover:bg-amber-600 hover:text-white`}>
              <ArchiveIcon />
              Archive
            </Button>
          )}
        />
      )}
      {course.status !== "published" ? (
        <ConfirmAction
          title="Delete this course?"
          description="The course and its curriculum are removed from the admin and catalog."
          confirmLabel="Delete"
          success="Course deleted"
          destructive
          run={() => deleteCourseAction(course.id)}
          onDone={() => router.push("/admin/courses")}
          trigger={(open) => (
            <Button
              variant="outline"
              size="icon"
              aria-label="Delete course"
              onClick={open}
              className="size-10 rounded-full bg-white text-destructive transition-all duration-300 hover:-translate-y-0.5 hover:bg-destructive hover:text-white"
            >
              <Trash2Icon />
            </Button>
          )}
        />
      ) : null}
    </>
  );
}
