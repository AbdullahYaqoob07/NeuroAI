"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";

import { FormAlert, SubmitButton } from "@/components/auth/form-parts";
import {
  SelectField,
  TextAreaField,
  TextField,
} from "@/components/admin/common/form-controls";
import { FieldGroup } from "@/components/ui/field";
import { createCourseAction, updateCourseAction } from "@/lib/admin/actions/courses";
import { plainText } from "@/lib/admin/format";
import type { Course, CourseCategory } from "@/lib/admin/types";
import { courseSchema, type CourseValues, slugify } from "@/lib/validations/admin";

const FORMATS = [
  { value: "recorded", label: "Recorded" },
  { value: "live", label: "Live" },
  { value: "hybrid", label: "Hybrid (recorded + live)" },
];

function defaults(course?: Course): CourseValues {
  return {
    title: course?.title ?? "",
    slug: course?.slug ?? "",
    categoryId: course?.categoryId ?? "",
    format: course?.format ?? "recorded",
    price: course?.priceCents != null ? (course.priceCents / 100).toFixed(2) : "",
    durationText: course?.durationText ?? "",
    summary: course?.summary ?? "",
    description: plainText(course?.description),
    liveSchedule: course?.liveSchedule ?? "",
    liveJoinUrl: course?.liveJoinUrl ?? "",
  };
}

export function CourseForm({
  course,
  categories,
  onDone,
}: {
  course?: Course;
  categories: CourseCategory[];
  onDone: (courseId: string) => void;
}) {
  const [serverError, setServerError] = useState<string | null>(null);
  const [slugTouched, setSlugTouched] = useState(Boolean(course));
  const form = useForm<CourseValues>({
    resolver: zodResolver(courseSchema),
    defaultValues: defaults(course),
  });
  const { errors, isSubmitting } = form.formState;
  const format = useWatch({ control: form.control, name: "format" });

  async function onSubmit(values: CourseValues) {
    setServerError(null);
    if (course) {
      const result = await updateCourseAction(course.id, values);
      if (!result.ok) return setServerError(result.message);
      onDone(course.id);
    } else {
      const result = await createCourseAction(values);
      if (!result.ok) return setServerError(result.message);
      onDone(result.data);
    }
  }

  const title = form.register("title");

  return (
    <form noValidate onSubmit={form.handleSubmit(onSubmit)}>
      <FieldGroup className="gap-4">
        <TextField
          id="title"
          label="Title"
          placeholder="Foundations of Machine Learning"
          error={errors.title}
          {...title}
          onChange={(event) => {
            void title.onChange(event);
            if (!slugTouched) form.setValue("slug", slugify(event.target.value));
          }}
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            id="slug"
            label="URL slug"
            error={errors.slug}
            {...form.register("slug", { onChange: () => setSlugTouched(true) })}
          />
          <SelectField
            id="categoryId"
            label="Category"
            error={errors.categoryId}
            options={[
              { value: "", label: "No category" },
              ...categories.map((c) => ({ value: c.id, label: c.name })),
            ]}
            {...form.register("categoryId")}
          />
          <SelectField
            id="format"
            label="Format"
            error={errors.format}
            options={FORMATS}
            {...form.register("format")}
          />
          <TextField
            id="price"
            label="Price (USD)"
            inputMode="decimal"
            placeholder="199.00"
            error={errors.price}
            {...form.register("price")}
          />
          <TextField
            id="durationText"
            label="Duration"
            placeholder="6 weeks"
            error={errors.durationText}
            {...form.register("durationText")}
          />
          <TextField
            id="summary"
            label="Summary"
            placeholder="One line shown on cards"
            error={errors.summary}
            {...form.register("summary")}
          />
        </div>
        <TextAreaField
          id="description"
          label="Description"
          error={errors.description}
          {...form.register("description")}
        />
        {format !== "recorded" ? (
          <div className="grid gap-4 rounded-xl bg-secondary/50 p-4 sm:grid-cols-2 animate-in fade-in-0 slide-in-from-top-2 duration-300">
            <TextField
              id="liveSchedule"
              label="Live schedule"
              placeholder="Thursdays 18:00 UTC"
              error={errors.liveSchedule}
              {...form.register("liveSchedule")}
            />
            <TextField
              id="liveJoinUrl"
              label="Join link"
              placeholder="https://"
              error={errors.liveJoinUrl}
              {...form.register("liveJoinUrl")}
            />
          </div>
        ) : null}
        <FormAlert message={serverError} />
        <SubmitButton pending={isSubmitting}>{course ? "Save changes" : "Create course"}</SubmitButton>
      </FieldGroup>
    </form>
  );
}
