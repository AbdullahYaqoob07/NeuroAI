"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { FormAlert, SubmitButton } from "@/components/auth/form-parts";
import { SwitchField, TextField } from "@/components/admin/common/form-controls";
import { FieldGroup } from "@/components/ui/field";
import { createModuleAction, updateModuleAction } from "@/lib/admin/actions/curriculum";
import type { CourseModule } from "@/lib/admin/types";
import { moduleSchema, type ModuleValues } from "@/lib/validations/admin";

export function ModuleForm({
  courseId,
  module,
  onDone,
}: {
  courseId: string;
  module?: CourseModule;
  onDone: () => void;
}) {
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<ModuleValues>({
    resolver: zodResolver(moduleSchema),
    defaultValues: { title: module?.title ?? "", isPublished: module?.isPublished ?? false },
  });
  const { errors, isSubmitting } = form.formState;

  async function onSubmit(values: ModuleValues) {
    setServerError(null);
    const result = module
      ? await updateModuleAction(courseId, module.id, values)
      : await createModuleAction(courseId, values);
    if (!result.ok) return setServerError(result.message);
    onDone();
  }

  return (
    <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
      <FieldGroup className="gap-4">
        <TextField id="module-title" label="Title" autoFocus error={errors.title} {...form.register("title")} />
        <Controller
          control={form.control}
          name="isPublished"
          render={({ field }) => (
            <SwitchField
              id="module-published"
              label="Published"
              description="Show this module and its published lessons"
              checked={field.value}
              onCheckedChange={field.onChange}
            />
          )}
        />
        <FormAlert message={serverError} />
        <SubmitButton pending={isSubmitting}>{module ? "Save module" : "Add module"}</SubmitButton>
      </FieldGroup>
    </form>
  );
}
