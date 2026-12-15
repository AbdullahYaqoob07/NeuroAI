import { refresh } from "next/cache";

import type { ApiResult } from "@/lib/auth/api";

export type ActionResult<T = undefined> = { ok: true; data: T } | { ok: false; message: string };

const FORBIDDEN = "You don't have permission to do that.";

/** Turn a backend result into a serializable action result with a readable message. */
export function toActionResult<T>(result: ApiResult<T>): ActionResult<T> {
  if (result.ok) return { ok: true, data: result.data };
  if (result.status === 403) return { ok: false, message: FORBIDDEN };
  if (result.status === 0) return { ok: false, message: "Can't reach the server. Try again." };
  return { ok: false, message: result.message };
}

export const invalid = (message = "Check the highlighted fields."): ActionResult<never> => ({
  ok: false,
  message,
});

/** Map the result and, on success, re-render the current route with fresh data. */
export function settle(result: ApiResult<unknown>): ActionResult {
  const mapped = toActionResult(result);
  if (!mapped.ok) return mapped;
  refresh();
  return { ok: true, data: undefined };
}

export const isUuid = (value: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value);
