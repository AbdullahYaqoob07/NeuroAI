import { type NextRequest, NextResponse } from "next/server";

import { COOKIE, clearSessionCookies, isStaffRole } from "@/lib/auth/config";

// Clears cookies for a session the backend no longer accepts. Without this, proxy.ts would
// keep sending a "signed in" visitor away from the sign-in page.
export function GET(request: NextRequest) {
  const wasStaff = isStaffRole(request.cookies.get(COOKIE.role)?.value);
  const url = new URL(wasStaff ? "/sign-in/admin" : "/sign-in/student", request.url);
  const response = NextResponse.redirect(url);
  clearSessionCookies(response.cookies);
  return response;
}
