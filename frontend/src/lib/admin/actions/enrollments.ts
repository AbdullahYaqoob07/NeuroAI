"use server";

import { adminMutate } from "@/lib/admin/client";
import type { Enrollment } from "@/lib/admin/types";
import {
  manualEnrollmentSchema,
  type ManualEnrollmentValues,
} from "@/lib/validations/admin";

import { type ActionResult, invalid, isUuid, settle } from "./result";

export async function grantEnrollmentAction(values: ManualEnrollmentValues): Promise<ActionResult> {
  const parsed = manualEnrollmentSchema.safeParse(values);
  if (!parsed.success || !isUuid(parsed.data.userId) || !isUuid(parsed.data.courseId)) {
    return invalid();
  }
  return settle(
    await adminMutate<Enrollment>("POST", "/enrollments/manual", {
      userId: parsed.data.userId,
      courseId: parsed.data.courseId,
      grantNote: parsed.data.grantNote || null,
    }),
  );
}

export async function revokeEnrollmentAction(enrollmentId: string): Promise<ActionResult> {
  if (!isUuid(enrollmentId)) return invalid();
  return settle(
    await adminMutate("POST", `/enrollments/${enrollmentId}/revoke`, { revokeReason: "admin" }),
  );
}
