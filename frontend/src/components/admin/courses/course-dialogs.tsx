"use client";

import { PencilIcon, PlusIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { Course, CourseCategory } from "@/lib/admin/types";

import { CourseForm } from "./course-form";

const dialogClass = "max-h-[90svh] overflow-y-auto sm:max-w-2xl";

export const primaryButton =
  "h-10 rounded-full bg-navy px-5 font-semibold text-white transition-all duration-300 hover:-translate-y-0.5 hover:bg-brand-blue hover:shadow-lg hover:shadow-brand-blue/30";

export function NewCourseButton({ categories }: { categories: CourseCategory[] }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button onClick={() => setOpen(true)} className={primaryButton}>
        <PlusIcon />
        New course
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className={dialogClass}>
          <DialogHeader>
            <DialogTitle className="font-heading text-xl text-navy">New course</DialogTitle>
          </DialogHeader>
          <CourseForm
            categories={categories}
            onDone={(id) => {
              setOpen(false);
              toast.success("Course created");
              router.push(`/admin/courses/${id}`);
            }}
          />
        </DialogContent>
      </Dialog>
    </>
  );
}

export function EditCourseButton({
  course,
  categories,
}: {
  course: Course;
  categories: CourseCategory[];
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        variant="outline"
        onClick={() => setOpen(true)}
        className="h-10 rounded-full bg-white px-5 font-semibold transition-all duration-300 text-brand-blue hover:-translate-y-0.5 border-brand-blue hover:bg-brand-blue hover:text-white hover:shadow-md"
      >
        <PencilIcon />
        Edit details
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className={dialogClass}>
          <DialogHeader>
            <DialogTitle className="font-heading text-xl text-navy">Edit course</DialogTitle>
          </DialogHeader>
          <CourseForm
            course={course}
            categories={categories}
            onDone={() => {
              setOpen(false);
              toast.success("Course saved");
            }}
          />
        </DialogContent>
      </Dialog>
    </>
  );
}
