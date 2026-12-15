import { type NextRequest, NextResponse } from "next/server";

import {
  API_URL,
  COOKIE,
  homeFor,
  type TokenPair,
  writeSessionCookies,
} from "@/lib/auth/config";

// Routing only. The backend checks the session and role on every API call, and each page
// confirms the user through getCurrentUser().

function isAuthPage(pathname: string): boolean {
  return pathname === "/sign-up" || pathname === "/sign-in" || pathname.startsWith("/sign-in/");
}

function redirectTo(request: NextRequest, path: string) {
  return NextResponse.redirect(new URL(path, request.url));
}

async function refreshTokens(request: NextRequest, refreshToken: string) {
  try {
    const forwardedFor = request.headers.get("x-forwarded-for");
    const response = await fetch(`${API_URL}/auth/refresh`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(forwardedFor ? { "X-Forwarded-For": forwardedFor } : {}),
      },
      body: JSON.stringify({ refreshToken }),
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    if (response.ok) return { tokens: (await response.json()) as TokenPair };
    return { rejected: true as const };
  } catch {
    return { unreachable: true as const };
  }
}

export async function proxy(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const role = request.cookies.get(COOKIE.role)?.value;
  const refreshToken = request.cookies.get(COOKIE.refresh)?.value;
  const signedIn = Boolean(role && refreshToken);

  if (isAuthPage(pathname)) {
    // Server actions also POST to these paths; only page loads are redirected.
    if (signedIn && request.method === "GET") return redirectTo(request, homeFor(role));
    return NextResponse.next();
  }

  // Protected areas: /learn (students) and /admin (staff).
  if (!signedIn || !refreshToken) {
    return redirectTo(request, pathname.startsWith("/admin") ? "/sign-in/admin" : "/sign-in/student");
  }

  const home = homeFor(role);
  if (!pathname.startsWith(home)) return redirectTo(request, home);

  if (request.cookies.has(COOKIE.access)) return NextResponse.next();

  const result = await refreshTokens(request, refreshToken);
  if ("rejected" in result) return redirectTo(request, "/session-expired");
  if ("unreachable" in result) {
    // Let the page render its own error rather than signing the visitor out.
    return NextResponse.next();
  }

  const { tokens } = result;
  // Pass the new tokens to this render, then store them in the browser.
  request.cookies.set(COOKIE.access, tokens.accessToken);
  request.cookies.set(COOKIE.refresh, tokens.refreshToken);
  request.cookies.set(COOKIE.role, tokens.user.role);
  const response = NextResponse.next({ request: { headers: request.headers } });
  writeSessionCookies(response.cookies, tokens);
  if (homeFor(tokens.user.role) !== home) {
    const moved = redirectTo(request, homeFor(tokens.user.role));
    writeSessionCookies(moved.cookies, tokens);
    return moved;
  }
  return response;
}

export const config = {
  matcher: ["/sign-in", "/sign-in/:path*", "/sign-up", "/learn/:path*", "/admin/:path*"],
};
