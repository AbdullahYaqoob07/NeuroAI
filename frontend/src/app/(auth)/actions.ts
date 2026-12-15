"use server";

import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { type ApiResult, apiRequest } from "@/lib/auth/api";
import {
  COOKIE,
  clearSessionCookies,
  homeFor,
  type Portal,
  portalForRole,
  type TokenPair,
  writeSessionCookies,
} from "@/lib/auth/config";
import {
  emailStepSchema,
  signUpSchema,
  type EmailStepValues,
  type SignUpValues,
  type VerifyValues,
  verifySchema,
} from "@/lib/validations/auth";

export type ActionResult = { ok: true; resendAfter: number } | { ok: false; error: string };

type OtpRequestOut = { message: string; expiresInSeconds: number; resendAfterSeconds: number };

function formatWait(seconds: number): string {
  if (seconds < 90) return `${seconds}s`;
  return `${Math.ceil(seconds / 60)} min`;
}

function failure(result: Extract<ApiResult<unknown>, { ok: false }>): { ok: false; error: string } {
  if (result.status === 429) {
    return {
      ok: false,
      error: result.retryAfter
        ? `Too many attempts. Try again in ${formatWait(result.retryAfter)}.`
        : "Too many attempts. Try again later.",
    };
  }
  if (result.status === 0) return { ok: false, error: "Can't reach the server. Try again." };
  if (result.status === 401 || result.status === 403) return { ok: false, error: result.message };
  return { ok: false, error: "Something went wrong. Try again." };
}

function sent(data: OtpRequestOut): ActionResult {
  return { ok: true, resendAfter: data.resendAfterSeconds };
}

export async function requestCodeAction(values: EmailStepValues): Promise<ActionResult> {
  const parsed = emailStepSchema.safeParse(values);
  if (!parsed.success) return { ok: false, error: "Enter a valid email." };

  const result = await apiRequest<OtpRequestOut>("/auth/otp/request", {
    body: { email: parsed.data.email },
  });
  return result.ok ? sent(result.data) : failure(result);
}

export async function registerAction(values: SignUpValues): Promise<ActionResult> {
  const parsed = signUpSchema.safeParse(values);
  if (!parsed.success) return { ok: false, error: "Check your details and try again." };

  // The backend answers the same way for new and existing emails and always sends a code,
  // so both continue to the code step on the sign-in page.
  const result = await apiRequest<OtpRequestOut>("/auth/register", {
    body: { fullName: parsed.data.fullName, email: parsed.data.email },
  });
  return result.ok ? sent(result.data) : failure(result);
}

const WRONG_PORTAL: Record<Portal, string> = {
  admin: "This account doesn't have admin access.",
  student: "This is a staff account. Use admin sign in.",
};

export async function verifyCodeAction(
  values: VerifyValues,
): Promise<{ ok: false; error: string }> {
  const parsed = verifySchema.safeParse(values);
  if (!parsed.success) return { ok: false, error: "Enter the 6-digit code." };
  const { email, code, portal } = parsed.data;

  const result = await apiRequest<TokenPair>("/auth/otp/verify", { body: { email, code } });
  if (!result.ok) return failure(result);

  const tokens = result.data;
  if (portalForRole(tokens.user.role) !== portal) {
    // Close the session the backend just opened rather than signing in through the wrong door.
    await apiRequest("/auth/logout", { method: "POST", accessToken: tokens.accessToken });
    return { ok: false, error: WRONG_PORTAL[portal] };
  }

  writeSessionCookies(await cookies(), tokens);
  redirect(homeFor(tokens.user.role));
}

export async function signOutAction(): Promise<void> {
  const store = await cookies();
  const accessToken = store.get(COOKIE.access)?.value;
  const role = store.get(COOKIE.role)?.value;
  if (accessToken) {
    await apiRequest("/auth/logout", { method: "POST", accessToken });
  }
  clearSessionCookies(store);
  redirect(portalForRole(role ?? "student") === "admin" ? "/sign-in/admin" : "/sign-in/student");
}
