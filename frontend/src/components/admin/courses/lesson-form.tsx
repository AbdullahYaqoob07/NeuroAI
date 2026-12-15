"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";

import { FormAlert, SubmitButton } from "@/components/auth/form-parts";
import {
  SelectField,
  SwitchField,
  TextAreaField,
  TextField,
} from "@/components/admin/common/form-controls";
import { FieldGroup } from "@/components/ui/field";
import { createLessonAction, updateLessonAction } from "@/lib/admin/actions/curriculum";
import { plainText } from "@/lib/admin/format";
import type { CourseModule, Lesson } from "@/lib/admin/types";
import { lessonSchema, type LessonValues } from "@/lib/validations/admin";

const VIDEO_STATUSES = ["none", "uploading", "processing", "ready", "failed"].map((value) => ({
  value,
  label: value.charAt(0).toUpperCase() + value.slice(1),
}));

export function LessonForm({
  courseId,
  modules,
  lesson,
  defaultModuleId,
  onDone,
}: {
  courseId: string;
  modules: CourseModule[];
  lesson?: Lesson;
  defaultModuleId?: string;
  onDone: () => void;
}) {
  const [serverError, setServerError] = useState<string | null>(null);
  const form = useForm<LessonValues>({
    resolver: zodResolver(lessonSchema),
    defaultValues: {
      title: lesson?.title ?? "",
      lessonType: lesson?.lessonType ?? "video",
      moduleId: lesson?.moduleId ?? defaultModuleId ?? "",
      description: lesson?.description ?? "",
      body: plainText(lesson?.body),
      videoProviderId: lesson?.videoProviderId ?? "",
      videoStatus: lesson?.videoStatus === "none" || !lesson ? "none" : lesson.videoStatus,
      durationMinutes: lesson?.durationSeconds ? String(Math.round(lesson.durationSeconds / 60)) : "",
      isPublished: lesson?.isPublished ?? false,
    },
  });
  const { errors, isSubmitting } = form.formState;
  const type = useWatch({ control: form.control, name: "lessonType" });

  async function onSubmit(values: LessonValues) {
    setServerError(null);
    const result = lesson
      ? await updateLessonAction(courseId, lesson.id, values)
      : await createLessonAction(courseId, values);
    if (!result.ok) return setServerError(result.message);
    onDone();
  }

  return (
    <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
      <FieldGroup className="gap-4">
        <TextField id="lesson-title" label="Title" error={errors.title} {...form.register("title")} />
        <div className="grid gap-4 sm:grid-cols-2">
          {lesson ? (
            <div className="grid gap-2">
              <span className="text-sm font-medium">Type</span>
              <span className="flex h-10 items-center rounded-lg bg-secondary/60 px-3 text-sm text-muted-foreground capitalize">
                {lesson.lessonType}
              </span>
            </div>
          ) : (
            <SelectField
              id="lesson-type"
              label="Type"
              options={[
                { value: "video", label: "Video" },
                { value: "text", label: "Text" },
              ]}
              error={errors.lessonType}
              {...form.register("lessonType")}
            />
          )}
          <SelectField
            id="lesson-module"
            label="Module"
            options={[
              { value: "", label: "No module" },
              ...modules.map((m) => ({ value: m.id, label: m.title })),
            ]}
            error={errors.moduleId}
            {...form.register("moduleId")}
          />
        </div>
        <TextAreaField
          id="lesson-description"
          label="Description"
          rows={2}
          error={errors.description}
          {...form.register("description")}
        />
        {type === "video" ? (
          <div className="grid gap-4 rounded-xl bg-secondary/50 p-4 animate-in fade-in-0 slide-in-from-top-2 duration-300">
            <TextField
              id="lesson-video"
              label="Video ID"
              placeholder="Bunny Stream video ID"
              error={errors.videoProviderId}
              {...form.register("videoProviderId")}
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <SelectField
                id="lesson-video-status"
                label="Video status"
                options={VIDEO_STATUSES}
                error={errors.videoStatus}
                {...form.register("videoStatus")}
              />
              <TextField
                id="lesson-duration"
                label="Duration (minutes)"
                inputMode="numeric"
                error={errors.durationMinutes}
                {...form.register("durationMinutes")}
              />
            </div>
          </div>
        ) : (
          <TextAreaField
            id="lesson-body"
            label="Lesson content"
            rows={8}
            error={errors.body}
            {...form.register("body")}
          />
        )}
        <Controller
          control={form.control}
          name="isPublished"
          render={({ field }) => (
            <SwitchField
              id="lesson-published"
              label="Published"
              description="Visible to enrolled students"
              checked={field.value}
              onCheckedChange={field.onChange}
              error={errors.isPublished}
            />
          )}
        />
        <FormAlert message={serverError} />
        <SubmitButton pending={isSubmitting}>{lesson ? "Save lesson" : "Add lesson"}</SubmitButton>
      </FieldGroup>
    </form>
  );
}
