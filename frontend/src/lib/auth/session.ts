import "server-only";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { apiRequest } from "./api";
import { type ApiUser, COOKIE } from "./config";

/**
 * Return the signed-in user, checked against the backend on every request.
 * proxy.ts has already refreshed an expired access token before the page renders.
 */
export async function getCurrentUser(): Promise<ApiUser> {
  const accessToken = (await cookies()).get(COOKIE.access)?.value;
  if (!accessToken) redirect("/session-expired");

  const result = await apiRequest<ApiUser>("/auth/me", { accessToken });
  if (result.ok) return result.data;
  if (result.status === 401 || result.status === 403) redirect("/session-expired");
  throw new Error(result.message);
}
