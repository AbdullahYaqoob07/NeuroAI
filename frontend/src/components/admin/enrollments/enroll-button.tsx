"use client";

import { UserPlusIcon } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";

import { primaryButton } from "@/components/admin/courses/course-dialogs";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import type { CourseListItem } from "@/lib/admin/types";

import { EnrollForm } from "./enroll-form";

export function EnrollButton({
  courses,
}: {
  courses: Pick<CourseListItem, "id" | "title" | "status">[];
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button onClick={() => setOpen(true)} className={primaryButton}>
        <UserPlusIcon />
        Enroll student
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="font-heading text-xl text-navy">Enroll a student</DialogTitle>
          </DialogHeader>
          <EnrollForm
            courses={courses}
            onDone={() => {
              toast.success("Student enrolled");
              setOpen(false);
            }}
          />
        </DialogContent>
      </Dialog>
    </>
  );
}
