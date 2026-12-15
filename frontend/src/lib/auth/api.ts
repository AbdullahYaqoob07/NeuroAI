import "server-only";

import { headers } from "next/headers";

import { API_URL } from "./config";

export type HttpMethod = "GET" | "POST" | "PATCH" | "PUT" | "DELETE";

export type ApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; status: number; code: string; message: string; retryAfter?: number };

type ErrorEnvelope = {
  error?: { code?: string; message?: string; details?: { retryAfterSeconds?: number } | null };
};

/**
 * Call the FastAPI backend from the server. Forwards the visitor's IP and browser so the
 * backend's per-IP passcode limits and session records apply to the real visitor.
 */
export async function apiRequest<T>(
  path: string,
  init: { method?: HttpMethod; body?: unknown; accessToken?: string } = {},
): Promise<ApiResult<T>> {
  const incoming = await headers();
  const forwardedFor = incoming.get("x-forwarded-for") ?? incoming.get("x-real-ip");
  const userAgent = incoming.get("user-agent");

  const requestHeaders: Record<string, string> = { Accept: "application/json" };
  if (init.body !== undefined) requestHeaders["Content-Type"] = "application/json";
  if (init.accessToken) requestHeaders.Authorization = `Bearer ${init.accessToken}`;
  if (forwardedFor) requestHeaders["X-Forwarded-For"] = forwardedFor;
  if (userAgent) requestHeaders["User-Agent"] = userAgent;

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: init.method ?? (init.body === undefined ? "GET" : "POST"),
      headers: requestHeaders,
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    return { ok: false, status: 0, code: "NETWORK_ERROR", message: "Can't reach the server." };
  }

  if (response.ok) {
    const data = response.status === 204 ? undefined : await response.json();
    return { ok: true, data: data as T };
  }

  const envelope = (await response.json().catch(() => ({}))) as ErrorEnvelope;
  return {
    ok: false,
    status: response.status,
    code: envelope.error?.code ?? "ERROR",
    message: envelope.error?.message ?? "Something went wrong.",
    retryAfter: envelope.error?.details?.retryAfterSeconds ?? undefined,
  };
}
