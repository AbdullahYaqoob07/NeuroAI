"use server";

import { refresh } from "next/cache";

import { adminMutate } from "@/lib/admin/client";
import type { Course } from "@/lib/admin/types";
import { courseSchema, type CourseValues } from "@/lib/validations/admin";

import { type ActionResult, invalid, isUuid, settle, toActionResult } from "./result";

const orNull = (value: string) => (value === "" ? null : value);

function coursePayload(values: CourseValues) {
  const live = values.format !== "recorded";
  return {
    title: values.title,
    slug: values.slug,
    categoryId: orNull(values.categoryId),
    format: values.format,
    priceCents: values.price === "" ? null : Math.round(Number(values.price) * 100),
    durationText: orNull(values.durationText),
    summary: orNull(values.summary),
    description: orNull(values.description),
    liveSchedule: live ? orNull(values.liveSchedule) : null,
    liveJoinUrl: live ? orNull(values.liveJoinUrl) : null,
  };
}

export async function createCourseAction(values: CourseValues): Promise<ActionResult<string>> {
  const parsed = courseSchema.safeParse(values);
  if (!parsed.success) return invalid();
  const result = toActionResult(
    await adminMutate<Course>("POST", "/courses", coursePayload(parsed.data)),
  );
  if (!result.ok) return result;
  refresh();
  return { ok: true, data: result.data.id };
}

export async function updateCourseAction(
  courseId: string,
  values: CourseValues,
): Promise<ActionResult> {
  const parsed = courseSchema.safeParse(values);
  if (!parsed.success || !isUuid(courseId)) return invalid();
  return settle(await adminMutate("PATCH", `/courses/${courseId}`, coursePayload(parsed.data)));
}

export async function setCourseStatusAction(
  courseId: string,
  action: "publish" | "archive",
): Promise<ActionResult> {
  if (!isUuid(courseId)) return invalid();
  return settle(await adminMutate("POST", `/courses/${courseId}/${action}`));
}

export async function deleteCourseAction(courseId: string): Promise<ActionResult> {
  if (!isUuid(courseId)) return invalid();
  return toActionResult(await adminMutate("DELETE", `/courses/${courseId}`)) as ActionResult;
}
