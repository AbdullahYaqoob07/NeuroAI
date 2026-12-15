"use server";

import { adminMutate } from "@/lib/admin/client";
import { listLessons, listModules } from "@/lib/admin/queries";
import type { CourseModule, Lesson } from "@/lib/admin/types";
import {
  lessonSchema,
  type LessonValues,
  moduleSchema,
  type ModuleValues,
} from "@/lib/validations/admin";

import { type ActionResult, invalid, isUuid, settle } from "./result";

const orNull = (value: string) => (value === "" ? null : value);
const ids = (...values: string[]) => values.every(isUuid);

/* ----------------------------- Modules ----------------------------- */

export async function createModuleAction(
  courseId: string,
  values: ModuleValues,
): Promise<ActionResult> {
  const parsed = moduleSchema.safeParse(values);
  if (!parsed.success || !isUuid(courseId)) return invalid();
  const modules = await listModules(courseId);
  const position = Math.max(0, ...modules.map((m) => m.position)) + 1;
  return settle(
    await adminMutate<CourseModule>("POST", `/courses/${courseId}/modules`, {
      ...parsed.data,
      position,
    }),
  );
}

export async function updateModuleAction(
  courseId: string,
  moduleId: string,
  values: ModuleValues,
): Promise<ActionResult> {
  const parsed = moduleSchema.safeParse(values);
  if (!parsed.success || !ids(courseId, moduleId)) return invalid();
  return settle(await adminMutate("PATCH", `/courses/${courseId}/modules/${moduleId}`, parsed.data));
}

export async function deleteModuleAction(courseId: string, moduleId: string): Promise<ActionResult> {
  if (!ids(courseId, moduleId)) return invalid();
  return settle(await adminMutate("DELETE", `/courses/${courseId}/modules/${moduleId}`));
}

/* ----------------------------- Lessons ----------------------------- */

function lessonPayload(values: LessonValues) {
  const video = values.lessonType === "video";
  return {
    title: values.title,
    moduleId: orNull(values.moduleId),
    description: orNull(values.description),
    isPublished: values.isPublished,
    ...(video
      ? {
          videoProviderId: orNull(values.videoProviderId),
          videoStatus: values.videoStatus,
          durationSeconds:
            values.durationMinutes === "" ? null : Number(values.durationMinutes) * 60,
        }
      : { body: orNull(values.body) }),
  };
}

export async function createLessonAction(
  courseId: string,
  values: LessonValues,
): Promise<ActionResult> {
  const parsed = lessonSchema.safeParse(values);
  if (!parsed.success || !isUuid(courseId)) return invalid();
  const lessons = await listLessons(courseId);
  const position = Math.max(0, ...lessons.map((l) => l.position)) + 1;
  return settle(
    await adminMutate<Lesson>("POST", `/courses/${courseId}/lessons`, {
      ...lessonPayload(parsed.data),
      lessonType: parsed.data.lessonType,
      position,
    }),
  );
}

export async function updateLessonAction(
  courseId: string,
  lessonId: string,
  values: LessonValues,
): Promise<ActionResult> {
  const parsed = lessonSchema.safeParse(values);
  if (!parsed.success || !ids(courseId, lessonId)) return invalid();
  return settle(
    await adminMutate("PATCH", `/courses/${courseId}/lessons/${lessonId}`, lessonPayload(parsed.data)),
  );
}

export async function setLessonPublishedAction(
  courseId: string,
  lessonId: string,
  isPublished: boolean,
): Promise<ActionResult> {
  if (!ids(courseId, lessonId)) return invalid();
  return settle(
    await adminMutate("PATCH", `/courses/${courseId}/lessons/${lessonId}`, { isPublished }),
  );
}

export async function deleteLessonAction(courseId: string, lessonId: string): Promise<ActionResult> {
  if (!ids(courseId, lessonId)) return invalid();
  return settle(await adminMutate("DELETE", `/courses/${courseId}/lessons/${lessonId}`));
}

export async function reorderLessonsAction(
  courseId: string,
  lessonIds: string[],
): Promise<ActionResult> {
  if (!isUuid(courseId) || !lessonIds.every(isUuid)) return invalid();
  return settle(
    await adminMutate("PUT", `/courses/${courseId}/lessons/reorder`, { lessonIds }),
  );
}
