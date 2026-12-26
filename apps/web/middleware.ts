import { NextResponse, type NextRequest } from "next/server";

/**
 * Edge route guard for protected student (/app, /onboarding) and admin (/admin) paths.
 * Checks for a Supabase auth session cookie or client session hint; API still enforces
 * authoritative server-side JWT verification on every request.
 */
export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected =
    pathname.startsWith("/app") ||
    pathname.startsWith("/admin") ||
    pathname.startsWith("/onboarding");

  if (!isProtected) {
    return NextResponse.next();
  }

  const hasSupabaseCookie = request.cookies
    .getAll()
    .some((c) => c.name.includes("auth-token") || c.name === "sn-session");

  if (!hasSupabaseCookie && process.env.NEXT_PUBLIC_ENFORCE_EDGE_AUTH === "true") {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/app/:path*", "/admin/:path*", "/onboarding/:path*"],
};
