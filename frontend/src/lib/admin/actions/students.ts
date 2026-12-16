"use server";

import { adminMutate } from "@/lib/admin/client";
import { listEnrollments, listStudents } from "@/lib/admin/queries";
import type { AdminUser, Enrollment } from "@/lib/admin/types";

import { type ActionResult, invalid, isUuid, settle } from "./result";

export async function searchStudentsAction(
  query: string,
): Promise<Pick<AdminUser, "id" | "firstName" | "lastName" | "email">[]> {
  const q = query.trim().slice(0, 120);
  const { items } = await listStudents({ q, page: 1 });
  return items
    .filter((s) => s.status !== "deleted")
    .map(({ id, firstName, lastName, email }) => ({ id, firstName, lastName, email }));
}

export async function studentEnrollmentsAction(userId: string): Promise<Enrollment[]> {
  if (!isUuid(userId)) return [];
  return (await listEnrollments({ userId, pageSize: 50 })).items;
}

export async function setStudentStatusAction(
  userId: string,
  status: "active" | "suspended",
): Promise<ActionResult> {
  if (!isUuid(userId)) return invalid();
  return settle(await adminMutate("PATCH", `/users/${userId}/status`, { status }));
}
