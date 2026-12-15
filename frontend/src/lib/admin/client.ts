import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { type ApiResult, apiRequest, type HttpMethod } from "@/lib/auth/api";
import { COOKIE } from "@/lib/auth/config";

type Query = Record<string, string | number | boolean | null | undefined>;

function withQuery(path: string, query?: Query): string {
  if (!query) return path;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, String(value));
  }
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
}

async function call<T>(method: HttpMethod, path: string, body?: unknown): Promise<ApiResult<T>> {
  const accessToken = (await cookies()).get(COOKIE.access)?.value;
  if (!accessToken) redirect("/session-expired");
  const result = await apiRequest<T>(`/admin${path}`, { method, body, accessToken });
  if (!result.ok && result.status === 401) redirect("/session-expired");
  return result;
}

/** Read from an admin endpoint; failures surface in the nearest error boundary. */
export async function adminGet<T>(path: string, query?: Query): Promise<T> {
  const result = await call<T>("GET", withQuery(path, query));
  if (!result.ok) throw new Error(result.message);
  return result.data;
}

/** Change data through an admin endpoint; the caller turns failures into form errors. */
export function adminMutate<T>(method: Exclude<HttpMethod, "GET">, path: string, body?: unknown) {
  return call<T>(method, path, body);
}
