"use server";

import { adminMutate } from "@/lib/admin/client";
import { inquiryUpdateSchema, type InquiryUpdateValues } from "@/lib/validations/admin";

import { type ActionResult, invalid, isUuid, settle } from "./result";

export async function updateInquiryAction(
  inquiryId: string,
  values: InquiryUpdateValues,
): Promise<ActionResult> {
  const parsed = inquiryUpdateSchema.safeParse(values);
  if (!parsed.success || !isUuid(inquiryId)) return invalid();
  return settle(
    await adminMutate("PATCH", `/inquiries/${inquiryId}`, {
      status: parsed.data.status,
      staffNotes: parsed.data.staffNotes || null,
    }),
  );
}
