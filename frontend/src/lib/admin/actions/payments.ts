"use server";

import { adminMutate } from "@/lib/admin/client";

import { type ActionResult, invalid, isUuid, settle } from "./result";

export async function resolvePaymentReviewAction(paymentId: string): Promise<ActionResult> {
  if (!isUuid(paymentId)) return invalid();
  return settle(await adminMutate("POST", `/payments/${paymentId}/resolve-review`));
}
