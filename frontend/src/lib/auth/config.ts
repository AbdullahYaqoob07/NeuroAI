// Shared by proxy.ts, server actions and server components.

export type Portal = "student" | "admin";

export type ApiUser = {
  id: string;
  email: string;
  firstName: string;
  lastName: string;
  role: "student" | "admin" | "super_admin";
  status: string;
};

export type TokenPair = {
  accessToken: string;
  refreshToken: string;
  tokenType: string;
  expiresIn: number;
  user: ApiUser;
};

export const API_URL = (process.env.NEUROAI_API_URL ?? "http://127.0.0.1:8000/api/v1").replace(
  /\/$/,
  "",
);

export const COOKIE = {
  access: "neuro_at",
  refresh: "neuro_rt",
  role: "neuro_role",
} as const;

const STAFF_ROLES = new Set(["admin", "super_admin"]);

export function isStaffRole(role: string | undefined): boolean {
  return role !== undefined && STAFF_ROLES.has(role);
}

export function portalForRole(role: string): Portal {
  return isStaffRole(role) ? "admin" : "student";
}

export function homeFor(role: string | undefined): string {
  return isStaffRole(role) ? "/admin" : "/learn";
}

type CookieOptions = {
  httpOnly: boolean;
  secure: boolean;
  sameSite: "lax";
  path: string;
  maxAge: number;
};

type CookieWriter = {
  set(name: string, value: string, options: CookieOptions): unknown;
};

// Matches the backend's absolute session limits: students 30 days, staff 12 hours.
const STUDENT_SESSION_SECONDS = 30 * 24 * 60 * 60;
const STAFF_SESSION_SECONDS = 12 * 60 * 60;

function cookieOptions(maxAge: number): CookieOptions {
  return {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge,
  };
}

/** Store the token pair in HttpOnly cookies so browser scripts never see them. */
export function writeSessionCookies(store: CookieWriter, tokens: TokenPair): void {
  const sessionSeconds = isStaffRole(tokens.user.role)
    ? STAFF_SESSION_SECONDS
    : STUDENT_SESSION_SECONDS;
  // Expire the access cookie a little early so proxy.ts refreshes before the JWT lapses.
  const accessSeconds = Math.max(tokens.expiresIn - 30, 30);

  store.set(COOKIE.access, tokens.accessToken, cookieOptions(accessSeconds));
  store.set(COOKIE.refresh, tokens.refreshToken, cookieOptions(sessionSeconds));
  store.set(COOKIE.role, tokens.user.role, cookieOptions(sessionSeconds));
}

export function clearSessionCookies(store: CookieWriter): void {
  for (const name of Object.values(COOKIE)) {
    store.set(name, "", cookieOptions(0));
  }
}
