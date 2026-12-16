"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { CheckIcon, SearchIcon } from "lucide-react";
import { useEffect, useState, useTransition } from "react";
import { useForm } from "react-hook-form";

import { cn } from "cn";

import { FormAlert, SubmitButton } from "@/components/auth/form-parts";
import {
  controlClass,
  SelectField,
  TextField,
} from "@/components/admin/common/form-controls";
import { Field, FieldError, FieldGroup, FieldLabel } from "@/components/ui/field";
import { Spinner } from "@/components/ui/spinner";
import { grantEnrollmentAction } from "@/lib/admin/actions/enrollments";
import { searchStudentsAction } from "@/lib/admin/actions/students";
import type { AdminUser, CourseListItem } from "@/lib/admin/types";
import { accountName } from "@/lib/utils";
import { manualEnrollmentSchema, type ManualEnrollmentValues } from "@/lib/validations/admin";

type StudentOption = Pick<AdminUser, "id" | "firstName" | "lastName" | "email">;

export function EnrollForm({
  courses,
  student,
  excludeCourseIds = [],
  onDone,
}: {
  courses: Pick<CourseListItem, "id" | "title" | "status">[];
  student?: StudentOption;
  excludeCourseIds?: string[];
  onDone: () => void;
}) {
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<ManualEnrollmentValues>({
    resolver: zodResolver(manualEnrollmentSchema),
    defaultValues: { userId: student?.id ?? "", courseId: "", grantNote: "" },
  });
  const { errors, isSubmitting } = form.formState;
  const available = courses.filter((c) => !excludeCourseIds.includes(c.id) && c.status !== "draft");

  async function onSubmit(values: ManualEnrollmentValues) {
    setServerError(null);
    const result = await grantEnrollmentAction(values);
    if (!result.ok) return setServerError(result.message);
    form.reset({ userId: student?.id ?? "", courseId: "", grantNote: "" });
    onDone();
  }

  return (
    <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
      <FieldGroup className="gap-4">
        {student ? null : (
          <StudentPicker
            error={errors.userId?.message}
            onPick={(id) => form.setValue("userId", id, { shouldValidate: true })}
          />
        )}
        <SelectField
          id="enroll-course"
          label="Course"
          error={errors.courseId}
          options={[
            { value: "", label: available.length ? "Choose a course" : "No courses available" },
            ...available.map((c) => ({ value: c.id, label: c.title })),
          ]}
          {...form.register("courseId")}
        />
        <TextField
          id="enroll-note"
          label="Note"
          placeholder="Scholarship, offline payment…"
          error={errors.grantNote}
          {...form.register("grantNote")}
        />
        <FormAlert message={serverError} />
        <SubmitButton pending={isSubmitting}>Enroll</SubmitButton>
      </FieldGroup>
    </form>
  );
}

function StudentPicker({ error, onPick }: { error?: string; onPick: (id: string) => void }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<StudentOption[]>([]);
  const [picked, setPicked] = useState<string | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    const timer = setTimeout(() => {
      startTransition(async () => setResults(await searchStudentsAction(query)));
    }, 250);
    return () => clearTimeout(timer);
  }, [query]);

  return (
    <Field data-invalid={Boolean(error)}>
      <FieldLabel htmlFor="enroll-student">Student</FieldLabel>
      <div className="relative">
        <SearchIcon className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
        <input
          id="enroll-student"
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Search by name or email"
          aria-invalid={Boolean(error)}
          className={cn(controlClass, "h-10 pl-9")}
        />
        {pending ? <Spinner className="absolute top-1/2 right-3 size-4 -translate-y-1/2 text-brand-blue" /> : null}
      </div>
      <ul className="max-h-48 overflow-y-auto rounded-xl border border-border bg-white p-1">
        {results.length === 0 ? (
          <li className="px-3 py-2 text-sm text-muted-foreground">No students found.</li>
        ) : (
          results.map((s) => (
            <li key={s.id}>
              <button
                type="button"
                onClick={() => {
                  setPicked(s.id);
                  onPick(s.id);
                }}
                className={cn(
                  "flex w-full items-center gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors",
                  picked === s.id ? "bg-brand-blue/10" : "hover:bg-secondary",
                )}
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate font-medium text-navy">{accountName(s)}</span>
                  <span className="block truncate text-xs text-muted-foreground">{s.email}</span>
                </span>
                {picked === s.id ? <CheckIcon className="size-4 text-brand-blue animate-in zoom-in-50" /> : null}
              </button>
            </li>
          ))
        )}
      </ul>
      <FieldError>{error}</FieldError>
    </Field>
  );
}
